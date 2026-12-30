"""Which days are Shabbat, a holiday, or the eve of one. Whole dates, from midnight to midnight.

The holidays are the days of rest as they are kept in Israel, computed by the rules of the Hebrew calendar: nothing is
downloaded, and they don't run out. No Home Assistant here; days.py keeps what is saved:

    added    [{"uid", "start", "end", "summary", ...}], as text: dates, or times with an offset. Every one makes its days a holiday
    removed  the uids of computed holidays that aren't wanted
    manual   {day: kind or AUTO}: what someone chose for that day, on that day
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

REGULAR, SHABBAT_EVE, SHABBAT, HOLIDAY_EVE, HOLIDAY = KINDS = "regular", "shabbat_eve", "shabbat", "holiday_eve", "holiday"
HOLY = (SHABBAT, HOLIDAY)
AFTER_EVE = {SHABBAT_EVE: SHABBAT, HOLIDAY_EVE: HOLIDAY}
EVE_OF = {holy: eve for eve, holy in AFTER_EVE.items()}
AUTO = "auto"
NOTHING_SAVED = {"added": [], "removed": [], "manual": {}}

DAY = timedelta(days=1)
SATURDAY = 5
UID = "yomtov-"
# Days after Rosh Hashana, how many days, and the name in Hebrew and English. Passover to the next Rosh Hashana is always
# the same number of days, so the holidays of spring are counted back from it
HOLIDAYS = [
    (-163, 1, "פסח", "Passover"),
    (-157, 1, "שביעי של פסח", "Seventh day of Passover"),
    (-113, 1, "שבועות", "Shavuot"),
    (0, 2, "ראש השנה", "Rosh Hashana"),
    (9, 1, "יום כיפור", "Yom Kippur"),
    (14, 1, "סוכות", "Sukkot"),
    (21, 1, "שמחת תורה", "Simchat Torah"),
]


@dataclass(frozen=True)
class Event:
    uid: str
    start: date      # or a datetime with its offset, and then the end too
    end: date        # not included
    summary: str
    description: str | None = None
    location: str | None = None

    @property
    def first(self):
        return self.start.date() if isinstance(self.start, datetime) else self.start

    @property
    def last(self):
        """Its last day. One that ends at midnight doesn't reach the next day."""
        end = (self.end - timedelta.resolution).date() if isinstance(self.end, datetime) else self.end - DAY
        return max(self.first, end)


def rosh_hashana(year):
    """In the autumn of this year: the new moon by the calendar's fixed month, and the postponements."""
    def delayed(hebrew_year):
        months = (235 * hebrew_year - 234) // 19
        days = 29 * months + (12084 + 13753 * months) // 25920
        return days + 1 if 3 * (days + 1) % 7 < 3 else days

    before, this, after = (delayed(year + 3761 + n) for n in (-1, 0, 1))
    postponed = 2 if after - this == 356 else 1 if this - before == 382 else 0
    return date.fromordinal(this + postponed - 1373427)


def holidays(first, last, hebrew=False):
    """Every computed holiday that has a day from `first` to `last`."""
    found = []
    for year in range(max(first.year, 2), min(last.year, 9998) + 1):
        new_year = rosh_hashana(year)
        for after, length, he, en in HOLIDAYS:
            start = new_year + after * DAY
            found.append(Event(f"{UID}{start}", start, start + length * DAY, he if hebrew else en))
    return [e for e in found if e.first <= last and e.last >= first]


def is_computed(uid):
    try:
        day = date.fromisoformat(uid.removeprefix(UID))
    except ValueError:
        return False
    return any(e.uid == uid for e in holidays(day, day))


def _when(text):
    return datetime.fromisoformat(text) if "T" in text else date.fromisoformat(text)


def events(saved, first, last, hebrew=False):
    """What the calendar holds from `first` to `last`: the computed holidays, without the removed ones, and the added days."""
    added = [Event(**{**e, "start": _when(e["start"]), "end": _when(e["end"])}) for e in saved["added"]]
    found = [e for e in added if e.first <= last and e.last >= first]
    found += [e for e in holidays(first, last, hebrew) if e.uid not in saved["removed"]]
    return sorted(found, key=lambda e: (e.first, str(e.start), e.uid))


def _holy(saved, day):
    if events(saved, day, day):
        return HOLIDAY
    return SHABBAT if day.weekday() == SATURDAY else None


def chosen(saved, day):
    """What someone chose for that day, or AUTO. After an eve that was chosen comes its holy day, unless something else was chosen."""
    if str(day) in saved["manual"]:
        return saved["manual"][str(day)]
    return AFTER_EVE.get(saved["manual"].get(str(day - DAY)), AUTO)


def kind(saved, day):
    """A Saturday that is a holiday is a holiday. A holy day before another one is no eve."""
    choice = chosen(saved, day)
    if choice != AUTO:
        return choice
    # Not what is chosen tomorrow: that would change what today was
    return _holy(saved, day) or EVE_OF.get(_holy(saved, day + DAY), REGULAR)


def reason(saved, day):
    """Why that day is holy, or isn't."""
    if chosen(saved, day) != AUTO:
        return "manual"
    return {HOLIDAY: "holiday", SHABBAT: "saturday"}.get(_holy(saved, day), "none")


def choose(saved, day, choice):
    """The new "manual". The last days are kept, so what they were can still be told. AUTO is only kept after an eve that
    was chosen, where it says that this isn't its holy day."""
    kept = {d: c for d, c in saved["manual"].items() if d >= str(day - 7 * DAY) and d != str(day)}
    return kept if choice == AUTO and kept.get(str(day - DAY)) not in AFTER_EVE else {**kept, str(day): choice}
