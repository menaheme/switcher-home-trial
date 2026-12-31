"""Tests for voice_texts.py: what a spoken sentence is answered."""

import os
import sys
import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace as Some

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voice as V  # noqa: E402

T, At, WEEK = V.TEXTS, V.TIMING.At, V.TIMING.WEEK
THURSDAY = date(2026, 12, 31)
LAMP, AC, HEATER = ("light", "מנורה"), ("ac", "מזגן מרתף"), ("boiler", "דוד")


class Done(unittest.TestCase):
    def test_what_was_switched(self):
        self.assertEqual(T.done(True, "on", [LAMP], []), "הדלקתי: מנורה.")
        self.assertEqual(T.done(True, "on", [AC], [], {"temperature": 23, "mode": "heat", "fan": "low"}), "הדלקתי: מזגן מרתף (23°, חימום, מאוורר חלש).")
        self.assertEqual(T.done(False, "close", [("cover", "Shutter")], []), "Closed: Shutter.")

    def test_many_are_counted(self):
        many = [("light", f"L{n}") for n in range(8)] + [("ac", "A")]
        self.assertEqual(T.done(True, "off", many, []), "כיביתי: 8 אורות, מזגן אחד.")
        self.assertEqual(T.done(False, "off", many, []), "Turned off: 8 lights, 1 AC.")

    def test_a_boiler_says_when_it_turns_itself_off(self):
        self.assertEqual(T.done(True, "on", [HEATER], [], None, 60), "הדלקתי: דוד. ייכבה לבד בעוד שעה.")
        self.assertEqual(T.done(True, "on", [HEATER], [], None, 150, less=True), "הדלקתי: דוד. ייכבה לבד בעוד 150 דקות, כי זה הכי הרבה שהוגדר לו.")
        self.assertEqual(T.done(False, "on", [HEATER], [], None, 120), "Turned on: דוד. It turns itself off in 2 hours.")

    def test_what_failed_is_never_said_to_be_done(self):
        self.assertEqual(T.done(True, "off", [], [("דוד", "not_connected")]), "לא הצלחתי: דוד: לא מחובר.")
        self.assertEqual(T.done(False, "off", [("light", "A")], [("B", "failed"), ("C", "failed"), ("D", "not_set_up")]),
                         "Turned off: A. It did not work: B, C: didn't respond; D: isn't set up yet; the setup page does that.")


class Asking(unittest.TestCase):
    def test_which(self):
        self.assertEqual(T.ask(True, "which", "on", [("light", "חלון"), ("light", "קיר")]), "איזה אור? חלון או קיר?")
        self.assertEqual(T.ask(False, "which", "on", [("light", "A"), ("ac", "B"), ("ac", "C")]), "Which one? A, B or C?")
        self.assertEqual(T.ask(True, "which", "on", [("light", str(n)) for n in range(9)]), "איזה אור?")

    def test_none_in_that_room(self):
        self.assertEqual([T.refuse(h, "none_there", "Study", "light") for h in (True, False)], ['לא מצאתי אור ב"Study".', 'I found no light in "Study".'])
        self.assertEqual([T.refuse(h, "none_there", "Study", "light", ["Hall", "Attic"], 8) for h in (True, False)],
                         ['לא מצאתי אור ב"Study". יש אורות ב: Hall, Attic. בלי חדר: 8 אורות. חדר בוחרים בדף ההגדרה.',
                          'I found no light in "Study". There are lights in: Hall, Attic. Without a room: 8 lights. The setup page puts them in rooms.'])
        self.assertEqual(T.refuse(False, "none_there", "Study", "light", [str(n) for n in range(20)]), 'I found no light in "Study".')

    def test_the_rest(self):
        self.assertEqual(T.ask(True, "verb", None, [LAMP]), "מה לעשות? להדליק או לכבות: מנורה?")
        self.assertEqual(T.ask(False, "verb", None, [("cover", "Shutter")]), "What should I do? Open or close: Shutter?")
        self.assertEqual(T.ask(True, "what", "on", [], ["מרתף"]), "מה להדליק (מרתף)? למשל את האור או את המזגן.")
        self.assertEqual(T.ask(False, "what", "off", []), "Turn off what? For example the light or the AC.")
        for hebrew in (True, False):
            for needs in ("room", "degrees"):
                self.assertTrue(T.ask(hebrew, needs, "on", []).endswith(("?", ".")))


def timing(at, off=None, days=(), verb="on", **more):
    """at, off: minutes of the day, or (what the sun does, minutes)"""
    times = [(first, At(*t) if isinstance(t, tuple) else At("clock", t)) for first, t in ((True, at), (False, off)) if t is not None]
    return V.PLAN.Plan(verb, tuple(times), tuple(days), **more)


class Timings(unittest.TestCase):
    def test_it_is_read_back_whole(self):
        once, tomorrow = {"once": THURSDAY}, THURSDAY + timedelta(1)
        for made, settings, hebrew, english in (
                (timing(1080, **once), {}, "מנורה: להדליק פעם אחת, היום ב-18:00. לשמור?", "מנורה: turn on once, today at 18:00. Save it?"),
                (timing(1080, 1200, **once), {}, "מנורה: להדליק פעם אחת, היום ב-18:00, ולכבות ב-20:00. לשמור?",
                 "מנורה: turn on once, today at 18:00, and off at 20:00. Save it?"),
                (timing(360, 420, WEEK), {}, "מנורה: להדליק כל יום ב-06:00 ולכבות ב-07:00. לשמור?", "מנורה: turn on every day at 06:00 and off at 07:00. Save it?"),
                (timing(("sunset", -30), None, ["shabbat_eve"]), {}, "מנורה: להדליק בכל ערב שבת 30 דקות לפני השקיעה. לשמור?",
                 "מנורה: turn on every Shabbat eve 30 minutes before sunset. Save it?"),
                (timing(("sunset", 0), ("sunrise", 0), WEEK, overnight=True), {}, "מנורה: להדליק כל יום בשקיעה ולכבות בזריחה (למחרת). לשמור?",
                 "מנורה: turn on every day at sunset and off at sunrise (the next day). Save it?"),
                (timing(1080, None, WEEK[:5], not_holy=True), {"mode": "heat", "temperature": 24},
                 "מנורה: להדליק (24°, חימום) כל שבוע בימים ראשון עד חמישי ב-18:00, לא בשבת ובחג. לשמור?",
                 "מנורה: turn on (24°, heating) every week from Sunday to Thursday at 18:00, not on Shabbat and holidays. Save it?"),
                (timing(1080, None, ["mon"], by_itself=150, cut=True), {},
                 "מנורה: להדליק כל יום שני ב-18:00. הוא נכבה לבד אחרי שעתיים וחצי, כי זה הכי הרבה שהוגדר לו. לשמור?",
                 "מנורה: turn on every Monday at 18:00. It turns itself off after 2 and a half hours, the longest it is set to. Save it?"),
                (timing(846, None, WEEK, start=tomorrow), {}, "מנורה: להדליק כל יום ב-14:06. מתחיל מחר. לשמור?",
                 "מנורה: turn on every day at 14:06. It starts tomorrow. Save it?")):
            with self.subTest(english):
                self.assertEqual([T.read_back(h, "מנורה", made, settings, THURSDAY) for h in (True, False)], [hebrew, english])

    def test_by_sunset_on_shabbat(self):
        """It may be Friday evening that was meant"""
        note = ("זה בשבת עצמה, לא בערב שבת.", "That is on Saturday itself, not on Shabbat eve.")
        for made, noted in ((timing(("sunset", -60), 1439, ["shabbat"]), True), (timing(("sunset", 0), None, ["sat"]), True), (timing(1200, None, ["shabbat"]), False),
                            (timing(("sunset", -60), None, ["shabbat_eve"]), False), (timing(("sunset", -60), None, WEEK), False)):
            with self.subTest(made):
                self.assertEqual([text in T.read_back(h, "A", made, {}, THURSDAY) for h, text in zip((True, False), note)], [noted, noted])

    def test_some_that_cannot_be_in_it(self):
        for hebrew in (True, False):
            said = T.read_back(hebrew, "A, B", timing(1080, once=THURSDAY), {}, THURSDAY, [("C", "not_set_up")])
            self.assertIn("C: ", said)
            self.assertTrue(said.endswith(("לשמור?", "Save it?")))

    def test_many_devices_are_counted(self):
        lamps = [("light", f"Lamp {n}") for n in range(9)]
        self.assertEqual([T.listed(h, [*lamps, ("ac", "AC")]) for h in (True, False)], ["9 אורות, מזגן אחד", "9 lights, 1 AC"])
        self.assertEqual([T.listed(False, lamps[:3], longest) for longest in (None, 40, 10)], ["Lamp 0, Lamp 1, Lamp 2", "Lamp 0, Lamp 1, Lamp 2", "3 lights"])
        self.assertEqual(T.listed(False, lamps[:1], 3), "Lamp 0")

    def test_what_is_missing(self):
        for needs, minutes, hebrew, english in (("hour", 0, "באיזו שעה?", "At what time?"), ("often", 0, "רק פעם אחת, או כל שבוע?", "Just once, or every week?"),
                                                ("end", 0, 'ומתי לכבות? אפשר גם "אחרי שעה".', 'And when should it turn off? It can also be "after an hour".'),
                                                ("half", 420, "בבוקר או בערב? 07:00 או 19:00?", "In the morning or in the evening? 07:00 or 19:00?"),
                                                ("half", 135, "בלילה או בצהריים? 02:15 או 14:15?", "At night or in the afternoon? 02:15 or 14:15?"),
                                                ("half", 720, "בצהריים או בחצות? 12:00 או 00:00?", "At noon or at midnight? 12:00 or 00:00?")):
            with self.subTest(english):
                self.assertEqual([T.ask_when(h, needs, Some(at=At("clock", minutes))) for h in (True, False)], [hebrew, english])

    def test_its_name(self):
        """As the timings page suggests one, and never one that there is"""
        for made, taken, hebrew, english in ((timing(1080, once=THURSDAY), [], "A · פעם אחת 31/12", "A · once 31/12"),
                                             (timing(1080, days=WEEK[:5]), [], "A · א׳–ה׳", "A · Sun–Thu"),
                                             (timing(1080, days=["sun", "mon", "wed"]), [], "A · א׳, ב׳, ד׳", "A · Sun, Mon, Wed"),
                                             (timing(1080, days=["shabbat_eve", "holiday_eve"]), [], "A · ערב שבת, ערב חג", "A · Shabbat eve, Holiday eve"),
                                             (timing(1080, days=WEEK), ["A · כל יום", "A · Every day"], "A · כל יום 18:00", "A · Every day 18:00"),
                                             (timing(("sunset", 0), days=WEEK), ["A · כל יום", "A · Every day"], "A · כל יום (2)", "A · Every day (2)")):
            with self.subTest(english):
                self.assertEqual([T.title(h, "A", made, set(taken)) for h in (True, False)], [hebrew, english])
        self.assertLessEqual(len(T.title(True, "א" * 100, timing(1080, days=WEEK), set())), 80)

    def test_it_was_saved(self):
        self.assertEqual(T.saved(False, None, THURSDAY), "Saved. It is on the timings page, and can be changed there.")
        self.assertEqual(T.saved(True, THURSDAY + timedelta(1), THURSDAY), "נשמר. מתחיל מחר. אפשר לראות ולשנות בדף התזמונים.")
        self.assertEqual([T.saved(h, None, THURSDAY, once=True) for h in (True, False)],
                         ["נשמר. אפשר לראות ולמחוק בדף התזמונים.", "Saved. It is on the timings page, and can be deleted there."])

    def test_a_day_with_its_date(self):
        for days, hebrew, english in ((0, "היום", "today"), (1, "מחר", "tomorrow"), (2, "בשבת 2/1", "on Saturday 2/1"), (3, "ביום ראשון 3/1", "on Sunday 3/1")):
            with self.subTest(english):
                self.assertEqual([T.day(h, THURSDAY + timedelta(days), THURSDAY, dated=True) for h in (True, False)], [hebrew, english])


class Telling(unittest.TestCase):
    def test_every_reason_has_words(self):
        for why in (*T.SAID, "not_understood", "unclear"):
            for hebrew in (True, False):
                self.assertTrue(T.refuse(hebrew, why, "23"))
        self.assertEqual(T.refuse(True, "not_understood"), "לא הבנתי. לא עשיתי כלום.")

    def test_what_is_on(self):
        self.assertEqual(T.which_are(True, "on", [LAMP, HEATER], []), "דולקים: מנורה, דוד.")
        self.assertEqual(T.which_are(False, "on", [], ["Lamp"]), "Nothing is on. Not connected: Lamp.")

    def test_states(self):
        self.assertEqual(T.states(True, [("מזגן", "on", 23, None), ("דוד", "on", None, datetime(2027, 3, 6, 18, 5)), ("אור", None, None, None)]),
                         "מזגן: דולק, 23°. דוד: דולק, נכבה ב-18:05. אור: לא מחובר.")
        self.assertEqual(T.temperatures(False, [("AC", 26), ("Other", None)]), "AC: 26°. Other: unknown.")

    def test_when(self):
        found = {"name": "דוד", "state": "off", "next": [("on", "היום ב-17:00"), ("off", "היום ב-19:00")], "unsure": False}
        self.assertEqual(T.when(True, "on", [found]), "דוד: כבוי עכשיו, נדלק היום ב-17:00, נכבה היום ב-19:00.")
        self.assertEqual(T.when(False, "off", [{**found, "name": "Boiler", "next": []}]), "Boiler: off now, no timing turns it off in the coming week.")
        on = {**found, "name": "Boiler", "state": "on", "next": [], "by_itself": True}
        self.assertEqual(T.when(False, "off", [on]), "Boiler: on now, and it turns itself off. The time isn't known yet, ask again in a moment.")
        self.assertIn("can't be told", T.when(False, None, [{**found, "next": [], "unsure": True}]))

    def test_the_day_and_the_time(self):
        today = date(2027, 3, 3)   # a Wednesday
        for day, hebrew, english in ((3, "היום ב-17:00", "today at 17:00"), (4, "מחר ב-17:00", "tomorrow at 17:00"), (6, "בשבת ב-17:00", "on Saturday at 17:00"),
                                     (7, "ביום ראשון ב-17:00", "on Sunday at 17:00"), (10, "ביום רביעי 10/3 ב-17:00", "on Wednesday 10/3 at 17:00")):
            local = datetime(2027, 3, day, 17)
            self.assertEqual((T.at(True, local, today), T.at(False, local, today)), (hebrew, english))

    def test_the_language_is_the_sentences(self):
        for text, language, hebrew in (("כבה", "en", True), ("turn off", "he", False), ("22", "he", True), ("22", "en", False)):
            self.assertEqual(T.in_hebrew(text, language), hebrew)


if __name__ == "__main__":
    unittest.main()
