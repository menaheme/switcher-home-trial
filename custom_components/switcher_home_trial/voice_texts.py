"""What a spoken sentence is answered, in Hebrew and in English. The facts come ready to be shown: names with their room when
that is needed, and local times. No Home Assistant here; conversation.py asks, and answers.
"""

import re

from .voice_rules import AC, BOILER, CLOSE, COVER, LIGHT, MOST_CHOICES, OFF, ON, OPEN, PLUG, STOP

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
    "later": ("אני עושה רק דברים לעכשיו. תזמון אפשר לקבוע בדף התזמונים.", "I only do things now. A timing can be set on the timings page."),
    "not_there": ("לא מצאתי כזה שם.", "I didn't find one there."),
    "degrees": ("אפשר בין 16 ל-30 מעלות.", "It can be from 16 to 30 degrees."),
    "only_boiler": ("רק לדוד אפשר לומר לכמה זמן. לא עשיתי כלום.", "Only a boiler can be turned on for a length of time. Nothing was done."),
    "not_so": ("את זה אי אפשר לעשות איתו. לא עשיתי כלום.", "That can't be done with it. Nothing was done.")}


def in_hebrew(text, language):
    """The answer is in the language of the sentence. One with only a number goes by the language of whoever speaks."""
    if re.search("[א-ת]", text):
        return True
    return not re.search("[a-z]", text, re.IGNORECASE) and (language or "").split("-")[0] == "he"


def _in(pair, hebrew):
    return pair[0 if hebrew else 1]


def _or(names, hebrew):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])}{' או ' if hebrew else ' or '}{names[-1]}"


def _listed(found, hebrew):
    """[(family, name)]: the names, or how many of each when there are many"""
    if len(found) <= MOST_CHOICES:
        return ", ".join(name for _, name in found)
    counts = []
    for family, words in FAMILY.items():
        if n := sum(f == family for f, _ in found):
            one, more = _in(words, hebrew)
            counts.append(f"{one} אחד" if hebrew and n == 1 else f"{n} {one if n == 1 else more}")
    return ", ".join(counts)


def _minutes(n, hebrew):
    if n % 60:
        return f"{n} דקות" if hebrew else f"{n} minutes"
    hours = n // 60
    if hebrew:
        return {1: "שעה", 2: "שעתיים"}.get(hours, f"{hours} שעות")
    return "an hour" if hours == 1 else f"{hours} hours"


def done(hebrew, verb, found, failed, settings=None, minutes=None, less=False):
    """found: [(family, name)] that were switched; failed: [(name, why)]; minutes: until a boiler turns itself off, `less`
    than was asked for"""
    said = []
    if found:
        settings = settings or {}
        what = [f"{settings['temperature']}°" if "temperature" in settings else "", _in(MODE[settings["mode"]], hebrew) if "mode" in settings else "",
                _in(FAN[settings["fan"]], hebrew) if "fan" in settings else ""]
        with_these = f" ({', '.join(w for w in what if w)})" if any(what) else ""
        said.append(f"{_in(DONE[verb], hebrew)}: {_listed(found, hebrew)}{with_these}.")
    if found and minutes:
        long = _minutes(minutes, hebrew)
        if hebrew:
            said.append(f"ייכבה לבד בעוד {long}{', כי זה הכי הרבה שהוגדר לו' if less else ''}.")
        else:
            said.append(f"It turns itself off in {long}{', the longest it is set to' if less else ''}.")
    if failed:
        because = {}
        for name, why in failed:
            because.setdefault(why, []).append(name)
        parts = "; ".join(f"{', '.join(names)}: {_in(WHY_FAILED[why], hebrew)}" for why, names in because.items())
        said.append(f"{'לא הצלחתי' if hebrew else 'It did not work'}: {parts}.")
    return " ".join(said)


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
        return f"מה לעשות? {what}: {_listed(found, True)}?" if hebrew else f"What should I do? {what.capitalize()}: {_listed(found, False)}?"
    do, where = _in(TO_DO[verb], hebrew) if verb in TO_DO else "", ", ".join(rooms)
    if hebrew:
        return f"מה {do or 'לעשות'}{f' ({where})' if where else ''}? למשל את האור או את המזגן."
    return f"{do.capitalize() + ' what' if do else 'What should I do'}{f' ({where})' if where else ''}? For example the light or the AC."


def refuse(hebrew, why, words=""):
    if why == "not_understood":
        what = f": \"{words}\"" if words else ""
        return f"לא הבנתי{what}. לא עשיתי כלום." if hebrew else f"I didn't understand{what}. Nothing was done."
    if why == "unclear":
        return f"{words} הן מעלות, או שעה? למעלות אפשר לומר \"על {words}\". לא עשיתי כלום." if hebrew else f"Is {words} degrees, or a time? For degrees say \"to {words}\". Nothing was done."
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


def at(hebrew, local, today):
    """When, for someone who hears it: the day if it isn't today, and the time"""
    clock, days = f"{local:%H:%M}", (local.date() - today).days
    if hebrew:
        day = {0: "היום", 1: "מחר"}.get(days) or f"ביום {('שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת', 'ראשון')[local.weekday()]}"
        day = {"ביום שבת": "בשבת"}.get(day, day) + (f" {local.day}/{local.month}" if days > 6 else "")
        return f"{day} ב-{clock}"
    day = {0: "today", 1: "tomorrow"}.get(days) or ("on Monday", "on Tuesday", "on Wednesday", "on Thursday", "on Friday", "on Saturday", "on Sunday")[local.weekday()]
    return f"{day}{f' {local.day}/{local.month}' if days > 6 else ''} at {clock}"
