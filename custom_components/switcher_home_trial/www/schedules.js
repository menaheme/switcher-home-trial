// Creates, changes and deletes Scheduler schedules, and proves it by reading them back. For the Scheduler component 3.3.9.
//
// A new one is created off. Its "add" makes that harder than it sounds:
// 1. A new schedule is always on, and runs its action at once when it is created inside its own slot. So it is
//    created with a start date a year ahead (PARKED_DAYS), turned off, and only then gets its real dates.
//    If anything fails halfway, what is left can't run for a year.
// 2. "add" doesn't return the new schedule's id. So it is created with a tag of its own, found by that tag, and the
//    tag is taken off at the end.
// 3. It rejects empty fields (a null stop, an empty list of conditions), so those are left out.
//
// A schedule that is turned on or changed inside its slot also runs at once: whatever does that has to ask first
// (timing-model.js, inSlotNow).
//
// Its "edit" can't change a name: the Scheduler then removes the schedule's switch and its timer, and brings them back only
// when Home Assistant restarts. So a schedule with a new name is a new schedule, and the old one is deleted.

export const PARKED_DAYS = 365;
const POLL_MS = 100, WAIT_MS = 5000;
const SETUP_TAG = "setup-";

export class ScheduleError extends Error {
  constructor(message, left = null) {
    super(message);
    this.left = left;   // the entity ID of a schedule that couldn't be removed, or its name
  }
}

export const listAll = (hass) => hass.callWS({ type: "scheduler" });
const pad = (n) => String(n).padStart(2, "0");

function parkedDate() {
  const d = new Date();
  d.setDate(d.getDate() + PARKED_DAYS);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

async function waitFor(read, ok) {
  const until = Date.now() + WAIT_MS;
  for (;;) {
    const got = await read();
    if (ok(got)) return got;
    if (Date.now() >= until) return null;
    await new Promise((r) => setTimeout(r, POLL_MS));
  }
}

const present = (o) => Object.fromEntries(Object.entries(o)
  .filter(([, v]) => v !== null && v !== undefined && !(Array.isArray(v) && !v.length)));

// want: { name, tags, weekdays, slots: [{ start, stop?, conditions?, condition_type?, actions: [{ service, entity_id, service_data? }] }],
//         start_date?, end_date? }
function body(want) {
  return {
    name: want.name,
    weekdays: want.weekdays,
    repeat_type: "repeat",
    timeslots: want.slots.map((s) => present({ ...s, actions: s.actions.map(present) })),
  };
}

// The parts that matter, in one form for what was asked and for what the Scheduler lists.
function shape(s, slots) {
  return JSON.stringify({
    name: s.name, weekdays: [...s.weekdays].sort(), tags: [...(s.tags || [])].sort(),
    dates: [s.start_date || null, s.end_date || null], repeat: s.repeat_type || "repeat",
    slots: slots.map((t) => ({
      start: t.start, stop: t.stop || null, type: t.conditions?.length ? t.condition_type || null : null,
      track: !!t.track_conditions,
      conditions: (t.conditions || []).map((c) => [c.entity_id, c.attribute || null, c.match_type, c.value]),
      actions: t.actions.map((a) => [a.service, a.entity_id || null, Object.entries(a.service_data || {}).sort()]),
    })),
  });
}

function check(want) {
  if (!want.name?.trim()) throw new ScheduleError("a schedule needs a name");
  if (!want.weekdays?.length) throw new ScheduleError("a schedule needs at least one day");
  if (!want.slots?.length) throw new ScheduleError("a schedule needs a time");
  for (const slot of want.slots) {
    if (!/^([01]\d|2[0-3]):[0-5]\d:[0-5]\d$|^(sunrise|sunset)[+-]\d\d:\d\d:\d\d$/.test(slot.start)) throw new ScheduleError(`not a time: ${slot.start}`);
    if (!slot.actions?.length) throw new ScheduleError("a schedule needs an action");
    // Climate calls make the Breeze send codes that some ACs reject; use the AC's switch
    for (const a of slot.actions) if (a.service.startsWith("climate.")) throw new ScheduleError("an AC is scheduled through its switch");
  }
}

/** Returns the schedule as the Scheduler lists it, off. Throws ScheduleError; then nothing is left, unless `left` says so. */
export async function createSchedule(hass, asked) {
  check(asked);
  const want = { ...asked, name: asked.name.trim(), tags: [...new Set(asked.tags || [])] };
  if ((await listAll(hass)).some((s) => s.name === want.name)) throw new ScheduleError(`there is already a schedule named ${want.name}`);

  const mark = SETUP_TAG + Array.from(crypto.getRandomValues(new Uint8Array(6)), (b) => b.toString(16).padStart(2, "0")).join("");
  // A new schedule is listed without its id, tags and settings for a moment
  const mine = (all) => all.find((s) => s.schedule_id && s.tags?.includes(mark));
  const byId = (id) => async () => (await listAll(hass)).find((s) => s.schedule_id === id);
  let made = null, sent = true;
  try {
    await hass.callApi("POST", "scheduler/add", { ...body(want), tags: [...want.tags, mark], start_date: parkedDate() })
      .catch((err) => { sent = !err?.status_code; throw err; });   // refused by the Scheduler: nothing was made. No answer: unknown
    made = mine(await waitFor(() => listAll(hass), mine) || []);
    if (!made) throw new ScheduleError("the Scheduler didn't list the new schedule");
    const id = made.schedule_id;

    await hass.callService("switch", "turn_off", { entity_id: made.entity_id });
    if (!await waitFor(byId(id), (s) => s?.enabled === false)) throw new ScheduleError("the new schedule didn't turn off");

    // "edit" clears a date that isn't in it, so this also takes off the year ahead
    await hass.callApi("POST", "scheduler/edit", {
      schedule_id: id, tags: want.tags, ...present({ start_date: want.start_date, end_date: want.end_date }),
    });
    const expected = shape(want, want.slots);
    const ready = await waitFor(byId(id), (s) => s?.enabled === false && shape(s, s.timeslots) === expected);
    if (!ready) throw new ScheduleError("the schedule that was read back isn't the one that was asked for");
    return ready;
  } catch (err) {
    const left = sent ? await remove(hass, made, mine, want.name) : null;
    if (err instanceof ScheduleError) { err.left = left; throw err; }
    throw new ScheduleError(messageOf(err), left);
  }
}

const messageOf = (err) => err?.body?.message || err?.message || String(err);
const listed = (hass, id) => async () => (await listAll(hass)).find((s) => s.schedule_id === id);

/** Turns a schedule on or off, and waits until it is. */
export async function setEnabled(hass, s, on) {
  await hass.callService("switch", on ? "turn_on" : "turn_off", { entity_id: s.entity_id });
  if (!await waitFor(listed(hass, s.schedule_id), (now) => now?.enabled === on)) throw new ScheduleError(`the schedule didn't turn ${on ? "on" : "off"}`);
}

/** Saves what was asked for in place of the schedule `was`, or as a new one that is on. */
export async function saveSchedule(hass, was, asked) {
  if (!was) {
    const made = await createSchedule(hass, asked);
    return setEnabled(hass, made, true);
  }
  const want = { ...asked, name: asked.name.trim(), tags: was.tags || [] };
  check(want);
  if (want.name !== was.name) {
    const made = await createSchedule(hass, want);
    try {
      await deleteSchedule(hass, was);     // before the new one is on, so they are never both on
    } catch (err) {
      throw new ScheduleError(messageOf(err), await remove(hass, made));
    }
    return was.enabled ? setEnabled(hass, made, true) : undefined;
  }
  const { name: _, ...rest } = body(want);
  await hass.callApi("POST", "scheduler/edit", { schedule_id: was.schedule_id, ...rest, ...present({ start_date: want.start_date, end_date: want.end_date }) });
  const expected = shape(want, want.slots);
  if (!await waitFor(listed(hass, was.schedule_id), (s) => s && shape(s, s.timeslots) === expected)) throw new ScheduleError("the schedule that was read back isn't the one that was asked for");
}

/** Lets a schedule that is off start on `day`. A date that isn't sent is cleared, so its last day is sent again. */
export async function startOn(hass, s, day) {
  await hass.callApi("POST", "scheduler/edit", { schedule_id: s.schedule_id, start_date: day, ...present({ end_date: s.end_date }) });
  if (!await waitFor(listed(hass, s.schedule_id), (now) => now?.start_date === day)) throw new ScheduleError("the schedule didn't change");
}

export async function deleteSchedule(hass, s) {
  await hass.callApi("POST", "scheduler/remove", { schedule_id: s.schedule_id });
  if (!await waitFor(() => listAll(hass), (all) => !all.some((x) => x.schedule_id === s.schedule_id))) throw new ScheduleError("the schedule wasn't deleted");
}

// Only ever removes the schedule made here: by its id, or by its own tag when it was never found.
async function remove(hass, made, mine, name) {
  try {
    const found = made || mine(await waitFor(() => listAll(hass), mine) || []);
    if (!found) return name;   // it may still turn up
    await hass.callApi("POST", "scheduler/remove", { schedule_id: found.schedule_id });
    const gone = await waitFor(() => listAll(hass), (all) => !all.some((s) => s.schedule_id === found.schedule_id));
    return gone ? null : found.entity_id;
  } catch (e) {
    return made?.entity_id || name;
  }
}
