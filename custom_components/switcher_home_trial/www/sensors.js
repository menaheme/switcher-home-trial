// The home's thermometers. Someone says on the setup page what each one measures: a room, a fridge or a freezer. Until then it
// is only suggested, and nothing is shown.
//
// thermometers(hass) -> [entity ID] every one that can be chosen
// sensorsOf(hass, chosen) -> [{ id, kind, name, area, degrees, humidity, battery, parts }] those that are shown, by room
//   chosen: { entity ID: "room" | "fridge" | "freezer" | "none" }, as saved
//   degrees, humidity, battery: numbers, or null when there is none now
//   parts: the entities that these are read from

import { PRODUCT, SWITCHER, areaOf, nameOf } from "./discover.js";
import { inLanguage, secondOf } from "./names.js";
import { mentions, suggestRoom } from "./rooms.js";

export const SENSOR_KINDS = ["room", "fridge", "freezer", "none"];   // as in const.py
export const LIMITS = { fridge: 8, freezer: -12 };                   // °C; above it is too warm (WARMEST in watches.py)
export const LOW_BATTERY = 20;                                       // %

const WORDS = {
  freezer: ["מקפיא", "פריזר", "דיפ פריז", "דיפריז", "freezer", "deep freeze"],     // before a fridge: "fridge freezer"
  fridge: ["מקרר", "fridge", "refrigerator"],
  none: ["דוד", "מים", "boiler", "heater", "water", "cpu", "processor"],
};
const TEMPERATURE = /[\s_:–-]*(temperature|טמפרטורה)$/i;             // as in names.py

const short = (name) => name.replace(TEMPERATURE, "").trim();
const deviceOf = (hass, id) => hass.devices[hass.entities[id]?.device_id];

function isThermometer(hass, e) {
  const { device_class, unit_of_measurement } = hass.states[e.entity_id]?.attributes || {};
  return e.entity_id.startsWith("sensor.") && device_class === "temperature" && unit_of_measurement === "°C"
    && !e.hidden && !e.entity_category && e.platform !== SWITCHER && e.platform !== PRODUCT;
}

export const thermometers = (hass) => Object.values(hass.entities).filter((e) => isThermometer(hass, e)).map((e) => e.entity_id);

// "Fridge", not "Fridge temperature" (measured_name in names.py)
export function nameOfSensor(hass, id) {
  const name = nameOf(hass, id), device = deviceOf(hass, id);
  return short(name) || device?.name_by_user || device?.name || name;
}

export function shownNameOfSensor(hass, id) {
  const second = secondOf(id) || "";
  return inLanguage(hass, nameOfSensor(hass, id), short(second) || second);
}

// Whether its name and room are its device's: the device measures one temperature, and the entity is only called so
export function namedByDevice(hass, id) {
  const e = hass.entities[id];
  return !!deviceOf(hass, id) && isThermometer(hass, e) && !short(e.name || "")
    && !thermometers(hass).some((other) => other !== id && hass.entities[other].device_id === e.device_id);
}

export function suggestKind(hass, id) {
  const name = nameOfSensor(hass, id), known = Object.keys(WORDS).find((kind) => WORDS[kind].some((word) => mentions(name, word)));
  return known || (areaOf(hass, id) || suggestRoom(name, Object.values(hass.areas)) ? "room" : "none");
}

function read(hass, id) {
  const text = hass.states[id]?.state, n = Number(text);
  return text && Number.isFinite(n) ? n : null;     // "unavailable" and "unknown" aren't numbers
}

// The humidity or the battery of the same thermometer: by its entity ID, or the only one on its device
function partner(hass, id, what) {
  const is = (other) => hass.states[other]?.attributes?.device_class === what;
  const named = id.endsWith("_temperature") && id.replace(/temperature$/, what);
  if (named && is(named)) return named;
  const device = hass.entities[id].device_id;
  const own = device ? Object.values(hass.entities).filter((e) => e.device_id === device && e.entity_id.startsWith("sensor.") && is(e.entity_id)) : [];
  return own.length === 1 ? own[0].entity_id : null;
}

export function sensorsOf(hass, chosen) {
  const areas = Object.keys(hass.areas), order = (area) => (area ? areas.indexOf(area) : areas.length);
  return thermometers(hass).filter((id) => SENSOR_KINDS.includes(chosen[id]) && chosen[id] !== "none").map((id) => {
    const kind = chosen[id], area = areaOf(hass, id), humid = kind === "room" ? partner(hass, id, "humidity") : null, battery = partner(hass, id, "battery");
    return { id, kind, name: shownNameOfSensor(hass, id), area: areas.includes(area) ? area : null, degrees: read(hass, id), humidity: read(hass, humid),
      battery: read(hass, battery), parts: [id, humid, battery].filter(Boolean) };
  }).sort((a, b) => order(a.area) - order(b.area) || SENSOR_KINDS.indexOf(a.kind) - SENSOR_KINDS.indexOf(b.kind) || a.name.localeCompare(b.name));
}

export const degreesText = (hass, n, digits = 1) => `${n.toLocaleString(hass.language, { maximumFractionDigits: digits })}°`;
