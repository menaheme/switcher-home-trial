"""Tests for day_kinds.py: the holidays' dates, and what each day is."""

import os
import sys
import unittest
from datetime import date, timedelta

# Last: calendar.py and select.py there have the names of Python's own
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components", "switcher_home_trial"))
import day_kinds as K  # noqa: E402

# The days of rest in Israel by Hebcal (hebcal.com), read on 2026-12-30
KNOWN = {
    2026: "04-02 04-08 05-22 09-12 09-13 09-21 09-26 10-03", 2027: "04-22 04-28 06-11 10-02 10-03 10-11 10-16 10-23",
    2028: "04-11 04-17 05-31 09-21 09-22 09-30 10-05 10-12", 2030: "04-18 04-24 06-07 09-28 09-29 10-07 10-12 10-19",
    2035: "04-24 04-30 06-13 10-04 10-05 10-13 10-18 10-25", 2040: "03-29 04-04 05-18 09-08 09-09 09-17 09-22 09-29",
}
R, SE, S, HE, H = K.KINDS


def day(text):
    return date.fromisoformat(text)


def saved(added=(), removed=(), **manual):
    """`added`: (start, end). `manual`: d2027_03_01="shabbat"."""
    return {"added": [{"uid": f"u{n}", "start": start, "end": end, "summary": "Ours"} for n, (start, end) in enumerate(added)],
            "removed": list(removed), "manual": {d[1:].replace("_", "-"): kind for d, kind in manual.items()}}


def kinds(what, first, count):
    return [K.kind(what, day(first) + timedelta(days=n)) for n in range(count)]


class Holidays(unittest.TestCase):
    def test_known_dates(self):
        for year, known in KNOWN.items():
            with self.subTest(year):
                found = K.holidays(date(year, 1, 1), date(year, 12, 31))
                days = [e.first + timedelta(days=n) for e in found for n in range((e.last - e.first).days + 1)]
                self.assertEqual([d.strftime("%m-%d") for d in days], known.split())

    def test_every_year_follows_the_rules(self):
        for year in range(2000, 2200):
            found = {e.summary: e.first for e in K.holidays(date(year, 1, 1), date(year, 12, 31))}
            self.assertEqual(len(found), 7, year)
            self.assertIn(found["Rosh Hashana"].weekday(), (0, 1, 3, 5), year)   # never Sunday, Wednesday or Friday
            self.assertIn(found["Passover"].weekday(), (6, 1, 3, 5), year)

    def test_a_range(self):
        self.assertEqual([e.summary for e in K.holidays(day("2027-10-03"), day("2027-10-11"))], ["Rosh Hashana", "Yom Kippur"])   # its second day
        self.assertEqual(K.holidays(day("2027-11-01"), day("2028-03-01")), [])
        self.assertEqual(K.holidays(day("2027-04-22"), day("2027-04-22"), hebrew=True)[0].summary, "פסח")
        self.assertTrue(K.holidays(date.min, date(3, 1, 1)) and K.holidays(date(9997, 1, 1), date.max))

    def test_which_are_computed(self):
        self.assertEqual([K.is_computed(uid) for uid in ("yomtov-2027-04-22", "yomtov-2027-04-23", "2027-04-22x", "yomtov-", "u1")],
                         [True, False, False, False, False])


class Kinds(unittest.TestCase):
    def test_an_ordinary_week(self):
        self.assertEqual(kinds(saved(), "2027-03-04", 4), [R, SE, S, R])   # Thursday to Sunday

    def test_holidays_and_shabbat_together(self):
        for what, first, expected in (
            ("a holiday on a Thursday: Friday is Shabbat's eve", "2027-04-21", [HE, H, SE, S, R]),
            ("a holiday on a Friday: no eve between them", "2027-06-10", [HE, H, S, R]),
            ("Rosh Hashana on Saturday and Sunday", "2027-10-01", [HE, H, H, R]),
            ("Yom Kippur, and Sukkot on a Saturday", "2027-10-10", [HE, H, R, R, R, HE, H, R]),
        ):
            with self.subTest(what):
                self.assertEqual(kinds(saved(), first, len(expected)), expected)

    def test_a_removed_holiday(self):
        self.assertEqual(kinds(saved(removed=["yomtov-2027-04-22"]), "2027-04-21", 4), [R, R, SE, S])
        self.assertEqual(kinds(saved(removed=["yomtov-2027-10-16"]), "2027-10-15", 3), [SE, S, R])   # Shabbat all the same

    def test_added_days(self):
        self.assertEqual(kinds(saved([("2027-03-01", "2027-03-03")]), "2027-02-28", 4), [HE, H, H, R])
        for end, expected in (("2027-03-02T00:00:00+02:00", [HE, H, R]), ("2027-03-02T01:00:00+02:00", [HE, H, H])):
            with self.subTest(end):
                self.assertEqual(kinds(saved([("2027-03-01T18:00:00+02:00", end)]), "2027-02-28", 3), expected)
        self.assertEqual(kinds(saved([("2027-03-01T18:00:00+02:00", "2027-03-01T18:00:00+02:00")]), "2027-02-28", 3), [HE, H, R])

    def test_events_are_in_order(self):
        found = K.events(saved([("2027-04-25", "2027-04-26"), ("2027-04-22T09:00:00+03:00", "2027-04-22T10:00:00+03:00")]), day("2027-04-20"), day("2027-04-30"))
        self.assertEqual([e.summary for e in found], ["Passover", "Ours", "Ours", "Seventh day of Passover"])


class Manual(unittest.TestCase):
    def test_a_choice_is_for_that_day(self):
        self.assertEqual(kinds(saved(d2027_03_02=H), "2027-03-01", 3), [R, H, R])   # and the day before stays what it was
        self.assertEqual(kinds(saved(d2027_03_06=R), "2027-03-05", 3), [SE, R, R])

    def test_after_an_eve_comes_its_holy_day(self):
        self.assertEqual(kinds(saved(d2027_03_01=SE), "2027-03-01", 3), [SE, S, R])
        self.assertEqual(kinds(saved(d2027_03_01=HE), "2027-03-01", 3), [HE, H, R])
        self.assertEqual(kinds(saved(d2027_03_01=HE, d2027_03_02=K.AUTO), "2027-03-01", 3), [HE, R, R])   # it was called off
        self.assertEqual(kinds(saved(d2027_03_01=HE, d2027_03_02=HE), "2027-03-01", 4), [HE, HE, H, R])

    def test_reason(self):
        what = saved([("2027-03-06", "2027-03-07")], d2027_03_01=HE, d2027_03_04=R)
        self.assertEqual([K.reason(what, day(f"2027-03-{d}")) for d in ("01", "02", "03", "04", "06", "13")],
                         ["manual", "manual", "none", "manual", "holiday", "saturday"])

    def test_old_choices_are_dropped(self):
        what = saved(d2027_02_20=S, d2027_02_24=H, d2027_03_02=H)
        self.assertEqual(K.choose(what, day("2027-03-02"), S), {"2027-02-24": H, "2027-03-02": S})

    def test_by_the_calendar_again(self):
        self.assertEqual(K.choose(saved(d2027_03_02=H), day("2027-03-02"), K.AUTO), {})
        eve = {"2027-03-01": K.SHABBAT_EVE}
        self.assertEqual(K.choose({**saved(), "manual": eve}, day("2027-03-02"), K.AUTO), {**eve, "2027-03-02": K.AUTO})


if __name__ == "__main__":
    unittest.main()
