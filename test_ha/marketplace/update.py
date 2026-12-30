"""TEST ONLY: an update of the Scheduler card, as the Marketplace would show it. Installing it only notes that in made_up_switcher.jsonl."""

import json
import time

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature

SCHEDULER_CARD = "286270157"   # its number at GitHub (updates.py)


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    async_add_entities([CardUpdate()])


class CardUpdate(UpdateEntity):
    _attr_name = "Made-up card"
    _attr_unique_id = SCHEDULER_CARD
    _attr_supported_features = UpdateEntityFeature.INSTALL
    _attr_installed_version, _attr_latest_version = "4.0.1", "4.1.0"

    async def async_install(self, version, backup, **kwargs):
        def note():
            with open(self.hass.config.path("made_up_switcher.jsonl"), "a", encoding="utf-8") as file:
                file.write(json.dumps({"at": time.time(), "id": None, "what": "installed"}) + "\n")

        await self.hass.async_add_executor_job(note)
        self._attr_installed_version = self._attr_latest_version
        self.async_write_ha_state()
