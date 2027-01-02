// The home page (in the sidebar), and the same devices as a card. Rooms and devices come from discover.js; nothing about a home
// is written here. A switch turns a device or a group on or off; its name opens a sheet with its settings, its schedules and its
// last changes.
//
// An AC or a boiler is always switched through the product's own switch (see discover.js), never climate.*.

import { PRODUCT, SWITCHER, shownRoom } from "./discover.js";
import { GONE, el } from "./page.js";
import { KIND_ICON, LIVE_STYLE, LivePage, withLive } from "./live.js";
import { LIMITS, LOW_BATTERY, degreesText } from "./sensors.js";
import { TALK_LOOK, TALK_TEXT, withTalk } from "./talk.js";
import { entitiesOf, nowAt, thingsOf } from "./timing-model.js";

const WAIT_MS = { ac: 20000, other: 10000, more: 10000 };   // how long a device may take to report the new state; `more` for each further AC of a group
const SLOW_MS = 400, DONE_MS = 2000;     // a command that takes longer says so, and then also that it's done
const HOLD_MS = 10000;      // a Breeze briefly reports the old state after a command: what it reached is shown that long
const FLICKER = 20, SAME_COMMAND = 30;   // seconds
const HA_MODE = { cool: "cool", heat: "heat", dry: "dry", fan: "fan_only", auto: "heat_cool" };
const MODE = Object.fromEntries(Object.entries(HA_MODE).map(([ours, ha]) => [ha, ours]));
const POWER = ["boiler", "plug"], GROUPS = ["light_group", "ac_group"];
const REMEMBERED = "switcher-home-trial-by";

const TEXT = withLive({
  he: {
    ...TALK_TEXT.he,
    title: "הבית", on: "פועל", off: "כבוי", open: "פתוח", opening: "נפתח…", closing: "נסגר…", closed: "סגור", notSet: "עוד לא הוגדר", empty: "לא נמצאו מכשירי Switcher",
    allOn: { light: "הכל דולק", ac: "הכל פועל" }, allOff: "הכל כבוי", some: { light: (n, all) => `${n} מתוך ${all} דולקים`, ac: (n, all) => `${n} מתוך ${all} פועלים` }, of: (n, all) => `${n} מתוך ${all}`,
    by: { type: "לפי סוג", room: "לפי חדר" }, order: "סדר הדף",
    types: { groups: "קבוצות", lights: "אורות", others: "אורות נוספים", acs: "מזגנים", power: "דוד ושקעים", covers: "תריסים", rooms: "טמפרטורה בחדרים", cold: "מקררים ומקפיאים" },
    above: (n) => `חם מדי (מעל ${n})`, battery: (n) => `סוללה ${n}%`, humidity: (n) => `לחות ${n}%`, lightsOn: "אורות דולקים", acsOn: "מזגנים פועלים", lost: "לא מחוברים", allThere: "הכל מחובר",
    room: (n) => `${n} בחדר`, inRoom: "בחדר", left: (n) => (n < 60 ? `עוד ${n} דק׳` : `עוד ${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")} שע׳`), offAt: (time) => `נכבה ב-${time}`, offAfter: (n) => `נכבה לבד אחרי ${n} דקות`,
    show: { light: (n) => (n === 1 ? "הצגת האור" : `הצגת ${n} אורות`), ac: (n) => (n === 1 ? "הצגת המזגן" : `הצגת ${n} מזגנים`) }, hide: "הסתרה", settingsOfAll: "הגדרות לכל המזגנים",
    season: "המתגים מפעילים על", infrared: "המזגנים נשלטים באינפרא-אדום: המצב הוא מה שנשלח אחרון, לא מדידה. טמפרטורת החדר מהמדחום שבחדר, ובחדר בלי מדחום מהמזגן.",
    nowInRoom: (clock) => `בחדר עכשיו · ${clock ? "מדחום" : "מזגן"}`, startsAt: "יופעל על", setTo: "מכוון ל־",
    close: "סגירה", turnOn: "הפעלה", turnOff: "כיבוי", turnAllOn: "הפעלת הכל", turnAllOff: "כיבוי הכל", doOpen: "פתיחה", doStop: "עצירה", doClose: "סגירה", mode: "מצב", temperature: "טמפרטורה", colder: "פחות", warmer: "יותר", speed: "מאוורר",
    send: "שליחה למזגן (פקודה אחת)", sendAll: "שליחה לכל המזגנים בקבוצה", members: "בקבוצה", schedules: "תזמונים", noSchedules: "אין תזמונים", toTimings: "לדף התזמונים", toSetup: "להגדרת הבית",
    doing: { on: "מדליק…", off: "מכבה…", open: "פותח…", close: "סוגר…", send: "שולח למזגן…" },
    done: { on: "נדלק ✓", off: "כבה ✓", allOn: "הכל דולק ✓", allOff: "הכל כבוי ✓", send: "נשלח למזגן ✓", sendAll: (n) => `נשלח ל-${n} מזגנים ✓` },
    didnt: { on: "לא נדלק", off: "לא כבה", allOn: "לא נדלקו", allOff: "לא כבו", open: "לא נפתח", close: "לא נסגר", send: "לא נשלח" },
    why: { rejected: "הפקודה נכשלה", silent: "אין תגובה מהמכשיר" }, missed: (names) => `${names.join(", ")} לא ${names.length === 1 ? "הגיב" : "הגיבו"}`,
    guard: { watch: (end) => `שומר שבת וחג עוקב עד ${end}, ולא משנה כלום.`, keep: (end) => `שומר שבת וחג פועל עד ${end}. מכשיר עם תזמון חוזר למצב שהתזמון קבע.` },
    guardWrong: (names) => `לא כפי שנקבע: ${names}`,
    changes: "שינויים אחרונים", noChanges: "אין שינויים ב-3 הימים האחרונים",
    source: { hand: "ידני מ-HA", automation: (name) => `אוטומציה${name ? `: ${name}` : ""}`, ha: "תזמון או אוטומציה", outside: "לא מ-HA: אפליקציה, שלט או ביד" },
  },
  en: {
    ...TALK_TEXT.en,
    title: "Home", on: "On", off: "Off", open: "Open", opening: "Opening…", closing: "Closing…", closed: "Closed", notSet: "Not set up yet", empty: "No Switcher devices found",
    modes: { cool: "Cool", heat: "Heat", dry: "Dry", fan: "Fan", auto: "Auto" }, fans: { auto: "auto", low: "low", medium: "medium", high: "high" },
    allOn: { light: "All on", ac: "All on" }, allOff: "All off", some: { light: (n, all) => `${n} of ${all} on`, ac: (n, all) => `${n} of ${all} on` }, of: (n, all) => `${n} of ${all}`,
    by: { type: "By type", room: "By room" }, order: "Order of the page",
    types: { groups: "Groups", lights: "Lights", others: "Other lights", acs: "ACs", power: "Boiler and plugs", covers: "Shutters", rooms: "Room temperatures", cold: "Fridges and freezers" },
    above: (n) => `Too warm (above ${n})`, battery: (n) => `Battery ${n}%`, humidity: (n) => `Humidity ${n}%`, lightsOn: "Lights on", acsOn: "ACs on", lost: "Not connected", allThere: "All connected",
    room: (n) => `${n} in the room`, inRoom: "in the room", left: (n) => (n < 60 ? `${n} min left` : `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")} h left`), offAt: (time) => `Turns off at ${time}`, offAfter: (n) => `Turns off by itself after ${n} minutes`,
    show: { light: (n) => (n === 1 ? "Show the light" : `Show ${n} lights`), ac: (n) => (n === 1 ? "Show the AC" : `Show ${n} ACs`) }, hide: "Hide", settingsOfAll: "Settings for all ACs",
    season: "Switches turn on at", infrared: "The ACs are controlled by infrared: the state shown is the last command sent, not a measurement. Room temperatures come from the room's thermometer, or from the AC where there is none.",
    nowInRoom: (clock) => `In the room now · ${clock ? "thermometer" : "AC"}`, startsAt: "Will start at", setTo: "Set to",
    close: "Close", turnOn: "Turn on", turnOff: "Turn off", turnAllOn: "Turn all on", turnAllOff: "Turn all off", doOpen: "Open", doStop: "Stop", doClose: "Close", mode: "Mode", temperature: "Temperature", colder: "Lower", warmer: "Higher", speed: "Fan",
    send: "Send to the AC (one command)", sendAll: "Send to every AC in the group", members: "In this group", schedules: "Schedules", noSchedules: "No schedules", toTimings: "To the timings page", toSetup: "To the home's setup",
    doing: { on: "Turning on…", off: "Turning off…", open: "Opening…", close: "Closing…", send: "Sending to the AC…" },
    done: { on: "Turned on ✓", off: "Turned off ✓", allOn: "All on ✓", allOff: "All off ✓", send: "Sent to the AC ✓", sendAll: (n) => `Sent to ${n} ACs ✓` },
    didnt: { on: "Didn't turn on", off: "Didn't turn off", allOn: "Didn't turn on", allOff: "Didn't turn off", open: "Didn't open", close: "Didn't close", send: "Not sent" },
    why: { rejected: "the command failed", silent: "no response from the device" }, missed: (names) => `${names.join(", ")} didn't respond`,
    guard: { watch: (end) => `The Shabbat and holiday guard watches until ${end}, and changes nothing.`, keep: (end) => `The Shabbat and holiday guard is on until ${end}. A device with a timing goes back to what the timing set.` },
    guardWrong: (names) => `Not as set: ${names}`,
    changes: "Last changes", noChanges: "No changes in the last 3 days",
    source: { hand: "By hand in HA", automation: (name) => `Automation${name ? `: ${name}` : ""}`, ha: "A schedule or an automation", outside: "Not from HA: app, remote or by hand" },
  },
});

const LOOK = `${LIVE_STYLE}${TALK_LOOK}
  :host { --on-dev: #fff; --warn: #8a5a00; --warn-back: #fff4d6; --ok: #1e7b45; --wrong: #b42318; }
  :host([dark]) { --on-dev: #10222a; --warn: #f2b544; --warn-back: #3a2e14; --ok: #5dd39e; --wrong: #ff8a80; }
  :host([dark]) [data-kind^="light"] { --dev: #e3a84f; }
  :host([dark]) [data-kind^="ac"] { --dev: #3bc2db; }
  :host([dark]) [data-kind="boiler"] { --dev: #f7894a; }
  :host([dark]) [data-kind="plug"] { --dev: #b49cfb; }
  :host([dark]) [data-kind="cover"] { --dev: #a9b4c2; }
  :host([dark]) [data-kind="room"] { --dev: #4fc7bb; }
  :host([dark]) [data-kind="fridge"], :host([dark]) [data-kind="freezer"] { --dev: #7aa7ff; }
  .wrap { container-type: inline-size; }
  .page { gap: 18px; }
  section { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; }
  section h3 { margin: 0 4px; }
  header { flex-wrap: wrap; }
  header .seg { margin-inline-start: auto; }
  header .seg + .talk { margin-inline-start: 0; }
  .note { padding: 0 4px; font-size: 12px; color: var(--secondary-text-color); }
  .seg { display: inline-flex; gap: 4px; padding: 3px; border-radius: 999px; background: var(--secondary-background-color); }
  .seg button, .season .seg button { min-height: 36px; min-width: 0; padding: 0 14px; border: 0; border-radius: 999px; background: none; font-size: 14px; }
  .seg button[aria-pressed="true"], .season .seg button[aria-pressed="true"] { color: var(--text-primary-color, #fff); background: var(--primary-color); font-weight: 500; }
  .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .tile { padding: 12px 14px; }
  .tile b { font-size: 26px; font-weight: 700; line-height: 1.15; font-variant-numeric: tabular-nums; }
  .tile b.long { font-size: 20px; line-height: 30px; }
  .tile.warn { border-color: color-mix(in srgb, var(--warn) 40%, var(--divider-color)); background: var(--warn-back); }
  .tile.warn span { color: var(--warn); overflow-wrap: anywhere; }
  .item { grid-template-columns: minmax(0, 1fr) auto auto; }
  .open { align-items: center; }
  .item > .open:only-child { grid-column: 1 / -1; }
  .item .open { min-height: 52px; padding-block: 8px; }
  .item b.name { font-weight: 500; }
  .texts .state { flex: initial; font-size: 13px; }
  .circle { border-radius: 12px; color: var(--secondary-text-color); background: var(--secondary-background-color); }
  [data-on] > .open .circle, [data-on] > .top .circle, [data-kind="room"] .circle, [data-kind="fridge"] .circle, [data-kind="freezer"] .circle { color: var(--dev); background: color-mix(in srgb, var(--dev) 16%, transparent); }
  .dot { flex: none; width: 10px; height: 10px; border-radius: 50%; border: 2px solid var(--disabled-text-color, #c3c9d2); }
  [data-on] .dot { background: var(--dev); border-color: var(--dev); }
  [data-tone="busy"] { color: var(--primary-color) !important; font-weight: 500; }
  [data-tone="ok"] { color: var(--ok) !important; font-weight: 500; }
  [data-tone="err"] { color: var(--wrong) !important; font-weight: 500; }
  button.retry { min-height: 36px; padding: 0 10px; border-radius: 999px; border-color: color-mix(in srgb, var(--wrong) 45%, transparent); background: none; color: var(--wrong); font-size: 13px; font-weight: 500; white-space: nowrap; }
  .value { padding-inline: 8px 10px; font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .sw i::after { top: 3px; inset-inline-start: 3px; width: 16px; height: 16px; box-shadow: 0 1px 2px rgb(0 0 0 / .25); }
  .sw[aria-checked="true"] i::after { inset-inline-start: 21px; }
  .sw[aria-busy="true"] i { opacity: 1; box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary-color) 32%, transparent); }
  .sw[aria-busy="true"] i::after { scale: .8; }
  .sw.wait[aria-busy="true"] i { background: none; border: 1.5px solid var(--primary-color); box-shadow: none; }
  .sw.wait[aria-busy="true"] i::after { top: 50%; inset-inline-start: 50%; width: 8px; height: 8px; margin: -6px; scale: 1; background: none; box-shadow: none;
    border: 2px solid color-mix(in srgb, var(--primary-color) 25%, transparent); border-top-color: var(--primary-color); animation: turn .8s linear infinite; }
  @keyframes turn { to { transform: rotate(360deg); } }
  button.names { display: flex; flex-wrap: wrap; gap: 6px; width: 100%; min-height: 0; padding: 0 14px 10px; border: 0; border-radius: 0; background: none; }
  .names span { padding: 3px 8px; border-radius: 999px; font-size: 12px; color: var(--secondary-text-color); background: var(--secondary-background-color); }
  .names .lit { color: var(--primary-text-color); background: color-mix(in srgb, var(--dev) 18%, transparent); }
  .names .lost { color: var(--warn); background: var(--warn-back); }
  .names .asked { outline: 1px dashed var(--primary-color); outline-offset: -1px; animation: pulse 1.1s ease-in-out infinite; }
  .names .missed { color: var(--wrong); background: color-mix(in srgb, var(--wrong) 14%, transparent); }
  @keyframes pulse { 50% { opacity: .5; } }
  button.fold { display: flex; align-items: center; gap: 6px; width: 100%; min-height: 40px; padding: 0 14px; border: 0; border-top: 1px solid var(--divider-color); border-radius: 0; background: none; color: var(--primary-color); font-size: 13px; }
  .fold ha-icon { --mdc-icon-size: 18px; transition: transform .15s; }
  .fold[aria-expanded="true"] ha-icon.turns { transform: rotate(180deg); }
  .within .item { border-top: 1px solid var(--divider-color); }
  .acs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .acs .item { display: flex; flex-direction: column; align-items: stretch; padding: 0; border: 1px solid var(--divider-color); border-radius: 14px; overflow: hidden; background: var(--card-background-color); }
  .acs .item[data-on] { border-color: color-mix(in srgb, var(--dev) 55%, var(--divider-color)); }
  .acs .open { flex: 1; flex-direction: column; align-items: stretch; justify-content: flex-start; gap: 6px; padding: 12px 12px 4px; }
  .acs .first { display: flex; align-items: flex-start; justify-content: space-between; gap: 6px; font-size: 15px; }
  .acs .first ha-icon { flex: none; color: var(--secondary-text-color); }
  .acs [data-on] .first ha-icon { color: var(--dev); }
  .acs .item:only-child { grid-column: 1 / -1; }
  .acs .room b { color: var(--primary-text-color); font-size: 28px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .acs .room, .acs .state { font-size: 13px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .acs [data-on] .state { color: var(--primary-text-color); font-weight: 500; }
  .acs .lost { align-self: flex-start; padding: 2px 6px; border-radius: 6px; color: var(--warn); background: var(--warn-back); }
  .acs .foot { display: flex; align-items: center; justify-content: space-between; gap: 4px; min-height: 44px; padding: 0 6px 4px 4px; }
  .pills { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
  .item .pills { padding: 0 8px 12px 14px; }
  .pills button { padding: 0 4px; background: var(--secondary-background-color); font-size: 14px; }
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
  button.clock { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 12px; border: 0; border-radius: 999px; background: var(--secondary-background-color); font-size: 13px; font-variant-numeric: tabular-nums; white-space: pre-wrap; }
  .clock ha-icon { --mdc-icon-size: 16px; }
  .season { justify-content: space-between; }
  .season .name { flex: 1 1 auto; }
  .back { position: fixed; inset: 0; z-index: 5; background: rgb(15 20 28 / .5); }
  .sheet { position: fixed; z-index: 6; inset-inline: 0; bottom: 0; max-width: 520px; max-height: 92vh; max-height: 92dvh; margin: 0 auto; padding: 10px 18px calc(22px + env(safe-area-inset-bottom));
    display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; overflow-y: auto; overscroll-behavior: contain; border-radius: 22px 22px 0 0; background: var(--card-background-color); }
  .sheet:not(.top-down)::before { content: ""; justify-self: center; width: 40px; height: 4px; border-radius: 2px; background: var(--disabled-text-color, #c3c9d2); }
  .sheet .top { position: sticky; top: -10px; z-index: 1; display: flex; align-items: center; gap: 12px; padding: 4px 0; background: var(--card-background-color); }
  .top h2 { flex: 1; min-width: 0; font-weight: 700; overflow-wrap: anywhere; }
  .top .who { flex: 1; min-width: 0; }
  .top .now { font-size: 13px; color: var(--secondary-text-color); }
  .top > button { flex: none; width: 44px; padding: 0; border: 0; border-radius: 50%; background: var(--secondary-background-color); }
  .two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .stat { display: grid; align-content: start; gap: 2px; padding: 12px 14px; border: 0; border-radius: 14px; background: var(--secondary-background-color); text-align: start; font-size: 13px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .stat b { font-size: 32px; font-weight: 700; line-height: 1.2; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  button.stat b { font-size: 22px; }
  button.stat .name { font-size: 14px; font-weight: 500; color: var(--primary-text-color); }
  .bigs { display: grid; gap: 8px; }
  .bigs button, button.send { min-height: 52px; border-radius: 12px; font-size: 16px; font-weight: 700; }
  .bigs .go { color: var(--on-dev); background: var(--dev); border-color: var(--dev); }
  .sheet button[aria-busy="true"] { opacity: .65; }
  .part { display: grid; gap: 8px; }
  .part > span { font-size: 13px; font-weight: 500; color: var(--secondary-text-color); }
  .part.beside { display: flex; align-items: center; justify-content: space-between; }
  .grid { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 6px; }
  .grid button { padding: 0 2px; border: 0; background: var(--secondary-background-color); font-size: 14px; }
  .grid button[aria-pressed="true"] { color: var(--text-primary-color, #fff); background: var(--primary-color); font-weight: 500; }
  .step-by { display: flex; align-items: center; gap: 10px; }
  .step-by button { width: 44px; padding: 0; border-radius: 50%; font-size: 22px; }
  .degrees { min-width: 56px; text-align: center; font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .sheet section { padding-top: 12px; border-top: 1px solid var(--divider-color); }
  .sheet .row { padding: 8px 14px; }
  .sheet .row .texts { display: flex; flex-wrap: wrap; justify-content: space-between; column-gap: 12px; }
  .sheet .row b { font-size: 14px; font-weight: 500; }
  .fail { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
  .item .bad, .clock .bad { color: var(--warn); font-weight: 500; }
  [role="alert"] { color: var(--wrong); }
  @container (min-width: 560px) { .tiles { grid-template-columns: repeat(4, minmax(0, 1fr)); } .acs { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
  @media (prefers-reduced-motion: reduce) { .names .asked { animation: none !important; } .sw.wait i::after { animation-duration: 2s !important; } .fold ha-icon { transition: none; } }`;

const isOn = (state) => !GONE.includes(state) && state !== "off" && state !== "closed";
const idsOf = (item) => item.members || [item.id];
const family = (item) => (item.kind.startsWith("ac") ? "ac" : "light");
// "Garden light" among lights is "Garden"
const short = (name) => name.replace(/^(אור(ות)?|מזגן)\s+(?=\S)/, "").replace(/(\S)\s+(lights?|AC)$/i, "$1");

class Devices extends withTalk(LivePage) {
  static text = TEXT;
  pending = new Map();    // item ID -> { on, settings?, sent, shown?, timer, slow } while a command is on its way
  failed = new Map();     // item ID -> { text, want?, sent?, late } of a command that didn't get there
  done = new Map();       // item ID -> { text, timer }: for a moment, after a command that took a while
  held = new Map();       // climate ID -> { state, timer }: what an AC just reached
  extras = new Map();     // item ID -> { power, off }: the sensors of a boiler or a plug
  expanded = new Set();   // the groups whose devices are listed
  sheet = null;           // { id, draft, changes, from }: `draft` is what was chosen for an AC and not sent yet

  connectedCallback() {
    super.connectedCallback();
    this.onkeydown = (e) => { if (e.key === "Escape" && (this.sheet || this.talk)) { e.stopPropagation(); this.talk ? this.endTalk() : this.close(); } };
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    for (const { timer, slow } of [...this.pending.values(), ...this.held.values(), ...this.done.values()]) { clearTimeout(timer); clearTimeout(slow); }
    for (const all of [this.pending, this.held, this.done]) all.clear();
    this.sheet = this.talk = null;
  }

  watched() {
    return [this.home.season, this.assistant, ...this.items.flatMap((i) => [i.id, i.entity, ...(i.members || []), ...Object.values(this.extras.get(i.id) || {})]), ...this.sensors.flatMap((s) => s.parts)].filter(Boolean);
  }

  settle() {
    this.toggleAttribute("dark", !!this._hass.themes?.darkMode);
    this.extras.clear();
    const { entities, states } = this._hass, sensors = Object.values(entities).filter((e) => e.platform === SWITCHER && e.device_id && e.entity_id.startsWith("sensor."));
    for (const item of this.items.filter((i) => POWER.includes(i.kind))) {
      const own = sensors.filter((e) => e.device_id === entities[item.id].device_id);
      this.extras.set(item.id, { power: own.find((e) => states[e.entity_id]?.attributes.device_class === "power")?.entity_id, off: own.find((e) => e.translation_key === "shutdown_time")?.entity_id });
    }
    for (const [id, op] of this.pending) {
      const item = this.find(id);
      if (!item) this.finish(id);
      else if (this.reached(item, op)) this.finish(id, null, item);
      else if (idsOf(item).every((one) => this.isGone(one))) this.finish(id, "silent", item);
    }
    for (const [id, { want, late }] of this.failed) {     // it got there after all
      const item = this.find(id);
      if (!item || (late && this.reached(item, want))) this.failed.delete(id);
    }
    if (this.sheet && !this.find(this.sheet.id)) this.sheet = null;
  }

  // The page is built anew: a switch that changed still moves
  draw() {
    const all = () => this.root.querySelectorAll(".sw"), was = new Map([...all()].map((b) => [b.dataset.id, b.getAttribute("aria-checked")]));
    super.draw();
    for (const b of all()) {
      const now = b.getAttribute("aria-checked"), from = was.get(b.dataset.id);
      if (from && from !== now && !b.classList.contains("wait")) this.move(b.firstChild, [from, now].map((on) => ({ insetInlineStart: on === "true" ? "21px" : "3px" })), { duration: 280, easing: "cubic-bezier(.2,.8,.2,1)", pseudoElement: "::after" });
    }
  }

  move(node, frames, how) { if (!matchMedia("(prefers-reduced-motion: reduce)").matches) node.animate(frames, how); }

  find(id) { return this.items.find((i) => i.id === id); }

  isGone(id) { return GONE.includes(this._hass.states[id]?.state ?? "unavailable"); }

  // --- states and commands ---

  // As it is shown: an AC that just reached what was asked for stays so for a moment
  read(id) {
    const now = this._hass.states[id], held = this.held.get(id);
    return now && held && !GONE.includes(now.state) ? held.state : now || { state: "unavailable", attributes: {} };
  }

  // Whether every device that is connected is in the state that was asked for. A shutter that is on its way is
  reached(item, { on, settings }) {
    const now = idsOf(item).filter((id) => !this.isGone(id)).map((id) => this._hass.states[id]);
    if (item.kind === "cover") return now.length > 0 && (on ? ["open", "opening"] : ["closed", "closing"]).includes(now[0].state);
    return now.length > 0 && now.every((s) => isOn(s.state) === on
      && (!settings || (s.state === HA_MODE[settings.mode] && (!settings.temperature || Number(s.attributes.temperature) === settings.temperature))));
  }

  // { on: true | false | null (partly on, or not connected), any: whether something is on, gone, text, set?: an AC's in short }
  stateOf(item) {
    const t = this.t;
    if (item.members) {
      const states = item.members.map((id) => this.read(id).state), known = states.filter((s) => !GONE.includes(s)), n = known.filter(isOn).length, kind = family(item);
      if (!known.length) return { on: null, any: false, gone: true, text: t.gone };
      const all = n === states.length, none = n === 0 && known.length === states.length;
      return { on: all ? true : none ? false : null, any: n > 0, text: all ? t.allOn[kind] : none ? t.allOff : t.some[kind](n, states.length) };
    }
    const { state, attributes } = this.read(item.id), on = isOn(state);
    if (GONE.includes(state)) return { on: null, any: false, gone: true, text: t.gone, set: t.gone };
    if (!item.entity) return { on, any: on, text: t.notSet, set: t.notSet };
    if (item.kind === "cover") {
      const at = attributes.current_position;
      return { on, any: on, text: t[state] && state !== "open" ? t[state] : `${t.open}${at > 0 && at < 100 ? ` ${at}%` : ""}` };
    }
    if (item.kind === "ac") {
      const set = on ? this.settingText({ mode: MODE[state], temperature: !["fan_only", "dry"].includes(state) && attributes.temperature, fan: attributes.fan_mode }) : t.off;
      return { on, any: on, set, text: on ? `${t.on} · ${set}` : t.off };
    }
    const more = on && this.extras.has(item.id) ? [this.powerOf(item), this.minutesLeft(item) && t.left(this.minutesLeft(item))] : [];
    return { on, any: on, text: [on ? t.on : t.off, ...more].filter(Boolean).join(" · ") };
  }

  // "Cool 24° · fan low"
  settingText({ mode, temperature, fan }) {
    const t = this.t;
    return [[t.modes[mode], temperature && t.degrees(temperature)].filter(Boolean).join(" "), t.fans[fan] && `${t.fan} ${t.fans[fan]}`].filter(Boolean).join(" · ");
  }

  // The room's own thermometer is nearer to people than the one inside the AC
  roomNow(item) {
    const clock = item.area && this.sensors.find((s) => s.kind === "room" && s.area === item.area && s.degrees !== null), n = clock ? clock.degrees : this.read(item.id).attributes.current_temperature;
    return typeof n === "number" ? { text: degreesText(this._hass, n), clock: !!clock } : null;
  }

  powerOf(item) {
    const s = this._hass.states[this.extras.get(item.id).power];
    return s && Number(s.state) > 0 ? `${Number(s.state).toLocaleString(this._hass.language)} ${s.attributes.unit_of_measurement || "W"}` : "";
  }

  minutesLeft(item) {
    const left = Math.ceil((Date.parse(this._hass.states[this.extras.get(item.id)?.off]?.state) - Date.now()) / 60000);
    return left > 0 ? left : 0;
  }

  // The command that a device waits for: its own, or its group's until it is there
  operation(item) {
    const own = this.pending.get(item.id);
    if (own || item.members || this.isGone(item.id)) return own;
    return [...this.pending].find(([id, op]) => this.find(id)?.members?.includes(item.id) && !this.reached(item, op))?.[1];
  }

  // What is said about the last command: { tone, text }, or undefined
  feedback(item) {
    const op = this.operation(item), failed = this.failed.get(item.id), done = this.done.get(item.id);
    if (op) return op.shown ? { tone: "busy", text: this.doingText(item, op) } : undefined;
    return failed ? { tone: "err", text: failed.text } : done && { tone: "ok", text: done.text };
  }

  // Which words: what was asked, of one or of all
  verb(item, { on, sent }, all = false) { return item.kind === "cover" ? (on ? "open" : "close") : sent ? "send" : all && item.members ? (on ? "allOn" : "allOff") : on ? "on" : "off"; }

  doingText(item, op) {
    const text = this.t.doing[this.verb(item, op)];
    return item.members ? `${text} ${this.t.of(item.members.filter((id) => this.reached({ id }, op)).length, item.members.length)}` : text;
  }

  doneText(item, op) {
    const { done } = this.t, connected = idsOf(item).filter((id) => !this.isGone(id)).length;
    return op.sent && item.members ? done.sendAll(connected) : done[this.verb(item, op, true)];
  }

  failText(item, op, why) {
    const t = this.t, missed = (item.members || []).filter((id) => !this.reached({ id }, op));
    if (why === "silent" && missed.length) return `${t.of(item.members.length - missed.length, item.members.length)} · ${t.missed(missed.map((id) => this.shortOf(id)))}`;
    return `${t.didnt[this.verb(item, op, true)]} · ${t.why[why]}`;
  }

  // Where devices of different rooms are listed together, those with the same name are told apart by the room
  roomOf(item) {
    const same = this.items.filter((i) => family(i) === family(item) && !i.members === !item.members && i.name === item.name);
    return same.length > 1 && this._hass.areas[item.area] && !same.some((i) => i !== item && i.area === item.area) ? shownRoom(this._hass, item.area) : "";
  }

  shortOf(id) {
    const item = this.find(id);
    return (item && this.roomOf(item)) || short(item?.name || this.nameOf(id));
  }

  fullName(item) { return [item.name, this.roomOf(item)].filter(Boolean).join(" · "); }

  // A group that is partly on turns off first
  tap(item) { return this.command(item, { on: !this.stateOf(item).any }); }

  // want: { on, settings? }; `sent` is whether the settings go with it
  async command(item, want, sent = false) {
    if (this.operation(item)) return;
    const { on, settings } = want, { id } = item, data = { entity_id: item.entity };
    const [domain, service] = item.kind === "cover" ? ["cover", on ? "open_cover" : "close_cover"]
      : sent ? [PRODUCT, "turn_on_with"] : [item.entity.split(".")[0], on ? "turn_on" : "turn_off"];
    this.forget(id);
    for (const one of idsOf(item)) this.release(one);
    const ac = family(item) === "ac", wait = ac ? WAIT_MS.ac + WAIT_MS.more * (idsOf(item).length - 1) : WAIT_MS.other;
    const op = { ...want, sent, timer: setTimeout(() => this.finish(id, "silent", item), wait), slow: setTimeout(() => { op.shown = true; this.draw(); }, SLOW_MS) };
    this.pending.set(id, op);
    this.draw();
    try {
      await this._hass.callService(domain, service, sent ? { ...data, ...settings } : data);
      if (this.pending.get(id) === op && this.reached(item, want)) this.finish(id, null, item);   // it was so already
    } catch (e) {
      if (this.pending.get(id) === op) this.finish(id, "rejected", item);
    }
  }

  again(item) {
    const { want, sent } = this.failed.get(item.id);
    if (!want) return this.stop(item);
    if (this.sheet?.id === item.id) this.sheet.draft = null;
    return this.command(item, want, sent);
  }

  forget(id) {
    this.failed.delete(id);
    clearTimeout(this.done.get(id)?.timer);
    this.done.delete(id);
  }

  finish(id, why = null, item = null) {
    const op = this.pending.get(id);
    if (!op) return;
    clearTimeout(op.timer);
    clearTimeout(op.slow);
    this.pending.delete(id);
    let said = "";
    if (why) {
      said = this.failText(item, op, why);
      this.failed.set(id, { text: said, want: { on: op.on, ...(op.settings ? { settings: op.settings } : {}) }, sent: op.sent, late: !this.reached(item, op) });
      if (this.sheet?.id === id && op.sent) this.sheet.draft ||= op.settings;   // so it can be sent again
    } else if (item && op.shown && item.kind !== "cover") {
      said = this.doneText(item, op);
      this.done.set(id, { text: said, timer: setTimeout(() => { this.done.delete(id); this.draw(); }, DONE_MS) });
    }
    for (const ac of !why && item && family(item) === "ac" ? idsOf(item) : []) {
      if (this.isGone(ac)) continue;
      this.held.set(ac, { state: this._hass.states[ac], timer: setTimeout(() => { this.release(ac); this.draw(); }, HOLD_MS) });
    }
    this.draw();
    if (said) this.say(`${this.fullName(item)}: ${said}`);
    if (why) for (const b of this.root.querySelectorAll(`.sw[data-id$="${CSS.escape(id)}"]`)) this.move(b, [0, -4, 4, -4, 4, 0].map((x) => ({ transform: `translateX(${x}px)` })), 420);
  }

  release(ac) {
    clearTimeout(this.held.get(ac)?.timer);
    this.held.delete(ac);
  }

  async stop(item) {
    this.forget(item.id);
    try {
      await this._hass.callService("cover", "stop_cover", { entity_id: item.entity });
      this.finish(item.id);     // where it stopped isn't what was asked for
    } catch (e) {
      this.failed.set(item.id, { text: this.t.why.rejected });
      this.draw();
    }
  }

  // --- the page ---

  get by() {
    try { return localStorage.getItem(REMEMBERED) === "room" ? "room" : "type"; } catch (e) { return this.chosenBy || "type"; }
  }

  set by(by) {
    this.chosenBy = by;
    try { localStorage.setItem(REMEMBERED, by); } catch (e) { /* it is only not remembered */ }
  }

  build() {
    const t = this.t, whole = this.constructor.page, item = this.sheet && this.find(this.sheet.id);
    const parts = () => (!whole ? [...this.season(), ...this.groups(), ...this.rooms()] : this.by === "type" ? this.types() : this.rooms());
    const main = el("div", { className: "page main" }, ...(whole ? [...this.header(t.title), ...this.summary(), ...this.guardLine()] : []), ...(this.items.length ? parts() : [el("p", { textContent: t.empty })]));
    if (whole) {
      const order = this.segment(t.order, ["type", "room"].map((by) => [`by-${by}`, t.by[by], this.by === by, () => { this.by = by; this.draw(); }]));
      main.querySelector("header").append(...(this.items.length ? [order] : []), ...this.talkButton());
    }
    main.inert = !!(item || this.talk);
    return el("div", {}, main, ...(this.talk ? this.talkSheet() : item ? this.dialog(item) : []));
  }

  // options: [data-id, text, whether it is chosen, what a tap does, more for the button]
  segment(label, options) {
    const box = el("div", { className: "seg" }, ...options.map(([id, text, chosen, onClick, more]) => {
      const b = this.button(id, text, onClick, more);
      b.setAttribute("aria-pressed", chosen);
      return b;
    }));
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", label);
    return box;
  }

  block(title, ...children) { return el("section", {}, el("h3", { textContent: title }), ...children); }

  list(rows) { return rows.length ? [el("div", { className: "list" }, ...rows)] : []; }

  tiles(acs, name) { return acs.length ? [el("div", { className: "acs" }, ...acs.map((i) => this.acTile(i, name)))] : []; }

  groups() {
    const groups = GROUPS.flatMap((kind) => this.items.filter((i) => i.kind === kind));
    return groups.length ? [this.block(this.t.types.groups, ...groups.map((g) => this.groupCard(g)))] : [];
  }

  types() {
    const t = this.t, of = (...kinds) => this.items.filter((i) => kinds.includes(i.kind)), rows = (items) => this.list(items.map((i) => this.device(i)));
    const clocks = this.sensors.filter((s) => s.kind === "room"), cold = this.sensors.filter((s) => s.kind !== "room"), alone = (s) => s.area && clocks.filter((c) => c.area === s.area).length === 1;
    const grouped = new Set(of("light_group").flatMap((g) => g.members)), acs = of("ac");
    return [...this.groups(), ...[
      [t.types.acs, acs.length ? [...this.season(), ...this.tiles(acs, (i) => this.shortOf(i.id)), el("p", { className: "note", textContent: t.infrared })] : []],
      [t.types.rooms, this.list(clocks.map((s) => this.thermometer(s, alone(s) ? shownRoom(this._hass, s.area) : s.name)))],
      [t.types.cold, this.list(cold.map((s) => this.thermometer(s)))],
      [grouped.size ? t.types.others : t.types.lights, rows(of("light").filter((i) => !grouped.has(i.id)))],
      [t.types.power, rows(of(...POWER))], [t.types.covers, rows(of("cover"))],
    ].filter(([, parts]) => parts.length).map(([title, parts]) => this.block(title, ...parts))];
  }

  // Each device in its room; groups are not in any. A room that has only a thermometer is shown too
  rooms() {
    const t = this.t;
    return [...Object.keys(this._hass.areas), null].flatMap((id) => {
      const items = (this.home.rooms.find((r) => r.id === id)?.items || []).filter((i) => !i.members), sensors = this.sensors.filter((s) => s.area === id), clocks = sensors.filter((s) => id && s.kind === "room");
      const rest = [["light"], POWER, ["cover"]].flatMap((kinds) => items.filter((i) => kinds.includes(i.kind)));
      const parts = [...this.tiles(items.filter((i) => i.kind === "ac"), (i) => i.name), ...this.list([...rest.map((i) => this.device(i, "", i.name)), ...sensors.filter((s) => !clocks.includes(s)).map((s) => this.thermometer(s))])];
      if (!parts.length && !clocks.length) return [];
      const block = this.block(id ? shownRoom(this._hass, id) : t.noRoom, ...parts);
      if (clocks.length) block.prepend(el("div", { className: "head" }, block.firstChild, ...clocks.map((s) => this.clockButton(s, clocks.length > 1))));
      return [block];
    });
  }

  // What all ACs are turned on with. `at` tells the choice in a sheet from the one on the page
  season(at = "") {
    const t = this.t, look = this.seasonLook();
    if (!look) return [];
    const degrees = (option) => { const all = new Set(Object.values(this.known?.seasonal || {}).map((has) => has[option])); return all.size === 1 ? ` ${t.degrees([...all][0])}` : ""; };
    return [el("div", { className: "season" }, el("span", { className: "name", textContent: t.season }),
      this.segment(t.season, ["cool", "heat"].map((option) => [`${at}season-${option}`, `${t.modes[option]}${degrees(option)}`, look.now === option, () => this.choose(option), { disabled: look.gone }])), ...this.alert(look.problem))];
  }

  // What is wrong with what a thermometer shows
  wrongs({ kind, degrees, battery }) {
    const t = this.t, limit = LIMITS[kind];
    return [degrees !== null && degrees > limit && t.above(degreesText(this._hass, limit)), battery !== null && battery < LOW_BATTERY && t.battery(Math.round(battery))].filter(Boolean);
  }

  clockButton(s, named) {
    const t = this.t, b = this.button(`open-${s.id}`, "", () => this.moreInfo(s.id)), humidity = s.humidity !== null && ` · ${Math.round(s.humidity)}%`;
    b.className = "clock";
    b.append(this.icon(KIND_ICON.room), el("span", {}, `${named ? `${s.name} ` : ""}${s.degrees === null ? t.gone : `${degreesText(this._hass, s.degrees)}${humidity || ""}`}`,
      ...this.wrongs(s).map((text) => el("span", { className: "bad", textContent: ` · ${text}` }))));
    b.setAttribute("aria-label", `${t.temperature}: ${b.textContent}`);
    return b;
  }

  thermometer(s, name = s.name) {
    const t = this.t, open = this.button(`open-${s.id}`, "", () => this.moreInfo(s.id)), wrongs = this.wrongs(s);
    open.className = "open";
    const said = [s.degrees === null ? t.gone : "", s.humidity !== null && s.degrees !== null ? t.humidity(Math.round(s.humidity)) : ""].filter(Boolean);
    const state = [...said, ...wrongs].map((text, n) => el("span", { className: wrongs.includes(text) ? "bad" : "", textContent: `${n ? " · " : ""}${text}` }));
    open.append(el("span", { className: "circle" }, this.icon(KIND_ICON[s.kind])), el("span", { className: "texts" }, el("b", { className: "name", textContent: name }), ...(state.length ? [el("span", { className: "state" }, ...state)] : [])));
    if (s.degrees !== null) open.append(el("span", { className: "value", textContent: degreesText(this._hass, s.degrees) }));
    const row = el("div", { className: "item" }, open);
    row.dataset.row = row.dataset.item = s.id;
    row.dataset.kind = s.kind;
    return row;
  }

  // Home Assistant's own window about an entity, with its history
  moreInfo(entityId) { this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } })); }

  summary() {
    const t = this.t, states = this.items.filter((i) => !i.members).map((i) => ({ i, s: this.stateOf(i) })), count = (kind) => states.filter((x) => x.i.kind === kind && x.s.any).length;
    const has = (kind) => states.some((x) => x.i.kind === kind), lost = states.filter((x) => x.s.gone).map((x) => this.fullName(x.i));
    const tiles = [has("light") && [count("light"), t.lightsOn], has("ac") && [count("ac"), t.acsOn],
      ...states.filter((x) => x.i.kind === "boiler").map(({ i, s }) => [s.any && this.minutesLeft(i) ? t.left(this.minutesLeft(i)) : s.gone ? t.gone : s.any ? t.on : t.off, i.name]),
      states.length > 0 && (lost.length ? [lost.length, `${t.lost}: ${lost.join(", ")}`, "warn"] : ["✓", t.allThere])].filter(Boolean);
    return tiles.length ? [el("div", { className: "tiles" }, ...tiles.map(([value, name, more = ""]) => el("div", { className: `tile ${more}`.trim() },
      el("b", { className: String(value).length > 5 ? "long" : "", textContent: value }), el("span", { textContent: name }))))] : [];
  }

  // Only while it is on duty: someone may wonder why a lamp went back
  guardLine() {
    const t = this.t, guard = this._hass.states[this.ids.guard_on_duty], { choice, end, wrong = [] } = guard?.attributes || {};
    if (guard?.state !== "on" || !t.guard[choice] || !end) return [];
    const { day, minutes } = nowAt(this.zone, new Date(end)), text = (content) => el("p", { className: "soft", textContent: content });
    return [text(t.guard[choice](t.at(this.dayText(day), this.timeText(minutes)))), ...(wrong.length ? [text(t.guardWrong(wrong.map((id) => this.nameOf(id)).join(", ")))] : [])];
  }

  // Its switch, and while its last command failed also the button that repeats it
  switchOf(item, s, at) {
    const op = this.operation(item), b = this.toggle(at + item.id, this.fullName(item), !s.gone && s.any, () => this.tap(item), { disabled: !!s.gone || !item.entity, busy: !!op });
    if (op?.shown) b.classList.add("wait");
    return b;
  }

  retryOf(item, at = "") {
    if (!this.failed.has(item.id) || this.operation(item)) return [];
    const b = this.button(`retry-${at}${item.id}`, this.t.retry, () => this.again(item));
    b.className = "retry";
    return [b];
  }

  stateLine(text, tone) {
    const line = el("span", { className: "state", textContent: text });
    if (tone) line.dataset.tone = tone;
    return line;
  }

  marked(node, item, s, at, f) {
    node.dataset.row = node.dataset.item = at + item.id;
    node.dataset.kind = item.kind;
    if (s.any) node.dataset.on = true;
    if (f?.tone === "err") node.dataset.problem = "";
    return node;
  }

  // `at` tells a device's row in its group ("of-") or in a group's sheet ("in-") from its row on the page
  device(item, at = "", name = at ? this.shortOf(item.id) : this.fullName(item)) {
    const t = this.t, s = this.stateOf(item), f = s.gone ? undefined : this.feedback(item), room = item.kind === "ac" && this.roomNow(item);
    const usual = item.kind === "light" && item.entity && !s.gone ? "" : item.kind === "ac" ? [s.set, room && t.room(room.text)].filter(Boolean).join(" · ") : s.text, text = f ? f.text : usual;
    const open = this.button(`${at}open-${item.id}`, "", () => this.open(item.id, `${at}open-${item.id}`));
    open.className = "open";
    open.append(at ? el("span", { className: "dot" }) : el("span", { className: "circle" }, this.icon(KIND_ICON[item.kind])),
      el("span", { className: "texts" }, el("b", { className: "name", textContent: name }), ...(text ? [this.stateLine(text, f?.tone)] : [])));
    const row = el("div", { className: "item" }, open, ...(s.gone ? [] : this.retryOf(item, at)), item.kind === "cover" ? this.pills(item, s, at) : this.switchOf(item, s, at));
    return this.marked(row, item, s, at, f);
  }

  pills(item, s, at = "") {
    const t = this.t, disabled = !!s.gone || !item.entity, busy = !!this.operation(item), go = (on) => () => this.command(item, { on });
    return el("div", { className: "pills" }, this.button(`${at}up-${item.id}`, t.doOpen, go(true), { disabled, busy }), this.button(`${at}stop-${item.id}`, t.doStop, () => this.stop(item), { disabled }),
      this.button(`${at}down-${item.id}`, t.doClose, go(false), { disabled, busy }));
  }

  acTile(item, name) {
    const t = this.t, s = this.stateOf(item), f = s.gone ? undefined : this.feedback(item), room = this.roomNow(item), open = this.button(`open-${item.id}`, "", () => this.open(item.id, `open-${item.id}`));
    open.className = "open";
    const state = this.stateLine(f ? f.text : s.set, f?.tone);
    if (s.gone) state.classList.add("lost");
    open.append(el("span", { className: "first" }, el("b", { className: "name", textContent: name(item) }), this.icon(KIND_ICON.ac)),
      el("span", { className: "room" }, el("b", { textContent: room ? room.text : "—" }), ...(room ? [` ${t.inRoom}`] : [])), state);
    return this.marked(el("div", { className: "item" }, open, el("div", { className: "foot" }, this.switchOf(item, s, ""), ...(s.gone ? [] : this.retryOf(item)))), item, s, "", f);
  }

  // A group with the names of what is in it. Opened, each has its own switch
  groupCard(item) {
    const t = this.t, kind = family(item), inside = item.members.map((id) => this.find(id)).filter(Boolean), open = this.expanded.has(item.id), failed = this.failed.get(item.id)?.want;
    const flip = () => { if (!this.expanded.delete(item.id)) this.expanded.add(item.id); this.draw(); };
    const names = this.button(`names-${item.id}`, "", flip);
    names.className = "names";
    names.tabIndex = -1;      // the button below does the same
    names.setAttribute("aria-hidden", "true");
    names.append(...item.members.map((id) => {
      const one = this.find(id) || { id, kind }, look = this.isGone(id) ? "lost" : this.operation(one) ? "asked" : failed && !this.reached(one, failed) ? "missed" : isOn(this.read(id).state) ? "lit" : "";
      return el("span", { className: look, textContent: this.shortOf(id) });
    }));
    const fold = (id, text, onClick, icon) => {
      const b = this.button(id, text, onClick);
      b.className = "fold";
      b.append(this.icon(icon));
      return b;
    };
    const expander = (id) => {
      const b = fold(id, open ? t.hide : t.show[kind](inside.length), flip, "chevron-down");
      b.lastChild.classList.add("turns");
      b.setAttribute("aria-expanded", open);
      return b;
    };
    const card = el("div", { className: "list" }, this.device(item), names, ...(kind === "ac" && item.entity ? [fold(`settings-${item.id}`, t.settingsOfAll, () => this.open(item.id, `settings-${item.id}`), "tune-variant")] : []),
      ...(inside.length ? [expander(`show-${item.id}`)] : []), ...(open ? [el("div", { className: "within" }, ...inside.map((i) => this.device(i, "of-"))), expander(`hide-${item.id}`)] : []));
    card.dataset.kind = item.kind;
    return card;
  }

  // --- the sheet ---

  // `from`: the button that opened it
  open(id, from) {
    this.sheet = { id, draft: null, changes: null, from: this.sheet?.from || from };
    this.draw();
    this.shadowRoot.querySelector(".sheet h2").focus();
    this.loadChanges(this.sheet);
  }

  close() {
    const { from } = this.sheet;
    this.sheet = null;
    this.draw();
    this.shadowRoot.querySelector(`[data-id="${CSS.escape(from)}"]`)?.focus();
  }

  dialog(item) {
    const s = this.stateOf(item), f = this.feedback(item), bad = f?.tone === "err";
    const now = el("p", { className: "now", textContent: f && !bad ? f.text : s.text });
    if (f && !bad) now.dataset.tone = f.tone;
    const parts = this.sheetOf(this.fullName(item), () => this.close(), ...(bad ? [el("div", { className: "fail" }, ...this.alert(f.text), ...(s.gone ? [] : this.retryOf(item, "in-")))] : []),
      ...this.controls(item, s), ...this.about(item), ...this.members(item), ...this.itsSchedules(item), ...this.itsChanges(item));
    const sheet = parts[1], top = sheet.querySelector(".top"), title = top.firstChild;
    top.prepend(el("span", { className: "circle" }, this.icon(KIND_ICON[item.kind])), el("div", { className: "who" }, title, now));
    sheet.dataset.kind = item.kind;
    if (s.any) sheet.dataset.on = true;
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

  controls(item, s) {
    const t = this.t, disabled = !!s.gone, busy = !!this.operation(item), many = !!item.members, ac = family(item) === "ac";
    if (!item.entity) return this._hass.user?.is_admin ? [el("div", { className: "line" }, this.link("/switcher-home-setup", t.toSetup))] : [];
    if (item.kind === "cover") return [this.pills(item, s, "in-")];
    const can = this.settingsFor(item), shown = can && this.chosen(item, can), { draft } = this.sheet, bigs = [];
    if (s.on !== true && !(draft && s.any)) {
      const how = shown ? `: ${[t.modes[shown.mode], shown.temperature && t.degrees(shown.temperature)].filter(Boolean).join(" ")}` : "";
      bigs.push(this.button("on", `${many ? t.turnAllOn : t.turnOn}${how}`, () => (can ? this.turnOn(item, can) : this.command(item, { on: true })), { disabled, busy }));
      bigs[0].className = "go";
    }
    if (s.any) bigs.push(this.button("off", many ? t.turnAllOff : t.turnOff, () => this.command(item, { on: false }), { disabled, busy }));
    const send = this.button("send", many ? t.sendAll : t.send, () => this.sendDraft(item), { main: true, disabled, busy });
    send.classList.add("send");
    return [...(ac ? this.stats(item, s, shown) : []), ...(ac && many ? this.season("in-") : []), el("div", { className: "bigs" }, ...bigs), ...(can ? this.acSettings(can, shown) : []), ...(draft && s.any ? [send] : [])];
  }

  // The room now and what the AC is set to; of a group, each AC
  stats(item, s, shown) {
    const t = this.t;
    if (item.members) {
      return [el("div", { className: "two" }, ...item.members.map((id) => this.find(id)).filter(Boolean).map((i) => {
        const now = this.stateOf(i), f = now.gone ? undefined : this.feedback(i), b = this.button(`in-open-${i.id}`, "", () => this.open(i.id));
        b.className = "stat";
        b.append(el("span", { className: "name", textContent: this.shortOf(i.id) }), el("b", { textContent: this.roomNow(i)?.text || "—" }), this.stateLine(f ? f.text : now.set, f?.tone));
        return this.marked(b, i, now, "in-", f);
      }))];
    }
    const room = this.roomNow(item), { state, attributes } = this.read(item.id), set = s.any ? { mode: MODE[state], temperature: !["fan_only", "dry"].includes(state) && attributes.temperature } : shown;
    const stat = (label, value) => el("div", { className: "stat" }, el("span", { textContent: label }), el("b", { textContent: value }));
    return [el("div", { className: "two" }, ...(room ? [stat(t.nowInRoom(room.clock), room.text)] : []), ...(set ? [stat(s.any ? t.setTo : t.startsAt, set.temperature ? t.degrees(set.temperature) : t.modes[set.mode])] : []))];
  }

  // What the sheet shows as chosen: not sent yet, on its way, what the AC does now, or what it turns on with. Of a group: its first AC that is on
  chosen(item, can) {
    const { draft } = this.sheet, sent = this.pending.get(item.id)?.settings;
    if (draft || sent) return draft || sent;
    const on = idsOf(item).map((id) => this.read(id)).find((s) => MODE[s.state]), own = idsOf(item).map((id) => this.ownSettings(this.find(id))).find(Boolean);
    return this.fitted(on ? { mode: MODE[on.state], temperature: on.attributes.temperature, fan: on.attributes.fan_mode } : own || { mode: this._hass.states[this.home.season]?.state }, can);
  }

  acSettings(can, now) {
    const t = this.t, pick = (change) => () => { this.sheet.draft = this.fitted({ ...now, ...change }, can); this.draw(); };
    const { temperatures, fans } = can[now.mode], at = temperatures.indexOf(now.temperature);
    const part = (id, label, more, child) => {
      const box = el("div", { className: `part ${more}`.trim() }, el("span", { textContent: label }), child);
      box.setAttribute("role", "group");
      box.setAttribute("aria-label", label);
      box.dataset.row = id;
      return box;
    };
    const grid = (name, options, texts, chosen) => el("div", { className: "grid" }, ...options.map((o) => {
      const b = this.button(`${name}-${o}`, texts[o], pick({ [name]: o }));
      b.setAttribute("aria-pressed", chosen === o);
      return b;
    }));
    const step = (id, text, label, to) => {
      const b = this.button(id, text, pick({ temperature: temperatures[to] }), { disabled: !(to in temperatures) });
      b.setAttribute("aria-label", label);
      return b;
    };
    return [
      part("mode", t.mode, "", grid("mode", Object.keys(HA_MODE).filter((m) => can[m]), t.modes, now.mode)),
      ...(temperatures.length ? [part("temperature", t.temperature, "beside", el("div", { className: "step-by", dir: "ltr" }, step("colder", "−", t.colder, at - 1), el("span", { className: "degrees", textContent: t.degrees(now.temperature) }), step("warmer", "+", t.warmer, at + 1)))] : []),
      part("fan", t.speed, "", grid("fan", fans, t.fans, now.fan)),
    ];
  }

  // What is shown is what is sent. An AC that turns on with that by itself only turns on
  turnOn(item, can) {
    if (this.operation(item)) return undefined;
    const shown = this.chosen(item, can), same = (own) => own && JSON.stringify(this.fitted(own, can)) === JSON.stringify(shown);
    const plain = !this.sheet.draft && idsOf(item).every((id) => same(this.ownSettings(this.find(id))));
    this.sheet.draft = null;
    return plain ? this.command(item, { on: true }) : this.command(item, { on: true, settings: shown }, true);
  }

  sendDraft(item) {
    if (this.operation(item)) return undefined;
    const { draft } = this.sheet;
    this.sheet.draft = null;
    return this.command(item, { on: true, settings: draft }, true);
  }

  about(item) {
    if (!this.extras.has(item.id)) return [];
    const t = this.t, off = Date.parse(this._hass.states[this.extras.get(item.id).off]?.state), after = this._hass.states[item.entity]?.attributes.off_after_minutes;
    return [this.minutesLeft(item) && t.offAt(this.timeText(nowAt(this.zone, new Date(off)).minutes)), after && t.offAfter(after)]
      .filter(Boolean).map((text) => el("p", { className: "soft", textContent: text }));
  }

  // The lights of a group. Its ACs are above, each with its room
  members(item) {
    const inside = item.kind === "light_group" ? item.members.map((id) => this.find(id)).filter(Boolean) : [];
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
