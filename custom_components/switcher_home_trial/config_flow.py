"""Adding the integration asks nothing. Its options hold what "on" means for each AC, the AC groups, and when a boiler turns itself off: one
per visit. Which lights are linked wall switches isn't kept here: they are hidden in Home Assistant's own list of entities.
"""

import probatio

from homeassistant.config_entries import ConfigEntryState, ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_ENTITY_ID, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, selector

from . import ac_settings
from .const import BOILER_MINUTES, CONF_ACS, CONF_BOILERS, CONF_GROUPS, DOMAIN, SWITCHER

CONF_AC = "ac"
CONF_BOILER = "boiler"
CONF_MINUTES = "minutes"


class Flow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Switcher home (trial)", data={})

    @staticmethod
    @callback
    def async_get_options_flow(entry):
        return Options()


class Options(OptionsFlowWithReload):
    ac = boiler = None   # the switch of the one that is being set

    async def async_step_init(self, user_input=None):
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        return self.async_show_menu(step_id="init", menu_options=["ac", "group", "boiler", "linked"])

    async def async_step_ac(self, user_input=None):
        """Which AC. Only those that are found now: what an AC can do is read from its remote."""
        switches = self.config_entry.runtime_data.switches
        if user_input is not None and (ac := switches.get(user_input[CONF_AC])):
            self.ac = ac
            return await self.async_step_ac_settings()
        if not switches:
            return self.async_abort(reason="no_acs")
        return self.async_show_form(step_id="ac", data_schema=probatio.Schema({
            probatio.Required(CONF_AC): _one_of({device_id: ac.coordinator.name for device_id, ac in switches.items()})}))

    async def async_step_ac_settings(self, user_input=None):
        """What "on" means for the chosen AC. Shows only what its remote has a choice of."""
        remote, setting, errors = self.ac.remote, self.ac.setting, {}
        if user_input is not None:
            setting |= {key: int(value) if key in ac_settings.SEASONS else value for key, value in user_input.items()}
            wrong = ac_settings.wrong_field(remote, setting)
            if wrong is None:
                acs = {**self.config_entry.options.get(CONF_ACS, {}), self.ac.coordinator.device_id: setting}
                return self.async_create_entry(data={**self.config_entry.options, CONF_ACS: acs})
            errors[wrong] = "no_code"
        return self.async_show_form(
            step_id="ac_settings", errors=errors, description_placeholders={"name": self.ac.coordinator.name},
            data_schema=probatio.Schema({
                probatio.Required(field, default=setting[field]): _selector(field, values)
                for field, values in ac_settings.offered(remote).items()}))

    async def async_step_group(self, user_input=None):
        """Adds a group, or replaces the one with that name. Without ACs it removes it."""
        if user_input is None:
            return self.async_show_form(step_id="group", data_schema=probatio.Schema({
                probatio.Required(CONF_NAME): selector.TextSelector(),
                probatio.Optional(CONF_ENTITY_ID, default=[]): selector.EntitySelector(selector.EntitySelectorConfig(
                    filter=selector.EntityFilterSelectorConfig(integration=SWITCHER, domain="climate"), multiple=True,
                    exclude_entities=self._unusable())),
            }))
        name = user_input[CONF_NAME].strip()
        groups = [g for g in self.config_entry.options.get(CONF_GROUPS, []) if g[CONF_NAME] != name]
        if name and user_input[CONF_ENTITY_ID]:
            groups.append({CONF_NAME: name, CONF_ENTITY_ID: user_input[CONF_ENTITY_ID]})
        return self.async_create_entry(data={**self.config_entry.options, CONF_GROUPS: groups})

    async def async_step_boiler(self, user_input=None):
        """Which boiler. Not asked when there is only one."""
        boilers = self.config_entry.runtime_data.boilers
        if not boilers:
            return self.async_abort(reason="no_boilers")
        chosen = next(iter(boilers)) if len(boilers) == 1 else (user_input or {}).get(CONF_BOILER)
        if chosen in boilers:
            self.boiler = boilers[chosen]
            return await self.async_step_boiler_settings()
        return self.async_show_form(step_id="boiler", data_schema=probatio.Schema({
            probatio.Required(CONF_BOILER): _one_of({device_id: b.coordinator.name for device_id, b in boilers.items()})}))

    async def async_step_boiler_settings(self, user_input=None):
        if user_input is not None:
            boilers = {**self.config_entry.options.get(CONF_BOILERS, {}), self.boiler.coordinator.device_id: int(user_input[CONF_MINUTES])}
            return self.async_create_entry(data={**self.config_entry.options, CONF_BOILERS: boilers})
        return self.async_show_form(
            step_id="boiler_settings", description_placeholders={"name": self.boiler.coordinator.name},
            data_schema=probatio.Schema({
                probatio.Required(CONF_MINUTES, default=self.boiler.minutes): selector.NumberSelector(selector.NumberSelectorConfig(
                    min=10, max=BOILER_MINUTES, step=5, mode=selector.NumberSelectorMode.SLIDER, unit_of_measurement="min"))}))

    async def async_step_linked(self, user_input=None):
        """Two wall switches of one lamp are two lights. The one chosen here is hidden, so pages show the lamp once."""
        registry = er.async_get(self.hass)
        lights = {e.entity_id: e for e in registry.entities.values()
                  if e.platform == SWITCHER and e.domain == "light" and e.disabled_by is None}
        if user_input is None:
            if not lights:
                return self.async_abort(reason="no_lights")
            hidden = [i for i, e in lights.items() if e.hidden_by]
            return self.async_show_form(step_id="linked", data_schema=probatio.Schema({
                # not a default: that would come back when the list is emptied
                probatio.Optional(CONF_ENTITY_ID, description={"suggested_value": hidden}): _one_of(
                    {i: self._with_room(e) for i, e in lights.items()}, multiple=True)}))
        for entity_id, light in lights.items():
            hide = entity_id in user_input.get(CONF_ENTITY_ID, [])
            if hide != bool(light.hidden_by):
                registry.async_update_entity(entity_id, hidden_by=er.RegistryEntryHider.USER if hide else None)
        return self.async_create_entry(data=dict(self.config_entry.options))

    def _with_room(self, light):
        state = self.hass.states.get(light.entity_id)
        device = light.device_id and dr.async_get(self.hass).async_get(light.device_id)
        area_id = light.area_id or (device and device.area_id)
        area = area_id and ar.async_get(self.hass).async_get_area(area_id)
        name = state.name if state else light.entity_id
        return f"{name} · {area.name}" if area else name

    def _unusable(self):
        """The climate entities of the ACs that can't be controlled. Their unique ID starts with the Switcher device ID."""
        unusable = self.config_entry.runtime_data.unusable
        return [e.entity_id for e in er.async_get(self.hass).entities.values()
                if e.platform == SWITCHER and e.domain == "climate" and e.unique_id.split("-")[0] in unusable]


def _one_of(names, multiple=False):
    """`names`: {what is saved: what is shown}."""
    return selector.SelectSelector(selector.SelectSelectorConfig(multiple=multiple, options=[
        selector.SelectOptionDict(value=value, label=name) for value, name in sorted(names.items(), key=lambda pair: pair[::-1])]))


def _selector(field, values):
    if field in ac_settings.SEASONS:
        return selector.NumberSelector(selector.NumberSelectorConfig(
            min=min(values), max=max(values), step=1, mode=selector.NumberSelectorMode.SLIDER, unit_of_measurement="°C"))
    if field == "swing":
        return selector.BooleanSelector()
    return selector.SelectSelector(selector.SelectSelectorConfig(options=list(values), translation_key=field))
