"""Tests for guard_rules.py: when the guard is on duty, and what it wants of each device."""

import os
import sys
import unittest
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402

G = F.load_from_package(os.path.join(HERE, "..", "custom_components", "switcher_home_trial"), "guard_rules")
NOTHING = {"added": [], "removed": [], "manual": {}}
ZONE = ZoneInfo("Asia/Jerusalem")
SUN = {"sunrise": time(6, 30), "sunset": time(17, 0)}
IDS = {"day_type": "sensor.day", "shabbat": "binary_sensor.shabbat", "shabbat_eve": "binary_sensor.eve", "holy_day": "binary_sensor.holy"}
GROUPS = {"light.all": ["light.a", "light.b"], "cover.c": []}

# 2027-03-05 is a regular Friday. Rosh Hashana 2027 is on Saturday 2 and Sunday 3 October, its eve on Friday
FRIDAY, SATURDAY, SUNDAY = "2027-03-05", "2027-03-06", "2027-03-07"


def sun(which, day):
    return datetime.combine(day, SUN[which], ZONE)


def local(text):
    return datetime.fromisoformat(text).replace(tzinfo=ZONE)


def on(kinds, match="is", kind="or"):
    return {"conditions": [{"entity_id": "sensor.day", "match_type": match, "value": k} for k in kinds.split()], "condition_type": kind}


def schedule(name, *slots, enabled=True, **more):
    """slots: (start, service, entity[, conditions[, settings]])"""
    timeslots = [{"start": f"{start}:00", "stop": None, "actions": [{"service": service, "entity_id": entity, "service_data": dict(*rest[1:])}], **(rest[0] if rest else {})}
                 for start, service, entity, *rest in slots]
    return {"schedule_id": name, "name": name, "enabled": enabled, "weekdays": ["daily"], "repeat_type": "repeat", "timeslots": timeslots, **more}


def wanted(now, *schedules, saved=NOTHING):
    found, warnings = G.wanted(saved, local(now), ZONE, sun, schedules, IDS, lambda e: GROUPS.get(e, [e]))
    return {device: ("on" if w.on else "off", w.since.astimezone(ZONE).strftime("%m-%d %H:%M"), w.schedule) for device, w in found.items()}, warnings


SHABBAT_LIGHT = schedule("Shabbat light", ("17:30", "light.turn_on", "light.a", on("shabbat_eve")), ("23:00", "light.turn_off", "light.a", on("shabbat_eve")),
                         ("08:00", "light.turn_on", "light.a", on("shabbat")))


class Duty(unittest.TestCase):
    def window(self, day, saved=NOTHING):
        w = G.window(saved, date.fromisoformat(day), ZONE, sun)
        return w and tuple(t.astimezone(ZONE).strftime("%m-%d %H:%M") for t in (w.start, w.end))

    def test_a_shabbat_from_sunset_to_after_sunset(self):
        for day in (FRIDAY, SATURDAY):
            self.assertEqual(self.window(day), ("03-05 17:00", "03-06 17:20"))
        self.assertIsNone(self.window(SUNDAY))

    def test_a_holiday_of_two_days_is_one_run(self):
        for day in ("2027-10-01", "2027-10-02", "2027-10-03"):
            self.assertEqual(self.window(day), ("10-01 17:00", "10-03 17:20"))
        self.assertIsNone(self.window("2027-10-04"))

    def test_a_holy_day_without_an_eve_starts_at_midnight(self):
        saved = {**NOTHING, "manual": {"2027-03-02": "regular", "2027-03-03": "holiday"}}
        self.assertEqual(self.window("2027-03-03", saved), ("03-03 00:00", "03-03 17:20"))

    def test_an_eve_that_was_chosen_today(self):
        saved = {**NOTHING, "manual": {"2027-03-02": "holiday_eve"}}
        self.assertEqual(self.window("2027-03-02", saved), ("03-02 17:00", "03-03 17:20"))

    def test_a_shabbat_that_was_cancelled(self):
        self.assertIsNone(self.window(SATURDAY, {**NOTHING, "manual": {SATURDAY: "regular"}}))

    def test_in_utc_also_when_the_clock_changes(self):
        """In 2027 summer time starts on Friday 26 March, at 2:00"""
        w = G.window(NOTHING, date(2027, 3, 26), ZONE, sun)
        self.assertEqual((w.start, w.end), (datetime(2027, 3, 26, 14, tzinfo=UTC), datetime(2027, 3, 27, 14, 20, tzinfo=UTC)))
        self.assertEqual(w.end - w.start, timedelta(hours=24, minutes=20))


class Wants(unittest.TestCase):
    def test_the_last_time_that_ran(self):
        for now, want in ((f"{FRIDAY}T17:29", {}), (f"{FRIDAY}T17:30", {"light.a": ("on", "03-05 17:30", "Shabbat light")}),
                          (f"{SATURDAY}T07:00", {"light.a": ("off", "03-05 23:00", "Shabbat light")}),
                          (f"{SATURDAY}T09:00", {"light.a": ("on", "03-06 08:00", "Shabbat light")}), (f"{SUNDAY}T09:00", {})):
            with self.subTest(now):
                self.assertEqual(wanted(now, SHABBAT_LIGHT), (want, []))

    def test_the_second_day_of_a_holiday_goes_on_from_the_first(self):
        s = schedule("Holiday", ("18:00", "light.turn_on", "light.a", on("holiday_eve")))
        self.assertEqual(wanted("2027-10-03T10:00", s)[0], {"light.a": ("on", "10-01 18:00", "Holiday")})

    def test_everyday_schedules_count_only_for_a_device_with_one_for_special_days(self):
        night = schedule("Night", ("01:00", "light.turn_off", "light.all"))
        self.assertEqual(wanted(f"{SATURDAY}T07:00", night), ({}, []))
        self.assertEqual(wanted(f"{SATURDAY}T07:00", night, SHABBAT_LIGHT)[0], {"light.a": ("off", "03-06 01:00", "Night")})

    def test_one_that_is_not_for_holy_days(self):
        weekday = schedule("Weekday", ("18:00", "light.turn_off", "light.a", on("shabbat holiday", "not", "and")))
        self.assertEqual(wanted(f"{FRIDAY}T18:30", weekday, SHABBAT_LIGHT)[0], {"light.a": ("off", "03-05 18:00", "Weekday")})
        self.assertEqual(wanted(f"{SATURDAY}T18:30", weekday, SHABBAT_LIGHT)[0], {"light.a": ("on", "03-06 08:00", "Shabbat light")})

    def test_the_same_minute(self):
        """The one for special days counts, in any order"""
        daily = schedule("Daily", ("17:30", "light.turn_off", "light.a"))
        for schedules in ((daily, SHABBAT_LIGHT), (SHABBAT_LIGHT, daily)):
            found, warnings = wanted(f"{FRIDAY}T18:00", *schedules)
            self.assertEqual(found, {"light.a": ("on", "03-05 17:30", "Shabbat light")})
            self.assertEqual([(w["code"], w["entity_id"], w["schedules"]) for w in warnings], [("conflict", "light.a", ["Daily", "Shabbat light"])])

    def test_groups_and_what_is_not_kept(self):
        s = schedule("Group", ("17:30", "light.turn_on", "light.all", on("shabbat_eve")), ("17:30", "cover.close_cover", "cover.c", on("shabbat_eve")))
        self.assertEqual(wanted(f"{FRIDAY}T18:00", s), ({d: ("on", "03-05 17:30", "Group") for d in ("light.a", "light.b")}, []))

    def test_dates_weekdays_and_schedules_that_are_off(self):
        for more, there in (({"enabled": False}, False), ({"start_date": SATURDAY}, False), ({"start_date": FRIDAY, "end_date": FRIDAY}, True),
                            ({"end_date": "2027-03-04"}, False), ({"weekdays": ["fri"]}, True), ({"weekdays": ["sat", "sun"]}, False)):
            with self.subTest(more):
                s = schedule("S", ("17:30", "light.turn_on", "light.a", on("shabbat_eve")), **more)
                self.assertEqual(bool(wanted(f"{FRIDAY}T18:00", s)[0]), there)

    def test_times_by_the_sun(self):
        for start, at in (("sunset-00:30", "16:30"), ("sunset+01:15", "18:15"), ("sunrise+00:00", "06:30"), ("sunrise-08:00", "00:00"), ("sunset+09:00", "23:59")):
            with self.subTest(start):
                s = schedule("Sun", (start, "light.turn_on", "light.a", on("shabbat_eve")))
                self.assertEqual(wanted(f"{SATURDAY}T00:00", s)[0], {"light.a": ("on", f"03-05 {at}", "Sun")})

    def test_times_without_seconds(self):
        """The Scheduler keeps them as they were written"""
        for start, at in (("23:30", "23:30"), ("7:05", "07:05"), ("sunset-01:20", "15:40")):
            with self.subTest(start):
                s = schedule("Short", ("00:00", "light.turn_on", "light.a", on("shabbat_eve")))
                s["timeslots"][0]["start"] = start
                self.assertEqual(wanted(f"{SATURDAY}T06:00", s), ({"light.a": ("on", f"03-05 {at}", "Short")}, []))

    def test_an_ac_with_settings(self):
        s = schedule("AC", ("17:30", f"{G.DOMAIN}.turn_on_with", "switch.ac", on("shabbat_eve"), {"mode": "heat", "temperature": 22}))
        found, _ = G.wanted(NOTHING, local(f"{FRIDAY}T18:00"), ZONE, sun, [s], IDS, lambda e: [e])
        self.assertEqual((found["switch.ac"].on, found["switch.ac"].settings), (True, {"mode": "heat", "temperature": 22}))

    def test_conditions_on_the_other_day_entities(self):
        def one(entity, value, match="is"):
            return {"conditions": [{"entity_id": entity, "match_type": match, "value": value}]}
        for conditions, days in ((one("binary_sensor.shabbat", "on"), [SATURDAY]), (one("binary_sensor.eve", "off", "not"), [FRIDAY]), (one("binary_sensor.holy", "on"), [SATURDAY])):
            with self.subTest(conditions):
                s = schedule("S", ("01:00", "light.turn_on", "light.a", conditions))
                self.assertEqual([d for d in (FRIDAY, SATURDAY) if wanted(f"{d}T02:00", s)[0].get("light.a", ("", ""))[1].startswith(d[5:])], days)

    def test_what_cannot_be_understood_leaves_its_device_alone(self):
        other = {"conditions": [{"entity_id": "input_boolean.guests", "match_type": "is", "value": "on"}]}
        both = {"conditions": [*on("shabbat")["conditions"], *other["conditions"]], "condition_type": "and"}
        for name, puzzle in {"another condition": schedule("P", ("18:00", "light.turn_off", "light.a", other)),
                             "a toggle": schedule("P", ("18:00", "light.toggle", "light.a")),
                             "only once": schedule("P", ("18:00", "light.turn_off", "light.a"), repeat_type="single"),
                             "workdays": schedule("P", ("18:00", "light.turn_off", "light.a"), weekdays=["workday"]),
                             "no holiday schedule but this": schedule("P", ("18:00", "light.turn_off", "light.a", both))}.items():
            with self.subTest(name):
                rest = [] if "no holiday" in name else [SHABBAT_LIGHT]
                found, warnings = wanted(f"{FRIDAY}T18:30", puzzle, *rest)
                self.assertEqual(found, {})
                self.assertEqual(warnings, [{"code": "not_understood", "entity_id": "light.a", "schedules": ["P"]}])
        self.assertEqual(wanted(f"{FRIDAY}T18:30", schedule("P", ("18:00", "light.turn_off", "light.a", other))), ({}, []))


def for_once(name, *slots, day=FRIDAY, **more):
    return schedule(name, *slots, repeat_type="single", start_date=day, end_date=day, **more)


class Once(unittest.TestCase):
    """For one day only, as a spoken one. The Scheduler deletes it after its last time."""

    OFF = for_once("Once", ("19:00", "light.turn_off", "light.a"))

    def seen(self, now, *schedules, seen=None):
        return G.once(seen or {}, local(now), ZONE, sun, schedules)

    def test_it_counts_on_its_day(self):
        for now, want in ((f"{FRIDAY}T18:59", ("on", "03-05 17:30", "Shabbat light")), (f"{FRIDAY}T19:00", ("off", "03-05 19:00", "Once")),
                          (f"{SATURDAY}T09:00", ("on", "03-06 08:00", "Shabbat light"))):
            with self.subTest(now):
                self.assertEqual(wanted(now, self.OFF, SHABBAT_LIGHT), ({"light.a": want}, []))

    def test_one_that_ran_is_kept_when_it_is_gone(self):
        seen = self.seen(f"{FRIDAY}T18:59", self.OFF, SHABBAT_LIGHT)
        self.assertEqual(list(seen), ["Once"])
        after = self.seen(f"{FRIDAY}T19:01", SHABBAT_LIGHT, seen=seen)
        self.assertEqual(wanted(f"{FRIDAY}T19:01", *after.values(), SHABBAT_LIGHT)[0], {"light.a": ("off", "03-05 19:00", "Once")})

    def test_one_that_was_deleted_before_its_time(self):
        self.assertEqual(self.seen(f"{FRIDAY}T18:59", seen=self.seen(f"{FRIDAY}T18:00", self.OFF)), {})

    def test_one_that_was_deleted_between_its_times(self):
        both = for_once("Both", ("18:00", "light.turn_on", "light.a"), ("20:00", "light.turn_off", "light.a"))
        after = self.seen(f"{FRIDAY}T19:00", seen=self.seen(f"{FRIDAY}T18:00", both))
        self.assertEqual([t["start"] for t in after["Both"]["timeslots"]], ["18:00:00"])
        self.assertEqual([t["start"] for t in self.seen(f"{FRIDAY}T21:00", seen=after)["Both"]["timeslots"]], ["18:00:00"])

    def test_only_while_it_can_matter(self):
        self.assertEqual(self.seen(f"{FRIDAY}T18:00", {**self.OFF, "enabled": False}), {})
        self.assertEqual(self.seen("2027-04-05T18:00", seen=self.seen(f"{FRIDAY}T18:00", self.OFF)), {})

    def test_when_it_is_next(self):
        found, puzzling = G.upcoming(NOTHING, local(f"{FRIDAY}T18:00"), ZONE, sun, [self.OFF], IDS, lambda e: [e])
        self.assertEqual((list(found["light.a"]), puzzling), ([False], {}))
        self.assertEqual(G.upcoming(NOTHING, local(f"{FRIDAY}T19:30"), ZONE, sun, [self.OFF], IDS, lambda e: [e]), ({}, {}))

    def test_it_was_due(self):
        for day, there in ((FRIDAY, True), (SATURDAY, False)):
            self.assertEqual(bool(G.due(NOTHING, local(f"{day}T18:59"), local(f"{day}T19:00"), ZONE, sun, [self.OFF], IDS, lambda e: [e])), there)


class Due(unittest.TestCase):
    """Which schedules were due in between, on any day: the alerts look whether they switched."""

    def due(self, after, now, *schedules):
        found = G.due(NOTHING, local(after), local(now), ZONE, sun, schedules, IDS, lambda e: GROUPS.get(e, [e]))
        return {device: ("on" if w.on else "off", w.since.astimezone(ZONE).strftime("%m-%d %H:%M")) for device, w in found.items()}

    def test_only_what_was_due_in_between(self):
        every_day = schedule("Every day", ("08:00", "light.turn_on", "light.all"))
        self.assertEqual(self.due("2027-03-02T07:58", "2027-03-02T07:59", every_day), {})
        self.assertEqual(self.due("2027-03-02T07:59", "2027-03-02T08:00", every_day), {"light.a": ("on", "03-02 08:00"), "light.b": ("on", "03-02 08:00")})
        self.assertEqual(self.due("2027-03-02T08:00", "2027-03-02T08:01", every_day), {})

    def test_the_last_one_of_a_device(self):
        both = schedule("Both", ("08:00", "light.turn_on", "light.a"), ("08:05", "light.turn_off", "light.a"))
        self.assertEqual(self.due("2027-03-02T07:59", "2027-03-02T08:10", both), {"light.a": ("off", "03-02 08:05")})

    def test_across_midnight(self):
        late = schedule("Late", ("23:59", "light.turn_off", "light.a"))
        self.assertEqual(self.due("2027-03-02T23:58", "2027-03-03T00:01", late), {"light.a": ("off", "03-02 23:59")})

    def test_not_on_another_kind_of_day_and_not_when_off(self):
        self.assertEqual(self.due("2027-03-02T07:59", "2027-03-02T08:00", SHABBAT_LIGHT), {})
        self.assertEqual(self.due(f"{SATURDAY}T07:59", f"{SATURDAY}T08:00", SHABBAT_LIGHT), {"light.a": ("on", "03-06 08:00")})
        self.assertEqual(self.due(f"{SATURDAY}T07:59", f"{SATURDAY}T08:00", {**SHABBAT_LIGHT, "enabled": False}), {})

    def test_one_that_is_not_understood_is_left_out(self):
        self.assertEqual(self.due("2027-03-02T07:59", "2027-03-02T08:00", schedule("Dim", ("08:00", "light.toggle", "light.a"))), {})


class Upcoming(unittest.TestCase):
    """When each device is switched next: what someone who asks is told."""

    def upcoming(self, now, *schedules):
        found, puzzling = G.upcoming(NOTHING, local(now), ZONE, sun, schedules, IDS, lambda e: GROUPS.get(e, [e]))
        return {device: {"on" if on else "off": w.since.astimezone(ZONE).strftime("%m-%d %H:%M") for on, w in turns.items()} for device, turns in found.items()}, puzzling

    def test_the_next_on_and_the_next_off(self):
        both = schedule("Both", ("08:00", "light.turn_on", "light.all"), ("09:00", "light.turn_off", "light.a"))
        self.assertEqual(self.upcoming("2027-03-02T08:30", both), ({"light.a": {"on": "03-03 08:00", "off": "03-02 09:00"}, "light.b": {"on": "03-03 08:00"}}, {}))

    def test_on_the_next_day_of_its_kind(self):
        self.assertEqual(self.upcoming("2027-03-02T08:30", SHABBAT_LIGHT)[0], {"light.a": {"on": "03-05 17:30", "off": "03-05 23:00"}})
        self.assertEqual(self.upcoming(f"{FRIDAY}T23:30", SHABBAT_LIGHT)[0], {"light.a": {"on": "03-06 08:00", "off": "03-12 23:00"}})

    def test_one_weekday_that_was_just_now(self):
        weekly = schedule("Weekly", ("08:00", "light.turn_on", "light.a"), weekdays=["tue"])
        self.assertEqual(self.upcoming("2027-03-02T08:00", weekly)[0], {"light.a": {"on": "03-09 08:00"}})

    def test_off_and_not_understood(self):
        self.assertEqual(self.upcoming("2027-03-02T07:00", {**SHABBAT_LIGHT, "enabled": False}), ({}, {}))
        self.assertEqual(self.upcoming("2027-03-02T07:00", schedule("Dim", ("08:00", "light.toggle", "light.a"))), ({}, {"light.a": ["Dim"]}))


if __name__ == "__main__":
    unittest.main()
