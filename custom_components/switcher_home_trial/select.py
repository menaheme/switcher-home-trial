"""The season: cooling or heating, one choice for every AC that follows it. Saved in the integration's options."""

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .ac_settings import COOL, SEASONS
from .const import CONF_SEASON, SIGNAL_SEASON

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Season(entry)])


class Season(SelectEntity):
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
