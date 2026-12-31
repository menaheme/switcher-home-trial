"""What the guard keeps on Shabbat and holidays: when it is on duty, and which devices should be on or off now. And which
schedules were just due, on any day, for the alerts. And when each device is switched next, for whoever asks.

It is on duty from sunset on the eve to 20 minutes after sunset on the last holy day in a row. A device should be as the last
schedule that ran since the eve began left it. Kept are only devices with a schedule of their own for special days; everyday
schedules count for them too. When a schedule asks something that can't be told from the day alone, its devices are left alone.
No Home Assistant here; guard.py asks, and acts. All times that come out are in UTC.
"""

import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta

from . import day_kinds
from .const import DOMAIN, SERVICE_TURN_ON_WITH

AFTER_SUNSET = timedelta(minutes=20)
AHEAD = 8          # days: a schedule of one weekday, asked just after it ran
LONGEST_RUN = 10   # days: no run is longer, unless someone added days
SPECIAL = frozenset(day_kinds.KINDS) - {day_kinds.REGULAR}
WEEK = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")   # as date.weekday() counts
SWITCHING = {f"{domain}.turn_{to}": to == "on" for domain in ("light", "switch", "homeassistant") for to in ("on", "off")}
WITH_SETTINGS = f"{DOMAIN}.{SERVICE_TURN_ON_WITH}"
KEPT = ("schedule_id", "name", "enabled", "weekdays", "start_date", "end_date", "repeat_type", "timeslots")   # of one for one day only
TIME = re.compile(r"(?:(sunrise|sunset)([+-]))?(\d\d?):(\d\d?)(?::(\d\d?))?")   # the Scheduler keeps "7:00" as it was written


@dataclass(frozen=True)
class Window:
    first: date        # the eve, or the first holy day when it has no eve
    start: datetime
    end: datetime


@dataclass(frozen=True)
class Wanted:
    on: bool
    since: datetime    # when the schedule was due
    schedule: str      # its name
    settings: dict = field(default_factory=dict)   # an AC's, when the schedule turns it on with others than its own


@dataclass(frozen=True)
class Slot:
    """One time of one schedule, for one device."""

    schedule: dict
    start: str
    kinds: frozenset   # the kinds of day it runs on
    on: bool
    settings: dict

    @property
    def special(self):
        return bool(self.kinds) and self.kinds <= SPECIAL


class NotUnderstood(ValueError):
    """A schedule asks something else than what day it is, or does something else than turn on and off."""


def window(saved, today, zone, sun) -> Window | None:
    """The one that today belongs to, also before it starts and after it ends. `sun("sunset", day)` is an aware time."""
    def kind(day):
        return day_kinds.kind(saved, day)

    if kind(today) == day_kinds.REGULAR:
        return None
    first = last = today
    while kind(first) in day_kinds.HOLY and kind(first - day_kinds.DAY) != day_kinds.REGULAR and (today - first).days < LONGEST_RUN:
        first -= day_kinds.DAY
    while kind(last + day_kinds.DAY) in day_kinds.HOLY and (last - today).days < LONGEST_RUN:
        last += day_kinds.DAY
    if kind(last) not in day_kinds.HOLY:
        return None
    start = sun("sunset", first) if kind(first) in day_kinds.AFTER_EVE else datetime.combine(first, time(), zone)
    return Window(first, start.astimezone(UTC), sun("sunset", last).astimezone(UTC) + AFTER_SUNSET)


def wanted(saved, now, zone, sun, schedules, ids, devices_of):
    """({device: Wanted}, [warning]) at this moment, on any day that has a window.

    `schedules` is the Scheduler's list, `ids` the product's own day entities ({key: entity ID}), and `devices_of(entity ID)`
    the devices it switches: itself, or the members of a group; none when the guard doesn't keep it.
    """
    today = now.astimezone(zone).date()
    duty = window(saved, today, zone, sun)
    if duty is None:
        return {}, []
    days = _days(saved, duty.first, today)
    slots, puzzling = _read(schedules, ids, devices_of)
    found, warnings = {}, []
    for device in sorted({*slots, *puzzling}):
        names = puzzling.get(device, {})   # {schedule: whether it asks what day it is}
        if not any(names.values()) and not any(s.special for s in slots.get(device, [])):
            continue
        if names:
            warnings.append({"code": "not_understood", "entity_id": device, "schedules": sorted(names)})
            continue
        ran = _ran(slots[device], days, zone, sun, now)
        if not ran:
            continue
        minute, _, at, last = max(ran, key=lambda r: r[:2])   # in the same minute, the one for special days counts
        others = [s for m, _, _, s in ran if m == minute and s.on != last.on]
        if others:
            warnings.append({"code": "conflict", "entity_id": device, "at": minute.isoformat(),
                             "schedules": sorted({_name(s.schedule) for s in (last, *others)})})
        found[device] = Wanted(last.on, at, _name(last.schedule), last.settings)
    return found, warnings


def due(saved, after, now, zone, sun, schedules, ids, devices_of):
    """{device: Wanted} of the schedules that were due after `after` and until `now`: the last one of each device. Those that
    can't be understood are left out."""
    days = _days(saved, *(t.astimezone(zone).date() for t in (after, now)))
    found = {}
    for device, slots in _read(schedules, ids, devices_of)[0].items():
        if ran := _ran(slots, days, zone, sun, now):
            _, _, at, last = max(ran, key=lambda r: r[:2])
            if at > after:
                found[device] = Wanted(last.on, at, _name(last.schedule), last.settings)
    return found


def upcoming(saved, now, zone, sun, schedules, ids, devices_of):
    """({device: {whether it turns on: Wanted}}, {device: [names of its schedules that can't be told in advance]}): the next
    time that each device turns on and the next that it turns off, in the coming days."""
    today = now.astimezone(zone).date()
    days = _days(saved, today, today + AHEAD * day_kinds.DAY)
    slots, puzzling = _read(schedules, ids, devices_of)
    found = {}
    for device, its_slots in slots.items():
        coming = [(at, s) for day, kind in days.items() for s in its_slots
                  if kind in s.kinds and _runs_on(s.schedule, day) and (at := _at(s.start, day, zone, sun)) > now]
        for at, s in sorted(coming, key=lambda c: c[0]):
            found.setdefault(device, {}).setdefault(s.on, Wanted(s.on, at, _name(s.schedule), s.settings))
    return found, {device: sorted(names) for device, names in puzzling.items()}


def _days(saved, first, last):
    """{day: its kind}"""
    return {day: day_kinds.kind(saved, day) for day in (first + n * day_kinds.DAY for n in range((last - first).days + 1))}


def _ran(slots, days, zone, sun, now):
    """[(minute, whether it is for special days, the exact time, slot)] of all that ran on these days until now"""
    return [(at.replace(second=0, microsecond=0), s.special, at, s) for day, kind in days.items() for s in slots
            if kind in s.kinds and _runs_on(s.schedule, day) and (at := _at(s.start, day, zone, sun)) <= now]


def _read(schedules, ids, devices_of):
    """({device: [Slot]}, {device: {name: whether it asks what day it is}}) of the schedules that are on. The second are those
    that can't be understood."""
    slots, puzzling = {}, {}
    for s in schedules:
        if not s.get("enabled"):
            continue
        for slot in s["timeslots"]:
            for action in slot["actions"]:
                devices = [d for entity_id in entities_of(action) for d in devices_of(entity_id)]
                try:
                    found = Slot(s, *_understood(s, slot, action, ids))
                except NotUnderstood:
                    asks = any(c.get("entity_id") in ids.values() for c in slot.get("conditions") or [])
                    for device in devices:
                        names = puzzling.setdefault(device, {})
                        names[_name(s)] = names.get(_name(s), False) or asks
                else:
                    for device in devices:
                        slots.setdefault(device, []).append(found)
    return slots, puzzling


def _for_once(schedule):
    """On one day, which it says. Without that day nothing tells whether it has run."""
    return schedule.get("repeat_type") == "single" and bool(schedule.get("start_date")) and schedule["start_date"] == schedule.get("end_date")


def once(seen, now, zone, sun, schedules):
    """{ID: schedule} of those for one day only: the listed ones, and those of `seen` that are gone, with only the times that they
    had run. The Scheduler deletes such a schedule after its last time, and then nothing else says that it ran."""
    listed = {s["schedule_id"]: s for s in schedules}
    found = {i: {key: s.get(key) for key in KEPT} for i, s in listed.items() if s.get("enabled") and _for_once(s)}
    first = str(now.astimezone(zone).date() - LONGEST_RUN * day_kinds.DAY)
    for i, s in seen.items():
        if i not in listed and s["start_date"] >= first:
            ran = [t for t in s["timeslots"] if TIME.fullmatch(t["start"]) and _at(t["start"], date.fromisoformat(s["start_date"]), zone, sun) <= now]
            if ran:
                found[i] = {**s, "timeslots": ran}
    return found


def _name(schedule):
    return schedule.get("name") or schedule.get("entity_id") or schedule["schedule_id"]


def entities_of(action):
    found = action.get("entity_id") or (action.get("service_data") or {}).get("entity_id") or []
    return [found] if isinstance(found, str) else found


def _understood(schedule, slot, action, ids):
    """(start, the kinds of day it runs on, whether it turns on, the settings it sends)"""
    if not (schedule.get("repeat_type") == "repeat" or _for_once(schedule)) or slot.get("track_conditions") or not set(schedule["weekdays"]) <= {"daily", *WEEK}:
        raise NotUnderstood
    if not TIME.fullmatch(slot["start"]):
        raise NotUnderstood
    if action["service"] == WITH_SETTINGS:
        on, settings = True, {k: v for k, v in (action.get("service_data") or {}).items() if k != "entity_id"}
    elif action["service"] in SWITCHING:
        on, settings = SWITCHING[action["service"]], {}
    else:
        raise NotUnderstood
    return slot["start"], _kinds(slot, ids), on, settings


def _kinds(slot, ids):
    """The kinds of day that its conditions allow"""
    allowed = [_allowed(c, ids) for c in slot.get("conditions") or []]
    if len(allowed) < 2:
        return allowed[0] if allowed else frozenset(day_kinds.KINDS)
    if slot.get("condition_type") == "or":
        return frozenset.union(*allowed)
    if slot.get("condition_type") == "and":
        return frozenset.intersection(*allowed)
    raise NotUnderstood


def _allowed(condition, ids):
    key = next((key for key, entity_id in ids.items() if entity_id == condition["entity_id"]), None)
    match, value, every = condition.get("match_type"), str(condition.get("value")), frozenset(day_kinds.KINDS)
    if key is None or condition.get("attribute") or match not in ("is", "not"):
        raise NotUnderstood
    if key == "day_type":
        kinds = frozenset([value])
    else:
        kinds = frozenset({"holy_day": day_kinds.HOLY, "holy_day_eve": day_kinds.AFTER_EVE}.get(key, [key]))
        if value not in ("on", "off"):
            raise NotUnderstood
    if not kinds <= every:
        raise NotUnderstood
    if key != "day_type" and value == "off":
        kinds = every - kinds
    return kinds if match == "is" else every - kinds


def _runs_on(schedule, day):
    first, last = schedule.get("start_date"), schedule.get("end_date")
    if (first and str(day) < first) or (last and str(day) > last):
        return False
    return "daily" in schedule["weekdays"] or WEEK[day.weekday()] in schedule["weekdays"]


def _at(text, day, zone, sun):
    """A time by the sun stays on its day, as in the Scheduler."""
    base, sign, *parts = TIME.fullmatch(text).groups()
    h, m, s = (int(p or 0) for p in parts)
    if not base:
        return datetime.combine(day, time(h % 24, m, s), zone).astimezone(UTC)
    offset = timedelta(hours=h, minutes=m, seconds=s) * (-1 if sign == "-" else 1)
    first, last = (datetime.combine(day, t, zone).astimezone(UTC) for t in (time(), time(23, 59)))
    return min(max(sun(base, day).astimezone(UTC) + offset, first), last)
