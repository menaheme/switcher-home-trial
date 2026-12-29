"""The holidays' calendar. The holidays are computed, so it never runs out; days are added, changed and removed on Home
Assistant's own calendar page. Every event in it makes its days a holiday."""

from datetime import datetime, timedelta
from uuid import uuid4

from homeassistant.components.calendar import (EVENT_DESCRIPTION, EVENT_END, EVENT_LOCATION, EVENT_RRULE, EVENT_START, EVENT_SUMMARY,
                                               CalendarEntity, CalendarEntityFeature, CalendarEvent)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from . import day_kinds
from .days import DayEntity

PARALLEL_UPDATES = 1
AHEAD = timedelta(days=400)   # there is a holiday in it, unless they were all removed
TEXT = {
    "he": {"repeats": "אירוע חוזר לא נתמך כאן. יש להוסיף כל יום בנפרד.", "gone": "האירוע כבר לא נמצא ביומן."},
    "en": {"repeats": "Repeating events aren't supported here. Add each day by itself.", "gone": "This event isn't in the calendar any more."},
}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Holidays(entry)])


class Holidays(DayEntity, CalendarEntity):
    _attr_supported_features = CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.UPDATE_EVENT | CalendarEntityFeature.DELETE_EVENT

    def __init__(self, entry):
        super().__init__(entry, "holidays", "mdi:calendar-star")

    @property
    def event(self):
        """The one now, or the next one."""
        today, now = self.days.today, dt_util.now()
        found = [e for e in self._events(today, today + AHEAD) if _bounds(e)[1] > now]
        return _shown(min(found, key=_bounds)) if found else None

    async def async_get_events(self, hass, start_date, end_date):
        found = self._events(dt_util.as_local(start_date).date(), dt_util.as_local(end_date).date())
        return [_shown(e) for e in found for start, end in [_bounds(e)] if start < end_date and (end > start_date or start >= start_date)]

    async def async_create_event(self, **event):
        await self.days.async_change(added=[*self.days.saved["added"], self._new(event)])

    async def async_delete_event(self, uid, recurrence_id=None, recurrence_range=None):
        await self.days.async_change(**self._without(uid))

    async def async_update_event(self, uid, event, recurrence_id=None, recurrence_range=None):
        """A computed holiday that is changed becomes an added day."""
        left = self._without(uid)
        await self.days.async_change(**{**left, "added": [*left["added"], self._new(event)]})

    def _events(self, first, last):
        return day_kinds.events(self.days.saved, first, last, self.days.hebrew)

    def _new(self, event):
        if event.get(EVENT_RRULE):
            raise HomeAssistantError(self._text("repeats"))
        return {"uid": uuid4().hex, "start": _text_of(event[EVENT_START]), "end": _text_of(event[EVENT_END]), "summary": event[EVENT_SUMMARY],
                "description": event.get(EVENT_DESCRIPTION), "location": event.get(EVENT_LOCATION)}

    def _without(self, uid):
        """What is saved without this event, which may be a computed one."""
        added, removed = self.days.saved["added"], self.days.saved["removed"]
        left = [e for e in added if e["uid"] != uid]
        if len(left) < len(added):
            return {"added": left, "removed": removed}
        if uid in removed or not day_kinds.is_computed(uid):
            raise HomeAssistantError(self._text("gone"))
        return {"added": added, "removed": [*removed, uid]}

    def _text(self, key):
        return TEXT["he" if self.days.hebrew else "en"][key]


def _text_of(when):
    return (dt_util.as_local(when) if isinstance(when, datetime) else when).isoformat()


def _bounds(event):
    """Its start and end as times. Whole days are from midnight to midnight here."""
    return tuple(when if isinstance(when, datetime) else dt_util.start_of_local_day(when) for when in (event.start, event.end))


def _shown(event):
    return CalendarEvent(start=event.start, end=event.end, summary=event.summary, description=event.description, location=event.location, uid=event.uid)
