"""Looks after the home once a minute: the guard, what the owner is alerted to, updates, and whether the home can still
be reached from outside. And the setup page's step where these are chosen; its commands are for administrators only.
"""

import logging
from datetime import timedelta
from uuid import uuid4

import probatio

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import guard_steps, timings
from .alerts import Alerts, dismiss_all
from .const import (
    CONF_GUARD, CONF_PHONES, CONF_SENSORS, CONF_UPDATES, DOMAIN, GUARD_CHOICES, SENSOR_KINDS, SIGNAL_GUARD, SIGNAL_UPDATES, UPDATES_CHOICES)
from .guard import Guard
from .names import shown_name
from .remote import Remote
from .updates import Updates
from .watches import Watches

BOOT = f"{DOMAIN}_boot"
SAVE_DELAY = 10                     # seconds
SETTLES = timedelta(minutes=3)      # after a start, until the devices are found
WAIT_FOR_START = ("guard", "watches", "remote")


def _store(hass):
    return Store(hass, 1, f"{DOMAIN}.care")


async def async_forget(hass: HomeAssistant) -> None:
    store = _store(hass)
    dismiss_all(hass, await store.async_load() or {})
    await store.async_remove()


@callback
def async_choose(hass, entry, **options):
    """Saves choices in the integration's options, and shows them"""
    hass.config_entries.async_update_entry(entry, options={**entry.options, **options})
    async_dispatcher_send(hass, SIGNAL_GUARD)
    async_dispatcher_send(hass, SIGNAL_UPDATES)


class Care:
    logger = logging.getLogger(__name__)

    def __init__(self, hass, entry):
        self.hass, self.entry = hass, entry
        # Of this run of Home Assistant, also after the integration was reloaded
        self.boot = hass.data.setdefault(BOOT, {"id": uuid4().hex, "at": dt_util.utcnow()})
        self._store = _store(hass)
        self._busy = set()
        self._began = None

    async def async_load(self):
        self.saved = await self._store.async_load() or {}
        self.once = timings.Once(self)
        self.guard, self.alerts, self.updates, self.watches = Guard(self), Alerts(self), Updates(self), Watches(self)
        self.remote = Remote(self)

    @callback
    def async_start(self):
        """Once Home Assistant has started. Until the integration is unloaded."""
        @callback
        def begin(_hass):
            self._began = dt_util.utcnow()
            self.alerts.async_restore()
            self.remote.async_resume()
            self.entry.async_on_unload(async_track_time_change(self.hass, self._tick, second=30))

        self.entry.async_on_unload(async_at_started(self.hass, begin))

    async def async_stop(self):
        await self.async_save_now()

    @property
    def hebrew(self):
        return self.hass.config.language == "he"

    def name(self, entity_id):
        return shown_name(self.hass, entity_id)

    @callback
    def save(self):
        self._store.async_delay_save(lambda: self.saved, SAVE_DELAY)

    async def async_save_now(self):
        await self._store.async_save(self.saved)

    @callback
    def _tick(self, _now):
        now = dt_util.utcnow()
        for name in ("once", "guard", "watches", "alerts", "updates", "remote"):
            if name not in self._busy and (now - self._began >= SETTLES or name not in WAIT_FOR_START):
                self.entry.async_create_background_task(self.hass, self._run(name, now), f"{DOMAIN} {name}")

    async def _run(self, name, now):
        """Each by itself: a fault in one doesn't stop the others, and one that takes long isn't started again"""
        self._busy.add(name)
        try:
            await getattr(self, name).async_tick(now)
        except Exception:
            self.logger.exception("Looking after the home failed: %s", name)
        finally:
            self._busy.discard(name)

    def overview(self):
        """For the setup page"""
        now = dt_util.utcnow()
        window, kept, warnings = self.guard.next(now)
        saved = self.alerts.saved
        return {
            "guard": {
                "choice": self.guard.choice, "on_duty": self.guard.on_duty, "start": window and window.start.isoformat(),
                "end": window and window.end.isoformat(), "kept": sorted(kept), "warnings": warnings,
                "found": guard_steps.episodes(self.guard.saved["log"])[-10:],
            },
            "phones": {"there": self.alerts.phones_there(), "chosen": self.alerts.phones},
            "updates": {"choice": self.updates.choice, "waiting": self.updates.plans, "why": self.updates.why, "current": self.updates.saved["current"],
                        "log": self.updates.saved["log"][-10:]},
            "alerts": {"open": list(saved["open"].values()), "told": saved["told"][-10:]},
            "sensors": self.entry.options.get(CONF_SENSORS, {}),
        }


@callback
def async_setup(hass: HomeAssistant) -> None:
    for command in (ws_get, ws_save, ws_test):
        websocket_api.async_register_command(hass, command)


def _care(hass, connection, msg):
    entry = next(iter(hass.config_entries.async_loaded_entries(DOMAIN)), None)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "The integration isn't running")
        return None
    return entry.runtime_data.care


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/care/get"})
@websocket_api.require_admin
@callback
def ws_get(hass, connection, msg):
    if care := _care(hass, connection, msg):
        connection.send_result(msg["id"], care.overview())


@websocket_api.websocket_command({
    probatio.Required("type"): f"{DOMAIN}/care/save",
    probatio.Optional(CONF_GUARD): probatio.In(GUARD_CHOICES),
    probatio.Optional(CONF_UPDATES): probatio.In(UPDATES_CHOICES),
    probatio.Optional(CONF_PHONES): [str],   # every chosen one
    probatio.Optional(CONF_SENSORS): {str: probatio.In(SENSOR_KINDS)},   # every one that was decided on
})
@websocket_api.require_admin
@callback
def ws_save(hass, connection, msg):
    if care := _care(hass, connection, msg):
        async_choose(hass, care.entry, **{key: msg[key] for key in (CONF_GUARD, CONF_UPDATES, CONF_PHONES, CONF_SENSORS) if key in msg})
        connection.send_result(msg["id"], care.overview())


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/care/test", probatio.Required(CONF_PHONES): [str]})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_test(hass, connection, msg):
    """Answers with the phones that it couldn't be sent to"""
    if care := _care(hass, connection, msg):
        connection.send_result(msg["id"], {"failed": await care.alerts.async_test(msg[CONF_PHONES])})
