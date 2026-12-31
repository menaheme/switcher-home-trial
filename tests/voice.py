"""A made-up home as the voice files know it, and what they understood as one line of text."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402
import homes  # noqa: E402

FOLDER = os.path.join(HERE, "..", "custom_components", "switcher_home_trial")
RULES, TIMING, PLAN, HOME, TEXTS = (
    F.load_from_package(FOLDER, name) for name in ("voice_rules", "voice_timing", "voice_plan", "voice_home", "voice_texts"))


def home_of(made_up):
    """As conversation.py does from Home Assistant's registries"""
    rows = []
    for entity_id, entity in made_up.entities.items():
        if entity.get("hidden") or entity.get("entity_category"):
            continue
        device, attributes = made_up.devices.get(entity["device_id"]) or {}, made_up.states[entity_id]["attributes"]
        shown = entity["area_id"] and entity.get("name") or attributes["friendly_name"]   # names.py
        names = (shown, entity.get("name"), device.get("name"))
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


def at_shown(at):
    if at.base == TIMING.CLOCK:
        return f"{at.minutes // 60:02}:{at.minutes % 60:02}{'' if at.sure else '?'}"
    return f"{at.base}{at.minutes:+}" if at.minutes else at.base


def when_shown(when):
    days = "daily" if when.days == set(TIMING.WEEK) else ",".join(d for d in (*TIMING.WEEK, *TIMING.KINDS) if d in when.days)
    said = [at_shown(when.at) if when.at else "", f"-{at_shown(when.until)}" if when.until else "-?" if when.open_end else "", f"{when.minutes}min" if when.minutes else "",
            days, when.often if days and when.often != TIMING.EVERY else "", f"+{when.offset}d" if when.offset is not None else "",
            "next" if when.after_today else "", "not_holy" if when.not_holy else "", when.part or ""]
    return " ".join(w for w in said if w)


class Sentences(unittest.TestCase):
    def check(self, made_up, lines):
        """A line is a sentence and what is understood; one that starts with ">" is the reply to the question before it"""
        home, kept = home_of(made_up), None
        for line in lines.strip().splitlines():
            text, _, wanted = (part.strip() for part in line.partition(" = "))
            reply = text.startswith(">")
            with self.subTest(text):
                found = TIMING.understand(text.lstrip("> "), home, kept if reply else None)
                self.assertEqual(shown(found), wanted)
                kept = getattr(found, "kept", None)


def shown(found):
    if found is None:
        return "HA"
    name = type(found).__name__.lower()
    if name == "say":
        return " ".join([*(["HA, or"] if found.others else []), "say", found.why, *([found.family] if found.family else []), *([f"[{found.words}]"] if found.words else [])])
    if name == "save":
        return "save"
    if name == "ask" and found.kept.do:
        return f"{found.kept.needs}: {shown(found.kept.do)} @ {when_shown(found.kept.when)}".strip()
    if name == "ask":
        return " ".join(["ask", found.kept.needs, *([found.kept.verb] if found.kept.verb else [])])
    ids = [t.id.split(".")[1] for t in found.things]
    things = ",".join(sorted(ids)) if len(ids) < 5 else f"{len(ids)} things"
    if name == "look":
        return " ".join([found.what, *([found.to] if found.to else []), things])
    more = [str(found.settings[k]) for k in ("mode", "temperature", "fan") if k in found.settings] + ([f"{found.minutes}min"] if found.minutes else [])
    return " ".join([found.verb, things, *more])
