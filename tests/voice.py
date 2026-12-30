"""A made-up home as the voice files know it, and what they understood as one line of text."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402
import homes  # noqa: E402

FOLDER = os.path.join(HERE, "..", "custom_components", "switcher_home_trial")
RULES, HOME, TEXTS = (F.load_from_package(FOLDER, name) for name in ("voice_rules", "voice_home", "voice_texts"))


def home_of(made_up):
    """As conversation.py does from Home Assistant's registries"""
    rows = []
    for entity_id, entity in made_up.entities.items():
        if entity.get("hidden") or entity.get("entity_category"):
            continue
        device, attributes = made_up.devices.get(entity["device_id"]) or {}, made_up.states[entity_id]["attributes"]
        names = (attributes["friendly_name"], entity.get("name"), device.get("name"))
        members = attributes.get("entity_id")
        rows.append(HOME.Row(entity_id, entity["platform"], tuple(dict.fromkeys(n for n in names if n)), entity["device_id"],
                             entity["area_id"] or device.get("area_id"), tuple(members) if members else None, "plug" in device.get("model", "").lower()))
    return HOME.home_of(rows, {key: (area["name"],) for key, area in made_up.areas.items()})


def awkward():
    """Names as people write them in the app: a light called like its room, the kind left out, the room inside the name"""
    home = homes.Home()
    for area, name in (("salon", "טרקלין"), ("kitchen", "מזווה"), ("tower", "חדר מגדל"), ("shelter", "ממ״ד"), ("deck", "סיפון")):
        home.room(area, name, area)
    home.light("salon1", "טרקלין", "salon")
    home.light("salon2", "אור טרקלין צדדי", "salon")
    home.light("kitchen1", "מזווה", "kitchen")
    home.light("kitchen2", "דלפק במזווה", "kitchen")
    home.light("tower1", "מנורת מגדל", "tower")
    home.light("shelter1", "ממ״ד", "shelter")
    home.light("deck1", "תאורת סיפון", "deck")
    home.ac("salon_ac", "טרקלין מזגן", "salon")
    home.ac("tower_ac", "מגדל", "tower")
    home.device("tank", "Switcher V4")
    home.entity("switch.tank", homes.SWITCHER, "off", "דוד שמש", device="tank")
    home.device("fridge", "Switcher Power Plug", "kitchen")
    home.entity("switch.fridge", homes.SWITCHER, "on", "מקרר", device="fridge")
    for key, name, area in (("salon_shade", "תריס טרקלין", "salon"), ("tower_shade", "תריס", "tower")):
        home.device(key, "Switcher Runner", area)
        home.entity(f"cover.{key}", homes.SWITCHER, "open", name, device=key)
    home.group("light.salon_all", "group", "אורות טרקלין", ["light.salon1", "light.salon2"], area="salon")
    return home


def shown(found):
    if found is None:
        return "HA"
    name = type(found).__name__.lower()
    if name == "say":
        return " ".join(["say", found.why, *([f"[{found.words}]"] if found.words else [])])
    if name == "ask":
        return " ".join(["ask", found.kept.needs, *([found.kept.verb] if found.kept.verb else [])])
    ids = [t.id.split(".")[1] for t in found.things]
    things = ",".join(sorted(ids)) if len(ids) < 5 else f"{len(ids)} things"
    if name == "look":
        return " ".join([found.what, *([found.to] if found.to else []), things])
    more = [str(found.settings[k]) for k in ("mode", "temperature", "fan") if k in found.settings] + ([f"{found.minutes}min"] if found.minutes else [])
    return " ".join([found.verb, things, *more])
