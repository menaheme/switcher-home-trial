"""What the guard, the alerts, the updates and speaking ask Home Assistant: the schedules, which devices they switch, and the sun.
And async_add, for a timing that was spoken; the timings page saves its own (www/schedules.js)."""

import asyncio
from copy import deepcopy
from datetime import datetime, time
import secrets

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from . import guard_rules
from .const import DOMAIN, SWITCHER
from .days import entity_ids
from .switch import switcher_id

SCHEDULER = "scheduler"
SAVE_WITHIN = 10   # seconds
USUAL_SUN = {"sunrise": time(6), "sunset": time(18)}   # where the sun doesn't rise or set that day


def schedules(hass: HomeAssistant) -> list | None:
    """As the Scheduler lists them for its card, or None when it isn't running."""
    coordinator = hass.data.get(SCHEDULER, {}).get("coordinator")
    if coordinator is None:
        return None
    return [s for s in coordinator.async_get_schedules() if s.get("schedule_id") and s.get("timeslots")]


async def async_add(hass, data, context):
    """Saves a new schedule: made while it is off, read back, and only then turned on. When something is wrong nothing is left."""
    coordinator = hass.data[SCHEDULER]["coordinator"]
    schedule_id, kept = secrets.token_hex(3), False
    if coordinator.async_get_schedule(schedule_id):
        raise HomeAssistantError("The Scheduler has a schedule with that ID")

    async def until(true):
        async with asyncio.timeout(SAVE_WITHIN):
            while not ((found := coordinator.async_get_schedule(schedule_id)) and true(found)):
                await asyncio.sleep(0.1)
        return found

    try:
        coordinator.async_create_schedule({**deepcopy(data), "schedule_id": schedule_id, "enabled": False})
        found = await until(lambda s: s.get("entity_id") and hass.states.get(s["entity_id"]))
        if _shape(found) != _shape(data) or found["enabled"]:
            raise HomeAssistantError(f"The Scheduler saved something else: {_shape(found)} instead of {_shape(data)}")
        await hass.services.async_call("switch", "turn_on", {ATTR_ENTITY_ID: found["entity_id"]}, blocking=True, context=context)
        await until(lambda s: s["enabled"])
        kept = True
    except TimeoutError as err:
        raise HomeAssistantError("The Scheduler didn't save it in time") from err
    finally:
        if not kept:
            coordinator.async_delete_schedule(schedule_id)


def _shape(schedule):
    """What has to be the same when it is read back, as in schedules.js"""
    return (schedule["name"], sorted(schedule["weekdays"]), schedule.get("start_date"), schedule.get("end_date"), schedule["repeat_type"], [
        (s["start"], s.get("stop"), s.get("condition_type") if s.get("conditions") else None, bool(s.get("track_conditions")),
         [(c["entity_id"], c.get("attribute"), c["match_type"], c["value"]) for c in s.get("conditions") or []],
         [(a["service"], a.get("entity_id"), a.get("service_data") or {}) for a in s["actions"]]) for s in schedule["timeslots"]])


def next_due(found):
    """When a schedule that is on is due next. The Scheduler doesn't look at conditions here, so it may not run then."""
    times = [datetime.fromisoformat(s["timestamps"][s["next_entries"][0]]) for s in found
             if s.get("enabled") and s.get("next_entries") and s.get("timestamps")]
    return min(times, default=None)


def sun(hass):
    def when(which, day):
        return get_astral_event_date(hass, which, day) or datetime.combine(day, USUAL_SUN[which], dt_util.get_default_time_zone())
    return when


def devices_of(hass, entry):
    """A function for guard_rules.py: entity ID -> the entities of the Switcher devices that it switches. A group is all its
    members, and an AC or a boiler is always this integration's switch. A shutter is never in it: it mustn't move by itself
    while someone may be in the doorway."""
    registry, found = er.async_get(hass), entry.runtime_data

    def of(entity_id, seen=()):
        entity, state = registry.async_get(entity_id), hass.states.get(entity_id)
        members = state.attributes.get(ATTR_ENTITY_ID) if state else None
        if isinstance(members, (list, tuple)):
            return list(dict.fromkeys(d for m in members if m not in (*seen, entity_id) for d in of(m, (*seen, entity_id))))
        if entity is None or entity.platform not in (SWITCHER, DOMAIN):
            return []
        switcher = switcher_id(hass, entity_id)
        if own := found.switches.get(switcher) or found.boilers.get(switcher):
            return [own.entity_id] if own.entity_id else []
        return [entity_id] if entity.domain in ("light", "switch") else []

    return of


class Once:
    """The schedules for one day only, noted once a minute: the Scheduler deletes them after they ran."""

    def __init__(self, care):
        self.care, self.saved = care, care.saved.setdefault("once", {})

    def seen(self):
        listed = schedules(self.care.hass) or []
        return guard_rules.once(self.saved, dt_util.utcnow(), dt_util.get_default_time_zone(), sun(self.care.hass), listed)

    async def async_tick(self, _now):
        if schedules(self.care.hass) is not None and (seen := self.seen()) != self.saved:
            self.saved.clear()
            self.saved.update(deepcopy(seen))
            self.care.save()


def asked(hass, entry):
    """What guard_rules.window takes after the day, and what wanted() and due() take after the time; None without a Scheduler"""
    listed = schedules(hass)
    if listed is None:
        return None
    there = {s["schedule_id"] for s in listed}
    gone = [s for i, s in entry.runtime_data.care.once.seen().items() if i not in there]
    return dt_util.get_default_time_zone(), sun(hass), [*listed, *gone], entity_ids(hass, entry), devices_of(hass, entry)


def wanted(hass, entry, now):
    args = asked(hass, entry)
    return guard_rules.wanted(entry.runtime_data.days.saved, now, *args) if args else ({}, [])


def due(hass, entry, after, now):
    args = asked(hass, entry)
    return guard_rules.due(entry.runtime_data.days.saved, after, now, *args) if args else {}


def upcoming(hass, entry, now):
    args = asked(hass, entry)
    return guard_rules.upcoming(entry.runtime_data.days.saved, now, *args) if args else ({}, {})


def window(hass, entry, day):
    return guard_rules.window(entry.runtime_data.days.saved, day, dt_util.get_default_time_zone(), sun(hass))
