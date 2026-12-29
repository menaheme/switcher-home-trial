"""Adding the integration asks nothing. Its options hold the AC groups, one per visit to the form."""

import probatio

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_ENTITY_ID, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_GROUPS, DOMAIN, SWITCHER

GROUP = probatio.Schema({
    probatio.Required(CONF_NAME): selector.TextSelector(),
    probatio.Optional(CONF_ENTITY_ID, default=[]): selector.EntitySelector(selector.EntitySelectorConfig(
        filter=selector.EntityFilterSelectorConfig(integration=SWITCHER, domain="climate"), multiple=True)),
})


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
    async def async_step_init(self, user_input=None):
        """Adds a group, or replaces the one with that name. Without ACs it removes it."""
        if user_input is None:
            return self.async_show_form(step_id="init", data_schema=GROUP)
        name = user_input[CONF_NAME].strip()
        groups = [g for g in self.config_entry.options.get(CONF_GROUPS, []) if g[CONF_NAME] != name]
        if name and user_input[CONF_ENTITY_ID]:
            groups.append({CONF_NAME: name, CONF_ENTITY_ID: user_input[CONF_ENTITY_ID]})
        return self.async_create_entry(data={**self.config_entry.options, CONF_GROUPS: groups})
