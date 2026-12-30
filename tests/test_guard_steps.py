"""Tests for guard_steps.py: when the guard corrects a device, when it gives up, and what it tells afterwards."""

import os
import sys
import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402

S = F.load_from_package(os.path.join(HERE, "..", "custom_components", "switcher_home_trial"), "guard_steps")
START = datetime(2027, 3, 5, 18, tzinfo=UTC)
LAMP = "light.lamp"


class Evening:
    """Runs the steps once a minute for one device that a schedule turned on at START, as guard.py does."""

    def __init__(self, keep=True, only_off=(), on=True, works=True):
        self.keep, self.only_off, self.works = keep, only_off, works
        self.wanted = {LAMP: SimpleNamespace(on=on, since=START, schedule="Evening")}
        self.now, self.state, self.log = START, ("on" if on else "off", START), []

    def switch(self, to):
        self.state = (to, self.now)

    def minutes(self, n):
        """[(minutes since START, what)] of what was written in them"""
        before = len(self.log)
        for _ in range(n):
            self.now += timedelta(minutes=1)
            states = {LAMP: self.state} if self.state else {}
            for what, device in S.steps(self.wanted, states, self.log, self.now, self.keep, self.only_off):
                if what == S.FIX:
                    what = S.FIXED if self.works else S.FAILED
                    if self.works:
                        self.switch("on" if self.wanted[LAMP].on else "off")
                self.log.append({"at": self.now.isoformat(), "what": what, "entity_id": device, "want": "on" if self.wanted[device].on else "off", "schedule": "Evening"})
        return [(int((datetime.fromisoformat(e["at"]) - START).total_seconds() / 60), e["what"]) for e in self.log[before:]]


class Steps(unittest.TestCase):
    def test_nothing_while_it_is_right(self):
        self.assertEqual(Evening().minutes(60), [])

    def test_corrects_it_after_a_minute(self):
        e = Evening()
        e.minutes(30)
        e.switch("off")
        self.assertEqual(e.minutes(5), [(31, "saw"), (31, "fixed"), (32, "right")])

    def test_gives_the_schedule_two_minutes(self):
        e = Evening()
        e.state = ("off", START - timedelta(hours=1))
        self.assertEqual(e.minutes(3), [(2, "saw"), (2, "fixed"), (3, "right")])

    def test_only_watching(self):
        e = Evening(keep=False)
        e.minutes(30)
        e.switch("off")
        self.assertEqual(e.minutes(20), [(31, "saw")])
        e.switch("on")
        self.assertEqual(e.minutes(2), [(51, "right")])

    def test_gives_up_after_three_in_an_hour_and_tries_again_after_it(self):
        e = Evening()
        e.minutes(9)
        written = []
        for _ in range(5):   # someone insists
            e.switch("off")
            written += e.minutes(3)
        self.assertEqual([w for _, w in written].count("fixed"), 3)
        self.assertEqual([w for _, w in written].count("gave_up"), 1)
        self.assertEqual(e.state[0], "off")
        self.assertIn("fixed", [w for _, w in e.minutes(60)])

    def test_a_failure_counts_too(self):
        e = Evening(works=False)
        e.state = ("off", START)
        self.assertEqual(e.minutes(30), [(2, "saw"), (2, "failed"), (3, "failed"), (4, "failed"), (5, "gave_up")])

    def test_a_boiler_is_only_turned_off(self):
        e = Evening(only_off=(LAMP,))
        e.state = ("off", START)
        self.assertEqual(e.minutes(10), [(2, "saw")])
        e = Evening(only_off=(LAMP,), on=False)
        e.switch("on")
        self.assertEqual(e.minutes(3), [(2, "saw"), (2, "fixed"), (3, "right")])

    def test_one_that_is_not_connected_waits(self):
        e = Evening()
        e.state = None
        self.assertEqual(e.minutes(10), [])


class Episodes(unittest.TestCase):
    def test_each_time_it_was_wrong(self):
        e = Evening()
        e.minutes(9)
        e.switch("off")
        e.minutes(20)
        e.works = False
        e.switch("off")
        e.minutes(3)
        first, second = S.episodes(e.log)
        self.assertEqual((first["want"], first["schedule"], first["fixed"], first["failed"], first["gave_up"]), ("on", "Evening", 1, 0, 0))
        self.assertEqual(first["to"], (START + timedelta(minutes=11)).isoformat())
        self.assertEqual((second["to"], second["fixed"], second["failed"], second["gave_up"]), (None, 0, 2, 1))   # the first correction counts in the hour

    def test_none(self):
        self.assertEqual(S.episodes([]), [])


if __name__ == "__main__":
    unittest.main()
