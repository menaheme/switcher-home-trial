"""One on/off switch per Breeze AC, on the same device as its climate entity, one per AC group, and one per boiler.

Everything about an AC (address, ID, key, remote) is taken from Home Assistant's own Switcher integration while it runs,
so nothing is entered twice and a changed IP address is picked up. The commands are ac_commands.py's, never climate.*.
"On" is the AC's own setting (ac_settings.py). An AC whose remote can't turn it on and off gets no switch, but a repair issue.
A boiler is switched through Home Assistant's own switch for it, and never turned on without a time to turn itself off.
"""

import asyncio
import logging

from aioswitcher.device import DeviceCategory, DeviceState

from homeassistant.components.switch import SwitchEntity
from homeassistant.components.switcher_kis.const import SIGNAL_DEVICE_ADD
from homeassistant.components.switcher_kis.utils import async_get_breeze_remote
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, CONF_ENTITY_ID, CONF_ID, CONF_NAME, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event

from . import ac_commands, ac_settings
from .const import BOILER_MINUTES, CONF_ACS, CONF_BOILERS, CONF_GROUPS, CONF_SEASON, DOMAIN, HAS_SETTINGS, SIGNAL_SEASON, SWITCHER

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0   # each AC has its own lock

COMMAND_TIMEOUT_S = 30
BOILERS = (DeviceCategory.WATER_HEATER, DeviceCategory.HEATER)


async def async_setup_entry(hass, entry, async_add_entities):
    acs, boilers, unusable = entry.runtime_data.switches, entry.runtime_data.boilers, entry.runtime_data.unusable
    issues = set()

    def device_of(coordinator):
        return dr.async_get(hass).async_get_device_by_identifier((SWITCHER, coordinator.device_id), coordinator.config_entry.entry_id)

    async def found(coordinator):
        """A Switcher was found, or the Switcher integration was reloaded and has a new coordinator for it."""
        category = coordinator.data.device_type.category
        if category in BOILERS:
            if boiler := boilers.get(coordinator.device_id):
                boiler.follow(coordinator)
                return
            boilers[coordinator.device_id] = boiler = BoilerSwitch(entry, coordinator)
            boiler.device_entry = device_of(coordinator)
            async_add_entities([boiler])
        if category is not DeviceCategory.THERMOSTAT:
            return
        if ac := acs.get(coordinator.device_id):
            ac.follow(coordinator)
            return
        acs[coordinator.device_id] = ac = AcSwitch(entry, coordinator)
        ac.remote = await async_get_breeze_remote(hass, coordinator.name, coordinator.data.remote_id)
        issue = f"ac-{device_of(coordinator).id}"   # Home Assistant puts it in the diagnostics, so not the Switcher's own ID
        if reason := ac_commands.why_unusable(ac.remote):
            del acs[coordinator.device_id]
            unusable[coordinator.device_id] = reason
            issues.add(issue)
            ir.async_create_issue(
                hass, DOMAIN, issue, is_fixable=False, severity=ir.IssueSeverity.WARNING, translation_key=f"ac_{reason}",
                translation_placeholders={"name": coordinator.name, "remote": coordinator.data.remote_id})
            return
        unusable.pop(coordinator.device_id, None)
        ir.async_delete_issue(hass, DOMAIN, issue)
        ac.device_entry = device_of(coordinator)
        async_add_entities([ac])

    @callback
    def forget_issues():
        for issue in issues:
            ir.async_delete_issue(hass, DOMAIN, issue)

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
        if entity.unique_id.startswith(_group_prefix(entry)) and entity.unique_id not in kept:
            registry.async_remove(entity.entity_id)


def _group_prefix(entry):
    return f"{entry.entry_id}-group-"


def group_id(entry, group):
    """Its entity's unique ID. A group made before version 0.0.6 has only its name."""
    return _group_prefix(entry) + group.get(CONF_ID, group[CONF_NAME])


def switcher_id(hass, entity_id):
    """The Switcher device ID of the device an entity belongs to, or None."""
    entity = er.async_get(hass).async_get(entity_id)
    device = entity and entity.device_id and dr.async_get(hass).async_get(entity.device_id)
    return next((i for d, i in device.identifiers if d == SWITCHER), None) if device else None


class SwitcherSwitch(SwitchEntity):
    """Follows one Switcher, also when the Switcher integration is reloaded."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry, coordinator):
        self.entry = entry
        self.coordinator = coordinator
        self._attr_unique_id = coordinator.device_id
        self._sent = None        # what was just sent, until the Switcher reports
        self._stop_following = None
        self._added = False

    async def async_added_to_hass(self):
        self._added = True
        self.follow(self.coordinator)

    async def async_will_remove_from_hass(self):
        """Also when the Switcher integration is disabled, which disables everything on its devices. Home Assistant sets this
        integration up again half a minute after they are enabled."""
        self._added = False
        self._leave()

    @callback
    def _leave(self):
        if self._stop_following:
            self._stop_following()
            self._stop_following = None

    @callback
    def follow(self, coordinator):
        self.coordinator = coordinator
        if not self._added:
            return
        self._leave()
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


class BoilerSwitch(SwitcherSwitch):
    """Every "on" carries the time after which the Switcher turns itself off, so it does even if Home Assistant has stopped.
    Turning it on again starts that time anew."""

    _attr_translation_key = "boiler"
    _attr_icon = "mdi:water-boiler"

    @property
    def minutes(self):
        return self.entry.options.get(CONF_BOILERS, {}).get(self.coordinator.device_id, BOILER_MINUTES)

    @property
    def extra_state_attributes(self):
        return {"off_after_minutes": self.minutes}

    async def async_turn_on(self, **kwargs):
        await self.async_turn_on_for(self.minutes)

    async def async_turn_on_for(self, minutes):
        """For this once, and never longer than its own time. Returns the minutes that were sent."""
        sent = min(minutes, self.minutes)
        await self._command(True, SWITCHER, "turn_on_with_timer", timer_minutes=sent)
        return sent

    async def async_turn_off(self, **kwargs):
        await self._command(False, "switch", "turn_off")

    async def _command(self, on, domain, action, **data):
        """An action skips an entity that is disabled or unavailable without an error, so that is checked first."""
        own = er.async_get(self.hass).async_get_entity_id("switch", SWITCHER, f"{self.coordinator.device_id}-{self.coordinator.mac_address}")
        state = own and self.hass.states.get(own)
        if state is None or state.state == STATE_UNAVAILABLE:
            raise HomeAssistantError(f"{self.coordinator.name}: the Switcher integration's own switch is disabled or not connected")
        await self.hass.services.async_call(domain, action, {ATTR_ENTITY_ID: own, **data}, blocking=True, context=self._context)
        self._sent = on
        self.async_write_ha_state()


class AcSwitch(SwitcherSwitch):
    _attr_name = None            # the device's name
    _attr_icon = "mdi:air-conditioner"
    _attr_supported_features = HAS_SETTINGS

    def __init__(self, entry, coordinator):
        super().__init__(entry, coordinator)
        self.remote = None
        self._lock = asyncio.Lock()

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_SEASON, self.async_write_ha_state))
        await super().async_added_to_hass()

    @property
    def setting(self):
        return ac_settings.setting_of(self.remote, self.entry.options.get(CONF_ACS, {}).get(self.coordinator.device_id))

    def _preset(self, **asked):
        return ac_settings.preset(self.remote, self.setting, self.entry.options.get(CONF_SEASON, ac_settings.COOL), **asked)

    def sends(self, **asked):
        """What turning it on with these sends now. The temperature is None in a mode that has none."""
        preset = self._preset(**asked)
        return {"mode": preset.mode.name.lower(), "temperature": preset.temperature if preset.mode in ac_commands.TEMPERATURE_MODES else None,
                "fan": preset.fan.name.lower()}

    @property
    def extra_state_attributes(self):
        """What turning it on sends now."""
        try:
            sends = self.sends()
        except ac_settings.NotPossible:   # it can't do this season
            sends = dict.fromkeys(("mode", "temperature", "fan"))
        return {f"on_{name}": value for name, value in sends.items()}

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
    _attr_supported_features = HAS_SETTINGS

    def __init__(self, entry, group):
        self._acs = entry.runtime_data
        self._members = group[CONF_ENTITY_ID]
        self._attr_name = group[CONF_NAME]
        self._attr_unique_id = group_id(entry, group)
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
        device_id = switcher_id(self.hass, entity_id)
        if device_id in self._acs.unusable:
            raise HomeAssistantError(f"{entity_id} can't be controlled: see Settings > Repairs")
        ac = self._acs.switches.get(device_id)
        if ac is None or not ac.available:
            raise HomeAssistantError(f"{entity_id} isn't connected")
        await getattr(ac, name)(**asked)
