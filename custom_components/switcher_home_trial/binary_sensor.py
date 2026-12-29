"""One sensor for each kind of day, one for either kind of holy day and one for either eve: for automations and conditions."""

from homeassistant.components.binary_sensor import BinarySensorEntity

from . import day_kinds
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
    async_add_entities(DayIs(entry, key, *SENSORS[key]) for key in SENSORS)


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
