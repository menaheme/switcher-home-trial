"""Which new versions are installed by themselves, after how long, and when a night isn't right for it.

A version waits first, so that others meet its faults. What usually breaks things is left to a person: a new major version of
anything but the operating system, and Home Assistant's monthly version before its first correction. No Home Assistant here;
updates.py asks, and acts.
"""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from . import day_kinds

CORE, OS, HACS, CARD, COMPONENT, PRODUCT = KINDS = "core", "os", "hacs", "card", "component", "product"   # one a night, in this order
NUMBERS = {CORE: r"\d+\.\d+\.\d+", OS: r"\d+\.\d+"}
OTHER_NUMBERS = r"\d+\.\d+(?:\.\d+)?"
WAITS = {CORE: 3, OS: 3, HACS: 7, CARD: 7, COMPONENT: 14, PRODUCT: 7}   # days
NEW_SERIES = timedelta(days=14)
FAILED_RECENTLY = timedelta(days=14)

NIGHT = time(3), time(4, 30)
BEFORE_SCHEDULE = timedelta(minutes=35)
BETWEEN = timedelta(hours=20)


@dataclass(frozen=True)
class Plan:
    at: datetime        # when it has waited long enough
    by_itself: bool     # False: only a person installs it


def numbers(kind, version):
    """(2026, 12, 4), or None for a beta or anything else that isn't a plain version"""
    version = (version or "").removeprefix("v")
    return tuple(map(int, version.split("."))) if re.fullmatch(NUMBERS.get(kind, OTHER_NUMBERS), version) else None


def series(kind, version):
    """What changes when more than corrections are in it: "2026.12" of Home Assistant, "18" of the others"""
    return ".".join(map(str, numbers(kind, version)[:2 if kind == CORE else 1]))


def see(before, kind, version, now):
    """When this version, and its series, were first seen: {"version", "since", "series", "series_since"}. `before` is what
    this returned the last time, or None."""
    if numbers(kind, version) is None or (before and before["version"] == version):
        return before
    now, its = now.isoformat(), series(kind, version)
    return {"version": version, "since": now, "series": its, "series_since": before["series_since"] if before and before["series"] == its else now}


def plan(kind, installed, latest, skipped, seen, failed, now):
    """A Plan, or None when there is nothing to install or not yet anything to say. `failed`: {version: when}, of this kind"""
    old, new = numbers(kind, installed), numbers(kind, latest)
    if not old or not new or new <= old or latest == skipped or not seen or seen["version"] != latest:
        return None
    lately = {version for version, at in failed.items() if now - datetime.fromisoformat(at) < FAILED_RECENTLY}
    at = datetime.fromisoformat(seen["since"]) + timedelta(days=WAITS[kind])
    if series(kind, installed) == series(kind, latest):
        return None if latest in lately else Plan(at, True)
    if kind in (CORE, OS):
        if new[-1] == 0 or lately:
            return None
        return Plan(max(at, datetime.fromisoformat(seen["series_since"]) + NEW_SERIES), True)
    return Plan(max(at, datetime.fromisoformat(seen["since"]) + NEW_SERIES), False)


def why_not_now(now, kinds, on_duty, next_due, backup_at, busy, last):
    """What is in the way of installing something at this local time, or None.

    `kinds` are the kinds of today and the two days after it: someone should have a weekday to notice a fault. `next_due` is
    the next schedule, `backup_at` the next automatic backup, `busy` whether a backup or an update is running, `last` when
    something was installed before."""
    if not NIGHT[0] <= now.time().replace(tzinfo=None) < NIGHT[1]:
        return "hour"
    if on_duty or any(kind in day_kinds.HOLY for kind in kinds):
        return "holy_day"
    if next_due and next_due - now < BEFORE_SCHEDULE:
        return "schedule"
    if busy or (backup_at and timedelta() <= backup_at - now < BEFORE_SCHEDULE):
        return "busy"
    if last and now - last < BETWEEN:
        return "recent"
    return None
