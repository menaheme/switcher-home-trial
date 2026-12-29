"""What kind of day today is, midnight to midnight."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from . import day_kinds
from .days import DayEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([DayType(entry)])


class DayType(DayEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(day_kinds.KINDS)

    def __init__(self, entry):
        super().__init__(entry, "day_type", "mdi:calendar-star")

    @property
    def native_value(self):
        return day_kinds.kind(self.days.saved, self.days.today)

    @property
    def extra_state_attributes(self):
        """What tomorrow will be, and whether someone chose what today is."""
        saved, today = self.days.saved, self.days.today
        return {"tomorrow": day_kinds.kind(saved, today + day_kinds.DAY), "manual": day_kinds.chosen(saved, today) != day_kinds.AUTO}
