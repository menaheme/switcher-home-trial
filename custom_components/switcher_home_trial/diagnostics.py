"""What someone who helps needs to know about a home, without saying whose it is. Home Assistant puts it in the file that an
administrator can download from the integration's page.

Only what is listed here gets in: no names, rooms, addresses, device IDs, or times of sunset, which would tell where it is.
Entities are called by their kind and a number, the same one in the whole file: "light 3".
"""

from homeassistant.components.backup.const import DATA_MANAGER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from . import TURN_ON_WITH, day_kinds, guard_rules, timings
from .const import BOILER_MINUTES, CONF_BOILERS, CONF_GROUPS, CONF_SEASON, CONF_SENSORS, SWITCHER
from .days import entity_ids
from .setup_page import async_known
from .watches import backup_problem

SETTINGS = {str(key) for key in TURN_ON_WITH}
SWITCHING = {*guard_rules.SWITCHING, guard_rules.WITH_SETTINGS}


class Labels:
    def __init__(self):
        self._labels, self._last = {}, {}

    def __call__(self, entity_id):
        if entity_id not in self._labels:
            domain = entity_id.split(".")[0]
            self._last[domain] = self._last.get(domain, 0) + 1
            self._labels[entity_id] = f"{domain} {self._last[domain]}"
        return self._labels[entity_id]


async def async_get_config_entry_diagnostics(hass, entry):
    if entry.state is not ConfigEntryState.LOADED:
        return {"running": False}
    label, found, care = Labels(), entry.runtime_data, entry.runtime_data.care
    days, known, now = found.days, await async_known(hass), dt_util.utcnow()
    manager = hass.data.get(DATA_MANAGER)
    return {
        "running": True,
        "language": hass.config.language,
        "rooms": len(ar.async_get(hass).areas),
        "devices": _devices(hass, entry, label),
        "ac_groups": [[label(i) for i in group[ATTR_ENTITY_ID]] for group in entry.options.get(CONF_GROUPS, [])],
        "season": entry.options.get(CONF_SEASON),
        "sensors": {label(i): kind for i, kind in entry.options.get(CONF_SENSORS, {}).items()},
        "setup": {key: len(known[key]) for key in ("devices", "skipped", "live")},
        "days": {"today": day_kinds.kind(days.saved, days.today), "chosen": day_kinds.chosen(days.saved, days.today),
                 "added": len(days.saved["added"]), "removed": len(days.saved["removed"])},
        "schedules": _schedules(hass, entry, label),
        "backup": {"problem": backup_problem(manager.config.data, entry.created_at, now)[0], "plan": str(manager.config.data.schedule.recurrence)} if manager else None,
        **_care(care, label),
    }


def _devices(hass, entry, label):
    """Every Switcher that Home Assistant ever saw. `found` is whether it was since Home Assistant started."""
    entities, listed = er.async_get(hass), []
    acs, boilers, unusable = entry.runtime_data.switches, entry.runtime_data.boilers, entry.runtime_data.unusable
    for switcher in hass.config_entries.async_entries(SWITCHER):
        coordinators = switcher.runtime_data if switcher.state is ConfigEntryState.LOADED else {}
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), switcher.entry_id):
            device_id = next((i for kind, i in device.identifiers if kind == SWITCHER), None)
            coordinator, ac = coordinators.get(device_id), acs.get(device_id)
            listed.append({
                "model": device.model, "found": coordinator is not None, "has_room": device.area_id is not None,
                "entities": {label(e.entity_id): _condition(hass, e) for e in er.async_entries_for_device(entities, device.id, include_disabled_entities=True)},
                **({"remote": coordinator.data.remote_id} if coordinator and hasattr(coordinator.data, "remote_id") else {}),
                **({"on_means": ac.setting} if ac and ac.remote else {}),
                **({"unusable": unusable[device_id]} if device_id in unusable else {}),
                **({"minutes": entry.options.get(CONF_BOILERS, {}).get(device_id, BOILER_MINUTES)} if device_id in boilers else {}),
            })
    return listed


def _condition(hass, entity):
    if entity.disabled_by:
        return "disabled"
    state = hass.states.get(entity.entity_id)
    return "missing" if state is None else "not connected" if state.state == STATE_UNAVAILABLE else "hidden" if entity.hidden_by else "good"


def _schedules(hass, entry, label):
    """What an action or a condition is about may be anything, so a name could be in it: only what this integration's own
    timings page writes is shown as it is."""
    listed = timings.schedules(hass)
    if listed is None:
        return None
    own = set(entity_ids(hass, entry).values())

    def condition(c):
        plain = c["entity_id"] in own or str(c.get("value")) in ("on", "off")
        return {"entity": label(c["entity_id"]), "match": c.get("match_type"), "value": c.get("value") if plain else "(something else)"}

    def action(a):
        data, service = a.get("service_data") or {}, a["service"]
        return {"action": service if service in SWITCHING else f"{service.split('.')[0]}.(something else)",
                "entities": [label(i) for i in guard_rules.entities_of(a)],
                "settings": {k: v for k, v in data.items() if k in SETTINGS} if service == guard_rules.WITH_SETTINGS else {}}

    return [{
        "on": bool(s.get("enabled")), "has_switch": bool(s.get("entity_id") and hass.states.get(s["entity_id"])),
        "weekdays": s.get("weekdays"), "repeat": s.get("repeat_type"), "dates": [s.get("start_date"), s.get("end_date")],
        "times": [{"start": t["start"], "stop": t.get("stop"), "conditions": [condition(c) for c in t.get("conditions") or []],
                   "condition_type": t.get("condition_type"), "actions": [action(a) for a in t["actions"]]} for t in s["timeslots"]],
    } for s in listed]


def _care(care, label):
    seen = care.overview()
    guard, updates, alerts = seen["guard"], seen["updates"], care.alerts.saved
    return {
        "guard": {
            "choice": guard["choice"], "on_duty": guard["on_duty"], "kept": [label(i) for i in guard["kept"]],
            "warnings": [{"code": w["code"], "entity": label(w["entity_id"])} for w in guard["warnings"]],
            "found": [{**{k: f[k] for k in ("want", "from", "to", "fixed", "failed", "gave_up")}, "entity": label(f["entity_id"])} for f in guard["found"]],
        },
        "updates": {**{k: updates[k] for k in ("choice", "waiting", "why", "log")},
                    "current": updates["current"] and {k: updates["current"][k] for k in ("kind", "from", "to", "step", "since")}},
        # The titles have no names in them (texts.py); the texts do
        "alerts": {"phones": len(care.alerts.phones), "open": sorted(alerts["open"]), "told": [{"title": a["title"], "at": a["at"]} for a in alerts["told"]]},
        # Without the address, and without what the Supervisor said about a fault
        "remote": {**{k: care.remote.saved[k] for k in ("on", "bad")}, "error": (care.remote.saved["error"] or {}).get("code")},
    }
