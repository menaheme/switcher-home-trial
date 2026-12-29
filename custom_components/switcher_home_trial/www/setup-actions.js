// What the setup page changes in Home Assistant: rooms, names, hidden lights and groups. All of it is Home Assistant's own,
// so it can also be changed in its settings. Nothing here switches a device, and nothing changes in the Switcher app.
// Each function throws when Home Assistant refuses.

import { PRODUCT } from "./discover.js";
import { sameName } from "./rooms.js";

const FLOW = "config/config_entries/flow", OPTIONS = "config/config_entries/options/flow";
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

// Where an entity's name and room are kept. An entity without a name of its own is its device's main one and has the
// device's name; another (the second light of a double switch) has its own, shown after the device's.
export function ownerOf(hass, id) {
  const e = hass.entities[id], device = hass.devices[e.device_id];
  const deviceName = device ? device.name_by_user || device.name || "" : "";
  if (e.name || !device) return { own: true, prefix: deviceName, name: e.name || "", original: "", area: e.area_id || device?.area_id || "" };
  return { own: false, prefix: "", name: deviceName, original: device.name || "", area: e.area_id || device.area_id || "" };
}

// `change`: { name?, area? }. A name of null is the original one again; an area of null is no room.
export async function update(hass, id, change) {
  const e = hass.entities[id], { own } = ownerOf(hass, id);
  const entity = {}, device = {};
  if ("name" in change) own ? (entity.name = change.name) : (device.name_by_user = change.name);
  if ("area" in change) (own || e.area_id ? entity : device).area_id = change.area;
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

// Goes through one of Home Assistant's own forms: choose from its menu, then fill in the form
async function fill(hass, path, handler, choice, answers) {
  const step = (type, reply) => {
    if (reply.type !== type) throw new Error(Object.values(reply.errors || {})[0] || reply.reason || reply.type);
    return reply;
  };
  const { flow_id } = step("menu", await hass.callApi("POST", path, { handler }));
  try {
    step("form", await hass.callApi("POST", `${path}/${flow_id}`, { next_step_id: choice }));
    return step("create_entry", await hass.callApi("POST", `${path}/${flow_id}`, answers)).result;
  } catch (e) {
    await hass.callApi("DELETE", `${path}/${flow_id}`).catch(() => {});   // or it stays open
    throw e;
  }
}

// Returns whether the group was also put in the room
export async function createLightGroup(hass, name, lights, area) {
  const { entry_id } = await fill(hass, FLOW, "group", "light", { name, entities: lights, hide_members: false, all: false });
  for (let i = 0; i < 20; i++) {   // its entity is there a moment later
    const list = await hass.callWS({ type: "config/entity_registry/list" });
    const entity = list.find((e) => e.config_entry_id === entry_id);
    if (entity) {
      return hass.callWS({ type: "config/entity_registry/update", entity_id: entity.entity_id, area_id: area }).then(() => true, () => false);
    }
    await wait(250);
  }
  return false;
}

export async function createAcGroup(hass, name, acs) {
  const [entry] = await hass.callWS({ type: "config_entries/get", domain: PRODUCT });
  await fill(hass, OPTIONS, entry.entry_id, "group", { name, entity_id: acs });
}
