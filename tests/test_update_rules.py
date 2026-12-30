"""Tests for update_rules.py: which versions are installed by themselves, when, and on which nights not."""

import os
import sys
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402

R = F.load_from_package(os.path.join(HERE, "..", "custom_components", "switcher_home_trial"), "update_rules")
NOW = datetime(2027, 3, 1, 3, 10, tzinfo=ZoneInfo("Asia/Jerusalem"))
DAY = timedelta(days=1)
WEEKDAYS = ["regular"] * 3


class Versions(unittest.TestCase):
    def test_only_plain_ones(self):
        self.assertEqual(R.numbers("core", "2027.2.1"), (2027, 2, 1))
        self.assertEqual(R.numbers("component", "v3.3.9"), (3, 3, 9))
        self.assertEqual(R.numbers("os", "17.1"), (17, 1))
        for kind, version in (("core", "2027.3.0b2"), ("core", "2027.3"), ("os", "17.1.rc1"), ("card", "4.0.0-beta"), ("card", "a1b2c3d"), ("card", None)):
            self.assertIsNone(R.numbers(kind, version), version)

    def test_when_one_was_first_seen(self):
        first = R.see(None, "core", "2027.3.0", NOW)
        self.assertEqual(R.see(first, "core", "2027.3.0", NOW + DAY), first)
        self.assertEqual(R.see(first, "core", "2027.4.0b1", NOW + DAY), first)
        correction = R.see(first, "core", "2027.3.1", NOW + DAY)
        self.assertEqual((correction["since"], correction["series_since"]), ((NOW + DAY).isoformat(), NOW.isoformat()))
        self.assertEqual(R.see(correction, "core", "2027.4.0", NOW + 2 * DAY)["series_since"], (NOW + 2 * DAY).isoformat())


class Plans(unittest.TestCase):
    def plan(self, kind, old, new, days=30, series_days=None, skipped=None, failed=None):
        """(in how many days, by itself), for a version first seen this many days ago"""
        since, series_since = ((NOW - n * DAY).isoformat() for n in (days, days if series_days is None else series_days))
        seen = {"version": new, "since": since, "series": R.series(kind, new), "series_since": series_since}
        plan = R.plan(kind, old, new, skipped, seen, {v: (NOW - n * DAY).isoformat() for v, n in (failed or {}).items()}, NOW)
        return plan and ((plan.at - NOW) / DAY, plan.by_itself)

    def test_a_correction_waits_a_few_days(self):
        self.assertEqual(self.plan("core", "2027.2.1", "2027.2.2", days=1), (2, True))
        self.assertEqual(self.plan("card", "4.0.1", "4.1.0", days=0), (7, True))
        self.assertEqual(self.plan("component", "3.3.9", "3.4.0", days=20), (-6, True))

    def test_a_monthly_version_waits_for_its_first_correction_and_two_weeks(self):
        self.assertIsNone(self.plan("core", "2027.2.3", "2027.3.0", days=30))
        self.assertEqual(self.plan("core", "2027.2.3", "2027.3.1", days=1, series_days=5), (9, True))
        self.assertEqual(self.plan("core", "2027.2.3", "2027.3.4", days=1, series_days=20), (2, True))
        self.assertEqual(self.plan("os", "17.2", "18.1", days=1, series_days=3), (11, True))

    def test_a_major_version_is_for_a_person(self):
        self.assertEqual(self.plan("component", "3.3.9", "4.0.0", days=2), (12, False))
        self.assertEqual(self.plan("product", "1.9.0", "2.0.0", days=20), (-6, False))

    def test_nothing_to_install(self):
        self.assertIsNone(self.plan("card", "4.0.1", "4.0.1"))
        self.assertIsNone(self.plan("card", "4.0.1", "4.0.0"))
        self.assertIsNone(self.plan("card", "4.0.1", "4.0.2", skipped="4.0.2"))
        self.assertIsNone(R.plan("card", None, "4.0.2", None, None, {}, NOW))

    def test_one_that_failed_lately_is_left(self):
        self.assertIsNone(self.plan("card", "4.0.1", "4.0.2", failed={"4.0.2": 5}))
        self.assertEqual(self.plan("card", "4.0.1", "4.0.2", failed={"4.0.2": 15})[1], True)
        self.assertEqual(self.plan("card", "4.0.1", "4.0.3", failed={"4.0.2": 5})[1], True)
        self.assertIsNone(self.plan("core", "2027.2.3", "2027.3.2", failed={"2027.3.1": 5}))


class Nights(unittest.TestCase):
    def why(self, now=NOW, kinds=WEEKDAYS, on_duty=False, due=None, backup=None, busy=False, last=None):
        return R.why_not_now(now, kinds, on_duty, due, backup, busy, last)

    def test_the_hour(self):
        self.assertIsNone(self.why())
        for hour, minute in ((2, 59), (4, 30), (12, 0)):
            self.assertEqual(self.why(NOW.replace(hour=hour, minute=minute)), "hour")

    def test_not_near_a_holy_day(self):
        for n in range(3):
            self.assertEqual(self.why(kinds=[*["regular"] * n, "holiday", *["regular"] * (2 - n)]), "holy_day")
        self.assertEqual(self.why(on_duty=True), "holy_day")
        self.assertIsNone(self.why(kinds=["regular", "regular", "shabbat_eve"]))

    def test_not_near_a_schedule_or_a_backup(self):
        soon, later = NOW + timedelta(minutes=30), NOW + timedelta(minutes=40)
        self.assertEqual((self.why(due=soon), self.why(due=later)), ("schedule", None))
        self.assertEqual((self.why(backup=soon), self.why(backup=later), self.why(backup=NOW - DAY)), ("busy", None, None))
        self.assertEqual(self.why(busy=True), "busy")

    def test_one_a_night(self):
        self.assertEqual((self.why(last=NOW - timedelta(minutes=30)), self.why(last=NOW - DAY)), ("recent", None))


if __name__ == "__main__":
    unittest.main()
