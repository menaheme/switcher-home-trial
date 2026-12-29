// The setup page (switcher-home-trial-setup): six steps that can be done in any order, left and reopened at any time.
// Everything is a suggestion until someone confirms it. What is done is read from Home Assistant each time; only what can't
// be read there is remembered, by setup_page.py. Adding a room or a device later is done on the same page.

import { PRODUCT, SWITCHER, areaOf, nameOf } from "./discover.js";
import { GONE, HomeCard, STYLE, el, pick } from "./page.js";
import { sameName, suggestRoom } from "./rooms.js";
import { createGroup, hide, ownerOf, putInRoom, removeGroup, roomNamed, schedulesOf, setMembers, update } from "./setup-actions.js";

const STEPS = ["check", "devices", "names", "acs", "groups", "days"];
const KINDS = ["light", "ac", "boiler", "plug", "cover"];
const DAY_KINDS = ["regular", "shabbat_eve", "shabbat", "holiday_eve", "holiday"];   // as in day_kinds.py
const NEEDS = [2026, 12];          // Home Assistant's version
const AC_REST_MS = 60000;          // from off to on again
const YEAR_MS = 365 * 86400000;
const SEEN = `${PRODUCT}-setup-step`;
const VERSION = new URL(import.meta.url).pathname.split("/").at(-2);   // the integration's, which is in the path (__init__.py)
const PRODUCT_LINK = `/config/integrations/integration/${PRODUCT}`;

const TEXT = {
  he: {
    title: "הגדרת הבית", menu: "תפריט", steps: "שלבים", next: "הבא", back: "הקודם", loading: "טוען…", retry: "ניסיון נוסף", done: "בוצע",
    updated: "התוסף עודכן מאז שהדף נפתח.", refresh: "רענון הדף",
    short: { check: "בדיקה", devices: "מכשירים", names: "חדרים", acs: "מזגנים", groups: "קבוצות", days: "שבת וחג" },
    long: { check: "בדיקה לפני שמתחילים", devices: "המכשירים שנמצאו", names: "שמות וחדרים", acs: "בדיקת המזגנים", groups: "קבוצות", days: "שבתות וחגים" },
    lost: "אין חיבור ל-Home Assistant", failed: (why) => `לא הצליח: ${why}`, gone: "לא מחובר", noRoom: "ללא חדר",
    ok: "תקין", bad: "צריך טיפול", unknown: "לא ניתן לבדוק", wait: "בודק…",
    checks: {
      version: ["Home Assistant מעודכן", "צריך גרסה 2026.12 או חדשה יותר.", "לעדכונים"],
      devices: ["נמצאו מכשירי Switcher", "הוסיפו את Switcher במסך השילובים. המחשב של Home Assistant צריך להיות באותה רשת כמו המכשירים.", "לשילובים"],
      loaded: ["התוסף פועל", "התוסף לא נטען. פתחו אותו כדי לראות למה.", "לתוסף"],
      scheduler: ["רכיב התזמונים מותקן", "התקינו את Scheduler מהחנות (HACS) והוסיפו אותו במסך השילובים.", "לחנות"],
      place: ["המיקום ואזור הזמן מוגדרים", "לפיהם נקבעים השעון וזמני השבת.", "להגדרות"],
      backup: ["יש גיבוי אוטומטי", "הפעילו גיבוי יומי, ושמרו את מפתח הגיבוי מחוץ למחשב הזה.", "לגיבויים"],
    },
    needDevices: "אפשר להמשיך אחרי שיימצאו מכשירים.",
    kinds: { light: "מנורות", ac: "מזגנים", boiler: "דוד", plug: "שקעים", cover: "תריסים" },
    kind: { light: "מנורה", ac: "מזגן", boiler: "דוד", plug: "שקע", cover: "תריס" },
    lights: (n) => `${n} מנורות`, isNew: "חדש",
    missing: "חסר מכשיר? בדקו שהוא מופיע באפליקציה של Switcher, ושהוא באותה רשת כמו Home Assistant ולא ברשת אורחים. מכשיר שנמצא מופיע כאן מעצמו.",
    confirm: (n) => (n === 1 ? "זה המכשיר היחיד, לא חסר כלום" : `כל ${n} המכשירים כאן, לא חסר כלום`), confirmed: "אישרתם שכל המכשירים כאן.",
    namesHelp: "השינויים הם רק ב-Home Assistant. באפליקציה של Switcher שום דבר לא משתנה.",
    name: "שם", room: "חדר", none: "ללא חדר", other: "חדר אחר…", newRoom: "שם החדר החדש", isNewRoom: (n) => `${n} (חדש)`, suggested: "הצעה",
    save: (n) => (n === 1 ? "שמירת שינוי אחד" : `שמירת ${n} שינויים`), noChanges: "אין שינויים לשמירה", saving: "שומר…", saved: "נשמר",
    find: "איזו מנורה זו?", finding: "המנורה תשנה מצב ל-10 שניות ותחזור. זה יכול לקחת חצי דקה.", found: "המנורה שינתה מצב וחזרה.",
    linked: (n) => `גם ${n} שינתה מצב. האם זה מתג נוסף של אותה מנורה?`, linkedYes: "כן, להציג פעם אחת", no: "לא", yes: "כן",
    hidden: "מתגים נוספים, לא מוצגים", show: "להציג שוב",
    acHelp: "עמדו ליד המזגן. כל לחיצה שולחת לו פקודה, ואתם אומרים מה הוא עשה.", noAcs: "לא נמצאו מזגנים. אפשר להמשיך.",
    acOther: "טמפרטורות, מאוורר ומצב לכל מזגן: בהגדרות התוסף",
    unusable: { no_codes: "אין קודים לשלט של המזגן הזה, ולכן אי אפשר לשלוט בו.", no_off: "בקודים של השלט אין כיבוי, ולכן אי אפשר לשלוט במזגן הזה.",
      no_on: "בקודים של השלט אין הדלקה, ולכן אי אפשר לשלוט במזגן הזה." },
    notReady: "עוד לא מוכן. אם זה נשאר כך, בדקו שהמזגן מחובר.",
    wrongSeason: "המזגן לא יכול לפעול במצב הזה. החליפו למעלה בין קירור לחימום לזמן הבדיקה.",
    send: { on: (d) => `הדלקה${d}`, temperature: (d) => `שינוי ל-${d}°`, off: () => "כיבוי" }, again: "שליחה חוזרת", sending: "שולח…",
    ask: { on: "המזגן נדלק?", temperature: "הטמפרטורה השתנתה?", off: "המזגן כבה?" },
    result: { on: ["נדלק", "לא נדלק"], temperature: ["שינה טמפרטורה", "לא שינה טמפרטורה"], off: ["כבה", "לא כבה"] },
    rest: "מנוחה של דקה לפני הדלקה חוזרת…", acOk: "המזגן עובד", acBad: "המזגן לא עשה את מה שנשלח אליו. בדקו שיש קו ראייה בין ה-Switcher למזגן, ושהשלט שנבחר באפליקציה מתאים.",
    recheck: "בדיקה מחדש", modes: { cool: "קירור", heat: "חימום", dry: "ייבוש", fan: "מאוורר", auto: "אוטומטי" },
    groupHelp: "קבוצה מדליקה ומכבה כמה מכשירים יחד. תזמון של קבוצה מפעיל את מה שנמצא בה באותו זמן.", roomLights: (r) => `אורות ${r}`, allAcs: "כל המזגנים", create: "יצירה", creating: "יוצר…", skip: "לא צריך",
    skipped: "הצעות שדחיתם", suggestAgain: "להציע שוב", existing: "הקבוצות בבית", suggestions: "הצעות", change: "שינוי לפני יצירה", unplaced: "הקבוצה נוצרה, אבל לא שויכה לחדר.",
    newGroup: "קבוצה חדשה", editGroup: "עריכת הקבוצה", edit: "עריכה", members: "מה יש בקבוצה", others: "אחרים", needed: "צריך שם, ולפחות מכשיר אחד.",
    groupKind: "סוג", oneKind: "בקבוצה יש רק מנורות, או רק מזגנים.", failedAcs: "מזגן שלא עבר את הבדיקה לא מופיע כאן.",
    saveGroup: "שמירה", cancel: "ביטול", remove: "מחיקת הקבוצה", removeAsk: "למחוק את הקבוצה? המכשירים עצמם נשארים.", removeYes: "כן, למחוק", removing: "מוחק…",
    used: (n) => (n === 1 ? "תזמון אחד מפעיל את הקבוצה הזו, והוא לא יפעיל כלום אחרי המחיקה." : `${n} תזמונים מפעילים את הקבוצה הזו, והם לא יפעילו כלום אחרי המחיקה.`),
    usedUnknown: "לא ניתן לבדוק אם יש תזמונים שמפעילים אותה.",
    misfits: "קבוצות שלא תואמות את החדר", add: (names) => `להוסיף: ${names}`, takeOut: (names) => `להוציא: ${names}`,
    fit: (n) => (n === 1 ? "עדכון הקבוצה" : `עדכון ${n} קבוצות`), moved: "יש קבוצות שלא תואמות את החדרים.", toGroups: "לקבוצות", emptied: "אף אחת מהמנורות בקבוצה לא נמצאת בחדר הזה.",
    dayKinds: { auto: "לפי היומן", regular: "יום רגיל", shabbat_eve: "ערב שבת", shabbat: "שבת", holiday_eve: "ערב חג", holiday: "חג" },
    daysHelp: "הבית יודע מתי שבת, חג וערב חג. כל יום נמשך מחצות עד חצות, ולא לפי זמני הכניסה והיציאה.", today: "היום", tomorrow: "מחר",
    todayIs: "מה היום הזה", todayHelp: "ליום שהיומן לא מכיר, או לניסיון. הבחירה תקפה עד חצות. אחרי ערב שבת או ערב חג שבחרתם, מחר יהיה שבת או חג.",
    holidays: "החגים בשנה הקרובה", noHolidays: "אין חגים ביומן.", calendar: "ליומן",
    calendarHelp: "אפשר להוסיף, לשנות או למחוק ימים ביומן \"חגים\". כל אירוע ביומן הזה הופך את הימים שלו לחג. אירוע חוזר לא נתמך: מוסיפים כל יום בנפרד.",
    daysMissing: "עוד לא מוכן. אם זה נשאר כך, פתחו את התוסף ובדקו שהישויות של \"שבת וחגים\" פעילות.", toProduct: "לתוסף",
    finished: "ההגדרה הושלמה. חזרו לכאן כדי להוסיף מכשיר או חדר.", left: (steps) => `עוד לא הושלם: ${steps}`,
  },
  en: {
    title: "Home setup", menu: "Menu", steps: "Steps", next: "Next", back: "Back", loading: "Loading…", retry: "Try again", done: "done",
    updated: "The integration was updated since this page was opened.", refresh: "Refresh",
    short: { check: "Check", devices: "Devices", names: "Rooms", acs: "ACs", groups: "Groups", days: "Shabbat" },
    long: { check: "Before you start", devices: "Devices found", names: "Names and rooms", acs: "Check the ACs", groups: "Groups", days: "Shabbat and holidays" },
    lost: "No connection to Home Assistant", failed: (why) => `That didn't work: ${why}`, gone: "Not connected", noRoom: "No room",
    ok: "OK", bad: "Needs attention", unknown: "Couldn't be checked", wait: "Checking…",
    checks: {
      version: ["Home Assistant is up to date", "Version 2026.12 or newer is needed.", "Updates"],
      devices: ["Switcher devices were found", "Add Switcher under Integrations. The computer that runs Home Assistant must be on the same network as the devices.", "Integrations"],
      loaded: ["The integration is running", "It didn't load. Open it to see why.", "Open it"],
      scheduler: ["The Scheduler is installed", "Install Scheduler from the store (HACS), and add it under Integrations.", "Store"],
      place: ["Location and time zone are set", "The clock and the times of Shabbat depend on them.", "Settings"],
      backup: ["Backups are automatic", "Turn on a daily backup, and keep its key somewhere else than on this computer.", "Backups"],
    },
    needDevices: "You can go on once devices are found.",
    kinds: { light: "Lights", ac: "ACs", boiler: "Boiler", plug: "Plugs", cover: "Shutters" },
    kind: { light: "Light", ac: "AC", boiler: "Boiler", plug: "Plug", cover: "Shutter" },
    lights: (n) => `${n} lights`, isNew: "New",
    missing: "Is a device missing? Check that the Switcher app shows it, and that it is on the same network as Home Assistant, not a guest network. A device that is found appears here by itself.",
    confirm: (n) => (n === 1 ? "This is the only device, nothing is missing" : `All ${n} devices are here, nothing is missing`), confirmed: "You confirmed that all devices are here.",
    namesHelp: "This changes names only in Home Assistant. Nothing changes in the Switcher app.",
    name: "Name", room: "Room", none: "No room", other: "Another room…", newRoom: "Name of the new room", isNewRoom: (n) => `${n} (new)`, suggested: "suggested",
    save: (n) => (n === 1 ? "Save 1 change" : `Save ${n} changes`), noChanges: "Nothing to save", saving: "Saving…", saved: "Saved",
    find: "Which lamp is this?", finding: "The lamp switches for 10 seconds, and then back. This can take half a minute.", found: "The lamp switched, and switched back.",
    linked: (n) => `${n} switched too. Is it another wall switch of the same lamp?`, linkedYes: "Yes, show the lamp once", no: "No", yes: "Yes",
    hidden: "Extra wall switches, not shown", show: "Show again",
    acHelp: "Stand near the AC. Each tap sends it a command, and you say what it did.", noAcs: "No ACs were found. You can go on.",
    acOther: "Temperatures, fan and mode of each AC: in the integration's options",
    unusable: { no_codes: "There are no codes for this AC's remote, so it can't be controlled.", no_off: "The remote's codes have no off, so this AC can't be controlled.",
      no_on: "The remote's codes have no on, so this AC can't be controlled." },
    notReady: "Not ready yet. If it stays like this, check that the AC's Switcher is connected.",
    wrongSeason: "This AC can't do that. Change between cooling and heating above for the check.",
    send: { on: (d) => `Turn on${d}`, temperature: (d) => `Change to ${d}°`, off: () => "Turn off" }, again: "Send again", sending: "Sending…",
    ask: { on: "Did the AC turn on?", temperature: "Did the temperature change?", off: "Did the AC turn off?" },
    result: { on: ["Turned on", "Didn't turn on"], temperature: ["Changed temperature", "Didn't change temperature"], off: ["Turned off", "Didn't turn off"] },
    rest: "One minute of rest before it goes on again…", acOk: "This AC works", acBad: "The AC didn't do what was sent. Check that its Switcher can see it, and that the right remote is chosen in the Switcher app.",
    recheck: "Check again", modes: { cool: "cooling", heat: "heating", dry: "drying", fan: "fan", auto: "automatic" },
    groupHelp: "A group turns several devices on and off together. Its schedules switch whatever is in it at the time.", roomLights: (r) => `${r} lights`, allAcs: "All ACs", create: "Create", creating: "Creating…", skip: "Not needed",
    skipped: "Suggestions you declined", suggestAgain: "Suggest again", existing: "This home's groups", suggestions: "Suggestions", change: "Change first", unplaced: "The group was created, but not put in the room.",
    newGroup: "New group", editGroup: "Edit the group", edit: "Edit", members: "What's in the group", others: "Others", needed: "It needs a name and at least one device.",
    groupKind: "Kind", oneKind: "A group holds only lights, or only ACs.", failedAcs: "An AC that didn't pass its check isn't listed here.",
    saveGroup: "Save", cancel: "Cancel", remove: "Remove the group", removeAsk: "Remove this group? The devices themselves stay.", removeYes: "Yes, remove it", removing: "Removing…",
    used: (n) => (n === 1 ? "1 schedule switches this group, and will switch nothing once it's removed." : `${n} schedules switch this group, and will switch nothing once it's removed.`),
    usedUnknown: "Couldn't check whether schedules switch it.",
    misfits: "Groups that don't match their room", add: (names) => `Add: ${names}`, takeOut: (names) => `Take out: ${names}`,
    fit: (n) => (n === 1 ? "Update the group" : `Update ${n} groups`), moved: "Some groups don't match the rooms.", toGroups: "To the groups", emptied: "None of this group's lights are in this room.",
    dayKinds: { auto: "By the calendar", regular: "Regular day", shabbat_eve: "Shabbat eve", shabbat: "Shabbat", holiday_eve: "Holiday eve", holiday: "Holiday" },
    daysHelp: "The home knows when it is Shabbat, a holiday, or the eve of one. A day runs from midnight to midnight, not by candle-lighting times.", today: "Today", tomorrow: "Tomorrow",
    todayIs: "What today is", todayHelp: "For a day the calendar doesn't know, or to try something. It lasts until midnight. After an eve that you chose, tomorrow is its Shabbat or holiday.",
    holidays: "Holidays in the coming year", noHolidays: "There are no holidays in the calendar.", calendar: "Open the calendar",
    calendarHelp: "Days can be added, changed and removed in the calendar \"Holidays\". Every event in that calendar makes its days a holiday. Repeating events aren't supported: add each day by itself.",
    daysMissing: "Not ready yet. If it stays like this, open the integration and check that the entities of \"Shabbat and holidays\" are enabled.", toProduct: "Open it",
    finished: "Setup is finished. Come back here to add a device or a room.", left: (steps) => `Not finished yet: ${steps}`,
  },
};

const LOOK = `${STYLE}
  :host { min-height: 100%; padding: 0 12px calc(24px + env(safe-area-inset-bottom)); background: var(--primary-background-color); }
  .page { display: grid; gap: 16px; }
  header { display: flex; align-items: center; gap: 8px; min-height: 56px; }
  h1 { margin: 0; font-size: 20px; font-weight: 500; }
  h2.step { margin: 0; font-size: 18px; color: inherit; outline: none; }
  h3 { margin: 4px 4px 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  p { margin: 0; font-size: 14px; line-height: 1.5; }
  .soft { color: var(--secondary-text-color); font-size: 13px; }
  nav { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 4px; }
  button, input, select, a.link { font: inherit; font-size: 15px; min-height: 44px; border-radius: 10px; border: 1px solid var(--divider-color);
    color: var(--primary-text-color); background: var(--card-background-color); }
  button { padding: 0 14px; cursor: pointer; }
  button:disabled { opacity: .55; cursor: default; }
  button.main { color: var(--text-primary-color, #fff); background: var(--primary-color); border-color: var(--primary-color); }
  button.menu { min-width: 44px; padding: 0; border: 0; background: none; font-size: 20px; }
  a.link { display: inline-flex; align-items: center; padding: 0 14px; text-decoration: none; color: var(--primary-color); }
  input, select { width: 100%; min-width: 0; padding: 0 10px; background: var(--primary-background-color); font-size: 16px; }
  :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  nav button { display: grid; gap: 1px; place-content: center; justify-items: center; min-height: 52px; padding: 2px; font-size: 13px; }
  nav button[aria-current] { border-color: var(--primary-color); color: var(--primary-color); font-weight: 600; }
  nav .mark { height: 14px; font-size: 12px; line-height: 14px; }
  .row { display: grid; gap: 8px; padding: 12px 14px; }
  .row + .row { border-top: 1px solid var(--divider-color); }
  .line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .line .state { margin-inline-start: auto; }
  .badge { padding: 1px 8px; border-radius: 10px; font-size: 12px; color: var(--primary-color); border: 1px solid currentColor; }
  .fields { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; align-items: start; }
  label { display: grid; gap: 4px; min-width: 0; font-size: 13px; color: var(--secondary-text-color); }
  label + label { margin-top: 8px; }
  label.tick { display: flex; align-items: center; gap: 10px; min-height: 44px; margin: 0; font-size: 15px; color: inherit; cursor: pointer; }
  .tick input { flex: none; width: 22px; min-height: 22px; height: 22px; margin: 0; accent-color: var(--primary-color); }
  .bad { color: var(--error-color, #b42318); }
  .good { color: var(--success-color, #1b7a3d); }
  .save { position: sticky; bottom: 0; padding: 8px 0; background: var(--primary-background-color); }
  .save button, .wide { width: 100%; }
  .ends { display: flex; justify-content: space-between; gap: 8px; }
  .said { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }`;

const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const NEW = "new:", OTHER = "other", FIT = "fit:";
const same = (a, b) => a.length === b.length && a.every((x) => b.includes(x));

class SetupPage extends HomeCard {
  static style = LOOK;
  drafts = new Map();     // device or suggestion -> { name?, room?, other? }: typed or chosen, not saved yet
  working = new Set();    // what waits for an answer from Home Assistant
  sent = new Map();       // AC -> the step that was sent, until someone says what it did
  offAt = new Map();      // AC -> when it was turned off here
  form = null;            // the group that is being made or edited: { was?, kind, name, room, members, asking? }

  set hass(hass) {
    if (this._hass?.connected === false && hass.connected) this.depends = undefined;   // it may have been updated: ask again
    super.hass = hass;
  }

  set narrow(narrow) { this._narrow = narrow; if (this._hass) this.draw(); }

  connectedCallback() { if (this._hass) { this.askAll(); this.askHolidays(); } }   // it may have been left for Home Assistant's settings, or its calendar

  disconnectedCallback() { clearTimeout(this.timer); }

  get t() { return pick(TEXT, this._hass); }

  // --- what is known ---

  changed() {
    const { states, devices } = this._hass;
    this.items = [...this.home.whole, ...this.home.rooms.flatMap((r) => r.items)];
    this.acs = this.items.filter((i) => i.kind === "ac");
    const depends = JSON.stringify([Object.keys(devices).length, this.home.season && states[this.home.season].state, this.acs.map((ac) => {
      const s = states[ac.entity];
      return [ac.id, ac.entity, s && GONE.includes(s.state), s?.attributes?.on_mode, s?.attributes?.on_temperature, s?.attributes?.on_fan];
    })]);
    if (depends !== this.depends) {
      const first = this.depends === undefined;
      this.depends = depends;
      first ? this.askAll() : this.ask();
    }
    const day = this.dayEntities(), days = JSON.stringify([states[day.day_type]?.state, states[day.holidays]]);
    if (days !== this.days) {
      this.days = days;
      this.askHolidays();
    }
    this.draw();
  }

  askAll() {
    this.ask();
    this._hass.callWS({ type: "backup/config/info" }).then((r) => r.config.schedule.recurrence !== "never" || "bad", () => "unknown")
      .then((backup) => { this.backup = backup; this.draw(); });
  }

  // {translation key: entity ID} of what days.py's entities are here
  dayEntities() {
    return Object.fromEntries(Object.values(this._hass.entities).filter((e) => e.platform === PRODUCT && ["day_type", "today", "holidays"].includes(e.translation_key) && this._hass.states[e.entity_id])
      .map((e) => [e.translation_key, e.entity_id]));
  }

  async askHolidays() {
    const id = this.dayEntities().holidays, question = this.dayQuestion = (this.dayQuestion || 0) + 1;
    if (!id) return;
    const [start, end] = [0, YEAR_MS].map((ms) => new Date(Date.now() + ms).toISOString());
    let found = null, problem = null;
    try {
      found = await this._hass.callApi("GET", `calendars/${id}?start=${start}&end=${end}`);
    } catch (e) {
      problem = this.why(e);
    }
    if (question !== this.dayQuestion) return;
    if (found) this.holidays = found;
    problem ? this.problems.set("holidays", problem) : this.problems.delete("holidays");
    this.draw();
  }

  // Asks setup_page.py, or tells it something: both answer with all it knows. An answer to an older question is dropped.
  async ask(message = { type: `${PRODUCT}/setup/get` }) {
    const question = this.question = (this.question || 0) + 1;
    try {
      const known = await this._hass.callWS(message);
      if (question === this.question) this.known = known;
      this.problems.delete("known");
    } catch (e) {
      if (message.type.endsWith("/save")) throw e;
      if (question === this.question) this.problems.set("known", this.why(e));
    }
    this.draw();
  }

  save(what) { return this.ask({ type: `${PRODUCT}/setup/save`, ...what }); }

  why(e) { return this.t.failed(e?.message || e?.body?.message || e?.error || this.t.lost); }

  // Runs one thing at a time per key; what goes wrong is shown where the key is
  async run(key, work) {
    if (this.working.has(key)) return;
    this.working.add(key);
    this.problems.delete(key);
    this.draw();
    try {
      await work();
    } catch (e) {
      this.problems.set(key, this.why(e));
    }
    this.working.delete(key);
    this.draw();
  }

  // Home Assistant tells the page about a change a moment after it was made
  async until(seen) { for (let i = 0; i < 30 && !seen(); i++) await wait(100); }

  devices() {
    const found = new Map();
    for (const e of Object.values(this._hass.entities)) {
      const state = this._hass.states[e.entity_id];
      if (e.platform !== SWITCHER || !e.device_id || e.entity_category || !state) continue;
      const d = this._hass.devices[e.device_id];
      const device = found.get(e.device_id) || { id: e.device_id, name: d?.name_by_user || d?.name || e.entity_id, kinds: [], rooms: new Set(), gone: true };
      const domain = e.entity_id.split(".")[0];
      device.kinds.push({ climate: "ac", cover: "cover", light: "light", switch: /plug/i.test(d?.model || "") ? "plug" : "boiler" }[domain]);
      if (!e.hidden) device.rooms.add(this._hass.areas[areaOf(this._hass, e.entity_id)]?.name);
      device.gone &&= GONE.includes(state.state);
      found.set(e.device_id, device);
    }
    for (const { id, name, area } of this.withoutCodes()) found.set(id, { id, name, kinds: ["ac"], rooms: new Set([this._hass.areas[area]?.name]) });
    return [...found.values()].filter((d) => d.kinds.some(Boolean))
      .map((d) => ({ ...d, kind: ["ac", "boiler", "plug", "cover", "light"].find((k) => d.kinds.includes(k)), lights: d.kinds.filter((k) => k === "light").length }))
      .sort((a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  }

  // ACs that Home Assistant makes no entity for, because their remote has no codes
  withoutCodes() {
    return this.known.without_codes.map((id) => this._hass.devices[id]).filter(Boolean)
      .map((d) => ({ id: d.id, name: d.name_by_user || d.name, area: d.area_id }));
  }

  checks() {
    const { config = {} } = this._hass, components = config.components || [];
    const [year, month] = (config.version || "").split(".").map(Number);
    const placed = config.time_zone && config.time_zone !== "UTC" && config.country && (config.latitude || config.longitude);
    return [
      ["version", year > NEEDS[0] || (year === NEEDS[0] && month >= NEEDS[1]), "/config/updates"],
      ["devices", this.devices().length > 0, "/config/integrations/dashboard"],
      ["loaded", this.known.loaded, PRODUCT_LINK],
      ["scheduler", components.includes("scheduler"), components.includes("hacs") && "/hacs"],
      ["place", !!placed, "/config/general"],
      ["backup", this.backup ?? "wait", "/config/backup"],
    ].map(([id, ok, link]) => ({ id, link, state: ok === true ? "ok" : ok || "bad" }));
  }

  // --- what is done ---

  isDone(step) {
    if (step === "check") return this.checks().every((c) => c.state === "ok");
    if (step === "devices") {
      const all = this.devices();
      return all.length > 0 && all.every((d) => this.known.devices.includes(d.id));
    }
    if (step === "days") return DAY_KINDS.includes(this._hass.states[this.dayEntities().day_type]?.state);
    if (!this.items.length) return false;
    if (step === "names") return this.named().every((i) => ownerOf(this._hass, i.id).area) && !this.changes().length;
    if (step === "acs") return this.acs.every((ac) => this.acLook(ac).done);
    return !this.suggestions().some((s) => !s.skipped) && !this.misfits().length;
  }

  go(step) {
    this.step = step;
    try { localStorage.setItem(SEEN, step); } catch { /* it opens at the first step that isn't done */ }
    this.draw();
    this.shadowRoot.querySelector("h2.step").focus({ preventScroll: true });
    this.scrollIntoView({ block: "start" });
  }

  firstStep() {
    let seen = null;
    try { seen = localStorage.getItem(SEEN); } catch { /* not allowed here */ }
    return STEPS.includes(seen) ? seen : STEPS.find((s) => !this.isDone(s)) || STEPS.at(-1);
  }

  // --- names and rooms ---

  named() { return this.items.filter((i) => KINDS.includes(i.kind)); }

  draft(id, change) { this.drafts.set(id, { ...this.drafts.get(id), ...change }); }

  // The room as the page shows it: "" (none), a room's ID, "new:<name>", or "other" while its name is still empty
  roomOf(id, owner = ownerOf(this._hass, id)) {
    const draft = this.drafts.get(id) || {}, areas = Object.values(this._hass.areas);
    if (draft.room === OTHER) {
      const typed = draft.other?.trim();
      return { value: typed ? areas.find((a) => sameName(a.name, typed))?.area_id || NEW + typed : OTHER };
    }
    if (draft.room !== undefined) return { value: draft.room };
    if (owner.area && this._hass.areas[owner.area]) return { value: owner.area };
    const suggested = suggestRoom([owner.prefix, draft.name ?? owner.name].join(" "), areas);
    return suggested ? { value: suggested.id || NEW + suggested.new, suggested: true } : { value: "" };
  }

  changes() {
    return this.named().flatMap(({ id }) => {
      const owner = ownerOf(this._hass, id), typed = this.drafts.get(id)?.name?.trim(), room = this.roomOf(id, owner).value;
      const change = {};
      if (typed !== undefined && typed !== owner.name && (typed || owner.name !== owner.original)) change.name = typed || null;
      if (room !== OTHER && room !== (this._hass.areas[owner.area] ? owner.area : "")) change.room = room;
      return Object.keys(change).length ? [{ id, ...change }] : [];
    });
  }

  saveNames() {
    return this.run("names", async () => {
      const rooms = new Map(), saved = new Set();
      for (const { id, name, room } of this.changes()) {
        this.problems.delete(id);
        try {
          const change = name === undefined ? {} : { name };
          if (room !== undefined) {
            if (room.startsWith(NEW) && !rooms.has(room)) rooms.set(room, await roomNamed(this._hass, room.slice(NEW.length)));
            change.area = rooms.get(room) || room || null;
          }
          await update(this._hass, id, change);
          if (change.area) this.draft(id, { room: change.area });   // the same, now that it has an ID
          if (name === null) this.draft(id, { name: undefined });
          saved.add(id);
        } catch (e) {   // the others go on
          this.problems.set(id, this.why(e));
        }
      }
      await this.until(() => !this.changes().some((c) => saved.has(c.id)));
      saved.forEach((id) => this.drafts.delete(id));
      if (saved.size) this.say(this.t.saved);
    });
  }

  find(id) {
    this.flashed = null;
    return this.run("flash", async () => {
      this.flashing = id;
      this.draw();
      try {
        const { also } = await this._hass.callWS({ type: `${PRODUCT}/setup/flash`, entity_id: id });
        this.flashed = { id, also: also.filter((i) => this.items.some((x) => x.id === i)) };
        this.say(this.t.found);
      } catch (e) {
        this.problems.set(id, this.why(e));
      } finally {
        this.flashing = null;
      }
    });
  }

  // `other` is a second wall switch of the lamp that was just found, or isn't
  linked(other, yes) {
    const answered = () => { if (this.flashed) this.flashed = { ...this.flashed, also: this.flashed.also.filter((i) => i !== other) }; };
    if (!yes) { answered(); return this.draw(); }
    return this.run(`hide-${other}`, async () => { await hide(this._hass, other, true); answered(); });
  }

  // --- ACs ---

  acLook(ac) {
    const info = this.known.acs[ac.id] || {}, state = this._hass.states[ac.entity], checked = info.checked || {};
    if (info.unusable) return { problem: this.t.unusable[info.unusable] || info.unusable, done: true, usable: false };
    const steps = ["on", ...(info.other_temperature && checked.on ? ["temperature"] : []), "off"];
    const next = steps.find((s) => checked[s] === undefined), failed = Object.values(checked).includes(false);
    const look = { checked, steps, next, failed, done: !next, usable: !!ac.entity && !failed, other: info.other_temperature };
    if (!state || GONE.includes(state.state)) return { ...look, waiting: this.t.notReady };
    const { on_mode: mode, on_temperature: degrees } = state.attributes || {};
    if (mode === null && next === "on") return { ...look, waiting: this.t.wrongSeason };
    look.what = mode ? ` (${this.t.modes[mode] || mode}${degrees ? ` ${degrees}°` : ""})` : "";
    const off = Math.max(this.offAt.get(ac.id) || 0, state.state === "off" ? Date.parse(state.last_changed) || 0 : 0);
    look.rest = next === "on" && !this.sent.has(ac.id) ? Math.max(0, off + AC_REST_MS - Date.now()) : 0;
    return look;
  }

  sendTo(id, step) {
    const ac = this.acs.find((x) => x.id === id), { other } = this.acLook(ac);
    const [domain, action, more] = { on: ["switch", "turn_on"], temperature: [PRODUCT, "turn_on_with", { temperature: other }], off: ["switch", "turn_off"] }[step];
    return this.run(id, async () => {
      if (step === "off") this.offAt.set(id, Date.now());
      await this._hass.callService(domain, action, { entity_id: ac.entity, ...more });
      if (step === "off") this.offAt.set(id, Date.now());
      this.sent.set(id, step);
    });
  }

  answer(id, step, did) {
    return this.run(id, async () => {
      await this.save({ ac: { entity_id: id, checked: { ...this.known.acs[id]?.checked, [step]: did } } });
      this.sent.delete(id);
    });
  }

  recheck(id) {
    this.sent.delete(id);
    return this.run(id, () => this.save({ ac: { entity_id: id, checked: {} } }));
  }

  // --- groups ---

  suggestions() {
    const found = this.home.rooms.filter((r) => r.id && !r.items.some((i) => i.kind === "light_group")).map((r) => (
      { key: `lights:${r.id}`, kind: "light", room: r.id, name: this.t.roomLights(r.name), members: this.lightsIn(r.id) }));
    if (!this.items.some((i) => i.kind === "ac_group")) {
      found.push({ key: "acs", kind: "ac", room: "", name: this.t.allAcs, members: this.acs.filter((ac) => this.acLook(ac).usable).map((ac) => ac.id) });
    }
    return found.filter((s) => s.members.length > 1).map((s) => ({ ...s, skipped: this.known.skipped.includes(s.key) }));
  }

  groups() { return this.items.filter((i) => i.members); }

  lightsIn(room) { return this.items.filter((i) => i.kind === "light" && i.area === room).map((i) => i.id); }

  strays(members, room) { return members.filter((id) => this.items.some((i) => i.id === id && i.kind === "light" && i.area !== room)); }

  // A room's group whose lights aren't the room's: one was moved, or added. A group that someone chose the lights of isn't
  // meant to be the whole room, so it is declined from the start (`write`)
  misfits() {
    return this.home.rooms.filter((r) => r.id).flatMap((r) => {
      const groups = r.items.filter((i) => i.kind === "light_group" && !this.known.skipped.includes(FIT + i.id));
      const add = this.lightsIn(r.id).filter((id) => !groups.some((g) => g.members.includes(id)));
      return groups.map((group) => ({ group, add, out: this.strays(group.members, r.id) }));
    }).filter(({ group, add, out }) => (add.length || out.length) && group.members.length + add.length > out.length);
  }

  fit() {
    return this.run("fit", async () => {
      const hass = this._hass;   // as it is before the first change: saving a group shows its hidden lights for a moment
      for (const { group, add, out } of this.misfits()) await setMembers(hass, group, [...group.members.filter((id) => !out.includes(id)), ...add]);
      await this.until(() => !this.misfits().length);
      this.say(this.t.saved);
    });
  }

  create(key) {
    const s = this.suggestions().find((x) => x.key === key);
    return this.run(key, () => this.write(s));
  }

  async write({ was, kind, name, room, members }) {
    let id = was?.id, placed = true;
    if (!was) {
      id = await createGroup(this._hass, kind, name, members);
      if (room) placed = !!id && await putInRoom(this._hass, id, room).then(() => true, () => false);
    } else {
      const change = {};
      if (!same(was.members, members)) await setMembers(this._hass, was, members);
      if (name !== was.name) change.name = name;
      if (room !== this.roomOfGroup(was)) change.area = room || null;
      if (Object.keys(change).length) await update(this._hass, id, change);
    }
    if (!placed) this.problems.set("groups", this.t.unplaced);
    else await this.until(() => this.groups().some((g) => g.id === id && same(g.members, members) && this.roomOfGroup(g) === room));
    const partial = placed && kind === "light" && !!room && (this.strays(members, room).length > 0 || this.lightsIn(room).some((i) => !members.includes(i)));
    if (partial !== this.known.skipped.includes(FIT + id)) await this.decline(FIT + id, partial).catch(() => {});   // the group itself is saved
  }

  roomOfGroup({ area }) { return this._hass.areas[area] ? area : ""; }

  open(form) {
    this.form = form;
    this.problems.delete("form");
    this.draw();
    this.shadowRoot.querySelector("h2.step").focus({ preventScroll: true });
    this.scrollIntoView({ block: "start" });
  }

  close() {
    const id = this.form.was ? `edit-${this.form.was.id}` : "new-group";
    this.form = null;
    this.draw();
    this.shadowRoot.querySelector(`[data-id="${CSS.escape(id)}"]`)?.focus();
  }

  saveGroup() {
    return this.run("form", async () => {
      await this.write({ ...this.form, name: this.form.name.trim() });
      this.close();
      this.say(this.t.saved);
    });
  }

  askRemove() {
    const form = this.form;
    return this.run("form", async () => { form.asking = { schedules: await schedulesOf(this._hass, form.was.id).catch(() => null) }; });
  }

  removeIt() {
    const { was } = this.form;
    return this.run("form", async () => {
      await removeGroup(this._hass, was);
      await this.until(() => !this.groups().some((g) => g.id === was.id));
      if (this.known.skipped.includes(FIT + was.id)) await this.decline(FIT + was.id, false).catch(() => {});
      this.close();
      this.say(this.t.saved);
    });
  }

  decline(key, yes) {
    const others = this.known.skipped.filter((k) => k !== key);
    return this.save({ skipped: yes ? [...others, key] : others });
  }

  skip(key, yes) {
    return this.run(key, () => this.decline(key, yes));
  }

  // --- drawing ---

  say(text) { this.shadowRoot.querySelector(".said").textContent = text; }

  // Built whole each time, and put on the page only when it differs: Home Assistant sends a new state every few seconds,
  // and a page that didn't change keeps its taps and its keyboard
  draw() {
    const page = this.build(), html = page.outerHTML;
    if (html === this.shown) return;
    this.shown = html;
    const root = this.root;
    if (!this.shadowRoot.querySelector(".said")) {
      const said = el("div", { className: "said" });
      said.setAttribute("role", "status");
      root.after(said);
    }
    const old = this.shadowRoot.activeElement, row = old?.closest("[data-row]")?.dataset.row, caret = old?.selectionStart;
    root.replaceChildren(page);
    if (!old) return;
    const by = (name, value) => value && page.querySelector(`[data-${name}="${CSS.escape(value)}"]`);
    const same = by("id", old.dataset.id);
    const next = same && !same.disabled ? same : by("row", row)?.querySelector("button:enabled") || page.querySelector("h2.step");
    next?.focus({ preventScroll: true });
    if (next === same && typeof caret === "number") same.setSelectionRange(old.selectionStart, old.selectionEnd);
  }

  // While someone types: everything that follows from it, but not the field itself
  typed() {
    const page = this.build(), active = this.shadowRoot.activeElement;
    this.shown = page.outerHTML;
    for (const part of page.querySelectorAll("[data-part]")) {
      const old = this.root.querySelector(`[data-part="${CSS.escape(part.dataset.part)}"]`);
      if (old && !old.contains(active) && old.outerHTML !== part.outerHTML) old.replaceWith(part);
    }
  }

  button(id, text, onClick, { main, disabled = false, busy } = {}) {
    const b = el("button", { type: "button", textContent: text, disabled, className: main ? "main" : "" });
    b.dataset.id = id;
    if (busy) b.setAttribute("aria-busy", "true");   // not disabled: that would lose the keyboard focus
    b.addEventListener("click", onClick);
    return b;
  }

  // `value` is what is saved and `draft` what was typed: only the first is in the HTML, so typing doesn't redraw the page
  input(id, value, draft, onInput, more = {}) {
    const i = el("input", { type: "text", defaultValue: value, value: draft ?? value, autocomplete: "off", maxLength: 60, ...more });
    i.dataset.id = id;
    i.addEventListener("input", () => { onInput(i.value); this.typed(); });
    return i;
  }

  problem(key) { return this.alert(this.problems.get(key)); }

  alert(text) {
    if (!text) return [];
    const p = el("p", { textContent: text });
    p.setAttribute("role", "alert");
    return [p];
  }

  link(href, text) { return el("a", { className: "link", href, textContent: text }); }

  row(id, ...children) {
    const row = el("div", { className: "row" }, ...children);
    row.dataset.row = id;
    return row;
  }

  section(title, rows) { return el("section", {}, ...(title ? [el("h3", { textContent: title })] : []), el("div", { className: "list" }, ...rows)); }

  build() {
    const t = this.t, page = el("div", { className: "page" }), header = el("header", {});
    if (this._narrow) {
      const menu = this.button("menu", "☰", () => this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })));
      menu.className = "menu";
      menu.setAttribute("aria-label", t.menu);
      header.append(menu);
    }
    header.append(el("h1", { textContent: t.title }));
    page.append(header);
    if (!this.known || (!this.step && this.backup === undefined)) {
      const problem = this.problem("known");
      page.append(...(problem.length ? [...problem, this.button("retry", t.retry, () => this.askAll())] : [el("p", { textContent: t.loading })]));
      return page;
    }
    if (this.known.version !== VERSION) {
      page.append(el("div", { className: "line" }, ...this.alert(t.updated), this.button("refresh", t.refresh, () => location.reload(), { main: true })));
    }
    this.step ||= this.firstStep();
    const at = STEPS.indexOf(this.step), blocked = this.step === "check" && !this.devices().length;
    const nav = el("nav", {}, ...STEPS.map((step) => {
      const done = this.isDone(step), b = this.button(`step-${step}`, "", () => this.go(step));
      b.append(el("span", { className: "mark", textContent: done ? "✓" : "" }), el("span", { textContent: t.short[step] }));
      b.setAttribute("aria-label", done ? `${t.long[step]}, ${t.done}` : t.long[step]);
      if (step === this.step) b.setAttribute("aria-current", "step");
      b.dataset.part = `step-${step}`;
      return b;
    }));
    nav.setAttribute("aria-label", t.steps);
    page.append(nav, el("h2", { className: "step", tabIndex: -1, textContent: t.long[this.step] }), ...this.problem("known"), ...this[`${this.step}Step`]());
    if (blocked) page.append(el("p", { className: "soft", textContent: t.needDevices }));
    page.append(el("div", { className: "ends" },
      at ? this.button("back", t.back, () => this.go(STEPS[at - 1])) : el("span"),
      ...(at < STEPS.length - 1 ? [this.button("next", t.next, () => this.go(STEPS[at + 1]), { disabled: blocked, main: this.isDone(this.step) })] : [])));
    return page;
  }

  checkStep() {
    const t = this.t;
    return [this.section(null, this.checks().map(({ id, state, link }) => {
      const [title, help, to] = t.checks[id];
      const mark = el("span", { className: `state ${{ ok: "good", bad: "bad" }[state] || ""}`, textContent: `${{ ok: "✓ ", bad: "✗ " }[state] || ""}${t[state]}` });
      const row = this.row(id, el("div", { className: "line" }, el("span", { className: "name", textContent: title }), mark));
      row.dataset.state = state;
      if (state === "bad" || state === "unknown") {
        row.append(el("p", { className: "soft", textContent: help }));
        if (link) row.append(el("div", {}, this.link(link, to)));
      }
      return row;
    }))];
  }

  devicesStep() {
    const t = this.t, all = this.devices(), known = this.known.devices;
    const row = (d) => {
      const rooms = [...d.rooms].filter(Boolean);
      const line = el("div", { className: "line" }, el("span", { className: "name", textContent: d.name }));
      if (known.length && !known.includes(d.id)) line.append(el("span", { className: "badge", textContent: t.isNew }));
      line.append(el("span", { className: "state", textContent: [d.lights > 1 && t.lights(d.lights), d.gone ? t.gone : rooms.join(", ") || t.noRoom].filter(Boolean).join(" · ") }));
      return this.row(d.id, line);
    };
    const parts = KINDS.map((kind) => [kind, all.filter((d) => d.kind === kind)]).filter(([, list]) => list.length)
      .map(([kind, list]) => this.section(`${t.kinds[kind]} (${list.length})`, list.map(row)));
    const missing = el("p", { className: "soft", textContent: t.missing });
    if (!all.length) return [missing];
    const confirm = this.button("confirm", t.confirm(all.length), () => this.run("devices", () => this.save({ devices: this.devices().map((d) => d.id) })),
      { main: true, busy: this.working.has("devices") });
    confirm.classList.add("wide");
    return [...parts, missing, ...this.problem("devices"), this.isDone("devices") ? el("p", { className: "good", textContent: `✓ ${t.confirmed}` }) : confirm];
  }

  namesStep() {
    const t = this.t, rooms = [...this.home.rooms].sort((a, b) => !!a.id - !!b.id);   // those without a room first
    const parts = rooms.map((r) => [r.name || t.noRoom, r.items.filter((i) => KINDS.includes(i.kind))]).filter(([, items]) => items.length)
      .map(([name, items]) => this.section(name, items.map((i) => this.nameRow(i))));
    const hidden = Object.values(this._hass.entities).filter((e) => e.hidden && e.platform === SWITCHER && e.entity_id.startsWith("light.") && this._hass.states[e.entity_id]);
    if (hidden.length) {
      parts.push(this.section(t.hidden, hidden.map(({ entity_id: id }) => this.row(id,
        el("div", { className: "line" }, el("span", { className: "name", textContent: nameOf(this._hass, id) }),
          this.button(`show-${id}`, t.show, () => this.run(`hide-${id}`, () => hide(this._hass, id, false)), { busy: this.working.has(`hide-${id}`) })),
        ...this.problem(`hide-${id}`)))));
    }
    const n = this.changes().length, saving = this.working.has("names");
    const save = el("div", { className: "save" }, this.button("save", saving ? t.saving : n ? t.save(n) : t.noChanges, () => this.saveNames(), { main: true, disabled: !n && !saving, busy: saving }));
    save.dataset.part = "save";
    if (this.misfits().length) parts.push(el("div", { className: "line" }, el("p", { textContent: t.moved }), this.button("to-groups", t.toGroups, () => this.go("groups"))));
    return [el("p", { className: "soft", textContent: t.namesHelp }), ...parts, ...this.problem("names"), save];
  }

  nameRow({ id, kind, name }) {
    const t = this.t, owner = ownerOf(this._hass, id), draft = this.drafts.get(id) || {}, gone = GONE.includes(this._hass.states[id].state);
    const label = el("label", {}, owner.prefix ? `${t.name}: ${owner.prefix} …` : t.name,
      this.input(`name-${id}`, owner.name, draft.name, (value) => this.draft(id, { name: value }), { placeholder: owner.original }));
    const row = this.row(id,
      el("div", { className: "line" }, el("span", { className: "name", textContent: name }), el("span", { className: "state", textContent: gone ? `${t.kind[kind]} · ${t.gone}` : t.kind[kind] })),
      el("div", { className: "fields" }, label, this.roomField(id, owner, draft)), ...this.problem(id));
    if (kind !== "light") return row;
    const running = this.flashing === id;
    row.append(el("div", {}, this.button(`find-${id}`, t.find, () => this.find(id), { disabled: gone || (!!this.flashing && !running), busy: running })));
    if (running) row.append(el("p", { className: "soft", textContent: t.finding }));
    if (this.flashed?.id === id) {
      row.append(el("p", { className: "good", textContent: `✓ ${t.found}` }));
      for (const other of this.flashed.also) {
        row.append(el("p", { textContent: t.linked(nameOf(this._hass, other)) }), ...this.problem(`hide-${other}`), el("div", { className: "line" },
          this.button(`linked-${other}`, t.linkedYes, () => this.linked(other, true), { main: true, busy: this.working.has(`hide-${other}`) }),
          this.button(`apart-${other}`, t.no, () => this.linked(other, false))));
      }
    }
    return row;
  }

  roomField(id, owner, draft) {
    const t = this.t, { value, suggested } = this.roomOf(id, owner), typing = draft.room === OTHER;
    const chosen = typing ? OTHER : value;
    // New rooms of other rows are offered here too, so a room for several devices is typed once
    const fresh = new Set(this.named().map((i) => this.roomOf(i.id).value).filter((v) => v.startsWith(NEW)));
    if (chosen.startsWith(NEW)) fresh.add(chosen);
    const options = [["", t.none], ...Object.values(this._hass.areas).map((a) => [a.area_id, a.name]),
      ...[...fresh].sort().map((v) => [v, t.isNewRoom(v.slice(NEW.length))]), [OTHER, t.other]];
    const select = el("select", {}, ...options.map(([v, text]) => el("option", { value: v, textContent: text, defaultSelected: v === chosen })));
    select.dataset.id = `room-${id}`;
    select.addEventListener("change", () => {
      this.draft(id, { room: select.value });
      this.draw();
      if (select.value === OTHER) this.shadowRoot.querySelector(`[data-id="${CSS.escape(`other-${id}`)}"]`).focus();
    });
    const field = el("div", {}, el("label", {}, suggested ? `${t.room} (${t.suggested})` : t.room, select));
    if (typing) field.append(el("label", {}, t.newRoom, this.input(`other-${id}`, "", draft.other, (text) => this.draft(id, { other: text }))));
    field.dataset.part = `room-${id}`;
    return field;
  }

  acsStep() {
    const t = this.t, season = this.seasonLook();
    const without = this.withoutCodes();
    if (!this.acs.length && !without.length) return [el("p", { textContent: t.noAcs })];
    clearTimeout(this.timer);
    const looks = this.acs.map((ac) => [ac, this.acLook(ac)]), rest = Math.min(...looks.map(([, l]) => l.rest || Infinity));
    if (rest < Infinity) this.timer = setTimeout(() => this.draw(), rest + 50);
    return [el("p", { className: "soft", textContent: t.acHelp }), ...(season ? [this.seasonRow(season)] : []),
      this.section(null, [...looks.map(([ac, look]) => this.acRow(ac, look)), ...without.map((ac) => this.acRow(ac, { problem: t.unusable.no_codes }))]), el("div", {}, this.link(PRODUCT_LINK, t.acOther))];
  }

  acRow({ id, name, area }, look) {
    const t = this.t, room = this._hass.areas[area]?.name, busy = this.working.has(id);
    const row = this.row(id, el("div", { className: "line" }, el("span", { className: "name", textContent: name }), el("span", { className: "state", textContent: room || t.noRoom })));
    if (look.problem) {
      row.append(el("p", { className: "bad", textContent: look.problem }));
      return row;
    }
    const answers = look.steps.filter((s) => look.checked[s] !== undefined);
    if (answers.length) row.append(el("div", { className: "line" }, ...answers.map((s) => el("span", { className: look.checked[s] ? "good" : "bad",
      textContent: `${look.checked[s] ? "✓" : "✗"} ${t.result[s][look.checked[s] ? 0 : 1]}` }))));
    if (look.done) {
      row.append(el("p", { textContent: look.failed ? t.acBad : t.acOk }), el("div", {}, this.button(`again-${id}`, t.recheck, () => this.recheck(id), { busy })));
    } else if (look.waiting) {
      row.append(el("p", { textContent: look.waiting }));
    } else if (this.sent.get(id) === look.next) {
      const ask = (did) => this.button(`${did ? "yes" : "no"}-${id}`, did ? t.yes : t.no, () => this.answer(id, look.next, did), { main: did, busy });
      row.append(el("p", { textContent: t.ask[look.next] }), el("div", { className: "line" }, ask(true), ask(false),
        this.button(`resend-${id}`, t.again, () => this.sendTo(id, look.next), { busy })));
    } else {
      const text = t.send[look.next](look.next === "on" ? look.what : look.other);
      row.append(el("div", {}, this.button(`send-${id}`, busy ? t.sending : text, () => this.sendTo(id, look.next), { main: true, disabled: look.rest > 0, busy })));
      if (look.rest) row.append(el("p", { className: "soft", textContent: t.rest }));
    }
    row.append(...this.problem(id));
    return row;
  }

  groupsStep() {
    if (this.form) return this.groupForm();
    const t = this.t, all = this.suggestions(), open = all.filter((s) => !s.skipped), skipped = all.filter((s) => s.skipped);
    const names = (ids) => ids.map((id) => nameOf(this._hass, id)).join(", ");
    const soft = (text) => el("p", { className: "soft", textContent: text });
    const title = (name, ...more) => el("div", { className: "line" }, el("span", { className: "name", textContent: name }), ...more);
    const parts = [soft(t.groupHelp), ...this.problem("groups")];
    if (this.items.some((i) => ["light", "ac"].includes(i.kind))) {
      const add = this.button("new-group", `+ ${t.newGroup}`, () => this.open({
        kind: this.items.some((i) => i.kind === "light") ? "light" : "ac", name: "", room: "", members: [] }));
      add.classList.add("wide");
      parts.push(add);
    }
    const misfits = this.misfits(), fitting = this.working.has("fit");
    if (misfits.length) {
      parts.push(this.section(t.misfits, [...misfits.map(({ group: g, add, out }) => this.row(FIT + g.id,
        title(g.name, this.button(`skip-${FIT}${g.id}`, t.skip, () => this.skip(FIT + g.id, true))),
        ...(add.length ? [soft(t.add(names(add)))] : []), ...(out.length ? [soft(t.takeOut(names(out)))] : []), ...this.problem(FIT + g.id))),
      this.row("fit", ...this.problem("fit"), el("div", {}, this.button("fit", fitting ? t.saving : t.fit(misfits.length), () => this.fit(), { main: true, busy: fitting })))]));
    }
    if (open.length) {
      parts.push(this.section(t.suggestions, open.map((s) => this.row(s.key, title(s.name), soft(names(s.members)), ...this.problem(s.key), el("div", { className: "line" },
        this.button(`create-${s.key}`, this.working.has(s.key) ? t.creating : t.create, () => this.create(s.key), { main: true, busy: this.working.has(s.key) }),
        this.button(`change-${s.key}`, t.change, () => this.open({ ...s, members: [...s.members] })),
        this.button(`skip-${s.key}`, t.skip, () => this.skip(s.key, true)))))));
    }
    if (skipped.length) {
      parts.push(this.section(t.skipped, skipped.map((s) => this.row(s.key,
        title(s.name, this.button(`suggest-${s.key}`, t.suggestAgain, () => this.skip(s.key, false))), ...this.problem(s.key)))));
    }
    const groups = this.groups();
    if (groups.length) {
      parts.push(this.section(t.existing, groups.map((g) => {
        const room = this.roomOfGroup(g), row = this.row(g.id, title(g.name, this.button(`edit-${g.id}`, t.edit, () => this.edit(g))),
          soft([room && this._hass.areas[room].name, names(g.members)].filter(Boolean).join(" · ")));
        if (g.kind === "light_group" && room && this.strays(g.members, room).length === g.members.length) row.append(el("p", { textContent: t.emptied }));
        return row;
      })));
    }
    return parts;
  }

  edit(g) { this.open({ was: g, kind: g.kind === "ac_group" ? "ac" : "light", name: g.name, room: this.roomOfGroup(g), members: [...g.members] }); }

  choice(id, label, options, value, onChange) {
    const select = el("select", {}, ...options.map(([v, text]) => el("option", { value: v, textContent: text, defaultSelected: v === value })));
    select.dataset.id = id;
    select.addEventListener("change", () => { onChange(select.value); this.draw(); });
    return el("label", {}, label, select);
  }

  groupForm() {
    const t = this.t, form = this.form, busy = this.working.has("form"), soft = (text) => el("p", { className: "soft", textContent: text });
    if (form.asking) {
      const n = form.asking.schedules;
      return [this.section(form.was.name, [this.row("form", el("p", { textContent: t.removeAsk }),
        ...(n === 0 ? [] : [el("p", { className: "bad", textContent: n === null ? t.usedUnknown : t.used(n) })]), ...this.problem("form"),
        el("div", { className: "line" }, this.button("remove-yes", busy ? t.removing : t.removeYes, () => this.removeIt(), { busy }),
          this.button("remove-no", t.cancel, () => { form.asking = null; this.draw(); }, { disabled: busy })))])];
    }
    const both = ["light", "ac"].every((kind) => this.items.some((i) => i.kind === kind));
    const fields = this.row("form", el("label", {}, t.name, this.input("group-name", form.was?.name || "", form.name, (value) => { form.name = value; })));
    if (!form.was && both) {
      fields.append(this.choice("group-kind", t.groupKind, [["light", t.kinds.light], ["ac", t.kinds.ac]], form.kind, (kind) => Object.assign(form, { kind, members: [] })), soft(t.oneKind));
    }
    fields.append(this.choice("group-room", t.room, [["", t.none], ...Object.values(this._hass.areas).map((a) => [a.area_id, a.name])], form.room, (room) => { form.room = room; }));

    const offered = (i) => i.kind === form.kind && (i.kind === "light" || form.members.includes(i.id) || this.acLook(i).usable);
    const tick = (id) => {
      const box = el("input", { type: "checkbox", defaultChecked: form.members.includes(id) });
      box.dataset.id = `in-${id}`;
      box.addEventListener("change", () => {
        form.members = box.checked ? [...form.members, id] : form.members.filter((x) => x !== id);
        this.draw();
      });
      return el("label", { className: "tick" }, box, nameOf(this._hass, id));
    };
    const lists = this.home.rooms.map((r) => [r.id || "none", r.name || t.noRoom, r.items.filter(offered).map((i) => i.id)]);
    const listed = lists.flatMap(([, , ids]) => ids);
    // What is or was in the group and isn't on this page: another brand's light, or a hidden one
    lists.push(["others", t.others, [...new Set([...(form.was?.members || []), ...form.members])].filter((id) => !listed.includes(id))]);
    const members = lists.filter(([, , ids]) => ids.length).map(([id, name, ids]) => this.row(`in-${id}`, soft(name), el("div", {}, ...ids.map(tick))));

    const ready = form.name.trim() && form.members.length > 0;
    const save = el("div", { className: "save" }, ...this.problem("form"), ...(ready ? [] : [soft(t.needed)]), el("div", { className: "line" },
      this.button("group-save", busy ? t.saving : t.saveGroup, () => this.saveGroup(), { main: true, disabled: !ready && !busy, busy }),
      this.button("group-cancel", t.cancel, () => this.close(), { disabled: busy }),
      ...(form.was ? [this.button("group-remove", t.remove, () => this.askRemove(), { disabled: busy })] : [])));
    save.dataset.part = "group-save";
    return [this.section(form.was ? t.editGroup : t.newGroup, [fields]), this.section(t.members, members),
      ...(form.kind === "ac" && this.acs.some((ac) => !offered(ac)) ? [soft(t.failedAcs)] : []), save];
  }

  daysStep() {
    const t = this.t, ids = this.dayEntities(), { [ids.day_type]: day, [ids.today]: today } = this._hass.states;
    const soft = (text) => el("p", { className: "soft", textContent: text });
    const line = (name, state) => el("div", { className: "line" }, el("span", { className: "name", textContent: name }), el("span", { className: "state", textContent: state }));
    const parts = [soft(t.daysHelp)];
    if (!this.isDone("days") || !today || !ids.holidays) {
      parts.push(el("p", { textContent: t.daysMissing }), el("div", {}, this.link(PRODUCT_LINK, t.toProduct)));
    } else {
      const options = ["auto", ...DAY_KINDS].map((kind) => [kind, t.dayKinds[kind]]);
      parts.push(this.section(null, [this.row("today", line(t.today, t.dayKinds[day.state])), this.row("tomorrow", line(t.tomorrow, t.dayKinds[day.attributes.tomorrow])),
        this.row("choose-day", this.choice("choose-day", t.todayIs, options, today.state, (option) => this.run("today", () => (
          this._hass.callService("select", "select_option", { entity_id: ids.today, option })))), soft(t.todayHelp), ...this.problem("today"))]));
      const events = this.holidays?.map((e, n) => this.row(`holiday-${n}`, line(e.summary, this.daysOf(e)))) || [];
      if (this.problems.has("holidays")) events.push(this.row("holidays", ...this.problem("holidays"), el("div", {}, this.button("retry-holidays", t.retry, () => this.askHolidays()))));
      else if (!events.length) events.push(this.row("holidays", soft(this.holidays ? t.noHolidays : t.loading)));
      parts.push(this.section(t.holidays, events), soft(t.calendarHelp), el("div", {}, this.link("/calendar", t.calendar)));
    }
    const left = STEPS.filter((s) => !this.isDone(s));
    parts.push(left.length ? el("p", { textContent: t.left(left.map((s) => t.short[s]).join(", ")) }) : el("p", { className: "good", textContent: `✓ ${t.finished}` }));
    return parts;
  }

  // An event's days. Its end isn't in it any more
  daysOf({ start, end }) {
    const at = (when) => new Date(when.dateTime || `${when.date}T00:00:00`), first = at(start);
    return new Intl.DateTimeFormat(this._hass.language, { weekday: "short", day: "numeric", month: "long", year: "numeric" }).formatRange(first, new Date(Math.max(first, at(end) - 1)));
  }
}

// Home Assistant loads the new file into a page that was open during an update, and a name can be given only once
if (!customElements.get("switcher-home-trial-setup")) customElements.define("switcher-home-trial-setup", SetupPage);
