// The timings page (in the sidebar), and the same list as a card. Shows the Scheduler's schedules by day: every day, Shabbat,
// holidays; each in a card of its own, called after what it switches. Adds, changes, deletes and switches them, and lists the
// coming holidays. Nothing about a home is written here. The setup page's step has the card too.
//
// A schedule that this page can't show whole in its form is only listed, and can be turned on and off.
// Whatever would make the Scheduler act at once (see schedules.js) is asked about first.

import { nameOf } from "./discover.js";
import { everyName, secondOf, secondRoom } from "./names.js";
import { COMMON, GONE, el } from "./page.js";
import { KIND_ICON, LIVE, LIVE_STYLE, LivePage, eventDays, holidaysAhead, withLive } from "./live.js";
import { deleteSchedule, saveSchedule, setEnabled, startOn } from "./schedules.js";
import { SPECIAL, WEEK, addDays, barOf, daysOf, entitiesOf, inSlotNow, nextRun, onceOn, read, runsOnKind, slotMinutes, thingsOf, turnsOff, write, wrong } from "./timing-model.js";

const TABS = { week: [], shabbat: ["shabbat_eve", "shabbat"], holiday: ["holiday_eve", "holiday"], calendar: null };
const SHOWN = 3;   // of a group's devices, before "more"
// What a new one can be for, in the order it is offered
const TYPES = { groups: /_group$/, lights: /^light$/, acs: /^ac$/, others: /^(boiler|plug)$/, covers: /^cover$/ };

const TEXT = withLive({
  he: {
    title: "תזמונים", tabs: { week: "כל השבוע", shabbat: "שבת", holiday: "חגים", calendar: "לוח שנה" }, change: "שינוי", byHand: "נבחר ידנית",
    untilTomorrow: "הבחירה היא להיום בלבד. אחרי ערב שבת או ערב חג, גם מחר יהיה שבת או חג.",
    legend: { on: "פועל", off: "כיבוי", nothing: "ללא פעולה" }, more: (n) => `עוד ${n}`, less: "פחות", onceWord: "פעם אחת",
    noHolidays: "אין חגים ביומן.", toCalendar: "הוספה או שינוי ביומן", calendarHelp: "כל אירוע ביומן \"חגים\" הופך את הימים שלו לחג.",
    which: "מה לתזמן?", what: "מה לעשות?", noDevices: "אין עדיין מכשירים שאפשר לתזמן.", onThenOff: (cover) => (cover ? "פתיחה, ואחר כך סגירה" : "הדלקה, ואחר כך כיבוי"),
    types: { groups: "קבוצות", lights: "אורות", acs: "מזגנים", others: "דוד ושקעים", covers: "תריסים" },
    add: "+ הוספת תזמון", none: "אין כאן תזמונים", alsoWeekly: "מה שמסומן \"כל השבוע\" פועל בכל שבוע, וגם ביום הזה.", onOff: (name) => `התזמון ${name}`, hours: "24 שעות",
    does: (on, cover) => (cover ? (on ? "פתיחה" : "סגירה") : on ? "הדלקה" : "כיבוי"), startsOn: (day) => `מתחיל: ${day}`,
    newOne: "תזמון חדש", edit: "עריכת תזמון", device: "מכשיר", devices: "מכשירים", pickDevice: "בחירת מכשיר", name: "שם", days: "מתי",
    byWeek: "לפי ימי השבוע", byKind: "שבתות וחגים", skipHoly: "לא בשבת ובחג", times: "שעות", action: "פעולה", base: "לפי", fixed: "שעה קבועה", time: "שעה",
    minutes: "דקות", side: "לפני או אחרי", before: "לפני", after: "אחרי", settings: "הגדרות המזגן", own: (what) => `כרגיל${what ? ` (${what})` : ""}`, other: "אחרות",
    mode: "מצב", temperature: "טמפרטורה", fanSpeed: "מאוורר", asEach: "כרגיל", removeTime: "הסרת השעה", addTime: "+ הוספת שעה", save: "שמירה", cancel: "ביטול", back: "חזרה",
    remove: "מחיקת התזמון", sure: "למחוק את התזמון?", yesRemove: "כן, למחוק", keep: "לא", saved: "התזמון נשמר", removed: "התזמון נמחק", saving: "שומר…",
    wrong: { device: "צריך לבחור מכשיר", days: "צריך לבחור לפחות יום אחד", times: "חסרה שעה", close: "בין שתי שעות צריכות להיות לפחות 2 דקות", name: "כבר יש תזמון בשם הזה" },
    nowSave: "השעה עכשיו היא אחת השעות של התזמון, ולכן הוא יפעל מיד עם השמירה.", nowOn: "השעה עכשיו היא אחת השעות של התזמון, ולכן הוא יפעל מיד עם ההדלקה.",
    act: "לשמור ולהפעיל עכשיו", turnOnNow: "להדליק ולהפעיל עכשיו", fromTomorrow: "להתחיל ממחר", startToday: "להתחיל כבר היום",
    readOnly: "בתזמון הזה יש משהו שהדף לא יודע לערוך. אפשר לשנות אותו בכרטיס של Scheduler.", onceOnly: "תזמון לפעם אחת. הוא נמחק לבד אחרי שיפעל. כדי לשנות אותו מוחקים, ואומרים אחר.",
    left: (n) => `נשאר תזמון שצריך למחוק ביד: ${n}`,
  },
  en: {
    title: "Timings", tabs: { week: "All week", shabbat: "Shabbat", holiday: "Holidays", calendar: "Calendar" }, change: "Change", byHand: "Chosen by hand",
    untilTomorrow: "This is only for today. After the eve of Shabbat or of a holiday, tomorrow is Shabbat or a holiday too.",
    legend: { on: "On", off: "Turns off", nothing: "Nothing" }, more: (n) => `${n} more`, less: "Less", onceWord: "Once",
    noHolidays: "There are no holidays in the calendar.", toCalendar: "Add or change days in the calendar", calendarHelp: "Every event in the calendar \"Holidays\" makes its days a holiday.",
    which: "What is it for?", what: "What should it do?", noDevices: "There are no devices to schedule yet.", onThenOff: (cover) => (cover ? "Open, then close" : "On, then off"),
    types: { groups: "Groups", lights: "Lights", acs: "ACs", others: "Boiler and plugs", covers: "Shutters" },
    add: "+ Add a schedule", none: "No schedules here", alsoWeekly: "Those marked \"All week\" run every week, and on this day too.", onOff: (name) => `Schedule ${name}`, hours: "24 hours",
    does: (on, cover) => (cover ? (on ? "Open" : "Close") : on ? "On" : "Off"), startsOn: (day) => `Starts: ${day}`,
    newOne: "New schedule", edit: "Change a schedule", device: "Device", devices: "Devices", pickDevice: "Pick a device", name: "Name", days: "When",
    byWeek: "By day of the week", byKind: "Shabbat and holidays", skipHoly: "Not on Shabbat and holidays", times: "Times", action: "Action", base: "By", fixed: "A fixed time", time: "Time",
    minutes: "Minutes", side: "Before or after", before: "before", after: "after", settings: "AC settings", own: (what) => `As usual${what ? ` (${what})` : ""}`, other: "Others",
    mode: "Mode", temperature: "Temperature", fanSpeed: "Fan", asEach: "As usual", removeTime: "Remove this time", addTime: "+ Add a time", save: "Save", cancel: "Cancel", back: "Back",
    remove: "Delete this schedule", sure: "Delete this schedule?", yesRemove: "Yes, delete it", keep: "No", saved: "The schedule was saved", removed: "The schedule was deleted", saving: "Saving…",
    wrong: { device: "Pick a device", days: "Pick at least one day", times: "A time is missing", close: "Two times have to be at least 2 minutes apart", name: "There is already a schedule with this name" },
    nowSave: "It is now one of this schedule's times, so it will act as soon as it is saved.", nowOn: "It is now one of this schedule's times, so it will act as soon as it is on.",
    act: "Save, and act now", turnOnNow: "Turn on, and act now", fromTomorrow: "Start tomorrow", startToday: "Start today",
    readOnly: "This schedule has something that this page can't change. Use the Scheduler's own card for it.", onceOnly: "A timing for one time. It is deleted by itself after it ran. To change it, delete it and say another.",
    left: (n) => `A schedule was left that has to be deleted by hand: ${n}`,
  },
});

// What a schedule's own name says about its days, in either language: it can be in another one than the page
const DAY_WORDS = new Set(["he", "en"].flatMap((l) => [...Object.values(COMMON[l].dayKinds), LIVE[l].daily, LIVE[l].notHoly, TEXT[l].tabs.week, TEXT[l].tabs.holiday])
  .concat("יומי", "שבועי", "Daily", "Weekly").map((w) => w.toLowerCase()));
const A_DAY = `(${["he", "en"].flatMap((l) => Object.values(LIVE[l].weekdays)).join("|")})`, WEEKDAYS = new RegExp(`^${A_DAY}(–${A_DAY})?$`, "i");

const LOOK = `${LIVE_STYLE}
  .tiles { grid-template-columns: 1fr 1fr; }
  button.tile { text-align: start; }
  .tile.hi { border-color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 10%, var(--card-background-color)); }
  .tile .top { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 6px; }
  .tile .change { color: var(--primary-color); font-weight: 600; }
  .panel { display: grid; gap: 10px; padding: 12px 14px; border: 1px solid var(--primary-color); border-radius: 14px; background: var(--card-background-color); }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 0 4px; font-size: 12px; color: var(--secondary-text-color); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend i { width: 16px; height: 8px; border-radius: 4px; background: var(--secondary-background-color, #e8ebef); }
  .legend .on { background: var(--primary-color); }
  .legend .no { width: 10px; height: 10px; border-radius: 50%; background: var(--disabled-text-color, #8c96a3); }
  .cards { display: grid; gap: 12px; }
  .card .item { border: 1px solid var(--divider-color); background: var(--card-background-color); }
  .card .item.also { border: 1px dashed color-mix(in srgb, var(--secondary-text-color) 45%, transparent);
    background: color-mix(in srgb, var(--card-background-color) 45%, var(--secondary-background-color, #e8ebef)); }
  .card .item + .item { border-top: 0; }
  .card .item:first-child { border-start-start-radius: 14px; border-start-end-radius: 14px; }
  .card .item:last-child { border-end-start-radius: 14px; border-end-end-radius: 14px; }
  .item .open { padding-bottom: 8px; }
  .under { grid-column: 1 / -1; min-width: 0; padding: 0 14px 10px; padding-inline-end: 8px; cursor: pointer; }
  .who { display: flex; flex-wrap: wrap; gap: 6px; }
  .who span, .who button { min-height: 0; padding: 4px 11px; border: 0; border-radius: 14px; font-size: 13px; line-height: 1.4; color: var(--secondary-text-color);
    background: var(--secondary-background-color, #e8ebef); overflow-wrap: anywhere; }
  .who button { position: relative; font-weight: 600; color: var(--primary-color); }
  .who button::after { content: ""; position: absolute; inset: -9px -4px; }
  .who .on { color: var(--dev); background: color-mix(in srgb, var(--dev) 16%, transparent); font-weight: 600; }
  .pill { margin-inline-end: 8px; padding: 3px 10px; border: 1px solid var(--divider-color); border-radius: 13px; font-size: 12px; font-weight: 600; white-space: nowrap;
    color: var(--secondary-text-color); background: var(--card-background-color); }
  button.pick { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 60px; padding: 8px 14px; border: 0; border-radius: 0; background: none; text-align: start; }
  .pick + .pick { border-top: 1px solid var(--divider-color); }
  .pick:focus-visible { outline-offset: -2px; }
  .weekdays { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
  .weekdays button.chip { min-width: 0; padding: 0; font-size: 14px; }
  .texts .next { font-size: 14px; color: var(--primary-text-color); }
  .off .open, .off .under { opacity: .55; }
  .track { position: relative; height: 12px; border-radius: 6px; background: var(--secondary-background-color, #e8ebef); }
  .blk { position: absolute; top: 0; bottom: 0; min-width: 8px; border-radius: 6px; background: var(--primary-color); }
  .pt { position: absolute; top: 1px; width: 10px; height: 10px; margin-left: -5px; border-radius: 50%; border: 2px solid var(--card-background-color);
    background: var(--disabled-text-color, #8c96a3); }
  .pt.on { background: var(--primary-color); }
  .also .track, .also .who span { background: color-mix(in srgb, var(--secondary-text-color) 18%, transparent); }
  .also .who .on { background: color-mix(in srgb, var(--dev) 16%, transparent); }
  .also .blk { background: color-mix(in srgb, var(--primary-color) 65%, var(--card-background-color)); }
  .hours { display: flex; justify-content: space-between; font-size: 11px; font-variant-numeric: tabular-nums; }
  button.add { border-style: dashed; color: var(--primary-color); min-height: 52px; }
  .question { display: grid; gap: 8px; padding: 12px 14px; border: 1px solid var(--primary-color); border-radius: 14px; }`;

class Timings extends LivePage {
  static text = TEXT;
  tab = "week";
  choosing = false;  // whether another kind of day is being chosen for today
  whole = new Set(); // the cards that show all the devices of their group
  adding = null;     // a new one before it has a form: { entity? }
  form = null;       // what is edited: the form of timing-model.js, with both choices of days, `was`, and the item's ID
  asking = null;     // what waits for "now or from tomorrow": a schedule's ID, or "save"

  watched() {
    const inside = (s) => entitiesOf(s).flatMap((e) => { const item = this.itemOf(e); return item ? item.members || [item.id] : []; });
    return [...(this.schedules || []).flatMap((s) => [s.entity_id, ...inside(s)]), ...this.items.flatMap((i) => (/^ac/.test(i.kind) && i.entity ? [i.entity] : []))];
  }

  connectedCallback() {
    super.connectedCallback();
    if (this._hass && this.tab === "calendar") this.askHolidays();   // it may have been left for the calendar
  }

  // An answer to an older question is dropped
  async askHolidays() {
    const question = this.dayQuestion = (this.dayQuestion || 0) + 1;
    let found = null, problem = null;
    try {
      found = await holidaysAhead(this._hass, this.ids.holidays);
    } catch (e) {
      problem = this.why(e);
    }
    if (question !== this.dayQuestion) return;
    if (found) this.holidays = found;
    problem ? this.problems.set("holidays", problem) : this.problems.delete("holidays");
    this.draw();
  }

  // Whoever holds the card (the setup page) hears that the list was read again
  async load() {
    await super.load();
    this.dispatchEvent(new Event("timings-read"));
  }

  why(e) { return super.why(e) + (e?.left ? `. ${this.t.left(e.left)}` : ""); }

  build() {
    const t = this.t, page = el("div", { className: "page" }, ...(this.constructor.page ? this.header(t.title) : []));
    if (!this.hasScheduler) page.append(...this.alert(t.noScheduler));
    else if (this.adding) page.append(...this.pick());
    else if (this.form) page.append(...this.editor());
    else page.append(...(this.config?.today === false ? [] : this.today()), ...this.problem("known"), ...this.problem("schedules"), ...this.list());
    return page;
  }

  // --- the list ---

  today() {
    const t = this.t, { today, day_type: type } = this.ids, states = this._hass.states;
    if (!today || !type) return [];
    const chosen = states[today].state, kind = states[type].state, { tomorrow } = states[type].attributes, look = (k) => (SPECIAL.includes(k) ? "tile hi" : "tile");
    const now = this.button("today", "", () => { this.choosing = !this.choosing; this.draw(); });
    now.className = look(kind);
    now.setAttribute("aria-expanded", this.choosing);
    now.append(el("span", { className: "top" }, t.today, el("span", { className: "change", textContent: `${t.change} ${this.choosing ? "▴" : "▾"}` })),
      el("b", { textContent: t.dayKinds[kind] || "…" }), ...(t.dayKinds[chosen] && chosen !== "auto" ? [el("span", { textContent: t.byHand })] : []));
    const choose = async (option) => {
      await this.run("today", async () => {
        await this._hass.callService("select", "select_option", { entity_id: today, option });
        this.choosing = false;
      });
      if (!this.choosing) this.shadowRoot.querySelector('[data-id="today"]')?.focus();
    };
    return [el("div", { className: "tiles" }, now, el("div", { className: look(tomorrow) }, el("span", { textContent: t.tomorrow }), el("b", { textContent: t.dayKinds[tomorrow] || "…" }))),
      ...(this.choosing ? [el("div", { className: "panel" }, el("div", { className: "chips" }, ...Object.keys(t.dayKinds).map((k) => this.chip(`kind-${k}`, t.dayKinds[k], chosen === k, () => choose(k)))),
        el("p", { className: "soft", textContent: t.untilTomorrow }))] : []),
      ...this.problem("today")];
  }

  list() {
    const t = this.t, clock = this.clock, kinds = TABS[this.tab], soft = (text) => el("p", { className: "soft", textContent: text });
    const there = { week: true, shabbat: this.ids.day_type, holiday: this.ids.day_type, calendar: this.ids.holidays && this.config?.today !== false };
    const tabs = el("div", { className: "chips" }, ...Object.keys(TABS).filter((k) => there[k]).map((k) => this.chip(`tab-${k}`, t.tabs[k], this.tab === k, () => {
      this.tab = k;
      this.draw();
      if (k === "calendar") this.askHolidays();
    })));
    if (this.tab === "calendar") return [tabs, ...this.coming()];
    const add = this.button("add", t.add, () => this.start(null));
    add.className = "add wide";
    if (!this.schedules) return [tabs, ...(this.problems.has("schedules") ? [this.button("again", t.retry, () => this.load())] : [soft(t.loading)])];
    const all = this.schedules.map((s) => ({ s, days: daysOf(s, this.ids), ...this.about(s), first: Math.min(...s.timeslots.map((slot) => slotMinutes(slot.start, clock.sun))) }))
      .sort((a, b) => a.title.localeCompare(b.title) || (onceOn(a.s) || "").localeCompare(onceOn(b.s) || "") || a.first - b.first || a.s.name.localeCompare(b.s.name));
    const cards = (title, found) => el("section", {}, ...(title ? [el("h3", { textContent: title })] : []), found.length ? el("div", { className: "cards" }, ...found) : soft(t.none));
    const card = (x, more = []) => el("div", { className: "card" }, this.schedule(x, clock), ...more);
    const top = [tabs, ...(all.length ? [this.legend()] : [])];
    if (!kinds.length) {
      const week = all.filter((x) => x.days?.mode === "week"), others = all.filter((x) => !x.days);
      return [...top, cards(null, week.map((x) => card(x))), ...(others.length ? [cards(t.withCondition, others.map((x) => card(x)))] : []), add];
    }
    let also = false;
    const sections = kinds.map((kind) => {
      const found = all.filter((x) => x.days?.mode === "kinds" && x.days.kinds.includes(kind)), under = new Map(found.map((x) => [x, []])), rest = [];
      // What runs on such a day every week is under what the same device does only on it
      for (const x of all.filter((y) => y.days?.mode === "week" && this.isOn(y.s) && (onceOn(y.s) ? clock.special?.[onceOn(y.s)] === kind : runsOnKind(y.days, kind)))) {
        const devices = x.items.map((i) => i.entity), same = found.filter((y) => y.items.some((i) => devices.includes(i.entity))).at(-1);
        (under.get(same) || rest).push(this.schedule(x, clock, kind));
        also = true;
      }
      return cards(t.dayKinds[kind], [...found.map((x) => card(x, under.get(x))), ...rest.map((row) => el("div", { className: "card" }, row))]);
    });
    return [...top, ...(also ? [soft(t.alsoWeekly)] : []), ...sections, add];
  }

  legend() {
    const { on, off, nothing } = this.t.legend, legend = el("div", { className: "legend" }, el("span", {}, el("i", { className: "on" }), on), el("span", {}, el("i", { className: "no" }), off), el("span", {}, el("i"), nothing));
    legend.setAttribute("aria-hidden", "true");
    return legend;
  }

  // The coming holidays. They are changed on Home Assistant's own calendar page
  coming() {
    const t = this.t, soft = (text) => el("p", { className: "soft", textContent: text }), failed = this.problems.has("holidays");
    const days = (this.holidays || []).map((e, n) => this.row(`holiday-${n}`, el("b", { textContent: this.called(e.summary) }), el("span", { className: "soft", textContent: eventDays(this._hass, e) })));
    return [...this.problem("holidays"), ...(failed ? [this.button("again", t.retry, () => this.askHolidays())] : []),
      ...(days.length ? [this.section(t.tabs.holiday, days)] : failed ? [] : [soft(this.holidays ? t.noHolidays : t.loading)]),
      soft(t.calendarHelp), el("div", {}, this.link("/calendar", t.toCalendar))];
  }

  roomOf(item) { return this.home.rooms.find((r) => r.items.includes(item))?.name; }

  // With its room, when another device has the same name
  labelOf(item) {
    const room = this.roomOf(item);
    return room && this.items.some((i) => i !== item && i.name === item.name) ? `${item.name} · ${room}` : item.name;
  }

  // A schedule by what it switches, and `more`: what its own name says beyond that and its days. That name can be in the other
  // language, and so can the devices in it
  about(s) {
    const named = (i) => (i.id ? i : { ...i, name: this.nameOf(i.entity), own: nameOf(this._hass, i.entity) }), items = thingsOf(s, this.items).map(named), labels = items.map((i) => (i.id ? this.labelOf(i) : i.name));
    const title = !labels.length ? this.called(s.name || "") : labels.length > SHOWN ? `${labels[0]} +${labels.length - 1}` : labels.join(", ");
    const each = entitiesOf(s).map((entity) => named(this.itemOf(entity) || { entity })), rooms = each.map((i) => this.home.rooms.find((r) => r.items.includes(i))).flatMap((r) => (r?.id ? everyName(r.own, secondRoom(r.id)) : []));
    const names = [labels.length ? title : s.name || "", ...[...items, ...each].flatMap((i) => everyName(i.own, secondOf(i.id || i.entity))),
      ...entitiesOf(s).flatMap((id) => everyName(nameOf(this._hass, id), secondOf(id)))].filter(Boolean).sort((a, b) => b.length - a.length);
    const more = (s.name || "").split(/\s+[–—·-]\s+|:\s+|,\s+/).map((part) => {
      const name = names.find((n) => part === n || part.startsWith(`${n} `)), rest = (name ? part.slice(name.length) : part).trim().replace(/^\((.*)\)$/, "$1");
      const days = rest.replace(/\s*\(\d+\)$/, "").replace(/\s*\d\d:\d\d$/, "");
      return !days || /^\+?\d+$/.test(days) || rooms.includes(days) || DAY_WORDS.has(days.toLowerCase()) || WEEKDAYS.test(days) ? "" : this.called(rest);
    }).filter(Boolean).join(" · ");
    return { title, more, items, members: items.length === 1 ? items[0].members || [] : items.flatMap((i) => i.members || i.id || []) };
  }

  itemOf(entity) { return this.items.find((i) => i.entity === entity); }

  // What a form is about. Several devices, as a spoken timing can have, are like a group of them
  itemFor({ entity, entities }) {
    if (!entities) return this.itemOf(entity);
    const items = entities.map((id) => this.itemOf(id));
    if (items.includes(undefined)) return undefined;
    const kinds = new Set(items.map((i) => i.kind.replace("_group", ""))), names = items.map((i) => i.name);
    return { kind: kinds.size === 1 ? [...kinds][0] : "several", entity: "several", names, members: items.flatMap((i) => i.members || [i.id]),
      name: names.length > 3 ? `${names[0]} +${names.length - 1}` : names.join(", ") };
  }

  // `also`: the kind of day it is listed under, though it runs every week
  schedule({ s, days, title, more, items, members }, clock, also = null) {
    const t = this.t, id = s.schedule_id, on = this.isOn(s), key = also ? `also-${also}-${id}` : id, line = (className, text) => (text ? [el("span", { className, textContent: text })] : []);
    const daily = days?.mode === "week" && days.weekdays.length === 7 && !days.notHoly && !onceOn(s);
    const open = this.button(`edit-${key}`, "", () => this.start(s, key));
    open.className = "open";
    open.append(el("span", { className: "circle" }, this.icon(KIND_ICON[items[0]?.kind] || "calendar-clock")), el("span", { className: "texts" }, el("b", { textContent: title }), ...line("name", more),
      ...line("next", also ? this.timesText(s) : this.nextLine(s, clock)), ...line("days", daily ? "" : this.daysText(s))));
    const item = el("div", { className: `item${on ? "" : " off"}${also ? " also" : ""}` }, open);
    item.dataset.row = `${also ? "also" : "s"}-${id}`;
    if (items[0]?.kind) item.dataset.kind = items[0].kind;
    const gone = !this._hass.states[s.entity_id] || this._hass.states[s.entity_id].state === "unavailable";
    item.append(also ? el("span", { className: "pill", textContent: onceOn(s) ? t.onceWord : t.tabs.week }) : this.toggle(`on-${id}`, t.onOff([title, more].filter(Boolean).join(" · ")), on, () => this.turn(s, !on), { disabled: gone, busy: this.working.has(id) }));
    // The button above is what the keyboard opens it with; a tap on the rest of the card does it too
    for (const part of [...(members.length ? [this.who(key, members)] : []), this.bar(s, clock.sun)]) {
      const under = el("div", { className: "under" }, part);
      under.addEventListener("click", (e) => { if (!e.target.closest("button")) this.start(s, key); });
      item.append(under);
    }
    if (!also) item.append(el("div", { className: "more" }, ...this.problem(id), ...(this.asking === id ? [this.question(t.nowOn, t.turnOnNow, () => this.turn(s, true, "now"), onceOn(s) ? null : () => this.turn(s, true, "tomorrow"))] : [])));
    return item;
  }

  membersOf(ids) { return ids.map((id) => this.items.find((i) => i.id === id) || { id, name: this.nameOf(id) }); }

  // By its room, when another one in the same group has the same name
  amongst(item, items) { return (items.some((i) => i !== item && i.name === item.name) && this.roomOf(item)) || item.name; }

  // The devices of a group, coloured when they are on
  who(key, members) {
    const t = this.t, items = this.membersOf(members);
    const few = items.length <= SHOWN + 1, all = few || this.whole.has(key), box = el("div", { className: "who" });
    for (const i of all ? items : items.slice(0, SHOWN)) {
      const state = this._hass.states[i.id]?.state;
      box.append(el("span", { className: state && !["off", "closed", ...GONE].includes(state) ? "on" : "", textContent: this.amongst(i, items) }));
    }
    if (few) return box;
    const more = this.button(`who-${key}`, all ? t.less : t.more(items.length - SHOWN), () => { all ? this.whole.delete(key) : this.whole.add(key); this.draw(); });
    more.setAttribute("aria-expanded", all);
    box.append(more);
    return box;
  }

  doesText(slot) { return this.t.does(!turnsOff(slot), (slot.actions[0]?.service || "").startsWith("cover.")); }

  slotText(slot) {
    const settings = this.settingsText(slot.actions[0]?.service_data || {});
    return `${this.doesText(slot)} ${this.startText(slot.start)}${settings && ` (${settings})`}`;
  }

  timesText(s) { return s.timeslots.map((slot) => this.slotText(slot)).join(" · "); }

  // "Next: tomorrow 18:00 on · 18:40 off". Empty while the coming days aren't known
  nextLine(s, clock) {
    const t = this.t, next = this.isOn(s) ? nextRun(s, clock) : null;
    if (!this.isOn(s)) return t.isOff;
    if (!next) return next === null ? t.noNext : "";
    const step = (slot, minutes, about) => {
      const more = [/^sun/.test(slot.start) && this.startText(slot.start), this.settingsText(slot.actions[0]?.service_data || {})].filter(Boolean).join(" · ");
      return `${about ? t.about : ""}${this.timeText(minutes)} ${this.doesText(slot).toLowerCase()}${more && ` (${more})`}`;
    };
    const first = s.timeslots[next.slot], order = [...s.timeslots].sort((a, b) => slotMinutes(a.start, clock.sun) - slotMinutes(b.start, clock.sun)), after = order[(order.indexOf(first) + 1) % order.length];
    const day = next.day === clock.now.day ? "" : `${next.day === this.tomorrow ? t.tomorrow.toLowerCase() : this.dayText(next.day)} `;
    return t.next([day + step(first, next.minutes, next.about), ...(!turnsOff(first) && turnsOff(after) ? [step(after, slotMinutes(after.start, clock.sun), day && /^sun/.test(after.start))] : [])].join(" · "));
  }

  bar(s, sun) {
    const { points, blocks } = barOf(s, sun), track = el("span", { className: "track" }), part = (minutes) => `${(minutes / 14.4).toFixed(2)}%`;
    track.style.display = "block";
    for (const b of blocks) {
      const block = el("span", { className: "blk" });
      block.style.left = part(b.from);
      block.style.width = part(b.to - b.from);
      track.append(block);
    }
    for (const p of points) {
      const point = el("span", { className: `pt${p.on ? " on" : ""}` });
      point.style.left = part(p.at);
      track.append(point);
    }
    const bar = el("div", { dir: "ltr" }, track, el("span", { className: "hours" }, ...["00", "06", "12", "18", "24"].map((h) => el("span", { textContent: h }))));
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", this.timesText(s));
    return bar;
  }

  question(text, now, onNow, onTomorrow) {
    const t = this.t, box = el("div", { className: "question" }, el("p", { textContent: text }),
      el("div", { className: "line" }, ...(onTomorrow ? [this.button("ask-tomorrow", t.fromTomorrow, onTomorrow, { main: true })] : []), this.button("ask-now", now, onNow), this.button("ask-back", t.back, () => { this.asking = null; this.draw(); })));
    box.setAttribute("role", "alert");
    return box;
  }

  get tomorrow() { return addDays(this.clock.now.day, 1); }

  turn(s, on, how) {
    this.asking = on && !how && inSlotNow(s, this.clock) ? s.schedule_id : null;
    if (this.asking) return this.draw();
    return this.run(s.schedule_id, async () => {
      if (how === "tomorrow") await startOn(this._hass, s, this.tomorrow);
      await setEnabled(this._hass, s, on);
      await this.load();
    });
  }

  // --- a new one, until it has a form ---

  // First what it is for, then what it does
  pick() {
    const t = this.t, title = el("h2", { className: "step", textContent: t.newOne, tabIndex: -1 }), item = this.itemOf(this.adding.entity);
    const back = this.button("cancel", item ? t.back : t.cancel, () => (item ? this.step({}) : this.close()));
    if (item) {
      const cover = item.kind === "cover", act = (id, text, ...does) => this.button(`act-${id}`, text, () => this.begin(item.entity, does));
      return [title, el("p", { textContent: this.labelOf(item) }), el("h3", { textContent: t.what }),
        act("on", t.does(true, cover), true), act("off", t.does(false, cover), false), act("both", t.onThenOff(cover), true, false), back];
    }
    const sections = Object.entries(TYPES).map(([type, kinds]) => [type, this.items.filter((i) => i.entity && kinds.test(i.kind))]).filter(([, items]) => items.length);
    return [title, el("p", { textContent: sections.length ? t.which : t.noDevices }), ...sections.map(([type, items]) => this.section(t.types[type], items.map((i) => this.offered(i)))), back];
  }

  offered(item) {
    const b = this.button(`pick-${item.entity}`, "", () => this.step({ entity: item.entity }));
    const what = item.members ? this.membersOf(item.members).map((i, _, all) => this.amongst(i, all)).join(", ") : this.roomOf(item);
    b.className = "pick";
    b.dataset.kind = item.kind;
    b.append(el("span", { className: "circle" }, this.icon(KIND_ICON[item.kind])), el("span", { className: "texts" }, el("b", { textContent: item.name }), ...(what ? [el("span", { textContent: what })] : [])));
    return b;
  }

  step(adding) {
    this.adding = adding;
    this.show();
  }

  begin(entity, does) {
    const week = this.tab === "week";
    this.adding = null;
    this.form = { was: null, name: "", entity, days: { mode: week ? "week" : "kinds", weekdays: [...WEEK], notHoly: false, kinds: [week ? "shabbat" : this.tab] }, times: does.map((on) => ({ on, base: "fixed", time: "" })) };
    this.show();
  }

  // Another screen of the same page
  show() {
    this.draw();
    this.shadowRoot.querySelector("h2.step").focus();
    this.scrollIntoView({ block: "start" });
  }

  // --- the form ---

  // Opens a schedule from one of its cards, or the steps to a new one
  start(s, card) {
    this.asking = this.removing = null;
    for (const key of ["save", "remove"]) this.problems.delete(key);
    this.opened = s ? `edit-${card}` : "add";
    if (!s) return this.step({});
    const form = read(s, this.ids, this.clock.now.day);
    if (!(form && this.itemFor(form))) this.form = { was: s, readOnly: true };
    else this.form = { ...form, was: s, days: { weekdays: [...WEEK], notHoly: false, kinds: ["shabbat"], ...form.days }, times: form.times.map((x) => ({ ...x, before: x.offset < 0 })) };
    return this.show();
  }

  close(said) {
    this.form = this.adding = this.asking = null;
    this.draw();
    this.shadowRoot.querySelector(`[data-id="${this.opened}"]`)?.focus();
    if (said) this.say(said);
  }

  editor() {
    const t = this.t, { form } = this, title = el("h2", { className: "step", textContent: form.was ? t.edit : t.newOne, tabIndex: -1 });
    if (form.readOnly) {
      const { was } = form;
      return [title, el("p", { textContent: this.called(was.name) }), el("p", { className: "soft", textContent: was.timeslots.map((x) => this.slotText(x)).join(" · ") }), el("p", { textContent: onceOn(was) ? t.onceOnly : t.readOnly }),
        ...(onceOn(was) ? [this.end()] : [this.button("cancel", t.back, () => this.close())])];
    }
    const { days, times } = form, set = (change) => () => { change(); this.draw(); };
    const flip = (list, x, all) => all.filter((y) => (y === x ? !list.includes(x) : list.includes(y)));
    const room = Object.fromEntries(this.home.rooms.flatMap((r) => r.items.map((i) => [i.id, r.name || t.noRoom])));
    const devices = this.items.filter((i) => i.entity).map((i) => [i.entity, room[i.id] ? `${i.name} · ${room[i.id]}` : i.name]);
    // Shown in the page's language, and saved as it was unless someone changes it
    const own = form.was?.name || "", called = this.called(own);
    const name = this.input("name", form.name === own ? called : form.name, undefined, (v) => { form.name = v === called ? own : v; }, { maxLength: 100, placeholder: this.suggested() });
    name.dir = "auto";
    const skip = el("input", { type: "checkbox", defaultChecked: days.notHoly });
    skip.dataset.id = "not-holy";
    skip.addEventListener("change", set(() => { days.notHoly = skip.checked; }));
    return [title,
      this.section(null, [form.entities ? this.row("devices", el("span", { className: "soft", textContent: t.devices }), el("p", { textContent: form.entities.map((id) => Object.fromEntries(devices)[id]).join(", ") })) : this.row("device", this.choice("device", t.device, [...(form.entity ? [] : [["", t.pickDevice]]), ...devices], form.entity, (v) => this.device(v))), this.row("name", el("label", {}, t.name, name))]),
      this.section(t.days, [this.row("days",
        ...(this.ids.day_type ? [el("div", { className: "chips" }, ...[["week", t.byWeek], ["kinds", t.byKind]].map(([mode, text]) => this.chip(`days-${mode}`, text, days.mode === mode, set(() => { days.mode = mode; }))))] : []),
        el("div", { className: days.mode === "week" ? "weekdays" : "chips" }, ...(days.mode === "week"
          ? WEEK.map((d) => this.chip(`day-${d}`, t.weekdays[d], days.weekdays.includes(d), set(() => { days.weekdays = flip(days.weekdays, d, WEEK); })))
          : SPECIAL.map((k) => this.chip(`day-${k}`, t.dayKinds[k], days.kinds.includes(k), set(() => { days.kinds = flip(days.kinds, k, SPECIAL); }))))),
        ...(days.mode === "week" && this.ids.day_type ? [el("label", { className: "tick" }, skip, t.skipHoly)] : []),
        ...(form.from ? [el("div", { className: "line" }, t.startsOn(this.dayText(form.from)), this.button("start-today", t.startToday, set(() => { delete form.from; })))] : []))]),
      this.section(t.times, times.map((time, n) => this.time(time, n))),
      this.button("add-time", t.addTime, set(() => { times.push({ on: !times.at(-1)?.on, base: "fixed", time: "" }); })),
      this.end()];
  }

  device(entity) {
    const { form } = this;
    form.entity = entity;
    const can = this.settingsFor(this.itemOf(entity));
    for (const time of form.times) if (time.settings) time.settings = can ? this.fitted(time.settings, can) : undefined;
  }

  time(time, n) {
    const t = this.t, { form } = this, item = this.itemFor(form), cover = item?.kind === "cover", set = (change) => (v) => { change(v); this.draw(); };
    const fields = [
      this.choice(`do-${n}`, t.action, [["on", t.does(true, cover)], ["off", t.does(false, cover)]], time.on ? "on" : "off", set((v) => { time.on = v === "on"; })),
      this.choice(`base-${n}`, t.base, [["fixed", t.fixed], ["sunrise", t.sun.sunrise], ["sunset", t.sun.sunset]], time.base, set((v) => this.base(time, v))),
    ];
    if (time.base === "fixed") fields.push(el("label", {}, t.time, this.input(`time-${n}`, time.time, undefined, (v) => { time.time = v; }, { type: "time" })));
    else {
      const size = Number.isInteger(time.offset) ? Math.abs(time.offset) : "", sign = time.before ? -1 : 1;
      fields.push(el("label", {}, t.minutes, this.input(`offset-${n}`, String(size), undefined, (v) => { time.offset = v === "" ? NaN : (time.before ? -1 : 1) * v || 0; }, { type: "number", min: 0, max: 720, inputMode: "numeric" })),
        this.choice(`side-${n}`, t.side, [["before", t.before], ["after", t.after]], sign < 0 ? "before" : "after", set((v) => { time.before = v === "before"; time.offset = (time.before ? -1 : 1) * Math.abs(time.offset) || 0; })));
    }
    const row = this.row(`time-${n}`, el("div", { className: "fields" }, ...fields), ...(time.on ? this.settings(time, n, item) : []));
    if (form.times.length > 1) row.append(this.button(`remove-${n}`, t.removeTime, () => { form.times.splice(n, 1); this.draw(); }));
    return row;
  }

  base(time, base) {
    time.base = base;
    if (base === "fixed") time.time ||= "";
    else time.offset ??= 0;
  }

  settings(time, n, item) {
    const t = this.t, can = this.settingsFor(item), own = this.ownSettings(item), now = time.settings;
    if (!can && !now) return [];
    const pick = (change) => { time.settings = this.fitted({ ...time.settings, ...change }, can); };
    const shown = [this.choice(`settings-${n}`, t.settings, [["own", t.own(own && this.settingsText(own))], ["other", now && !can ? this.settingsText(now) : t.other]], now ? "other" : "own",
      (v) => { if (v === "own") delete time.settings; else if (can) pick(own || {}); })];
    if (now && can) {
      const has = can[now.mode] || Object.values(can)[0], open = (value, choices) => (value === undefined ? [["", t.asEach], ...choices] : choices);   // one that was spoken for a group
      shown.push(el("div", { className: "fields" },
        this.choice(`mode-${n}`, t.mode, open(now.mode, Object.keys(can).map((m) => [m, t.modes[m]])), now.mode ?? "", (mode) => pick({ mode })),
        ...(has.temperatures.length ? [this.choice(`degrees-${n}`, t.temperature, open(now.temperature, has.temperatures.map((x) => [String(x), t.degrees(x)])), String(now.temperature ?? ""), (v) => pick({ temperature: +v }))] : []),
        this.choice(`fan-${n}`, t.fanSpeed, open(now.fan, has.fans.map((f) => [f, t.fans[f]])), now.fan ?? "", (fan) => pick({ fan }))));
    }
    return shown;
  }

  // What was typed so far says whether it can be saved, so this part follows the typing
  end() {
    const t = this.t, { form } = this, bad = form.readOnly ? null : this.wrong(), busy = this.working.has("save"), last = el("div", { className: "save" });
    last.dataset.part = "end";
    last.append(...(bad ? [el("p", { className: "soft", textContent: t.wrong[bad] })] : []), ...this.problem("save"));
    if (this.asking === "save" && !bad) {
      last.append(this.question(t.nowSave, t.act, () => this.save("now"), () => this.save("tomorrow")));
      return last;
    }
    if (this.removing) {
      last.append(el("p", { textContent: t.sure }), el("div", { className: "line" },
        this.button("remove-yes", t.yesRemove, () => this.drop()), this.button("remove-no", t.keep, () => { this.removing = false; this.draw(); }, { main: true })));
      return last;
    }
    if (form.readOnly) last.append(this.button("cancel", t.back, () => { if (!busy) this.close(); }));
    else last.append(el("div", { className: "ends" }, this.button("save", busy ? t.saving : t.save, () => this.save(), { main: true, disabled: !!bad, busy }), this.button("cancel", t.cancel, () => { if (!busy) this.close(); })));
    if (form.was) last.append(this.button("remove", t.remove, () => { if (!busy) { this.removing = true; this.draw(); } }));
    return last;
  }

  wrong() {
    const { form } = this;
    if (!this.itemFor(form)) return "device";
    const bad = wrong(form, this.clock.sun);
    return bad || (form.name.trim() && this.taken(form.name.trim()) ? "name" : null);
  }

  taken(name) { return (this.schedules || []).some((s) => s.name === name && s.schedule_id !== this.form.was?.schedule_id); }

  // The device and its days; with the first time, and then a number, when there is such a schedule already
  suggested() {
    const { form, t } = this, item = this.itemFor(form);
    if (!item) return "";
    const { mode, weekdays, kinds } = form.days, first = form.times[0];
    const name = [item.name, mode === "week" ? this.weekText(weekdays) : kinds.map((k) => t.dayKinds[k]).join(", ")].filter(Boolean).join(" · ");
    const timed = first.base === "fixed" && first.time ? `${name} ${first.time}` : name;
    if (!this.taken(name)) return name;
    let free = timed;
    for (let n = 2; this.taken(free); n++) free = `${timed} (${n})`;
    return free;
  }

  save(how) {
    if (this.working.has("save") || this.wrong()) return undefined;
    const { form } = this, { was } = form, clock = this.clock;
    const asked = write({ ...form, name: form.name.trim() || this.suggested(), ...(how === "tomorrow" ? { from: this.tomorrow } : {}) }, this.ids, clock.sun, was);
    this.asking = !how && (!was || was.enabled) && inSlotNow(asked, clock) ? "save" : null;
    if (this.asking) return this.draw();
    return this.run("save", async () => {
      await saveSchedule(this._hass, was, asked);
      await this.load();
      this.close(this.t.saved);
    });
  }

  drop() {
    this.removing = false;
    return this.run("save", async () => {
      await deleteSchedule(this._hass, this.form.was);
      await this.load();
      this.opened = "add";
      this.close(this.t.removed);
    });
  }
}

class TimingsPage extends Timings {
  static page = true;
  static style = `${this.style}${LOOK}`;
}
class ScheduleCard extends Timings {
  static style = `${this.style}${LOOK}
  :host { padding: 0; background: none; }`;
}

// A page that was open during an update has the old ones
for (const [name, element] of [["switcher-home-trial-timings", TimingsPage], ["switcher-home-trial-schedule", ScheduleCard]]) {
  if (!customElements.get(name)) customElements.define(name, element);
}
