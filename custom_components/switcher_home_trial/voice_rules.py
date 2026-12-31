"""What a spoken sentence asks of this home, in Hebrew or in English.

voice_timing.py gets the sentence, takes out what says when, and asks here about the rest. The answer is one of:
    Do     switch these devices
    Look   answer a question about them
    Ask    something is missing or could be more than one thing; `kept` is what was understood, for the reply
    Say    it isn't done, and why
    None   nothing here is about this home's Switcher devices: Home Assistant's own assistant gets it

Nothing is guessed: a word that isn't understood stops the sentence, and so do "don't" and every word about time that is still
here, because doing now what was asked for later is worse than not doing it. A sentence about an AC or a boiler is never None, so that nothing
else switches them. No Home Assistant here; conversation.py asks, and acts. The answers' words are in voice_texts.py.
"""

import re
from dataclasses import dataclass, field, replace

ON, OFF, OPEN, CLOSE, STOP = "on", "off", "open", "close", "stop"
SET, RAISE, LOWER, COOL, HEAT = "set", "raise", "lower", "cool", "heat"   # only while a sentence is read: they become one of the others
LIGHT, AC, BOILER, PLUG, COVER = FAMILIES = "light", "ac", "boiler", "plug", "cover"
GUARDED = (AC, BOILER)                               # switched only the product's way
WITH_EVERYTHING = (LIGHT, AC, BOILER)                # what "turn everything off" is: a plug may feed a fridge
TEMPERATURES = range(16, 31)
MOST_CHOICES = 6                                     # more than that aren't read out


@dataclass(frozen=True)
class Thing:
    id: str                    # what the pages list it by
    kind: str                  # as in www/discover.js
    names: tuple               # the first is the one that is shown
    area: str | None = None
    entity: str | None = None  # what switches it; None when it isn't set up
    members: tuple = ()        # of a group

    @property
    def family(self):
        return self.kind.removesuffix("_group")

    @property
    def is_group(self):
        return self.kind.endswith("_group")


@dataclass(frozen=True)
class Home:
    things: tuple
    rooms: dict                # {area ID: (name, other names...)}

    def label(self, thing):
        """Its name, with its room when another one has the same name"""
        alike = [t for t in self.things if t.names[0] == thing.names[0]]
        return f"{thing.names[0]} ({self.rooms[thing.area][0]})" if len(alike) > 1 and thing.area in self.rooms else thing.names[0]


@dataclass(frozen=True)
class Do:
    verb: str
    things: tuple
    settings: dict = field(default_factory=dict)     # an AC's: mode, temperature, fan
    minutes: int | None = None                       # a boiler's, for this once


@dataclass(frozen=True)
class Look:
    what: str                  # "list" (what is on), "state", "when" or "temperature"
    things: tuple
    to: str | None = None      # on, off, open or close; None is any


@dataclass(frozen=True)
class Kept:
    needs: str                 # "which", "room", "what", "verb" or "degrees"; of a timing also "hour", "part", "end", "often" or "yes"
    verb: str | None
    families: frozenset = frozenset()
    rooms: frozenset = frozenset()
    among: tuple | None = None                       # IDs of the things it can be
    settings: dict = field(default_factory=dict)
    minutes: int | None = None
    when: object = None                              # of a timing: voice_timing.When,
    do: Do | None = None                             # what it does, once that is known,
    plan: object = None                              # and voice_plan.Plan, once it was read back


@dataclass(frozen=True)
class Ask:
    kept: Kept
    things: tuple = ()


@dataclass(frozen=True)
class Say:
    why: str
    words: str = ""
    family: str | None = None  # that isn't in the room that `words` has
    where: tuple = ()          # the rooms that do have such devices,
    roomless: int = 0          # and how many are in no room
    others: bool = False       # Home Assistant's own assistant is asked first: it may know one that isn't a Switcher


# --- words ---

def _squeeze(word):
    """The same word is written with one or two of these"""
    return word.replace("יי", "י").replace("וו", "ו")


def _set(words):
    return frozenset(_squeeze(w) for w in words.split())


def _dict(**words):
    return {w: key for key, text in words.items() for w in _set(text)}


PHRASES = [(re.compile(rf"(?<!\w)(?:{pattern})(?!\w)"), to) for pattern, to in (
    (r"(ת?חמם|ת?חממי|לחמם) (?:את )?ה?מים", r"\1 דוד"), (r"ה?מים ה?חמים", "דוד"), (r"[בל]?(?:איזה|איזו) שעה|(?:at )?what time", "מתי"),
    (r"([ושהבל]*דוד) ה?(?:שמש|חשמלי?)", r"\1"),
    (r"air ?con(?:ditioner|ditioning)?", "ac"), (r"air ?conditioners", "acs"), (r"a c", "ac"), (r"water heater|hot water", "boiler"),
    (r"(?:whole|entire) (?:house|home)", "everywhere"))]

VERBS = _dict(
    on="הדלק הדליקי הדליקו תדליק תדליקי תדליקו להדליק הפעל הפעילי הפעילו תפעיל תפעילי תפעילו להפעיל",
    off="כבה כבי כבו תכבה תכבי תכבו לכבות הפסק תפסיק תפסיקי להפסיק",
    open="פתח פתחי פתחו תפתח תפתחי תפתחו לפתוח open",
    close="סגור סגרי סגרו תסגור תסגרי תסגרו לסגור close shut",
    stop="עצור עצרי תעצור תעצרי לעצור סטופ stop",
    set="שים שימי שימו תשים תשימי תשימו לשים כוון כווני תכוון תכווני לכוון קבע תקבע תקבעי העבר תעביר תעבירי set put change adjust",
    raise_="הרם הרימי תרים תרימי להרים העלה העלי תעלה תעלי להעלות תגביר תגבירי להגביר raise increase",
    cool="קרר תקרר תקררי לקרר", heat="חמם חממי תחמם תחממי לחמם",
    lower="הורד הורידי תוריד תורידי להוריד תנמיך תנמיכי להנמיך lower decrease reduce")
VERBS = {word: verb.rstrip("_") for word, verb in VERBS.items()}
TURN = {"turn", "switch", "turned", "switched", "turns", "go", "goes", "come", "comes"}

FAMILY = _dict(light="אור אורות מנורה מנורות מנורת תאורה תאורת נורה נורות light lights lamp lamps lighting", ac="מזגן מזגנים מזגני מיזוג ac acs aircon",
               boiler="דוד דודים בוילר בויילר boiler boilers", plug="שקע שקעים שקעי plug plugs socket sockets outlet outlets",
               cover="תריס תריסים תריסי shutter shutters blind blinds")
MANY = _set("אורות מנורות נורות lights lamps מזגנים מזגני acs דודים boilers שקעים שקעי plugs sockets outlets תריסים תריסי shutters blinds")
TOGETHER = _set("אור תאורה תאורת light lighting")    # one word for all the lights of a room

EVERYTHING = _set("הכל הכול הכולם כולם כולן everything everywhere")
EVERY = _set("כל all") | EVERYTHING
TIMER = _set("טיימר timer")                           # of a boiler, when one was said
WHOLE = _set("בית מכשירים house home devices things")   # "in the house", "all the devices": nothing special was meant
SWITCHES = _set("מתג מתגים switches")

MODE = _dict(cool="קירור cool cooling cold", heat="חימום heat heating hot", dry="ייבוש יבש dry drying")
MODE_OF_AC = _dict(cool="קר", heat="חם")             # only next to a word for an AC
FAN = _set("מאוורר מאורר אוורור fan")
SPEED = _dict(low="חלש נמוך low", medium="בינוני medium", high="חזק גבוה high")
AUTO = _set("אוטומטי אוטומט auto automatic")
DEGREES = _set("מעלות מעלה degrees degree")

HOUR, HOURS, TWO_HOURS, MINUTES = _set("שעה hour"), _set("שעות hours"), _set("שעתיים"), _set("דקה דקות minute minutes min")
HALF, QUARTER = _set("חצי half"), _set("רבע quarter")
UNITS = _dict(**{f"n{n}": words for n, words in enumerate((
    "אחת אחד one", "שתיים שתים שניים two", "שלוש שלושה three", "ארבע ארבעה four", "חמש חמישה five", "שש שישה six", "שבע שבעה seven",
    "שמונה eight", "תשע תשעה nine"), 1)})
TEENS = _dict(**{f"n{n}": word for n, word in enumerate(
    "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)})
TENS = _dict(n20="עשרים twenty", n30="שלושים thirty", n40="ארבעים forty", n50="חמישים fifty", n60="שישים sixty", n90="תשעים ninety")
TEN = _set("עשר עשרה")

NOT = _set("אל לא בלי dont not never without")
EXCEPT = _set("חוץ מלבד למעט except but")
LATER = _set("מחר מחרתיים היום שקיעה זריחה מוצאי עד כאשר אם אחרי לפני בעוד עוד תוך "
             "tomorrow tonight today at until till if after before later daily sunset sunrise noon midnight morning evening am pm oclock "
             "monday tuesday wednesday thursday friday saturday sunday weekday weekdays weekend")
LATER_AS_IS = _set("בלילה הלילה בערב הערב בבוקר הבוקר בצהריים הצהריים בשבת השבת בחג החג ביום יום בשעה ימים כשאני כשה")   # without the first letter it may be a name: "מנורת לילה"
BOTH = _set("בשני בשתי באחד")
PREPOSITIONS_OF_A_WAIT = _set("עוד בעוד אחרי תוך in after within")

NO = _set("לא ביטול בטל תבטל עזוב עזבי תעזוב כלום no cancel nothing never stop")
FILLERS = _set("את של נא בבקשה לי לנו תודה רגע עכשיו כרגע אפשר יכול יכולה תוכל תוכלי אתה אני רוצה צריך צריכה היי הי שלום עם על גם אז טוב אוקי אוקיי "
               "ה ו ב ל מ ש מצב כבר בחדרים תגיד תגידי תראה תראי תספר תספרי נגיד "
               "the my please can could would you i want need to in of for with and hey hi hello now just thanks is it me us mode so tell show say")
IN_A_NAME = _set("של עם את the my of with and in")   # said or not, it is the same name

WHAT = _set("מה איזה איזו אילו what whats which")
WHEN = _set("מתי when whens")
QUESTION = WHAT | WHEN | _set("האם כמה איך is are how does do did will")
STATE = _set("מצב status state")
WHY = _set("למה מדוע why")
HOW_MUCH = _set("כמה how")
WARMTH = _set("טמפרטורה temperature")
HOW_LONG = _set("זמן long left")
IS = {**_dict(on="דולק דולקת דולקים דולקות דלוק דלוקה דלוקים דלוקות פועל פועלת פועלים פועלות עובד עובדת עובדים עובדות פעיל פעילים on running",
              off="כבוי כבויה כבויים כבויות off", open="פתוח פתוחה פתוחים open", close="סגור סגורה סגורים closed")}
BECOMES = _dict(on="נדלק נדלקת נדלקים נדלקות יידלק ידלק תידלק יידלקו ידלקו יופעל תופעל מופעל דולק פועל on", off="נכבה נכבית נכבים נכבות ייכבה יכבה תיכבה ייכבו יכבו כבה off",
                open="נפתח נפתחים ייפתח יפתח open opens", close="נסגר נסגרים ייסגר יסגר close closes")
UNTIL = {"עד", "until", "till"}
IN_A_QUESTION = _set("יש הוא היא הם הן נשאר נשארו עוד עד ישאר יישאר היום today be been there still until does do did will how האם איך כמה איזה איזו אילו מצב הבא הבאה next זה")

FIRST_LETTERS = "ושהבלמכ"


def split(text):
    """The words of a sentence or of a name, all written one way. A first letter on a number is a word of its own."""
    text = re.sub(r"['\"`´’‘“”׳״]", "", text.lower()).replace("־", " ").replace("a/c", "ac").replace("°", " degrees ")
    text = re.sub("[֑-ׇ]", "", text)
    text = re.sub(r"(?<!\d)½|(?<![\d/])1/2(?= (?:an? )?hour)", " half ", text)      # as phones write it
    words = " ".join(_squeeze(w) for w in re.findall(r"\d+(?:[:.]\d+)?|%|[א-ת]+|[^\W\d_א-ת]+", text) if w not in ("a", "an"))
    for pattern, to in PHRASES:
        words = pattern.sub(to, words)
    return words.split()


def _forms(word):
    """The word, and what is left of it without "the", "in", "to" and the like, which Hebrew writes as its first letters"""
    if word in EVERYTHING:
        return {word}
    found = {word}
    while word[0] in FIRST_LETTERS and len(word) > 2:
        word = word[1:]
        found.add(word)
    return found | {w[:-1] + "ה" for w in found if len(w) > 3 and w[-1] == "ת"}   # "מנורת סלון" is "מנורה בסלון"


def _name_forms(word):
    """In a name, only "the" may be left out"""
    found = {word} | ({word[1:]} if word[0] == "ה" and len(word) > 2 else set())
    return found | {w[:-1] + "ה" for w in found if len(w) > 3 and w[-1] == "ת"}


def _name_words(name):
    words = split(name)
    return [w for w in words if w not in IN_A_NAME] or words


class Sentence:
    def __init__(self, words, home, among=None, about_rooms=False):
        """`about_rooms`: what is called like a room is the room, and not a light with the same name"""
        self.words, self.home = words, home
        self.forms = [_forms(w) for w in words]
        self.things = [t for t in home.things if among is None or t.id in among]
        self.used = set()
        self.settings, self.minutes, self.later, self.unclear, self.wrong_degrees = {}, None, False, False, False
        self.rooms_at = self._find_rooms()
        self.family_at = {n: f for n in range(len(words)) if (f := self._in(n, FAMILY)) and any(t.family == f for t in home.things)}
        self.every_at = [n for n in range(len(words)) if self._in(n, EVERY)]
        self.about_rooms = about_rooms or bool(self.every_at)
        self.named = self._find_names()
        self.in_names = {n for at in self.named for n in at}
        self.rooms = frozenset(room for at, rooms in self.rooms_at.items() if not at <= self.in_names for room in rooms)
        self.families = frozenset(f for n, f in self.family_at.items() if n not in self.in_names)
        self.every = any(n not in self.in_names for n in self.every_at)
        said = [self._word(n) for n in self.family_at if n not in self.in_names]
        self.many = any(MANY & forms for forms in said)
        self.together = any(TOGETHER & forms for forms in said)
        self.use(self.in_names, self.family_at, self.every_at, *self.rooms_at)
        if BOILER in self.families:
            self.use([n for n in range(len(words)) if self._in(n, TIMER)])

    def _word(self, n):
        return self.forms[n]

    def _in(self, n, words):
        """What a dictionary has for this word, or whether a set has it"""
        found = [w for w in sorted(self.forms[n], key=len, reverse=True) if w in words]
        return (words[found[0]] if isinstance(words, dict) else True) if found else None

    def use(self, *places):
        for place in places:
            self.used.update([place] if isinstance(place, int) else place)

    def rest(self):
        """The places of the words that nothing explains yet"""
        return [n for n in range(len(self.words)) if n not in self.used and not self._in(n, FILLERS | WHOLE)]

    # --- rooms and names ---

    def _find_rooms(self):
        """{places: [rooms]}, without a room whose words are inside a longer one's"""
        found = {}
        for room, names in self.home.rooms.items():
            for name in names:
                words = [_name_forms(w) for w in _name_words(name)]
                for start in range(len(self.words) - len(words) + 1):
                    if all(self.forms[start + n] & w for n, w in enumerate(words)):
                        at = found.setdefault(frozenset(range(start, start + len(words))), [])
                        at.extend([] if room in at else [room])
        return {at: rooms for at, rooms in found.items() if not any(at < other for other in found)}

    def _find_names(self):
        """{places: [things]} of the things whose whole name was said, in any order"""
        found = {}
        for thing in self.things:
            at = max((self._where(_name_words(name)) for name in thing.names), key=len)
            if at:
                found.setdefault(at, []).append(thing)
        found = {at: things for at, things in found.items() if not any(at < other for other in found)}
        # "The shutter" is any shutter, also when one of them is called only that; "the shutter in the study" may be that one
        if not self.rooms_at:
            found = {at: things for at, things in found.items() if not at <= set(self.family_at) or any(t.is_group for t in things)}
        # Something else was said to be of another kind: "the AC in the living room" isn't a light that is called "Living room"
        kept = {}
        for at, things in found.items():
            others = {f for n, f in self.family_at.items() if n not in at}
            if things := [t for t in things if not others or t.family in others]:
                kept[at] = things
        rooms = {at for at in kept if any(at <= room for room in self.rooms_at)}
        if self.about_rooms or len(rooms) < len(kept) or any(n not in at for at in rooms for n in self.family_at):
            kept = {at: things for at, things in kept.items() if at not in rooms}
        return kept

    def _where(self, words):
        """Side by side if they are, else anywhere"""
        wanted = [_name_forms(w) for w in words]
        for start in range(len(self.words) - len(wanted) + 1):
            if all(self.forms[start + n] & w for n, w in enumerate(wanted)):
                return frozenset(range(start, start + len(wanted)))
        at = []
        for w in wanted:
            place = next((n for n, forms in enumerate(self.forms) if n not in at and forms & w), None)
            if place is None:
                return frozenset()
            at.append(place)
        return frozenset(at)

    def is_only(self, name):
        """Whether the sentence is this name and nothing else"""
        said, wanted = [n for n in range(len(self.words)) if not self._in(n, FILLERS)], _name_words(name)
        return len(said) == len(wanted) and all(self.forms[n] & _name_forms(w) for n, w in zip(said, wanted))

    # --- numbers, times and settings ---

    def _numbers(self):
        """{first place: (number, the place after it)}, of those that aren't part of a name"""
        found, n = {}, 0
        while n < len(self.words):
            value, end = self._number(n)
            if value is not None and n not in self.in_names:
                found[n] = value, end
            n = max(end, n + 1)
        return found

    def _number(self, n):
        word, digit = self.words[n], lambda at: int(found[1:]) if at < len(self.words) and (found := self._in(at, UNITS)) else None
        after = self.words[n + 1] if n + 1 < len(self.words) else ""      # "for", "at" and the like begin another number
        if word.isdigit():
            return int(word), n + 1
        if teen := self._in(n, TEENS):
            return int(teen[1:]), n + 1
        if tens := self._in(n, TENS):
            more = digit(n + 1) if after.removeprefix("ו") in UNITS else None
            return int(tens[1:]) + (more or 0), n + (2 if more else 1)
        if self._in(n, TEN):
            return 10, n + 1
        if (one := digit(n)) is None:
            return None, n
        if after in TEN:
            return 10 + one, n + 2
        return one, n + 1

    def read_time(self):
        """How long a boiler is on. Everything else about time is `later`: when, not how long."""
        numbers = self._numbers()
        self.later = self.later or any(":" in w for w in self.words) or any(
            n not in self.used and (self.words[n] in LATER_AS_IS or self._in(n, LATER)) for n in range(len(self.words)))
        for n in range(len(self.words)):
            if n in self.used or self.minutes is not None:
                continue
            minutes, end = self._length(n, numbers)
            if minutes is None:
                continue
            before = next((m for m in range(n - 1, -1, -1) if self.words[m] not in ("ב", "ל")), None)
            if (before is not None and self.words[before] in PREPOSITIONS_OF_A_WAIT) or self.words[n][0] == "ב" or (n and self.words[n - 1] == "ב"):
                self.later = True
            self.minutes = minutes
            self.use(range(n, end))
        return {n: v for n, v in numbers.items() if n not in self.used}

    def _length(self, n, numbers):
        """(minutes, the place after them), or (None, n)"""
        def at(place, words):
            return place < len(self.words) and place not in self.in_names and self._in(place, words)

        if n in numbers:
            value, end = numbers[n]
            if at(end, MINUTES):
                return value, end + 1
            if not at(end, HOURS | HOUR):
                return None, n
            minutes, end = value * 60, end + 1
        elif at(n, HALF | QUARTER) and at(n + 1, HOUR):
            return (30 if at(n, HALF) else 15), n + 2
        elif at(n, TWO_HOURS):
            minutes, end = 120, n + 1
        elif at(n, HOUR):
            minutes, end = 60, n + 1
            if end in numbers and not at(numbers[end][1], MINUTES):
                if numbers[end][0] != 1 or self.words[end].isdigit():
                    self.later = True                # "at the hour of 7"
                    return None, n
                end = numbers[end][1]                # "שעה אחת"
        else:
            return None, n
        more = end + 1 if at(end, {"and", "ו"}) else end
        bare = self.words[more].removeprefix("ו") if more < len(self.words) else ""    # "in an hour, for half an hour" is two lengths
        if at(more, HALF | QUARTER) and bare in HALF | QUARTER:
            return minutes + (30 if at(more, HALF) else 15), more + 1
        if more in numbers and (bare.isdigit() or bare in {*UNITS, *TEENS, *TENS, *TEN}) and at(numbers[more][1], MINUTES):
            return minutes + numbers[more][0], numbers[more][1] + 1
        return minutes, end

    def at_an_hour(self, numbers, degrees):
        """"בשש": an hour, unless it can be `degrees`. "In both rooms" is no hour."""
        return any(value <= 24 and not (degrees and value in TEMPERATURES) and self.words[n] not in BOTH
                   and (self.words[n][0] == "ב" or (n and self.words[n - 1] == "ב")) for n, (value, _) in numbers.items())

    def read_settings(self, numbers):
        """An AC's: "on 23", "heating", "fan high". `numbers` are those that aren't a length of time."""
        free = [n for n in range(len(self.words)) if n not in self.used]
        degrees = [n for n in free if self._in(n, DEGREES)]
        if len(numbers) == 1:
            (n, (value, end)), = numbers.items()
            if not degrees and (self.words[n][0] == "ב" or (n and self.words[n - 1] == "ב")):
                self.unclear = True                  # degrees, or an hour of the day
            elif value not in TEMPERATURES:
                self.wrong_degrees = True
            self.settings["temperature"] = value
            self.use(range(n, end), degrees)
        for n in free:
            if mode := self._in(n, MODE) or self._in(n, MODE_OF_AC):
                self.settings["mode"] = mode
                self.use(n)
        fans, autos = [n for n in free if self._in(n, FAN)], [n for n in free if self._in(n, AUTO)]
        speeds = [n for n in free if self._in(n, SPEED)]
        if speeds or (fans and autos):
            self.settings["fan"] = self._in(speeds[0], SPEED) if speeds else "auto"
        elif fans or autos:
            self.settings.setdefault("mode", "fan" if fans else "auto")
        self.use(fans, autos, speeds[:1])

    # --- the verb ---

    def verbs(self):
        found = {}
        for n, word in enumerate(self.words):
            if n in self.in_names:
                continue
            bare = word[1:] if word[0] in "וש" and word[1:] in VERBS else word
            if bare in VERBS and not (bare == "סגור" and self._first() != n):   # there it is "closed"
                found[n] = VERBS[bare]
        turned = {n: w for n, w in enumerate(self.words) if w in ("on", "off") and n not in self.in_names}
        if len(turned) > 1:                          # "turn off the light on the balcony"
            turned = {n: w for n, w in turned.items() if (n and self.words[n - 1] in TURN) or self.words[n + 1:n + 2] not in (["the"], ["my"])}
        self.use(found, [n for n, w in enumerate(self.words) if w in TURN or (w == "on" and n not in turned)], turned)
        verbs = [*found.values(), *turned.values()]
        return [v for v in verbs if v != SET] or verbs[:1]

    def _first(self):
        return next((n for n in range(len(self.words)) if not self._in(n, FILLERS)), None)

    # --- what it is about ---

    def in_rooms(self, things):
        """Those in the rooms that were said. One without a room may be there when its name says so."""
        if not self.rooms:
            return list(things)
        here = [t for t in things if t.area in self.rooms]
        return here or [t for t in things if t.area is None and any(self._says(t, words) for r in self.rooms for words in map(_name_words, self.home.rooms[r]))]

    @staticmethod
    def _says(thing, words):
        return any(all(any(_name_forms(w) & _name_forms(own) for own in _name_words(name)) for w in words) for name in thing.names)

    def partly(self, places, things):
        """The things whose name has all these words"""
        def has(thing):
            return any(all(any(self.forms[n] & _name_forms(own) for own in _name_words(name)) for n in places) for name in thing.names)
        return [t for t in things if has(t)]

    def guarded(self):
        """Whether an AC or a boiler may be meant"""
        kinds = {t.family for t in self.home.things}
        if kinds & set(GUARDED) and (self.every_at or any(self._in(n, SWITCHES) for n in range(len(self.words)))):
            return True
        if self.families & set(GUARDED) or any(t.family in GUARDED for things in self.named.values() for t in things):
            return True
        rooms = {f for names in self.home.rooms.values() for name in names for w in _name_words(name) for f in _name_forms(w)}
        names = {f for t in self.home.things if t.family in GUARDED for name in t.names for w in _name_words(name) for f in _name_forms(w) if len(f) > 2}
        return any(forms & (names - rooms - set(FILLERS)) for forms in self.forms)

    def lost(self, places=()):
        """It wasn't understood. Home Assistant's assistant may know better, unless it is about what it mustn't switch."""
        return Say("not_understood", " ".join(self.words[n] for n in places)) if self.guarded() else None


def given_back(found, text):
    """The words that weren't understood, as they were written"""
    if isinstance(found, Say) and found.why == "not_understood":
        written = {_squeeze(w): w for w in re.findall("[א-ת]+", text)}
        return replace(found, words=" ".join(written.get(w, w) for w in found.words.split()))
    return found


def dropped(words):
    """Whether it only says no"""
    return len(words) <= 3 and any(w in NO for w in words) and all(w in NO or w in FILLERS for w in words)


def reply(words, home, kept):
    """What it asks as the reply to `kept`. None when it is something new."""
    s = Sentence(words, home, kept.among)
    if kept.needs != "verb" and (s.verbs() or any(w in QUESTION for w in words)):
        return None
    return _reply(Sentence(words, home, kept.among), kept)


def is_question(words, home):
    s = _sentence(words, home)
    if any(w in QUESTION and n not in s.in_names for n, w in enumerate(words)):
        return True
    return any(w in IS and w not in ("on", "off", "open") and n not in s.in_names for n, w in enumerate(words)) and not s.verbs()


def command(words, home, on=False):
    """`on`: how long was said, so it is about turning on also without a word for it"""
    s = _sentence(words, home)
    return _command(s, s.verbs(), on=on)


def unknown(words, home):
    """The words of a command that nothing explains"""
    s = _sentence(words, home)
    s.verbs()
    return " ".join(words[n] for n in s.rest())


def _sentence(words, home):
    return Sentence(words, home, about_rooms=any(VERBS.get(w) in (COOL, HEAT) for w in words))


def _reply(s, kept):
    """The sentence completes what was asked before. None when it doesn't, and is something new."""
    verbs = s.verbs()
    s.settings.update(kept.settings)
    if kept.needs == "verb":
        if len(verbs) != 1 or s.rest():
            return None
        return _command(_among(s, kept), verbs)
    if kept.needs == "degrees":
        numbers = s.read_time()
        s.read_settings(numbers)
        return _command(_among(s, kept), [ON]) if "temperature" in s.settings and not s.rest() and not s.later else None
    whole = [t for t in s.things if kept.among and any(s.is_only(name) for name in t.names)]
    if len(whole) == 1:                              # "the lamp", of a lamp and a spotlight
        s.named = {frozenset(range(len(s.words))): whole}
        s.use(range(len(s.words)))
    asked_for = kept.families or {t.family for t in s.things}
    if not (s.named or s.rooms or s.every or s.families) and not s.partly(s.rest() or [0], s.things):
        return None
    s.families = s.families or (frozenset(asked_for) if kept.needs != "what" and not s.named else frozenset())
    s.rooms = s.rooms or kept.rooms
    s.minutes = kept.minutes
    s.every = s.every or kept.needs == "room" and bool(s.rooms or s.rest())
    return _command(s, [kept.verb], read=False)


def _among(s, kept):
    """What it is about was already known"""
    s.named = {frozenset([-n]): [t] for n, t in enumerate(s.things, 1)}
    s.minutes = kept.minutes
    return s


def _command(s, verbs, read=True, on=False):
    if read:
        numbers = s.read_time()
        ac = AC in s.families or bool({COOL, HEAT} & set(verbs)) or any(t.family == AC for things in s.named.values() for t in things)
        s.later = s.later or s.at_an_hour(numbers, ac)
        if ac:
            s.read_settings(numbers)
    target = s.named or s.families or s.rooms or s.every
    if not verbs:
        if s.later or not (s.named or s.families):
            return s.lost(s.rest())
        verbs = [ON] if s.settings or s.minutes or on else []
    if len(verbs) > 1:
        return Say("one") if target else s.lost()
    if target or s.partly(s.rest(), s.things) and s.rest():
        for words, why in ((NOT, "not"), (EXCEPT, "except")):
            if any(w in words and n not in s.in_names for n, w in enumerate(s.words)):
                return Say(why)
        if s.later:
            return Say("later")
    verb = verbs[0] if verbs else None
    if verb in (COOL, HEAT):                         # "heat the study" is its AC, "heat the boiler" isn't
        s.families = s.families or frozenset([AC] if not s.named and s.rooms else [])
        s.settings.update({"mode": verb} if s.families == {AC} or any(t.family == AC for things in s.named.values() for t in things) else {})
        verb = ON
    if s.minutes == 0:
        return Say("not_understood", "0")
    things = _targets(s, verb)
    if not isinstance(things, list):
        if isinstance(things, Ask) and verb is not None:
            families = {t.family for t in things.things} or things.kept.families
            if families and _fit(verb, families, s) is None:
                return s.lost() or Say("not_so")
            return replace(things, kept=replace(things.kept, settings=dict(s.settings), minutes=s.minutes))
        return things
    families = {t.family for t in things}
    if verb is None:
        return Ask(Kept("verb", None, among=tuple(t.id for t in things)), tuple(things))
    if (verb := _fit(verb, families, s)) is None:
        return s.lost() or Say("not_so")
    if verb == "degrees":
        return Ask(Kept("degrees", ON, among=tuple(t.id for t in things)), tuple(things))
    if s.settings and (families != {AC} or verb != ON) or s.minutes and (families != {BOILER} or verb != ON):
        if verb == OFF and (s.minutes or "temperature" in s.settings):
            return Say("later")                      # "turn the AC off at 23"
        return Say("one") if len(families) > 1 else Say("only_boiler") if s.minutes else Say("not_understood")
    if s.unclear:
        return Say("unclear", str(s.settings["temperature"]))
    if s.wrong_degrees:
        return Say("degrees")
    return Do(verb, tuple(things), dict(s.settings), s.minutes)


def _fit(verb, families, s):
    """What the verb means for these. Hebrew also "opens" and "closes" a light or an AC."""
    if families == {COVER}:
        return {OPEN: OPEN, RAISE: OPEN, CLOSE: CLOSE, LOWER: CLOSE, STOP: STOP}.get(verb)
    if COVER in families:
        return None
    if verb in (RAISE, LOWER):
        return (ON if "temperature" in s.settings or "fan" in s.settings else "degrees") if families == {AC} else None
    return {ON: ON, SET: ON, OPEN: ON, OFF: OFF, CLOSE: OFF, STOP: OFF}[verb]


def _targets(s, verb, asking=False):
    """[things], or what to answer instead. `asking`: a question is about all that it can be."""
    rest = s.rest()
    if len(s.families) > 1 and len(s.rooms) > 1:
        return Say("one")                            # which of them where?
    if s.named:
        if rest:
            return s.lost(rest)
        chosen = []
        for things in s.named.values():
            here = s.in_rooms(things) or [t for t in things if t.area is None]
            if not here:
                return Say("not_there")
            if len(here) > 1 and not s.every and not asking:
                return _which(s, verb, here)
            chosen += [t for t in here if t not in chosen]
        return chosen
    if not s.families:
        if rest:
            found = s.in_rooms(s.partly(rest, s.things))
            return s.lost(rest) if not found else found if len(found) == 1 or asking else _which(s, verb, found)
        if s.every and (verb == OFF or asking):
            return [t for t in s.in_rooms(s.things) if not t.is_group and t.family in WITH_EVERYTHING] or Say("not_there")
        if s.every or s.rooms:
            return Ask(Kept("what", verb, rooms=s.rooms))
        return s.lost()
    if len(s.families) > 1:
        found = []
        for family in FAMILIES:
            if family in s.families:
                one = _of_family(s, verb, family, rest, asking)
                if not isinstance(one, list):
                    return Say("one")
                found += one
        return found
    return _of_family(s, verb, *s.families, rest, asking)


def _of_family(s, verb, family, rest, asking):
    all_of_it = [t for t in s.things if t.family == family]
    if rest:
        found = s.in_rooms(s.partly(rest, all_of_it))
        if not found:
            return s.lost(rest)
        singles = [t for t in found if not t.is_group]
        return found if len(found) == 1 else singles if asking or s.every or s.many or s.together else _which(s, verb, found)
    found = s.in_rooms([t for t in all_of_it if not t.is_group])
    if not found and s.rooms:
        rooms = [names[0] for room, names in s.home.rooms.items() if room in s.rooms]
        areas = [t.area for t in all_of_it if not t.is_group]
        return Say("none_there", ", ".join(rooms), family, tuple(names[0] for room, names in s.home.rooms.items() if room in areas),
                   sum(area not in s.home.rooms for area in areas), others=family not in GUARDED)
    if not found:
        return Say("not_there") if family in GUARDED else None
    if len(found) == 1 or asking or s.every or (s.rooms and (s.many or s.together)):
        return found
    if not s.rooms:
        if s.many and verb in (OFF, CLOSE):
            return found
        if s.many or s.together or len(found) > MOST_CHOICES:
            return Ask(Kept("room", verb, s.families))
    return _which(s, verb, found)


def _which(s, verb, things):
    return Ask(Kept("which", verb, among=tuple(t.id for t in things)), tuple(things))


def _unanswered(s, things):
    """`things`: what _targets has instead of them"""
    return things if isinstance(things, Say) and things.why == "none_there" else s.lost(s.rest())


def question(words, home):
    s = Sentence(words, home, about_rooms=any(w in WHAT | HOW_MUCH | WARMTH for w in words))
    said = [n for n in range(len(words)) if n not in s.in_names]
    any_of = lambda some: [n for n in said if s._in(n, some)]   # noqa: E731
    if any(w in VERBS and VERBS[w] not in (OPEN, CLOSE, COOL) or w in WHY for w in words):
        return s.lost()
    when, how_long = any_of(WHEN), any_of(HOW_LONG)
    changes, states = [n for n in said if words[n] in BECOMES], [n for n in said if words[n] in IS]
    warmth, state = any_of(WARMTH) or (any_of(DEGREES | {"חם", "hot", "warm"}) if any_of(HOW_MUCH) else []), any_of(STATE)
    s.use(any_of(QUESTION), any_of(IN_A_QUESTION), [n for n in said if words[n] in TURN], when, how_long, changes, states, warmth, state)
    if when or how_long:
        to = BECOMES[words[changes[0]]] if changes else None
        until = [n for n, w in enumerate(words) if w in UNTIL]
        if how_long and not (until and changes) or until and any(n + 1 in when for n in until):
            to = OFF                                 # "how long is it still on", "until when"
        things = _targets(s, None, asking=True) if s.named or s.families or s.rest() or s.rooms else None
        return Look("when", tuple(things), to) if isinstance(things, list) else _unanswered(s, things)
    if warmth:
        s.families = frozenset([AC])
        things = _targets(s, None, asking=True) if any(t.family == AC for t in s.things) else None
        return Look("temperature", tuple(things)) if isinstance(things, list) else None
    if not states and not state and not (any_of(HOW_MUCH) and s.guarded()):   # "how much is the AC on"
        return s.lost(s.rest())
    to = IS[words[states[0]]] if states else None
    if not (s.named or s.families or s.rest()):
        families = (COVER,) if to in (OPEN, CLOSE) else (LIGHT, AC, BOILER, PLUG)
        return Look("list", tuple(t for t in s.in_rooms(s.things) if not t.is_group and t.family in families), to or ON)
    things = _targets(s, None, asking=True)
    if not isinstance(things, list):
        return _unanswered(s, things)
    if any_of(WHAT):
        inside = {m for t in things for m in t.members}
        things = [t for t in s.things if not t.is_group and (t in things or t.id in inside)] or things
    listed = to and len(things) > 1 and (any_of(WHAT) or s.many)
    return Look("list" if listed else "state", tuple(things), to)
