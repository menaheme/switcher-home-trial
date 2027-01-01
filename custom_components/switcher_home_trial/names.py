"""What an entity is called: the same as on Home Assistant's own pages and on ours (nameOf in www/discover.js).

Home Assistant has one name for everyone. The name in the other language, Hebrew or not, is kept as an alias of the entity or
the area, so voice knows it too. www/names.js shows the one in the page's language.
"""

import re

from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

HEBREW = re.compile("[א-ת]")
NAMED = {"climate", "cover", "light", "sensor", "switch"}   # what our pages show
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


def is_hebrew(text):
    return bool(HEBREW.search(text))


def second_of(name, aliases):
    """The first alias that isn't in the name's language"""
    return next((a for a in aliases if isinstance(a, str) and any(c.isalpha() for c in a) and is_hebrew(a) != is_hebrew(name)), None)


def second_names(hass):
    """{entity: its name in the other language}, of those that have one"""
    found = {e.entity_id: second_of(shown_name(hass, e.entity_id), e.aliases) for e in er.async_get(hass).entities.values() if e.domain in NAMED}
    return {entity_id: second for entity_id, second in found.items() if second}


def second_rooms(hass, chosen):
    """{area: its name in the other language}. An area's aliases have no order, so the one typed on our page is in `chosen`."""
    found = {}
    for area in ar.async_get(hass).async_list_areas():
        aliases = sorted(area.aliases, key=lambda a: (a != chosen.get(area.id), a))
        if second := second_of(area.name, aliases):
            found[area.id] = second
    return found


def replaced(aliases, old, new):
    """`new` in the place of `old`, or last; without `new` only `old` goes. The other aliases stay as they are."""
    others = [a for a in aliases if a == old or a != new]
    kept = [new if a == old else a for a in others] if old else [*others, new]
    return [a for a in kept if a != ""]


def set_second_name(hass, entity_id, text):
    registry = er.async_get(hass)
    if entity := registry.async_get(entity_id):
        aliases = list(entity.aliases) or [er.COMPUTED_NAME]   # an empty list means the same; without it voice forgets the name itself
        registry.async_update_entity(entity_id, aliases=replaced(aliases, second_of(shown_name(hass, entity_id), aliases), text))


def set_second_room(hass, area_id, text, chosen):
    registry = ar.async_get(hass)
    if area := registry.async_get_area(area_id):
        registry.async_update(area_id, aliases=set(replaced(area.aliases, second_rooms(hass, chosen).get(area_id), text)))
