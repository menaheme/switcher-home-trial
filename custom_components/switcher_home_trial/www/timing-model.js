// What a Scheduler schedule means, and back: which days it runs on, when it runs next, and the form that edits it.
// For the Scheduler component 3.3.9. Changes nothing in Home Assistant (schedules.js does), and draws nothing.
//
// Here a day is "2027-04-21" and a time of day is in minutes, both in the home's time zone, not the phone's.
//   sun:  { sunrise, sunset } of today, in minutes
//   ids:  the product's own day entities (discover.js, dayEntities)
//   days: { "2027-04-21": "holiday", … }, the coming days that aren't regular, or undefined while that isn't known
//
// The form of a schedule (read, write):
//   { name, entity, entities?, days, times, from? }
//     entities: when they are several, that are all switched the same
//     days:  { mode: "week", weekdays: ["sun", …], notHoly } or { mode: "kinds", kinds: ["shabbat", …] }
//     times: [{ on, base: "fixed", time: "07:00" } or { on, base: "sunset", offset: -30 }], each with `settings` for an AC
//            that turns on with others than its own: { mode, temperature?, fan? }
//     from:  the first day, when that is still to come

import { PRODUCT } from "./discover.js";

export const WEEK = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
export const SPECIAL = ["shabbat_eve", "shabbat", "holiday_eve", "holiday"];
const HOLY = ["shabbat", "holiday"];
const WITH_SETTINGS = `${PRODUCT}.turn_on_with`;
const DAY = 1440, RETRY = 10;     // how long a time with others after it is tried again when a device isn't connected
const FAR = 240;                  // from a time by the sun to a fixed one: the sun moves up to about 1.5 hours in half a year
const AFTER_MIDNIGHT = "00:00:10";   // the day entities change at midnight, so a time that asks them can't be then

const pad = (n) => String(n).padStart(2, "0");
const clock = (minutes) => `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;
const same = (a, b) => a.length === b.length && a.every((x) => b.includes(x));

// --- days and times ---

export function nowAt(zone, when = new Date()) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit" }).formatToParts(when).map((p) => [p.type, p.value]));
  return { day: `${parts.year}-${parts.month}-${parts.day}`, minutes: +parts.hour * 60 + +parts.minute };
}
export const addDays = (day, n) => new Date(Date.parse(day) + n * 86400000).toISOString().slice(0, 10);
export const daysBetween = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);
export const weekdayOf = (day) => WEEK[new Date(Date.parse(day)).getUTCDay()];

export function sunOf(hass) {
  const sun = hass.states["sun.sun"]?.attributes || {};
  const at = (when, usual) => (when ? nowAt(hass.config.time_zone, new Date(when)).minutes : usual);
  return { sunrise: at(sun.next_rising, 360), sunset: at(sun.next_setting, 1080) };
}

/** As this page writes a time. The Scheduler keeps "7:00" and "sunset-00:30" as others wrote them. */
const fullTime = (text) => (text || "").replace(/(\d+):(\d+)(?::(\d+))?$/, (_, ...parts) => parts.slice(0, 3).map((p) => (p || "").padStart(2, "0")).join(":"));

/** "07:00:00" -> { base: "fixed", time: "07:00" }, "sunset-00:30:00" -> { base: "sunset", offset: -30 }; null with odd seconds */
export function readTime(text) {
  text = fullTime(text);
  if (text === AFTER_MIDNIGHT) return { base: "fixed", time: "00:00" };
  const [, base, sign, h, m, s] = /^(?:(sunrise|sunset)([+-]))?(\d\d):(\d\d):(\d\d)$/.exec(text) || [];
  if (h === undefined || s !== "00") return null;
  return base ? { base, offset: (sign === "-" ? -1 : 1) * (+h * 60 + +m) || 0 } : { base: "fixed", time: `${h}:${m}` };
}

const sunText = (base, offset) => `${base}${offset < 0 ? "-" : "+"}${clock(Math.abs(offset))}:00`;

export function minutesOf(time, sun) {
  if (time.base === "fixed") return +time.time.slice(0, 2) * 60 + +time.time.slice(3, 5);
  return (((sun[time.base] + time.offset) % DAY) + DAY) % DAY;
}

/** Minutes of a time as the Scheduler has it, also with odd seconds */
export const slotMinutes = (text, sun) => minutesOf(readTime(fullTime(text).replace(/\d\d$/, "00")) || { base: "fixed", time: "00:00" }, sun);

// --- a schedule as the Scheduler lists it ---

export const weekdaysOf = (s) => {
  const of = { daily: WEEK, workday: ["mon", "tue", "wed", "thu", "fri"], weekend: ["sat", "sun"] };
  const found = new Set(s.weekdays.flatMap((d) => of[d] || [d]));
  return WEEK.filter((d) => found.has(d));
};

export const entitiesOf = (s) => [...new Set(s.timeslots.flatMap((t) => t.actions.flatMap((a) => a.entity_id || a.service_data?.entity_id || [])))];

/** What a schedule switches, out of a page's items ({ entity } for what isn't there). All the devices of a group, one by one, are the group. */
export function thingsOf(s, items) {
  const entities = entitiesOf(s), things = entities.map((entity) => items.find((i) => i.entity === entity) || { entity }), ids = things.map((i) => i.id);
  const always = s.timeslots.every((slot) => entitiesOf({ timeslots: [slot] }).length === entities.length);
  const group = things.length > 1 && always && items.find((g) => g.entity && g.members?.length === ids.length && g.members.every((id) => ids.includes(id)));
  return group ? [group] : things;
}

export const turnsOff = (slot) => slot.actions.every((a) => /\.turn_off$|^cover\.close_cover$/.test(a.service));

// Which days its conditions ask for: { notHoly } or { kinds }, or null when they ask something else
function asked(s, ids) {
  const of = (slot) => JSON.stringify([slot.conditions || [], slot.conditions?.length > 1 ? slot.condition_type || null : null]);
  if (s.timeslots.some((slot) => of(slot) !== of(s.timeslots[0]))) return null;
  const { conditions, condition_type: type } = s.timeslots[0];
  if (!conditions?.length) return { notHoly: false };
  const is = [], not = [];
  for (const c of conditions) {
    const by = Object.keys(ids).find((key) => ids[key] === c.entity_id);
    const kinds = by === "day_type" ? [c.value] : { holy_day: HOLY, holy_day_eve: ["shabbat_eve", "holiday_eve"] }[by] || [by];
    const how = by === "day_type" ? c.match_type : { "is on": "is", "is off": "not", "not on": "not", "not off": "is" }[`${c.match_type} ${c.value}`];
    if (c.attribute || !SPECIAL.includes(kinds[0]) || !["is", "not"].includes(how)) return null;
    (how === "is" ? is : not).push(...kinds);
  }
  const one = conditions.length === 1;
  if (is.length && !not.length && (one || type === "or")) return { kinds: SPECIAL.filter((k) => is.includes(k)) };
  if (not.length && !is.length && (one || type === "and") && same([...new Set(not)], HOLY)) return { notHoly: true };
  return null;
}

/** The days it runs on, as the form has them, or null when it depends on something else */
export function daysOf(s, ids) {
  const found = asked(s, ids), weekdays = weekdaysOf(s);
  if (!found) return null;
  if (!found.kinds) return { mode: "week", weekdays, notHoly: found.notHoly };
  return weekdays.length === 7 ? { mode: "kinds", kinds: found.kinds } : null;
}

/** The day of a schedule that runs on one day only, as one that was spoken (voice_plan.py), or null */
export const onceOn = (s) => (s.repeat_type === "single" && s.start_date && s.start_date === s.end_date ? s.start_date : null);

/** Whether it also runs on such a day: undefined when it depends on something else */
export function runsOnKind(days, kind) {
  if (!days) return undefined;
  if (days.mode === "kinds") return days.kinds.includes(kind);
  if (days.notHoly && HOLY.includes(kind)) return false;
  return { shabbat_eve: days.weekdays.includes("fri"), shabbat: days.weekdays.includes("sat") }[kind] ?? days.weekdays.length > 0;
}

function runsOn(days, day, special) {
  const kind = special[day];
  if (days.mode === "kinds") return days.kinds.includes(kind);
  return days.weekdays.includes(weekdayOf(day)) && !(days.notHoly && HOLY.includes(kind));
}

/** { day, minutes, about, slot } of the next time it runs, when it is on; null when there is none, undefined when that isn't known.
 *  The Scheduler's own answer doesn't look at the conditions, so it is used only when they ask something that isn't known here. */
export function nextRun(s, { ids, special, sun, now, zone }) {
  const days = daysOf(s, ids);
  if (!days || s.repeat_type !== "repeat") {
    const first = s.timestamps?.[s.next_entries?.[0]];
    return first ? { ...nowAt(zone, new Date(first)), slot: s.next_entries[0] } : null;
  }
  if (!special && (days.mode === "kinds" || days.notHoly)) return undefined;
  const slots = s.timeslots.map((t, n) => ({ minutes: slotMinutes(t.start, sun), about: /^sun/.test(t.start), slot: n })).sort((a, b) => a.minutes - b.minutes);
  const start = s.start_date > now.day ? s.start_date : now.day;
  for (let n = 0; n < 400; n++) {
    const day = addDays(start, n);
    if (s.end_date && day > s.end_date) return null;
    if (!runsOn(days, day, special || {})) continue;
    const next = slots.find((t) => day > now.day || t.minutes > now.minutes);
    if (next) return { ...next, day, about: next.about && day !== now.day };
  }
  return null;
}

/** [{ from, to, on }] and the times themselves, for the bar of 24 hours: on from a time that turns on to the next that turns off */
export function barOf(s, sun) {
  const points = s.timeslots.map((t) => ({ at: slotMinutes(t.start, sun), on: !turnsOff(t) })).sort((a, b) => a.at - b.at);
  const blocks = [];
  if (points.some((p) => p.on) && points.some((p) => !p.on)) {
    let on = points.at(-1).on, from = 0;    // still on from the evening before
    for (const p of points) {
      if (p.on && !on) from = p.at;
      if (!p.on && on && p.at > from) blocks.push({ from, to: p.at });
      on = p.on;
    }
    if (on) blocks.push({ from, to: DAY });
  }
  return { points, blocks };
}

// --- the form ---

/** The form of a schedule, or null when it has something that the form can't show. */
export function read(s, ids, today) {
  const days = daysOf(s, ids), [entity, ...others] = entitiesOf(s);
  const entities = [entity, ...others];
  if (!days || s.repeat_type !== "repeat" || s.end_date || !entity || entities.some((id) => id.startsWith("climate."))) return null;
  const times = [];
  for (const slot of s.timeslots) {
    const time = readTime(slot.start), on = !turnsOff(slot), does = slot.actions.map((action) => readAction(action, on));
    if (!time || slot.track_conditions || does.includes(null) || new Set(does.map((d) => JSON.stringify(d.settings))).size !== 1) return null;
    if (does.length !== entities.length || !same(does.map((d) => d.entity), entities)) return null;
    const { settings } = does[0];
    times.push({ on, ...time, ...(settings ? { settings } : {}) });
  }
  return { name: s.name || "", entity, ...(others.length ? { entities } : {}), days, times, ...(s.start_date > today ? { from: s.start_date } : {}) };
}

// { entity, settings? } of an action that only turns on (or off), or null
function readAction({ service, entity_id, service_data }, on) {
  const { entity_id: inside, ...data } = service_data || {}, entity = entity_id || inside, domain = String(entity).split(".")[0], turn = on ? "on" : "off";
  if (typeof entity !== "string") return null;
  if (service === WITH_SETTINGS) {
    if (!Object.keys(data).every((k) => ["mode", "temperature", "fan"].includes(k))) return null;
    return { entity, ...(Object.keys(data).length ? { settings: data } : {}) };
  }
  const plain = domain === "cover" ? [`cover.${on ? "open" : "close"}_cover`] : [`${domain}.turn_${turn}`, `homeassistant.turn_${turn}`];
  return plain.includes(service) && !Object.keys(data).length ? { entity } : null;
}

/** What is wrong with a form: "days", "times" (one is missing), "close" (two are less than 2 minutes apart), or null */
export function wrong(form, sun) {
  if (!(form.days.mode === "week" ? form.days.weekdays : form.days.kinds).length) return "days";
  if (!form.times.length || form.times.some((t) => (t.base === "fixed" ? !/^\d\d:\d\d$/.test(t.time) : !Number.isInteger(t.offset) || Math.abs(t.offset) > 720))) return "times";
  const at = form.times.map((t) => minutesOf(t, sun)).sort((a, b) => a - b);
  return at.some((m, n) => n && m - at[n - 1] < 2) ? "close" : null;
}

function conditionsOf({ mode, notHoly, kinds }, ids) {
  const when = (match_type) => (value) => ({ entity_id: ids.day_type, match_type, value });
  if (mode === "kinds") return { conditions: kinds.map(when("is")), condition_type: "or" };
  return notHoly ? { conditions: HOLY.map(when("not")), condition_type: "and" } : {};
}

// A single time is tried again by the Scheduler itself. With others after it, only until its stop
function stopOf(time, all, sun) {
  const at = minutesOf(time, sun);
  if (all.length === 1) return null;
  for (const other of all) {
    if (other === time) continue;
    const gap = (minutesOf(other, sun) - at + DAY) % DAY;
    if (gap < (other.base === time.base ? RETRY + 2 : FAR)) return null;
  }
  if (at + RETRY >= DAY) return null;     // not over midnight: the Scheduler checks the weekday there too
  return time.base === "fixed" ? `${clock(at + RETRY)}:00` : sunText(time.base, time.offset + RETRY);
}

/** What createSchedule and saveSchedule take. `was` is the schedule that is edited: with the same times it keeps its stops. */
export function write(form, ids, sun, was) {
  const times = [...form.times].sort((a, b) => minutesOf(a, sun) - minutesOf(b, sun));
  const { mode, weekdays } = form.days, when = conditionsOf(form.days, ids);
  const starts = times.map((t) => (t.base !== "fixed" ? sunText(t.base, t.offset) : t.time === "00:00" && when.conditions ? AFTER_MIDNIGHT : `${t.time}:00`));
  const kept = was && same(starts, was.timeslots.map((s) => fullTime(s.start))) && starts.length === new Set(starts).size;
  const action = (t, entity_id) => {
    const domain = entity_id.split(".")[0], settings = t.on && t.settings;
    const service = domain === "cover" ? `cover.${t.on ? "open" : "close"}_cover` : settings ? WITH_SETTINGS : `${domain}.turn_${t.on ? "on" : "off"}`;
    return { service, entity_id, ...(settings ? { service_data: { ...settings } } : {}) };
  };
  return {
    name: form.name.trim(),
    weekdays: mode === "kinds" || weekdays.length === 7 ? ["daily"] : WEEK.filter((d) => weekdays.includes(d)),
    slots: times.map((t, n) => {
      const stop = kept ? was.timeslots.find((s) => fullTime(s.start) === starts[n]).stop : stopOf(t, times, sun);
      return { start: starts[n], ...(stop ? { stop } : {}), ...when, actions: (form.entities || [form.entity]).map((id) => action(t, id)) };
    }),
    ...(form.from ? { start_date: form.from } : {}),
  };
}

/** Whether the Scheduler would run it at once when it is saved or turned on now: it is inside one of its times.
 *  `s` is what write returns, or a schedule from the list. */
export function inSlotNow(s, { now, sun, states }) {
  const slots = s.slots || s.timeslots;
  if (!weekdaysOf(s).includes(weekdayOf(now.day)) || s.start_date > now.day || (s.end_date && s.end_date < now.day)) return false;
  return slots.some((slot) => {
    const from = slotMinutes(slot.start, sun), to = slot.stop ? slotMinutes(slot.stop, sun) : from + 1;
    const inside = to >= from ? now.minutes >= from && now.minutes <= to : now.minutes >= from || now.minutes <= to;
    if (!inside) return false;
    const met = (slot.conditions || []).map((c) => {
      const state = String(c.attribute ? states[c.entity_id]?.attributes?.[c.attribute] : states[c.entity_id]?.state).toLowerCase(), value = String(c.value).toLowerCase();
      return c.match_type === "is" ? state === value : c.match_type === "not" ? state !== value : true;    // above and below: assumed
    });
    return !met.length || (slot.condition_type === "or" ? met.some(Boolean) : met.every(Boolean));
  });
}
