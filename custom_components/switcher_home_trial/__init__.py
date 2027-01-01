"""Sets up a home with Switcher lights and Breeze ACs, on top of Home Assistant's own Switcher integration."""

import os
from dataclasses import dataclass, field

import probatio

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.switch import DOMAIN as SWITCH
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, service
from homeassistant.loader import async_get_integration

from . import ac_commands, ac_settings, panels, setup_page
from .care import Care, async_forget as async_forget_care, async_setup as async_setup_care
from .const import CONF_NEW, DOMAIN, HAS_SETTINGS, SERVICE_TURN_ON_WITH
from .days import Days, async_forget as async_forget_days
from .remote import async_setup as async_setup_remote

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.CALENDAR, Platform.CONVERSATION, Platform.SELECT, Platform.SENSOR, Platform.SWITCH]
SERVED = f"{DOMAIN}_served"


# What is left out is the AC's own setting
TURN_ON_WITH = {
    probatio.Optional("mode"): probatio.In(list(ac_settings.MODES)),
    probatio.Optional("temperature"): probatio.All(
        probatio.Coerce(int), probatio.Range(min=ac_commands.MIN_TEMP, max=ac_commands.MAX_TEMP)),
    probatio.Optional("fan"): probatio.In(list(ac_settings.FANS)),
    probatio.Optional("swing"): cv.boolean,
}


@dataclass
class Found:
    """The days, and the ACs and boilers found so far, by Switcher device ID."""

    days: Days
    switches: dict = field(default_factory=dict)   # of the ACs
    boilers: dict = field(default_factory=dict)
    unusable: dict = field(default_factory=dict)   # why there is no switch (ac_commands.why_unusable)
    care: Care | None = None


async def async_setup(hass: HomeAssistant, config) -> bool:
    service.async_register_platform_entity_service(
        hass, DOMAIN, SERVICE_TURN_ON_WITH, entity_domain=SWITCH, schema=TURN_ON_WITH, func="async_turn_on_with",
        required_features=[HAS_SETTINGS])
    setup_page.async_setup(hass)
    panels.async_setup(hass)
    async_setup_care(hass)
    async_setup_remote(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    days = Days(hass)
    await days.async_load()
    entry.runtime_data = Found(days, care=Care(hass, entry))
    await entry.runtime_data.care.async_load()
    entry.async_on_unload(days.async_follow_the_clock())
    files = await _serve_files(hass)
    cards = f"{files}/home-cards.js"
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    add_extra_js_url(hass, cards)
    entry.async_on_unload(lambda: remove_extra_js_url(hass, cards))
    await panels.async_show(hass, files)
    if CONF_NEW in entry.data:   # only once: whoever goes back to another first page keeps it
        await panels.async_choose_first(hass)
        hass.config_entries.async_update_entry(entry, data={})
    entry.runtime_data.care.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.disabled_by:
        await panels.async_forget_first(hass)
        panels.async_hide(hass)
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.care.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await panels.async_forget_first(hass)
    panels.async_hide(hass)
    await setup_page.async_forget(hass)
    await async_forget_days(hass)
    await async_forget_care(hass)


async def _serve_files(hass: HomeAssistant) -> str:
    """The address of the cards and the pages. The version is in the path, not after a "?", so the files they import
    are new too after an update, and browsers may keep them."""
    version = (await async_get_integration(hass, DOMAIN)).version
    path = f"/{DOMAIN}/{version}"
    served = hass.data.setdefault(SERVED, set())
    if path not in served:   # a path can be added only once per start
        served.add(path)
        await hass.http.async_register_static_paths(
            [StaticPathConfig(path, os.path.join(os.path.dirname(__file__), "www"), cache_headers=True)])
    return path
