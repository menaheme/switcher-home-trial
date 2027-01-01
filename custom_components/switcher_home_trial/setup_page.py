"""The setup page's side in Home Assistant: what it remembers, finding a lamp by switching it, and AC groups.

Remembered is only what can't be read from Home Assistant: which devices were confirmed, what each AC did when it was
checked, which suggestions were declined, whose timings in the Switcher app are off, and which alias of a room is its name in the
other language (names.py). Rooms, names and light groups are Home Assistant's own; the page
(www/setup.js) reads and changes them there. AC groups are in this integration's options. Every command here is for administrators only.
"""

import asyncio
from uuid import uuid4

import probatio

from homeassistant.components import websocket_api
from homeassistant.const import ATTR_ENTITY_ID, CONF_ID, CONF_NAME, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from . import ac_settings
from .const import CONF_GROUPS, CONF_SEASON, DOMAIN, SWITCHER
from .names import second_names, second_rooms, set_second_name, set_second_room
from .switch import group_id, switcher_id

PAGE = f"{DOMAIN}_setup"
CHECKS = ("on", "temperature", "off")
REST_S = 10       # between two switches of a light
FOLLOW_S = 6      # how long a linked light may take to report
RETURN_S = 60     # how long to wait for a light that disconnected before it was switched back


@callback
def async_setup(hass: HomeAssistant) -> None:
    hass.data[PAGE] = SetupPage(hass)
    for command in (ws_get, ws_save, ws_flash, ws_group):
        websocket_api.async_register_command(hass, command)


async def async_forget(hass: HomeAssistant) -> None:
    await _page(hass).forget()


@callback
def _page(hass):
    """Made here when the integration is removed without having been set up."""
    return hass.data.get(PAGE) or SetupPage(hass)


async def async_known(hass: HomeAssistant) -> dict:
    """What is remembered, for diagnostics.py. Without names"""
    return {key: value for key, value in (await _page(hass).known()).items() if key != "room_names"}


async def async_names(hass: HomeAssistant) -> dict:
    """The names in the other language"""
    return {"names": second_names(hass), "rooms": second_rooms(hass, (await _page(hass).known())["room_names"])}


class NotNow(HomeAssistantError):
    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


class SetupPage:
    def __init__(self, hass):
        self.hass = hass
        self._store = Store(hass, 1, f"{DOMAIN}.setup")
        self._lock = asyncio.Lock()
        self._saved = None
        self._flashing = False

    async def _load(self):
        if self._saved is None:
            self._saved = {"devices": [], "acs": {}, "skipped": [], "live": [], "room_names": {}, **(await self._store.async_load() or {})}
        return self._saved

    async def save(self, change, acs):
        """`change` replaces whole lists; `acs` only the results of the ACs in it."""
        async with self._lock:
            saved = await self._load()
            self._saved = {**saved, **change, "acs": {**saved["acs"], **acs}}
            await self._store.async_save(self._saved)

    async def name(self, names, rooms):
        """In the other language, by entity and by area. An empty one is forgotten."""
        for entity_id, text in names.items():
            set_second_name(self.hass, entity_id, text.strip())
        if rooms:
            chosen = (await self.known())["room_names"]
            for area_id, text in rooms.items():
                set_second_room(self.hass, area_id, text.strip(), chosen)
            chosen = {**chosen, **{area_id: text.strip() for area_id, text in rooms.items()}}
            await self.save({"room_names": {area_id: text for area_id, text in chosen.items() if text}}, {})

    async def forget(self):
        async with self._lock:
            self._saved = None
            await self._store.async_remove()

    async def known(self):
        async with self._lock:
            return await self._load()

    async def get(self):
        saved = await self.known()
        entry = next(iter(self.hass.config_entries.async_loaded_entries(DOMAIN)), None)
        acs, without_codes = {}, set(entry.runtime_data.unusable) if entry else set()
        for entity in er.async_get(self.hass).entities.values() if entry else ():
            if entity.platform == SWITCHER and entity.domain == "climate":
                device_id = switcher_id(self.hass, entity.entity_id)
                without_codes.discard(device_id)
                ac = entry.runtime_data.switches.get(device_id)
                season = entry.options.get(CONF_SEASON, ac_settings.COOL)
                acs[entity.entity_id] = {
                    "unusable": entry.runtime_data.unusable.get(device_id),
                    "other_temperature": ac_settings.other_temperature(ac.remote, ac.setting, season) if ac and ac.remote else None,
                    "checked": saved["acs"].get(device_id, {}),
                }
        # Home Assistant makes no climate entity for an AC whose remote has no codes, so the page gets the device
        registry = dr.async_get(self.hass)
        found = [d for e in self.hass.config_entries.async_entries(SWITCHER) for d in dr.async_entries_for_config_entry(registry, e.entry_id)]
        devices = [d.id for d in found if {i for kind, i in d.identifiers if kind == SWITCHER} & without_codes]
        version = str((await async_get_integration(self.hass, DOMAIN)).version)   # of the page that belongs to it
        return {"version": version, "loaded": entry is not None, "devices": saved["devices"], "skipped": saved["skipped"], "live": saved["live"], "acs": acs, "without_codes": devices, **await async_names(self.hass)}

    async def flash(self, entity_id, context):
        """Switch a light, wait, and switch it back. Returns the other Switcher lights that did the same: they are
        probably wall switches of the same lamp."""
        lights = [e.entity_id for e in er.async_get(self.hass).entities.values() if e.platform == SWITCHER and e.domain == "light"]
        if entity_id not in lights:
            raise NotNow("not_found", f"{entity_id} isn't a Switcher light")
        if self._flashing:
            raise NotNow("busy", "Another light is being switched")
        self._flashing = True
        try:
            while (left := REST_S - (dt_util.utcnow() - self._connected(entity_id).last_changed).total_seconds()) > 0:
                await asyncio.sleep(left)
            others = [i for i in lights if i != entity_id]
            was, before = self._connected(entity_id).state, self._states(others)
            try:
                await self._switch(entity_id, STATE_ON if was == STATE_OFF else STATE_OFF, context)
                await asyncio.sleep(REST_S)
                during = self._states(others)
            finally:   # also when switching it failed half way
                await self._switch_back(entity_id, was, context)
            followed = {i: before[i] for i in others if {before[i], during[i]} == {STATE_ON, STATE_OFF}}
            for _ in range(FOLLOW_S if followed else 0):
                if self._states(followed) == followed:
                    break
                await asyncio.sleep(1)
            after = self._states(followed)
            return [i for i in followed if after[i] == followed[i]]
        finally:
            self._flashing = False

    def _states(self, entity_ids):
        return {i: state.state if (state := self.hass.states.get(i)) else None for i in entity_ids}

    def _connected(self, entity_id):
        """Its state. An action skips a light that isn't connected without an error, so that is checked first."""
        state = self.hass.states.get(entity_id)
        if state is None or state.state not in (STATE_ON, STATE_OFF):
            raise NotNow("not_connected", f"{entity_id} isn't connected")
        return state

    async def _switch_back(self, entity_id, was, context):
        """Waits for a light that isn't connected, for example while Home Assistant reloads the Switcher integration."""
        for _ in range(RETURN_S):
            try:
                if self._connected(entity_id).state != was:
                    await self._switch(entity_id, was, context)
                return
            except NotNow:
                await asyncio.sleep(1)
        raise NotNow("not_switched_back", f"{entity_id} disconnected before it was switched back. Check whether it should be {was}")

    async def _switch(self, entity_id, to, context):
        await self.hass.services.async_call("light", f"turn_{to}", {ATTR_ENTITY_ID: entity_id}, blocking=True, context=context)


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/setup/get"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    connection.send_result(msg["id"], await _page(hass).get())


@websocket_api.websocket_command({
    probatio.Required("type"): f"{DOMAIN}/setup/save",
    probatio.Optional("devices"): [str],   # every confirmed one, by Home Assistant's device ID
    probatio.Optional("skipped"): [str],   # every declined suggestion
    probatio.Optional("live"): [str],      # every device whose timings in the Switcher app are off
    probatio.Optional("names"): {str: str},   # {entity: its name in the other language}, only the changed ones
    probatio.Optional("rooms"): {str: str},   # and of areas
    probatio.Optional("ac"): {probatio.Required(ATTR_ENTITY_ID): str,
                              probatio.Required("checked"): {probatio.Optional(check): bool for check in CHECKS}},
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save(hass, connection, msg):
    page, acs = _page(hass), {}
    if "ac" in msg:
        device_id = switcher_id(hass, msg["ac"][ATTR_ENTITY_ID])
        if device_id is None:
            connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Not a Switcher device")
            return
        acs[device_id] = msg["ac"]["checked"]
    await page.name(msg.get("names", {}), msg.get("rooms", {}))
    await page.save({key: msg[key] for key in ("devices", "skipped", "live") if key in msg}, acs)
    connection.send_result(msg["id"], await page.get())


@websocket_api.websocket_command({
    probatio.Required("type"): f"{DOMAIN}/setup/flash",
    probatio.Required(ATTR_ENTITY_ID): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_flash(hass, connection, msg):
    """It goes on when the page is closed, so the light is always switched back."""
    try:
        also = await _page(hass).flash(msg[ATTR_ENTITY_ID], connection.context(msg))
    except NotNow as err:
        connection.send_error(msg["id"], err.code, str(err))
    else:
        connection.send_result(msg["id"], {"also": also})


@websocket_api.websocket_command({
    probatio.Required("type"): f"{DOMAIN}/setup/group",
    probatio.Optional("group"): str,   # its entity. Without it a new group is made
    probatio.Optional(CONF_NAME, default=""): str,   # of a new one. Later it's renamed as any entity
    probatio.Required(ATTR_ENTITY_ID): [str],   # its ACs. Without any the group is removed
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_group(hass, connection, msg):
    """Makes, changes or removes an AC group, and answers with its entity once that is there."""
    try:
        entity_id = await _save_group(hass, msg.get("group"), msg[CONF_NAME].strip(), msg[ATTR_ENTITY_ID])
    except NotNow as err:
        connection.send_error(msg["id"], err.code, str(err))
    else:
        connection.send_result(msg["id"], {ATTR_ENTITY_ID: entity_id})


async def _save_group(hass, entity_id, name, acs):
    entry = next(iter(hass.config_entries.async_loaded_entries(DOMAIN)), None)
    if entry is None:
        raise NotNow("not_loaded", "The integration isn't running")
    registry, groups = er.async_get(hass), list(entry.options.get(CONF_GROUPS, []))
    if entity_id is None:
        if not name or not acs:
            raise NotNow("invalid_format", "A new group needs a name and an AC")
        at, group = len(groups), {CONF_ID: uuid4().hex, CONF_NAME: name, ATTR_ENTITY_ID: []}
    else:
        entity = registry.async_get(entity_id)
        at = next((n for n, g in enumerate(groups) if entity and group_id(entry, g) == entity.unique_id), None)
        if at is None:
            raise NotNow("not_found", f"{entity_id} isn't an AC group")
        group = groups[at]
    for ac in acs:
        if ac in group[ATTR_ENTITY_ID]:
            continue
        device_id = switcher_id(hass, ac)
        if not ac.startswith("climate.") or device_id is None or device_id in entry.runtime_data.unusable:
            raise NotNow("invalid_format", f"{ac} isn't an AC that can be controlled")
    groups[at:at + 1] = [{**group, ATTR_ENTITY_ID: list(dict.fromkeys(acs))}] if acs else []
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_GROUPS: groups})
    await hass.config_entries.async_reload(entry.entry_id)
    return registry.async_get_entity_id("switch", DOMAIN, group_id(entry, group))
