"""The timings page on made-up homes: what a schedule means (timing-model.js), and changing schedules on a stand-in for the
Scheduler component (fake_ha.js)."""

import os
import sys
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser  # noqa: E402
import homes  # noqa: E402
import voice  # noqa: E402

PAGE = "switcher-home-trial-timings"
DAY = "sensor.day_type"
IDS = {"day_type": DAY, "today": "select.today", "holidays": "calendar.holidays", "shabbat": "binary_sensor.shabbat", "holiday": "binary_sensor.holiday",
       "shabbat_eve": "binary_sensor.shabbat_eve", "holiday_eve": "binary_sensor.holiday_eve", "holy_day": "binary_sensor.holy_day",
       "holy_day_eve": "binary_sensor.holy_day_eve"}
SUN = {"sunrise": 6 * 60, "sunset": 17 * 60 + 43}
# From Friday 5 March 2027 on
SPECIAL = {"2027-03-05": "shabbat_eve", "2027-03-06": "shabbat", "2027-03-12": "shabbat_eve", "2027-03-13": "shabbat", "2027-04-21": "holiday_eve",
           "2027-04-22": "holiday"}


def act(service, entity_id="light.study_lamp", **data):
    return {"service": service, "entity_id": entity_id, "service_data": data}


def slot(start, service="light.turn_on", entity_id="light.study_lamp", stop=None, conditions=(), kind=None, **data):
    return {"start": start, "stop": stop, "conditions": list(conditions), "condition_type": kind, "track_conditions": False, "actions": [act(service, entity_id, **data)]}


def when(entity_id, value="on", match="is"):
    return {"entity_id": entity_id, "match_type": match, "value": value}


def schedule(*slots, **more):
    return {"schedule_id": "1", "name": "Lamp", "weekdays": ["daily"], "start_date": None, "end_date": None, "repeat_type": "repeat", "enabled": True, "tags": [],
            "timeslots": list(slots), **more}


class Model(browser.PageTest):
    def setUp(self):
        super().setUp()
        self.open(homes.one_light("en"))

    def ask(self, name, *args):
        return self.js("([name, args]) => { const got = P[name](...args); return got === undefined ? 'unknown' : got; }", [name, list(args)])

    def next(self, s, day="2027-03-06", minutes=600, special=SPECIAL):
        clock = {"ids": IDS, "sun": SUN, "now": {"day": day, "minutes": minutes}, "zone": "Asia/Jerusalem", **({"special": special} if special is not None else {})}
        got = self.ask("nextRun", s, clock)
        return (got["day"], got["minutes"]) if isinstance(got, dict) else got

    def test_times(self):
        for text, want in (("07:00:00", {"base": "fixed", "time": "07:00"}), ("sunset-00:30:00", {"base": "sunset", "offset": -30}),
                           ("sunrise+00:00:00", {"base": "sunrise", "offset": 0}), ("00:00:10", {"base": "fixed", "time": "00:00"}), ("07:00:30", None), (None, None),
                           # As others may have written them
                           ("23:30", {"base": "fixed", "time": "23:30"}), ("7:05", {"base": "fixed", "time": "07:05"}), ("sunset-01:20", {"base": "sunset", "offset": -80})):
            with self.subTest(text):
                self.assertEqual(self.ask("readTime", text), want)
        for text, want in (("sunset-00:30:00", 17 * 60 + 13), ("sunset-00:30", 17 * 60 + 13), ("23:30", 23 * 60 + 30), ("07:00:30", 7 * 60)):
            with self.subTest(text):
                self.assertEqual(self.ask("slotMinutes", text, SUN), want)

    def test_the_homes_time_zone(self):
        got = self.js("() => P.nowAt('Asia/Jerusalem', new Date('2027-03-05T22:30:00Z'))")
        self.assertEqual(got, {"day": "2027-03-06", "minutes": 30})   # already the next day there

    def test_days(self):
        week = lambda days, holy=False: {"mode": "week", "weekdays": days, "notHoly": holy}   # noqa: E731
        every = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]
        not_holy = [when(DAY, "shabbat", "not"), when(DAY, "holiday", "not")]
        for name, s, want in (
            ("daily", schedule(slot("07:00:00")), week(every)),
            ("workday", schedule(slot("07:00:00"), weekdays=["workday"]), week(["mon", "tue", "wed", "thu", "fri"])),
            ("not holy", schedule(slot("07:00:00", conditions=not_holy, kind="and")), week(every, True)),
            ("not holy, wrongly joined", schedule(slot("07:00:00", conditions=not_holy, kind="or")), None),
            ("one entity for both", schedule(slot("07:00:00", conditions=[when("binary_sensor.holy_day", "off")])), week(every, True)),
            ("shabbat", schedule(slot("07:00:00", conditions=[when(DAY, "shabbat")])), {"mode": "kinds", "kinds": ["shabbat"]}),
            ("the older way", schedule(slot("07:00:00", conditions=[when("binary_sensor.holiday_eve")])), {"mode": "kinds", "kinds": ["holiday_eve"]}),
            ("two kinds", schedule(slot("07:00:00", conditions=[when(DAY, "holiday"), when(DAY, "shabbat")], kind="or")), {"mode": "kinds", "kinds": ["shabbat", "holiday"]}),
            ("a kind on some weekdays", schedule(slot("07:00:00", conditions=[when(DAY, "shabbat")]), weekdays=["sat"]), None),
            ("something else", schedule(slot("07:00:00", conditions=[when("binary_sensor.rain")])), None),
            ("not the same in both", schedule(slot("07:00:00", conditions=[when(DAY, "shabbat")]), slot("08:00:00")), None),
        ):
            with self.subTest(name):
                self.assertEqual(self.ask("daysOf", s, IDS), want)

    def test_the_next_run(self):
        shabbat = {"conditions": [when(DAY, "shabbat")]}
        not_holy = {"conditions": [when(DAY, "shabbat", "not"), when(DAY, "holiday", "not")], "kind": "and"}
        for name, s, want in (
            ("later today", schedule(slot("06:00:00"), slot("22:30:00")), ("2027-03-06", 1350)),
            ("this minute is over", schedule(slot("10:00:00")), ("2027-03-07", 600)),
            ("only on Mondays", schedule(slot("07:00:00"), weekdays=["mon"]), ("2027-03-08", 420)),
            ("Shabbat, still today", schedule(slot("11:00:00", **shabbat)), ("2027-03-06", 660)),
            ("Shabbat, next week", schedule(slot("07:00:00", **shabbat)), ("2027-03-13", 420)),
            ("a holiday", schedule(slot("07:00:00", conditions=[when(DAY, "holiday")])), ("2027-04-22", 420)),
            ("not today", schedule(slot("11:00:00", **not_holy)), ("2027-03-07", 660)),
            ("from a day on", schedule(slot("07:00:00"), start_date="2027-05-01"), ("2027-05-01", 420)),
            ("over", schedule(slot("07:00:00"), end_date="2027-03-06"), None),
            ("only the Scheduler knows", schedule(slot("07:00:00", conditions=[when("binary_sensor.rain")]), next_entries=[0], timestamps=["2027-03-07T07:00:00+02:00"]), ("2027-03-07", 420)),
        ):
            with self.subTest(name):
                self.assertEqual(self.next(s), want)
        self.assertEqual(self.next(schedule(slot("11:00:00", **shabbat)), special=None), "unknown")   # while the days aren't known
        self.assertEqual(self.next(schedule(slot("11:00:00")), special=None), ("2027-03-06", 660))

    def test_the_next_run_of_one_that_runs_once(self):
        once = schedule(slot("20:00:00"), repeat_type="single", start_date="2027-03-08", end_date="2027-03-08", next_entries=[0], timestamps=["2027-03-08T20:00:00+02:00"])
        self.assertEqual(self.next(once), ("2027-03-08", 1200))
        self.assertIsNone(self.next({**once, "next_entries": [], "timestamps": []}))    # over
        self.assertEqual([self.ask("onceOn", s) for s in (once, {**once, "end_date": None}, {**once, "repeat_type": "repeat"})], ["2027-03-08", None, None])

    def test_a_spoken_one_is_as_this_page_writes_it(self):
        """voice_plan.py makes the schedule of a sentence. The form shows it, and saves the same."""
        home, now = voice.home_of(homes.big("en")), datetime(2027, 3, 6, 10, tzinfo=ZoneInfo("Asia/Jerusalem"))
        sun = lambda which, day: datetime(day.year, day.month, day.day, tzinfo=now.tzinfo) + timedelta(minutes=SUN[which])   # noqa: E731
        for text in ("turn on the cellar light every day at 07:00", "turn on the boiler every day at 06:00 for an hour",
                     "turn on the cellar light Sunday to Thursday from 18:00 to 23:55", "turn on the cellar light every day from 18:00 to 18:05",
                     "turn on the cellar light every day half an hour before sunset until 23:00", "turn on the cellar light every day at sunset until 21:00",
                     "turn on the cellar light every day from sunset to sunrise", "turn on the cellar light every day from 22:00 to 01:00",
                     "turn on the cellar light every day at sunset for 2 hours", "turn on the cellar light every day at 10:01",
                     "turn off the cellar light every Shabbat at 00:00", "turn on the cellar light on Shabbat eve every week an hour before sunset",
                     "turn on the cellar light every day except on Shabbat and holidays at 07:00", "close the shutter every day at sunset",
                     "set the cellar AC to heat 24 degrees every day at 19:00", "turn off the cellar AC every day at 23:00",
                     "turn on all the lights every day from sunset to 23:00", "turn off everything every day at 23:00"):
            with self.subTest(text):
                kept = voice.TIMING.understand(text, home).kept
                made = voice.PLAN.plan(kept.do, kept.when, now, sun, 150)
                spoken = voice.PLAN.schedule(made, [t.entity for t in kept.do.things if t.entity], "A", kept.do.settings, DAY, now, sun)
                again = self.ask("write", self.ask("read", spoken, IDS, "2027-03-06"), IDS, SUN)
                as_sent = lambda t: (t["start"], t.get("stop"), t.get("conditions", []), t.get("condition_type"),   # noqa: E731
                                     [(a["service"], a["entity_id"], a.get("service_data", {})) for a in t["actions"]])
                self.assertEqual([as_sent({**t, "conditions": [{k: v for k, v in c.items() if k != "attribute"} for c in t["conditions"]]}) for t in spoken["timeslots"]],
                                 [as_sent(t) for t in again["slots"]])
                self.assertEqual((again["name"], again["weekdays"], again.get("start_date")), ("A", spoken["weekdays"], spoken["start_date"]))

    def test_the_bar(self):
        off = "light.turn_off"
        for name, s, blocks in (
            ("a day", schedule(slot("07:00:00"), slot("09:00:00", off)), [[420, 540]]),
            ("over midnight", schedule(slot("22:00:00"), slot("06:00:00", off)), [[0, 360], [1320, 1440]]),
            ("only off", schedule(slot("22:00:00", off)), []),
            ("on twice", schedule(slot("07:00:00"), slot("08:00:00"), slot("09:00:00", off)), [[420, 540]]),
        ):
            with self.subTest(name):
                self.assertEqual([[b["from"], b["to"]] for b in self.ask("barOf", s, SUN)["blocks"]], blocks)

    def test_read_and_written_the_same(self):
        """What the form shows of a schedule, saved without a change, is the same schedule."""
        ac = ("switcher_home_trial.turn_on_with", "switch.study_ac")
        both = lambda start, does: {**slot(start), "actions": [act(does, f"light.{key}") for key in ("study_lamp", "other")]}   # noqa: E731
        holy = [when(DAY, "shabbat", "not"), when(DAY, "holiday", "not")]
        for name, s in (
            ("one time", schedule(slot("07:00:00"))),
            ("on and off, with a stop of its own", schedule(slot("07:00:00", stop="07:03:00"), slot("09:00:00", "light.turn_off", stop="09:30:00"))),
            ("by the sun", schedule(slot("sunset-00:30:00"), slot("23:00:00", "light.turn_off"))),
            ("some days", schedule(slot("07:00:00"), weekdays=["sun", "thu"])),
            ("not holy", schedule(slot("07:00:00", conditions=holy, kind="and"))),
            ("two kinds", schedule(slot("07:00:00", conditions=[when(DAY, "shabbat"), when(DAY, "holiday")], kind="or"))),
            ("midnight on Shabbat", schedule(slot("00:00:10", conditions=[when(DAY, "shabbat")], kind="or"))),
            ("an AC with settings", schedule(slot("07:00:00", *ac, mode="heat", temperature=22, fan="low"))),
            ("a shutter", schedule(slot("07:00:00", "cover.open_cover", "cover.shade"), slot("19:00:00", "cover.close_cover", "cover.shade"))),
            ("two devices", schedule(both("07:00:00", "light.turn_on"), both("09:00:00", "light.turn_off"))),
        ):
            with self.subTest(name):
                form = self.ask("read", s, IDS, "2027-03-06")
                asked = self.ask("write", form, IDS, SUN, s)
                self.assertEqual(asked["weekdays"], s["weekdays"])
                self.assertEqual([(t["start"], t.get("stop"), t.get("conditions", []), [(a["service"], a["entity_id"], a.get("service_data", {})) for a in t["actions"]]) for t in asked["slots"]],
                                 [(t["start"], t["stop"], t["conditions"], [(a["service"], a["entity_id"], a["service_data"]) for a in t["actions"]]) for t in s["timeslots"]])

    def test_times_without_seconds_keep_their_stops(self):
        s = schedule(slot("sunset-01:20", stop="23:30"), slot("23:30", "light.turn_off"))
        asked = self.ask("write", self.ask("read", s, IDS, "2027-03-06"), IDS, SUN, s)
        self.assertEqual([(t["start"], t.get("stop")) for t in asked["slots"]], [("sunset-01:20:00", "23:30"), ("23:30:00", None)])

    def test_what_the_form_cannot_show(self):
        dimmed = schedule(slot("07:00:00", brightness=100))
        settings = "switcher_home_trial.turn_on_with"
        two, mixed, unlike = schedule(slot("07:00:00"), slot("09:00:00", "light.turn_off")), schedule(slot("07:00:00")), schedule(slot("07:00:00", settings, "switch.study_ac", mode="heat"))
        two["timeslots"][0]["actions"].append(act("light.turn_on", "light.other"))
        mixed["timeslots"][0]["actions"].append(act("light.turn_off", "light.other"))
        unlike["timeslots"][0]["actions"].append(act(settings, "switch.den_ac", mode="cool"))
        climate = schedule(slot("07:00:00", "climate.turn_on", "climate.study_ac"))
        for name, s in (("brightness", dimmed), ("another device at one time", two), ("one on and one off", mixed), ("other settings", unlike), ("climate", climate), ("once", schedule(slot("07:00:00"), repeat_type="single")),
                        ("a last day", schedule(slot("07:00:00"), end_date="2027-05-01")), ("a condition", schedule(slot("07:00:00", conditions=[when("binary_sensor.rain")]))),
                        ("odd seconds", schedule(slot("07:00:30")))):
            with self.subTest(name):
                self.assertIsNone(self.ask("read", s, IDS, "2027-03-06"))

    def test_stops(self):
        """With several times, each is tried again for 10 minutes, unless another one is near or midnight is."""
        fixed = lambda time, on=True: {"on": on, "base": "fixed", "time": time}   # noqa: E731
        for name, times, want in (
            ("alone", [fixed("07:00")], [None]),
            ("far apart", [fixed("07:00"), fixed("09:00", False)], ["07:10:00", "09:10:00"]),
            ("near", [fixed("07:00"), fixed("07:11", False)], [None, "07:21:00"]),
            ("before midnight", [fixed("07:00"), fixed("23:55", False)], ["07:10:00", None]),
            ("the sun, far from it", [{"on": True, "base": "sunset", "offset": -30}, fixed("23:00", False)], ["sunset-00:20:00", "23:10:00"]),
            ("the sun, that may pass it", [{"on": True, "base": "sunset", "offset": 0}, fixed("19:00", False)], [None, "19:10:00"]),
        ):
            with self.subTest(name):
                form = {"name": "x", "entity": "light.study_lamp", "days": {"mode": "week", "weekdays": ["sun"], "notHoly": False}, "times": times}
                self.assertEqual([t.get("stop") for t in self.ask("write", form, IDS, SUN)["slots"]], want)

    def test_what_is_wrong(self):
        week = {"mode": "week", "weekdays": ["sun"], "notHoly": False}
        form = lambda *times, days=week: {"name": "", "entity": "x", "days": days, "times": [{"on": True, "base": "fixed", "time": t} for t in times]}   # noqa: E731
        for f, want in ((form("07:00"), None), (form("07:00", "07:01"), "close"), (form("07:00", "07:02"), None), (form(""), "times"), (form(), "times"),
                        (form("07:00", days={**week, "weekdays": []}), "days"), (form("07:00", days={"mode": "kinds", "kinds": []}), "days")):
            with self.subTest(f):
                self.assertEqual(self.ask("wrong", f, SUN), want)

    def test_inside_a_time_now(self):
        clock = {"now": {"day": "2027-03-06", "minutes": 600}, "sun": SUN, "states": {DAY: {"state": "shabbat"}}}
        for name, s, want in (
            ("this minute", schedule(slot("10:00:00")), True), ("a while ago", schedule(slot("09:50:00")), False), ("until its stop", schedule(slot("09:50:00", stop="10:30:00")), True),
            ("another day", schedule(slot("10:00:00"), weekdays=["mon"]), False), ("from tomorrow", schedule(slot("10:00:00"), start_date="2027-03-07"), False),
            ("on Shabbat", schedule(slot("10:00:00", conditions=[when(DAY, "shabbat")])), True), ("not on Shabbat", schedule(slot("10:00:00", conditions=[when(DAY, "shabbat", "not")])), False),
            ("one of two", schedule(slot("10:00:00", conditions=[when(DAY, "shabbat"), when(DAY, "holiday")], kind="or")), True),
        ):
            with self.subTest(name):
                self.assertEqual(self.ask("inSlotNow", s, clock), want)


class Page(browser.PageTest):
    def show(self, home, *seeded, now="2027-03-06T10:00:20+02:00"):
        self.open(home, now)
        self.js("days => { FakeHA.days = days; }", SPECIAL)
        self.js("all => FakeHA.seed(all)", list(seeded))
        self.js("tag => FakeHA.mount(tag)", PAGE)
        self.page.locator("[data-id=add]").wait_for()

    def at(self, data_id):
        return self.page.locator(f"[data-id='{data_id}']")

    def row(self, key):
        return self.page.locator(f"[data-row='{key}']")

    def rows(self):
        return self.js("tag => [...document.querySelector(tag).shadowRoot.querySelectorAll('.item')].map((r) => r.dataset.row)", PAGE)

    def until(self, seen, what="no answer"):
        for _ in range(200):
            if seen():
                return
            self.page.clock.run_for(100)
        self.fail(what)

    def saved(self):
        """Press save, wait until the list is back, and return the schedules"""
        self.at("save").click()
        self.until(lambda: self.at("add").count())
        return self.kept()

    def kept(self):
        return self.js("() => FakeHA.schedules")

    def ran(self):
        self.page.clock.run_for(3000)
        return self.js("() => FakeHA.ran")

    def test_the_list(self):
        for language, texts in (("en", ("Every day", "On 07:00 · Off Sunset −0:30", "Next: Today at 17:13", "This schedule is off")),
                                ("he", ("כל יום", "הדלקה 07:00 · כיבוי שקיעה −0:30", "הבא: היום ב-17:13", "התזמון כבוי"))):
            with self.subTest(language):
                home = homes.big(language)
                self.show(home,
                          {"name": "Lamp", "timeslots": [slot("07:00:00", entity_id="light.attic_lamp"), slot("sunset-00:30:00", "light.turn_off", "light.attic_lamp")]},
                          {"name": "AC", "weekdays": ["sun", "mon", "tue", "wed", "thu"], "enabled": False,
                           "timeslots": [slot("07:00:00", "switcher_home_trial.turn_on_with", "switch.attic_ac", mode="heat", temperature=22, fan="low")]},
                          {"name": "Rain", "timeslots": [slot("08:00:00", "switch.turn_on", "switch.iron", conditions=[when("binary_sensor.rain")])]},
                          {"name": "Shabbat", "timeslots": [slot("11:00:00", "switch.turn_on", "switch.heater_timed", conditions=[when(DAY, "shabbat")])]},
                          {"name": "Eve", "timeslots": [slot("16:00:00", entity_id="light.all_lamps", conditions=[when(DAY, "shabbat_eve"), when(DAY, "holiday_eve")], kind="or")]})
                daily, days, _, off = texts[0], texts[1], texts[2], texts[3]
                self.assertEqual(self.rows(), ["s-000001", "s-000002", "s-000003"])
                lamp = self.row("s-000001").inner_text()
                for text in (daily, days, texts[2]):
                    self.assertIn(text, lamp)
                self.assertIn(off, self.row("s-000002").inner_text())
                self.assertIn("22°", self.row("s-000002").inner_text())
                self.shot(f"timings-week-{language}")
                self.at("tab-shabbat").click()
                self.assertEqual(self.rows(), ["s-000005", "also-000001", "s-000004", "also-000001"])   # what is off, or not on Shabbat, isn't repeated
                self.assertIn(home.t("הבא: היום ב-11:00", "Next: Today at 11:00"), self.row("s-000004").inner_text())
                self.shot(f"timings-shabbat-{language}")
                self.at("tab-holiday").click()
                self.assertEqual(self.rows(), ["s-000005", "also-000001", "also-000001"])
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)

    def test_today(self):
        self.show(homes.one_light("en"))
        self.assertEqual(self.at("today").locator("option:checked").inner_text(), "By the calendar: Shabbat")
        self.at("today").select_option("holiday")
        self.assertEqual(self.js("() => FakeHA.calls"), [["select.select_option", {"entity_id": "select.today", "option": "holiday"}]])

    def test_a_new_one(self):
        for language, name in (("en", "Lamp · Every day"), ("he", "מנורה · כל יום")):
            with self.subTest(language):
                self.show(homes.one_light(language))
                self.at("add").click()
                self.assertTrue(self.at("save").is_disabled())
                self.at("device").select_option("light.study_lamp")
                self.assertEqual(self.at("name").get_attribute("placeholder"), name)
                self.at("time-0").fill("07:00")
                self.at("add-time").click()
                self.at("time-1").fill("09:00")
                self.shot(f"timings-form-{language}")
                made, = self.saved()
                self.assertEqual((made["name"], made["enabled"], made["weekdays"], made["start_date"]), (name, True, ["daily"], None))
                self.assertEqual([(t["start"], t["stop"], t["actions"]) for t in made["timeslots"]],
                                 [("07:00:00", "07:10:00", [act("light.turn_on")]), ("09:00:00", "09:10:00", [act("light.turn_off")])])
                self.assertEqual(self.rows(), ["s-000001"])
                self.assertEqual(self.ran(), [])

    def test_a_new_one_for_shabbat(self):
        self.show(homes.big("en"))
        self.at("tab-shabbat").click()
        self.at("add").click()
        self.at("device").select_option("switch.upper_acs")
        self.at("day-shabbat_eve").click()
        self.at("base-0").select_option("sunset")
        self.at("offset-0").fill("30")
        self.at("side-0").select_option("before")
        self.at("settings-0").select_option("other")
        self.at("mode-0").select_option("heat")
        self.at("degrees-0").select_option("22")
        self.at("fan-0").select_option("low")
        made, = self.saved()
        self.assertEqual(made["name"], "Upper ACs · Shabbat eve, Shabbat")
        time, = made["timeslots"]
        self.assertEqual((time["start"], time["condition_type"], [c["value"] for c in time["conditions"]]), ("sunset-00:30:00", "or", ["shabbat_eve", "shabbat"]))
        self.assertEqual(time["actions"], [act("switcher_home_trial.turn_on_with", "switch.upper_acs", mode="heat", temperature=22, fan="low")])

    def test_only_what_can_be_switched_is_offered(self):
        self.show(homes.big("en"))
        self.at("add").click()
        offered = self.at("device").locator("option").evaluate_all("all => all.map((o) => o.value)")
        self.assertFalse([i for i in offered if i.startswith("climate.") or i == "switch.heater"])
        self.assertIn("switch.heater_timed", offered)

    def test_the_same_minute_asks_first(self):
        for answer, start, ran in (("ask-now", None, [["light.turn_on", "light.study_lamp"]]), ("ask-tomorrow", "2027-03-07", [])):
            with self.subTest(answer):
                self.show(homes.one_light("en"))
                self.at("add").click()
                self.at("device").select_option("light.study_lamp")
                self.at("time-0").fill("10:00")
                self.at("save").click()
                self.assertIn("act as soon as it is saved", self.page.locator(".question").inner_text())
                self.assertEqual(self.kept(), [])
                self.at(answer).click()
                self.until(lambda: self.at("add").count())
                made, = self.kept()
                self.assertEqual((made["enabled"], made["start_date"], self.ran()), (True, start, ran))

    def test_changing_one(self):
        self.show(homes.one_light("en"), {"name": "Lamp", "tags": ["mine"], "timeslots": [slot("sunset-00:30:00"), slot("23:00:00", "light.turn_off", stop="23:05:00")]})
        self.at("edit-000001").click()
        self.assertEqual((self.at("offset-0").input_value(), self.at("side-0").input_value()), ("30", "before"))
        self.at("offset-0").fill("45")
        self.at("day-fri").click()
        self.at("not-holy").click()
        now, = self.saved()
        self.assertEqual((now["schedule_id"], now["name"], now["tags"], now["enabled"]), ("000001", "Lamp", ["mine"], True))
        self.assertEqual(now["weekdays"], ["sun", "mon", "tue", "wed", "thu", "sat"])
        self.assertEqual([t["start"] for t in now["timeslots"]], ["sunset-00:45:00", "23:00:00"])
        self.assertEqual([c["match_type"] for c in now["timeslots"][0]["conditions"]], ["not", "not"])
        self.assertFalse(now.get("broken"))

    def test_a_new_name(self):
        """The Scheduler can't rename one (schedules.js), so it is made anew, and stays on or off as it was."""
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                self.show(homes.one_light("en"), {"name": "Lamp", "enabled": enabled, "tags": ["mine"], "timeslots": [slot("07:00:00")]})
                self.at("edit-000001").click()
                self.at("name").fill("Morning")
                now, = self.saved()
                self.assertEqual((now["name"], now["tags"], now["enabled"], now.get("broken")), ("Morning", ["mine"], enabled, None))
                self.assertNotEqual(now["schedule_id"], "000001")

    def test_a_name_that_is_taken(self):
        self.show(homes.one_light("en"), {"name": "A", "timeslots": [slot("07:00:00")]}, {"name": "Lamp · Every day", "timeslots": [slot("08:00:00")]})
        self.at("edit-000001").click()
        self.at("name").fill("Lamp · Every day")
        self.assertTrue(self.at("save").is_disabled())
        self.at("cancel").click()
        self.at("add").click()
        self.at("device").select_option("light.study_lamp")
        self.at("time-0").fill("08:00")
        self.at("time-0").blur()
        self.assertEqual({s["name"] for s in self.saved()}, {"A", "Lamp · Every day", "Lamp · Every day 08:00"})

    def test_deleting(self):
        self.show(homes.one_light("en"), {"name": "A", "timeslots": [slot("07:00:00")]}, {"name": "B", "timeslots": [slot("08:00:00")]})
        self.at("edit-000001").click()
        self.at("remove").click()
        self.at("remove-no").click()
        self.assertEqual(len(self.kept()), 2)
        self.at("remove").click()
        self.at("remove-yes").click()
        self.until(lambda: self.at("add").count())
        self.assertEqual([s["name"] for s in self.kept()], ["B"])
        self.assertEqual(self.rows(), ["s-000002"])

    def test_on_and_off(self):
        self.show(homes.one_light("en"), {"name": "A", "timeslots": [slot("07:00:00")]})
        self.at("on-000001").click()
        self.until(lambda: self.at("on-000001").get_attribute("aria-checked") == "false")
        self.at("on-000001").click()   # not its time: nothing is asked
        self.until(lambda: self.at("on-000001").get_attribute("aria-checked") == "true")
        self.assertEqual(self.ran(), [])

    def test_turning_on_in_its_own_time_asks_first(self):
        for answer, start, ran in (("ask-now", None, [["light.turn_on", "light.study_lamp"]]), ("ask-tomorrow", "2027-03-07", [])):
            with self.subTest(answer):
                self.show(homes.one_light("en"), {"name": "A", "enabled": False, "timeslots": [slot("09:00:00", stop="11:00:00")]})
                self.at("on-000001").click()
                self.assertEqual(self.js("() => FakeHA.calls"), [])
                self.at(answer).click()
                self.until(lambda: self.at("on-000001").get_attribute("aria-checked") == "true")
                self.assertEqual((self.kept()[0]["start_date"], self.ran()), (start, ran))

    def test_what_the_form_cannot_show_is_only_shown(self):
        self.show(homes.one_light("en"), {"name": "Dim", "timeslots": [slot("07:00:00", brightness=100)]})
        self.at("edit-000001").click()
        self.assertEqual(self.at("save").count(), 0)
        self.at("cancel").click()
        self.assertEqual(self.js("tag => document.querySelector(tag).shadowRoot.activeElement?.dataset.id", PAGE), "edit-000001")

    def test_one_with_several_devices(self):
        """A spoken one: it is changed here for all of them"""
        lights = ["light.cellar_lamp", "light.garden_lamp"]
        both = lambda start, does: {**slot(start), "actions": [act(does, light) for light in lights]}   # noqa: E731
        for language, rooms in (("he", ("מרתף", "גינה")), ("en", ("Cellar", "Garden"))):
            with self.subTest(language):
                self.show(homes.big(language), {"name": "Lights", "timeslots": [both("19:00:00", "light.turn_on"), both("23:00:00", "light.turn_off")]})
                self.at("edit-000001").click()
                self.assertEqual(self.at("device").count(), 0)
                shown = self.row("devices").locator("p").inner_text().split(", ")
                self.assertEqual([room in text for room, text in zip(rooms, shown, strict=True)], [True, True])
                self.shot(f"timings-several-{language}")
                self.at("time-1").fill("22:30")
                now, = self.saved()
                self.assertEqual([(t["start"], a["service"], a["entity_id"]) for t in now["timeslots"] for a in t["actions"]],
                                 [("19:00:00", "light.turn_on", light) for light in lights] + [("22:30:00", "light.turn_off", light) for light in lights])

    def test_several_acs_have_settings_that_all_can_do(self):
        acs = ["switch.cellar_ac", "switch.library_ac"]
        self.show(homes.big("en"), {"name": "ACs", "timeslots": [{**slot("19:00:00"), "actions": [act("switch.turn_on", ac) for ac in acs]}]})
        self.at("edit-000001").click()
        self.at("settings-0").select_option("other")
        now, = self.saved()
        actions = now["timeslots"][0]["actions"]
        self.assertEqual([(a["service"], a["entity_id"]) for a in actions], [("switcher_home_trial.turn_on_with", ac) for ac in acs])
        self.assertEqual(actions[0]["service_data"], actions[1]["service_data"])

    def once(self, day, *slots, **more):
        return {"name": f"Once {day}", "repeat_type": "single", "start_date": day, "end_date": day, "timeslots": list(slots), **more}

    def test_one_that_runs_once(self):
        """A spoken one: it can be looked at, turned off and deleted here"""
        for language, texts in (("en", ("Once: Tomorrow", "Next: Tomorrow at 20:00", "deleted by itself")), ("he", ("פעם אחת: מחר", "הבא: מחר ב-20:00", "נמחק לבד"))):
            with self.subTest(language):
                self.show(homes.one_light(language), self.once("2027-03-07", slot("20:00:00"), next_entries=[0], timestamps=["2027-03-07T20:00:00+02:00"]))
                row = self.row("s-000001").inner_text()
                for text in texts[:2]:
                    self.assertIn(text, row)
                self.shot(f"timings-once-{language}")
                self.at("edit-000001").click()
                self.assertEqual(self.page.locator(PAGE).get_by_text(texts[2]).count(), 1)
                self.assertEqual((self.at("save").count(), self.at("cancel").count()), (0, 1))
                self.shot(f"timings-once-open-{language}")
                self.at("remove").click()
                self.at("remove-yes").click()
                self.until(lambda: self.at("add").count())
                self.assertEqual(self.kept(), [])

    def test_one_that_runs_once_is_listed_under_its_own_day(self):
        self.show(homes.one_light("en"), self.once("2027-03-12", slot("20:00:00")), self.once("2027-03-08", slot("20:00:00")))
        self.assertEqual(self.rows(), ["s-000002", "s-000001"])
        self.at("tab-shabbat").click()
        self.assertEqual(self.rows(), ["also-000001"])

    def test_turning_one_on_in_the_only_time_it_has(self):
        """It can't start tomorrow"""
        self.show(homes.one_light("en"), self.once("2027-03-06", slot("10:00:00"), enabled=False))
        self.at("on-000001").click()
        self.assertEqual([self.at(f"ask-{x}").count() for x in ("now", "tomorrow", "back")], [1, 0, 1])

    def test_a_group_whose_acs_differ_in_what_was_not_said(self):
        """Only the degrees were spoken: the rest is as each AC is set"""
        self.show(homes.big("en"), {"name": "Upper", "timeslots": [slot("19:00:00", "switcher_home_trial.turn_on_with", "switch.upper_acs", temperature=22)]})
        self.assertIn("(22°)", self.row("s-000001").inner_text())
        self.at("edit-000001").click()
        self.assertEqual([self.at(f"{x}-0").input_value() for x in ("mode", "degrees", "fan")], ["", "22", ""])
        made, = self.saved()
        self.assertEqual(made["timeslots"][0]["actions"], [act("switcher_home_trial.turn_on_with", "switch.upper_acs", temperature=22)])

    def test_when_saving_fails_the_form_stays(self):
        self.show(homes.one_light("en"), {"name": "A", "timeslots": [slot("07:00:00")]})
        self.js("() => { FakeHA.faults.remove = 'no answer'; }")
        self.at("edit-000001").click()
        self.at("name").fill("B")
        self.at("save").click()
        self.until(lambda: self.page.locator("[data-part=end] [role=alert]").count())
        self.assertIn("switch.schedule_b", self.page.locator("[data-part=end] [role=alert]").inner_text())   # what has to be deleted by hand
        self.assertEqual(self.at("name").input_value(), "B")
        self.assertEqual([(s["name"], s["enabled"]) for s in self.kept()], [("A", True), ("B", False)])   # never both on

    def test_a_change_made_elsewhere_is_shown(self):
        self.show(homes.one_light("en"))
        self.js("all => FakeHA.seed(all)", [{"name": "A", "timeslots": [slot("07:00:00")]}])
        self.until(lambda: self.rows() == ["s-000001"])

    def test_without_the_scheduler(self):
        home = homes.one_light("en")
        home.config["components"] = []
        self.open(home)
        self.js("tag => FakeHA.mount(tag)", PAGE)
        self.assertEqual(self.page.locator(f"{PAGE} [role=alert]").inner_text(), "Schedules need the Scheduler integration to be installed.")

    def test_a_list_that_does_not_come(self):
        self.open(homes.one_light("en"))
        self.js("() => { FakeHA.hass.callWS = () => Promise.reject({ message: 'x' }); }")
        self.js("tag => FakeHA.mount(tag)", PAGE)
        self.assertEqual(self.at("again").count(), 1)


if __name__ == "__main__":
    unittest.main()
