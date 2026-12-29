"""Sets up a home with Switcher lights and Breeze ACs, on top of Home Assistant's own Switcher integration."""

import os

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

PLATFORMS = [Platform.SWITCH]
SERVED = f"{DOMAIN}_served"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    cards = await _serve_cards(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    add_extra_js_url(hass, cards)
    entry.async_on_unload(lambda: remove_extra_js_url(hass, cards))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _serve_cards(hass: HomeAssistant) -> str:
    """The cards' address. The version is in the path, not after a "?", so the files the cards import are new too after
    an update, and browsers may keep them."""
    version = (await async_get_integration(hass, DOMAIN)).version
    path = f"/{DOMAIN}/{version}"
    served = hass.data.setdefault(SERVED, set())
    if path not in served:   # a path can be added only once per start
        served.add(path)
        await hass.http.async_register_static_paths(
            [StaticPathConfig(path, os.path.join(os.path.dirname(__file__), "www"), cache_headers=True)])
    return f"{path}/home-cards.js"
