"""Creating a schedule that is off, on a stand-in for the Scheduler component (fake_ha.js)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser  # noqa: E402
import homes  # noqa: E402

LAMP_ON = {"service": "light.turn_on", "entity_id": "light.study_lamp"}
# The page's clock starts at 10:00:20 on a Saturday, so this is created inside its own slot
WANT = {"name": "Lamp evening", "tags": ["שבת"], "weekdays": ["sat"], "slots": [{"start": "10:00:00", "stop": "11:00:00", "actions": [LAMP_ON]}]}
CONDITION = {"entity_id": "sensor.day_kind", "match_type": "is", "value": "holiday"}


class Schedules(browser.PageTest):
    def create(self, want=None, faults=None):
        """{"made": schedule} or {"error": text, "left": what stayed}"""
        self.open(homes.one_light("en"))
        self.js("f => { Object.assign(FakeHA.faults, f); }", faults or {})
        return self.again(want)

    def again(self, want=None):
        self.js("""want => { window.done = null;
            P.createSchedule(FakeHA.hass, want).then((made) => { window.done = { made }; }, (e) => { window.done = { error: e.message, left: e.left }; }); }""",
                {**WANT, **(want or {})})
        for _ in range(400):
            self.page.clock.run_for(100)
            done = self.js("() => window.done")
            if done:
                return done
        self.fail("no answer")

    def kept(self):
        return self.js("() => FakeHA.schedules")

    def ran(self):
        return self.js("() => FakeHA.ran")

    def test_created_off_and_read_back(self):
        made = self.create()["made"]
        self.assertEqual((made["name"], made["tags"], made["weekdays"], made["enabled"]), ("Lamp evening", ["שבת"], ["sat"], False))
        self.assertEqual((made["start_date"], made["end_date"]), (None, None))   # the year ahead is gone
        self.assertEqual(self.js("() => FakeHA.calls"), [["switch.turn_off", {"entity_id": made["entity_id"]}]])
        self.page.clock.run_for(5000)
        self.assertEqual(self.ran(), [])
        self.assertEqual(len(self.kept()), 1)

    def test_the_obvious_way_would_have_switched_the_light(self):
        """Control: without the start date a year ahead, the stand-in runs it at once, as the component does."""
        self.open(homes.one_light("en"))
        self.js("""want => FakeHA.hass.callApi('POST', 'scheduler/add', { name: want.name, tags: want.tags, weekdays: want.weekdays,
            repeat_type: 'repeat', timeslots: want.slots })""", WANT)
        self.page.clock.run_for(1000)
        self.assertEqual(self.ran(), [["light.turn_on", "light.study_lamp"]])

    def test_everything_that_was_asked_for_is_kept(self):
        slot = {"start": "sunset-00:30:00", "stop": "23:00:00", "conditions": [CONDITION], "condition_type": "and", "track_conditions": True,
                "actions": [{**LAMP_ON, "service_data": {"brightness": 100}}]}
        made = self.create({"slots": [slot], "start_date": "2027-04-01", "end_date": "2027-05-01", "tags": []})["made"]
        self.assertEqual((made["start_date"], made["end_date"], made["tags"]), ("2027-04-01", "2027-05-01", []))
        self.assertEqual(made["timeslots"][0], slot)

    def test_an_ac_with_settings(self):
        action = {"service": "switcher_home_trial.turn_on_with", "entity_id": "switch.study_ac", "service_data": {"mode": "heat", "temperature": 22}}
        made = self.create({"slots": [{"start": "10:00:00", "actions": [action]}]})["made"]
        self.assertEqual(made["timeslots"][0]["actions"], [action])

    def test_empty_fields_are_left_out(self):
        self.assertIn("made", self.create({"slots": [{"start": "10:00:00", "stop": None, "conditions": [], "actions": [LAMP_ON]}]}))

    def test_refused_before_anything_is_sent(self):
        climate = {"service": "climate.turn_on", "entity_id": "climate.study_ac"}
        for want, text in (({"name": " "}, "name"), ({"weekdays": []}, "day"), ({"slots": []}, "time"),
                           ({"slots": [{"start": "25:00:00", "actions": [LAMP_ON]}]}, "not a time"),
                           ({"slots": [{"start": "10:00:00", "actions": [climate]}]}, "through its switch")):
            with self.subTest(text):
                self.assertIn(text, self.create(want)["error"])
                self.assertEqual(self.kept(), [])

    def test_a_name_that_exists(self):
        self.create()
        self.assertIn("already", self.again()["error"])
        self.assertEqual(len(self.kept()), 1)

    def test_refused_by_the_scheduler(self):
        got = self.create({"weekdays": ["someday"]})
        self.assertIn("weekdays", got["error"])
        self.assertEqual((got["left"], self.kept()), (None, []))

    def test_when_something_fails_nothing_stays_and_nothing_runs(self):
        for faults in ({"service": "x"}, {"turn_off": "ignored"}, {"edit": "ignored"}, {"edit": "no answer"}, {"add": "no answer, but done"}):
            with self.subTest(faults):
                got = self.create(faults=faults)
                self.assertIn("error", got)
                self.page.clock.run_for(5000)
                self.assertEqual((got["left"], self.kept(), self.ran()), (None, [], []))

    def test_what_could_not_be_removed_is_named(self):
        got = self.create(faults={"service": "x", "remove": "ignored"})
        kept, = self.kept()
        self.assertEqual((got["left"], kept["start_date"], self.ran()), (kept["entity_id"], "2028-03-05", []))   # can't run for a year
        got = self.create(faults={"listed": "never"})
        self.assertEqual((got["left"], self.ran()), (WANT["name"], []))
        self.assertEqual(self.create(faults={"add": "no answer"})["left"], WANT["name"])   # it can't know

    def test_another_schedule_is_never_touched(self):
        self.open(homes.one_light("en"))
        self.js("""() => FakeHA.schedules.push({ schedule_id: 'mine', name: 'Mine', entity_id: 'switch.schedule_mine', enabled: true, listed: true,
            tags: ['שבת'], weekdays: ['daily'], start_date: null, end_date: null, repeat_type: 'repeat', timeslots: [] })""")
        before = self.kept()
        self.js("() => { FakeHA.faults.edit = 'ignored'; }")
        self.assertIn("error", self.again())
        self.assertEqual(self.kept(), before)

    def test_from_the_page(self):
        for language, device, name in (("en", "switch.upper_acs", "Upper ACs Turn off 22:30 Shabbat"),
                                       ("he", "climate.attic_ac", "מזגן עליית גג כיבוי 22:30 שבת")):
            with self.subTest(language):
                self.open(homes.big(language))
                self.js("() => FakeHA.mount('switcher-home-trial-schedule')")
                form = self.page.locator("switcher-home-trial-schedule form")
                offered = form.locator("[name=device] option").evaluate_all("all => all.map((o) => o.value)")
                self.assertNotIn("climate.study_ac", offered)   # not set up
                form.locator("[name=device]").select_option(device)
                form.locator("[name=action]").select_option("off")
                form.locator("[name=time]").fill("22:30")
                form.locator("[name=days]").select_option("shabbat")
                form.locator("button").click()
                for _ in range(50):
                    self.page.clock.run_for(100)
                    if form.locator("button").is_enabled():
                        break
                self.assertIn(name, form.locator(".result").inner_text())
                made, = self.kept()
                self.assertEqual((made["name"], made["tags"], made["weekdays"], made["enabled"]), (name, ["שבת"], ["sat"], False))
                self.assertEqual(made["timeslots"][0]["actions"], [
                    {"service": "switch.turn_off", "entity_id": device.replace("climate.", "switch."), "service_data": {}}])
                self.shot(f"schedule-{language}")


if __name__ == "__main__":
    unittest.main()
