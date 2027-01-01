// The home page (in the sidebar), and the same devices as a card. Rooms and devices come from discover.js; nothing about a home
// is written here. A row's switch turns the device on or off; the row itself opens a sheet with its settings, its schedules and
// its last changes.
//
// An AC or a boiler is always switched through the product's own switch (see discover.js), never climate.*.

import { PRODUCT, SWITCHER, shownRoom } from "./discover.js";
import { GONE, el } from "./page.js";
import { KIND_ICON, LIVE_STYLE, LivePage, withLive } from "./live.js";
import { LIMITS, LOW_BATTERY, degreesText } from "./sensors.js";
import { TALK_LOOK, TALK_TEXT, withTalk } from "./talk.js";
import { entitiesOf, nowAt, thingsOf } from "./timing-model.js";

const WAIT_MS = { ac: 20000, ac_group: 20000, other: 10000 };   // how long a device may take to report the new state
const HOLD_MS = 10000;      // a Breeze briefly reports the old state after a command: what it reached is shown that long
const FLICKER = 20, SAME_COMMAND = 30;   // seconds
const HA_MODE = { cool: "cool", heat: "heat", dry: "dry", fan: "fan_only", auto: "heat_cool" };
const MODE = Object.fromEntries(Object.entries(HA_MODE).map(([ours, ha]) => [ha, ours]));
const TYPES = { lights: ["light_group", "light"], acs: ["ac_group", "ac"], power: ["boiler", "plug"], covers: ["cover"] };
const REMEMBERED = "switcher-home-trial-by";

const TEXT = withLive({
  he: {
    ...TALK_TEXT.he,
    title: "הבית", all: "כל הבית", on: "פועל", off: "כבוי", open: "פתוח", closed: "סגור", some: (n, all) => `${n} מתוך ${all}`, notSet: "עוד לא הוגדר", busy: "שולח…",
    noAnswer: "אין תגובה", rejected: "הפקודה נכשלה", empty: "לא נמצאו מכשירי Switcher", by: { room: "לפי חדר", type: "לפי סוג" },
    types: { lights: "אורות", acs: "מזגנים", power: "דוד ושקעים", covers: "תריסים", rooms: "טמפרטורה בחדרים", cold: "מקררים ומקפיאים" }, above: (n) => `מעל ${n}`, battery: (n) => `סוללה ${n}%`, lightsOn: "אורות דולקים", acsOn: "מזגנים פועלים", lost: "לא מחוברים",
    room: (n) => `בחדר ${n}`, left: (n) => (n < 60 ? `עוד ${n} דק׳` : `עוד ${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")} שע׳`), offAt: (time) => `נכבה ב-${time}`, offAfter: (n) => `נכבה לבד אחרי ${n} דקות`,
    close: "סגירה", turnOn: "הדלקה", turnOff: "כיבוי", doOpen: "פתיחה", doStop: "עצירה", doClose: "סגירת התריס", mode: "מצב", temperature: "טמפרטורה", colder: "פחות", warmer: "יותר", speed: "מאוורר",
    send: "שליחה למזגן", each: "כל מזגן יידלק לפי ההגדרות שלו", members: "בקבוצה", schedules: "תזמונים", noSchedules: "אין תזמונים", toTimings: "לדף התזמונים", toSetup: "להגדרת הבית",
    guard: { watch: (end) => `שומר שבת וחג עוקב עד ${end}, ולא משנה כלום.`, keep: (end) => `שומר שבת וחג פועל עד ${end}. מכשיר עם תזמון חוזר למצב שהתזמון קבע.` },
    guardWrong: (names) => `לא כפי שנקבע: ${names}`,
    changes: "שינויים אחרונים", noChanges: "אין שינויים ב-3 הימים האחרונים",
    source: { hand: "ידני מ-HA", automation: (name) => `אוטומציה${name ? `: ${name}` : ""}`, ha: "תזמון או אוטומציה", outside: "לא מ-HA: אפליקציה, שלט או ביד" },
  },
  en: {
    ...TALK_TEXT.en,
    title: "Home", all: "Whole home", on: "On", off: "Off", open: "Open", closed: "Closed", some: (n, all) => `${n} of ${all}`, notSet: "Not set up yet", busy: "Sending…",
    noAnswer: "No response", rejected: "The command failed", empty: "No Switcher devices found", by: { room: "By room", type: "By type" },
    types: { lights: "Lights", acs: "ACs", power: "Boiler and plugs", covers: "Shutters", rooms: "Room temperatures", cold: "Fridges and freezers" }, above: (n) => `above ${n}`, battery: (n) => `battery ${n}%`, lightsOn: "Lights on", acsOn: "ACs on", lost: "Not connected",
    room: (n) => `room ${n}`, left: (n) => (n < 60 ? `${n} min left` : `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")} h left`), offAt: (time) => `Turns off at ${time}`, offAfter: (n) => `Turns off by itself after ${n} minutes`,
    close: "Close", turnOn: "Turn on", turnOff: "Turn off", doOpen: "Open", doStop: "Stop", doClose: "Close the shutter", mode: "Mode", temperature: "Temperature", colder: "Lower", warmer: "Higher", speed: "Fan",
    send: "Send to the AC", each: "Each AC turns on as set for it", members: "In this group", schedules: "Schedules", noSchedules: "No schedules", toTimings: "To the timings page", toSetup: "To the home's setup",
    guard: { watch: (end) => `The Shabbat and holiday guard watches until ${end}, and changes nothing.`, keep: (end) => `The Shabbat and holiday guard is on until ${end}. A device with a timing goes back to what the timing set.` },
    guardWrong: (names) => `Not as set: ${names}`,
    changes: "Last changes", noChanges: "No changes in the last 3 days",
    source: { hand: "By hand in HA", automation: (name) => `Automation${name ? `: ${name}` : ""}`, ha: "A schedule or an automation", outside: "Not from HA: app, remote or by hand" },
  },
});

const LOOK = `${LIVE_STYLE}${TALK_LOOK}
  .open { align-items: center; }
  .texts .state { flex: initial; font-size: 14px; }
  [data-on="true"] .state { color: var(--primary-color); font-weight: 600; }
  [data-problem] .state { color: var(--error-color, #b42318); }
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; column-gap: 12px; }
  button.clock { min-height: 44px; margin-block: -10px -2px; padding: 0 8px; border: 0; background: none; font-size: 14px; color: var(--secondary-text-color); }
  .back { position: fixed; inset: 0; z-index: 5; background: rgb(0 0 0 / .45); }
  .sheet { position: fixed; z-index: 6; inset-inline: 0; bottom: 0; max-width: 560px; max-height: 88vh; max-height: 88dvh; margin: 0 auto; padding: 8px 16px calc(20px + env(safe-area-inset-bottom));
    display: grid; gap: 14px; overflow-y: auto; overscroll-behavior: contain; border-radius: 20px 20px 0 0; background: var(--primary-background-color); }
  .sheet .top { position: sticky; top: -8px; z-index: 1; display: flex; align-items: center; gap: 8px; padding: 8px 0; background: var(--primary-background-color); }
  .top h2 { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .top button { min-width: 44px; padding: 0; }
  .degrees { min-width: 72px; text-align: center; font-size: 24px; font-weight: 600; }
  .step-by button { min-width: 56px; font-size: 20px; }
  .part { display: grid; gap: 8px; }
  .part > span { font-size: 13px; color: var(--secondary-text-color); }`;

const isOn = (state) => !GONE.includes(state) && state !== "off" && state !== "closed";

class Devices extends withTalk(LivePage) {
  static text = TEXT;
  pending = new Map();    // item ID -> { on, settings?, timer } while a command is on its way
  held = new Map();       // climate ID -> { state, timer }: what an AC just reached
  extras = new Map();     // item ID -> { power, off }: the sensors of a boiler or a plug
  sheet = null;           // { id, draft, changes }: `draft` is what was chosen for an AC and not sent yet

  connectedCallback() {
    super.connectedCallback();
    this.onkeydown = (e) => { if (e.key === "Escape" && (this.sheet || this.talk)) { e.stopPropagation(); this.talk ? this.endTalk() : this.close(); } };
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    for (const { timer } of [...this.pending.values(), ...this.held.values()]) clearTimeout(timer);
    this.pending.clear();
    this.held.clear();
    this.sheet = this.talk = null;
  }

  watched() {
    return [this.home.season, this.assistant, ...this.items.flatMap((i) => [i.id, i.entity, ...(i.members || []), ...Object.values(this.extras.get(i.id) || {})]), ...this.sensors.flatMap((s) => s.parts)].filter(Boolean);
  }

  settle() {
    this.extras.clear();
    const { entities, states } = this._hass, sensors = Object.values(entities).filter((e) => e.platform === SWITCHER && e.device_id && e.entity_id.startsWith("sensor."));
    for (const item of this.items.filter((i) => TYPES.power.includes(i.kind))) {
      const own = sensors.filter((e) => e.device_id === entities[item.id].device_id);
      this.extras.set(item.id, { power: own.find((e) => states[e.entity_id]?.attributes.device_class === "power")?.entity_id, off: own.find((e) => e.translation_key === "shutdown_time")?.entity_id });
    }
    for (const [id, want] of this.pending) {
      const item = this.find(id);
      if (!item) this.finish(id);
      else if (this.reached(item, want)) this.finish(id, null, item);
    }
    if (this.sheet && !this.find(this.sheet.id)) this.sheet = null;
  }

  find(id) { return this.items.find((i) => i.id === id); }

  // --- states and commands ---

  // As it is shown: an AC that just reached what was asked for stays so for a moment
  read(id) {
    const now = this._hass.states[id], held = this.held.get(id);
    return now && held && !GONE.includes(now.state) ? held.state : now || { state: "unavailable", attributes: {} };
  }

  // Whether every device that is connected is in the state that was asked for
  reached(item, { on, settings }) {
    const now = (item.members || [item.id]).map((id) => this._hass.states[id]).filter((s) => s && !GONE.includes(s.state));
    return now.length > 0 && now.every((s) => isOn(s.state) === on
      && (!settings || (s.state === HA_MODE[settings.mode] && (!settings.temperature || Number(s.attributes.temperature) === settings.temperature))));
  }

  // { on: true | false | null (partly on, or not connected), any: whether something is on, gone, text }
  stateOf(item) {
    const t = this.t;
    if (item.members) {
      const states = item.members.map((id) => this.read(id).state), known = states.filter((s) => !GONE.includes(s)), n = known.filter(isOn).length;
      if (!known.length) return { on: null, any: false, gone: true, text: t.gone };
      const all = n === states.length, none = n === 0 && known.length === states.length;
      return { on: all ? true : none ? false : null, any: n > 0, text: all ? t.on : none ? t.off : t.some(n, states.length) };
    }
    const { state, attributes } = this.read(item.id), on = isOn(state);
    if (GONE.includes(state)) return { on: null, any: false, gone: true, text: t.gone };
    const text = item.kind === "cover" ? (on ? t.open : t.closed) : on ? t.on : t.off, more = [];
    if (item.kind === "ac") {
      if (on) more.push([t.modes[MODE[state]], attributes.temperature && !["fan_only", "dry"].includes(state) && t.degrees(attributes.temperature)].filter(Boolean).join(" "));
      // The room's own thermometer is nearer to people than the one inside the AC
      const clock = item.area && this.sensors.find((s) => s.kind === "room" && s.area === item.area && s.degrees !== null), inRoom = clock ? clock.degrees : attributes.current_temperature;
      if (typeof inRoom === "number") more.push(t.room(degreesText(this._hass, inRoom)));
    }
    if (on && this.extras.has(item.id)) more.push(this.powerOf(item), this.minutesLeft(item) && t.left(this.minutesLeft(item)));
    return { on, any: on, text: [item.entity ? text : t.notSet, ...more].filter(Boolean).join(" · ") };
  }

  powerOf(item) {
    const s = this._hass.states[this.extras.get(item.id).power];
    return s && Number(s.state) > 0 ? `${Number(s.state).toLocaleString(this._hass.language)} ${s.attributes.unit_of_measurement || "W"}` : "";
  }

  minutesLeft(item) {
    const left = Math.ceil((Date.parse(this._hass.states[this.extras.get(item.id)?.off]?.state) - Date.now()) / 60000);
    return left > 0 ? left : 0;
  }

  // A group that is partly on turns off first
  tap(item) { return this.command(item, { on: !this.stateOf(item).any }); }

  // want: { on, settings? }; `sent` is whether the settings go with it, or are only what it turns on with by itself
  async command(item, want, sent = false) {
    if (this.pending.has(item.id)) return;
    const { on, settings } = want, t = this.t, data = { entity_id: item.entity };
    const [domain, service] = item.kind === "cover" ? ["cover", on ? "open_cover" : "close_cover"]
      : sent ? [PRODUCT, "turn_on_with"] : [item.entity.split(".")[0], on ? "turn_on" : "turn_off"];
    this.problems.delete(item.id);
    for (const id of item.members || [item.id]) this.release(id);
    this.pending.set(item.id, { ...want, timer: setTimeout(() => this.finish(item.id, t.noAnswer), WAIT_MS[item.kind] || WAIT_MS.other) });
    this.draw();
    try {
      await this._hass.callService(domain, service, sent ? { ...data, ...settings } : data);
      if (this.pending.get(item.id)?.on === on && settings && this.reached(item, want)) this.finish(item.id, null, item);   // it was so already
    } catch (e) {
      this.finish(item.id, t.rejected);
    }
  }

  finish(id, problem, reached) {
    const op = this.pending.get(id);
    if (!op) return;
    clearTimeout(op.timer);
    this.pending.delete(id);
    if (problem) {
      this.problems.set(id, problem);
      if (this.sheet?.id === id && op.settings) this.sheet.draft ||= op.settings;   // so it can be sent again
    }
    for (const ac of reached && /^ac/.test(reached.kind) ? reached.members || [id] : []) {
      if (!this._hass.states[ac] || GONE.includes(this._hass.states[ac].state)) continue;
      this.held.set(ac, { state: this._hass.states[ac], timer: setTimeout(() => { this.release(ac); this.draw(); }, HOLD_MS) });
    }
    this.draw();
  }

  release(ac) {
    clearTimeout(this.held.get(ac)?.timer);
    this.held.delete(ac);
  }

  // --- the page ---

  get by() {
    try { return localStorage.getItem(REMEMBERED) === "type" ? "type" : "room"; } catch (e) { return this.chosenBy || "room"; }
  }

  set by(by) {
    this.chosenBy = by;
    try { localStorage.setItem(REMEMBERED, by); } catch (e) { /* it is only not remembered */ }
  }

  build() {
    const t = this.t, whole = this.constructor.page, item = this.sheet && this.find(this.sheet.id), season = this.seasonLook();
    const parts = this.by === "type" && whole ? this.types() : this.rooms();
    const main = el("div", { className: "page main" }, ...(whole ? [...this.header(t.title), ...this.summary(), ...this.guardLine()] : []), ...(season ? [this.seasonRow(season)] : []),
      ...(whole && this.items.length ? [el("div", { className: "chips" }, ...["room", "type"].map((by) => this.chip(`by-${by}`, t.by[by], this.by === by, () => { this.by = by; this.draw(); })))] : []),
      ...(this.items.length ? parts : [el("p", { textContent: t.empty })]));
    if (whole) main.querySelector("header").append(...this.talkButton());
    main.inert = !!(item || this.talk);
    return el("div", {}, main, ...(this.talk ? this.talkSheet() : item ? this.dialog(item) : []));
  }

  types() {
    const t = this.t, clocks = this.sensors.filter((s) => s.kind === "room"), cold = this.sensors.filter((s) => s.kind !== "room");
    const alone = (s) => s.area && clocks.filter((c) => c.area === s.area).length === 1;
    return [...Object.entries(TYPES).map(([type, kinds]) => [t.types[type], this.items.filter((i) => kinds.includes(i.kind)).map((i) => this.device(i))]),
      [t.types.rooms, clocks.map((s) => this.thermometer(s, alone(s) ? shownRoom(this._hass, s.area) : s.name))], [t.types.cold, cold.map((s) => this.thermometer(s))],
    ].filter(([, rows]) => rows.length).map(([title, rows]) => this.section(title, rows));
  }

  // A room's thermometer is next to the room's name. A room that has nothing else is shown too
  rooms() {
    const t = this.t, { areas } = this._hass, whole = this.home.whole.map((i) => this.device(i));
    return [...(whole.length ? [this.section(t.all, whole)] : []), ...[...Object.keys(areas), null].flatMap((id) => {
      const items = this.home.rooms.find((r) => r.id === id)?.items || [], sensors = this.sensors.filter((s) => s.area === id), clocks = sensors.filter((s) => id && s.kind === "room");
      const rows = [...items.map((i) => this.device(i)), ...sensors.filter((s) => !clocks.includes(s)).map((s) => this.thermometer(s))];
      if (!rows.length && !clocks.length) return [];
      const section = this.section(id ? shownRoom(this._hass, id) : t.noRoom, rows);
      if (!rows.length) section.lastChild.remove();
      if (clocks.length) section.prepend(el("div", { className: "head" }, section.firstChild, ...clocks.map((s) => this.clockButton(s, clocks.length > 1))));
      return [section];
    })];
  }

  // What a thermometer shows, with what is wrong in red
  reading(s) {
    const t = this.t, { degrees, humidity, battery } = s, limit = LIMITS[s.kind];
    const wrong = [degrees !== null && degrees > limit && t.above(degreesText(this._hass, limit)), battery !== null && battery < LOW_BATTERY && t.battery(Math.round(battery))].filter(Boolean);
    const now = degrees === null ? t.gone : [degreesText(this._hass, degrees), humidity !== null && `${Math.round(humidity)}%`].filter(Boolean).join(" · ");
    return [now, ...wrong.map((text) => el("span", { className: "bad", textContent: ` · ${text}` }))];
  }

  clockButton(s, named) {
    const b = this.button(`open-${s.id}`, named ? `${s.name} ` : "", () => this.moreInfo(s.id));
    b.className = "clock";
    b.append(...this.reading(s));
    b.setAttribute("aria-label", `${this.t.temperature}: ${b.textContent}`);
    return b;
  }

  thermometer(s, name = s.name) {
    const open = this.button(`open-${s.id}`, "", () => this.moreInfo(s.id));
    open.className = "open";
    open.append(el("span", { className: "circle" }, this.icon(KIND_ICON[s.kind])), el("span", { className: "texts" }, el("b", { className: "name", textContent: name }), el("span", { className: "state" }, ...this.reading(s))));
    const row = el("div", { className: "item" }, open);
    row.dataset.row = row.dataset.item = s.id;
    row.dataset.kind = s.kind;
    return row;
  }

  // Home Assistant's own window about an entity, with its history
  moreInfo(entityId) { this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } })); }

  summary() {
    const t = this.t, states = this.items.filter((i) => !i.members).map((i) => ({ i, s: this.stateOf(i) })), count = (kind) => states.filter((x) => x.i.kind === kind && x.s.any).length;
    const has = (kind) => states.some((x) => x.i.kind === kind), gone = states.filter((x) => x.s.gone).length;
    const tiles = [has("light") && [count("light"), t.lightsOn], has("ac") && [count("ac"), t.acsOn],
      ...states.filter((x) => x.i.kind === "boiler").map(({ i, s }) => [s.any && this.minutesLeft(i) ? t.left(this.minutesLeft(i)) : s.gone ? t.gone : s.any ? t.on : t.off, i.name]),
      gone && [gone, t.lost]].filter(Boolean);
    return tiles.length ? [el("div", { className: "tiles" }, ...tiles.map(([value, name]) => el("div", { className: "tile" }, el("b", { textContent: value }), el("span", { textContent: name }))))] : [];
  }

  // Only while it is on duty: someone may wonder why a lamp went back
  guardLine() {
    const t = this.t, guard = this._hass.states[this.ids.guard_on_duty], { choice, end, wrong = [] } = guard?.attributes || {};
    if (guard?.state !== "on" || !t.guard[choice] || !end) return [];
    const { day, minutes } = nowAt(this.zone, new Date(end)), text = (content) => el("p", { className: "soft", textContent: content });
    return [text(t.guard[choice](t.at(this.dayText(day), this.timeText(minutes)))), ...(wrong.length ? [text(t.guardWrong(wrong.map((id) => this.nameOf(id)).join(", ")))] : [])];
  }

  // `at` tells a device's row in a group's sheet from its row on the page
  device(item, at = "") {
    const s = this.stateOf(item), busy = this.pending.has(item.id), problem = !busy && !s.gone && this.problems.get(item.id);
    const state = el("span", { className: "state", textContent: busy ? this.t.busy : problem || s.text });
    const open = this.button(`${at}open-${item.id}`, "", () => this.open(item.id, at));
    open.className = "open";
    open.append(el("span", { className: "circle" }, this.icon(KIND_ICON[item.kind])), el("span", { className: "texts" }, el("b", { className: "name", textContent: item.name }), state));
    const row = el("div", { className: "item" }, open, this.toggle(at + item.id, item.name, s.gone ? false : s.on, () => this.tap(item), { disabled: !!s.gone || !item.entity, busy }));
    row.dataset.row = row.dataset.item = at + item.id;
    row.dataset.kind = item.kind;
    if (s.any) row.dataset.on = true;
    if (problem) row.dataset.problem = "";
    return row;
  }

  // --- the sheet ---

  open(id, at) {
    this.sheet = { id, draft: null, changes: null, from: at ? this.sheet?.from : id };
    this.draw();
    this.shadowRoot.querySelector(".sheet h2").focus();
    this.loadChanges(this.sheet);
  }

  close() {
    const { from } = this.sheet;
    this.sheet = null;
    this.draw();
    this.shadowRoot.querySelector(`[data-id="${CSS.escape(`open-${from}`)}"]`)?.focus();
  }

  dialog(item) {
    const t = this.t, s = this.stateOf(item), busy = this.pending.has(item.id), problem = !busy && this.problems.get(item.id);
    const parts = this.sheetOf(item.name, () => this.close(), el("p", { className: "now", textContent: busy ? t.busy : s.text }), ...this.alert(problem), ...this.controls(item, s, busy),
      ...this.about(item), ...this.members(item), ...this.itsSchedules(item), ...this.itsChanges(item));
    parts[1].dataset.kind = item.kind;
    return parts;
  }

  // [what covers the page, what is in front of it]. Not called panel: Home Assistant sets a property of that name
  sheetOf(name, onClose, ...children) {
    const back = el("div", { className: "back" }), close = this.button("close", "✕", onClose);
    back.addEventListener("click", onClose);
    close.setAttribute("aria-label", this.t.close);
    const title = el("h2", { className: "step", id: "sheet-title", textContent: name, tabIndex: -1 });
    const sheet = el("div", { className: "sheet" }, el("div", { className: "top" }, title, close), ...children);
    sheet.setAttribute("role", "dialog");
    sheet.setAttribute("aria-modal", "true");
    sheet.setAttribute("aria-labelledby", "sheet-title");
    sheet.dataset.scroll = "sheet";
    return [back, sheet];
  }

  controls(item, s, busy) {
    const t = this.t, disabled = !!s.gone;
    if (!item.entity) return this._hass.user?.is_admin ? [el("div", { className: "line" }, this.link("/switcher-home-setup", t.toSetup))] : [];
    const line = (...buttons) => el("div", { className: "line" }, ...buttons), go = (on) => () => this.command(item, { on });
    if (item.kind === "cover") {
      return [line(this.button("up", t.doOpen, go(true), { disabled, busy }), this.button("stop", t.doStop, () => this.stop(item), { disabled }), this.button("down", t.doClose, go(false), { disabled, busy }))];
    }
    const off = this.button("off", t.turnOff, go(false), { disabled, busy }), can = this.settingsFor(item);
    if (!can) return [line(...(s.on === true ? [] : [this.button("on", t.turnOn, go(true), { main: true, disabled, busy })]), ...(s.any ? [off] : []))];
    return [...this.acSettings(item, can), line(this.button("send", s.any ? t.send : t.turnOn, () => this.send(item), { main: true, disabled, busy }), ...(s.any ? [off] : []))];
  }

  async stop(item) {
    try {
      await this._hass.callService("cover", "stop_cover", { entity_id: item.entity });
      this.finish(item.id);     // where it stopped isn't what was asked for
    } catch (e) {
      this.problems.set(item.id, this.t.rejected);
      this.draw();
    }
  }

  // What the sheet shows as chosen: not sent yet, on its way, what the AC does now, or what it turns on with. null: each AC its own
  chosen(item, can) {
    const { draft } = this.sheet, sent = this.pending.get(item.id)?.settings;
    if (draft || sent) return draft || sent;
    const on = (item.members || [item.id]).map((id) => this.read(id)).filter((s) => MODE[s.state]), [first] = on;
    const alike = on.every((s) => s.state === first.state && s.attributes.temperature === first.attributes.temperature && s.attributes.fan_mode === first.attributes.fan_mode);
    if (first && alike) return this.fitted({ mode: MODE[first.state], temperature: first.attributes.temperature, fan: first.attributes.fan_mode }, can);
    const own = !first && this.ownSettings(item);
    return own ? this.fitted(own, can) : null;
  }

  acSettings(item, can) {
    const t = this.t, now = this.chosen(item, can), season = this._hass.states[this.home.season]?.state;
    const pick = (change) => () => { this.sheet.draft = this.fitted({ ...(now || { mode: season }), ...change }, can); this.draw(); };
    const { temperatures, fans } = can[now?.mode] || can[season] || Object.values(can)[0], at = temperatures.indexOf(now?.temperature);
    const part = (id, label, ...children) => {
      const box = el("div", { className: "part" }, el("span", { textContent: label }), ...children);
      box.setAttribute("role", "group");
      box.setAttribute("aria-label", label);
      box.dataset.row = id;
      return box;
    };
    const step = (id, text, label, to) => {
      const b = this.button(id, text, pick({ temperature: temperatures[to] }), { disabled: now !== null && !(to in temperatures) });
      b.setAttribute("aria-label", label);
      return b;
    };
    const usual = Math.max(0, temperatures.indexOf(24));     // where the steps start when nothing was chosen
    return [
      ...(now ? [] : [el("p", { className: "soft", textContent: t.each })]),
      part("mode", t.mode, el("div", { className: "chips" }, ...Object.keys(can).map((m) => this.chip(`mode-${m}`, t.modes[m], now?.mode === m, pick({ mode: m }))))),
      ...(temperatures.length ? [part("temperature", t.temperature, el("div", { className: "line step-by", dir: "ltr" }, step("colder", "−", t.colder, now ? at - 1 : usual),
        el("span", { className: "degrees", textContent: now?.temperature ? t.degrees(now.temperature) : "–" }), step("warmer", "+", t.warmer, now ? at + 1 : usual)))] : []),
      part("fan", t.speed, el("div", { className: "chips" }, ...fans.map((f) => this.chip(`fan-${f}`, t.fans[f], now?.fan === f, pick({ fan: f }))))),
    ];
  }

  // Untouched, it only turns on, each AC as set for it
  send(item) {
    if (this.pending.has(item.id)) return undefined;
    const { draft } = this.sheet, own = this.ownSettings(item);
    this.sheet.draft = null;
    if (draft) return this.command(item, { on: true, settings: draft }, true);
    if (!this.stateOf(item).any) return this.command(item, { on: true });
    const now = this.chosen(item, this.settingsFor(item));     // it is on: the same again, for an AC that didn't hear it
    return now ? this.command(item, { on: true, settings: now }, true) : this.command(item, { on: true, ...(own ? { settings: own } : {}) });
  }

  about(item) {
    if (!this.extras.has(item.id)) return [];
    const t = this.t, off = Date.parse(this._hass.states[this.extras.get(item.id).off]?.state), after = this._hass.states[item.entity]?.attributes.off_after_minutes;
    return [this.minutesLeft(item) && t.offAt(this.timeText(nowAt(this.zone, new Date(off)).minutes)), after && t.offAfter(after)]
      .filter(Boolean).map((text) => el("p", { className: "soft", textContent: text }));
  }

  members(item) {
    const inside = (item.members || []).map((id) => this.find(id)).filter(Boolean);
    return inside.length ? [this.section(this.t.members, inside.map((i) => this.device(i, "in-")))] : [];
  }

  // Its own and those of the groups it is in
  itsSchedules(item) {
    if (!this.schedules || !item.entity) return [];
    const t = this.t, clock = this.clock, all = [item, ...this.items.filter((g) => g.members?.includes(item.id))].map((i) => i.entity);
    const found = this.schedules.filter((s) => entitiesOf(s).some((id) => all.includes(id)) || thingsOf(s, this.items).includes(item));
    const section = this.section(t.schedules, found.length ? found.map((s) => this.row(`schedule-${s.schedule_id}`, el("div", { className: "texts" }, el("b", { textContent: this.called(s.name) }), el("span", { textContent: this.nextText(s, clock) }))))
      : [el("p", { className: "row soft", textContent: t.noSchedules })]);
    return [section, el("div", { className: "line" }, this.link("/switcher-home-timings", t.toTimings))];
  }

  // --- the last changes, from Home Assistant's logbook ---

  async loadChanges(sheet) {
    const item = this.find(sheet.id);
    if (item.members || !this._hass.config.components.includes("logbook")) return;
    const ids = [...new Set([item.id, item.entity])].filter(Boolean), now = Date.now();
    try {
      const events = await this._hass.callWS({ type: "logbook/get_events", start_time: new Date(now - 3 * 86400000).toISOString(), end_time: new Date(now).toISOString(), entity_ids: ids });
      sheet.changes = changesOf(events, item.id);
    } catch (e) {
      return;     // the sheet is whole without them
    }
    if (this.sheet === sheet) this.draw();
  }

  itsChanges(item) {
    const t = this.t, { changes } = this.sheet;
    if (!changes) return [];
    const when = (ms) => { const at = nowAt(this.zone, new Date(ms)); return t.at(this.pastText(at.day), this.timeText(at.minutes)); };
    const state = (s) => (item.kind === "cover" ? (isOn(s) ? t.open : t.closed) : !isOn(s) ? t.off : MODE[s] && item.kind === "ac" ? `${t.on} · ${t.modes[MODE[s]]}` : t.on);
    const source = ({ source: [kind, name] }) => (kind === "automation" ? t.source.automation(this.called(name)) : t.source[kind]);
    return [this.section(t.changes, changes.length ? changes.slice(0, 5).map((c) => this.row(`change-${c.at}`, el("div", { className: "texts" }, el("b", { textContent: state(c.state) }), el("span", { textContent: `${when(c.at)} · ${source(c)}` }))))
      : [el("p", { className: "row soft", textContent: t.noChanges })])];
  }

  pastText(day) {
    return day === nowAt(this.zone).day ? this.t.today : new Intl.DateTimeFormat(this._hass.language, { timeZone: "UTC", weekday: "long" }).format(new Date(day));
  }
}

function sourceOf(event) {
  if (event.context_user_id) return ["hand"];
  if (event.context_event_type === "automation_triggered") return ["automation", event.context_name || event.context_entity_id_name];
  return event.context_event_type || event.context_domain ? ["ha"] : null;
}

/** [{ at, state, source: [kind, name?] }] of `id`, the last one first. An AC or a boiler reports a command by itself a moment after
 *  the product's switch, whose event says who sent it. */
export function changesOf(events, id) {
  const all = events.filter((e) => e.state && !GONE.includes(e.state)).sort((a, b) => a.when - b.when), changes = [];
  for (const e of all.filter((x) => x.entity_id === id)) {
    const last = changes.at(-1), before = changes.at(-2);
    if (last?.state === e.state) continue;
    if (last && before?.state === e.state && e.when - last.when < FLICKER) { changes.pop(); continue; }     // back to what it was at once
    const sent = all.filter((x) => x.entity_id !== id && sourceOf(x) && isOn(x.state) === isOn(e.state) && e.when - x.when >= 0 && e.when - x.when <= SAME_COMMAND).at(-1);
    changes.push({ when: e.when, at: e.when * 1000, state: e.state, source: sourceOf(e) || (sent && sourceOf(sent)) || ["outside"] });
  }
  return changes.reverse();
}

class HomePage extends Devices {
  static page = true;
  static style = `${this.style}${LOOK}`;
}
class DevicesCard extends Devices {
  static style = `${this.style}${LOOK}
  :host { padding: 0; background: none; }`;
}

// A page that was open during an update has the old ones
for (const [name, element] of [["switcher-home-trial-home", HomePage], ["switcher-home-trial-devices", DevicesCard]]) {
  if (!customElements.get(name)) customElements.define(name, element);
}
