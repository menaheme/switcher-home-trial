// What the setup page changes in Home Assistant: rooms, names, hidden lights and groups. All of it is Home Assistant's own,
// so it can also be changed in its settings. Nothing here switches a device, and nothing changes in the Switcher app.
// Each function throws when Home Assistant refuses.

import { PRODUCT } from "./discover.js";
import { sameName } from "./rooms.js";
import { namedByDevice } from "./sensors.js";

const FLOW = "config/config_entries/flow", OPTIONS = "config/config_entries/options/flow";
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

// Where an entity's name and room are kept. An entity without a name of its own is its device's main one and has the
// device's name; another (the second light of a double switch) has its own, shown after the device's.
// A thermometer that is only called "Temperature" is named by its device too (namedByDevice).
export function ownerOf(hass, id) {
  const e = hass.entities[id], device = hass.devices[e.device_id];
  const deviceName = device ? device.name_by_user || device.name || "" : "";
  if ((e.name || !device) && !namedByDevice(hass, id)) return { own: true, prefix: deviceName, name: e.name || "", original: "", area: e.area_id || device?.area_id || "" };
  return { own: false, prefix: "", name: deviceName, original: device.name || "", area: e.area_id || device.area_id || "" };
}

// `change`: { name?, area? }. A name of null is the original one again; an area of null is no room.
export async function update(hass, id, change) {
  const e = hass.entities[id], { own } = ownerOf(hass, id);
  const entity = {}, device = {};
  if ("name" in change) own ? (entity.name = change.name) : (device.name_by_user = change.name);
  if ("area" in change) (own || e.area_id ? entity : device).area_id = change.area;
  // Without a room of its own it would be shown with its device's name before the new one
  if (entity.name && !e.area_id && !("area_id" in entity) && hass.devices[e.device_id]?.area_id) entity.area_id = hass.devices[e.device_id].area_id;
  if (Object.keys(device).length) await hass.callWS({ type: "config/device_registry/update", device_id: e.device_id, ...device });
  if (Object.keys(entity).length) await hass.callWS({ type: "config/entity_registry/update", entity_id: id, ...entity });
}

export const hide = (hass, id, hidden) =>
  hass.callWS({ type: "config/entity_registry/update", entity_id: id, hidden_by: hidden ? "user" : null });

// The ID of the room with that name. It is created only if there is none, also when it was added elsewhere meanwhile.
export async function roomNamed(hass, name) {
  const rooms = await hass.callWS({ type: "config/area_registry/list" });
  const room = rooms.find((r) => sameName(r.name, name)) || (await hass.callWS({ type: "config/area_registry/create", name }));
  return room.area_id;
}

// Goes through one of Home Assistant's own forms. `answers` gets the form and returns what to fill in; `choice` is what to
// choose from the menu that comes first, where there is one.
async function fill(hass, path, handler, answers, choice) {
  const step = (type, reply) => {
    if (reply.type !== type) throw new Error(Object.values(reply.errors || {})[0] || reply.reason || reply.type);
    return reply;
  };
  let form = step(choice ? "menu" : "form", await hass.callApi("POST", path, { handler }));
  const { flow_id } = form;
  try {
    if (choice) form = step("form", await hass.callApi("POST", `${path}/${flow_id}`, { next_step_id: choice }));
    return step("create_entry", await hass.callApi("POST", `${path}/${flow_id}`, answers(form))).result;
  } catch (e) {
    await hass.callApi("DELETE", `${path}/${flow_id}`).catch(() => {});   // or it stays open
    throw e;
  }
}

// A group of lights is a helper of Home Assistant. One of ACs is this integration's (setup_page.py).
const entities = (hass) => hass.callWS({ type: "config/entity_registry/list" });
const acGroup = (hass, what) => hass.callWS({ type: `${PRODUCT}/setup/group`, ...what });

// What Home Assistant's own voice assistant doesn't get. An entity that was never asked about is one it gets
export const hiddenFromVoice = async (hass) => (await entities(hass)).filter((e) => e.options?.conversation?.should_expose === false).map((e) => e.entity_id);

export const hideFromVoice = (hass, ids) =>
  hass.callWS({ type: "homeassistant/expose_entity", assistants: ["conversation"], entity_ids: ids, should_expose: false });

// The page that Home Assistant opens with, for everyone who didn't choose one for themselves. It is kept with other settings
const CORE = { key: "core" };
const settingsOfAll = async (hass) => (await hass.callWS({ type: "frontend/get_system_data", ...CORE })).value || {};

export const firstPage = async (hass) => (await settingsOfAll(hass)).default_panel || null;

export async function setFirstPage(hass, path) {      // null: Home Assistant's own
  const { default_panel, ...others } = await settingsOfAll(hass);
  await hass.callWS({ type: "frontend/set_system_data", ...CORE, value: { ...others, ...(path ? { default_panel: path } : {}) } });
}

async function helperOf(hass, id) {
  const entry = (await entities(hass)).find((e) => e.entity_id === id)?.config_entry_id;
  if (!entry) throw new Error(`${id} isn't a helper`);   // made in configuration files, and can only be changed there
  return entry;
}

// Returns the new group's entity, or null when it isn't there yet
export async function createGroup(hass, kind, name, members) {
  if (kind === "ac") return (await acGroup(hass, { name, entity_id: members })).entity_id;
  const { entry_id } = await fill(hass, FLOW, "group", () => ({ name, entities: members, hide_members: false, all: false }), "light");
  for (let i = 0; i < 20; i++) {
    const entity = (await entities(hass)).find((e) => e.config_entry_id === entry_id);
    if (entity) return entity.entity_id;
    await wait(250);
  }
  return null;
}

export const putInRoom = (hass, id, area) => hass.callWS({ type: "config/entity_registry/update", entity_id: id, area_id: area });

// `group`: as in discover.js
export async function setMembers(hass, group, members) {
  if (group.kind === "ac_group") return acGroup(hass, { group: group.id, entity_id: members });
  const hidden = (id) => hass.entities[id]?.hidden;
  let now;
  await fill(hass, OPTIONS, await helperOf(hass, group.id), (form) => {   // its other settings stay
    now = Object.fromEntries(form.data_schema.map((f) => [f.name, f.description?.suggested_value ?? f.default]));
    return { ...now, entities: members };
  });
  // Saving that form shows all its lights, unless the group hides them: then one that was taken out would stay hidden
  const wrong = now.hide_members ? group.members.filter((id) => !members.includes(id)) : members;
  for (const id of wrong.filter(hidden)) await hide(hass, id, !now.hide_members);
}

export async function removeGroup(hass, group) {
  if (group.kind === "ac_group") return acGroup(hass, { group: group.id, entity_id: [] });
  return hass.callApi("DELETE", `config/config_entries/entry/${await helperOf(hass, group.id)}`);
}

// How many schedules switch it
export async function schedulesOf(hass, id) {
  if (!hass.config.components.includes("scheduler")) return 0;
  const uses = (s) => (s.timeslots || []).some((slot) => slot.actions.some((a) => [a.entity_id].flat().includes(id)));
  return (await hass.callWS({ type: "scheduler" })).filter(uses).length;
}
