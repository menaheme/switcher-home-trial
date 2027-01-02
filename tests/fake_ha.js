// A stand-in for the `hass` object a page gets, with a Scheduler that follows the rules read in the source of the
// Scheduler component 3.3.9 (const.py, store.py, __init__.py, switch.py, timer.py). It isn't the component:
// that is tested only in a running Home Assistant.
//
// The registries, the forms for groups and the product's own commands (setup_page.py) answer as the real ones do, as far as
// the setup page uses them.
//
// FakeHA.seed([...]): schedules that are there already. FakeHA.days: { date: kind }. FakeHA.logbook: what the logbook answers.
// FakeHA.calls: service calls. FakeHA.ran: actions a schedule ran. FakeHA.faults: { "<step>": what goes wrong }.
window.FakeHA = (() => {
  const F = { calls: [], ran: [], logbook: [], days: {}, listeners: new Set(), cards: [], schedules: [], tags: {}, faults: {}, lag: 150, nextId: 1,
    version: "www", backup: "daily", also: [], known: { names: {}, rooms: {}, devices: [], skipped: [], live: [], checked: {}, unusable: {}, without_codes: [] }, flows: {},
    remote: { supported: false },
    care: { guard: { choice: "watch", on_duty: false, start: null, end: null, kept: [], warnings: [], found: [] }, phones: { there: [{ service: "mobile_app_kitchen", name: "Kitchen tablet" }], chosen: [] },
      updates: { choice: "tell", waiting: [], why: null, current: null, log: [] }, alerts: { open: [], told: [] }, sensors: {} }, notSent: [], answers: [], system: {},
    holidays: [["Passover", "2027-04-22", "2027-04-23"], ["Rosh Hashana", "2027-10-02", "2027-10-04"]].map(([summary, start, end]) => ({ summary, start: { date: start }, end: { date: end } })) };
  const copy = (x) => JSON.parse(JSON.stringify(x));
  const later = (ms, f) => setTimeout(f, ms);
  const refuse = (message) => Promise.reject({ error: "Response error: 400", status_code: 400, body: { message: `Message format incorrect: ${message}` } });

  F.start = (world) => { F.world = world; F.build(); };
  F.build = () => {
    // The Scheduler has a switch for each schedule
    const switches = Object.fromEntries(F.schedules.filter((s) => !s.broken).map((s) => [s.entity_id, { entity_id: s.entity_id, state: s.enabled ? "on" : "off", attributes: {} }]));
    F.hass = { connected: true, ...F.world, states: { ...F.world.states, ...switches }, connection: { subscribeMessage }, callService, callApi, callWS };
    for (const card of F.cards) card.hass = F.hass;
  };
  function subscribeMessage(told, { type }) {
    if (type !== "scheduler_updated") return Promise.reject({ code: "unknown_command", message: type });
    F.listeners.add(told);
    return Promise.resolve(() => F.listeners.delete(told));
  }
  const tell = () => { F.build(); for (const told of F.listeners) told({}); };
  F.seed = (all) => {
    for (const s of all) {
      F.schedules.push({ weekdays: ["daily"], start_date: null, end_date: null, tags: [], repeat_type: "repeat", enabled: true, listed: true,
        schedule_id: (F.nextId++).toString(16).padStart(6, "0"), entity_id: `switch.schedule_${F.nextId}`, ...s, timeslots: filled(s.timeslots) });
    }
    tell();
  };
  F.mount = (tag, props = {}) => {
    const card = document.createElement(tag);
    card.setConfig({ type: `custom:${tag}` });
    // Home Assistant sets these on every page, over anything of the page's own with the same name
    Object.assign(card, { narrow: false, route: { prefix: "", path: "" }, panel: { component_name: "custom", config: {} }, ...props });
    document.getElementById("app").append(card);
    card.hass = F.hass;
    F.cards.push(card);
  };
  F.set = (states) => {
    const all = { ...F.world.states };
    for (const [id, state] of Object.entries(states)) all[id] = { ...all[id], state };
    F.world = { ...F.world, states: all };
    F.build();
  };
  // Changes one thing in a registry ("entities", "devices" or "areas") or in "states", and tells the page a moment later.
  // `change`: what is different, or a function that gets the thing as it is by then. null removes it.
  F.put = (where, id, change) => later(F.lag, () => {
    const { [id]: now, ...rest } = F.world[where];
    F.world = { ...F.world, [where]: change === null ? rest : { ...F.world[where], [id]: { ...now, ...(typeof change === "function" ? change(now) : change) } } };
    F.build();
  });
  const attribute = (id, name, value) => F.put("states", id, (s) => ({ attributes: { ...s.attributes, [name]: value } }));

  function callService(domain, service, data) {
    F.calls.push([`${domain}.${service}`, copy(data)]);
    if (F.faults.service) return Promise.reject({ code: "home_assistant_error", message: F.faults.service });
    const s = F.schedules.find((x) => x.entity_id === data.entity_id);
    if (s && F.faults.turn_off !== "ignored") later(F.lag, () => { s.enabled = service === "turn_on" && !s.broken; update(s); tell(); });
    return Promise.resolve({});
  }

  // --- the Scheduler ---
  const TIME = /^\d\d:\d\d:\d\d$|^(sunrise|sunset)[+-]\d\d:\d\d:\d\d$/;
  const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun", "workday", "weekend", "daily"];
  const TOP = ["weekdays", "start_date", "end_date", "timeslots", "repeat_type", "name", "tags"];
  const SLOT = ["start", "stop", "conditions", "condition_type", "track_conditions", "actions"];

  function invalid(data, keys, required) {
    for (const k of Object.keys(data)) if (!keys.includes(k)) return `extra keys not allowed @ data['${k}']`;
    for (const k of required) if (!(k in data)) return `required key not provided @ data['${k}']`;
    if (data.weekdays && (!data.weekdays.length || data.weekdays.some((d) => !DAYS.includes(d)))) return "weekdays";
    for (const k of ["start_date", "end_date"]) if (data[k] && !/^\d{4}-\d\d-\d\d$/.test(data[k])) return k;
    for (const slot of data.timeslots || []) {
      for (const [k, v] of Object.entries(slot)) if (!SLOT.includes(k) || v === null) return `timeslots ${k}`;
      if (!TIME.test(slot.start) || (slot.stop && !TIME.test(slot.stop))) return "invalid time";
      if (!slot.actions?.length || slot.actions.some((a) => !a.service || a.entity_id === null)) return "actions";
      if (slot.conditions && !slot.conditions.length) return "conditions: length must be at least 1";
    }
    return "timeslots" in data && !data.timeslots.length ? "timeslots" : null;
  }

  const seconds = (hms) => hms.split(":").reduce((sum, x) => sum * 60 + Number(x), 0);
  function inSlot(s, slot) {   // fixed times only; a slot without a stop lasts a minute
    const now = new Date(), t = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds();
    const day = DAYS[(now.getDay() + 6) % 7], date = now.toLocaleDateString("sv");
    if (!s.weekdays.includes("daily") && !s.weekdays.includes(day)) return false;
    if ((s.start_date && s.start_date > date) || (s.end_date && s.end_date < date) || !/^\d/.test(slot.start)) return false;
    return t >= seconds(slot.start) && t < (slot.stop ? seconds(slot.stop) : seconds(slot.start) + 60);
  }
  // After every change the component works out where it is, and runs the slot it is in
  function update(s) {
    if (s.enabled && !s.broken) for (const slot of s.timeslots) if (inSlot(s, slot)) F.ran.push(...slot.actions.map((a) => [a.service, a.entity_id]));
  }

  const filled = (slots) => slots.map((x) => ({ stop: null, conditions: [], condition_type: null, track_conditions: false, ...x,
    actions: x.actions.map((a) => ({ entity_id: null, service_data: {}, ...a })) }));
  const slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "_") || "x";

  function callApi(method, path, sent) {
    const data = sent && copy(sent), step = path.split("/")[1];
    if (path.startsWith("calendars/")) {
      F.asked.push({ type: path });
      return F.faults.calendar ? Promise.reject({ error: "Response error: 500", body: { message: F.faults.calendar } }) : Promise.resolve(copy(F.holidays));
    }
    if (F.faults[step] === "no answer") return Promise.reject({ error: "Request error", status_code: undefined, body: undefined });
    if (F.faults[step] === "no answer, but done") { delete F.faults[step]; callApi(method, path, sent); return Promise.reject({ error: "Request error" }); }
    if (path === "scheduler/add") {
      const wrong = invalid(data, TOP, ["timeslots", "repeat_type"]);
      if (wrong) return refuse(wrong);
      const s = { weekdays: ["daily"], start_date: null, end_date: null, name: null, tags: [], ...data, timeslots: filled(data.timeslots),
        schedule_id: (F.nextId++).toString(16).padStart(6, "0"), enabled: true, entity_id: `switch.schedule_${slug(data.name || "x")}` };
      F.schedules.push(s);
      if (F.faults.listed !== "never") later(F.lag, () => { s.listed = true; update(s); tell(); });
    } else if (path === "scheduler/edit") {
      const wrong = invalid(data, [...TOP, "schedule_id"], ["schedule_id"]);
      if (wrong) return refuse(wrong);
      const s = F.schedules.find((x) => x.schedule_id === data.schedule_id);
      if (s && F.faults.edit !== "ignored") {
        // A new name removes its switch and its timer until a restart (__init__.py, async_edit_schedule)
        if (data.name && data.name !== s.name) s.broken = true;
        later(F.lag, () => { Object.assign(s, { start_date: null, end_date: null }, data, data.timeslots ? { timeslots: filled(data.timeslots) } : {}); update(s); tell(); });
      }
    } else if (path === "scheduler/remove") {
      if (F.faults.remove !== "ignored") F.schedules = F.schedules.filter((x) => x.schedule_id !== data.schedule_id);
      later(F.lag, tell);
    } else return form(method, path, data);
    return Promise.resolve({ success: true });
  }

  function callWS(msg) {
    if (msg.type !== "scheduler") return other(msg);
    if (F.faults.scheduler) return Promise.reject({ code: "unknown_error", message: F.faults.scheduler });
    // Until it was added, a schedule is listed with nothing but these
    return Promise.resolve(copy(F.schedules.map(({ listed, broken, ...s }) => (listed ? { next_entries: [], timestamps: [], ...s }
      : { next_entries: [], timestamps: [], name: "", entity_id: s.entity_id, tags: [] }))));
  }

  // --- registries, groups, and setup_page.py ---
  function other(msg) {
    const { type, ...data } = copy(msg), w = F.world;
    F.asked.push(msg);
    if (F.faults[type]) return Promise.reject({ code: "unknown_error", message: F.faults[type] });
    const rename = (id, name) => attribute(id, "friendly_name", name);
    switch (type) {
      case "switcher_home_trial/home": return Promise.resolve(copy({ version: F.version, acs: F.acs || remotes(), seasonal: F.seasonal || {}, days: F.days, sensors: F.care.sensors, names: F.known.names, rooms: F.known.rooms }));
      case "logbook/get_events": return Promise.resolve(copy(F.logbook.filter((e) => data.entity_ids.includes(e.entity_id))));
      case "backup/config/info": return Promise.resolve({ config: { schedule: { recurrence: F.backup } } });
      case "config/area_registry/list": return Promise.resolve(Object.values(w.areas));
      case "config/area_registry/create": {
        const area = { area_id: `area_${F.nextId++}`, name: data.name };
        F.put("areas", area.area_id, area);
        return Promise.resolve(area);
      }
      case "config/device_registry/update": {
        const { device_id, ...change } = data;
        F.put("devices", device_id, change);
        if ("name_by_user" in change) {
          for (const e of Object.values(w.entities)) if (e.device_id === device_id) rename(e.entity_id, [change.name_by_user || w.devices[device_id].name, e.name].filter(Boolean).join(" "));
        }
        return Promise.resolve({});
      }
      case "config/entity_registry/update": {
        const { entity_id, hidden_by, ...change } = data;
        F.put("entities", entity_id, hidden_by === undefined ? change : { ...change, hidden: !!hidden_by });
        const device = w.devices[w.entities[entity_id].device_id];
        if (change.name) rename(entity_id, device ? `${device.name_by_user || device.name} ${change.name}` : change.name);
        return Promise.resolve({});
      }
      case "homeassistant/expose_entity":
        for (const id of data.entity_ids) w.entities[id].options = { conversation: { should_expose: data.should_expose } };
        return Promise.resolve({ changed_entity_ids: data.entity_ids });
      case "conversation/process": {
        const said = F.answers.shift();       // [what is answered, whether it is a question]; null: no answer
        if (said === null) return new Promise(() => {});
        return new Promise((done) => later(F.lag, () => done({ conversation_id: data.conversation_id || `talk_${F.nextId++}`, continue_conversation: !!said[1],
          response: { response_type: "action_done", speech: { plain: { speech: said[0] } } } })));
      }
      case "frontend/get_system_data": return Promise.resolve(copy({ value: F.system[data.key] ?? null }));
      case "frontend/set_system_data": F.system[data.key] = data.value; return Promise.resolve(null);
      case "config/entity_registry/list": return Promise.resolve(Object.values(w.entities));
      case "switcher_home_trial/setup/save":
        if (data.ac) F.known.checked[data.ac.entity_id] = data.ac.checked;
        for (const k of ["devices", "skipped", "live"]) if (data[k]) F.known[k] = data[k];
        for (const k of ["names", "rooms"]) F.known[k] = Object.fromEntries(Object.entries({ ...F.known[k], ...data[k] }).filter(([, name]) => name));   // and the same answer as get
      case "switcher_home_trial/setup/get": {
        const acs = Object.values(w.entities).filter((e) => e.entity_id.startsWith("climate."));
        return Promise.resolve(copy({ version: F.version, loaded: true, devices: F.known.devices, skipped: F.known.skipped, live: F.known.live, without_codes: F.known.without_codes, names: F.known.names, rooms: F.known.rooms, acs: Object.fromEntries(acs.map(({ entity_id: id }) => (
          [id, { unusable: F.known.unusable[id] || null, other_temperature: 22, checked: F.known.checked[id] || {} }]))) }));
      }
      case "switcher_home_trial/setup/group": {
        const id = data.group || `switch.made_${F.nextId++}`;
        if (!data.group) made(id, "switcher_home_trial", "product", data.name, data.entity_id);
        else if (data.entity_id.length) attribute(id, "entity_id", data.entity_id);
        else gone(id);
        return Promise.resolve({ entity_id: data.entity_id.length ? id : null });
      }
      case "switcher_home_trial/care/save":
        for (const k of ["guard", "updates"]) if (data[k]) F.care[k].choice = data[k];
        if (data.sensors) F.care.sensors = data.sensors;
        if (data.phones) F.care.phones.chosen = data.phones;                                 // and the same answer as get
      case "switcher_home_trial/care/get": return Promise.resolve(copy(F.care));
      case "switcher_home_trial/remote/get": return Promise.resolve(copy(F.remote));
      case "switcher_home_trial/remote/do":
        F.remote.doing = data.action;                                                        // the test says when it is done
        return Promise.resolve({ doing: data.action });
      case "config/auth/update":
        F.remote.local_only = F.remote.local_only.filter((u) => u.id !== data.user_id);
        return Promise.resolve({});
      case "switcher_home_trial/care/test": return Promise.resolve({ failed: data.phones.filter((p) => F.notSent.includes(p)) });
      case "switcher_home_trial/setup/flash": return new Promise((done) => later(1000, () => done({ also: F.also })));
      default: return Promise.reject({ code: "unknown_command", message: type });
    }
  }
  // Every AC that is set up can do the same
  function remotes() {
    const temperatures = Array.from({ length: 15 }, (_, n) => 16 + n), fans = ["low", "medium", "high", "auto"], own = Object.values(F.world.entities);
    const can = { cool: { temperatures, fans }, heat: { temperatures, fans }, dry: { temperatures: [], fans: ["auto"] }, fan: { temperatures: [], fans: ["low", "medium", "high"] } };
    return Object.fromEntries(own.filter((e) => e.platform === "switcher_home_trial" && own.some((c) => c.entity_id.startsWith("climate.") && c.device_id === e.device_id)).map((e) => [e.entity_id, can]));
  }
  F.asked = [];
  F.forms = [];

  function made(id, platform, entry, name, members) {
    F.put("states", id, { entity_id: id, state: "off", attributes: { friendly_name: name, entity_id: members } });
    F.put("entities", id, { entity_id: id, platform, config_entry_id: entry, device_id: null, area_id: null });
  }
  function gone(id) { F.put("entities", id, null); F.put("states", id, null); }

  // The forms of Home Assistant's light groups: a new one starts with a menu, and one that is there opens its form at once
  function form(method, path, data) {
    const [first, ...more] = path.replace(/^config\/config_entries\//, "").split("/"), id = more.at(-1);
    const group = (entry) => Object.values(F.world.entities).find((e) => e.config_entry_id === entry)?.entity_id;
    if (first === "entry") { gone(group(id)); return Promise.resolve({ require_restart: false }); }
    if (method === "DELETE") { delete F.flows[id]; return Promise.resolve({}); }
    if (data.handler) {
      const flow_id = String(F.nextId++), edited = first === "options" && group(data.handler);
      F.flows[flow_id] = { edited };
      if (!edited) return Promise.resolve({ type: "menu", flow_id });
      const now = { entities: F.world.states[edited].attributes.entity_id, hide_members: false, all: true };
      return Promise.resolve(copy({ type: "form", flow_id, data_schema: Object.entries(now).map(([name, value]) => ({ name, required: true, description: { suggested_value: value } })) }));
    }
    const flow = F.flows[id];
    if (!flow || F.faults.form) return Promise.reject({ error: "Response error: 400", body: { message: F.faults.form || "Invalid flow specified" } });
    if (data.next_step_id) return Promise.resolve({ type: "form", flow_id: id });
    delete F.flows[id];
    F.forms.push(data);
    if (flow.edited) {
      attribute(flow.edited, "entity_id", data.entities);
      if (!data.hide_members) for (const light of data.entities) F.put("entities", light, { hidden: false });   // as Home Assistant does
      return Promise.resolve({ type: "create_entry", result: true });
    }
    made(`light.made_${id}`, "group", `entry_${id}`, data.name, data.entities);
    return Promise.resolve({ type: "create_entry", result: { entry_id: `entry_${id}` } });
  }
  return F;
})();
