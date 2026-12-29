"""Adding the integration asks nothing. Its options hold what "on" means for each AC, and the AC groups: one per visit."""

import probatio

from homeassistant.config_entries import ConfigEntryState, ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_ENTITY_ID, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er, selector

from . import ac_settings
from .const import CONF_ACS, CONF_GROUPS, DOMAIN, SWITCHER

CONF_AC = "ac"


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
    ac = None   # the switch of the AC that is being set

    async def async_step_init(self, user_input=None):
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        return self.async_show_menu(step_id="init", menu_options=["ac", "group"])

    async def async_step_ac(self, user_input=None):
        """Which AC. Only those that are found now: what an AC can do is read from its remote."""
        switches = self.config_entry.runtime_data.switches
        if user_input is not None and (ac := switches.get(user_input[CONF_AC])):
            self.ac = ac
            return await self.async_step_ac_settings()
        if not switches:
            return self.async_abort(reason="no_acs")
        acs = sorted((ac.coordinator.name, device_id) for device_id, ac in switches.items())
        return self.async_show_form(step_id="ac", data_schema=probatio.Schema({
            probatio.Required(CONF_AC): selector.SelectSelector(selector.SelectSelectorConfig(
                options=[selector.SelectOptionDict(value=device_id, label=name) for name, device_id in acs])),
        }))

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

    def _unusable(self):
        """The climate entities of the ACs that can't be controlled. Their unique ID starts with the Switcher device ID."""
        unusable = self.config_entry.runtime_data.unusable
        return [e.entity_id for e in er.async_get(self.hass).entities.values()
                if e.platform == SWITCHER and e.domain == "climate" and e.unique_id.split("-")[0] in unusable]


def _selector(field, values):
    if field in ac_settings.SEASONS:
        return selector.NumberSelector(selector.NumberSelectorConfig(
            min=min(values), max=max(values), step=1, mode=selector.NumberSelectorMode.SLIDER, unit_of_measurement="°C"))
    if field == "swing":
        return selector.BooleanSelector()
    return selector.SelectSelector(selector.SelectSelectorConfig(options=list(values), translation_key=field))
