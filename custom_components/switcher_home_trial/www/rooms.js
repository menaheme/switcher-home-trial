// Suggests a room from a device's name, in Hebrew or English. Only a suggestion: the setup page asks before using it.
//
// suggestRoom(name, areas) -> { id } a room the home has | { new: name } a common room it doesn't have yet | null
// roomCalled(text) -> { he, en } the common room that is called exactly so, in either language (names.js)

// Hebrew name, English name, and the words that mean it. Of two matches the longer wins; of equal ones, the first here
const COMMON = [
  ["מרפסת", "Balcony", "מרפסת", "balcony", "terrace", "porch"],
  ["פינת אוכל", "Dining room", "פינת אוכל", "חדר אוכל", "dining room", "dining"],
  ["סלון", "Living room", "סלון", "living room", "livingroom", "lounge", "salon"],
  ["מטבח", "Kitchen", "מטבח", "kitchen"],
  ["חדר הורים", "Parents' room", "חדר הורים", "הורים", "חדר שינה הורים", "parents", "parents room", "master bedroom", "master"],
  ["חדר ילדים", "Kids' room", "חדר ילדים", "ילדים", "חדר שינה ילדים", "kids", "kids room", "children", "childrens room", "kids bedroom"],
  ["חדר תינוק", "Nursery", "חדר תינוק", "חדר תינוקות", "תינוק", "nursery", "baby room", "baby"],
  ["חדר אורחים", "Guest room", "חדר אורחים", "guest room", "guests", "guest bedroom"],
  ["חדר שינה", "Bedroom", "חדר שינה", "bedroom"],
  ["חדר עבודה", "Study", "חדר עבודה", "משרד", "study", "office"],
  ["שירותי אורחים", "Guest toilet", "שירותי אורחים", "שירותים אורחים", "guest toilet"],
  ["חדר אמבטיה", "Bathroom", "חדר אמבטיה", "אמבטיה", "מקלחת", "חדר רחצה", "bathroom", "shower", "bath"],
  ["שירותים", "Toilet", "שירותים", "toilet", "wc", "restroom"],
  ["מסדרון", "Hallway", "מסדרון", "פרוזדור", "hallway", "corridor", "hall"],
  ["כניסה", "Entrance", "כניסה", "מבואה", "entrance", "entry", "foyer"],
  ["גינה", "Garden", "גינה", "חצר", "garden", "yard", "backyard"],
  ["חדר כביסה", "Laundry", "חדר כביסה", "כביסה", "חדר שירות", "laundry", "utility room"],
  ["מחסן", "Storage", "מחסן", "storage", "storeroom"],
  ["חניה", "Parking", "חניה", "חנייה", "מוסך", "parking", "garage", "carport"],
  ["ממד", "Safe room", "ממד", "מקלט", "safe room", "shelter"],
  ["מדרגות", "Stairs", "מדרגות", "חדר מדרגות", "stairs", "staircase", "stairway"],
  ["מרתף", "Basement", "מרתף", "basement", "cellar"],
  ["עליית גג", "Attic", "עליית גג", "עליה", "attic", "loft"],
  ["גג", "Roof", "גג", "roof", "rooftop"],
].map(([he, en, ...words]) => ({ he, en, words }));

const HEBREW = /[א-ת]/;
const PREFIX = /^[בהולמש]{1,2}$/;   // "בסלון", "חדר הילדים", "שבמטבח"

const wordsOf = (text) => text.toLowerCase().replace(/["'`’׳״]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim().split(" ").filter(Boolean);

export function same(word, wanted) {
  if (word === wanted) return true;
  return wanted.length > 2 && HEBREW.test(wanted) && word.endsWith(wanted) && PREFIX.test(word.slice(0, -wanted.length));
}

// How much of the name the phrase explains: its length, or 0 when it isn't in it as whole words
function match(name, phrase) {
  const words = wordsOf(phrase);
  const found = words.length && name.some((_, i) => words.every((w, k) => name[i + k] !== undefined && same(name[i + k], w)));
  return found ? words.join(" ").length : 0;
}

export const mentions = (name, phrase) => match(wordsOf(name), phrase) > 0;

function best(items, score) {
  let found = null, top = 0;
  for (const item of items) {
    const s = score(item);
    if (s > top) [found, top] = [item, s];
  }
  return found;
}

function common(text) {
  const name = wordsOf(text);
  const pairs = COMMON.flatMap((room) => room.words.map((phrase) => ({ room, phrase })));
  return best(pairs, ({ phrase }) => match(name, phrase));
}

export const sameName = (a, b) => wordsOf(a).join(" ") === wordsOf(b).join(" ");

export function roomCalled(text) {
  const name = wordsOf(text);
  const by = (is) => COMMON.find((room) => room.words.some((phrase) => {
    const words = wordsOf(phrase);
    return words.length === name.length && words.every((w, i) => is(name[i], w));
  }));
  return name.length ? by((a, b) => a === b) || by(same) : undefined;
}

export function suggestRoom(name, areas) {
  const own = best(areas, (a) => match(wordsOf(name), a.name));
  if (own) return { id: own.area_id };
  const found = common(name);
  if (!found) return null;
  const known = areas.find((a) => common(a.name)?.room === found.room);   // the same room in the other language, or in other words
  return known ? { id: known.area_id } : { new: HEBREW.test(found.phrase) ? found.room.he : found.room.en };
}
