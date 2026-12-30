"""Tests for voice_texts.py: what a spoken sentence is answered."""

import os
import sys
import unittest
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voice as V  # noqa: E402

T = V.TEXTS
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

    def test_the_rest(self):
        self.assertEqual(T.ask(True, "verb", None, [LAMP]), "מה לעשות? להדליק או לכבות: מנורה?")
        self.assertEqual(T.ask(False, "verb", None, [("cover", "Shutter")]), "What should I do? Open or close: Shutter?")
        self.assertEqual(T.ask(True, "what", "on", [], ["מרתף"]), "מה להדליק (מרתף)? למשל את האור או את המזגן.")
        self.assertEqual(T.ask(False, "what", "off", []), "Turn off what? For example the light or the AC.")
        for hebrew in (True, False):
            for needs in ("room", "degrees"):
                self.assertTrue(T.ask(hebrew, needs, "on", []).endswith(("?", ".")))


class Telling(unittest.TestCase):
    def test_every_reason_has_words(self):
        for why in ("dropped", "one", "not", "except", "later", "not_so", "only_boiler", "not_understood", "unclear", "degrees", "not_there"):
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
