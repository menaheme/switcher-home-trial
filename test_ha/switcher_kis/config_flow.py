"""TEST ONLY: adds the made-up devices without discovery, and without sending a token to Switcher's server."""

from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_TOKEN, CONF_USERNAME

from .const import DOMAIN, MADE_UP_TOKEN


class Flow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        return self.async_create_entry(title="Made-up Switcher", data={CONF_USERNAME: "nobody", CONF_TOKEN: MADE_UP_TOKEN})
