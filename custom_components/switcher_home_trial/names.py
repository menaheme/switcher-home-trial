"""What an entity is called: the same as on Home Assistant's own pages and on ours (nameOf in www/discover.js)."""

import re

from homeassistant.helpers import device_registry as dr, entity_registry as er

TEMPERATURE = re.compile(r"[\s_:–-]*(temperature|טמפרטורה)$", re.IGNORECASE)


def shown_name(hass, entity_id):
    """A light of a double switch goes by its own name once it has a room of its own. Its state's name still starts with its device's."""
    state, entity = hass.states.get(entity_id), er.async_get(hass).async_get(entity_id)
    own = entity and (entity.name or (entity.has_entity_name and entity.original_name))
    if own and entity.area_id:
        return own
    return (state and state.name) or (entity and (entity.name or entity.original_name)) or entity_id


def measured_name(hass, entity_id):
    """What a temperature sensor measures: "Fridge", not "Fridge temperature" (nameOfSensor in www/sensors.js)"""
    name, entity = shown_name(hass, entity_id), er.async_get(hass).async_get(entity_id)
    if short := TEMPERATURE.sub("", name).strip():
        return short
    device = dr.async_get(hass).async_get(entity.device_id) if entity and entity.device_id else None
    return (device and (device.name_by_user or device.name)) or name
