"""The pages in the sidebar, whether one of them is the page that Home Assistant opens with, and the one question that the home and timings pages ask: which settings each AC's remote has,
what cooling and heating mean to those that follow the season, which of the coming days are special, what each thermometer measures, and the names in the other language. Everyone may ask it. Everything else on those two pages is read from Home
Assistant itself. The setup page's own commands are in setup_page.py.
"""

import logging
from datetime import timedelta

import probatio

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.loader import async_get_integration

from . import ac_settings, day_kinds
from .const import CONF_SENSORS, DOMAIN
from .setup_page import async_names

_LOGGER = logging.getLogger(__name__)
DAYS_AHEAD = 400   # so the next day of each kind is always in it

HOME = "switcher-home"

# path: (its element, its file, its icon, only for administrators, its titles)
PAGES = {
    HOME: ("switcher-home-trial-home", "home.js", "mdi:home-lightning-bolt-outline", False, {"he": "הבית", "en": "Home"}),
    "switcher-home-timings": ("switcher-home-trial-timings", "timings.js", "mdi:calendar-clock", False, {"he": "תזמונים", "en": "Timings"}),
    "switcher-home-setup": ("switcher-home-trial-setup", "setup.js", "mdi:home-edit-outline", True, {"he": "הגדרת הבית", "en": "Home setup"}),
}


@callback
def async_setup(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_home)


async def async_show(hass: HomeAssistant, files: str) -> None:
    """Add them to the sidebar. One that is there already is left alone, so reloading the integration doesn't close it."""
    for path, (element, file, icon, require_admin, titles) in PAGES.items():
        if not frontend.async_panel_exists(hass, path):
            await panel_custom.async_register_panel(
                hass, path, element, sidebar_title=titles.get(hass.config.language, titles["en"]), sidebar_icon=icon,
                module_url=f"{files}/{file}", require_admin=require_admin)


@callback
def async_hide(hass: HomeAssistant) -> None:
    for path in PAGES:
        frontend.async_remove_panel(hass, path, warn_if_unknown=False)


async def async_choose_first(hass: HomeAssistant) -> None:
    """Home Assistant opens with the home page, for everyone who didn't choose a page. One that was already chosen for everyone stays."""
    try:
        store, settings = await _settings_of_all(hass)
        if not settings.get("default_panel"):
            await store.async_set_item("core", {**settings, "default_panel": HOME})
    except Exception:
        _LOGGER.exception("The home page didn't become the first page. It can be chosen on the setup page")


async def async_forget_first(hass: HomeAssistant) -> None:
    """Home Assistant opens with its own page again, if it opened with one of these. Without that everyone would get a page that isn't there."""
    try:
        store, settings = await _settings_of_all(hass)
        if settings.get("default_panel") in PAGES:
            await store.async_set_item("core", {key: value for key, value in settings.items() if key != "default_panel"})
    except Exception:
        _LOGGER.exception("Home Assistant may still open with a page of this integration. Choose another one in its dashboards' settings")


async def _settings_of_all(hass):
    """Where the first page is kept is Home Assistant's own matter: if that changes, only the two above fail."""
    from homeassistant.components.frontend.storage import async_system_store

    store = await async_system_store(hass)
    return store, store.data.get("core") or {}


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/home"})
@websocket_api.async_response
async def ws_home(hass, connection, msg):
    entry = next(iter(hass.config_entries.async_loaded_entries(DOMAIN)), None)
    connection.send_result(msg["id"], {
        "version": str((await async_get_integration(hass, DOMAIN)).version),
        "acs": {ac.entity_id: _choices(ac.remote) for ac in entry.runtime_data.switches.values() if ac.remote and ac.entity_id} if entry else {},
        "seasonal": {ac.entity_id: {season: ac.setting[season] for season in ac_settings.SEASONS} for ac in entry.runtime_data.switches.values()
                     if ac.remote and ac.entity_id and ac.setting["mode"] == ac_settings.SEASON} if entry else {},
        "days": await hass.async_add_executor_job(_special_days, entry.runtime_data.days) if entry else {},   # 0.1 s
        "sensors": entry.options.get(CONF_SENSORS, {}) if entry else {},
        **await async_names(hass),
    })


def _choices(remote):
    """{mode: what its remote has codes for}. Not every temperature has every fan speed: what can't be sent is refused then."""
    return {mode: {"temperatures": list(has.temperatures), "fans": [name for name, fan in ac_settings.FANS.items() if fan in has.fans]}
            for mode, has in ac_settings.choices_of(remote).items()}


def _special_days(days):
    """{date: kind} from today on, without the regular days"""
    ahead = (days.today + timedelta(days=n) for n in range(DAYS_AHEAD))
    kinds = {day.isoformat(): day_kinds.kind(days.saved, day) for day in ahead}
    return {day: kind for day, kind in kinds.items() if kind != day_kinds.REGULAR}
