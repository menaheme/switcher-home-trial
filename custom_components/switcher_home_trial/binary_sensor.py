"""One sensor for each kind of day, one for either kind of holy day and one for either eve: for automations and conditions.
And one for whether the guard is on duty.
"""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import day_kinds
from .const import SIGNAL_GUARD
from .days import DayEntity

PARALLEL_UPDATES = 0
HOLY_DAY = "holy_day"
SENSORS = {   # the kinds of day it is on for, and its icon
    day_kinds.SHABBAT_EVE: ([day_kinds.SHABBAT_EVE], "mdi:weather-sunset"),
    day_kinds.SHABBAT: ([day_kinds.SHABBAT], "mdi:candle"),
    day_kinds.HOLIDAY_EVE: ([day_kinds.HOLIDAY_EVE], "mdi:weather-sunset-down"),
    day_kinds.HOLIDAY: ([day_kinds.HOLIDAY], "mdi:star-david"),
    HOLY_DAY: (day_kinds.HOLY, "mdi:candle"),
    "holy_day_eve": (day_kinds.AFTER_EVE, "mdi:weather-sunset"),
}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([*(DayIs(entry, key, *SENSORS[key]) for key in SENSORS), OnDuty(entry)])


class DayIs(DayEntity, BinarySensorEntity):
    def __init__(self, entry, key, kinds, icon):
        super().__init__(entry, key, icon)
        self._kinds = kinds

    @property
    def is_on(self):
        return day_kinds.kind(self.days.saved, self.days.today) in self._kinds

    @property
    def extra_state_attributes(self):
        if self.translation_key != HOLY_DAY:
            return None
        saved, today = self.days.saved, self.days.today
        return {"reason": day_kinds.reason(saved, today), "tomorrow_holy": day_kinds.kind(saved, today + day_kinds.DAY) in day_kinds.HOLY}


class OnDuty(DayEntity, BinarySensorEntity):
    """On from sunset on the eve until the holy day is over, when the guard watches or corrects. Which devices aren't as their
    schedules left them is in it too."""

    def __init__(self, entry):
        super().__init__(entry, "guard_on_duty", "mdi:shield-home")
        self._guard = entry.runtime_data.care.guard

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_GUARD, self.async_write_ha_state))

    @property
    def is_on(self):
        return self._guard.on_duty

    @property
    def extra_state_attributes(self):
        window = self._guard.window
        return {"choice": self._guard.choice, "start": window and window.start, "end": window and window.end,
                "wrong": self._guard.wrong, "left_alone": sorted({w["entity_id"] for w in self._guard.warnings if w["code"] == "not_understood"})}
