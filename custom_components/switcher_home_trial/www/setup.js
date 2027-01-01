// The setup page (switcher-home-trial-setup): ten steps that can be done in any order, left and reopened at any time.
// Everything is a suggestion until someone confirms it. What is done is read from Home Assistant each time; only what can't
// be read there is remembered, by setup_page.py. Adding a room or a device later is done on the same page.

import { PRODUCT, SWITCHER, areaOf, dayEntities, nameOf, shownName, shownRoom } from "./discover.js";
import { eventDays, holidaysAhead } from "./live.js";
import { inLanguage, learn, secondIsHebrew, secondOf, secondRoom, translate } from "./names.js";
import { GONE, PAGE_STYLE, Page, el } from "./page.js";
import { sameName, suggestRoom } from "./rooms.js";
import { listAll } from "./schedules.js";
import { SENSOR_KINDS, degreesText, nameOfSensor, shownNameOfSensor, suggestKind, thermometers } from "./sensors.js";
import { CARE_TEXT, withCare } from "./setup-care.js";
import { FIRST_TEXT, withFirst } from "./setup-first.js";
import { createGroup, hide, ownerOf, putInRoom, removeGroup, roomNamed, schedulesOf, setMembers, update } from "./setup-actions.js";
import { REMOTE_TEXT, withRemote } from "./setup-remote.js";
import { VOICE_TEXT, withVoice } from "./setup-voice.js";
import { entitiesOf } from "./timing-model.js";
import "./timings.js";   // the card with the list

const STEPS = ["check", "devices", "names", "acs", "groups", "days", "timings", "live", "care", "remote"];
const KINDS = ["light", "ac", "boiler", "plug", "cover"];
const DAY_KINDS = ["regular", "shabbat_eve", "shabbat", "holiday_eve", "holiday"];   // as in day_kinds.py
const NEEDS = [2026, 12];          // Home Assistant's version
const AC_REST_MS = 60000;          // from off to on again
const SEEN = `${PRODUCT}-setup-step`;
const PRODUCT_LINK = `/config/integrations/integration/${PRODUCT}`;

const TEXT = {
  he: {
    title: "הגדרת הבית", steps: "שלבים", next: "הבא", back: "הקודם", done: "בוצע",
    short: { check: "בדיקה", devices: "מכשירים", names: "חדרים", acs: "מזגנים", groups: "קבוצות", days: "שבת וחג", timings: "תזמונים", live: "מעבר", care: "התראות", remote: "מבחוץ" },
    long: { check: "בדיקה לפני שמתחילים", devices: "המכשירים שנמצאו", names: "שמות וחדרים", acs: "בדיקת המזגנים", groups: "קבוצות", days: "שבתות וחגים", timings: "תזמונים", live: "מעבר מהאפליקציה של Switcher", care: "הבית שומר על עצמו", remote: "גישה לבית מבחוץ" },
    ok: "תקין", bad: "צריך טיפול", unknown: "לא ניתן לבדוק", wait: "בודק…",
    checks: {
      version: ["Home Assistant מעודכן", "צריך גרסה 2026.12 או חדשה יותר.", "לעדכונים"],
      devices: ["נמצאו מכשירי Switcher", "הוסיפו את Switcher במסך השילובים. המחשב של Home Assistant צריך להיות באותה רשת כמו המכשירים.", "לשילובים"],
      loaded: ["התוסף פועל", "התוסף לא נטען. פתחו אותו כדי לראות למה.", "לתוסף"],
      scheduler: ["רכיב התזמונים מותקן", "התקינו את Scheduler מה-Marketplace והוסיפו אותו במסך השילובים.", "ל-Marketplace"],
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
    secondHelp: "כל טלפון מראה את השמות בשפה שלו. כשאין שם בשפה השנייה, מוצג תרגום אם המילים מוכרות.", secondName: (hebrew) => (hebrew ? "שם בעברית" : "שם באנגלית"),
    roomNames: "החדרים בשפה השנייה", notOther: (hebrew) => `השם השני צריך להיות ${hebrew ? "בעברית" : "באנגלית"}`,
    name: "שם", room: "חדר", none: "ללא חדר", other: "חדר אחר…", newRoom: "שם החדר החדש", isNewRoom: (n) => `${n} (חדש)`, suggested: "הצעה",
    save: (n) => (n === 1 ? "שמירת שינוי אחד" : `שמירת ${n} שינויים`), noChanges: "אין שינויים לשמירה",
    thermometers: "מדי טמפרטורה", thermometersHelp: "מד של חדר מוצג ליד שם החדר ובמזגן שבו. על מקרר מעל 8° או מקפיא מעל \u200e-12° נשלחת התראה.", measures: "מה הוא מודד",
    measured: { room: "את החדר", fridge: "מקרר", freezer: "מקפיא", none: "משהו אחר, לא להציג" }, saving: "שומר…", saved: "נשמר",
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
    recheck: "בדיקה מחדש",
    groupHelp: "קבוצה מדליקה ומכבה כמה מכשירים יחד. תזמון של קבוצה מפעיל את מה שנמצא בה באותו זמן.", roomLights: (r) => `אורות ${r}`, allAcs: "כל המזגנים", create: "יצירה", creating: "יוצר…", skip: "לא צריך",
    skipped: "הצעות שדחיתם", suggestAgain: "להציע שוב", existing: "הקבוצות בבית", suggestions: "הצעות", change: "שינוי לפני יצירה", unplaced: "הקבוצה נוצרה, אבל לא שויכה לחדר.",
    newGroup: "קבוצה חדשה", editGroup: "עריכת הקבוצה", edit: "עריכה", members: "מה יש בקבוצה", others: "אחרים", needed: "צריך שם, ולפחות מכשיר אחד.",
    groupKind: "סוג", oneKind: "בקבוצה יש רק מנורות, או רק מזגנים.", failedAcs: "מזגן שלא עבר את הבדיקה לא מופיע כאן.",
    saveGroup: "שמירה", cancel: "ביטול", remove: "מחיקת הקבוצה", removeAsk: "למחוק את הקבוצה? המכשירים עצמם נשארים.", removeYes: "כן, למחוק", removing: "מוחק…",
    used: (n) => (n === 1 ? "תזמון אחד מפעיל את הקבוצה הזו, והוא לא יפעיל כלום אחרי המחיקה." : `${n} תזמונים מפעילים את הקבוצה הזו, והם לא יפעילו כלום אחרי המחיקה.`),
    usedUnknown: "לא ניתן לבדוק אם יש תזמונים שמפעילים אותה.",
    misfits: "קבוצות שלא תואמות את החדר", add: (names) => `להוסיף: ${names}`, takeOut: (names) => `להוציא: ${names}`,
    fit: (n) => (n === 1 ? "עדכון הקבוצה" : `עדכון ${n} קבוצות`), moved: "יש קבוצות שלא תואמות את החדרים.", toGroups: "לקבוצות", emptied: "אף אחת מהמנורות בקבוצה לא נמצאת בחדר הזה.",
    daysHelp: "הבית יודע מתי שבת, חג וערב חג. כל יום נמשך מחצות עד חצות, ולא לפי זמני הכניסה והיציאה.",
    todayIs: "מה היום הזה", todayHelp: "ליום שהיומן לא מכיר, או לניסיון. הבחירה תקפה עד חצות. אחרי ערב שבת או ערב חג שבחרתם, מחר יהיה שבת או חג.",
    holidays: "החגים בשנה הקרובה", noHolidays: "אין חגים ביומן.", calendar: "ליומן",
    calendarHelp: "אפשר להוסיף, לשנות או למחוק ימים ביומן \"חגים\". כל אירוע ביומן הזה הופך את הימים שלו לחג. אירוע חוזר לא נתמך: מוסיפים כל יום בנפרד.",
    daysMissing: "עוד לא מוכן. אם זה נשאר כך, פתחו את התוסף ובדקו שהישויות של \"שבת וחגים\" פעילות.", toProduct: "לתוסף",
    timingsHelp: "פתחו את האפליקציה של Switcher, ועברו על התזמונים של כל מכשיר. כל תזמון שרוצים להשאיר מוסיפים לרשימה הזאת. היא נמצאת גם בדף \"תזמונים\" בתפריט.",
    timings: (n) => (n === 1 ? "תזמון אחד" : `${n} תזמונים`), noTimings: "אין תזמון",
    noneNeeded: "לא צריך תזמונים בבית הזה", noneChosen: "בחרתם שלא צריך תזמונים.", needScheduler: "קודם צריך להתקין את רכיב התזמונים.", toCheck: "לבדיקה",
    liveHelp: "כדי ששום מכשיר לא יופעל פעמיים: כבו באפליקציה של Switcher את התזמונים של כל מכשיר, ואז סמנו אותו כאן. מכשיר בלי תזמון כאן לא יופעל לבד. את ההגבלה של זמן הדוד באפליקציה השאירו פעילה.",
    liveAsk: "התזמונים שלהם באפליקציה כבויים", allLive: "כולם כבויים", offHere: (n) => (n === 1 ? "אחד כבוי" : `${n} כבויים`),
    stays: "אלה נשארים באפליקציה, כי אי אפשר לשלוט בהם מכאן:",
    ...CARE_TEXT.he,
    ...REMOTE_TEXT.he,
    ...VOICE_TEXT.he,
    ...FIRST_TEXT.he,
    finished: "ההגדרה הושלמה. חזרו לכאן כדי להוסיף מכשיר או חדר.", left: (steps) => `עוד לא הושלם: ${steps}`,
  },
  en: {
    title: "Home setup", steps: "Steps", next: "Next", back: "Back", done: "done",
    short: { check: "Check", devices: "Devices", names: "Rooms", acs: "ACs", groups: "Groups", days: "Shabbat", timings: "Timings", live: "Go live", care: "Alerts", remote: "Remote" },
    long: { check: "Before you start", devices: "Devices found", names: "Names and rooms", acs: "Check the ACs", groups: "Groups", days: "Shabbat and holidays", timings: "Timings", live: "Move over from the Switcher app", care: "Looking after the home", remote: "Reaching the home from outside" },
    ok: "OK", bad: "Needs attention", unknown: "Couldn't be checked", wait: "Checking…",
    checks: {
      version: ["Home Assistant is up to date", "Version 2026.12 or newer is needed.", "Updates"],
      devices: ["Switcher devices were found", "Add Switcher under Integrations. The computer that runs Home Assistant must be on the same network as the devices.", "Integrations"],
      loaded: ["The integration is running", "It didn't load. Open it to see why.", "Open it"],
      scheduler: ["The Scheduler is installed", "Install Scheduler from the Marketplace, and add it under Integrations.", "Marketplace"],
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
    secondHelp: "Each phone shows the names in its own language. Without a name in the other language, a translation is shown if the words are known.", secondName: (hebrew) => `Name in ${hebrew ? "Hebrew" : "English"}`,
    roomNames: "Rooms in the other language", notOther: (hebrew) => `the second name has to be in ${hebrew ? "Hebrew" : "English"}`,
    name: "Name", room: "Room", none: "No room", other: "Another room…", newRoom: "Name of the new room", isNewRoom: (n) => `${n} (new)`, suggested: "suggested",
    save: (n) => (n === 1 ? "Save 1 change" : `Save ${n} changes`), noChanges: "Nothing to save",
    thermometers: "Thermometers", thermometersHelp: "A room's is shown next to the room's name and on its AC. You are told about a fridge above 8° or a freezer above -12°.", measures: "What it measures",
    measured: { room: "The room", fridge: "A fridge", freezer: "A freezer", none: "Something else, don't show it" }, saving: "Saving…", saved: "Saved",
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
    recheck: "Check again",
    groupHelp: "A group turns several devices on and off together. Its schedules switch whatever is in it at the time.", roomLights: (r) => `${r} lights`, allAcs: "All ACs", create: "Create", creating: "Creating…", skip: "Not needed",
    skipped: "Suggestions you declined", suggestAgain: "Suggest again", existing: "This home's groups", suggestions: "Suggestions", change: "Change first", unplaced: "The group was created, but not put in the room.",
    newGroup: "New group", editGroup: "Edit the group", edit: "Edit", members: "What's in the group", others: "Others", needed: "It needs a name and at least one device.",
    groupKind: "Kind", oneKind: "A group holds only lights, or only ACs.", failedAcs: "An AC that didn't pass its check isn't listed here.",
    saveGroup: "Save", cancel: "Cancel", remove: "Remove the group", removeAsk: "Remove this group? The devices themselves stay.", removeYes: "Yes, remove it", removing: "Removing…",
    used: (n) => (n === 1 ? "1 schedule switches this group, and will switch nothing once it's removed." : `${n} schedules switch this group, and will switch nothing once it's removed.`),
    usedUnknown: "Couldn't check whether schedules switch it.",
    misfits: "Groups that don't match their room", add: (names) => `Add: ${names}`, takeOut: (names) => `Take out: ${names}`,
    fit: (n) => (n === 1 ? "Update the group" : `Update ${n} groups`), moved: "Some groups don't match the rooms.", toGroups: "To the groups", emptied: "None of this group's lights are in this room.",
    daysHelp: "The home knows when it is Shabbat, a holiday, or the eve of one. A day runs from midnight to midnight, not by candle-lighting times.",
    todayIs: "What today is", todayHelp: "For a day the calendar doesn't know, or to try something. It lasts until midnight. After an eve that you chose, tomorrow is its Shabbat or holiday.",
    holidays: "Holidays in the coming year", noHolidays: "There are no holidays in the calendar.", calendar: "Open the calendar",
    calendarHelp: "Days can be added, changed and removed in the calendar \"Holidays\". Every event in that calendar makes its days a holiday. Repeating events aren't supported: add each day by itself.",
    daysMissing: "Not ready yet. If it stays like this, open the integration and check that the entities of \"Shabbat and holidays\" are enabled.", toProduct: "Open it",
    timingsHelp: "Open the Switcher app, and go over each device's timings. Add every timing that you want to keep to this list. It is also on the \"Timings\" page, in the sidebar.",
    timings: (n) => (n === 1 ? "1 timing" : `${n} timings`), noTimings: "No timing",
    noneNeeded: "This home needs no timings", noneChosen: "You chose that no timings are needed.", needScheduler: "The Scheduler has to be installed first.", toCheck: "To the check",
    liveHelp: "So that nothing is switched twice: turn off each device's timings in the Switcher app, and then tick it here. A device without a timing here won't be switched by itself. Leave the app's limit on how long the boiler stays on.",
    liveAsk: "Their timings in the app are off", allLive: "All of them are off", offHere: (n) => `${n} off`,
    stays: "These stay in the app, because they can't be controlled from here:",
    ...CARE_TEXT.en,
    ...REMOTE_TEXT.en,
    ...VOICE_TEXT.en,
    ...FIRST_TEXT.en,
    finished: "Setup is finished. Come back here to add a device or a room.", left: (steps) => `Not finished yet: ${steps}`,
  },
};

const LOOK = `${PAGE_STYLE}
  nav { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; }
  @media (min-width: 600px) { nav { grid-template-columns: repeat(10, minmax(0, 1fr)); } }
  nav button { display: grid; gap: 1px; place-content: center; justify-items: center; min-height: 52px; padding: 2px; font-size: 13px; }
  nav button[aria-current] { border-color: var(--primary-color); color: var(--primary-color); font-weight: 600; }
  nav .mark { height: 14px; font-size: 12px; line-height: 14px; }`;

const NEW = "new:", OTHER = "other", FIT = "fit:";
const same = (a, b) => a.length === b.length && a.every((x) => b.includes(x));

class SetupPage extends withRemote(withCare(withFirst(withVoice(Page)))) {
  static style = LOOK;
  static text = TEXT;
  drafts = new Map();     // device or suggestion -> { name?, room?, other? }: typed or chosen, not saved yet
  sent = new Map();       // AC -> the step that was sent, until someone says what it did
  offAt = new Map();      // AC -> when it was turned off here
  ticked = null;          // the devices ticked in the last step, until that is saved
  form = null;            // the group that is being made or edited: { was?, kind, name, room, members, asking? }

  set hass(hass) {
    if (this._hass?.connected === false && hass.connected) this.depends = undefined;   // it may have been updated: ask again
    super.hass = hass;
    if (this.card) this.card.hass = hass;
  }

  connectedCallback() { if (this._hass) { this.askAll(); this.askHolidays(); } }   // it may have been left for Home Assistant's settings, or its calendar

  disconnectedCallback() { clearTimeout(this.timer); clearTimeout(this.remoteTimer); }

  // --- what is known ---

  reread() {
    super.reread();
    this.acs = this.items.filter((i) => i.kind === "ac");
    this.card?.reread();
  }

  changed() {
    const { states, devices } = this._hass;
    const depends = JSON.stringify([Object.keys(devices).length, this.home.season && states[this.home.season].state, this.acs.map((ac) => {
      const s = states[ac.entity];
      return [ac.id, ac.entity, s && GONE.includes(s.state), s?.attributes?.on_mode, s?.attributes?.on_temperature, s?.attributes?.on_fan];
    })]);
    if (depends !== this.depends) {
      const first = this.depends === undefined;
      this.depends = depends;
      first ? this.askAll() : this.ask();
    }
    const day = dayEntities(this._hass), days = JSON.stringify([states[day.day_type]?.state, states[day.holidays]]);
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
    this.askSchedules();
    this.askCare();
    this.askVoice();
    this.askFirst();
    this.askRemote();
  }

  // `schedules`: undefined until there is an answer, and null when they can't be read
  async askSchedules() {
    let found = null;
    if (this.hasScheduler) {
      try {
        found = (await listAll(this._hass)).filter((s) => s.schedule_id && s.timeslots?.length);
      } catch { /* the list in the timings step says why */ }
    }
    this.schedules = found;
    this.draw();
  }

  async askHolidays() {
    const id = dayEntities(this._hass).holidays, question = this.dayQuestion = (this.dayQuestion || 0) + 1;
    if (!id) return;
    let found = null, problem = null;
    try {
      found = await holidaysAhead(this._hass, id);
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
      if (question === this.question) {
        this.known = known;
        learn(known);
        this.reread();
      }
      this.problems.delete("known");
    } catch (e) {
      if (message.type.endsWith("/save")) throw e;
      if (question === this.question) this.problems.set("known", this.why(e));
    }
    this.draw();
  }

  save(what) { return this.ask({ type: `${PRODUCT}/setup/save`, ...what }); }

  devices() {
    const found = new Map();
    for (const e of Object.values(this._hass.entities)) {
      const state = this._hass.states[e.entity_id];
      if (e.platform !== SWITCHER || !e.device_id || e.entity_category || !state) continue;
      const d = this._hass.devices[e.device_id];
      const device = found.get(e.device_id) || { id: e.device_id, name: d?.name_by_user || d?.name || e.entity_id, kinds: [], ids: [], rooms: new Set(), gone: true };
      const domain = e.entity_id.split(".")[0];
      device.kinds.push({ climate: "ac", cover: "cover", light: "light", switch: /plug/i.test(d?.model || "") ? "plug" : "boiler" }[domain]);
      device.ids.push(e.entity_id);
      if (!e.hidden) device.rooms.add(this.nameOfRoom(areaOf(this._hass, e.entity_id)));
      device.gone &&= GONE.includes(state.state);
      found.set(e.device_id, device);
    }
    for (const { id, name, area } of this.withoutCodes()) found.set(id, { id, name, kinds: ["ac"], ids: [], rooms: new Set([this.nameOfRoom(area)]) });
    const second = ({ ids, kinds }) => {          // of what it switches, when that is one thing; not of its sensors and buttons
      const main = ids.filter((_id, n) => kinds[n]);
      return main.length === 1 && secondOf(main[0]);
    };
    return [...found.values()].filter((d) => d.kinds.some(Boolean))
      .map((d) => ({ ...d, name: inLanguage(this._hass, d.name, second(d)), kind: ["ac", "boiler", "plug", "cover", "light"].find((k) => d.kinds.includes(k)), lights: d.kinds.filter((k) => k === "light").length }))
      .sort((a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  }

  nameOfRoom(area) { return this._hass.areas[area] && shownRoom(this._hass, area); }

  // ACs that Home Assistant makes no entity for, because their remote has no codes
  withoutCodes() {
    return this.known.without_codes.map((id) => this._hass.devices[id]).filter(Boolean)
      .map((d) => ({ id: d.id, name: inLanguage(this._hass, d.name_by_user || d.name), area: d.area_id }));
  }

  get hasScheduler() { return !!this._hass.config?.components?.includes("scheduler"); }

  // Those that switch the device, by itself or in a group
  timingsOf(device) {
    const own = this.items.filter((i) => !i.members && this._hass.entities[i.id]?.device_id === device).map((i) => i.id);
    const switches = this.items.filter((i) => own.includes(i.id) || i.members?.some((id) => own.includes(id))).flatMap((i) => [i.id, i.entity]);
    return (this.schedules || []).filter((s) => entitiesOf(s).some((id) => switches.includes(id)));
  }

  // [those that can be controlled from here, those that can't]
  controlled() {
    const not = new Set([...this.known.without_codes, ...Object.keys(this.known.acs).filter((id) => this.known.acs[id].unusable).map((id) => this._hass.entities[id]?.device_id)]);
    const all = this.devices();
    return [all.filter((d) => !not.has(d.id)), all.filter((d) => not.has(d.id))];
  }

  checks() {
    const { config = {} } = this._hass, components = config.components || [];
    const [year, month] = (config.version || "").split(".").map(Number);
    const placed = config.time_zone && config.time_zone !== "UTC" && config.country && (config.latitude || config.longitude);
    return [
      ["version", year > NEEDS[0] || (year === NEEDS[0] && month >= NEEDS[1]), "/config/updates"],
      ["devices", this.devices().length > 0, "/config/integrations/dashboard"],
      ["loaded", this.known.loaded, PRODUCT_LINK],
      ["scheduler", this.hasScheduler, components.includes("marketplace") && "/marketplace"],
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
    if (step === "days") return DAY_KINDS.includes(this._hass.states[dayEntities(this._hass).day_type]?.state);
    if (step === "timings") return !!this.schedules?.length || this.known.skipped.includes("timings");
    if (step === "live") {
      const [ours] = this.controlled();
      return ours.length > 0 && ours.every((d) => this.live().includes(d.id));
    }
    if (step === "care") return this.careDone;
    if (step === "remote") return this.remoteDone;
    if (!this.items.length) return false;
    if (step === "names") return this.named().every((i) => ownerOf(this._hass, i.id).area) && !this.changes(this.named()).length;
    if (step === "acs") return this.acs.every((ac) => this.acLook(ac).done);
    return !this.suggestions().some((s) => !s.skipped) && !this.misfits().length;
  }

  go(step) {
    this.step = step;
    if (["timings", "live"].includes(step)) this.askSchedules();   // they are changed on another page
    if (step === "care") { this.askCare(); this.askVoice(); this.askFirst(); }
    if (step === "remote") this.askRemote();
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

  // Empty until it is known what was chosen for them
  thermometers() { return this.care?.sensors ? thermometers(this._hass).map((id) => ({ id })) : []; }

  measuresOf(id) {
    const chosen = this.drafts.get(id)?.measures || this.care.sensors[id];
    return chosen ? { value: chosen } : { value: suggestKind(this._hass, id), suggested: true };
  }

  draft(id, change) { this.drafts.set(id, { ...this.drafts.get(id), ...change }); }

  // The room as the page shows it: "" (none), a room's ID, "new:<name>", or "other" while its name is still empty
  roomOf(id, owner = ownerOf(this._hass, id)) {
    const draft = this.drafts.get(id) || {}, areas = Object.values(this._hass.areas);
    if (draft.room === OTHER) {
      const typed = draft.other?.trim();
      return { value: typed ? areas.find((a) => sameName(a.name, typed) || sameName(shownRoom(this._hass, a.area_id), typed))?.area_id || NEW + typed : OTHER };
    }
    if (draft.room !== undefined) return { value: draft.room };
    if (owner.area && this._hass.areas[owner.area]) return { value: owner.area };
    const suggested = suggestRoom([owner.prefix, draft.name ?? owner.name].join(" "), areas);
    return suggested ? { value: suggested.id || NEW + suggested.new, suggested: true } : { value: "" };
  }

  // A thermometer that isn't shown stays as it is
  changes(items = [...this.named(), ...this.thermometers()]) {
    return items.flatMap(({ id, kind }) => {
      const owner = ownerOf(this._hass, id), typed = this.drafts.get(id)?.name?.trim(), room = this.roomOf(id, owner).value;
      const change = {}, { value: measures, suggested } = kind ? {} : this.measuresOf(id);
      if (measures && measures !== this.care.sensors[id] && !(suggested && measures === "none")) change.measures = measures;
      if (measures === "none") return change.measures ? [{ id, ...change }] : [];
      if (typed !== undefined && typed !== owner.name && (typed || owner.name !== owner.original)) change.name = typed || null;
      if (room !== OTHER && room !== (this._hass.areas[owner.area] ? owner.area : "")) change.room = room;
      if (this.hasSecond(id, secondOf(id))) change.second = this.drafts.get(id).second.trim();
      return Object.keys(change).length ? [{ id, ...change }] : [];
    });
  }

  // Whether another second name was typed than the one that is saved. A room's draft is kept as `room:<its ID>`
  hasSecond(key, saved = "") {
    const typed = this.drafts.get(key)?.second?.trim();
    return typed !== undefined && typed !== saved;
  }

  roomChanges() {
    return Object.keys(this._hass.areas).map((id) => ({ id, key: `room:${id}` })).filter(({ id, key }) => this.hasSecond(key, secondRoom(id)))
      .map(({ id, key }) => ({ id, key, second: this.drafts.get(key).second.trim() }));
  }

  // An empty one is forgotten
  checkSecond(second, name) {
    const hebrew = secondIsHebrew(name);
    if (second && secondIsHebrew(second) !== !hebrew) throw new Error(this.t.notOther(hebrew));
  }

  saveNames() {
    return this.run("names", async () => {
      const rooms = new Map(), saved = new Set(), changes = this.changes(), measures = changes.filter((c) => c.measures).map((c) => [c.id, c.measures]);
      const second = { names: {}, rooms: {} };
      if (measures.length) await this.askCare({ type: `${PRODUCT}/care/save`, sensors: { ...this.care.sensors, ...Object.fromEntries(measures) } });
      for (const { id, name, room, second: other } of changes) {
        this.problems.delete(id);
        try {
          if (other !== undefined) this.checkSecond(other, name || (name === null ? ownerOf(this._hass, id).original : nameOf(this._hass, id)));
          const change = name === undefined ? {} : { name };
          if (room !== undefined) {
            if (room.startsWith(NEW) && !rooms.has(room)) rooms.set(room, await roomNamed(this._hass, room.slice(NEW.length)));
            change.area = rooms.get(room) || room || null;
          }
          await update(this._hass, id, change);
          if (other !== undefined) second.names[id] = other;
          if (change.area) this.draft(id, { room: change.area });   // the same, now that it has an ID
          if (name === null) this.draft(id, { name: undefined });
          saved.add(id);
        } catch (e) {   // the others go on
          this.problems.set(id, this.why(e));
        }
      }
      for (const { id, key, second: other } of this.roomChanges()) {
        this.problems.delete(key);
        try {
          this.checkSecond(other, this._hass.areas[id].name);
          second.rooms[id] = other;
          saved.add(key);
        } catch (e) {
          this.problems.set(key, this.why(e));
        }
      }
      if (Object.values(second).some((of) => Object.keys(of).length)) await this.save(second);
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

  async write({ was, kind, name, second, room, members }) {
    if (second !== undefined) this.checkSecond(second, name);
    let id = was?.id, placed = true;
    if (!was) {
      id = await createGroup(this._hass, kind, name, members);
      if (room) placed = !!id && await putInRoom(this._hass, id, room).then(() => true, () => false);
    } else {
      const change = {};
      if (!same(was.members, members)) await setMembers(this._hass, was, members);
      if (name !== was.own) change.name = name;
      if (room !== this.roomOfGroup(was)) change.area = room || null;
      if (Object.keys(change).length) await update(this._hass, id, change);
    }
    if (id && second !== undefined && second !== (secondOf(id) || "")) await this.save({ names: { [id]: second } });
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
      await this.write({ ...this.form, name: this.form.name.trim(), second: this.form.second?.trim() });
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

  build() {
    const t = this.t, page = el("div", { className: "page" }, ...this.header(t.title));
    if (!this.known || (!this.step && [this.backup, this.schedules, this.care].includes(undefined))) {
      const problem = this.problem("known");
      page.append(...(problem.length ? [...problem, this.button("retry", t.retry, () => this.askAll())] : [el("p", { textContent: t.loading })]));
      return page;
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
    if (at === STEPS.length - 1) {
      const left = STEPS.filter((s) => !this.isDone(s));
      page.append(left.length ? el("p", { textContent: t.left(left.map((s) => t.short[s]).join(", ")) }) : el("p", { className: "good", textContent: `✓ ${t.finished}` }), el("div", {}, this.guideLink()));
    }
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
        el("div", { className: "line" }, el("span", { className: "name", textContent: shownName(this._hass, id) }),
          this.button(`show-${id}`, t.show, () => this.run(`hide-${id}`, () => hide(this._hass, id, false)), { busy: this.working.has(`hide-${id}`) })),
        ...this.problem(`hide-${id}`)))));
    }
    const measuring = this.thermometers();
    if (measuring.length) parts.push(this.section(t.thermometers, [this.row("thermometers", el("p", { className: "soft", textContent: t.thermometersHelp })), ...measuring.map(({ id }) => this.measureRow(id))]));
    const all = Object.values(this._hass.areas).filter((a) => secondIsHebrew(a.name) !== null);
    if (all.length) {
      parts.push(this.section(t.roomNames, all.map(({ area_id: id, name }) => this.row(`room:${id}`, ...this.secondField(`room:${id}`, name, secondRoom(id), this.drafts.get(`room:${id}`)?.second,
        (second) => this.draft(`room:${id}`, { second }), name), ...this.problem(`room:${id}`)))));
    }
    const n = this.changes().length + this.roomChanges().length, saving = this.working.has("names");
    const save = el("div", { className: "save" }, this.button("save", saving ? t.saving : n ? t.save(n) : t.noChanges, () => this.saveNames(), { main: true, disabled: !n && !saving, busy: saving }));
    save.dataset.part = "save";
    if (this.misfits().length) parts.push(el("div", { className: "line" }, el("p", { textContent: t.moved }), this.button("to-groups", t.toGroups, () => this.go("groups"))));
    return [el("p", { className: "soft", textContent: t.namesHelp }), el("p", { className: "soft", textContent: t.secondHelp }), ...parts, ...this.problem("names"), save];
  }

  // The name in the other language than `name`, with what is shown while there is none. `label`: when it isn't that language
  secondField(id, name, saved = "", draft, onInput, label) {
    const hebrew = secondIsHebrew(name || "");
    if (hebrew === null) return [];
    const field = this.input(`second-${id}`, saved, draft, onInput, { placeholder: translate(name, hebrew) || "", dir: "auto" });
    if (label) field.setAttribute("aria-label", `${label}: ${this.t.secondName(hebrew)}`);
    return [el("label", { className: "wide" }, label || this.t.secondName(hebrew), field)];
  }

  secondOfDevice(id, owner, draft) {
    return this.secondField(id, draft.name?.trim() || owner.name || nameOf(this._hass, id), secondOf(id), draft.second, (second) => this.draft(id, { second }));
  }

  nameRow({ id, kind, name }) {
    const t = this.t, owner = ownerOf(this._hass, id), draft = this.drafts.get(id) || {}, gone = GONE.includes(this._hass.states[id].state);
    const label = el("label", {}, owner.prefix && !this.roomOf(id, owner).value ? `${t.name}: ${inLanguage(this._hass, owner.prefix)} …` : t.name,
      this.input(`name-${id}`, owner.name, draft.name, (value) => this.draft(id, { name: value }), { placeholder: owner.original }));
    const row = this.row(id,
      el("div", { className: "line" }, el("span", { className: "name", textContent: name }), el("span", { className: "state", textContent: gone ? `${t.kind[kind]} · ${t.gone}` : t.kind[kind] })),
      el("div", { className: "fields" }, label, this.roomField(id, owner, draft), ...this.secondOfDevice(id, owner, draft)), ...this.problem(id));
    if (kind !== "light") return row;
    const running = this.flashing === id;
    row.append(el("div", {}, this.button(`find-${id}`, t.find, () => this.find(id), { disabled: gone || (!!this.flashing && !running), busy: running })));
    if (running) row.append(el("p", { className: "soft", textContent: t.finding }));
    if (this.flashed?.id === id) {
      row.append(el("p", { className: "good", textContent: `✓ ${t.found}` }));
      for (const other of this.flashed.also) {
        row.append(el("p", { textContent: t.linked(shownName(this._hass, other)) }), ...this.problem(`hide-${other}`), el("div", { className: "line" },
          this.button(`linked-${other}`, t.linkedYes, () => this.linked(other, true), { main: true, busy: this.working.has(`hide-${other}`) }),
          this.button(`apart-${other}`, t.no, () => this.linked(other, false))));
      }
    }
    return row;
  }

  measureRow(id) {
    const t = this.t, owner = ownerOf(this._hass, id), draft = this.drafts.get(id) || {}, { value, suggested } = this.measuresOf(id), { state } = this._hass.states[id];
    // Whole degrees: each change draws the page again, which closes an open list
    const now = GONE.includes(state) ? t.gone : degreesText(this._hass, Number(state), 0);
    const choice = this.choice(`measures-${id}`, suggested ? `${t.measures} (${t.suggested})` : t.measures, SENSOR_KINDS.map((k) => [k, t.measured[k]]), value, (measures) => this.draft(id, { measures }));
    const name = el("label", {}, t.name, this.input(`name-${id}`, owner.name, draft.name, (text) => this.draft(id, { name: text }), { placeholder: owner.original }));
    return this.row(id, el("div", { className: "line" }, el("span", { className: "name", textContent: shownNameOfSensor(this._hass, id) }), el("span", { className: "state", textContent: now })),
      choice, ...(value === "none" ? [] : [el("div", { className: "fields" }, name, this.roomField(id, owner, draft), ...this.secondOfDevice(id, owner, draft))]), ...this.problem(id));
  }

  roomField(id, owner, draft) {
    const t = this.t, { value, suggested } = this.roomOf(id, owner), typing = draft.room === OTHER;
    const chosen = typing ? OTHER : value;
    // New rooms of other rows are offered here too, so a room for several devices is typed once
    const fresh = new Set([...this.named(), ...this.thermometers().filter((i) => this.measuresOf(i.id).value !== "none")].map((i) => this.roomOf(i.id).value).filter((v) => v.startsWith(NEW)));
    if (chosen.startsWith(NEW)) fresh.add(chosen);
    const options = [["", t.none], ...Object.keys(this._hass.areas).map((a) => [a, shownRoom(this._hass, a)]),
      ...[...fresh].sort().map((v) => [v, t.isNewRoom(inLanguage(this._hass, v.slice(NEW.length)))]), [OTHER, t.other]];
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
    const t = this.t, room = this.nameOfRoom(area), busy = this.working.has(id);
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
    const names = (ids) => ids.map((id) => shownName(this._hass, id)).join(", ");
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
          soft([room && shownRoom(this._hass, room), names(g.members)].filter(Boolean).join(" · ")));
        if (g.kind === "light_group" && room && this.strays(g.members, room).length === g.members.length) row.append(el("p", { textContent: t.emptied }));
        return row;
      })));
    }
    return parts;
  }

  edit(g) { this.open({ was: g, kind: g.kind === "ac_group" ? "ac" : "light", name: g.own, room: this.roomOfGroup(g), members: [...g.members] }); }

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
    const fields = this.row("form", el("label", {}, t.name, this.input("group-name", form.was?.own || "", form.name, (value) => { form.name = value; })),
      ...this.secondField("group", form.name, (form.was && secondOf(form.was.id)) || "", form.second, (value) => { form.second = value; }));
    if (!form.was && both) {
      fields.append(this.choice("group-kind", t.groupKind, [["light", t.kinds.light], ["ac", t.kinds.ac]], form.kind, (kind) => Object.assign(form, { kind, members: [] })), soft(t.oneKind));
    }
    fields.append(this.choice("group-room", t.room, [["", t.none], ...Object.keys(this._hass.areas).map((id) => [id, shownRoom(this._hass, id)])], form.room, (room) => { form.room = room; }));

    const offered = (i) => i.kind === form.kind && (i.kind === "light" || form.members.includes(i.id) || this.acLook(i).usable);
    const tick = (id) => {
      const box = el("input", { type: "checkbox", defaultChecked: form.members.includes(id) });
      box.dataset.id = `in-${id}`;
      box.addEventListener("change", () => {
        form.members = box.checked ? [...form.members, id] : form.members.filter((x) => x !== id);
        this.draw();
      });
      return el("label", { className: "tick" }, box, shownName(this._hass, id));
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
    const t = this.t, ids = dayEntities(this._hass), { [ids.day_type]: day, [ids.today]: today } = this._hass.states;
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
      const events = this.holidays?.map((e, n) => this.row(`holiday-${n}`, line(this.called(e.summary), eventDays(this._hass, e)))) || [];
      if (this.problems.has("holidays")) events.push(this.row("holidays", ...this.problem("holidays"), el("div", {}, this.button("retry-holidays", t.retry, () => this.askHolidays()))));
      else if (!events.length) events.push(this.row("holidays", soft(this.holidays ? t.noHolidays : t.loading)));
      parts.push(this.section(t.holidays, events), soft(t.calendarHelp), el("div", {}, this.link("/calendar", t.calendar)));
    }
    return parts;
  }

  // --- timings, and moving over from the app ---

  live() { return this.ticked || this.known.live; }

  // Several can be ticked while the first is still being saved, so each time the whole list is sent
  async tickLive(devices, yes) {
    const sent = this.ticked = [...this.live().filter((id) => !devices.includes(id)), ...(yes ? devices : [])];
    this.problems.delete("live");
    this.draw();
    try {
      await this.save({ live: sent });
    } catch (e) {
      if (this.ticked === sent) this.problems.set("live", this.why(e));
    }
    if (this.ticked === sent) this.ticked = null;
    this.draw();
  }

  // The same list as on the timings page. It is kept outside what draw() replaces, and shown through a slot, so what is open in it stays
  timingsCard() {
    if (!this.card) {
      this.card = el("switcher-home-trial-schedule", { slot: "timings" });
      this.card.setConfig({ today: false });
      this.card.addEventListener("timings-read", () => {
        if (!this.card.schedules) return;
        this.schedules = this.card.schedules;
        this.draw();
      });
      this.append(this.card);
      this.card.hass = this._hass;
    }
    return el("slot", { name: "timings" });
  }

  timingsStep() {
    const t = this.t, soft = (text) => el("p", { className: "soft", textContent: text }), declined = this.known.skipped.includes("timings");
    if (!this.hasScheduler) return [el("p", { textContent: t.needScheduler }), el("div", {}, this.button("to-check", t.toCheck, () => this.go("check")))];
    const parts = [soft(t.timingsHelp), this.timingsCard()];
    if (this.schedules && !this.schedules.length) {
      parts.push(...(declined ? [el("p", { className: "good", textContent: `✓ ${t.noneChosen}` })] : []), ...this.problem("none-needed"),
        el("div", {}, this.button("none-needed", declined ? t.cancel : t.noneNeeded, () => this.run("none-needed", () => this.decline("timings", !declined)), { busy: this.working.has("none-needed") })));
    }
    return parts;
  }

  liveStep() {
    const t = this.t, soft = (text) => el("p", { className: "soft", textContent: text }), [ours, others] = this.controlled(), live = this.live();
    const row = (d) => {
      const box = el("input", { type: "checkbox", defaultChecked: live.includes(d.id) }), found = this.timingsOf(d.id), off = found.filter((s) => !s.enabled).length;
      box.dataset.id = `live-${d.id}`;
      box.addEventListener("change", () => this.tickLive([d.id], box.checked));
      const here = found.length ? [t.timings(found.length), off && t.offHere(off)].filter(Boolean).join(", ") : this.schedules ? t.noTimings : "";
      return this.row(d.id, el("div", { className: "line" }, el("label", { className: "tick" }, box, d.name), el("span", { className: "state", textContent: here })));
    };
    const parts = [soft(t.liveHelp)];
    if (ours.length) {
      parts.push(this.section(t.liveAsk, ours.map(row)), ...this.problem("live"));
      if (ours.some((d) => !live.includes(d.id))) {
        const all = this.button("all-live", t.allLive, () => this.tickLive(ours.map((d) => d.id), true));
        all.classList.add("wide");
        parts.push(all);
      }
    }
    if (others.length) parts.push(soft(`${t.stays} ${others.map((d) => d.name).join(", ")}`));
    return parts;
  }
}

// Home Assistant loads the new file into a page that was open during an update, and a name can be given only once
if (!customElements.get("switcher-home-trial-setup")) customElements.define("switcher-home-trial-setup", SetupPage);
