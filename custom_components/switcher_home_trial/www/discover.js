// What a home has, read from Home Assistant's own areas, devices and entities. No list of rooms or devices here.
//
// discover(hass) -> { rooms: [{ id, name, own, items }], whole: [item], season }
//   item: { id, kind, name, own, area, entity, members? }
//     name    in the page's language (names.js)
//     own     the one that Home Assistant keeps: to compare with, and to change
//     id      what the page shows and lists it by
//     entity  what a tap switches; null when it can't be switched yet (an AC or a boiler that isn't set up)
//     kind    "light" | "light_group" | "ac" | "ac_group" | "boiler" | "plug" | "cover"
//   whole: groups that belong to no room. A room of null holds the devices that have no area yet, and comes last.
//   season: the product's choice of cooling or heating for all ACs, or null when no AC is set up
//
// Left out: hidden entities, and those with a category (a child lock, a diagnostic sensor). So a wall switch that only
// repeats another light is left out by hiding it (the integration's options, or Home Assistant's own settings).

import { inLanguage, secondOf, secondRoom } from "./names.js";

export const SWITCHER = "switcher_kis";        // Home Assistant's own Switcher integration
export const PRODUCT = "switcher_home_trial";
const DAY_KEYS = ["day_type", "today", "holidays", "shabbat_eve", "shabbat", "holiday_eve", "holiday", "holy_day", "holy_day_eve", "guard_on_duty"];
const KIND_ORDER = ["light_group", "light", "ac_group", "ac", "boiler", "plug", "cover"];

const domain = (id) => id.split(".")[0];

export function areaOf(hass, id) {
  const e = hass.entities[id];
  return (e && (e.area_id || (e.device_id && hass.devices[e.device_id]?.area_id))) || null;
}

// As on Home Assistant's own pages: with a name and a room of its own, a light of a double switch isn't called after its
// device any more. friendly_name still starts with the device's name. (In Python: names.py)
export function nameOf(hass, id) {
  const e = hass.entities[id], device = e?.device_id && hass.devices[e.device_id];
  if (e?.name && e.area_id) return e.name;
  return hass.states[id]?.attributes?.friendly_name || e?.name || device?.name_by_user || device?.name || id;
}

// As the page calls them
export const shownName = (hass, id) => inLanguage(hass, nameOf(hass, id), secondOf(id));
export const shownRoom = (hass, id) => inLanguage(hass, hass.areas[id].name, secondRoom(id));

export function discover(hass) {
  const usable = Object.values(hass.entities).filter((e) => !e.hidden && !e.entity_category && hass.states[e.entity_id]);
  const of = (platform, ...domains) => usable.filter((e) => e.platform === platform && domains.includes(domain(e.entity_id)));
  const members = (e) => hass.states[e.entity_id].attributes?.entity_id;
  const items = [];
  const add = (kind, e, more = {}) => items.push({
    id: e.entity_id, kind, name: shownName(hass, e.entity_id), own: nameOf(hass, e.entity_id), area: areaOf(hass, e.entity_id), entity: e.entity_id, ...more,
  });

  const lights = of(SWITCHER, "light");
  const isLight = new Set(lights.map((e) => e.entity_id));
  lights.forEach((e) => add("light", e));
  for (const e of of("group", "light")) {
    const inside = members(e);
    if (Array.isArray(inside) && inside.some((id) => isLight.has(id))) add("light_group", e, { members: [...inside] });
  }

  // An AC or a boiler itself is only shown. A tap uses the product's switch on the same device: never climate.*, and never a
  // boiler's own switch, which would leave it on
  const switches = of(PRODUCT, "switch");
  const own = (e) => ({ entity: (e.device_id && switches.find((s) => s.device_id === e.device_id)?.entity_id) || null });
  for (const e of of(SWITCHER, "climate")) add("ac", e, own(e));
  for (const e of switches) if (!e.device_id && Array.isArray(members(e))) add("ac_group", e, { members: [...members(e)] });

  for (const e of of(SWITCHER, "switch")) {
    if (/plug/i.test(hass.devices[e.device_id]?.model || "")) add("plug", e);
    else add("boiler", e, own(e));
  }
  of(SWITCHER, "cover").forEach((e) => add("cover", e));

  const rank = (item) => KIND_ORDER.indexOf(item.kind);
  items.sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  const isGroup = (item) => item.kind.endsWith("_group");
  const areas = Object.keys(hass.areas);   // in Home Assistant's order; one that was deleted counts as no room
  const room = (item) => (areas.includes(item.area) ? item.area : null);
  const rooms = [...areas, null]
    .map((id) => ({ id, name: id ? shownRoom(hass, id) : null, own: id ? hass.areas[id].name : null, items: items.filter((i) => room(i) === id && (id || !isGroup(i))) }))
    .filter((r) => r.items.length);
  const season = items.some((i) => i.kind === "ac" && i.entity) && of(PRODUCT, "select").find((e) => e.translation_key === "season")?.entity_id;
  return { rooms, whole: items.filter((i) => isGroup(i) && !room(i)), season: season || null };
}

// {translation key: entity ID} of the product's own entities about the day
export function dayEntities(hass) {
  return Object.fromEntries(Object.values(hass.entities)
    .filter((e) => e.platform === PRODUCT && DAY_KEYS.includes(e.translation_key) && hass.states[e.entity_id])
    .map((e) => [e.translation_key, e.entity_id]));
}
