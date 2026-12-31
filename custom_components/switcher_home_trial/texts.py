"""What the alerts say, in Hebrew and in English. Each function gets facts that are ready to be shown, and returns (title, text).
No Home Assistant here; alerts.py sends them.
"""

MOST_LINES = 12
KINDS = {   # what is updated: (Hebrew, English)
    "core": ("Home Assistant", "Home Assistant"),
    "os": ("מערכת ההפעלה", "The operating system"),
    "card": ("הכרטיס של Scheduler", "The Scheduler card"),
    "component": ("רכיב Scheduler", "The Scheduler component"),
    "product": ("בית Switcher", "Switcher home"),
}
PROBLEMS = {   # update_rules.py and updates.py
    "backup": ("לא נוצר גיבוי, אז לא הותקן כלום", "no backup was made, so nothing was installed"),
    "install": ("ההתקנה נכשלה", "the installation failed"),
    "restart": ("Home Assistant לא הופעל מחדש", "Home Assistant didn't restart"),
    "interrupted": ("ההתקנה נקטעה באמצע", "the installation was interrupted"),
    "version": ("הגרסה לא התחלפה", "the version didn't change"),
    "devices": ("יש מכשירים שהיו מחוברים לפני העדכון ולא חזרו", "some devices that were connected before didn't come back"),
    "schedules": ("יש תזמונים שלא חזרו", "some schedules didn't come back"),
}


def lines(found, hebrew):
    """A list, cut when it is long"""
    shown = [f"- {line}" for line in found[:MOST_LINES]]
    if len(found) > MOST_LINES:
        more = len(found) - MOST_LINES
        shown.append(f"- ועוד {more}" if hebrew else f"- and {more} more")
    return "\n".join(shown)


def on_off(to, hebrew):
    return {"on": ("דולק", "on"), "off": ("כבוי", "off")}[to][0 if hebrew else 1]


def offline(hebrew, names):
    if hebrew:
        return "מכשירים לא מחוברים", f"כבר יותר מ-3 שעות אין חיבור אל:\n{lines(names, True)}\n\nכדאי לבדוק שיש להם חשמל ושה-Wi-Fi פועל."
    return "Devices aren't connected", f"For more than 3 hours there is no connection to:\n{lines(names, False)}\n\nCheck that they have power, and the Wi-Fi."


def missed(hebrew, found):
    """found: [{"name", "at", "want", "why": "not_connected" or "not_switched"}]"""
    why = {"not_connected": ("לא היה מחובר", "wasn't connected"), "not_switched": ("לא הגיב", "didn't respond")}
    if hebrew:
        return "תזמון לא בוצע", lines([f"{f['name']}: היה צריך להיות {on_off(f['want'], True)} מ-{f['at']}, אבל {why[f['why']][0]}" for f in found], True)
    return "A timing didn't work", lines([f"{f['name']}: should be {on_off(f['want'], False)} since {f['at']}, but {why[f['why']][1]}" for f in found], False)


def broken(hebrew, names):
    if hebrew:
        return "תזמונים שהפסיקו לפעול", f"התזמונים האלה פעילים אבל לא ירוצו עד שה-Scheduler ייטען מחדש (הגדרות ← מכשירים ושירותים ← Scheduler ← ⋮ ← טעינה מחדש) או ש-Home Assistant יופעל מחדש:\n{lines(names, True)}"
    return "Timings that stopped working", f"These timings are on, but won't run until the Scheduler is reloaded (Settings → Devices & services → Scheduler → ⋮ → Reload) or Home Assistant is restarted:\n{lines(names, False)}"


def backup(hebrew, why, last=None):
    """why: "off" (none is planned), "failed" or "old"; last: when the last one was made"""
    if hebrew:
        said = {"off": "לא מוגדר גיבוי אוטומטי.", "failed": "הגיבוי האוטומטי האחרון נכשל.", "old": "כבר כמה ימים לא נוצר גיבוי אוטומטי."}[why]
        return "אין גיבוי עדכני", f"{said} {f'הגיבוי האחרון: {last}.' if last else 'עדיין אין אף גיבוי אוטומטי.'}\n\nהגדרות ← מערכת ← גיבויים."
    said = {"off": "No automatic backup is set up.", "failed": "The last automatic backup failed.", "old": "No automatic backup was made for days."}[why]
    return "There is no recent backup", f"{said} {f'The last one: {last}.' if last else 'There is no automatic backup yet.'}\n\nSettings → System → Backups."


def too_warm(hebrew, found):
    """found: [{"name", "limit": °C}]"""
    said = "מעל" if hebrew else "above"
    names = lines([f"{f['name']}: {said} \u200e{f['limit']}°" for f in found], hebrew)   # or the minus moves to the other side
    if hebrew:
        return "מקרר או מקפיא חם מדי", f"כבר 5 דקות לפחות:\n{names}\n\nכדאי לבדוק שהדלת סגורה."
    return "A fridge or a freezer is too warm", f"For at least 5 minutes:\n{names}\n\nCheck that the door is closed."


def guard(hebrew, found, watching):
    """found: [{"name", "from", "to" or None, "want", "fixed", "failed", "gave_up"}]"""
    def line(f):
        is_was, should = on_off("off" if f["want"] == "on" else "on", hebrew), on_off(f["want"], hebrew)
        when = f["from"] + (f"–{f['to']}" if f["to"] else (" ועד הסוף" if hebrew else " to the end"))
        if hebrew:
            said = f"{f['name']}, {when}: היה {is_was} במקום {should}"
        else:
            said = f"{f['name']}, {when}: was {is_was} instead of {should}"
        if watching:
            return said
        if f["fixed"]:
            said += f". תוקן {f['fixed']} פעמים" if hebrew and f["fixed"] > 1 else ". תוקן" if hebrew else f". Corrected {f['fixed']} times" if f["fixed"] > 1 else ". Corrected"
        if f["failed"]:
            said += ". התיקון נכשל" if hebrew else ". Correcting it failed"
        if f["gave_up"]:
            said += ". הופסק אחרי 3 ניסיונות בשעה" if hebrew else ". Stopped after 3 times in an hour"
        return said

    listed = lines([line(f) for f in found], hebrew)
    if hebrew:
        return "סיכום השומר", f"{listed}\n\n{'השומר רק עוקב: שום דבר לא תוקן.' if watching else ''}".strip()
    return "What the guard found", f"{listed}\n\n{'The guard only watches: nothing was corrected.' if watching else ''}".strip()


def update_waits(hebrew, kind, version):
    if hebrew:
        return f"יש עדכון: {KINDS[kind][0]}", f"גרסה {version} מחכה להתקנה. הגדרות ← עדכונים. כדאי ביום חול, בשעה שאין בה תזמונים."
    return f"An update: {KINDS[kind][1]}", f"Version {version} can be installed. Settings → Updates. Best on a weekday, when no timing is due."


def update_done(hebrew, kind, old, new):
    if hebrew:
        return f"עודכן: {KINDS[kind][0]}", f"מגרסה {old} לגרסה {new}. המכשירים והתזמונים נבדקו ופועלים."
    return f"Updated: {KINDS[kind][1]}", f"From version {old} to {new}. The devices and the timings were checked and work."


def update_failed(hebrew, kind, old, new, problems):
    said = "; ".join(PROBLEMS[p][0 if hebrew else 1] for p in problems)
    if set(problems) <= {"devices", "schedules"}:   # the new version is there
        if hebrew:
            return f"עודכן, וצריך לבדוק: {KINDS[kind][0]}", f"מגרסה {old} לגרסה {new}, אבל {said}."
        return f"Updated, but check it: {KINDS[kind][1]}", f"From version {old} to {new}, but {said}."
    if hebrew:
        return f"העדכון לא הצליח: {KINDS[kind][0]}", f"מגרסה {old} לגרסה {new}: {said}. הגרסה הזאת לא תותקן שוב לבד בשבועיים הקרובים."
    return f"The update failed: {KINDS[kind][1]}", f"From version {old} to {new}: {said}. This version isn't installed again by itself for two weeks."



def remote(hebrew, what, day=None):
    """what: as in remote.py's wrong(); day: when signing in ends"""
    if hebrew:
        said = {
            "app": "האפליקציה Tailscale לא פועלת. הגדרות ← אפליקציות ← Tailscale ← הפעלה.",
            "signed_out": "Tailscale לא מחובר לחשבון. בדף \"הגדרת הבית\", בשלב \"מבחוץ\", יש קישור לכניסה.",
            "not_shared": "Tailscale פועל, אבל Home Assistant לא מחובר אליו. בדף \"הגדרת הבית\", בשלב \"מבחוץ\", אפשר לחבר שוב.",
            "public": "ההגדרה של Tailscale היא funnel, והבית פתוח לכל האינטרנט. בדף \"הגדרת הבית\", בשלב \"מבחוץ\", אפשר לסגור.",
            "key": f"החיבור של Tailscale יפוג ב-{day}. בדף \"הגדרת הבית\", בשלב \"מבחוץ\", מוסבר איך לבטל את התפוגה.",
        }[what]
        return {"public": "הבית פתוח לאינטרנט", "key": "הגישה מבחוץ תיפסק בקרוב"}.get(what, "אין גישה לבית מבחוץ"), said
    said = {
        "app": "The Tailscale app isn't running. Settings → Apps → Tailscale → Start.",
        "signed_out": "Tailscale isn't signed in. The \"Home setup\" page has a link for it, in the step \"Remote\".",
        "not_shared": "Tailscale is running, but Home Assistant isn't connected to it. The \"Home setup\" page can connect it again, in the step \"Remote\".",
        "public": "Tailscale is set to funnel, so the home is open to the whole internet. The \"Home setup\" page can close it, in the step \"Remote\".",
        "key": f"Tailscale's sign-in ends on {day}. The \"Home setup\" page explains how to turn that off, in the step \"Remote\".",
    }[what]
    return {"public": "The home is open to the internet", "key": "Reaching the home from outside will stop soon"}.get(what, "The home can't be reached from outside"), said


def test(hebrew):
    if hebrew:
        return "בדיקה", "כך ייראו ההתראות מהבית."
    return "A test", "This is what alerts from the home look like."
