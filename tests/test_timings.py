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

    def new(self, entity, does="on"):
        for step in ("add", f"pick-{entity}", f"act-{does}"):
            self.at(step).click()

    def focused(self):
        return self.js("tag => document.querySelector(tag).shadowRoot.activeElement?.dataset.id", PAGE)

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
        for language, texts in (("en", ("Lamp · Attic", "Next: 17:13 off (Sunset −0:30)", "Sun–Thu", "This schedule is off")),
                                ("he", ("מנורה · עליית גג", "הבא: 17:13 כיבוי (שקיעה −0:30)", "א׳–ה׳", "התזמון כבוי"))):
            with self.subTest(language):
                home = homes.big(language)
                self.show(home,
                          {"name": "Lamp", "timeslots": [slot("07:00:00", entity_id="light.attic_lamp"), slot("sunset-00:30:00", "light.turn_off", "light.attic_lamp")]},
                          {"name": "AC", "weekdays": ["sun", "mon", "tue", "wed", "thu"], "enabled": False,
                           "timeslots": [slot("07:00:00", "switcher_home_trial.turn_on_with", "switch.attic_ac", mode="heat", temperature=22, fan="low")]},
                          {"name": "Rain", "timeslots": [slot("08:00:00", "switch.turn_on", "switch.iron", conditions=[when("binary_sensor.rain")])]},
                          {"name": "Shabbat", "timeslots": [slot("11:00:00", "switch.turn_on", "switch.heater_timed", conditions=[when(DAY, "shabbat")])]},
                          {"name": "Eve", "timeslots": [slot("16:00:00", entity_id="light.all_lamps", conditions=[when(DAY, "shabbat_eve"), when(DAY, "holiday_eve")], kind="or")]})
                self.assertEqual(self.rows(), ["s-000002", "s-000001", "s-000003"])   # by what they switch
                lamp, ac = (self.row(f"s-00000{n}").inner_text().split("\n") for n in (1, 2))
                self.assertEqual([x for x in lamp if ":" in x or "·" in x], list(texts[:2]))     # every day: nothing is said about it
                self.assertEqual([x in ac for x in texts[2:]], [True, True])
                self.shot(f"timings-week-{language}")
                self.at("tab-shabbat").click()
                self.assertEqual(self.rows(), ["s-000005", "also-000001", "s-000004", "also-000001"])   # what is off, or not on Shabbat, isn't repeated
                self.assertIn(home.t("הבא: 11:00 הדלקה", "Next: 11:00 on"), self.row("s-000004").inner_text())
                self.shot(f"timings-shabbat-{language}")
                self.at("tab-holiday").click()
                self.assertEqual(self.rows(), ["s-000005", "also-000001", "also-000001"])
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)

    def test_today(self):
        self.show(homes.one_light("en"))
        tiles = self.page.locator(".tile")
        self.assertEqual([x.split("\n") for x in tiles.all_inner_texts()], [["Today", "Change ▾", "Shabbat"], ["Tomorrow", "Regular day"]])
        self.assertEqual([("hi" in x.get_attribute("class")) for x in tiles.all()], [True, False])
        self.at("today").click()
        self.assertEqual([self.at(f"kind-{k}").get_attribute("aria-pressed") for k in ("auto", "shabbat", "holiday")], ["true", "false", "false"])
        self.shot("timings-today-en")
        self.at("kind-holiday").click()
        self.assertEqual(self.js("() => FakeHA.calls"), [["select.select_option", {"entity_id": "select.today", "option": "holiday"}]])
        self.until(lambda: not self.at("kind-holiday").count())
        self.assertEqual(self.focused(), "today")
        self.js("() => FakeHA.set({ 'select.today': 'holiday', 'sensor.day_type': 'holiday' })")
        self.assertEqual(self.at("today").inner_text().split("\n")[-2:], ["Holiday", "Chosen by hand"])
        self.js("() => { FakeHA.faults.service = 'broken'; }")
        self.at("today").click()
        self.at("kind-auto").click()
        self.assertIn("broken", self.page.locator("[role=alert]").inner_text())
        self.assertEqual(self.at("kind-holiday").get_attribute("aria-pressed"), "true")   # as it still is

    def test_every_card_opens_its_schedule(self):
        """With its button, and with a tap on its bar; also one of every week that is listed under Shabbat"""
        for language, called in (("en", ("Lamp", "All lamps", "Avocado", "Shabbat", "Holiday")), ("he", ("מנורה", "כל המנורות", "Avocado", "שבת", "חג"))):
            self.show(homes.big(language),
                      {"name": "Lamp", "timeslots": [slot("07:00:00", entity_id="light.attic_lamp")]},
                      {"name": "All lamps", "timeslots": [slot("08:00:00", entity_id="light.all_lamps")]},
                      {"name": "Avocado", "timeslots": [slot("08:00:00", "switch.turn_on", "switch.iron", conditions=[when("binary_sensor.rain")])]},
                      {"name": "Shabbat", "timeslots": [slot("11:00:00", entity_id="light.attic_lamp", conditions=[when(DAY, "shabbat")])]},
                      {"name": "Holiday", "timeslots": [slot("11:00:00", "switch.turn_on", "switch.upper_acs", conditions=[when(DAY, "holiday")])]})
            for tab, cards in (("week", 3), ("shabbat", 5), ("holiday", 5)):
                self.at(f"tab-{tab}").click()
                ids = self.page.locator("[data-id^='edit-']").evaluate_all("all => all.map((b) => b.dataset.id)")
                self.assertEqual((len(ids), len(set(ids))), (cards, cards))
                for card in ids:
                    with self.subTest(language, card=card):
                        number = card[-6:]
                        for part in (self.at(card), self.page.locator(".item", has=self.at(card)).locator(".track")):
                            part.click()
                            shown = self.at("name").input_value() if self.at("name").count() else self.page.locator("h2.step + p").inner_text()
                            self.assertEqual(shown, called[int(number) - 1])
                            self.at("cancel").click()
                            self.assertEqual(self.focused(), card)

    def test_weekly_ones_are_under_the_same_device(self):
        self.show(homes.big("en"),
                  {"name": "Week lamp", "timeslots": [slot("07:00:00", entity_id="light.attic_lamp")]},
                  {"name": "Week plug", "timeslots": [slot("07:00:00", "switch.turn_on", "switch.iron")]},
                  {"name": "Shabbat", "timeslots": [slot("11:00:00", entity_id="light.attic_lamp", conditions=[when(DAY, "shabbat")])]})
        self.at("tab-shabbat").click()
        cards = self.page.locator("section").nth(1).locator(".card").evaluate_all("all => all.map((c) => [c.className, ...[...c.querySelectorAll('.item')].map((i) => i.dataset.row)])")
        self.assertEqual(cards, [["card", "s-000003", "also-000001"], ["card", "also-000002"]])
        weekly = self.row("also-000002").first
        self.assertEqual((weekly.locator("[role=switch]").count(), weekly.locator(".pill").inner_text()), (0, "All week"))
        self.assertIn("On 07:00", weekly.inner_text())
        look = [self.row(r).last.evaluate("(e) => { const s = getComputedStyle(e); return [s.backgroundColor, s.borderBottomStyle]; }") for r in ("s-000003", "also-000001", "also-000002")]
        self.assertEqual(look[1], look[2])
        self.assertTrue(all(own != week for own, week in zip(look[0], look[1])), look)   # seen at a glance
        self.shot("timings-joined-en")

    def test_what_the_name_adds(self):
        """The device and the days are on the card already, whoever wrote them in the name, and in which language"""
        lamp = lambda name, entity="light.study_lamp", **more: {"name": name, "timeslots": [slot("07:00:00", entity_id=entity)], **more}   # noqa: E731
        for language, names in (("en", {"Lamp": None, "Lamp · Every day": None, "Lamp · Every day 07:00 (2)": None, "Lamp – יומי": None, "Lamp – reading": "reading", "Lamp (reading)": "reading",
                                        "Lamp · Study · Sun–Thu, not on Shabbat and holidays": None, "Morning: Lamp": "Morning", "Lampshade": "Lampshade", "Good morning": "Good morning"}),
                                ("he", {"מנורה – יומי": None, "מנורה · א׳–ה׳, לא בשבת וחג": None, "מנורה – ערב": "ערב", "מנורה (ערב)": "ערב", "Lamp · Every day": None, "חדר עבודה: קריאה": "קריאה"})):
            self.show(homes.one_light(language), *map(lamp, names))
            for n, (name, more) in enumerate(names.items(), 1):
                with self.subTest(name):
                    found = self.row(f"s-{n:06x}").locator(".texts .name")
                    self.assertEqual(found.inner_text() if found.count() else None, more)

    def test_what_comes_next(self):
        lamp = lambda *slots, **more: {"name": "x", "timeslots": [slot(at, f"light.turn_{does}") for at, does in slots], **more}   # noqa: E731
        on, off = ("18:00:00", "on"), ("18:40:00", "off")
        for language, texts in (("en", ("18:00 on · 18:40 off", "tomorrow 07:00 on · 08:00 off", "Wednesday 18:00 on", "22:00 on · 06:00 off", "17:13 on (Sunset −0:30) · 23:00 off")),
                                ("he", ("18:00 הדלקה · 18:40 כיבוי", "מחר 07:00 הדלקה · 08:00 כיבוי", "יום רביעי 18:00 הדלקה", "22:00 הדלקה · 06:00 כיבוי", "17:13 הדלקה (שקיעה −0:30) · 23:00 כיבוי"))):
            self.show(homes.one_light(language), lamp(on, off), lamp(("07:00:00", "on"), ("08:00:00", "off")), lamp(on, weekdays=["wed"]), lamp(("06:00:00", "off"), ("22:00:00", "on")),
                      lamp(("sunset-00:30:00", "on"), ("23:00:00", "off")))
            for n, text in enumerate(texts, 1):
                with self.subTest(language, text=text):
                    self.assertEqual(self.row(f"s-{n:06x}").locator(".next").inner_text(), ("Next: " if language == "en" else "הבא: ") + text)

    def test_the_devices_of_a_group(self):
        self.show(homes.big("en"), {"name": "All", "timeslots": [slot("08:00:00", entity_id="light.all_lamps")]},
                  {"name": "ACs", "timeslots": [slot("08:00:00", "switch.turn_on", "switch.upper_acs")]})
        row = self.row("s-000001")
        shown = lambda: row.locator(".who span").evaluate_all("all => all.map((s) => [s.textContent, s.className])")   # noqa: E731
        self.assertEqual(shown(), [["Attic", "on"], ["Cellar", ""], ["Garden", ""]])   # all are called Lamp, so by their rooms
        self.assertEqual(self.row("s-000002").locator(".who .on").all_inner_texts(), ["Cellar AC"])
        self.js("() => FakeHA.set({ 'light.cellar_lamp': 'on' })")
        self.assertEqual(shown()[1], ["Cellar", "on"])
        more = self.at("who-000001")
        self.assertEqual(more.inner_text(), "7 more")
        more.click()
        self.assertEqual((len(shown()), more.inner_text(), self.at("save").count()), (10, "Less", 0))   # and the form isn't opened
        more.click()
        self.assertEqual(len(shown()), 3)

    def test_all_the_devices_of_a_group_one_by_one(self):
        """They are shown as the group, and stay as they are when saved"""
        each = lambda start, does, ids, **more: {**slot(start, **more), "actions": [act(does, i) for i in ids]}   # noqa: E731
        shabbat, lamps, acs = {"conditions": [when(DAY, "shabbat")]}, ["light.garden_wall", "light.garden_path"], ["switch.garden_ac", "switch.attic_ac", "switch.cellar_ac"]
        for language, name in (("en", "All garden"), ("he", "כל הגינה")):
            with self.subTest(language):
                self.show(homes.lights_only(language),
                          {"name": "Night", "timeslots": [slot("02:00:00", "light.turn_off", "light.garden_all")]},
                          {"name": "Wall, Path" if language == "en" else "קיר, שביל", "timeslots": [each("09:30:00", "light.turn_on", lamps, **shabbat), each("23:00:00", "light.turn_off", lamps, **shabbat)]},
                          {"name": "Not always both", "timeslots": [each("09:30:00", "light.turn_on", lamps, **shabbat), each("23:00:00", "light.turn_off", lamps[:1], **shabbat)]})
                self.at("tab-shabbat").click()
                card = self.page.locator(".card", has=self.at("edit-000002"))
                self.assertEqual(card.locator(".item").evaluate_all("all => all.map((i) => i.dataset.row)"), ["s-000002", "also-000001"])   # the same device
                self.assertEqual(card.locator("b").all_inner_texts(), [name, name])
                self.assertEqual(self.row("s-000002").locator(".texts .name").count(), 0)
                self.assertEqual(len(self.row("s-000003").locator("b").inner_text().split(", ")), 2)
                self.shot(f"timings-one-by-one-{language}")
                self.at("edit-000002").click()
                self.assertEqual(len(self.row("devices").locator("p").inner_text().split(", ")), 2)
                self.at("time-1").fill("22:30")
                self.assertEqual([a["entity_id"] for t in self.saved()[1]["timeslots"] for a in t["actions"]], lamps * 2)
        self.show(homes.big("en"), {"name": "ACs", "timeslots": [each("19:00:00", "switch.turn_on", acs)]}, {"name": "Two", "timeslots": [each("19:00:00", "switch.turn_on", acs[:2])]})
        self.assertEqual([self.row(f"s-00000{n}").locator("b").inner_text() for n in (1, 2)], ["Upper ACs", "Garden AC, Attic AC"])

    def test_the_coming_holidays(self):
        for language, texts in (("en", ("Passover", "Thu, April 22, 2027")), ("he", ("פסח", "22 באפריל 2027"))):
            with self.subTest(language):
                self.show(homes.one_light(language))
                self.js("() => { FakeHA.faults.calendar = 'broken'; }")
                self.at("tab-calendar").click()
                self.assertIn("broken", self.page.locator("[role=alert]").inner_text())
                self.js("() => { FakeHA.faults = {}; }")
                self.at("again").click()
                self.row("holiday-0").wait_for()
                for text in texts:
                    self.assertIn(text, self.row("holiday-0").inner_text())
                self.assertEqual((self.page.locator("a.link").get_attribute("href"), self.at("add").count()), ("/calendar", 0))
                self.shot(f"timings-calendar-{language}")

    def test_the_steps_to_a_new_one(self):
        for language, texts in (("en", ("Open", "Close", "Open, then close")), ("he", ("פתיחה", "סגירה", "פתיחה, ואחר כך סגירה"))):
            with self.subTest(language):
                self.show(homes.big(language))
                self.at("add").click()
                self.assertTrue(self.at("pick-light.all_lamps").inner_text().endswith({"en": "Study, Workshop, Guests", "he": "חדר עבודה, סדנה, חדר אורחים"}[language]))
                self.shot(f"timings-pick-{language}")
                self.at("pick-cover.shade").click()
                self.assertEqual(tuple(self.at(f"act-{does}").inner_text() for does in ("on", "off", "both")), texts)
                self.shot(f"timings-act-{language}")
                self.at("cancel").click()                                   # back to the devices, and then to the list
                self.assertEqual(self.at("pick-light.attic_lamp").count(), 1)
                self.at("cancel").click()
                self.assertEqual(self.focused(), "add")
                self.new("cover.shade", "off")
                self.at("time-0").fill("21:00")
                made, = self.saved()
                self.assertEqual([(a["service"], a["entity_id"]) for t in made["timeslots"] for a in t["actions"]], [("cover.close_cover", "cover.shade")])

    def test_a_new_one(self):
        for language, name in (("en", "Lamp · Every day"), ("he", "מנורה · כל יום")):
            with self.subTest(language):
                self.show(homes.one_light(language))
                self.new("light.study_lamp", "both" if language == "en" else "on")
                self.assertTrue(self.at("save").is_disabled())
                self.assertEqual(self.at("name").get_attribute("placeholder"), name)
                self.at("time-0").fill("07:00")
                if language == "he":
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
        self.new("switch.upper_acs")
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
        offered = self.page.locator(".pick").evaluate_all("all => all.map((b) => b.dataset.id.slice(5))")
        self.at("pick-light.study_lamp").click()
        self.at("act-on").click()
        self.assertEqual(sorted(offered), sorted(self.at("device").locator("option").evaluate_all("all => all.map((o) => o.value)")))   # where it can still be changed
        self.assertFalse([i for i in offered if i.startswith("climate.") or i == "switch.heater"])
        self.assertIn("switch.heater_timed", offered)

    def test_the_same_minute_asks_first(self):
        for answer, start, ran in (("ask-now", None, [["light.turn_on", "light.study_lamp"]]), ("ask-tomorrow", "2027-03-07", [])):
            with self.subTest(answer):
                self.show(homes.one_light("en"))
                self.new("light.study_lamp")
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
        self.new("light.study_lamp")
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
        for language, texts in (("en", ("Once: Tomorrow", "Next: tomorrow 20:00 on", "deleted by itself")), ("he", ("פעם אחת: מחר", "הבא: מחר 20:00 הדלקה", "נמחק לבד"))):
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
        self.assertEqual(self.rows(), ["s-000002", "s-000001"])   # by their dates
        self.at("tab-shabbat").click()
        self.assertEqual(self.rows(), ["also-000001"])
        self.assertEqual(self.page.locator(".pill").inner_text(), "Once")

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
