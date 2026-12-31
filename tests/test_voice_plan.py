"""Tests for voice_plan.py: the timing that a sentence makes, on which day it runs, when it is refused, and the Scheduler's schedule."""

import os
import sys
import unittest
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import homes  # noqa: E402
import voice as V  # noqa: E402

P = V.PLAN
ZONE = ZoneInfo("Asia/Jerusalem")
THURSDAY = "2026-12-31T14:05"
WINTER, SUMMER = {"sunrise": time(6, 40), "sunset": time(16, 40)}, {"sunrise": time(5, 35), "sunset": time(19, 50)}
HOME = V.home_of(homes.big("en"))
BOILER, LIGHT = "turn on the boiler", "turn on the cellar light"
SHORT = {"turn_on": "on", "turn_off": "off", "open_cover": "open", "close_cover": "close"}


def sun(which, day):
    return datetime.combine(day, (SUMMER if 4 <= day.month <= 9 else WINTER)[which], ZONE)


def local(text):
    return datetime.fromisoformat(text).replace(tzinfo=ZONE)


def planned(text, now=THURSDAY, limit=150):
    """(what it does, the Plan or why there is none)"""
    found = V.TIMING.understand(text, HOME)
    kept = getattr(found, "kept", None)
    if kept is None or kept.needs != "yes":
        raise AssertionError(f"{text}: {V.shown(found)}")
    return kept.do, P.plan(kept.do, kept.when, local(now), sun, limit)


def schedule(text, now=THURSDAY, **more):
    do, made = planned(text, now, **more)
    if isinstance(made, str):
        raise AssertionError(f"{text}: {made}")
    return P.schedule(made, [t.entity or t.id for t in do.things], "A name", do.settings, "sensor.day_type", local(now), sun)


def line(text, now=THURSDAY, **more):
    """The days, and each time with what it does; or why there is none"""
    made = planned(text, now, **more)[1]
    if isinstance(made, str):
        return made
    s = schedule(text, now, **more)
    days = f"once {s['start_date']}" if s["repeat_type"] == "single" else ",".join(s["weekdays"]) + (f" from {s['start_date']}" if s["start_date"] else "")
    times = []
    for slot in s["timeslots"]:
        service = slot["actions"][0]["service"].split(".")[1]
        times.append(f"{slot['start'].removesuffix(':00')} {SHORT.get(service, service)}")
    return " ".join([days, *times])


class Plans(unittest.TestCase):
    def check(self, *lines, **more):
        for text, now, want in lines:
            with self.subTest(text, now=now):
                self.assertEqual(line(text, now or THURSDAY, **more), want)


class TheDay(Plans):
    def test_once_is_the_next_time_it_is_then(self):
        self.check((f"{LIGHT} at 18:00", None, "once 2026-12-31 18:00 on"),
                   (f"{LIGHT} at 13:00", None, "once 2027-01-01 13:00 on"),
                   (f"{LIGHT} tomorrow at 18:00", None, "once 2027-01-01 18:00 on"),
                   (f"{LIGHT} in an hour", None, "once 2026-12-31 15:05 on"),
                   (f"{LIGHT} in half an hour", "2026-12-31T23:45", "once 2027-01-01 00:15 on"),
                   (f"{LIGHT} at sunset", None, "once 2026-12-31 sunset+00:00 on"),
                   (f"{LIGHT} at sunset", "2026-12-31T16:50", "once 2027-01-01 sunset+00:00 on"))

    def test_a_time_that_is_over_or_too_near(self):
        self.check((f"{LIGHT} today at 13:00", None, "past"), (f"{LIGHT} at 14:06", None, "too_soon"),
                   (f"{LIGHT} at 14:07", None, "once 2026-12-31 14:07 on"), (f"{LIGHT} in one minute", None, "too_soon"),
                   (f"{LIGHT} half an hour before sunset", "2026-12-31T16:09", "too_soon"))

    def test_tonight_after_midnight_is_tomorrow(self):
        self.check((f"{LIGHT} tonight at 1", None, "once 2027-01-01 01:00 on"), (f"{LIGHT} tonight at 11", None, "once 2026-12-31 23:00 on"),
                   (f"{LIGHT} tonight at 1", "2027-01-01T00:30", "once 2027-01-01 01:00 on"))

    def test_a_weekday_once(self):
        self.check((f"{LIGHT} this Friday at 15:00", None, "once 2027-01-01 15:00 on"),
                   (f"{LIGHT} this Thursday at 15:00", None, "once 2026-12-31 15:00 on"),
                   (f"{LIGHT} next Thursday at 15:00", None, "once 2027-01-07 15:00 on"),
                   (f"{LIGHT} this Thursday at 13:00", None, "once 2027-01-07 13:00 on"))

    def test_on_the_night_the_clock_changes(self):
        """On Friday 26 March 2027 it is 3:00 right after 1:59"""
        self.check((f"{LIGHT} in 2 hours", "2027-03-26T01:30", "once 2027-03-26 04:30 on"))

    def test_regular_days(self):
        self.check((f"{BOILER} every day at 06:00", None, "daily 06:00 on"),
                   (f"{BOILER} Sunday to Thursday at 06:00", None, "sun,mon,tue,wed,thu 06:00 on"),
                   (f"{LIGHT} every day at 14:06", None, "daily from 2027-01-01 14:06 on"))    # inside its time it would run at once

    def test_one_of_its_times_was_just_now(self):
        self.check((f"{LIGHT} every day from 13:58 to 20:00", None, "daily from 2027-01-01 13:58 on 20:00 off"),
                   (f"{LIGHT} every day from 13:50 to 20:00", None, "daily 13:50 on 20:00 off"),
                   (f"{LIGHT} every Friday at 14:00", None, "fri 14:00 on"))

    def test_kinds_of_days(self):
        for text, conditions, how in (("on Shabbat eve every week at 15:00", [("is", "shabbat_eve")], "or"),
                                      ("every day except on Shabbat and holidays at 15:00", [("not", "shabbat"), ("not", "holiday")], "and"),
                                      ("every day at 15:00", [], None)):
            with self.subTest(text):
                s = schedule(f"{LIGHT} {text}")
                slot = s["timeslots"][0]
                self.assertEqual(([(c["match_type"], c["value"]) for c in slot["conditions"]], slot["condition_type"], s["weekdays"]), (conditions, how, ["daily"]))

    def test_just_before_it_is_saved(self):
        """Some time passed until the yes"""
        once, daily = planned(f"{LIGHT} at 14:10")[1], planned(f"{LIGHT} every day at 14:10")[1]
        self.assertEqual(P.again(once, local("2026-12-31T14:08"), sun), once)
        self.assertEqual(P.again(once, local("2026-12-31T14:09:30"), sun), "past")
        self.assertEqual((daily.start, P.again(daily, local("2026-12-31T14:09:30"), sun).start), (None, date(2027, 1, 1)))


class UntilWhen(Plans):
    def test_a_length_or_an_end(self):
        self.check((f"{LIGHT} at 18:00 for 2 hours", None, "once 2026-12-31 18:00 on 20:00 off"),
                   (f"{LIGHT} from 6 to 8 in the evening", None, "once 2026-12-31 18:00 on 20:00 off"),
                   (f"{LIGHT} at 18:00 for one minute", None, "close"), (f"{LIGHT} at 18:00 for 24 hours", None, "too_long"))

    def test_past_midnight_only_every_day(self):
        self.check((f"{LIGHT} every day from 22:00 to 01:00", None, "daily 01:00 off 22:00 on"),
                   (f"{LIGHT} from 22:00 to 01:00", None, "midnight"),
                   (f"{LIGHT} every day except on Shabbat and holidays from 22:00 to 01:00", None, "midnight"),
                   (f"{LIGHT} every Friday from 22:00 to 01:00", None, "midnight"),
                   (f"{LIGHT} from 22:00 until midnight", None, "once 2026-12-31 22:00 on 23:59 off"),
                   (f"{LIGHT} every day from 22:00 until midnight", None, "daily 00:00 off 22:00 on"))

    def test_a_boiler_turns_itself_off(self):
        for text, want in ((f"{BOILER} at 18:00", ("once 2026-12-31 18:00 on", 150, False)),
                           (f"{BOILER} at 18:00 for an hour", ("once 2026-12-31 18:00 on 19:00 off", None, False)),
                           (f"{BOILER} at 18:00 for 3 hours", ("once 2026-12-31 18:00 on", 150, True)),
                           (f"{BOILER} at 23:00 for 3 hours", ("once 2026-12-31 23:00 on", 150, True)),
                           (f"{BOILER} every day from 18:00 to 22:00", ("daily 18:00 on", 150, True)),
                           ("turn off the boiler at 18:00", ("once 2026-12-31 18:00 off", None, False))):
            with self.subTest(text):
                made = planned(text)[1]
                self.assertEqual((line(text), made.by_itself, made.cut), want)


class ByTheSun(Plans):
    def test_before_and_after(self):
        self.check((f"{LIGHT} every day at sunset", None, "daily sunset+00:00 on"),
                   (f"{LIGHT} every day half an hour before sunset", None, "daily sunset-00:30 on"),
                   (f"{LIGHT} every day an hour and a half after sunrise", None, "daily sunrise+01:30 on"),
                   ("close the shutter every day at sunset", None, "daily sunset+00:00 close"),
                   ("open the shutter every day 20 minutes after sunrise", None, "daily sunrise+00:20 open"))

    def test_until_an_hour_or_for_a_time(self):
        self.check((f"{LIGHT} every day at sunset until 23:00", None, "daily sunset+00:00 on 23:00 off"),
                   (f"{LIGHT} tomorrow from sunset until midnight", None, "once 2027-01-01 sunset+00:00 on 23:59 off"),
                   (f"{LIGHT} every day at sunset for 2 hours", None, "daily sunset+00:00 on sunset+02:00 off"),
                   (f"{BOILER} every day an hour before sunset for an hour", None, "daily sunset-01:00 on sunset+00:00 off"))

    def test_from_sunset_to_sunrise(self):
        """The Scheduler has a time by the sun on its own day: every day that is the same, once it isn't"""
        self.check((f"{LIGHT} every day from sunset to sunrise", None, "daily sunrise+00:00 off sunset+00:00 on"),
                   (f"{LIGHT} every day from 19:00 until half an hour after sunrise", None, "daily sunrise+00:30 off 19:00 on"),
                   (f"{LIGHT} from sunset to sunrise", None, "midnight"),
                   (f"{LIGHT} every Friday from sunset to sunrise", None, "midnight"),
                   (f"{LIGHT} at sunset for 8 hours", None, "midnight"))
        self.assertTrue(planned(f"{LIGHT} every day from sunset to sunrise")[1].overnight)

    def test_what_is_not_the_same_all_year(self):
        self.check((f"{LIGHT} every day at sunset until 18:00", None, "sun_moves"),     # in summer the sun sets after that
                   (f"{LIGHT} tomorrow at sunset until 18:00", None, "once 2027-01-01 sunset+00:00 on 18:00 off"),
                   (f"{LIGHT} every day 9 hours after sunset", None, "sun_far"), (f"{LIGHT} every day 7 hours before sunrise", None, "sun_far"))


class AsTheTimingsPage(unittest.TestCase):
    def test_how_long_it_is_tried_again(self):
        for text, want in (("at 07:00", [None]), ("from 07:00 to 09:00", ["07:10:00", "09:10:00"]), ("from 07:00 to 07:11", [None, "07:21:00"]),
                           ("from 07:00 to 23:55", ["07:10:00", None])):
            with self.subTest(text):
                self.assertEqual([t["stop"] for t in schedule(f"{LIGHT} tomorrow {text}")["timeslots"]], want)

    def test_at_midnight_of_a_kind_of_day(self):
        """The day entities change at midnight"""
        self.assertEqual(schedule("turn off the cellar light every Shabbat at 00:00")["timeslots"][0]["start"], "00:00:10")
        self.assertEqual(schedule("turn off the cellar light every day at midnight")["timeslots"][0]["start"], "00:00:00")

    def test_several_devices(self):
        """An action for each, at every time"""
        lights = ("light.cellar_lamp", "light.garden_lamp")
        for text, want in (("turn on the lights in the cellar and the garden from 19:00 to 20:00", [(f"light.turn_{do}", light) for do in ("on", "off") for light in lights]),
                           ("turn off the cellar light and the cellar AC at 19:00", [("light.turn_off", "light.cellar_lamp"), ("switch.turn_off", "switch.cellar_ac")])):
            with self.subTest(text):
                self.assertEqual([(a["service"], a["entity_id"]) for t in schedule(text)["timeslots"] for a in sorted(t["actions"], key=lambda a: a["entity_id"])], want)

    def test_an_ac(self):
        """Always with the product's own switch, or its action when there are settings"""
        for text, want in (("turn on the cellar AC at 19:00", ("switch.turn_on", {})), ("turn off the cellar AC at 19:00", ("switch.turn_off", {})),
                           ("set the cellar AC to heat 24 degrees at 19:00", (f"{P.DOMAIN}.turn_on_with", {"mode": "heat", "temperature": 24}))):
            with self.subTest(text):
                self.assertEqual(schedule(text)["timeslots"][0]["actions"], [{"service": want[0], "entity_id": "switch.cellar_ac", "service_data": want[1]}])


if __name__ == "__main__":
    unittest.main()
