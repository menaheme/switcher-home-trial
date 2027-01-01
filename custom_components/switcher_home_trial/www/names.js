// Names in the language that the page is shown in. Home Assistant keeps one name for each device, room and group, so a home
// that is named in Hebrew would be mixed on a phone in English, and the other way round.
//
// inLanguage(hass, name, second) -> the name as it is, when it is in the page's language already; else its second name, which
//   is kept as an alias in Home Assistant (names.py) and can be typed on the setup page; else its translation by the words
//   below; else the name as it is. A name is translated whole or not at all.
// translate(text, toHebrew) -> the translation, or null when a part of it isn't known
// inParts(hass, text, names) -> what someone called a timing or a day, where a part that isn't known stays as it was typed.
//   names: a Map of parts that the caller knows, such as its devices
// learn({ names, rooms }), secondOf(id), secondRoom(id): the second names that Home Assistant answered with
// everyName(name, second) -> it in both languages, for recognising it in what someone typed
// secondIsHebrew(name) -> the language of its second name, or null for one that is the same in both, such as a number

import { roomCalled, same } from "./rooms.js";

export const isHebrew = (hass) => /^(he|iw)/.test(hass.language || "");

const HEBREW = /[א-ת]/, LETTER = /\p{L}/u;
const rows = (list) => list.map(([he, en]) => ({ he: he.split("|"), en: en.split("|") }));

// What a thing is comes first in Hebrew ("אור גינה") and last in English ("Garden light"). The Hebrew forms: by itself,
// before another word, and other ways to write it. The first one in each language is the one that is written.
const DEVICES = rows([
  ["אור|אור|תאורה|תאורת", "light|lighting"],
  ["אורות|אורות", "lights"],
  ["מנורה|מנורת", "lamp"],
  ["מנורות|מנורות", "lamps"],
  ["ספוט|ספוט", "spot|spotlight"],
  ["ספוטים|ספוטי", "spots|spotlights"],
  ["נברשת|נברשת", "chandelier"],
  ["פס לד|פס לד|לדים", "LED strip|LEDs"],
  ["מזגן|מזגן|מיזוג", "AC|air conditioner|aircon|air conditioning|A/C"],
  ["מזגנים|מזגני", "ACs|air conditioners"],
  ["דוד|דוד|דוד חשמל|דוד מים|דוד שמש", "boiler|water heater"],
  ["שקע|שקע|שקע חכם", "plug|socket|outlet|smart plug"],
  ["שקעים|שקעי", "plugs|sockets"],
  ["תריס|תריס", "shutter|blind"],
  ["תריסים|תריסי", "shutters|blinds"],
  ["וילון|וילון", "curtain"],
  ["וילונות|וילונות", "curtains"],
  ["מאוורר|מאוורר|ונטה", "fan"],
  ["מפזר חום|מפזר חום|תנור חימום|רדיאטור", "heater|radiator"],
  ["שעון|שעון", "clock"],
  ["מקרר|מקרר", "fridge|refrigerator"],
  ["מקפיא|מקפיא|פריזר", "freezer"],
  ["דיפריז|דיפריז|דיפ פריז", "deep freezer|deep freeze"],
  ["מדחום|מדחום", "thermometer"],
  ["חיישן|חיישן", "sensor"],
  ["פלטה|פלטת", "hot plate"],
  ["מיחם|מיחם", "urn"],
  ["מפסק|מפסק|מתג", "switch"],
  ["משאבה|משאבת", "pump"],
  ["טלוויזיה|טלוויזיה|טלויזיה", "TV|television"],
  ["קבוצה|קבוצת", "group"],
  ["טמפרטורה|טמפרטורת", "temperature"],
  ["ערב|ערב", "eve"],
  ["כיבוי|כיבוי|לכבות", "off"],
  ["הדלקה|הדלקת|הפעלה|הפעלת", "on"],
  ["פתיחה|פתיחת", "open"],
  ["סגירה|סגירת", "close"],
]);

const PARTS = rows([
  ["קיר|קיר", "wall"], ["תקרה|תקרת", "ceiling"], ["שביל|שביל", "path"], ["דלת|דלת", "door"], ["חלון|חלון", "window"], ["חלונות|חלונות", "windows"],
  ["מראה|מראת", "mirror"], ["מיטה|מיטת", "bed"], ["שולחן|שולחן", "table"], ["ארון|ארון", "closet|cabinet|wardrobe"], ["ארונות|ארונות", "closets|cabinets"],
  ["מדף|מדף", "shelf"], ["מדפים|מדפי", "shelves"], ["כיור|כיור", "sink"], ["שיש|שיש|משטח", "counter|countertop"], ["אי|אי", "island"], ["נישה|נישת", "niche"],
  ["שער|שער", "gate"], ["טיימר|טיימר", "timer"],
]);

const NOUNS = rows([
  // places and things; the rooms of rooms.js come after these
  ["מקלחת", "shower"], ["משרד", "office"], ["מוסך", "garage"], ["חצר", "yard|backyard"], ["פינת אוכל", "dining nook|dining corner"], ["חדר שירות", "utility room"],
  ["ספרייה|ספריה", "library"], ["סטודיו", "studio"], ["סדנה|סדנא", "workshop"], ["חדר משחקים", "playroom|games room"], ["חדר ארונות", "walk-in closet|dressing room"],
  ["פינת עבודה", "work area"], ["בית", "home|house"], ["לובי", "lobby"], ["בריכה", "pool"], ["פרגולה", "pergola"], ["קומה", "floor"],
  ["קומה ראשונה", "first floor"], ["קומה שנייה|קומה שניה", "second floor"], ["קומת קרקע", "ground floor"], ["קומה עליונה", "top floor|upper floor"],
  ["שולחן כתיבה", "desk"], ["ספה", "sofa|couch"], ["אמבט", "bathtub"], ["עמוד", "column|pole"], ["עץ", "tree"], ["עצים", "trees"], ["צמחים", "plants"],
  ["תמונה", "picture"], ["תמונות", "pictures"], ["מחשב", "computer"], ["מדפסת", "printer"], ["נתב|ראוטר", "router"], ["אקווריום", "aquarium"],
  ["תנור", "oven"], ["כיריים", "stove|cooktop"], ["קומקום", "kettle"], ["מדיח|מדיח כלים", "dishwasher"], ["מכונת כביסה", "washing machine"], ["מייבש|מייבש כביסה", "dryer"],
  ["רזרבה", "spare"], ["מים", "water"], ["מים חמים", "hot water"], ["חימום", "heating"], ["קירור", "cooling"], ["לד", "LED"],
  ["קריאה", "reading"], ["אווירה", "ambient|mood"], ["עבודה", "work"], ["שינה", "sleep"], ["חוץ", "outdoor|outside"], ["פנים", "indoor|inside"],
  // times and days, as timings are called by
  ["בוקר", "morning"], ["צהריים|צהרים", "noon"], ["אחר הצהריים|אחרי הצהריים|אחה״צ", "afternoon"], ["ערב", "evening"], ["לילה", "night"], ["חצות", "midnight"],
  ["זריחה", "sunrise"], ["שקיעה", "sunset"], ["לפני שינה", "bedtime"], ["יומי", "daily"], ["כל יום", "every day"], ["כל השבוע", "all week"],
  ["יום רגיל", "regular day"], ["יום חול", "weekday"], ["ימי חול", "weekdays"], ["סוף שבוע|סופ״ש", "weekend"], ["קיץ", "summer"], ["חורף", "winter"],
  ["חג", "holiday"], ["חגים", "holidays"], ["שבת וחג|שבתות וחגים", "Shabbat and holidays"], ["מוצאי שבת|מוצ״ש", "after Shabbat"], ["מוצאי חג", "after the holiday"],
  ["שבת", "Shabbat|Saturday"], ["יום ראשון", "Sunday"], ["יום שני", "Monday"], ["יום שלישי", "Tuesday"], ["יום רביעי", "Wednesday"], ["יום חמישי", "Thursday"],
  ["יום שישי|יום ו׳", "Friday"],
]);

// Those of day_kinds.py, and others that people add to the calendar
const HOLIDAYS = rows([
  ["פסח", "Passover|Pesach"], ["שביעי של פסח", "Seventh day of Passover"], ["שבועות", "Shavuot"], ["ראש השנה", "Rosh Hashana|Rosh Hashanah"],
  ["יום כיפור|יום הכיפורים|כיפור", "Yom Kippur"], ["סוכות", "Sukkot"], ["שמחת תורה", "Simchat Torah"], ["שמיני עצרת", "Shemini Atzeret"],
  ["חול המועד", "Chol Hamoed"], ["חול המועד פסח", "Chol Hamoed Passover"], ["חול המועד סוכות", "Chol Hamoed Sukkot"],
  ["חנוכה", "Hanukkah|Chanukah"], ["פורים", "Purim"], ["ט״ו בשבט", "Tu BiShvat"], ["ל״ג בעומר", "Lag BaOmer"], ["תשעה באב", "Tisha B'Av"], ["יום העצמאות", "Independence Day"],
]);

// Hebrew: one, one that is feminine, several, several that are feminine; or one form for all
const ADJECTIVES = rows([
  ["ראשי|ראשית|ראשיים|ראשיות", "main"], ["משני|משנית|משניים|משניות", "second|secondary"], ["למעלה", "upper|upstairs"], ["למטה", "lower|downstairs"],
  ["עליון|עליונה|עליונים|עליונות", "top"], ["תחתון|תחתונה|תחתונים|תחתונות", "bottom"], ["ימני|ימנית|ימניים|ימניות", "right"], ["שמאלי|שמאלית|שמאליים|שמאליות", "left"],
  ["ימין", "right"], ["שמאל", "left"], ["קדמי|קדמית|קדמיים|קדמיות", "front"], ["אחורי|אחורית|אחוריים|אחוריות", "back|rear"], ["אמצעי|אמצעית|אמצעיים|אמצעיות", "middle"],
  ["גדול|גדולה|גדולים|גדולות", "big|large"], ["קטן|קטנה|קטנים|קטנות", "small"], ["חדש|חדשה|חדשים|חדשות", "new"], ["ישן|ישנה|ישנים|ישנות", "old"],
  ["פנימי|פנימית|פנימיים|פנימיות", "inner"], ["חיצוני|חיצונית|חיצוניים|חיצוניות", "outer"],
]);

const WEEKDAYS = { "א": "Sun", "ב": "Mon", "ג": "Tue", "ד": "Wed", "ה": "Thu", "ו": "Fri", "ש": "Sat" };
const NUMBERS = { "א": "I", "ב": "II", "ג": "III", "ד": "IV", "ה": "V", "ו": "VI", "ז": "VII", "ח": "VIII" };
const turned = (pairs) => Object.fromEntries(Object.entries(pairs).map(([he, en]) => [en.toLowerCase(), he]));
const WEEKDAYS_HE = turned(WEEKDAYS), NUMBERS_HE = turned(NUMBERS);

const keyOf = (word) => word.toLowerCase().replace(/["'`’׳״]/g, "");
const wordsOf = (text) => text.trim().split(/\s+/).filter(Boolean);
const isNumber = (word) => !LETTER.test(word);

// The row that the words are, all of them. "הסלון" and "בסלון" are "סלון" too, if nothing is called exactly so
function find(list, words, language) {
  const keys = words.map(keyOf);
  const by = (is) => list.find((row) => row[language].some((form) => {
    const wanted = wordsOf(form).map(keyOf);
    return wanted.length === keys.length && wanted.every((w, i) => is(keys[i], w));
  }));
  return by((a, b) => a === b) || (language === "he" ? by(same) : undefined);
}

// [what the thing is, how many words say it]: at the start in Hebrew, at the end in English
function headOf(words, language, lists = [DEVICES, PARTS]) {
  for (let n = Math.min(3, words.length); n; n--) {
    for (const list of lists) {
      const row = find(list, language === "he" ? words.slice(0, n) : words.slice(-n), language);
      if (row) return [row, n];
    }
  }
  return [null, 0];
}

const isDevice = (words, language) => !!headOf(words, language, [DEVICES])[0];
const isHoliday = (words, language) => !!find(HOLIDAYS, words, language);

// One that is called by all of these words, in the other language
function nounIn(words, from, to) {
  const row = find(HOLIDAYS, words, from) || find(NOUNS, words, from);
  if (row) return row[to][0];
  const room = roomCalled(words.join(" "))?.[to];
  return room && (to === "en" ? room.charAt(0).toLowerCase() + room.slice(1) : room);
}

const joined = (...parts) => (parts.every(Boolean) ? parts.join(" ") : null);

function english(words) {
  if (!words.length) return null;
  const noun = nounIn(words, "he", "en"), last = words.at(-1), before = words.slice(0, -1);
  if (noun) return noun;
  if (words.every((w) => !HEBREW.test(w))) return words.join(" ");          // a brand, or a number
  if (/^[א-ח][׳']$/.test(last) && isHoliday(before, "he")) return joined(english(before), NUMBERS[last[0]]);
  if (isNumber(last)) return joined(english(before), last);
  const by = words.indexOf("עם");
  if (by > 0) return joined(english(words.slice(0, by)), "with", english(words.slice(by + 1)));
  if (words[0] === "כל") return joined("all", english(words.slice(1)));

  const after = (i) => [words[i].slice(1), ...words.slice(i + 1)];
  const and = words.findIndex((w, i) => i && w.length > 2 && w[0] === "ו" && english(after(i)) && english(words.slice(0, i)));
  const both = () => joined(english(words.slice(0, and)), "and", english(after(and)));
  if (and > 0 && isDevice(words, "he") && isDevice(after(and), "he")) return both();

  const [head, n] = headOf(words, "he"), rest = words.slice(n);
  if (head) {
    const what = head.en[0];
    if (!rest.length) return what;
    if (isNumber(rest[0])) return joined(english(rest.slice(1)), what, rest[0]);
    const look = rest.length > 1 && find(ADJECTIVES, rest.slice(0, 1), "he"), where = look && english(rest.slice(1));
    if (where) return joined(where, look.en[0], what);
    const of = english(rest);
    if (of) return joined(of, what);
  }
  if (and > 0) return both();
  const look = find(ADJECTIVES, [last], "he");
  if (!look) return null;
  return before.length ? joined(look.en[0], english(before)) : look.en[0];
}

// An adjective follows what it is about: "גינה קדמית", "אורות ראשיים"
function agreeing(adjective, about) {
  const [one, feminine = one, several = one, severalFeminine = one] = adjective.he, word = wordsOf(about)[0];
  if (/ים$/.test(word) || ["אורות", "ארונות", "חלונות", "וילונות"].includes(word)) return several;
  if (/ות$/.test(word)) return severalFeminine;
  return /[הת]$/.test(word) && word !== "בית" ? feminine : one;
}

// "כל האורות", "כל חדר הכביסה"
function whole(text) {
  const words = wordsOf(text), pair = words.length > 1 && /^(חדר|פינת|שירותי|עליית|אורות|מנורות|מזגני|תריסי|שקעי)$/.test(words[0]);
  return ["כל", ...words.map((w, i) => (i === (pair ? 1 : 0) ? `ה${w}` : w))].join(" ");
}

function hebrew(words) {
  if (/^the$/i.test(words[0] || "")) return hebrew(words.slice(1));
  if (!words.length) return null;
  const noun = nounIn(words, "en", "he"), last = words.at(-1), before = words.slice(0, -1), keys = words.map(keyOf);
  if (noun) return noun;
  if (words.every((w) => HEBREW.test(w) || isNumber(w))) return words.join(" ");
  if (NUMBERS_HE[keyOf(last)] && isHoliday(before, "en")) return joined(hebrew(before), `${NUMBERS_HE[keyOf(last)]}׳`);
  if (isNumber(last)) return joined(hebrew(before), last);
  const by = keys.indexOf("with");
  if (by > 0) return joined(hebrew(words.slice(0, by)), "עם", hebrew(words.slice(by + 1)));
  if (keys[0] === "all" || keys[0] === "whole") {
    const what = hebrew(words.slice(1));
    return what && whole(what);
  }

  const and = keys.indexOf("and");
  const both = () => {
    const [a, b] = [hebrew(words.slice(0, and)), hebrew(words.slice(and + 1))];
    return a && b && `${a} ו${b}`;
  };
  if (and > 0 && isDevice(words.slice(0, and), "en")) return both();

  const [head, n] = headOf(words, "en"), rest = n ? words.slice(0, -n) : words;
  if (head) {
    const [alone, of = alone] = head.he;
    if (!rest.length) return alone;
    const look = find(ADJECTIVES, rest.slice(-1), "en");
    if (look && rest.length === 1) return `${alone} ${agreeing(look, alone)}`;
    const where = hebrew(look ? rest.slice(0, -1) : rest);
    if (where) return look ? `${alone} ${agreeing(look, alone)} ${where}` : `${of} ${where}`;
  }
  if (and > 0) return both();
  const look = find(ADJECTIVES, words.slice(0, 1), "en");
  if (!look) return null;
  if (words.length === 1) return look.he[0];
  const about = hebrew(words.slice(1));
  return about && `${about} ${agreeing(look, about)}`;
}

// "א׳–ה׳" and "Sun–Thu"
function weekdays(text, toHebrew) {
  const parts = text.split(/([,–-])/).map((part, i) => {
    if (i % 2) return part;
    if (toHebrew) return WEEKDAYS_HE[part.toLowerCase()] && `${WEEKDAYS_HE[part.toLowerCase()]}׳`;
    return /^.[׳']$/.test(part) && WEEKDAYS[part[0]];
  });
  return parts.every(Boolean) ? parts.join("") : null;
}

const isIn = (text, isHe) => !LETTER.test(text) || HEBREW.test(text) === isHe;

function piece(text, toHebrew) {
  if (isIn(text, toHebrew)) return text;
  const found = weekdays(text, toHebrew) || (toHebrew ? hebrew : english)(wordsOf(text));
  return found && found.charAt(0).toUpperCase() + found.slice(1);
}

const SPLIT = /(\s+[–—·|-]\s+|:\s+|,\s+|\s*\(\s*|\s*\)\s*)/;
const kept = new Map();   // a page asks for the same names again and again

// [[a part, its translation or null]]
function partsOf(text, toHebrew) {
  const key = `${toHebrew} ${text}`;
  if (!kept.has(key)) kept.set(key, text.split(SPLIT).map((part, i) => [part, i % 2 || !part ? part : piece(part, toHebrew)]));
  return kept.get(key);
}

export function translate(text, toHebrew) {
  const found = partsOf(text, toHebrew).map(([, to]) => to);
  return found.includes(null) ? null : found.join("");
}

export function inLanguage(hass, name, second) {
  const toHebrew = isHebrew(hass);
  if (!name || isIn(name, toHebrew)) return name;
  return (second && isIn(second, toHebrew) && second) || translate(name, toHebrew) || name;   // a device's code name and its second name may both be English
}

export const inParts = (hass, text, names) => (text ? partsOf(text, isHebrew(hass)).map(([was, to]) => names?.get(was) ?? to ?? was).join("") : text);

export const everyName = (name, second) => [name, second, name && translate(name, !HEBREW.test(name))].filter(Boolean);

// --- the second names ---

export const secondIsHebrew = (name) => (LETTER.test(name) ? !HEBREW.test(name) : null);

const KEPT = "switcher_home_trial-names";   // so that a page doesn't open in the other language until there is an answer
let known = { names: {}, rooms: {} };
try { known = { ...known, ...JSON.parse(localStorage.getItem(KEPT)) }; } catch { /* they come with the first answer */ }

export const secondOf = (id) => known.names[id];
export const secondRoom = (id) => known.rooms[id];

export function learn({ names = {}, rooms = {} }) {
  known = { names, rooms };
  try { localStorage.setItem(KEPT, JSON.stringify(known)); } catch { /* not allowed here */ }
}
