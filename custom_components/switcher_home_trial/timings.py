"""What the guard, the alerts and the updates ask Home Assistant: the schedules, which devices they switch, and the sun."""

from datetime import datetime, time

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from . import guard_rules
from .const import DOMAIN, SWITCHER
from .days import entity_ids
from .switch import switcher_id

SCHEDULER = "scheduler"
USUAL_SUN = {"sunrise": time(6), "sunset": time(18)}   # where the sun doesn't rise or set that day


def schedules(hass: HomeAssistant) -> list | None:
    """As the Scheduler lists them for its card, or None when it isn't running."""
    coordinator = hass.data.get(SCHEDULER, {}).get("coordinator")
    if coordinator is None:
        return None
    return [s for s in coordinator.async_get_schedules() if s.get("schedule_id") and s.get("timeslots")]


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


def asked(hass, entry):
    """What guard_rules.window takes after the day, and what wanted() and due() take after the time; None without a Scheduler"""
    listed = schedules(hass)
    if listed is None:
        return None
    return dt_util.get_default_time_zone(), sun(hass), listed, entity_ids(hass, entry), devices_of(hass, entry)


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
