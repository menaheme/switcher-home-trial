"""What is saved about the days, and what their entities share. The rules are in day_kinds.py."""

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import day_kinds
from .const import DOMAIN, SIGNAL_DAYS


def _store(hass):
    return Store(hass, 1, f"{DOMAIN}.days")


async def async_forget(hass: HomeAssistant) -> None:
    await _store(hass).async_remove()


def unique_id(entry, key):
    return f"{entry.entry_id}-{key}"


def entity_ids(hass, entry):
    """{key: entity ID} of the day entities that a schedule can ask"""
    registry, found = er.async_get(hass), {}
    for domain, keys in {"sensor": ["day_type"], "binary_sensor": [*list(day_kinds.KINDS)[1:], "holy_day", "holy_day_eve"]}.items():
        for key in keys:
            if entity_id := registry.async_get_entity_id(domain, DOMAIN, unique_id(entry, key)):
                found[key] = entity_id
    return found


class Days:
    def __init__(self, hass):
        self.hass = hass
        self.saved = day_kinds.NOTHING_SAVED
        self._store = _store(hass)

    async def async_load(self):
        self.saved = {**day_kinds.NOTHING_SAVED, **(await self._store.async_load() or {})}

    @callback
    def async_follow_the_clock(self):
        """At midnight, and every quarter of an hour in case the clock or the time zone was set. Returns what ends it."""
        return async_track_time_change(self.hass, self._tell, minute="/15", second=0)

    @property
    def today(self):
        return dt_util.now().date()

    @property
    def hebrew(self):
        return self.hass.config.language == "he"

    async def async_change(self, **new):
        """The entities show it at once; it is saved after that."""
        self.saved = {**self.saved, **new}
        self._tell()
        await self._store.async_save(self.saved)

    @callback
    def _tell(self, _now=None):
        async_dispatcher_send(self.hass, SIGNAL_DAYS)


class DayEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry, key, icon):
        self.days = entry.runtime_data.days
        self._attr_translation_key = key
        self._attr_unique_id = unique_id(entry, key)
        self._attr_icon = icon
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, "days")}, translation_key="days", entry_type=DeviceEntryType.SERVICE)

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_DAYS, self.async_write_ha_state))
