"""One on/off switch per Breeze AC, on the same device as its climate entity, and one per AC group.

Everything about an AC (address, ID, key, remote) is taken from Home Assistant's own Switcher integration while it runs,
so nothing is entered twice and a changed IP address is picked up. The commands are ac_commands.py's, never climate.*.
"On" is the AC's own setting (ac_settings.py). An AC whose remote can't turn it on and off gets no switch, but a repair issue.
"""

import asyncio
import logging

from aioswitcher.device import DeviceCategory, DeviceState

from homeassistant.components.switch import SwitchEntity
from homeassistant.components.switcher_kis.const import SIGNAL_DEVICE_ADD
from homeassistant.components.switcher_kis.utils import async_get_breeze_remote
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, CONF_ENTITY_ID, CONF_NAME, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event

from . import ac_commands, ac_settings
from .const import CONF_ACS, CONF_GROUPS, CONF_SEASON, DOMAIN, SIGNAL_SEASON, SWITCHER

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0   # each AC has its own lock

COMMAND_TIMEOUT_S = 30


async def async_setup_entry(hass, entry, async_add_entities):
    acs, unusable = entry.runtime_data.switches, entry.runtime_data.unusable

    async def found(coordinator):
        """A Switcher was found, or the Switcher integration was reloaded and has a new coordinator for it."""
        if coordinator.data.device_type.category is not DeviceCategory.THERMOSTAT:
            return
        if ac := acs.get(coordinator.device_id):
            ac.follow(coordinator)
            return
        acs[coordinator.device_id] = ac = AcSwitch(entry, coordinator)
        ac.remote = await async_get_breeze_remote(hass, coordinator.name, coordinator.data.remote_id)
        issue = f"ac-{coordinator.device_id}"
        if reason := ac_commands.why_unusable(ac.remote):
            del acs[coordinator.device_id]
            unusable[coordinator.device_id] = reason
            ir.async_create_issue(
                hass, DOMAIN, issue, is_fixable=False, severity=ir.IssueSeverity.WARNING, translation_key=f"ac_{reason}",
                translation_placeholders={"name": coordinator.name, "remote": coordinator.data.remote_id})
            return
        unusable.pop(coordinator.device_id, None)
        ir.async_delete_issue(hass, DOMAIN, issue)
        ac.device_entry = dr.async_get(hass).async_get_device_by_identifier(
            (SWITCHER, coordinator.device_id), coordinator.config_entry.entry_id
        )
        async_add_entities([ac])

    @callback
    def forget_issues():
        for device_id in unusable:
            ir.async_delete_issue(hass, DOMAIN, f"ac-{device_id}")

    entry.async_on_unload(forget_issues)
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_DEVICE_ADD, found))
    for switcher in hass.config_entries.async_entries(SWITCHER):
        if switcher.state is ConfigEntryState.LOADED:
            for coordinator in list(switcher.runtime_data.values()):
                await found(coordinator)
    groups = [AcGroup(entry, group) for group in entry.options.get(CONF_GROUPS, [])]
    _forget_removed_groups(hass, entry, {group.unique_id for group in groups})
    async_add_entities(groups)


def _forget_removed_groups(hass, entry, kept):
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id.startswith(_group_id(entry, "")) and entity.unique_id not in kept:
            registry.async_remove(entity.entity_id)


def _group_id(entry, name):
    return f"{entry.entry_id}-group-{name}"


class AcSwitch(SwitchEntity):
    _attr_has_entity_name = True
    _attr_name = None            # the device's name
    _attr_should_poll = False
    _attr_icon = "mdi:air-conditioner"

    def __init__(self, entry, coordinator):
        self.entry = entry
        self.coordinator = coordinator
        self.remote = None
        self._attr_unique_id = coordinator.device_id
        self._lock = asyncio.Lock()
        self._sent = None        # what was just sent, until the Breeze reports
        self._stop_following = None

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_SEASON, self.async_write_ha_state))
        self.follow(self.coordinator)

    async def async_will_remove_from_hass(self):
        if self._stop_following:
            self._stop_following()

    @callback
    def follow(self, coordinator):
        self.coordinator = coordinator
        if self.hass is None:   # not added yet
            return
        if self._stop_following:
            self._stop_following()
        self._stop_following = coordinator.async_add_listener(self._reported)
        self.async_write_ha_state()

    @callback
    def _reported(self):
        self._sent = None
        self.async_write_ha_state()

    @property
    def available(self):
        return self.coordinator.last_update_success

    @property
    def is_on(self):
        return self._sent if self._sent is not None else self.coordinator.data.device_state is DeviceState.ON

    @property
    def setting(self):
        return ac_settings.setting_of(self.remote, self.entry.options.get(CONF_ACS, {}).get(self.coordinator.device_id))

    def _preset(self, **asked):
        return ac_settings.preset(self.remote, self.setting, self.entry.options.get(CONF_SEASON, ac_settings.COOL), **asked)

    @property
    def extra_state_attributes(self):
        """What turning it on sends now."""
        try:
            preset = self._preset()
        except ac_settings.NotPossible:   # it can't do this season
            return {"on_mode": None, "on_temperature": None, "on_fan": None}
        has_temperature = preset.mode in ac_commands.TEMPERATURE_MODES
        return {"on_mode": preset.mode.name.lower(), "on_temperature": preset.temperature if has_temperature else None,
                "on_fan": preset.fan.name.lower()}

    async def async_turn_on(self, **kwargs):
        await self.async_turn_on_with()

    async def async_turn_on_with(self, **asked):
        """`asked` (mode, temperature, fan, swing) is for this once. What is left out is the AC's own setting."""
        try:
            preset = self._preset(**asked)
        except ac_settings.NotPossible as err:
            raise ServiceValidationError(f"{self.coordinator.name}: {err}") from err
        await self._command(preset)

    async def async_turn_off(self, **kwargs):
        await self._command(None)

    async def _command(self, preset):
        """Turn it on with the preset, or off with None."""
        async with self._lock:
            device = self.coordinator.data
            try:
                async with asyncio.timeout(COMMAND_TIMEOUT_S):
                    if preset:
                        await ac_commands.turn_on(device, self.remote, preset)
                    else:
                        await ac_commands.turn_off(device, self.remote)
            except TimeoutError as err:
                raise HomeAssistantError(f"{self.coordinator.name}: no answer from the AC's Switcher") from err
            except (ac_commands.AcCommandError, OSError, RuntimeError) as err:
                raise HomeAssistantError(f"{self.coordinator.name}: {err}") from err
            self._sent = preset is not None
            self.async_write_ha_state()


class AcGroup(SwitchEntity):
    """On when any of its ACs is on. Its ACs are the climate entities in entity_id, as in Home Assistant's own groups.
    Each AC turns on with its own setting."""

    _attr_should_poll = False
    _attr_icon = "mdi:air-conditioner"

    def __init__(self, entry, group):
        self._acs = entry.runtime_data
        self._members = group[CONF_ENTITY_ID]
        self._attr_name = group[CONF_NAME]
        self._attr_unique_id = _group_id(entry, group[CONF_NAME])
        self._attr_extra_state_attributes = {ATTR_ENTITY_ID: self._members}

    async def async_added_to_hass(self):
        self.async_on_remove(async_track_state_change_event(self.hass, self._members, self._changed))

    @callback
    def _changed(self, event):
        self.async_write_ha_state()

    def _known(self):
        states = [s.state for i in self._members if (s := self.hass.states.get(i))]
        return [s for s in states if s not in (STATE_UNAVAILABLE, STATE_UNKNOWN)]

    @property
    def available(self):
        return bool(self._known())

    @property
    def is_on(self):
        return any(s != STATE_OFF for s in self._known())

    async def async_turn_on(self, **kwargs):
        await self.async_turn_on_with()

    async def async_turn_on_with(self, **asked):
        await self._command("async_turn_on_with", **asked)

    async def async_turn_off(self, **kwargs):
        await self._command("async_turn_off")

    async def _command(self, name, **asked):
        """All at once. One that fails doesn't keep the others from switching, but is reported."""
        results = await asyncio.gather(*(self._one(i, name, asked) for i in self._members), return_exceptions=True)
        failed = [r for r in results if isinstance(r, Exception)]
        for err in failed:
            if not isinstance(err, HomeAssistantError):
                _LOGGER.error("%s", self._attr_name, exc_info=err)
        if failed:
            raise HomeAssistantError("; ".join(str(e) for e in failed))

    async def _one(self, entity_id, name, asked):
        entity = er.async_get(self.hass).async_get(entity_id)
        device = entity and entity.device_id and dr.async_get(self.hass).async_get(entity.device_id)
        device_id = next((i for d, i in device.identifiers if d == SWITCHER), None) if device else None
        if device_id in self._acs.unusable:
            raise HomeAssistantError(f"{entity_id} can't be controlled: see Settings > Repairs")
        ac = self._acs.switches.get(device_id)
        if ac is None or not ac.available:
            raise HomeAssistantError(f"{entity_id} isn't connected")
        await getattr(ac, name)(**asked)
