"""When a spoken sentence wants something done: "every day at six", "tomorrow evening for an hour", "until sunset".

understand() is what conversation.py asks. It takes the words about time out of the sentence, voice_rules.py says what the rest asks,
and together they are a timing. A sentence that says nothing about time is only voice_rules.py's, and is done now. The answers are
those of voice_rules.py, and
    Ask    with `needs` "hour", "part" (6:00 or 18:00), "end" (until when, of a sentence that broke off there), "often" (once or
           every week) or "yes" (all is known: read it back)
    Save   the reply was yes

A timing is saved only after a yes. A word about time that isn't understood stays in the sentence, and voice_rules.py stops there.
No Home Assistant here. voice_plan.py makes the timing itself.
"""

import re
from dataclasses import dataclass, replace

from . import voice_rules
from .voice_rules import (
    AC, BECOMES, BOILER, BOTH, CLOSE, COOL, DEGREES, FILLERS, FIRST_LETTERS, HALF, HEAT, HOUR, HOURS, IS, MINUTES, NO, OFF, ON, OPEN, QUARTER, QUESTION, STOP,
    TEENS, TEN, TENS, TURN, TWO_HOURS, UNITS, VERBS, Ask, Do, Kept, Say, Sentence, _dict, _set, split)

CLOCK, SUNSET, SUNRISE, WAIT = "clock", "sunset", "sunrise", "wait"
DAY = 1440
WEEK = "sun", "mon", "tue", "wed", "thu", "fri", "sat"
SHABBAT_EVE, SHABBAT, HOLIDAY_EVE, HOLIDAY = KINDS = "shabbat_eve", "shabbat", "holiday_eve", "holiday"
AS_WEEKDAY = {SHABBAT: "sat", SHABBAT_EVE: "fri"}
ONCE, EVERY = "once", "every"
MORNING, NOON, AFTERNOON, EVENING, NIGHT = "morning", "noon", "afternoon", "evening", "night"


@dataclass(frozen=True)
class At:
    base: str              # CLOCK, SUNSET, SUNRISE or WAIT
    minutes: int           # of the day, from the sun (less than 0 is before it), or from now
    sure: bool = True      # else it may also be 12 hours later: "at six"


@dataclass(frozen=True)
class When:
    at: At | None = None
    until: At | None = None
    minutes: int | None = None        # how long
    days: frozenset = frozenset()     # of WEEK, or of KINDS
    often: str | None = None          # ONCE or EVERY, when that was said or is clear
    offset: int | None = None         # days from today
    after_today: bool = False         # "next Friday", said on a Friday
    not_holy: bool = False
    part: str | None = None           # of the day, said without an hour
    tonight: bool = False
    wrong: str | None = None          # why it can't be a timing
    open_end: bool = False            # "and turn it off", and nothing after it


@dataclass(frozen=True)
class Save:
    kept: Kept


# --- words ---

YES = _set("כן בטח נכון אישור מאשר מאשרת אוקי בסדר סבבה שמור תשמור תשמרי לשמור yes ok okay sure yep yeah save confirm right correct")
ONLY = _set("רק בדיוק בעצם only just exactly sharp actually")
WEEKDAY = _dict(sun="ראשון sunday sundays", mon="שני monday mondays", tue="שלישי tuesday tuesdays", wed="רביעי wednesday wednesdays",
                thu="חמישי thursday thursdays", fri="שישי friday fridays", sat="saturday saturdays")
LETTER = dict(zip("אבגדהו", WEEK))
KIND = _dict(shabbat="שבת שבתות shabbat shabbats", holiday="חג חגים holiday holidays")
PLURAL = _set("שבתות shabbats חגים holidays ימי ימים sundays mondays tuesdays wednesdays thursdays fridays saturdays")
EVE, EVE_OF = _set("ערב ערבי"), _dict(shabbat_eve="שבת שבתות השבת", holiday_eve="חג חגים החג")
DAY_WORD = _set("יום ימי ימים")
EACH, TO, UNTIL = _set("כל every each"), _set("עד until till til to through thru"), _set("עד until till til")
AND = _set("ו and")
BUT = _set("חוץ מלבד למעט לא בלי ללא except not without but")
NEXT, COMING = _set("הבא הבאה next"), _set("הקרוב הקרובה this coming")
AT, FROM = _set("ב at עם with בזמן on"), _set("מ from בין between")
AFTER, BEFORE = _set("אחרי אחר after"), _set("לפני before")
FROM_NOW, FOR = _set("עוד בעוד in"), _set("ל for למשך")
SUN = _dict(sunset="שקיעה שקיעת sunset sundown", sunrise="זריחה זריחת sunrise sunup")
THE_SUN = _set("שמש השמש חמה החמה")
PART = _dict(morning="בוקר morning am", noon="צהריים noon", afternoon="אחהצ afternoon pm", evening="ערב evening", night="לילה night")
TWELVE = _set("חצות midnight")
SMALL = _dict(m5="חמישה five", m10="עשרה ten", m15="רבע quarter", m20="עשרים twenty", m25="twentyfive")
OCLOCK = _set("oclock")
THEM = _set("אותו אותה אותם אותן it them that then אז")
ONLY = _set("רק לא only just no")
CUT = _set("בשעה עד אחרי at until till after")      # the last word of a sentence that broke off
# "Make a timing that the light will turn on at six" is "turn on the light at six"
MAKE = _set("תעשה תעשי עשה עשי לעשות תקבע תקבעי קבע קבעי לקבוע תיצור תיצרי צור ליצור תכין תכיני להכין תוסיף תוסיפי הוסף להוסיף תגדיר תגדירי הגדר להגדיר make set create add")
TIMING = _set("תזמון תזמן תתזמן תתזמני לתזמן timing schedule")
TO_BE = _set("יהיה תהיה יהיו חדש that will should be new")
WISHED = {**IS, **BECOMES, **_dict(on="להידלק", off="להיכבות להכבות")}
PLAINLY = {ON: "תדליק", OFF: "תכבה", OPEN: "תפתח", CLOSE: "תסגור"}
OFTEN = [(ONCE, text.split()) for text in ("פעם אחת", "חד פעמי", "חד פעמית", "one time", "once")] + [
    (EVERY, text.split()) for text in ("פעם בשבוע", "כל שבוע", "once week", "every week", "each week", "weekly")]
OFTEN_IN_A_REPLY = [(ONCE, text.split()) for text in ("הפעם", "השבוע", "this time", "this week")] + [
    (EVERY, text.split()) for text in ("קבוע", "תמיד", "always", "regularly")]
DAILY = [text.split() for text in ("כל יום", "בכל יום", "כל הימים", "יום יום", "every day", "each day", "everyday", "daily")]
WORKDAYS = [text.split() for text in ("ימי חול", "בימי חול", "יום חול", "ביום חול", "every weekday", "on weekdays", "weekdays")]
OFFSET = [(2, text.split()) for text in ("the day after tomorrow", "day after tomorrow", "מחרתים", "למחרתים")] + [
    (1, ["מחר"]), (1, ["למחר"]), (1, ["tomorrow"]), (0, ["היום"]), (0, ["להיום"]), (0, ["today"])]

DAY_IN_A_RANGE = "|".join(sorted((*WEEKDAY, *KIND), key=len, reverse=True))
RANGES = [(re.compile(pattern), r"\1 עד \2") for pattern in (
    r"(?<![\d:.])(\d{1,2}(?:[:.]\d\d)?)\s*[-–—]\s*(\d{1,2}(?:[:.]\d\d)?)(?![\d:.])", r"(?<!\w)(ה?[א-ו])\s*[-–—]\s*(ה?[א-ו])(?!\w)",
    rf"(?<!\w)([במ]?(?:{DAY_IN_A_RANGE}))\s*[-–—]\s*({DAY_IN_A_RANGE})(?!\w)")]


def _words(text, home):
    text = re.sub(r"['\"`´’‘“”׳״]", "", text.lower())
    text = re.sub(r"(?<!\w)([ap])\.\s?m\b\.?", r"\1m", re.sub(r"(\d)([ap])\.\s?m\b\.?", r"\1 \2m", text))
    plain, ranges = split(text), text
    for pattern, to in RANGES:
        ranges = pattern.sub(to, ranges)
    ranges = split(ranges)

    def names(words):
        return sum(max(at) - min(at) < len(at) for at in Sentence(words, home).named)

    # "Light 1-2" is a name
    return plain if ranges != plain and names(ranges) < names(plain) else ranges


class _Times:
    """What a sentence says about time. `taken` are the places of the words that say it, and rest() are the others.
    `needs` is what was asked, when this is a reply; `off`: where "and turn it off" begins."""

    def __init__(self, words, home, needs=None, off=None):
        self.words, self.needs, self.off, self.taken = words, needs, len(words) if off is None else off, set()
        self.s = Sentence(words, home)
        self.s.in_names |= {n for at in self.s.rooms_at for n in at}
        self.numbers = self.s._numbers()
        self.days, self.out, self.often, self.offsets = [], [], set(), set()
        self.workdays = self.after_today = self.tonight = False
        self.clocks = []       # [[first place, place after it, At, "at" or "until", whether a part of the day was said]]
        self.minutes, self.part, self.wrong, self.unclear = None, None, None, None
        self._find_days()
        verbs = Sentence(self.rest(), home).verbs()
        self.ac = verbs != [OFF] and (AC in self.s.families or bool({COOL, HEAT} & set(verbs)) or any(
            t.family == AC for things in self.s.named.values() for t in things))
        self._find_sun()
        self._find_lengths()
        self._find_hours()
        self._find_parts()
        for n, word in enumerate(words):             # "only tomorrow", "exactly at six"
            if word in ONLY and self._free(n) and {n - 1, n + 1} & self.taken:
                self.taken.add(n)
        self.when = self._when()
        self.timing = bool(self.clocks or self.days or self.out or self.often or self.offsets or self.workdays or self.part or self.wrong)

    def rest(self):
        return [w for n, w in enumerate(self.words) if n not in self.taken]

    def is_all(self):
        """Whether the sentence says nothing else"""
        return all(w in FILLERS or w in ONLY for w in self.rest())

    # --- words ---

    def _free(self, n):
        return 0 <= n < len(self.words) and n not in self.taken and n not in self.s.in_names

    def _word(self, n):
        return self.words[n] if self._free(n) else ""

    def _at(self, n, words):
        """(the letters before it, the word or what a dictionary has for it), or None"""
        word = self._word(n)
        for cut in range(len(word)):
            if any(letter not in FIRST_LETTERS for letter in word[:cut]):
                return None
            if word[cut:] in words:
                return word[:cut], words[word[cut:]] if isinstance(words, dict) else word[cut:]
        return None

    def _phrase(self, n, phrases):
        """The first of [(meaning, words)] that begins here, and the place after it"""
        for meaning, words in phrases:
            if [self._word(n + k) for k in range(len(words))] == words:
                return meaning, n + len(words)
        return None

    def _take(self, start, end):
        self.taken.update(range(start, end))

    # --- days ---

    def _find_days(self):
        phrases = [*((EVERY + " day", w) for w in DAILY), *(("workdays", w) for w in WORKDAYS), *OFTEN, *OFFSET,
                   *(OFTEN_IN_A_REPLY if self.needs == "often" else ())]
        n = 0
        while n < len(self.words):
            start, n = n, n + 1
            if not self._free(start):
                continue
            if self._word(start) in BUT:
                first = start + 1
                while self._word(first) in ("מ", "ב", "on", "for", "from", "in", "not"):
                    first += 1
                if found := self._day_list(first, leaving_out=True):
                    self.out += found[0]
                    self._take(start - (self._word(start - 1) in ("אבל", "but")), found[2])
                    n = found[2]
                continue
            each = self._at(start, EACH)
            if found := self._day_list(start + 1 if each else start):
                days, many, end = found
                before = self._word(start - 1)
                self.often |= {EVERY} if each or many else set()
                if after := self._word(end) in NEXT | COMING:
                    self.after_today = self._word(end) in NEXT
                elif before in NEXT | COMING:
                    self.after_today = before in NEXT
                if after or before in NEXT | COMING:
                    self.often.add(ONCE)
                self.days += days
                start -= before in NEXT | COMING
                # "turn on the boiler on Friday", but not "turn the boiler on Friday"
                if self._word(start - 1) == "on" and any(w in ("on", "off") or w in VERBS for n, w in enumerate(self.words) if n != start - 1):
                    start -= 1
                self._take(start, end + after)
                n = end + after
            elif found := self._phrase(start, phrases):
                meaning, end = found
                if meaning == EVERY + " day":
                    self.days += WEEK
                elif meaning == "workdays":
                    self.workdays = True
                elif meaning in (ONCE, EVERY):
                    self.often.add(meaning)
                else:
                    self.offsets.add(meaning)
                self._take(start, end)
                n = end
            elif each and not each[0].strip("וב") and self._at(start + 1, PART) and self._at(start + 1, PART)[0] == "":
                self.days += WEEK                   # "every evening"; the evening itself is found later
                self._take(start, start + 1)

    def _day(self, n, listed=False, letters=False):
        """(the day, whether it is more than one, the letters before it, the place after it), or None"""
        if (eve := self._at(n, EVE)) and self._word(n + 1) in EVE_OF:
            return EVE_OF[self._word(n + 1)], self._word(n)[len(eve[0]):] != "ערב" or self._word(n + 1) in PLURAL, eve[0], n + 2
        if self._word(n) == "eve" and self._word(n + 1) == "of" and (kind := self._at(n + 2, KIND)):
            return f"{kind[1]}_eve", False, "", n + 3
        if kind := self._at(n, KIND):
            eves = self._word(n + 1) in ("eve", "eves")
            return f"{kind[1]}_eve" if eves else kind[1], self._word(n)[len(kind[0]):] in PLURAL or self._word(n + 1) == "eves", kind[0], n + 1 + eves
        if day := self._at(n, WEEKDAY):
            word = self._word(n)[len(day[0]):]
            # Alone, "ראשון" is also "first" and "שני" is also "two of"
            if word not in ("ראשון", "שני") or listed or (word == "ראשון" and day[0] == "ב"):
                return day[1], word in PLURAL, day[0], n + 1
        word = self._word(n)
        if letters and word in LETTER and not (word == "ב" and self._word(n + 1)[:1].isdigit()) and not (
                word == "ו" and self._word(n + 1) in LETTER):
            return LETTER[word], False, "", n + 1
        if letters and len(word) == 2 and word[0] in "וה" and word[1] in LETTER:
            return LETTER[word[1]], False, word[0], n + 1
        return None

    def _day_list(self, n, leaving_out=False):
        """([days], whether it is more than one, the place after them), or None"""
        def day_at(place, listed, letters):
            word = self._at(place, DAY_WORD)
            found = self._day(place + 1, True, True) if word else None
            return (*found[:2], word[0], found[3], True, self._word(place)[len(word[0]):] in PLURAL) if found else (
                *found, letters, False) if (found := self._day(place, listed, letters)) else None

        ranged = self._word(n + 1) in TO and day_at(n + 2, True, True)
        first = day_at(n, bool(ranged), bool(ranged))
        if not first:
            return None
        day, many, before, end, letters, more = first
        is_from = "מ" in before or self._word(n - 1) == "from"
        if self._word(n - 1) in AFTER | BEFORE | UNTIL | {"מוצאי", "במוצאי", "since"}:
            return None                             # "after Shabbat"
        days, many = [day], many or more
        while True:
            to = self._word(end) in TO and day_at(end + 1, True, letters)
            if to:
                a, b = (AS_WEEKDAY.get(d, d) for d in (days[-1], to[0]))
                if a not in WEEK or b not in WEEK:
                    return None
                days = days[:-1] + [WEEK[(WEEK.index(a) + k) % 7] for k in range((WEEK.index(b) - WEEK.index(a)) % 7 + 1)]
                end, many, is_from = to[3], True, False
                continue
            joined = self._word(end) in AND and not (letters and self._word(end) == "ו" and self._word(end + 1) not in LETTER and not day_at(end + 1, True, False))
            following = day_at(end + joined, True, letters)
            if not following:
                break
            days.append(following[0])
            end, many = following[3], True
        if is_from and not leaving_out:
            return None                             # "from Sunday": until when?
        if self._word(n - 1) == "from":
            self._take(n - 1, n)
        return days, many, end

    # --- the sun, and how long ---

    def _marker(self, n, prefix=""):
        """What a time is, by the letters or the word before it: ("at", "from", "until", "to" or None, the first place of it, whether
        the word "hour" was there)"""
        first, hour = n, False
        while not prefix and self._word(first - 1) in ("the", "ה"):
            first -= 1
        if not prefix and (word := self._at(first - 1, HOUR)) and self.words[first - 1][len(word[0]):] == "שעה":
            first, hour, prefix = first - 1, True, word[0]
        for letter, kind in (("ב", "at"), ("מ", "from"), ("ל", "to"), ("כ", "at")):
            if letter in prefix:
                return kind, first, hour
        word = self._word(first - 1)
        for words, kind in ((AT, "at"), (FROM, "from"), (UNTIL, "until"), ({"ל", "to"}, "to")):
            if word in words or word.removeprefix("ו") in words - {word}:
                return kind, first - 1, hour
        return ("and", first - 1, hour) if word in AND else (None, first, hour)

    def _add(self, start, end, at, kind, said_part=False):
        """A time, when there is a place for it. Until when it is, after "from 6" and after "and turn it off"."""
        last = self.clocks[-1] if self.clocks else None
        after_from = last and last[3] == "from" and all(w in FILLERS or self._part(n) for n, w in enumerate(self.words[last[1]:start], last[1]))
        if kind in ("to", "and"):
            if not after_from:
                return False
            kind = "until"
        elif start >= self.off:
            kind = "until"
        elif kind != "until":
            kind = "from" if kind == "from" else "at"
        if kind == "until" and at.base == WAIT:
            return False                            # "an hour from now" isn't an end
        if any((c[3] == "until") == (kind == "until") for c in self.clocks):
            return False
        self.clocks.append([start, end, at, kind, said_part])
        self._take(start, end)
        return True

    def _find_sun(self):
        for n in range(len(self.words)):
            if not (sun := self._at(n, SUN)):
                continue
            minutes, first, prefix = 0, n - (self._word(n - 1) == "the"), sun[0]
            by = self._word(first - 1)
            if by in AFTER | BEFORE:
                start = next((k for k in range(first - 1) if self._free(k) and self.s._length(k, self.numbers)[1] == first - 1 and self._length_at(k)), None)
                if start is None:
                    continue
                minutes, first = self.s._length(start, self.numbers)[0] * (-1 if by in BEFORE else 1), start
                prefix = "".join(c for c in self._prefix(start) if c in "במ")
            kind, begins, _ = self._marker(first, "" if prefix.strip("הו") == "" else prefix)
            self._add(begins, n + 1 + (self._word(n + 1) in THE_SUN), At(sun[1], minutes), kind or "at")

    def _prefix(self, n):
        """The letters before a number or a length"""
        found = [p for words in (UNITS, TENS, TEN, HOUR, HALF | QUARTER, TWO_HOURS) if (p := self._at(n, words))]
        return min(found, key=lambda p: len(p[0]))[0] if found else ""

    def _length_at(self, n):
        """(minutes, the place after them) of "for an hour", "two and a half hours". An hour of the day is None."""
        minutes, end = self.s._length(n, self.numbers)
        if minutes is None or not all(self._free(k) for k in range(n, end)):
            return None
        if (word := self._at(n, HOUR)) and self.words[n][len(word[0]):] == "שעה" and (set(word[0]) & set("במ") or self._word(n - 1) in UNTIL) and end > n + 1:
            return None                             # "at the hour of one"
        if self._prefix(n)[:1] == "ו" or self._word(n - 1) == "ו":
            if any(self._free(k) and (hour := self._hour(k)) and hour[1] == n - (self._word(n - 1) == "ו") for k in range(max(0, n - 3), n)):
                return None                         # "six and ten minutes"
        if minutes < 30 and (hour := self._hour(end + (self._word(end) in ("ל", "to")))) and (
                self._word(end) in ("ל", "to") or self._prefix(end) == "ל") and not self._is_unit(hour[1]):
            return None                             # "ten minutes to six"
        return minutes, end

    def _find_lengths(self):
        for n in range(len(self.words)):
            if not self._free(n) or not (found := self._length_at(n)):
                continue
            minutes, end = found
            prefix, before = self._prefix(n), self._word(n - 1)
            if set(prefix) & set("במכ") or before in ("ב", "מ", "תוך", "בתוך", "within", "at", "from") or self._word(end) in AFTER | BEFORE:
                continue
            if before in EACH:
                self.wrong = "later"                # "every hour"
                continue
            by = before.removeprefix("ו") if before != "ו" else before
            now = self._word(end) == "מעכשיו" or [self._word(end), self._word(end + 1)] == ["from", "now"]
            if n >= self.off and by in AFTER | FROM_NOW:
                by = "for"
            if by in AFTER | FROM_NOW or now:
                if self._add(n - (by in AFTER | FROM_NOW), end, At(WAIT, minutes), "at"):
                    self._take(end, end + (0 if not now else 1 if self._word(end) == "מעכשיו" else 2))
            elif self.minutes is None:
                self.minutes = minutes
                self._take(n - (before in FOR or by == "for"), end)

    # --- hours ---

    def _is_unit(self, n):
        return bool(self._at(n, HOURS | HOUR | MINUTES))

    def _hour(self, n):
        """(0 to 24, the place after it), or None"""
        word, after = self._word(n), self._word(n + 1)
        if word.isdigit():
            return (int(word), n + 1) if int(word) <= 24 else None
        if (tens := self._at(n, TENS)) and tens[1] == "n20":
            more = int(UNITS[after.removeprefix("ו")][1:]) if after and after.removeprefix("ו") in UNITS else 0
            return (20 + more, n + (2 if more else 1)) if more <= 4 else None
        if self._at(n, TEN):
            return 10, n + 1
        if teen := self._at(n, TEENS):
            return int(teen[1][1:]), n + 1
        if unit := self._at(n, UNITS):
            return (10 + int(unit[1][1:]), n + 2) if after in TEN else (int(unit[1][1:]), n + 1)
        return None

    def _minutes_after(self, n):
        """(minutes, the place after them) of "and a quarter", "and ten minutes", "thirty"; (0, n) when there are none"""
        word, joined = self._word(n), False
        if word in AND:
            word, joined, start = self._word(n + 1), True, n + 1
        elif len(word) > 1 and word[0] == "ו":
            word, joined, start = word[1:], True, n
        else:
            start = n
        after = self._word(start + 1)
        if joined and word in HALF | QUARTER and not self._at(start + 1, HOUR):
            return (30 if word in HALF else 15), start + 1
        if word.isdigit():
            value, end = int(word) if len(word) == 2 or joined else 0, start + 1
        elif word in TENS:
            more = int(UNITS[after.removeprefix("ו")][1:]) if after and after.removeprefix("ו") in UNITS else 0
            value, end = int(TENS[word][1:]) + more, start + (2 if more else 1)
        elif word in TEN or word in TEENS:
            value, end = 10 if word in TEN else int(TEENS[word][1:]), start + 1
        elif joined and word in UNITS:
            value, end = int(UNITS[word][1:]), start + 1
        else:
            return 0, n
        if not 0 < value < 60 or self._at(end, HOURS | HOUR | DEGREES) or end - 1 in self.s.in_names:
            return 0, n
        if self._at(end, MINUTES):
            return (value, end + 1) if joined else (0, n)
        return (value, end) if value % 5 == 0 or not joined and word in TENS else (0, n)

    def _clock(self, n, kind):
        """(minutes of the day, whether that is sure, the place after it, whether it can be nothing but a time), or None"""
        word = self._word(n)
        if midnight := self._at(n, TWELVE):
            return 0, True, n + 1, midnight[0] in ("", "ב", "ל", "מ", "ו")
        if written := re.fullmatch(r"(\d+)[:.](\d\d)", word):
            h, m = map(int, written.groups())
            if h > 24 or m > 59 or (h == 24 and m) or (":" not in word and (not kind or self._at(n + 1, DEGREES))):
                return None
            return h % 24 * 60 + m, h == 0 or h >= 12 or word[0] == "0", n + 1, ":" in word
        small = self._at(n, SMALL) or (("", f"m{word}") if word in ("5", "10", "15", "20", "25") else None)
        half = self._at(n, HALF)
        by = n + 1 + bool(self._at(n + 1, MINUTES))
        sure_words = self._at(n, QUARTER) or half
        if (small or half) and kind != "from" and (kind or sure_words):
            minutes, past = 30 if half else int(small[1][1:]), self._word(by) == "past"
            if past or (not half and (self._word(by) in ("ל", "to") or (self._at(by, {**UNITS, **dict.fromkeys(TEN, "n10")}) or [""])[0] == "ל")):
                hour = self._hour(by + (self._word(by) in ("ל", "to", "past")))
                if hour and 0 < hour[0] and not self._is_unit(hour[1]):
                    total = (hour[0] * 60 + (minutes if past else -minutes)) % DAY
                    return total, hour[0] > 12, hour[1], bool(sure_words)
        if not (hour := self._hour(n)) or self._is_unit(hour[1]) or self._at(hour[1], DEGREES):
            return None
        minutes, end = self._minutes_after(hour[1])
        return hour[0] % 24 * 60 + minutes, hour[0] == 0 or hour[0] > 12, end, False

    def _find_hours(self):
        n = -1
        while (n := n + 1) < len(self.words):
            if not self._free(n):
                continue
            prefix = self._prefix_of_hour(n)
            kind, first, hour_said = self._marker(n, prefix)
            found = self._clock(n, kind)
            if not found:
                continue
            minutes, sure, end, clear = found
            if self._word(end) in OCLOCK:
                self._take(end, end + 1)
                end, clear = end + 1, True
            part = self._part_after(end)
            clear = clear or hour_said or bool(part)
            midnight = bool(self._at(end - 1, TWELVE)) or self.words[n].startswith("24")
            if self.words[n] in BOTH and end == n + 1 and not part:
                continue                            # "in both rooms"
            if kind == "at" and not clear and self.ac and 16 <= minutes / 60 <= 24 and not minutes % 60 and not self.words[n].startswith("0"):
                self.unclear = str(minutes // 60)   # degrees, or an hour?
                continue
            if kind is None or kind == "and" and not (self.clocks and self.clocks[-1][3] == "from"):
                if not clear and self.needs not in ("hour", "part", "end", "yes"):
                    continue
                kind, first = "at", first if hour_said else n
            if kind == "to" and clear and not (self.clocks and self.clocks[-1][3] == "from"):
                kind = "at"
            at = At(CLOCK, minutes, sure)
            if part:
                at = _in_part(at, part[0])
            if self._add(first, end, at, kind, bool(part)):
                self.tonight = self.tonight or midnight and self.clocks[-1][3] != "until"
                if part:
                    self._check(minutes, part[0])
                    self._take(end, part[1])
                    self.tonight = self.tonight or part[0] == NIGHT
                    self._this(part[1] - 1)
                n = end - 1

    def _prefix_of_hour(self, n):
        found = [p for words in (UNITS, TENS, TEN, SMALL, HALF, TWELVE) if (p := self._at(n, words))]
        return min(found, key=lambda p: len(p[0]))[0] if found else ""

    # --- parts of the day ---

    def _part(self, n):
        """(the part of the day, the place after it), or None"""
        word, after = self._word(n), self._word(n + 1)
        if word in AFTER | BEFORE and _bare(after) == "צהרים":
            return (AFTERNOON if word in AFTER else MORNING), n + 2
        if word == "לפנות" and _bare(after) in ("בוקר", "ערב"):
            return (MORNING if _bare(after) == "בוקר" else EVENING), n + 2
        if word in ("tonight", "לפנהצ"):
            return (NIGHT if word == "tonight" else MORNING), n + 1
        found = self._at(n, PART)
        if not found or self._word(n - 1) in AFTER | BEFORE:
            return None
        return found[1], n + 1

    def _part_after(self, n):
        """Skipping "in the\""""
        for _ in range(3):
            if found := self._part(n):
                return found
            if self._word(n) not in ("ב", "ה", "in", "at", "the", "this"):
                return None
            n += 1
        return None

    def _this(self, n):
        """"הערב", "tonight" and "this evening" are also today"""
        if self.words[n] in ("הערב", "הלילה", "הבוקר", "tonight") or (self.words[n - 1] == "this" and n):
            self.offsets.add(0)
            self.taken.update([n - 1] if self.words[n - 1] == "this" and n else [])

    def _check(self, minutes, part):
        if part == MORNING and minutes >= 780:
            self.wrong = "later"                    # "18:00 in the morning"

    def _find_parts(self):
        for n in range(len(self.words)):
            if not self._free(n) or not (found := self._part(n)):
                continue
            part, end = found
            start = next((c for c in self.clocks if c[3] != "until"), None)
            if start and start[2].base == CLOCK:
                if start[4] and _in_part(start[2], part) != start[2]:
                    continue
                self._check(start[2].minutes, part)
                start[2], start[4] = _in_part(start[2], part), True
            elif part == NOON and self._word(n - 1) in UNTIL | {"from"}:
                self._add(n - 1, end, At(CLOCK, 720), "until" if self._word(n - 1) in UNTIL else "from")
            elif self._word(n - 1) in UNTIL | FROM or self._at(n, PART) and set(self._at(n, PART)[0]) & set("מל"):
                continue                            # "until the evening"
            elif part == NOON and not start:
                self._add(n, end, At(CLOCK, 720), "at")
            elif not start:
                if self.part not in (None, part):
                    continue
                self.part = part
            self.tonight = self.tonight or part == NIGHT
            self._take(n - (self._word(n - 1) in ("at", "ב")), end)
            self._this(end - 1)

    # --- all of it ---

    def _when(self):
        days, out, wrong, not_holy, often = set(self.days), set(self.out), self.wrong, self.workdays, set(self.often)
        if self.workdays:
            days |= set(WEEK)
        if days & set(KINDS) and days & set(WEEK):
            days = {AS_WEEKDAY.get(d, d) for d in days}
            wrong = "days" if days & set(KINDS) else wrong
        if out:
            days = days or set(WEEK)
            not_holy = not_holy or {SHABBAT, HOLIDAY} <= out
            left_out = {AS_WEEKDAY.get(d, d) for d in out - ({SHABBAT, HOLIDAY} if {SHABBAT, HOLIDAY} <= out else set())}
            wrong = "days" if left_out & set(KINDS) or days & set(KINDS) or not days - left_out else wrong
            days -= left_out
            often.add(EVERY)
        if len(days) > 1 or days & {HOLIDAY, HOLIDAY_EVE}:
            often.add(EVERY)
        at, until = (next((c[2] for c in self.clocks if (c[3] == "until") == last), None) for last in (False, True))
        if len(often) > 1 or len(self.offsets) > 1 or (self.offsets and (days or often == {EVERY})):
            wrong = "days"
        if at and at.base == WAIT and (days or self.offsets or often == {EVERY} or until and not until.sure):
            wrong = "later"
        return When(at, until, self.minutes, frozenset(days), next(iter(often), None), next(iter(self.offsets), None), self.after_today, not_holy,
                    self.part, self.tonight, wrong)


def _bare(word):
    return word.removeprefix("ה")


def _in_part(at, part):
    """The hour that was meant by "6 in the evening" """
    hour, minutes = at.minutes // 60, at.minutes
    if at.base != CLOCK or hour > 12 or hour == 0:
        return at
    if hour == 12:
        minutes -= 720 if part in (MORNING, NIGHT, EVENING) else 0
    elif part in (AFTERNOON, EVENING) or (part == NOON and hour < 10) or (part == NIGHT and hour > 5):
        minutes += 720
    return At(CLOCK, minutes)


def _times(words, home, needs=None):
    """With "and turn it off at 8" as the end of the timing, when that part says nothing else"""
    if needs == "end":
        found = _Times(words, home, needs, 0)
        found.taken |= {n for n, w in enumerate(words) if w in THEM | TURN or WISHED.get(_bare_verb(w)) == OFF or VERBS.get(_bare_verb(w)) == OFF}
        return found
    if off := _second_off(words):
        found = _Times(words, home, needs, off)
        ended = found.when.until is not None or found.minutes is not None
        if ended or not found.taken & set(range(off, len(words))):
            said = {form for w in words[:off] for form in voice_rules._forms(w)}
            left = [n for n in range(off, len(words)) if n not in found.taken]
            if all(words[n] in FILLERS | THEM | TURN | {"off", "ו"} or VERBS.get(words[n].removeprefix("ו")) == OFF
                   or not ended and words[n] in CUT or said & voice_rules._forms(words[n]) for n in left):
                found.taken.update(left)
                found.when = replace(found.when, open_end=not ended)
                return found
    found = _Times(words, home, needs)
    last = next((n for n in range(len(words) - 1, -1, -1) if words[n] not in FILLERS), 0)
    if found.when.at and not found.when.until and found.minutes is None and words[last].removeprefix("ו") in UNTIL and last not in found.taken:
        found.taken.add(last)
        found.when = replace(found.when, open_end=True)
    return found


def _bare_verb(word):
    """Without the letters of "and" and "that" before it"""
    while word[0] in "וש" and len(word) > 2 and word not in WISHED and word not in VERBS:
        word = word[1:]
    return word


def _plainly(words, home):
    """(the words with "will turn on" as "turn on", whether a timing was asked for in so many words)"""
    names = Sentence(words, home).in_names
    at = next((n for n, w in enumerate(words) if w in TIMING and n not in names), None)
    before = set(words[:at]) if at is not None else set()
    asked = at is not None and before <= FILLERS | MAKE and (bool(before & MAKE) or not set(words) & QUESTION)
    if not asked and set(words) & QUESTION:
        return words, False
    said, on, since = [], False, None
    for n, word in enumerate(words):
        if n in names:
            said.append(word)
            continue
        if asked and (word in TO_BE or n <= at and word in MAKE | TIMING):
            continue
        word = word[1:] if asked and word in ("שכל", "שבכל") else word
        bare = _bare_verb(word)
        verb = WISHED.get(bare) if word not in ("on", "off", "open", "close") else None
        # Without "a timing", only what will be: "the light turned on" asks for nothing
        if verb and (asked or bare not in VERBS and bare in BECOMES and (verb == OFF if on else bare[0] in "ית")):
            word = ("ו" if word[0] == "ו" else "") + PLAINLY[verb]
        does = VERBS.get(_bare_verb(word)) if word != "off" else None
        if does == OFF and on and since is not None and word[0] != "ו":     # "... and at ten turn it off"
            said[since:] = ["ותכבה", said[since][1:], *said[since + 1:]]
            continue
        on = on or word == "on" or does == ON
        since = len(said) if on and word.startswith(("וב", "ואחרי")) and does is None else since
        said.append(word)
    return said, asked


def _second_off(words):
    """Where "and turn it off" begins, after something was turned on"""
    on = next((n for n, w in enumerate(words) if w == "on" or VERBS.get(w) in (ON, COOL, HEAT, voice_rules.SET)), None)
    if on is None:
        return None
    for n in range(on + 1, len(words)):
        if words[n] != "off" and VERBS.get(words[n].removeprefix("ו")) == OFF:
            return n - (words[n - 1] in AND)
        if words[n] == "off":
            return next((k for k in range(n - 1, on, -1) if words[k] in ("and", "then")), None)
    return None


# --- a sentence ---

def understand(text, home, kept=None):
    """`kept`: from the last answer in this conversation, when that was an Ask"""
    return voice_rules.given_back(_understand(_words(text, home), home, kept), text)


def _understand(words, home, kept):
    if not words:
        return None
    if kept and (found := _replied(words, home, kept)):
        return found
    found = _new(words, home)
    if kept and kept.needs == "yes" and (found is None or isinstance(found, Say) and found.why == "not_understood") and any(w in YES | NO for w in words):
        return Say("not_saved")
    return found


def _new(words, home):
    plain, asked = _plainly(words, home)
    if not asked and voice_rules.is_question(words, home):
        return voice_rules.question(words, home)
    times = _times(plain, home)
    how_long = times.when.until is not None or times.when.minutes is not None
    if times.timing or asked:
        found = _timed(voice_rules.command(times.rest(), home, on=how_long), times.when, home)
    else:
        found = voice_rules.command(words, home)
    if found is None and asked:                     # Home Assistant's own assistant makes no timings
        unknown = voice_rules.unknown(times.rest(), home)
        return Say("not_understood", unknown) if unknown else Say("which_timing")
    return Say("unclear", times.unclear) if times.unclear and found == Say("later") else found


def _replied(words, home, kept):
    """What it is as a reply. None when it is something new."""
    if voice_rules.dropped(words):
        return Say("dropped")
    if kept.do is None:                             # which device, which room
        times = _times(words, home) if kept.needs != "degrees" else None
        if times is None or not times.timing:
            found, when = voice_rules.reply(words, home, kept), kept.when
        else:
            found, when = voice_rules.reply(times.rest(), home, kept), _merged(kept.when, times.when, kept.needs) if kept.when else times.when
        return _timed(found, when, home) if when else found
    if kept.needs == "yes":
        if any(w in YES for w in words) and all(w in YES or w in FILLERS for w in words):
            return Save(kept)
        words = words[next((n for n, w in enumerate(words) if w not in NO), 0):] if words[1:2] and words[1] not in KIND else words
    times = _times(words, home, kept.needs)
    if not times.is_all() or not (times.timing or times.minutes is not None):
        return _fewer(words, home, kept)
    return _next(kept.do, _merged(kept.when, times.when, kept.needs))


def _fewer(words, home, kept):
    """ "Only the spotlight", of a timing for several. None when it isn't that."""
    if len(kept.do.things) < 2:
        return None
    asked = Kept("which", kept.verb, among=tuple(t.id for t in kept.do.things))
    found = voice_rules.reply([w for w in words if w not in ONLY], home, asked)
    return _next(replace(kept.do, things=_grouped(found.things, home)), kept.when) if isinstance(found, Do) else None


def _merged(old, new, needs):
    """What was said before, with what the reply adds or changes"""
    at, part, until = new.at or old.at, new.part or (old.part if new.at else None), new.until
    if until and not until.sure and new.part and not new.at:
        until = _in_part(until, new.part)           # "in the evening, at eight"
    if needs == "part" and new.at and new.at.minutes in (0, 720) and new.at.sure and old.at.minutes % 720 < 60:
        at = At(CLOCK, old.at.minutes % 720 + new.at.minutes)       # noon or midnight, of "half past twelve"
    elif at and part and not at.sure:
        at, part = _in_part(at, part), None
    merged = replace(old, at=at, part=part if at is None else None, until=until or (None if new.minutes else old.until),
                     minutes=new.minutes or (None if until else old.minutes), tonight=old.tonight or new.tonight, wrong=new.wrong or old.wrong)
    merged = replace(merged, open_end=(old.open_end or new.open_end) and merged.until is None and merged.minutes is None)
    if new.days or new.offset is not None:
        merged = replace(merged, days=new.days, often=new.often, offset=new.offset, after_today=new.after_today, not_holy=new.not_holy)
    elif new.often:
        merged = replace(merged, often=new.often)
    if merged.at and merged.at.base == WAIT and (merged.days or merged.offset is not None):
        merged = replace(merged, days=frozenset(), offset=None, often=None) if new.at else replace(merged, wrong="later")
    if merged.at and merged.at.base == WAIT and merged.until and not merged.until.sure:
        merged = replace(merged, wrong="later")
    return merged


def _timed(found, when, home):
    """What the rest of the sentence asks, at that time"""
    if isinstance(found, Ask):
        return replace(found, kept=replace(found.kept, when=when))
    if not isinstance(found, Do):
        return found
    if found.minutes:
        return Say("later")
    if found.verb == STOP:
        return Say("not_so")
    kinds = {t.family for t in found.things}
    if found.verb == ON and BOILER in kinds and len(kinds) > 1:
        return Say("one")                           # only the boiler turns itself off
    return _next(replace(found, things=_grouped(found.things, home)), when)


def _grouped(things, home):
    """The group that is just these, or else those of them that aren't in a group that is here too"""
    ids, inside = {t.id for t in things}, {m for t in things for m in t.members}
    group = next((t for t in home.things if t.is_group and set(t.members) == ids), None) if len(things) > 1 else None
    return (group,) if group else tuple(t for t in things if t.id not in inside)


def _next(do, when):
    """What is still missing, else the question whether it is right"""
    when = _settled(when)
    if when.wrong:
        return Say(when.wrong)
    if (when.until or when.minutes is not None or when.open_end) and do.verb != ON:
        return Say("only_on")
    if when.minutes == 0:
        return Say("later")
    if when.often == EVERY and not when.days or when.often == ONCE and len(when.days) > 1:
        return Say("days")
    if when.at is None:
        if when.until and not when.days and when.offset is None and not when.part:
            return Say("until")
        needs = "hour"
    elif not when.at.sure:
        needs = "part"
    elif when.tonight and when.at.base == CLOCK and when.at.minutes < 360 and (when.offset or when.days and when.days != set(WEEK)):
        return Say("night")                         # "on Friday at one at night": Friday or Saturday?
    elif when.open_end:
        needs = "end"
    else:
        needs = "often" if when.days and not when.often else "yes"
    return Ask(Kept(needs, do.verb, do=do, when=when), do.things)


def _settled(when):
    """Of "from 6 to 8 in the evening" and "from 6 in the evening to 8", the other hour is the one that is less than 12 hours away"""
    at, until = when.at, when.until
    if not (at and until):
        return when
    usual = {SUNSET: 1080, SUNRISE: 360}
    start, end = (t.minutes + usual.get(t.base, 0) for t in (at, until))
    if not at.sure and until.sure:
        at = At(CLOCK, start if 0 < (end - start) % DAY <= 720 else (start + 720) % DAY)
    elif at.sure and not until.sure:
        until = At(CLOCK, end if 0 < (end - start) % DAY <= 720 else (end + 720) % DAY)
    return replace(when, at=at, until=until)
