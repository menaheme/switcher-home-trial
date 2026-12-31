"""What a spoken sentence is answered, in Hebrew and in English. The facts come ready to be shown: names with their room when
that is needed, and local times. No Home Assistant here; conversation.py asks, and answers.
"""

import re

from .voice_rules import AC, BOILER, CLOSE, COVER, LIGHT, MOST_CHOICES, OFF, ON, OPEN, PLUG, STOP
from .voice_timing import CLOCK, HOLIDAY, HOLIDAY_EVE, KINDS, SHABBAT, SHABBAT_EVE, SUNRISE, SUNSET, WEEK

FAMILY = {   # (one, more than one)
    LIGHT: (("אור", "אורות"), ("light", "lights")), AC: (("מזגן", "מזגנים"), ("AC", "ACs")), BOILER: (("דוד", "דודים"), ("boiler", "boilers")),
    PLUG: (("שקע", "שקעים"), ("plug", "plugs")), COVER: (("תריס", "תריסים"), ("shutter", "shutters"))}
DONE = {ON: ("הדלקתי", "Turned on"), OFF: ("כיביתי", "Turned off"), OPEN: ("פתחתי", "Opened"), CLOSE: ("סגרתי", "Closed"), STOP: ("עצרתי", "Stopped")}
TO_DO = {ON: ("להדליק", "turn on"), OFF: ("לכבות", "turn off"), OPEN: ("לפתוח", "open"), CLOSE: ("לסגור", "close"), STOP: ("לעצור", "stop")}
STATE = {ON: ("דולק", "on"), OFF: ("כבוי", "off"), OPEN: ("פתוח", "open"), CLOSE: ("סגור", "closed"), None: ("לא מחובר", "not connected")}
THOSE = {ON: ("דולקים", "On"), OFF: ("כבויים", "Off"), OPEN: ("פתוחים", "Open"), CLOSE: ("סגורים", "Closed")}
NONE_ARE = {ON: ("שום דבר לא דולק", "Nothing is on"), OFF: ("שום דבר לא כבוי", "Nothing is off"), OPEN: ("שום דבר לא פתוח", "Nothing is open"),
            CLOSE: ("שום דבר לא סגור", "Nothing is closed")}
TURNS = {ON: ("נדלק", "turns on"), OFF: ("נכבה", "turns off")}
MODE = {"cool": ("קירור", "cooling"), "heat": ("חימום", "heating"), "dry": ("ייבוש", "drying"), "fan": ("מאוורר בלבד", "fan only"), "auto": ("אוטומטי", "automatic")}
FAN = {"low": ("מאוורר חלש", "low fan"), "medium": ("מאוורר בינוני", "medium fan"), "high": ("מאוורר חזק", "high fan"), "auto": ("מאוורר אוטומטי", "automatic fan")}
WHY_FAILED = {
    "not_set_up": ("עדיין לא הוגדר, אפשר בדף ההגדרה", "isn't set up yet; the setup page does that"),
    "not_connected": ("לא מחובר", "isn't connected"),
    "no_code": ("אין לשלט שלו קוד לזה", "its remote has no code for that"),
    "not_allowed": ("למשתמש הזה אין הרשאה", "this user isn't allowed to"),
    "failed": ("לא הגיב", "didn't respond")}
SAID = {
    "dropped": ("בסדר, לא עשיתי כלום.", "All right, nothing was done."),
    "not": ("לא עשיתי כלום. אפשר לומר מה כן לעשות.", "Nothing was done. Say what to do, not what not to do."),
    "one": ("אפשר דבר אחד בכל פעם. לא עשיתי כלום.", "One thing at a time, please. Nothing was done."),
    "except": ("אני לא יודע לעשות \"חוץ מ\". לא עשיתי כלום.", "I can't do \"except\". Nothing was done."),
    "later": ("תזמון כזה אני לא יודע לקבוע. לא עשיתי כלום. אפשר בדף התזמונים.", "I can't set a timing like that. Nothing was done. The timings page can."),
    "not_there": ("לא מצאתי כזה שם.", "I didn't find one there."),
    "degrees": ("אפשר בין 16 ל-30 מעלות.", "It can be from 16 to 30 degrees."),
    "only_boiler": ("רק לדוד אפשר לומר לכמה זמן. לא עשיתי כלום.", "Only a boiler can be turned on for a length of time. Nothing was done."),
    "not_so": ("את זה אי אפשר לעשות איתו. לא עשיתי כלום.", "That can't be done with it. Nothing was done."),
    # of a timing
    "which_timing": ("אפשר לומר מה לעשות ומתי, למשל \"תדליק את האור במטבח כל יום בשקיעה ותכבה ב-23:00\".",
                     "Say what to do and when, for example \"turn on the kitchen light every day at sunset and turn it off at 11 pm\"."),
    "not_saved": ("לא הבנתי, אז לא שמרתי. אפשר לומר שוב את כל התזמון.", "I didn't understand, so nothing was saved. Please say the whole timing again."),
    "until": ("הבנתי עד מתי, אבל לא ממתי. לא עשיתי כלום.", "I understood until when, but not from when. Nothing was done."),
    "only_on": ("עד מתי אפשר לומר רק כשמדליקים. לא עשיתי כלום.", "Until when can be said only when turning on. Nothing was done."),
    "days": ("את הימים האלה אני לא יודע לתזמן. לא עשיתי כלום. אפשר בדף התזמונים.", "I can't set a timing for those days. Nothing was done. The timings page can."),
    "night": ("אחרי חצות זה כבר היום הבא. אפשר לומר את היום הזה ואת השעה, למשל \"בשבת ב-01:00\". לא עשיתי כלום.",
              "After midnight it is the next day already. Say that day and the hour, for example \"on Saturday at 01:00\". Nothing was done."),
    "past": ("השעה הזאת כבר עברה. לא שמרתי כלום.", "That time has passed. Nothing was saved."),
    "too_soon": ("זה עוד רגע, ואין זמן לשמור. אפשר לומר לעשות את זה עכשיו.", "That is in a moment, too soon to save. It can be done now instead."),
    "close": ("בין ההדלקה לכיבוי צריכות להיות לפחות שתי דקות. לא שמרתי כלום.", "There must be at least two minutes between on and off. Nothing was saved."),
    "too_long": ("אפשר עד 24 שעות. לא שמרתי כלום.", "It has to be less than 24 hours. Nothing was saved."),
    "sun_far": ("זה רחוק מדי מהשקיעה או מהזריחה. אפשר לומר שעה. לא שמרתי כלום.", "That is too far from sunset or sunrise. Say an hour instead. Nothing was saved."),
    "sun_moves": ("בחלק מהשנה הכיבוי יהיה לפני ההדלקה. לא שמרתי כלום.", "In a part of the year it would turn off before it turns on. Nothing was saved."),
    "midnight": ("הכיבוי הוא כבר ביום הבא. אפשר לקבוע שני תזמונים, אחד להדלקה ואחד לכיבוי. לא שמרתי כלום.",
                 "It would turn off on the next day. Two timings can do that, one to turn on and one to turn off. Nothing was saved."),
    "save_failed": ("לא הצלחתי לשמור את התזמון.", "The timing could not be saved.")}
SUN = {SUNSET: ("השקיעה", "sunset"), SUNRISE: ("הזריחה", "sunrise")}
DAY = dict(zip(WEEK, (("ראשון", "Sunday"), ("שני", "Monday"), ("שלישי", "Tuesday"), ("רביעי", "Wednesday"), ("חמישי", "Thursday"), ("שישי", "Friday"),
                      ("שבת", "Saturday"))))
SHORT = dict(zip(WEEK, (("א׳", "Sun"), ("ב׳", "Mon"), ("ג׳", "Tue"), ("ד׳", "Wed"), ("ה׳", "Thu"), ("ו׳", "Fri"), ("ש׳", "Sat"))))   # as in live.js
KIND = {SHABBAT_EVE: ("ערב שבת", "Shabbat eve"), SHABBAT: ("שבת", "Shabbat"), HOLIDAY_EVE: ("ערב חג", "holiday eve"), HOLIDAY: ("חג", "holiday")}


def in_hebrew(text, language):
    """The answer is in the language of the sentence. One with only a number goes by the language of whoever speaks."""
    if re.search("[א-ת]", text):
        return True
    return not re.search("[a-z]", text, re.IGNORECASE) and (language or "").split("-")[0] == "he"


def _in(pair, hebrew):
    return pair[0 if hebrew else 1]


def _or(names, hebrew):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])}{' או ' if hebrew else ' or '}{names[-1]}"


def _count(n, family, hebrew):
    one, more = _in(FAMILY[family], hebrew)
    return f"{one} אחד" if hebrew and n == 1 else f"{n} {one if n == 1 else more}"


def listed(hebrew, found, longest=None):
    """[(family, name)]: the names, or how many of each when there are many, or when the names are longer than that"""
    names = ", ".join(name for _, name in found)
    if len(found) == 1 or len(found) <= MOST_CHOICES and len(names) <= (longest or len(names)):
        return names
    return ", ".join(_count(n, family, hebrew) for family in FAMILY if (n := sum(f == family for f, _ in found)))


def _minutes(n, hebrew):
    if n % 60:
        return f"{n} דקות" if hebrew else f"{n} minutes"
    hours = n // 60
    if hebrew:
        return {1: "שעה", 2: "שעתיים"}.get(hours, f"{hours} שעות")
    return "an hour" if hours == 1 else f"{hours} hours"


def _with(settings, hebrew):
    """An AC's settings, in brackets"""
    what = [f"{settings['temperature']}°" if "temperature" in settings else "", _in(MODE[settings["mode"]], hebrew) if "mode" in settings else "",
            _in(FAN[settings["fan"]], hebrew) if "fan" in settings else ""]
    return f" ({', '.join(w for w in what if w)})" if any(what) else ""


def done(hebrew, verb, found, failed, settings=None, minutes=None, less=False):
    """found: [(family, name)] that were switched; failed: [(name, why)]; minutes: until a boiler turns itself off, `less`
    than was asked for"""
    said = []
    if found:
        said.append(f"{_in(DONE[verb], hebrew)}: {listed(hebrew, found)}{_with(settings or {}, hebrew)}.")
    if found and minutes:
        long = _minutes(minutes, hebrew)
        if hebrew:
            said.append(f"ייכבה לבד בעוד {long}{', כי זה הכי הרבה שהוגדר לו' if less else ''}.")
        else:
            said.append(f"It turns itself off in {long}{', the longest it is set to' if less else ''}.")
    if failed:
        said.append(f"{'לא הצלחתי' if hebrew else 'It did not work'}: {_because(failed, hebrew)}.")
    return " ".join(said)


def _because(failed, hebrew):
    """[(name, why)]"""
    because = {}
    for name, why in failed:
        because.setdefault(why, []).append(name)
    return "; ".join(f"{', '.join(names)}: {_in(WHY_FAILED[why], hebrew)}" for why, names in because.items())


def ask(hebrew, needs, verb, found, rooms=()):
    """The question back. found: [(family, name)] that it can be, or that it is about; rooms: the names of those that were said"""
    names, families = [name for _, name in found], {family for family, _ in found}
    if needs == "which":
        one = _in(FAMILY[families.pop()], hebrew)[0] if len(families) == 1 else None
        question = (f"איזה {one}?" if one else "למה הכוונה?") if hebrew else (f"Which {one}?" if one else "Which one?")
        return question if len(names) > MOST_CHOICES else f"{question} {_or(names, hebrew)}?"
    if needs == "room":
        return "באיזה חדר? אפשר גם \"בכל הבית\"." if hebrew else "In which room? It can also be \"everywhere\"."
    if needs == "degrees":
        return "על כמה מעלות?" if hebrew else "To how many degrees?"
    if needs == "verb":
        both = (OPEN, CLOSE) if families == {COVER} else (ON, OFF)
        what = _or([_in(TO_DO[v], hebrew) for v in both], hebrew)
        return f"מה לעשות? {what}: {listed(True, found)}?" if hebrew else f"What should I do? {what.capitalize()}: {listed(False, found)}?"
    do, where = _in(TO_DO[verb], hebrew) if verb in TO_DO else "", ", ".join(rooms)
    if hebrew:
        return f"מה {do or 'לעשות'}{f' ({where})' if where else ''}? למשל את האור או את המזגן."
    return f"{do.capitalize() + ' what' if do else 'What should I do'}{f' ({where})' if where else ''}? For example the light or the AC."


def ask_when(hebrew, needs, when):
    """What is still missing of a timing"""
    if needs == "hour":
        return "באיזו שעה?" if hebrew else "At what time?"
    if needs == "end":
        return "ומתי לכבות? אפשר גם \"אחרי שעה\"." if hebrew else "And when should it turn off? It can also be \"after an hour\"."
    if needs == "often":
        return "רק פעם אחת, או כל שבוע?" if hebrew else "Just once, or every week?"
    early = when.at.minutes % 720
    both = [f"{m // 60:02}:{m % 60:02}" for m in (early, early + 720)]
    if early < 60:
        return f"בצהריים או בחצות? {both[1]} או {both[0]}?" if hebrew else f"At noon or at midnight? {both[1]} or {both[0]}?"
    parts = ("בלילה או בצהריים", "At night or in the afternoon") if early < 300 else ("בבוקר או בערב", "In the morning or in the evening")
    return f"{_in(parts, hebrew)}? {both[0]} {'או' if hebrew else 'or'} {both[1]}?"


def _time(hebrew, when):
    if when.base == CLOCK:
        return f"{'ב-' if hebrew else 'at '}{when.minutes // 60:02}:{when.minutes % 60:02}"
    sun = _in(SUN[when.base], hebrew)
    if not when.minutes:
        return f"ב{sun[1:]}" if hebrew else f"at {sun}"
    side = ("לפני", "before") if when.minutes < 0 else ("אחרי", "after")
    return f"{_minutes(abs(when.minutes), hebrew)} {_in(side, hebrew)} {sun}"


def _days(hebrew, days):
    """Of a regular timing"""
    names = [_in(KIND[d] if d in KINDS else DAY[d], hebrew) for d in days]
    if days[0] in KINDS:
        return f"בכל {' ו'.join(names)}" if hebrew else f"every {' and '.join(names)}"
    if len(days) == 7:
        return "כל יום" if hebrew else "every day"
    if len(days) == 1:
        return f"כל {'' if days == ('sat',) else 'יום '}{names[0]}" if hebrew else f"every {names[0]}"
    if len(days) > 2 and WEEK.index(days[-1]) - WEEK.index(days[0]) == len(days) - 1:
        return f"כל שבוע בימים {names[0]} עד {names[-1]}" if hebrew else f"every week from {names[0]} to {names[-1]}"
    return f"כל שבוע בימים {', '.join(names[:-1])} ו{names[-1]}" if hebrew else f"every week on {', '.join(names[:-1])} and {names[-1]}"


def _long(minutes, hebrew):
    """How long a boiler is on: 150 minutes are easier to hear as hours"""
    if minutes < 60 or minutes % 60 != 30:
        return _minutes(minutes, hebrew)
    hours = _minutes(minutes - 30, hebrew)
    return f"{hours} וחצי" if hebrew else f"{hours[:-6]} and a half hours" if minutes > 90 else "an hour and a half"


def read_back(hebrew, name, plan, settings, today, left_out=()):
    """The whole timing, and whether to save it. left_out: [(name, why)] of those that can't be in it"""
    (_, first), *off = plan.times
    said = f"{name}: {_in(TO_DO[plan.verb], hebrew)}{_with(settings, hebrew)} "
    if plan.once:
        said += f"{'פעם אחת' if hebrew else 'once'}, {day(hebrew, plan.once, today, dated=True)} {_time(hebrew, first)}"
    else:
        said += f"{_days(hebrew, plan.days)} {_time(hebrew, first)}"
    if off:
        said += f"{',' if plan.once else ''} {'ולכבות' if hebrew else 'and off'} {_time(hebrew, off[0][1])}"
        said += (" (למחרת)" if hebrew else " (the next day)") if plan.overnight else ""
    if plan.not_holy:
        said += ", לא בשבת ובחג" if hebrew else ", not on Shabbat and holidays"
    said += "."
    if plan.by_itself:
        long = _long(plan.by_itself, hebrew)
        if hebrew:
            said += f" הוא נכבה לבד אחרי {long}{', כי זה הכי הרבה שהוגדר לו' if plan.cut else ''}."
        else:
            said += f" It turns itself off after {long}{', the longest it is set to' if plan.cut else ''}."
    if first.base == SUNSET and plan.days in ((SHABBAT,), ("sat",)):
        said += " זה בשבת עצמה, לא בערב שבת." if hebrew else " That is on Saturday itself, not on Shabbat eve."
    if left_out:
        said += f" {'לא נכללים' if hebrew else 'Left out'}: {_because(left_out, hebrew)}."
    return f"{said}{starts(hebrew, plan.start, today)} {'לשמור?' if hebrew else 'Save it?'}"


def starts(hebrew, first, today):
    if first is None:
        return ""
    return f" מתחיל {day(hebrew, first, today)}." if hebrew else f" It starts {day(hebrew, first, today)}."


def saved(hebrew, first, today, once=False):
    """first: the day it starts, when that wasn't said yet. The timings page can't change one for once."""
    said = "נשמר." if hebrew else "Saved."
    then = ("ולמחוק", "deleted") if once else ("ולשנות", "changed")
    there = f"אפשר לראות {then[0]} בדף התזמונים." if hebrew else f"It is on the timings page, and can be {then[1]} there."
    return f"{said}{starts(hebrew, first, today)} {there}"


def not_done(hebrew, name, why):
    return done(hebrew, ON, [], [(name, why)])


def title(hebrew, name, plan, taken):
    """The new timing's name, as the timings page suggests one. taken: the names there are"""
    if plan.once:
        days = f"{'פעם אחת' if hebrew else 'once'} {plan.once.day}/{plan.once.month}"
    elif plan.days[0] in KINDS:
        days = ", ".join(_in(KIND[d], hebrew)[0].upper() + _in(KIND[d], hebrew)[1:] for d in plan.days)
    else:
        days = _short(hebrew, plan.days)
    found = f"{name} · {days}"[:80]
    if found not in taken:
        return found
    first = plan.times[0][1]
    timed = f"{found} {first.minutes // 60:02}:{first.minutes % 60:02}" if first.base == CLOCK else found
    return next(t for t in (timed, *(f"{timed} ({n})" for n in range(2, len(taken) + 3))) if t not in taken)


def _short(hebrew, days):
    """As weekText() in live.js"""
    if len(days) == 7:
        return "כל יום" if hebrew else "Every day"
    runs = []
    for d in days:
        if runs and WEEK.index(d) == WEEK.index(runs[-1][-1]) + 1:
            runs[-1].append(d)
        else:
            runs.append([d])
    return ", ".join("–".join(_in(SHORT[d], hebrew) for d in (run[0], run[-1])) if len(run) > 2 else ", ".join(_in(SHORT[d], hebrew) for d in run) for run in runs)


def refuse(hebrew, why, words="", family=None, where=(), roomless=0):
    """family: of "none_there", and then `words` are the rooms, `where` the rooms that have one, and `roomless` how many are in none"""
    if why == "none_there":
        one, more = _in(FAMILY[family], hebrew)
        said = f"לא מצאתי {one} ב\"{words}\"." if hebrew else f"I found no {one} in \"{words}\"."
        if 0 < len(where) <= MOST_CHOICES:
            said += f" יש {more} ב: {', '.join(where)}." if hebrew else f" There are {more} in: {', '.join(where)}."
        if roomless:
            count = _count(roomless, family, hebrew)
            said += f" בלי חדר: {count}. חדר בוחרים בדף ההגדרה." if hebrew else f" Without a room: {count}. The setup page puts them in rooms."
        return said
    if why == "not_understood":
        what = f": \"{words}\"" if words else ""
        return f"לא הבנתי{what}. לא עשיתי כלום." if hebrew else f"I didn't understand{what}. Nothing was done."
    if why == "unclear":
        return f"{words} הן מעלות, או שעה? למעלות אפשר לומר \"על {words}\", ולשעה \"{words}:00\". לא עשיתי כלום." if hebrew else f"Is {words} degrees, or a time? For degrees say \"to {words}\", for a time \"{words}:00\". Nothing was done."
    return _in(SAID[why], hebrew)


def which_are(hebrew, to, found, unknown):
    """found: [(family, name)] that are on (or off, open, closed); unknown: the names of those that aren't connected"""
    said = f"{_in(THOSE[to], hebrew)}: {', '.join(name for _, name in found)}." if found else f"{_in(NONE_ARE[to], hebrew)}."
    if unknown:
        said += f" {'לא מחוברים' if hebrew else 'Not connected'}: {', '.join(unknown)}."
    return said


def states(hebrew, found):
    """found: [(name, on/off/open/close or None, degrees that the AC is set to or None, the local time when it turns itself off or None)]"""
    said = []
    for name, state, degrees, off_at in found:
        more = f", {degrees}°" if degrees is not None else ""
        more += (f", נכבה ב-{off_at:%H:%M}" if hebrew else f", turns off at {off_at:%H:%M}") if off_at else ""
        said.append(f"{name}: {_in(STATE[state], hebrew)}{more}")
    return ". ".join(said) + "."


def temperatures(hebrew, found):
    """found: [(name, degrees in the room or None)]"""
    return ". ".join(f"{name}: {f'{degrees}°' if degrees is not None else 'לא ידוע' if hebrew else 'unknown'}" for name, degrees in found) + "."


def when(hebrew, to, found):
    """found: [{"name", "state", "next": [(on or off, "today at 17:00")], "unsure": whether it has timings that can't be told,
    "by_itself": whether it turns itself off at a time that isn't known yet}]"""
    said = []
    for f in found:
        line = f"{f['name']}: {_in(STATE[f['state']], hebrew)} {'עכשיו' if hebrew else 'now'}"
        for turns, at in f["next"]:
            line += f", {_in(TURNS[turns], hebrew)} {at}"
        if f["unsure"]:
            line += ", ויש תזמון שאי אפשר לדעת מראש אם יפעל" if hebrew else ", and there is a timing that can't be told in advance"
        if f.get("by_itself"):
            line += ", וייכבה לבד. עוד לא ידוע באיזו שעה, אפשר לשאול שוב עוד רגע" if hebrew else ", and it turns itself off. The time isn't known yet, ask again in a moment"
        elif not f["next"] and not f["unsure"]:
            no = {ON: ("אין תזמון שמדליק", "no timing turns it on"), OFF: ("אין תזמון שמכבה", "no timing turns it off"), None: ("אין תזמון", "no timing")}[to]
            line += f", {_in(no, hebrew)} {'בשבוע הקרוב' if hebrew else 'in the coming week'}"
        said.append(line)
    return ". ".join(said) + "."


def no_when(hebrew, why):
    if why == COVER:
        return "על תזמון של תריס אני לא יודע לענות. אפשר לראות בדף התזמונים." if hebrew else "I can't tell about a shutter's timings. They are on the timings page."
    return "ה-Scheduler לא פועל, אז אין תזמונים." if hebrew else "The Scheduler isn't running, so there are no timings."


def day(hebrew, date, today, dated=False):
    """A day, for someone who hears it. With its date from a week on, or always when `dated`"""
    days = (date - today).days
    if 0 <= days < 2:
        return _in((("היום", "today"), ("מחר", "tomorrow"))[days], hebrew)
    name = _in(DAY[WEEK[(date.weekday() + 1) % 7]], hebrew)
    said = ("בשבת" if name == "שבת" else f"ביום {name}") if hebrew else f"on {name}"
    return said + (f" {date.day}/{date.month}" if dated or days > 6 else "")


def at(hebrew, local, today):
    """When: the day and the time"""
    return f"{day(hebrew, local.date(), today)} {'ב-' if hebrew else 'at '}{local:%H:%M}"
