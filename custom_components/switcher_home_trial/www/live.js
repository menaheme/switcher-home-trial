// What the home page and the timings page both follow: the schedules, today's kind and the coming special days, what each AC
// can be set to, and how a day, a time and an AC's settings are written.

import { dayEntities, shownName } from "./discover.js";
import { learn } from "./names.js";
import { GONE, Page, el } from "./page.js";
import { listAll } from "./schedules.js";
import { sensorsOf } from "./sensors.js";
import { SPECIAL, daysBetween, daysOf, nextRun, nowAt, onceOn, readTime, sunOf } from "./timing-model.js";

const HOME = "switcher_home_trial/home";
export const FANS = ["auto", "low", "medium", "high"];

export const LIVE = {
  he: {
    fans: { auto: "אוטומטי", low: "נמוך", medium: "בינוני", high: "גבוה" }, fan: "מאוורר", degrees: (n) => `${n}°`,
    weekdays: { sun: "א׳", mon: "ב׳", tue: "ג׳", wed: "ד׳", thu: "ה׳", fri: "ו׳", sat: "ש׳" }, daily: "כל יום", notHoly: "לא בשבת וחג", once: (day) => `פעם אחת: ${day}`, withCondition: "עם תנאי",
    about: "בערך ", at: (day, time) => `${day} ב-${time}`, next: (when) => `הבא: ${when}`, noNext: "אין הפעלה קרובה", isOff: "התזמון כבוי",
    sun: { sunrise: "זריחה", sunset: "שקיעה" }, noScheduler: "כדי לתזמן צריך להתקין את התוסף Scheduler.",
  },
  en: {
    fans: { auto: "automatic", low: "low", medium: "medium", high: "high" }, fan: "fan", degrees: (n) => `${n}°`,
    weekdays: { sun: "Sun", mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat" }, daily: "Every day", notHoly: "not on Shabbat and holidays", once: (day) => `Once: ${day}`, withCondition: "With a condition",
    about: "about ", at: (day, time) => `${day} at ${time}`, next: (when) => `Next: ${when}`, noNext: "Nothing coming up", isOff: "This schedule is off",
    sun: { sunrise: "Sunrise", sunset: "Sunset" }, noScheduler: "Schedules need the Scheduler integration to be installed.",
  },
};
export const withLive = (text) => ({ he: { ...LIVE.he, ...text.he }, en: { ...LIVE.en, ...text.en } });

/** The holidays' calendar for a year from now, as Home Assistant answers */
export function holidaysAhead(hass, calendar) {
  const [start, end] = [0, 365 * 86400000].map((ms) => new Date(Date.now() + ms).toISOString());
  return hass.callApi("GET", `calendars/${calendar}?start=${start}&end=${end}`);
}

/** An event's days. Its end isn't in it any more */
export function eventDays(hass, { start, end }) {
  const at = (when) => new Date(when.dateTime || `${when.date}T00:00:00`), first = at(start);
  return new Intl.DateTimeFormat(hass.language, { weekday: "short", day: "numeric", month: "long", year: "numeric" }).formatRange(first, new Date(Math.max(first, at(end) - 1)));
}

export class LivePage extends Page {
  schedules = null;       // as the Scheduler lists them; null while that isn't known

  get zone() { return this._hass.config.time_zone; }
  get hasScheduler() { return this._hass.config.components.includes("scheduler"); }

  // The thermometers that are shown. What was chosen can be known later than the states
  get sensors() {
    const hass = this._hass, chosen = this.known?.sensors;
    if (this.measured?.hass !== hass || this.measured.chosen !== chosen) this.measured = { hass, chosen, all: chosen ? sensorsOf(hass, chosen) : [] };
    return this.measured.all;
  }

  // Before anything is drawn for a change
  settle() {}

  // The entities whose states are shown. A change of any other isn't worth building the page for
  watched() { return []; }

  connectedCallback() {
    this.tick = setInterval(() => { if (this._hass) this.draw(); }, 30000);   // times left, next runs
    if (this._hass) this.follow();
  }

  disconnectedCallback() {
    clearInterval(this.tick);
    clearTimeout(this.soon);
    this.following?.then((stop) => stop?.());
    this.following = this.begun = null;
  }

  set hass(hass) {
    if (this._hass?.connected === false && hass.connected) this.stale = true;   // what was missed meanwhile isn't told
    super.hass = hass;
    if (this.isConnected && (this.stale || !this.begun)) this.follow();
  }

  changed() {
    const { states, entities, devices, areas, language } = this._hass, ids = this.ids = dayEntities(this._hass);
    const acs = this.items.filter((i) => i.kind === "ac" && i.entity);
    const depends = JSON.stringify([acs.map((i) => i.entity), states[ids.day_type]?.state, states[ids.day_type]?.attributes, states[ids.holidays]]);
    if (depends !== this.depends && this.depends !== undefined) this.ask();
    this.depends = depends;
    this.settle();
    const seen = [entities, devices, areas, language, ...[...this.watched(), ...Object.values(ids), "sun.sun"].map((id) => states[id])];
    if (this.seen?.length === seen.length && seen.every((x, n) => x === this.seen[n])) return;
    this.seen = seen;
    this.draw();
  }

  follow() {
    this.stale = false;
    this.begun = true;
    this.ask();
    this.load();
    if (!this.following && this.hasScheduler) {
      this.following = this._hass.connection.subscribeMessage(() => {
        clearTimeout(this.soon);
        this.soon = setTimeout(() => this.load(), 300);     // one change sends several
      }, { type: "scheduler_updated" }).catch(() => null);
    }
  }

  // What the integration knows. An answer to an older question is dropped
  async ask() {
    const asked = this.asked = (this.asked || 0) + 1;
    try {
      const known = await this._hass.callWS({ type: HOME });
      if (asked === this.asked) {
        this.known = known;
        learn(known);
        this.reread();
        this.problems.delete("known");
      }
    } catch (e) {
      if (asked === this.asked) this.problems.set("known", this.why(e));
    }
    this.draw();
  }

  async load() {
    if (!this.hasScheduler) return;
    const listing = this.listing = (this.listing || 0) + 1;
    try {
      const all = await listAll(this._hass);
      if (listing !== this.listing) return;
      this.schedules = all.filter((s) => s.schedule_id && s.timeslots?.length);     // a new one is listed without them for a moment
      this.problems.delete("schedules");
    } catch (e) {
      if (listing === this.listing) this.problems.set("schedules", this.why(e));
    }
    this.draw();
  }

  // --- AC settings ---

  /** { mode: { temperatures, fans } } that every AC of the item can do, or null */
  settingsFor(item) {
    const acs = (item?.members || [item?.id]).map((id) => this.known?.acs[this.items.find((i) => i.id === id)?.entity]);
    if (!item?.entity || !/^ac/.test(item.kind) || !acs.length || !acs.every(Boolean)) return null;
    const all = (lists) => lists[0].filter((x) => lists.every((l) => l.includes(x)));
    const found = {};
    for (const mode of Object.keys(acs[0]).filter((m) => acs.every((ac) => ac[m]))) {
      const has = { temperatures: all(acs.map((ac) => ac[mode].temperatures)), fans: FANS.filter((f) => acs.every((ac) => ac[mode].fans.includes(f))) };
      if (has.fans.length && (has.temperatures.length || acs.every((ac) => !ac[mode].temperatures.length))) found[mode] = has;
    }
    return Object.keys(found).length ? found : null;
  }

  /** `asked` as this AC can do it: a mode it has, with its nearest temperature */
  fitted(asked, settings) {
    const mode = settings[asked.mode] ? asked.mode : Object.keys(settings)[0], { temperatures, fans } = settings[mode];
    const near = temperatures.length ? temperatures.reduce((a, b) => (Math.abs(b - (asked.temperature ?? 24)) < Math.abs(a - (asked.temperature ?? 24)) ? b : a)) : null;
    return { mode, ...(near === null ? {} : { temperature: near }), fan: fans.includes(asked.fan) ? asked.fan : fans[0] };
  }

  /** What an AC turns on with by itself: { mode, temperature?, fan? }, or null. A group has none of its own */
  ownSettings(item) {
    const { on_mode: mode, on_temperature: temperature, on_fan: fan } = this._hass.states[item?.entity]?.attributes || {};
    return mode ? { mode, ...(temperature ? { temperature } : {}), ...(fan ? { fan } : {}) } : null;
  }

  settingsText({ mode, temperature, fan }) {
    const t = this.t;
    return [t.modes[mode], temperature && t.degrees(temperature), fan && `${t.fan} ${t.fans[fan]}`].filter(Boolean).join(" · ");
  }

  // --- schedules ---

  // The coming days that aren't regular. Today is what the day entity says: someone may have chosen another kind for it
  get special() {
    if (!this.known) return undefined;
    const { [nowAt(this.zone).day]: planned, ...days } = this.known.days, now = this._hass.states[this.ids.day_type]?.state ?? "unknown";
    const kind = GONE.includes(now) ? planned : now;
    return SPECIAL.includes(kind) ? { ...days, [nowAt(this.zone).day]: kind } : days;
  }

  get clock() { return { ids: this.ids, special: this.special, sun: sunOf(this._hass), now: nowAt(this.zone), zone: this.zone, states: this._hass.states }; }

  isOn(s) { return s.enabled && !(s.repeat_type !== "repeat" && this._hass.states[s.entity_id]?.state === "completed"); }

  timeText(minutes) { return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`; }

  /** "07:00", or "Sunset −0:30" */
  startText(start) {
    const time = readTime(start);
    if (!time) return start;
    if (time.base === "fixed") return time.time;
    const n = Math.abs(time.offset);
    return `${this.t.sun[time.base]}${n ? ` ${time.offset < 0 ? "−" : "+"}${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}` : ""}`;
  }

  dayText(day) {
    const n = daysBetween(nowAt(this.zone).day, day);
    if (n === 0 || n === 1) return n ? this.t.tomorrow : this.t.today;
    return new Intl.DateTimeFormat(this._hass.language, { timeZone: "UTC", weekday: "long", ...(n < 7 ? {} : { day: "numeric", month: "numeric" }) }).format(new Date(day));
  }

  /** What a schedule does next, in words. Empty while the coming days aren't known */
  nextText(s, clock = this.clock) {
    const t = this.t;
    if (!this.isOn(s)) return t.isOff;
    const next = nextRun(s, clock);
    if (next === undefined) return "";
    return next ? t.next(t.at(this.dayText(next.day), `${next.about ? t.about : ""}${this.timeText(next.minutes)}`)) : t.noNext;
  }

  /** "Every day", "Sun–Thu, not on Shabbat and holidays", "Shabbat", "Once: tomorrow" */
  daysText(s) {
    const t = this.t, days = daysOf(s, this.ids);
    if (!days) return t.withCondition;
    if (onceOn(s)) return t.once(this.dayText(onceOn(s)));
    if (days.mode === "kinds") return days.kinds.map((k) => t.dayKinds[k]).join(", ");
    return [this.weekText(days.weekdays), days.notHoly && t.notHoly].filter(Boolean).join(", ");
  }

  weekText(weekdays) {
    const t = this.t, order = Object.keys(t.weekdays), runs = [];
    if (weekdays.length === 7) return t.daily;
    for (const d of order.filter((x) => weekdays.includes(x))) {
      const last = runs.at(-1);
      if (last && order.indexOf(last.at(-1)) === order.indexOf(d) - 1) last.push(d);
      else runs.push([d]);
    }
    return runs.flatMap((r) => (r.length > 2 ? [`${t.weekdays[r[0]]}–${t.weekdays[r.at(-1)]}`] : r.map((d) => t.weekdays[d]))).join(", ");
  }

  nameOf(id) { return shownName(this._hass, id); }

  icon(name) {
    const icon = el("ha-icon", {});
    icon.setAttribute("icon", `mdi:${name}`);
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  // A switch that is drawn as one. `on` is null when that isn't known
  toggle(id, label, on, onClick, { disabled = false, busy } = {}) {
    const b = this.button(id, "", onClick, { disabled, busy });
    b.className = "sw";
    b.append(el("i"));
    b.setAttribute("role", "switch");
    b.setAttribute("aria-label", label);
    b.setAttribute("aria-checked", on === null ? "mixed" : on);
    return b;
  }

  chip(id, text, pressed, onClick, more) {
    const b = this.button(id, text, onClick, more);
    b.classList.add("chip");
    b.setAttribute("aria-pressed", pressed);
    return b;
  }
}

export const KIND_ICON = { light: "lightbulb-outline", light_group: "lightbulb-group-outline", ac: "air-conditioner", ac_group: "air-conditioner", boiler: "water-boiler", plug: "power-plug-outline", cover: "window-shutter",
  room: "thermometer", fridge: "fridge-outline", freezer: "snowflake" };

export const LIVE_STYLE = `
  .item { --dev: #64748b; display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; padding-inline-end: 6px; }
  .item + .item { border-top: 1px solid var(--divider-color); }
  [data-kind^="light"] { --dev: #b7791f; }
  [data-kind^="ac"] { --dev: #0e7490; }
  [data-kind="boiler"] { --dev: #c2410c; }
  [data-kind="plug"] { --dev: #7c3aed; }
  [data-kind="room"] { --dev: #0f766e; }
  [data-kind="cover"] { --dev: #475569; }
  [data-kind="fridge"], [data-kind="freezer"] { --dev: #2563eb; }
  .open { display: flex; align-items: flex-start; gap: 12px; width: 100%; padding: 12px 14px; border: 0; background: none; text-align: start; }
  div.open { cursor: default; }
  .open:focus-visible { outline-offset: -2px; }
  .texts { flex: 1; min-width: 0; display: grid; gap: 3px; overflow-wrap: anywhere; font-size: 13px; color: var(--secondary-text-color); }
  .texts b { font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
  .more { grid-column: 1 / -1; display: grid; gap: 8px; padding: 0 14px 12px; }
  .more:empty { display: none; }
  .circle { flex: none; display: grid; place-content: center; width: 40px; height: 40px; border-radius: 50%; color: var(--dev);
    background: color-mix(in srgb, var(--dev) 16%, transparent); }
  button.sw { width: 52px; min-height: 44px; padding: 0; border: 0; background: none; display: grid; place-content: center; }
  .sw i { position: relative; display: block; width: 40px; height: 22px; border-radius: 11px; background: var(--disabled-text-color, #9ca3af); }
  .sw i::after { content: ""; position: absolute; top: 2px; inset-inline-start: 2px; width: 18px; height: 18px; border-radius: 50%; background: #fff; }
  .sw[aria-checked="true"] i { background: var(--primary-color); }
  .sw[aria-checked="true"] i::after { inset-inline-start: 20px; }
  .sw[aria-checked="mixed"] i::after { inset-inline-start: 11px; }
  .sw[aria-busy="true"] i { opacity: .5; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  button.chip { border-radius: 22px; min-width: 44px; }
  button.chip[aria-pressed="true"] { color: var(--text-primary-color, #fff); background: var(--primary-color); border-color: var(--primary-color); }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px; }
  .tile { padding: 10px 14px; border: 1px solid var(--divider-color); border-radius: 14px; background: var(--card-background-color); }
  .tile b { display: block; font-size: 16px; font-weight: 600; }
  .tile span { font-size: 13px; color: var(--secondary-text-color); }`;
