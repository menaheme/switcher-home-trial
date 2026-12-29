// Two cards for any home: the devices page (switcher-home-trial-devices) and a form that creates one schedule, off
// (switcher-home-trial-schedule). Rooms and devices come from discover.js; nothing about a home is written here.
// Hebrew or English follows Home Assistant's language. Device and room names are shown as Home Assistant has them.

import { discover } from "./discover.js";
import { createSchedule } from "./schedules.js";

const WAIT_MS = { ac: 20000, ac_group: 20000, other: 10000 };   // how long a device may take to report the new state
const GONE = ["unavailable", "unknown"];

const TEXT = {
  he: {
    all: "כל הבית", noRoom: "ללא חדר", on: "פועל", off: "כבוי", open: "פתוח", closed: "סגור", gone: "לא מחובר",
    some: (n, all) => `${n} מתוך ${all}`, notSet: "עוד לא הוגדר", busy: "שולח…", failed: "אין תגובה", rejected: "הפקודה נכשלה",
    empty: "לא נמצאו מכשירי Switcher", device: "מכשיר", action: "פעולה", turnOn: "הדלקה", turnOff: "כיבוי", doOpen: "פתיחה", doClose: "סגירה",
    time: "שעה", days: "ימים", daily: "כל יום", shabbat: "שבת", create: "יצירה (כבוי)", made: (n) => `נוצר, כבוי: ${n}`,
    left: (n) => `נשאר תזמון שצריך למחוק ביד: ${n}`, notMade: "לא נוצר", season: "המזגנים נדלקים על", cool: "קירור", heat: "חימום",
  },
  en: {
    all: "Whole home", noRoom: "No room", on: "On", off: "Off", open: "Open", closed: "Closed", gone: "Not connected",
    some: (n, all) => `${n} of ${all}`, notSet: "Not set up yet", busy: "Sending…", failed: "No response", rejected: "The command failed",
    empty: "No Switcher devices found", device: "Device", action: "Action", turnOn: "Turn on", turnOff: "Turn off", doOpen: "Open", doClose: "Close",
    time: "Time", days: "Days", daily: "Every day", shabbat: "Shabbat", create: "Create (off)", made: (n) => `Created, off: ${n}`,
    left: (n) => `A schedule was left that has to be deleted by hand: ${n}`, notMade: "Not created", season: "ACs turn on with", cool: "Cooling",
    heat: "Heating",
  },
};
const isHebrew = (hass) => /^(he|iw)/.test(hass.language || "");
const textFor = (hass) => TEXT[isHebrew(hass) ? "he" : "en"];

const STYLE = `
  :host { display: block; color: var(--primary-text-color); }
  * { box-sizing: border-box; }
  .wrap { max-width: 720px; margin: 0 auto; display: flex; flex-direction: column; gap: 18px; }
  h2 { margin: 0 4px 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  .list { border: 1px solid var(--divider-color); border-radius: 14px; overflow: hidden; background: var(--card-background-color); }
  .row { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 56px; padding: 8px 14px; border: 0; text-align: start;
    font: inherit; color: inherit; background: none; cursor: pointer; }
  .row + .row { border-top: 1px solid var(--divider-color); }
  .row:disabled { cursor: default; color: var(--secondary-text-color); }
  .row:focus-visible, form :focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .state { flex: none; font-size: 13px; color: var(--secondary-text-color); }
  .row[aria-pressed="true"] .state { color: var(--primary-color); font-weight: 600; }
  .row[data-problem] .state, .season [role="alert"] { color: var(--error-color, #b42318); }
  .season { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 0 4px; font-size: 14px; }
  .season .name { flex: 1 0 auto; }
  .season button { font: inherit; min-height: 44px; min-width: 84px; padding: 0 12px; border-radius: 22px; border: 1px solid var(--divider-color);
    color: inherit; background: var(--card-background-color); cursor: pointer; }
  .season button[aria-pressed="true"] { color: var(--text-primary-color, #fff); background: var(--primary-color); border-color: var(--primary-color); }
  .season button:disabled { opacity: .6; cursor: default; }
  .season button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  form { display: grid; gap: 12px; padding: 14px; border: 1px solid var(--divider-color); border-radius: 14px; background: var(--card-background-color); }
  label { display: grid; gap: 4px; font-size: 13px; color: var(--secondary-text-color); }
  select, input, form button { font: inherit; min-height: 44px; padding: 0 10px; width: 100%; border-radius: 8px; border: 1px solid var(--divider-color);
    color: var(--primary-text-color); background: var(--primary-background-color); }
  form button { background: var(--primary-color); color: var(--text-primary-color, #fff); cursor: pointer; }
  form button:disabled { opacity: .6; cursor: default; }
  .result:empty { display: none; }`;

const isOn = (state) => !GONE.includes(state) && state !== "off" && state !== "closed";

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

class HomeCard extends HTMLElement {
  setConfig(config) { this.config = config; }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (old && old.states === hass.states && old.entities === hass.entities && old.devices === hass.devices && old.areas === hass.areas
      && old.language === hass.language) return;
    this.dir = isHebrew(hass) ? "rtl" : "ltr";
    this.home = discover(hass);
    this.changed();
  }

  get root() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" }).append(el("style", { textContent: STYLE }), el("div", { className: "wrap" }));
    return this.shadowRoot.querySelector(".wrap");
  }

  getCardSize() { return 6; }
}

class DevicesCard extends HomeCard {
  pending = new Map();    // item id -> { on, timer } while a command is on its way
  problems = new Map();   // item id -> text, until the next tap or the next change of that device

  changed() {
    for (const [id, { on }] of this.pending) {
      const item = this.find(id);
      if (!item || this.reached(item, on)) this.finish(id);
    }
    this.draw();
  }

  disconnectedCallback() { for (const id of [...this.pending.keys()]) this.finish(id); }

  find(id) { return [...this.home.whole, ...this.home.rooms.flatMap((r) => r.items)].find((i) => i.id === id); }

  // Whether every device that is connected is in the state a tap asked for
  reached(item, on) {
    const states = (item.members || [item.id]).map((id) => this._hass.states[id]?.state ?? "unavailable").filter((s) => !GONE.includes(s));
    return states.length > 0 && states.every((s) => isOn(s) === on);
  }

  // { on: true | false | null (partly on, or not connected), any: whether something is on, text }
  stateOf(item) {
    const t = textFor(this._hass), read = (id) => this._hass.states[id]?.state ?? "unavailable";
    if (item.members) {
      const states = item.members.map(read), known = states.filter((s) => !GONE.includes(s)), n = known.filter(isOn).length;
      if (!known.length) return { on: null, gone: true, text: t.gone };
      const all = n === states.length, none = n === 0 && known.length === states.length;
      return { on: all ? true : none ? false : null, any: n > 0, text: all ? t.on : none ? t.off : t.some(n, states.length) };
    }
    const s = read(item.id), on = isOn(s), any = on;
    if (GONE.includes(s)) return { on: null, gone: true, text: t.gone };
    if (!item.entity) return { on, any, text: t.notSet };
    return { on, any, text: item.kind === "cover" ? (on ? t.open : t.closed) : on ? t.on : t.off };
  }

  async tap(item) {
    if (this.pending.has(item.id)) return;
    const on = !this.stateOf(item).any;   // a group that is partly on turns off first
    const [domain, service] = item.kind === "cover" ? ["cover", on ? "open_cover" : "close_cover"]
      : [item.entity.split(".")[0], on ? "turn_on" : "turn_off"];
    const t = textFor(this._hass);
    this.problems.delete(item.id);
    this.pending.set(item.id, { on, timer: setTimeout(() => this.finish(item.id, t.failed), WAIT_MS[item.kind] || WAIT_MS.other) });
    this.draw();
    try {
      await this._hass.callService(domain, service, { entity_id: item.entity });
    } catch (e) {
      this.finish(item.id, t.rejected);
    }
  }

  finish(id, problem) {
    const op = this.pending.get(id);
    if (!op) return;
    clearTimeout(op.timer);
    this.pending.delete(id);
    if (problem) { this.problems.set(id, problem); this.draw(); }
  }

  // Changes what the ACs get the next time they are turned on. Sends nothing to them now.
  async choose(option) {
    const id = this.home.season;
    this.problems.delete(id);
    this.draw();
    try {
      await this._hass.callService("select", "select_option", { entity_id: id, option });
    } catch (e) {
      this.problems.set(id, textFor(this._hass).rejected);
      this.draw();
    }
  }

  season(look) {
    const t = textFor(this._hass);
    const button = (option) => {
      const b = el("button", { type: "button", textContent: t[option], disabled: look.gone });
      b.dataset.id = `season-${option}`;
      b.setAttribute("aria-pressed", look.now === option);
      b.addEventListener("click", () => this.choose(option));
      return b;
    };
    const row = el("div", { className: "season" }, el("span", { className: "name", textContent: t.season }), button("cool"), button("heat"));
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", t.season);
    if (look.problem) {
      row.append(el("span", { textContent: look.problem }));
      row.lastChild.setAttribute("role", "alert");
    }
    return row;
  }

  look(item) {
    const s = this.stateOf(item), busy = this.pending.has(item.id), problem = !busy && !s.gone && this.problems.get(item.id);
    return { id: item.id, kind: item.kind, name: item.name, on: s.on, problem: !!problem, disabled: !!s.gone || !item.entity, busy,
      text: busy ? textFor(this._hass).busy : problem || s.text };
  }

  row(look) {
    const row = el("button", { className: "row", type: "button", disabled: look.disabled },
      el("span", { className: "name", textContent: look.name }), el("span", { className: "state", textContent: look.text }));
    row.dataset.id = look.id;
    row.dataset.kind = look.kind;
    if (look.problem) row.dataset.problem = "";
    if (look.busy) row.setAttribute("aria-busy", "true");   // not disabled: that would lose the keyboard focus
    if (look.on !== null) row.setAttribute("aria-pressed", look.on);
    row.addEventListener("click", () => this.tap(this.find(look.id)));
    return row;
  }

  draw() {
    const t = textFor(this._hass);
    const parts = [{ name: t.all, items: this.home.whole }, ...this.home.rooms.map((r) => ({ name: r.name || t.noRoom, items: r.items }))]
      .filter((p) => p.items.length).map((p) => ({ name: p.name, rows: p.items.map((i) => this.look(i)) }));
    // Home Assistant sends a new state every few seconds: a page that didn't change isn't drawn again, so no tap is lost
    const id = this.home.season, now = id && this._hass.states[id].state;
    const season = id && { now, gone: GONE.includes(now), problem: this.problems.get(id) };
    const shown = JSON.stringify([parts, season, t.empty]);
    if (shown === this.shown) return;
    this.shown = shown;
    const focused = this.shadowRoot?.activeElement?.dataset.id;
    this.root.replaceChildren(...(season ? [this.season(season)] : []), ...(parts.length ? parts.map((p) => el("section", {},
      el("h2", { textContent: p.name }), el("div", { className: "list" }, ...p.rows.map((r) => this.row(r))))) : [el("p", { textContent: t.empty })]));
    if (focused) this.root.querySelector(`[data-id="${CSS.escape(focused)}"]`)?.focus();
  }
}

class ScheduleCard extends HomeCard {
  // The form is drawn again only when what it offers changes, so a choice isn't lost while devices switch
  changed() {
    const items = [...this.home.whole.map((i) => [i, null]), ...this.home.rooms.flatMap((r) => r.items.map((i) => [i, r.name]))]
      .filter(([i]) => i.entity);
    const offered = JSON.stringify([this.dir, items.map(([i, room]) => [i.id, i.name, room])]);
    if (offered === this.offered) return;
    this.offered = offered;
    this.items = items.map(([i]) => i);
    const t = textFor(this._hass);
    if (!items.length) return this.root.replaceChildren(el("p", { textContent: t.empty }));
    const choice = (name, label, options) => el("label", { textContent: label },
      el("select", { name }, ...options.map(([value, text]) => el("option", { value, textContent: text }))));
    this.form = el("form", {},
      choice("device", t.device, items.map(([i, room]) => [i.id, room ? `${i.name} · ${room}` : i.name])),
      choice("action", t.action, []),
      el("label", { textContent: t.time }, el("input", { name: "time", type: "time", required: true })),
      choice("days", t.days, [["daily", t.daily], ["shabbat", t.shabbat]]),
      el("button", { type: "submit", textContent: t.create }),
      el("div", { className: "result", role: "status" }));
    const { device } = this.form.elements;
    device.addEventListener("change", () => this.actions());
    this.form.addEventListener("submit", (e) => { e.preventDefault(); this.create(); });
    this.root.replaceChildren(this.form);
    this.actions();
  }

  get item() { return this.items.find((i) => i.id === this.form.elements.device.value); }

  actions() {
    const t = textFor(this._hass);
    const [on, off] = this.item.kind === "cover" ? [t.doOpen, t.doClose] : [t.turnOn, t.turnOff];
    this.form.elements.action.replaceChildren(el("option", { value: "on", textContent: on }), el("option", { value: "off", textContent: off }));
  }

  async create() {
    const f = this.form.elements, t = textFor(this._hass), item = this.item, on = f.action.value === "on";
    const service = item.kind === "cover" ? (on ? "cover.open_cover" : "cover.close_cover") : `${item.entity.split(".")[0]}.turn_${on ? "on" : "off"}`;
    const shabbat = f.days.value === "shabbat";
    const result = this.form.querySelector(".result"), button = this.form.querySelector("button");
    result.textContent = t.busy;
    button.disabled = true;
    try {
      const made = await createSchedule(this._hass, {
        name: `${item.name} ${f.action.selectedOptions[0].textContent} ${f.time.value} ${f.days.selectedOptions[0].textContent}`,
        tags: shabbat ? ["שבת"] : [],
        weekdays: shabbat ? ["sat"] : ["daily"],
        slots: [{ start: `${f.time.value}:00`, actions: [{ service, entity_id: item.entity }] }],
      });
      result.textContent = t.made(made.name);
    } catch (err) {
      result.textContent = `${t.notMade}: ${err.message}${err.left ? `. ${t.left(err.left)}` : ""}`;
    }
    button.disabled = false;
  }
}

customElements.define("switcher-home-trial-devices", DevicesCard);
customElements.define("switcher-home-trial-schedule", ScheduleCard);
