"""The choices for the whole home: the ACs' season, what today is, and what the guard and the updates do."""

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send

from . import care, day_kinds
from .ac_settings import COOL, SEASONS
from .const import (
    CONF_GUARD, CONF_SEASON, CONF_UPDATES, GUARD_CHOICES, GUARD_WATCH, SIGNAL_GUARD, SIGNAL_SEASON, SIGNAL_UPDATES, UPDATES_CHOICES, UPDATES_TELL)
from .days import DayEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        Season(entry), Today(entry), Choice(entry, CONF_GUARD, GUARD_CHOICES, GUARD_WATCH, SIGNAL_GUARD, "mdi:shield-home"),
        Choice(entry, CONF_UPDATES, UPDATES_CHOICES, UPDATES_TELL, SIGNAL_UPDATES, "mdi:update")])


class Season(SelectEntity):
    """Cooling or heating, one choice for every AC that follows it. Saved in the integration's options."""

    _attr_has_entity_name = True
    _attr_translation_key = "season"
    _attr_should_poll = False
    _attr_icon = "mdi:sun-snowflake-variant"
    _attr_options = list(SEASONS)

    def __init__(self, entry):
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}-season"

    @property
    def current_option(self):
        return self._entry.options.get(CONF_SEASON, COOL)

    async def async_select_option(self, option):
        """Sends nothing to the ACs: it changes what they get the next time they are turned on."""
        self.hass.config_entries.async_update_entry(self._entry, options={**self._entry.options, CONF_SEASON: option})
        self.async_write_ha_state()
        async_dispatcher_send(self.hass, SIGNAL_SEASON)


class Today(DayEntity, SelectEntity):
    """What today is, whatever the calendar says: for a day it doesn't know, or to try a schedule. The next day goes by the
    calendar again, except that after an eve comes its holy day."""

    _attr_options = [day_kinds.AUTO, *day_kinds.KINDS]

    def __init__(self, entry):
        super().__init__(entry, "today", "mdi:calendar-edit")

    @property
    def current_option(self):
        return day_kinds.chosen(self.days.saved, self.days.today)

    async def async_select_option(self, option):
        await self.days.async_change(manual=day_kinds.choose(self.days.saved, self.days.today, option))


class Choice(SelectEntity):
    """One of the integration's options that can be chosen here and on the setup page"""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry, key, options, usual, signal, icon):
        self._entry, self._usual, self._signal = entry, usual, signal
        self._attr_translation_key, self._attr_options, self._attr_icon = key, list(options), icon
        self._attr_unique_id = f"{entry.entry_id}-{key}"

    @property
    def current_option(self):
        return self._entry.options.get(self.translation_key, self._usual)

    async def async_select_option(self, option):
        care.async_choose(self.hass, self._entry, **{self.translation_key: option})

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, self._signal, self.async_write_ha_state))
