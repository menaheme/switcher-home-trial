// The timings page (in the sidebar), and the same list as a card. Shows the Scheduler's schedules by day: every day, Shabbat,
// holidays. Adds, changes, deletes and switches them. Nothing about a home is written here. The setup page's step has the card too.
//
// A schedule that this page can't show whole in its form is only listed, and can be turned on and off.
// Whatever would make the Scheduler act at once (see schedules.js) is asked about first.

import { el } from "./page.js";
import { KIND_ICON, LIVE_STYLE, LivePage, withLive } from "./live.js";
import { deleteSchedule, saveSchedule, setEnabled, startOn } from "./schedules.js";
import { SPECIAL, WEEK, addDays, barOf, daysOf, entitiesOf, inSlotNow, onceOn, read, runsOnKind, slotMinutes, turnsOff, write, wrong } from "./timing-model.js";

const TABS = { week: [], shabbat: ["shabbat_eve", "shabbat"], holiday: ["holiday_eve", "holiday"] };

const TEXT = withLive({
  he: {
    title: "תזמונים", tabs: { week: "כל השבוע", shabbat: "שבת", holiday: "חגים" }, todayIs: "היום הוא", byCalendar: (kind) => `לפי היומן: ${kind}`,
    add: "+ הוספת תזמון", none: "אין כאן תזמונים", alsoWeekly: "תזמון שבועי שפועל גם ביום הזה", onOff: (name) => `התזמון ${name}`, hours: "24 שעות",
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
    title: "Timings", tabs: { week: "All week", shabbat: "Shabbat", holiday: "Holidays" }, todayIs: "Today is", byCalendar: (kind) => `By the calendar: ${kind}`,
    add: "+ Add a schedule", none: "No schedules here", alsoWeekly: "A weekly schedule that also runs on this day", onOff: (name) => `Schedule ${name}`, hours: "24 hours",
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

const LOOK = `${LIVE_STYLE}
  .tile:has(select) { grid-column: 1 / -1; }
  .weekdays { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
  .weekdays button.chip { min-width: 0; padding: 0; font-size: 14px; }
  .list.others { border-style: dashed; margin-top: 8px; }
  .texts .what { font-size: 14px; }
  .texts .next { color: var(--primary-text-color); }
  .off .open { opacity: .55; }
  .track { position: relative; height: 12px; margin-top: 4px; border-radius: 6px; background: var(--secondary-background-color, #e8ebef); }
  .blk { position: absolute; top: 0; bottom: 0; min-width: 8px; border-radius: 6px; background: var(--primary-color); }
  .pt { position: absolute; top: 1px; width: 10px; height: 10px; margin-left: -5px; border-radius: 50%; border: 2px solid var(--card-background-color);
    background: var(--disabled-text-color, #8c96a3); }
  .pt.on { background: var(--primary-color); }
  .hours { display: flex; justify-content: space-between; font-size: 11px; font-variant-numeric: tabular-nums; }
  button.add { border-style: dashed; color: var(--primary-color); min-height: 52px; }
  .question { display: grid; gap: 8px; padding: 12px 14px; border: 1px solid var(--primary-color); border-radius: 14px; }`;

class Timings extends LivePage {
  static text = TEXT;
  tab = "week";
  form = null;       // what is edited: the form of timing-model.js, with both choices of days, `was`, and the item's ID
  asking = null;     // what waits for "now or from tomorrow": a schedule's ID, or "save"

  watched() { return [...(this.schedules || []).map((s) => s.entity_id), ...this.items.flatMap((i) => (/^ac/.test(i.kind) && i.entity ? [i.entity] : []))]; }

  // Whoever holds the card (the setup page) hears that the list was read again
  async load() {
    await super.load();
    this.dispatchEvent(new Event("timings-read"));
  }

  why(e) { return super.why(e) + (e?.left ? `. ${this.t.left(e.left)}` : ""); }

  build() {
    const t = this.t, page = el("div", { className: "page" }, ...(this.constructor.page ? this.header(t.title) : []));
    if (!this.hasScheduler) page.append(...this.alert(t.noScheduler));
    else if (this.form) page.append(...this.editor());
    else page.append(...(this.config?.today === false ? [] : this.today()), ...this.problem("known"), ...this.problem("schedules"), ...this.list());
    return page;
  }

  // --- the list ---

  today() {
    const t = this.t, { today, day_type: type } = this.ids, states = this._hass.states;
    if (!today || !type) return [];
    const chosen = states[today].state, kind = t.dayKinds[states[type].state], tomorrow = t.dayKinds[states[type].attributes.tomorrow];
    const options = Object.keys(t.dayKinds).map((k) => [k, k === "auto" && chosen === "auto" && kind ? t.byCalendar(kind) : t.dayKinds[k]]);
    return [el("div", { className: "tiles" },
      el("div", { className: "tile" }, this.choice("today", t.todayIs, options, chosen, (option) => this.run("today", () => this._hass.callService("select", "select_option", { entity_id: today, option })))),
      el("div", { className: "tile" }, el("span", { textContent: t.tomorrow }), el("b", { textContent: tomorrow || "…" }))),
    ...this.problem("today")];
  }

  list() {
    const t = this.t, clock = this.clock, kinds = TABS[this.tab];
    const tabs = el("div", { className: "chips" }, ...Object.keys(this.ids.day_type ? TABS : { week: 1 }).map((k) => this.chip(`tab-${k}`, t.tabs[k], this.tab === k, () => { this.tab = k; this.draw(); })));
    const add = this.button("add", t.add, () => this.start(null));
    add.className = "add wide";
    if (!this.schedules) return [tabs, ...(this.problems.has("schedules") ? [this.button("again", t.retry, () => this.load())] : [el("p", { className: "soft", textContent: t.loading })])];
    const all = this.schedules.map((s) => ({ s, days: daysOf(s, this.ids), order: this.orderOf(s, clock.sun) })).sort((a, b) => a.order[0] - b.order[0] || a.order[1] - b.order[1] || a.s.name.localeCompare(b.s.name));
    const rows = (found) => found.map((x) => this.schedule(x, clock));
    if (!kinds.length) {
      const week = all.filter((x) => x.days?.mode === "week"), others = all.filter((x) => !x.days);
      return [tabs, week.length ? this.section(null, rows(week)) : el("p", { className: "soft", textContent: t.none }), ...(others.length ? [this.section(t.withCondition, rows(others))] : []), add];
    }
    return [tabs, ...kinds.map((kind) => {
      const found = all.filter((x) => x.days?.mode === "kinds" && x.days.kinds.includes(kind));
      const weekly = all.filter((x) => x.days?.mode === "week" && this.isOn(x.s) && (onceOn(x.s) ? clock.special?.[onceOn(x.s)] === kind : runsOnKind(x.days, kind)));
      const section = this.section(t.dayKinds[kind], found.length ? rows(found) : [el("p", { className: "row soft", textContent: t.none })]);
      if (weekly.length) section.append(el("div", { className: "list others" }, el("p", { className: "row soft", textContent: t.alsoWeekly }), ...weekly.map((x) => this.schedule(x, clock, true))));
      return section;
    }), add];
  }

  // By device, as the home page has them, then by the first time
  orderOf(s, sun) {
    const place = Math.min(...entitiesOf(s).map((id) => this.items.findIndex((i) => i.entity === id)).map((n) => (n < 0 ? 9999 : n)), 9999);
    return [place, Math.min(...s.timeslots.map((slot) => slotMinutes(slot.start, sun)))];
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

  schedule({ s, days }, clock, repeated = false) {
    const t = this.t, id = s.schedule_id, on = this.isOn(s), items = entitiesOf(s).map((e) => this.itemOf(e) || { name: this.nameOf(e) });
    const icon = el("span", { className: "circle" }, this.icon(KIND_ICON[items[0]?.kind] || "calendar-clock"));
    const line = (className, text) => (text ? [el("span", { className, textContent: text })] : []);
    const texts = el("span", { className: "texts" }, el("b", { textContent: s.name || items.map((i) => i.name).join(", ") }),
      ...line("device", items.map((i) => i.name).join(", ")), ...line("what", s.timeslots.map((slot) => this.slotText(slot)).join(" · ")),
      ...line("days", this.daysText(s)), ...line("next", repeated ? "" : this.nextText(s, clock)), this.bar(s, clock.sun));
    const item = el("div", { className: `item${on ? "" : " off"}` });
    item.dataset.row = `${repeated ? "also" : "s"}-${id}`;
    if (items[0]?.kind) item.dataset.kind = items[0].kind;
    if (repeated) {
      item.append(el("div", { className: "open" }, icon, texts));
      return item;
    }
    const open = this.button(`edit-${id}`, "", () => this.start(s));
    open.className = "open";
    open.append(icon, texts);
    const gone = !this._hass.states[s.entity_id] || this._hass.states[s.entity_id].state === "unavailable";
    item.append(open, this.toggle(`on-${id}`, t.onOff(s.name), on, () => this.turn(s, !on), { disabled: gone, busy: this.working.has(id) }),
      el("div", { className: "more" }, ...this.problem(id), ...(this.asking === id ? [this.question(t.nowOn, t.turnOnNow, () => this.turn(s, true, "now"), onceOn(s) ? null : () => this.turn(s, true, "tomorrow"))] : [])));
    return item;
  }

  slotText(slot) {
    const { service = "", service_data: data = {} } = slot.actions[0] || {}, settings = this.settingsText(data || {});
    return `${this.t.does(!turnsOff(slot), service.startsWith("cover."))} ${this.startText(slot.start)}${settings && ` (${settings})`}`;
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
    const bar = el("span", { dir: "ltr" }, track, el("span", { className: "hours" }, ...["00", "06", "12", "18", "24"].map((h) => el("span", { textContent: h }))));
    bar.setAttribute("aria-hidden", "true");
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

  // --- the form ---

  start(s) {
    const form = s && read(s, this.ids, this.clock.now.day), usual = { mode: this.tab === "week" ? "week" : "kinds", weekdays: [...WEEK], notHoly: false, kinds: this.tab === "week" ? ["shabbat"] : [this.tab] };
    this.asking = this.removing = null;
    for (const key of ["save", "remove"]) this.problems.delete(key);
    if (s && !(form && this.itemFor(form))) this.form = { was: s, readOnly: true };
    else this.form = form ? { ...form, was: s, days: { ...usual, ...form.days }, times: form.times.map((x) => ({ ...x, before: x.offset < 0 })) } : { was: null, name: "", entity: "", days: usual, times: [{ on: true, base: "fixed", time: "" }] };
    this.opened = s ? `edit-${s.schedule_id}` : "add";
    this.draw();
    this.shadowRoot.querySelector("h2.step").focus();
    this.scrollIntoView({ block: "start" });
  }

  close(said) {
    this.form = this.asking = null;
    this.draw();
    this.shadowRoot.querySelector(`[data-id="${this.opened}"]`)?.focus();
    if (said) this.say(said);
  }

  editor() {
    const t = this.t, { form } = this, title = el("h2", { className: "step", textContent: form.was ? t.edit : t.newOne, tabIndex: -1 });
    if (form.readOnly) {
      const { was } = form;
      return [title, el("p", { textContent: was.name }), el("p", { className: "soft", textContent: was.timeslots.map((x) => this.slotText(x)).join(" · ") }), el("p", { textContent: onceOn(was) ? t.onceOnly : t.readOnly }),
        ...(onceOn(was) ? [this.end()] : [this.button("cancel", t.back, () => this.close())])];
    }
    const { days, times } = form, set = (change) => () => { change(); this.draw(); };
    const flip = (list, x, all) => all.filter((y) => (y === x ? !list.includes(x) : list.includes(y)));
    const room = Object.fromEntries(this.home.rooms.flatMap((r) => r.items.map((i) => [i.id, r.name || t.noRoom])));
    const devices = this.items.filter((i) => i.entity).map((i) => [i.entity, room[i.id] ? `${i.name} · ${room[i.id]}` : i.name]);
    const name = this.input("name", form.name, undefined, (v) => { form.name = v; }, { maxLength: 100, placeholder: this.suggested() });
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
