// A stand-in for the `hass` object a page gets, with a Scheduler that follows the rules read in the source of the
// Scheduler component 3.3.9 (const.py, store.py, __init__.py, switch.py, timer.py). It isn't the component:
// that is tested only in a running Home Assistant.
//
// FakeHA.calls: service calls. FakeHA.ran: actions a schedule ran. FakeHA.faults: { "<step>": what goes wrong }.
window.FakeHA = (() => {
  const F = { calls: [], ran: [], cards: [], schedules: [], tags: {}, faults: {}, lag: 150, nextId: 1 };
  const copy = (x) => JSON.parse(JSON.stringify(x));
  const later = (ms, f) => setTimeout(f, ms);
  const refuse = (message) => Promise.reject({ error: "Response error: 400", status_code: 400, body: { message: `Message format incorrect: ${message}` } });

  F.start = (world) => { F.world = world; F.build(); };
  F.build = () => {
    F.hass = { ...F.world, callService, callApi, callWS };
    for (const card of F.cards) card.hass = F.hass;
  };
  F.mount = (tag) => {
    const card = document.createElement(tag);
    card.setConfig({ type: `custom:${tag}` });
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

  function callService(domain, service, data) {
    F.calls.push([`${domain}.${service}`, copy(data)]);
    if (F.faults.service) return Promise.reject({ code: "home_assistant_error", message: F.faults.service });
    const s = F.schedules.find((x) => x.entity_id === data.entity_id);
    if (s && F.faults.turn_off !== "ignored") later(F.lag, () => { s.enabled = service === "turn_on"; update(s); });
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
    if (s.enabled) for (const slot of s.timeslots) if (inSlot(s, slot)) F.ran.push(...slot.actions.map((a) => [a.service, a.entity_id]));
  }

  const filled = (slots) => slots.map((x) => ({ stop: null, conditions: [], condition_type: null, track_conditions: false, ...x,
    actions: x.actions.map((a) => ({ entity_id: null, service_data: {}, ...a })) }));
  const slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "_") || "x";

  function callApi(method, path, sent) {
    const data = copy(sent), step = path.split("/")[1];
    if (F.faults[step] === "no answer") return Promise.reject({ error: "Request error", status_code: undefined, body: undefined });
    if (F.faults[step] === "no answer, but done") { delete F.faults[step]; callApi(method, path, sent); return Promise.reject({ error: "Request error" }); }
    if (path === "scheduler/add") {
      const wrong = invalid(data, TOP, ["timeslots", "repeat_type"]);
      if (wrong) return refuse(wrong);
      const s = { weekdays: ["daily"], start_date: null, end_date: null, name: null, tags: [], ...data, timeslots: filled(data.timeslots),
        schedule_id: (F.nextId++).toString(16).padStart(6, "0"), enabled: true, entity_id: `switch.schedule_${slug(data.name || "x")}` };
      F.schedules.push(s);
      if (F.faults.listed !== "never") later(F.lag, () => { s.listed = true; update(s); });
    } else if (path === "scheduler/edit") {
      const wrong = invalid(data, [...TOP, "schedule_id"], ["schedule_id"]);
      if (wrong) return refuse(wrong);
      const s = F.schedules.find((x) => x.schedule_id === data.schedule_id);
      if (s && F.faults.edit !== "ignored") {
        later(F.lag, () => { Object.assign(s, { start_date: null, end_date: null }, data, data.timeslots ? { timeslots: filled(data.timeslots) } : {}); update(s); });
      }
    } else if (path === "scheduler/remove") {
      if (F.faults.remove !== "ignored") F.schedules = F.schedules.filter((x) => x.schedule_id !== data.schedule_id);
    } else return refuse(path);
    return Promise.resolve({ success: true });
  }

  function callWS(msg) {
    if (msg.type !== "scheduler") return Promise.reject({ code: "unknown_command", message: msg.type });
    // Until it was added, a schedule is listed with nothing but these
    return Promise.resolve(copy(F.schedules.map(({ listed, ...s }) => (listed ? { next_entries: [], timestamps: [], ...s }
      : { next_entries: [], timestamps: [], name: "", entity_id: s.entity_id, tags: [] }))));
  }
  return F;
})();
