"""The timing that a sentence asks for: plan() makes it from what voice_timing.py understood, again() looks at it once more just
before it is saved, and schedule() is the Scheduler's schedule, as the timings page writes one (www/timing-model.js, write).

`now` is a local time, and `sun("sunset", day)` an aware one. When it can't be made, the answer is why: a key of
voice_texts.SAID. No Home Assistant here; timings.async_add saves it.
"""

from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta

from .const import DOMAIN, SERVICE_TURN_ON_WITH
from .voice_rules import BOILER, COVER, ON, OPEN
from .voice_timing import AS_WEEKDAY, CLOCK, DAY, EVERY, HOLIDAY, KINDS, SHABBAT, WAIT, WEEK, At

AHEAD = timedelta(minutes=2)       # a time that is nearer isn't taken: there has to be time to say yes
AT_LEAST = timedelta(minutes=1)    # and to save it. The Scheduler runs one whose minute has begun, even while it is off
AFTER_SLOT = timedelta(minutes=11)
CLOSE = 2                          # minutes between two times
FARTHEST = 720                     # minutes from the sun, as on the page
RETRY, FAR = 10, 240               # as in timing-model.js
SOLSTICES = (6, 21), (12, 21)


@dataclass(frozen=True)
class Plan:
    verb: str
    times: tuple                   # ((whether it is the verb's own time and not "turn it off", At), ...)
    days: tuple = ()               # of WEEK or of KINDS, in their order; none when it is for once
    not_holy: bool = False
    once: date | None = None       # its day, when it is for once
    start: date | None = None      # the first day, when it can't be today: it is one of its times now
    overnight: bool = False        # it is turned off on the next day
    by_itself: int | None = None   # minutes, after which a boiler turns itself off
    cut: bool = False              # that is less than was asked for

    @property
    def plain(self):
        """Every day, whatever day it is"""
        return set(self.days) == set(WEEK) and not self.not_holy


def plan(do, when, now, sun, limit=None):
    """`limit`: after how many minutes a boiler turns itself off"""
    at, day = when.at, None
    if at.base == WAIT:
        if timedelta(minutes=at.minutes) < AHEAD:
            return "too_soon"
        then = (now.astimezone(UTC) + timedelta(minutes=at.minutes, seconds=59)).astimezone(now.tzinfo)
        at, day = At(CLOCK, then.hour * 60 + then.minute), then.date()
    elif when.often != EVERY:
        day = _date(when, at, now, sun)
        if isinstance(day, str):
            return day
    days = tuple(d for d in (*WEEK, *KINDS) if d in when.days) if day is None else ()
    made = Plan(do.verb, ((True, at),), days, when.not_holy and day is None, day)
    dates = [day] if day else [now.date(), *(date(now.year, *d) for d in SOLSTICES)]
    if any(not 0 <= _raw(at, d, now, sun) < DAY for d in dates) or abs(at.minutes) > FARTHEST and at.base != CLOCK:
        return "sun_far"
    made = _until(made, when, dates, now, sun, limit if do.things[0].family == BOILER and do.verb == ON else None)
    return made if isinstance(made, str) or day else replace(made, start=_start(made, now, sun))


def again(made, now, sun):
    if made.once:
        return "past" if _moment(made.times[0][1], made.once, now, sun) - now < AT_LEAST else made
    return replace(made, start=_start(made, now, sun))


def _date(when, at, now, sun):
    """The day of a timing for once"""
    today = now.date()
    if when.offset is not None:
        day = today + timedelta(when.offset)
        left = _moment(at, day, now, sun) - now
        if left < timedelta() and when.offset == 0 and when.tonight and at.base == CLOCK and at.minutes < 360:
            return day + timedelta(1)              # "tonight at one"
        return "past" if left < timedelta() else "too_soon" if left < AHEAD else day
    weekdays = {AS_WEEKDAY.get(d, d) for d in when.days}
    for n in range(when.after_today, 9):
        day = today + timedelta(n)
        if weekdays and _weekday(day) not in weekdays:
            continue
        left = _moment(at, day, now, sun) - now
        if left >= AHEAD:
            return day
        if left > timedelta():
            return "too_soon"
    return "days"                                  # the next holiday isn't looked for


def _until(made, when, dates, now, sun, limit):
    """With the time to turn it off"""
    at, until = made.times[0][1], when.until
    asked = when.minutes
    if until is None and (asked is None or limit and asked >= limit):
        return replace(made, by_itself=limit, cut=bool(limit and asked and asked > limit))
    if until is None:
        if asked >= DAY:
            return "too_long"
        until = At(at.base, at.minutes + asked)
    if until.base == CLOCK:
        until = At(CLOCK, until.minutes % DAY)
        if until.minutes == 0 and not made.plain:
            until = At(CLOCK, DAY - 1)             # at midnight it is the next day, and maybe not one of its days
    elif abs(until.minutes) > FARTHEST:
        return "sun_far"
    starts, ends = ([_raw(t, d, now, sun) for d in dates] for t in (at, until))
    spans = [(end - start) % DAY for start, end in zip(starts, ends)]
    if min(spans) < CLOSE:
        return "close"
    if max(spans) - min(spans) > FARTHEST:
        return "sun_moves"                         # in a part of the year it would be turned off first
    if limit and min(spans) >= limit:
        return replace(made, by_itself=limit, cut=max(spans) > limit)
    if any(end < 0 for end in ends):
        return "sun_far"
    overnight = any(start + span >= DAY for start, span in zip(starts, spans))
    if overnight and not (made.plain and max(ends) < DAY):    # a time by the sun stays on its day
        return "midnight"
    cut = bool(limit and max(spans) > limit)
    return replace(made, times=(*made.times, (False, until)), overnight=overnight, by_itself=limit if cut else None, cut=cut)


def _start(made, now, sun):
    """A schedule that is turned on inside one of its times runs at once"""
    near = [now.date() + timedelta(n + 1) for n in (0, 1) for _, at in made.times
            if (made.days[0] in KINDS or _weekday(now.date() + timedelta(n)) in made.days)
            and -AT_LEAST <= now - _moment(at, now.date() + timedelta(n), now, sun) <= AFTER_SLOT]
    return max(near, default=None)


def _weekday(day):
    return WEEK[(day.weekday() + 1) % 7]


def _raw(at, day, now, sun):
    """Minutes from the start of the day; by the sun it can be outside the day"""
    if at.base == CLOCK:
        return at.minutes
    local = sun(at.base, day).astimezone(now.tzinfo)
    return local.hour * 60 + local.minute + at.minutes


def _moment(at, day, now, sun):
    if at.base == CLOCK:
        return datetime.combine(day, time(at.minutes // 60, at.minutes % 60), now.tzinfo)
    return sun(at.base, day) + timedelta(minutes=at.minutes)


# --- the Scheduler's schedule ---

def needs_day_type(made):
    return made.not_holy or bool(made.days) and made.days[0] in KINDS


def schedule(made, entity_ids, name, settings, day_type, now, sun):
    """`day_type`: the entity that says what kind of day it is. Each device has an action of its own, so that one that isn't
    connected doesn't hold up the others."""
    today = now.date()
    times = sorted(made.times, key=lambda t: _raw(t[1], today, now, sun) % DAY)
    conditions, how = _conditions(made, day_type)
    slots = []
    for first, at in times:
        start = _text(at)
        actions = [{"service": _service(entity_id, made.verb if first else "off", settings if first else {}), "entity_id": entity_id,
                    "service_data": dict(settings) if first and made.verb == ON else {}} for entity_id in entity_ids]
        # The day entities change at midnight, so a time that asks them can't be then
        slots.append({"start": "00:00:10" if start == "00:00:00" and conditions else start, "stop": _stop(at, times, today, now, sun),
                      "conditions": [dict(c) for c in conditions], "condition_type": how, "track_conditions": False, "actions": actions})
    all_days = made.once or made.days[0] in KINDS or len(made.days) == 7
    return {"name": name, "weekdays": ["daily"] if all_days else list(made.days), "timeslots": slots, "repeat_type": "single" if made.once else "repeat",
            "start_date": (made.once or made.start) and (made.once or made.start).isoformat(), "end_date": made.once and made.once.isoformat()}


def _service(entity_id, verb, settings):
    domain = entity_id.split(".")[0]
    if domain == COVER:
        return f"{COVER}.{'open' if verb == OPEN else 'close'}_cover"
    return f"{DOMAIN}.{SERVICE_TURN_ON_WITH}" if verb == ON and settings else f"{domain}.turn_{verb}"


def _conditions(made, day_type):
    if made.not_holy:
        return [{"entity_id": day_type, "attribute": None, "match_type": "not", "value": kind} for kind in (SHABBAT, HOLIDAY)], "and"
    if needs_day_type(made):
        return [{"entity_id": day_type, "attribute": None, "match_type": "is", "value": kind} for kind in made.days], "or"
    return [], None


def _text(at):
    if at.base == CLOCK:
        return f"{at.minutes // 60:02}:{at.minutes % 60:02}:00"
    return f"{at.base}{'-' if at.minutes < 0 else '+'}{abs(at.minutes) // 60:02}:{abs(at.minutes) % 60:02}:00"


def _stop(at, times, today, now, sun):
    """How long it is tried again when the device isn't connected. The Scheduler does that by itself for a single time."""
    start = _raw(at, today, now, sun) % DAY
    others = [other for _, other in times if other is not at]
    near = any((_raw(o, today, now, sun) - start) % DAY < (RETRY + 2 if o.base == at.base else FAR) for o in others)
    if not others or near or start + RETRY >= DAY:
        return None
    return _text(replace(at, minutes=at.minutes + RETRY))
