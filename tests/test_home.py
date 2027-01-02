"""The home page as a page, and the sheet that a row opens: settings, schedules and last changes (home.js) on made-up homes."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser  # noqa: E402
import homes  # noqa: E402
import voice  # noqa: E402

PAGE = "switcher-home-trial-home"
SECONDS = 1000
NOW = 1804320020     # 2027-03-06 10:00:20 in Jerusalem, in seconds


def event(ago, entity_id, state, **context):
    return {"when": NOW - ago, "entity_id": entity_id, "state": state, **context}


# A browser that can listen. The test says what it hears and when it stops; `mute` gives no end by itself
SLOWER = 20      # listen.js's 3 seconds of silence last a minute here: a slow PC must not end a sentence in the middle of a test
EARS = """([refuse, SLOWER]) => {
    const set = window.setTimeout;
    window.setTimeout = (f, ms, ...more) => set(f, ms === 3000 ? ms * SLOWER : ms, ...more);
    Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
    window.ears = [];
    window.SpeechRecognition = class {
        start() { if (refuse) throw new Error("no"); this.did = []; ears.push(this); }
        stop() { this.did.push("stop"); if (!window.mute) this.onend(); }
        abort() { this.did.push("abort"); if (!window.mute) this.onend(); }
        hear(...texts) { this.onresult({ results: texts.map((transcript) => [{ transcript }]) }); }
        fail(error) { this.onerror({ error }); this.onend(); }
    };
}"""

BY_HAND = {"context_user_id": "someone"}
BY_SCHEDULE = {"context_event_type": "call_service", "context_domain": "switch"}
BY_AUTOMATION = {"context_event_type": "automation_triggered", "context_name": "Evening"}


class Home(browser.PageTest):
    def show(self, home, ears=None, **more):
        self.open(home)
        if ears is not None:
            self.js(EARS, [ears == "refuse", SLOWER])
        self.js("more => { FakeHA.days = { '2027-03-06': 'shabbat' }; Object.assign(FakeHA, more); }", more)
        self.js("tag => FakeHA.mount(tag)", PAGE)
        self.page.locator(".item").first.wait_for()

    def at(self, data_id):
        return self.page.locator(f"[data-id='{data_id}']")

    def row(self, key):
        return self.page.locator(f"[data-row='{key}']")

    @property
    def sheet(self):
        return self.page.locator(".sheet")

    def now(self):
        """What the sheet says that the device is doing"""
        return self.sheet.locator(".now").inner_text()

    def pressed(self):
        return self.sheet.locator("[aria-pressed=true]").evaluate_all("all => all.map((b) => b.dataset.id)")

    def degrees(self):
        return self.sheet.locator(".degrees").inner_text()

    def focused(self):
        return self.js("tag => { const at = document.querySelector(tag).shadowRoot.activeElement; return at && (at.dataset.id || at.id); }", PAGE)

    def set(self, **states):
        self.js("s => FakeHA.set(s)", {k.replace("__", "."): v for k, v in states.items()})

    def put(self, entity_id, state, **attributes):
        """A new state with its attributes, at once"""
        self.js("""([id, state, more]) => { const now = FakeHA.world.states[id];
            FakeHA.world = { ...FakeHA.world, states: { ...FakeHA.world.states, [id]: { ...now, state, attributes: { ...now.attributes, ...more } } } }; FakeHA.build(); }""",
                [entity_id, state, attributes])

    def calls(self):
        return self.js("() => FakeHA.calls")

    def wait(self, seconds):
        self.page.clock.run_for(seconds * SECONDS)

    # --- the page ---

    def test_the_summary(self):
        for language, lights, acs, fine in (("en", "4\nLights on", "1\nACs on", "✓\nAll connected"), ("he", "4\nאורות דולקים", "1\nמזגנים פועלים", "✓\nהכל מחובר")):
            with self.subTest(language):
                home = homes.big(language)
                self.show(home)
                tiles = self.page.locator(".tile").evaluate_all("all => all.map((t) => t.innerText)")
                self.assertEqual(tiles, [lights, acs, home.t("כבוי\nדוד", "Off\nBoiler"), fine])
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)
                self.shot(f"home-{language}")
        self.set(light__attic_lamp="unavailable")
        self.assertEqual(self.page.locator(".tile").last.inner_text(), "1\nלא מחוברים: מנורה · עליית גג")

    def test_the_guard_says_that_it_is_on_duty(self):
        for language, says, wrong in (("en", "is on until today at 18:07", "Not as set: "), ("he", "פועל עד היום ב-18:07", "לא כפי שנקבע: ")):
            with self.subTest(language):
                self.show(homes.lights_only(language))
                self.assertEqual(self.page.locator(".main > p.soft").count(), 0)
                self.put("binary_sensor.guard_on_duty", "on", choice="keep", start="2027-03-05T15:29:00+00:00", end="2027-03-06T16:07:00+00:00", wrong=["light.study_lamp"])
                lines = self.page.locator(".main > p.soft")
                lines.nth(1).wait_for()
                self.assertIn(says.lower(), lines.nth(0).inner_text().lower())
                self.assertIn(wrong, lines.nth(1).inner_text())
                self.shot(f"home-guard-{language}")

    def test_by_type(self):
        self.show(homes.big("en"))
        titles = lambda: self.page.locator("h3").all_inner_texts()   # noqa: E731
        shown = lambda: self.page.locator(".item").evaluate_all("all => all.map((i) => i.dataset.item)")   # noqa: E731
        groups = ["light.all_lamps", "switch.lower_acs", "switch.upper_acs"]
        self.assertEqual(titles(), ["Groups", "ACs", "Other lights", "Boiler and plugs", "Shutters"])
        self.assertEqual(shown()[:3], groups)
        self.assertEqual((len(shown()), len(set(shown()))), (3 + 8 + 1 + 2 + 1, 3 + 8 + 1 + 2 + 1))     # the 10 lamps are in their group
        self.at("by-room").click()
        self.assertEqual(titles()[:2], ["Attic", "Cellar"])
        self.assertEqual((len(shown()), len(set(shown())), [i for i in shown() if i in groups]), (10 + 1 + 8 + 2 + 1, 10 + 1 + 8 + 2 + 1, []))
        self.js("tag => { document.querySelector(tag).remove(); FakeHA.mount(tag); }", PAGE)
        self.assertEqual(titles()[0], "Attic")     # remembered
        self.at("by-type").click()
        self.assertEqual(titles()[0], "Groups")

    def test_the_devices_of_a_group(self):
        self.show(homes.big("en"))
        self.assertEqual((self.at("show-light.all_lamps").inner_text(), self.at("show-switch.upper_acs").inner_text()), ("Show 10 lights", "Show 3 ACs"))
        self.at("show-switch.upper_acs").click()
        self.assertEqual(self.page.locator(".within .name").all_inner_texts(), ["Attic", "Cellar", "Garden"])
        self.assertEqual(self.row("of-climate.cellar_ac").locator(".state").inner_text(), "Cool 23° · fan low · 26° in the room")
        self.at("of-climate.cellar_ac").click()
        self.assertEqual(self.calls(), [["switch.turn_off", {"entity_id": "switch.cellar_ac"}]])
        self.at("hide-switch.upper_acs").click()
        self.assertEqual(self.at("names-light.all_lamps").locator("span").all_inner_texts()[:2], ["Attic", "Cellar"])     # all of them are called "Lamp"
        self.assertEqual(self.page.locator(".within").count(), 0)
        self.at("names-switch.upper_acs").click()       # the names do the same
        self.assertEqual(self.page.locator(".within").count(), 1)
        self.at("settings-switch.upper_acs").click()
        self.assertEqual(self.sheet.locator("h2").inner_text(), "Upper ACs")
        self.at("close").click()
        self.assertEqual(self.focused(), "settings-switch.upper_acs")

    def test_the_temperatures_of_the_season(self):
        """Shown only where all ACs that follow it have the same"""
        every = {f"climate.{r}_ac": {"cool": 24, "heat": 23} for r in ("attic", "cellar")}
        for more, texts in ((every, ["Cool 24°", "Heat 23°"]), ({**every, "climate.garden_ac": {"cool": 25, "heat": 23}}, ["Cool", "Heat 23°"]), ({}, ["Cool", "Heat"])):
            with self.subTest(texts):
                self.show(homes.big("en"), seasonal=more)
                self.assertEqual(self.page.locator(".season button").all_inner_texts(), texts)

    # --- thermometers ---

    def head(self, area):
        return self.page.locator(".head").filter(has=self.page.locator("h3", has_text=area))

    def test_thermometers_by_room(self):
        for language, room, above, battery, gone in (("en", "in the room", "Too warm (above 8°)", "Battery 14%", "Not connected"), ("he", "בחדר", "חם מדי (מעל 8°)", "סוללה 14%", "לא מחובר")):
            with self.subTest(language):
                home, chosen = homes.measured(language)
                self.show(home, care={"sensors": chosen})
                self.at("by-room").click()
                self.assertEqual(self.head(home.t("עליית גג", "Attic")).locator("button").inner_text(), "23.4° · 48%")
                self.assertEqual(self.head(home.t("מרתף", "Cellar")).locator("button").inner_text(), f"24.1° · 51% · {battery}")
                self.assertEqual(self.head(home.t("גינה", "Garden")).locator("button").inner_text(), gone)
                self.assertEqual(self.head(home.t("מסדרון", "Hallway")).locator("xpath=..").locator(".list").count(), 0)     # it has nothing else
                self.assertIn(f"24.1° {room}", self.row("climate.cellar_ac").inner_text())       # its room's, not its own
                self.assertIn(f"26° {room}", self.row("climate.garden_ac").inner_text())         # its own, when the room's doesn't report
                self.assertEqual([self.row("sensor.fridge_temperature").locator(x).inner_text() for x in (".state", ".value")], [above, "9.6°"])
                self.assertRegex(self.row("sensor.freezer_temperature").inner_text(), r"\n\u200e?-18.5°$")
                self.assertEqual(self.row("sensor.freezer_temperature").locator(".bad, .sw").count(), 0)
                self.assertEqual(self.row("sensor.tank_temperature").count(), 0)
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)
                self.shot(f"home-thermometers-{language}")
        self.set(sensor__cellar_clock_temperature="25.3")
        self.assertIn("25.3° בחדר", self.row("climate.cellar_ac").inner_text())

    def test_thermometers_by_type(self):
        home, chosen = homes.measured("en")
        self.show(home, care={"sensors": chosen})
        self.assertEqual(self.page.locator("h3").all_inner_texts(), ["Groups", "ACs", "Room temperatures", "Fridges and freezers", "Other lights", "Boiler and plugs", "Shutters"])
        self.assertEqual(self.page.locator("[data-kind=room] .name").all_inner_texts(), ["Attic", "Cellar", "Garden", "Hallway"])     # by the room, not "Clock"
        self.assertEqual(self.page.locator("[data-kind=fridge] .name, [data-kind=freezer] .name").all_inner_texts(), ["Fridge", "Freezer"])
        self.shot("home-thermometers-by-type-en")

    def test_a_thermometer_opens_its_history(self):
        home, chosen = homes.measured("en")
        self.show(home, care={"sensors": chosen})
        self.js("() => { window.opened = []; addEventListener('hass-more-info', (e) => opened.push(e.detail.entityId)); }")
        self.at("open-sensor.attic_clock_temperature").click()
        self.at("open-sensor.fridge_temperature").click()
        self.assertEqual(self.js("() => opened"), ["sensor.attic_clock_temperature", "sensor.fridge_temperature"])
        self.assertEqual((self.calls(), self.sheet.count()), ([], 0))

    def test_only_what_was_chosen_is_shown(self):
        home, _ = homes.measured("en")
        self.show(home)
        self.assertEqual(self.page.locator(".head, [data-row^='sensor.']").count(), 0)
        self.assertIn("26° in the room", self.row("climate.cellar_ac").inner_text())

    # --- the sheet ---

    def test_open_and_close(self):
        self.show(homes.lights_only("en"))
        self.at("open-light.study_lamp").click()
        self.assertEqual((self.sheet.get_attribute("role"), self.sheet.locator("h2").inner_text(), self.focused()), ("dialog", "Lamp", "sheet-title"))
        self.assertTrue(self.js("tag => document.querySelector(tag).shadowRoot.querySelector('.main').inert", PAGE))    # nothing behind it can be pressed
        self.page.keyboard.press("Escape")
        self.assertEqual((self.sheet.count(), self.focused()), (0, "open-light.study_lamp"))
        self.at("open-light.study_lamp").click()
        self.page.locator(".back").click(position={"x": 5, "y": 5})
        self.assertEqual(self.sheet.count(), 0)
        self.at("open-light.study_lamp").click()
        self.at("close").click()
        self.assertEqual((self.sheet.count(), self.calls()), (0, []))      # opening a device doesn't switch it

    def test_a_light(self):
        self.show(homes.lights_only("en"))
        self.at("open-light.study_lamp").click()
        self.assertEqual((self.now(), self.at("off").count()), ("Off", 0))
        self.at("on").click()
        self.wait(1)
        self.assertEqual((self.now(), self.calls()), ("Turning on…", [["light.turn_on", {"entity_id": "light.study_lamp"}]]))
        self.set(light__study_lamp="on")
        self.assertEqual(self.now(), "Turned on ✓")
        self.wait(3)
        self.assertEqual((self.now(), self.at("on").count(), self.at("off").count()), ("On", 0, 1))

    def test_a_device_that_is_gone_closes_it(self):
        self.show(homes.lights_only("en"))
        self.at("open-light.study_lamp").click()
        self.js("() => { FakeHA.put('entities', 'light.study_lamp', null); }")
        self.wait(1)
        self.assertEqual(self.sheet.count(), 0)
        self.assertFalse(self.js("tag => document.querySelector(tag).shadowRoot.querySelector('.main').inert", PAGE))

    def test_an_ac(self):
        for language in ("he", "en"):
            with self.subTest(language):
                home = homes.big(language)
                self.show(home)
                self.at("open-climate.cellar_ac").click()
                self.assertEqual((self.pressed(), self.degrees(), self.at("send").count(), self.at("on").count()), (["mode-cool", "fan-low"], "23°", 0, 0))    # what it does now
                self.assertEqual(self.sheet.locator(".stat b").all_inner_texts(), ["26°", "23°"])      # the room, and what it is set to
                self.shot(f"home-ac-{language}")
        self.at("mode-heat").click()
        self.at("warmer").click()
        self.at("fan-high").click()
        self.assertEqual((self.pressed(), self.degrees(), self.calls()), (["mode-heat", "fan-high"], "24°", []))    # nothing is sent before the button
        self.at("send").click()
        self.assertEqual(self.calls(), [["switcher_home_trial.turn_on_with", {"entity_id": "switch.cellar_ac", "mode": "heat", "temperature": 24, "fan": "high"}]])
        self.wait(1)
        self.assertEqual((self.now(), self.pressed(), self.degrees()), ("Sending to the AC…", ["mode-heat", "fan-high"], "24°"))
        self.put("climate.cellar_ac", "heat", temperature=23)
        self.assertEqual(self.now(), "Sending to the AC…")      # not all of it yet
        self.put("climate.cellar_ac", "heat", temperature=24, fan_mode="high")
        self.assertEqual(self.now(), "Sent to the AC ✓")
        self.put("climate.cellar_ac", "cool", temperature=23, fan_mode="low")     # a Breeze says the old state again for a moment
        self.wait(3)
        self.assertEqual(self.now(), "On · Heat 24° · fan high")
        self.wait(8)
        self.assertEqual(self.now(), "On · Cool 23° · fan low")               # and if it stays, it is so

    def test_modes_without_a_temperature(self):
        self.show(homes.big("en"))
        self.at("open-climate.cellar_ac").click()
        self.at("mode-dry").click()
        self.assertEqual((self.row("temperature").count(), self.pressed()), (0, ["mode-dry", "fan-auto"]))
        self.at("send").click()
        self.assertEqual(self.calls(), [["switcher_home_trial.turn_on_with", {"entity_id": "switch.cellar_ac", "mode": "dry", "fan": "auto"}]])

    def test_the_ends_of_the_temperature(self):
        self.show(homes.big("en"))
        self.put("climate.cellar_ac", "cool", temperature=29)
        self.at("open-climate.cellar_ac").click()
        self.at("warmer").click()
        self.assertEqual((self.degrees(), self.at("warmer").is_disabled(), self.at("colder").is_enabled()), ("30°", True, True))

    def test_an_ac_that_is_off_turns_on_as_set_for_it(self):
        self.show(homes.big("en"))
        self.at("open-climate.attic_ac").click()
        self.assertEqual((self.now(), self.pressed(), self.degrees(), self.at("off").count(), self.at("send").count()), ("Off", ["mode-cool", "fan-auto"], "24°", 0, 0))
        self.assertEqual((self.at("on").inner_text(), self.sheet.locator(".stat").last.inner_text()), ("Turn on: Cool 24°", "Will start at\n24°"))
        self.at("on").click()
        self.assertEqual(self.calls(), [["switch.turn_on", {"entity_id": "switch.attic_ac"}]])

    def test_an_ac_that_is_off_turns_on_with_what_was_chosen(self):
        self.show(homes.big("en"))
        self.at("open-climate.attic_ac").click()
        self.at("colder").click()
        self.assertEqual((self.at("on").inner_text(), self.calls()), ("Turn on: Cool 23°", []))
        self.at("on").click()
        self.assertEqual(self.calls(), [["switcher_home_trial.turn_on_with", {"entity_id": "switch.attic_ac", "mode": "cool", "temperature": 23, "fan": "auto"}]])

    def test_what_was_chosen_stays_when_it_fails(self):
        self.show(homes.big("en"), faults={"service": "x"})
        self.at("open-climate.attic_ac").click()
        self.at("mode-heat").click()
        self.at("on").click()
        self.assertEqual((self.sheet.locator("[role=alert]").inner_text(), self.pressed()), ("Not sent · the command failed", ["mode-heat", "fan-auto"]))
        self.js("() => { delete FakeHA.faults.service; }")
        self.at("retry-in-climate.attic_ac").click()
        self.assertEqual(self.calls()[-1][1]["mode"], "heat")
        self.wait(21)
        self.assertEqual((self.sheet.locator("[role=alert]").inner_text(), self.pressed()), ("Not sent · no response from the device", ["mode-heat", "fan-auto"]))

    def test_a_group_of_acs(self):
        self.show(homes.big("en"))
        self.at("open-switch.upper_acs").click()
        self.assertEqual((self.now(), self.pressed(), self.degrees()), ("1 of 3 on", ["in-season-cool", "mode-cool", "fan-low"], "23°"))     # as the one that is on
        inside = self.sheet.locator(".stat").evaluate_all("all => all.map((r) => r.dataset.row)")
        self.assertEqual(sorted(inside), ["in-climate.attic_ac", "in-climate.cellar_ac", "in-climate.garden_ac"])
        self.at("warmer").click()
        self.at("send").click()
        self.assertEqual(self.calls(), [["switcher_home_trial.turn_on_with", {"entity_id": "switch.upper_acs", "mode": "cool", "temperature": 24, "fan": "low"}]])
        self.wait(1)
        for n, ac in enumerate(("attic", "cellar", "garden")):
            self.assertEqual(self.now(), f"Sending to the AC… {n} of 3")
            self.put(f"climate.{ac}_ac", "cool", temperature=24)
        self.assertEqual(self.now(), "Sent to 3 ACs ✓")
        self.wait(3)
        self.assertEqual(self.now(), "All on")
        self.at("off").click()
        self.assertEqual(self.calls()[-1], ["switch.turn_off", {"entity_id": "switch.upper_acs"}])
        self.at("in-open-climate.garden_ac").click()
        self.assertEqual(self.sheet.locator("h2").inner_text(), "Garden AC")
        self.at("close").click()
        self.assertEqual(self.focused(), "open-switch.upper_acs")

    def test_a_group_that_is_off_turns_each_on_as_set_for_it(self):
        self.show(homes.big("en"))
        self.at("open-switch.lower_acs").click()
        self.assertEqual((self.pressed(), self.degrees(), self.at("on").inner_text()), (["in-season-cool", "mode-cool", "fan-auto"], "24°", "Turn all on: Cool 24°"))
        self.at("on").click()
        self.assertEqual(self.calls(), [["switch.turn_on", {"entity_id": "switch.lower_acs"}]])

    def test_a_group_whose_acs_are_set_differently_gets_what_is_shown(self):
        self.show(homes.big("en"))
        self.put("switch.library_ac", "off", on_temperature=26)
        self.at("open-switch.lower_acs").click()
        self.assertEqual(self.at("on").inner_text(), "Turn all on: Cool 24°")
        self.at("on").click()
        self.assertEqual(self.calls(), [["switcher_home_trial.turn_on_with", {"entity_id": "switch.lower_acs", "mode": "cool", "temperature": 24, "fan": "auto"}]])

    def test_an_ac_that_is_not_set_up(self):
        for admin in (True, False):
            with self.subTest(admin):
                self.open(homes.big("en"))
                self.js("admin => { FakeHA.start({ ...FakeHA.world, user: { is_admin: admin } }); }", admin)
                self.js("tag => FakeHA.mount(tag)", PAGE)
                self.at("open-climate.study_ac").click()
                self.assertEqual((self.at("send").count() + self.at("on").count(), self.sheet.locator("a[href='/switcher-home-setup']").count()), (0, int(admin)))

    def test_the_boiler(self):
        self.show(homes.big("en"))
        self.at("open-switch.heater").click()
        self.assertIn("Turns off by itself after 60 minutes", self.sheet.inner_text())
        self.at("on").click()
        self.assertEqual(self.calls(), [["switch.turn_on", {"entity_id": "switch.heater_timed"}]])
        self.set(switch__heater="on", sensor__heater_power="2400", sensor__heater_off_at="2027-03-06T08:45:00+00:00")
        self.wait(3)
        self.assertEqual(self.now(), "On · 2,400 W · 45 min left")
        self.assertIn("Turns off at 10:45", self.sheet.inner_text())
        self.assertEqual(self.page.locator(".tile").nth(2).inner_text(), "45 min left\nBoiler")
        self.wait(120)
        self.assertEqual(self.now(), "On · 2,400 W · 43 min left")
        self.shot("home-boiler-en")

    def test_a_shutter(self):
        self.show(homes.big("en"))
        self.at("open-cover.shade").click()
        self.at("in-up-cover.shade").click()
        self.wait(1)
        self.assertEqual(self.now(), "Opening…")
        self.at("in-stop-cover.shade").click()
        self.assertEqual(self.now(), "Closed")
        self.at("in-down-cover.shade").click()
        self.assertEqual(self.calls(), [[f"cover.{x}_cover", {"entity_id": "cover.shade"}] for x in ("open", "stop", "close")])

    def test_its_schedules(self):
        self.show(homes.big("en"))
        self.js("all => FakeHA.seed(all)", [
            {"name": n, "enabled": on, "timeslots": [{"start": "12:00:00", "actions": [{"service": "switch.turn_on", "entity_id": e}]}]}
            for n, e, on in (("Its own", "switch.attic_ac", True), ("Of its group", "switch.upper_acs", False), ("Another", "switch.lower_acs", True))])
        self.wait(1)
        self.at("open-climate.attic_ac").click()
        self.assertEqual(self.sheet.locator("[data-row^='schedule-']").all_inner_texts(), ["Its own\nNext: Today at 12:00", "Of its group\nThis schedule is off"])
        self.assertEqual(self.sheet.locator("a[href='/switcher-home-timings']").count(), 1)

    def test_the_schedules_of_a_group(self):
        """Also one that names all its devices, one by one"""
        self.show(homes.big("en"))
        on = lambda ids: {"start": "12:00:00", "actions": [{"service": "switch.turn_on", "entity_id": i} for i in ids]}   # noqa: E731
        acs = ["switch.attic_ac", "switch.cellar_ac", "switch.garden_ac"]
        self.js("all => FakeHA.seed(all)", [{"name": n, "enabled": False, "timeslots": [on(ids)]} for n, ids in (("All three", acs), ("Two", acs[:2]), ("The group", ["switch.upper_acs"]))])
        self.wait(1)
        self.at("open-switch.upper_acs").click()
        self.assertEqual(self.sheet.locator("[data-row^='schedule-'] b").all_inner_texts(), ["All three", "The group"])

    def test_its_last_changes(self):
        log = [event(90000, "switch.cellar_ac", "on", **BY_SCHEDULE), event(89996, "climate.cellar_ac", "cool"), event(3600, "climate.cellar_ac", "off"),
               event(600, "climate.cellar_ac", "cool", **BY_HAND)]
        for language, texts in (("en", ("On · Cool\nToday at 09:50 · By hand in HA", "Off\nToday at 09:00 · Not from HA: app, remote or by hand",
                                        "On · Cool\nFriday at 09:00 · A schedule or an automation")),
                                ("he", ("פועל · קירור\nהיום ב-09:50 · ידני מ-HA", "כבוי\nהיום ב-09:00 · לא מ-HA: אפליקציה, שלט או ביד",
                                        "פועל · קירור\nיום שישי ב-09:00 · תזמון או אוטומציה"))):
            with self.subTest(language):
                self.show(homes.big(language), logbook=log)
                self.at("open-climate.cellar_ac").click()
                self.row(f"change-{(NOW - 600) * 1000}").wait_for()
                self.assertEqual(tuple(self.sheet.locator("[data-row^='change-']").all_inner_texts()), texts)
                self.shot(f"home-changes-{language}")

    def test_without_the_logbook(self):
        home = homes.one_light("en")
        home.config["components"].remove("logbook")
        self.show(home)
        self.at("open-light.study_lamp").click()
        self.wait(1)
        self.assertNotIn("Last changes", self.sheet.inner_text())
        self.assertEqual(self.js("() => FakeHA.asked.filter((m) => m.type.startsWith('logbook')).length"), 0)

    def test_what_a_change_is(self):
        self.open(homes.one_light("en"))
        changes = lambda *events: [(c["state"], *c["source"]) for c in self.js("([e, id]) => P.changesOf(e, id)", [events, "light.a"])]   # noqa: E731
        self.assertEqual(changes(event(9, "light.a", "on", **BY_AUTOMATION)), [("on", "automation", "Evening")])
        self.assertEqual(changes(event(90, "light.a", "on"), event(60, "light.a", "unavailable"), event(30, "light.a", "on")), [("on", "outside")])   # it was only disconnected
        self.assertEqual(changes(event(90, "light.a", "on"), event(60, "light.a", "off"), event(55, "light.a", "on")), [("on", "outside")])   # a flicker
        self.assertEqual(changes(event(90, "light.b", "on", **BY_HAND), event(30, "light.a", "on")), [("on", "outside")])     # too long after the command
        self.assertEqual(changes(event(33, "light.b", "off", **BY_HAND), event(30, "light.a", "on")), [("on", "outside")])    # another command

    # --- speaking ---

    def told(self):
        return self.js("() => FakeHA.asked.filter((m) => m.type === 'conversation/process').map(({ type, ...m }) => m)")

    def lines(self):
        return self.sheet.locator(".talked p").all_inner_texts()

    def ear(self, does, *what):
        """Something that the browser's ears do or did, the last ones"""
        return self.js("([does, what]) => { const ear = ears.at(-1); return typeof ear[does] === 'function' ? void ear[does](...what) : ear[does]; }", [does, what])

    def state(self):
        at = self.page.locator("[data-part='talk-state']")
        return at.inner_text() if at.is_visible() else None

    def pressed_ear(self):
        return self.at("talk-listen").get_attribute("aria-pressed") == "true"

    def test_listening(self):
        for language, word, code, listening in (("en", "Speak", "en-US", "Listening…"), ("he", "דיבור", "he-IL", "מקשיב…")):
            with self.subTest(language):
                self.show(homes.big(language), ears=True, answers=[["Which light? A or B?", True], ["Turned on: A.", False]])
                self.assertEqual(self.at("talk").inner_text().strip(), word)
                self.shot(f"home-listen-button-{language}")
                self.assertEqual(self.js("() => ears.length"), 0)       # never by itself
                self.at("talk").click()
                self.assertEqual((self.ear("lang"), self.state(), self.focused(), self.pressed_ear()), (code, listening, "talk-listen", True))
                self.ear("hear", "turn on")
                self.ear("hear", "turn on the light")
                self.assertEqual(self.at("talk-text").input_value(), "turn on the light")
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)
                self.shot(f"home-listen-{language}")
                self.assertEqual(self.told(), [])
                self.ear("onend")
                self.sheet.get_by_text("Which light?").wait_for()
                self.assertEqual([m["text"] for m in self.told()], ["turn on the light"])
                self.assertEqual((self.at("talk-text").input_value(), self.pressed_ear(), self.state()), ("", False, None))
                self.assertEqual(self.js("() => ears.length"), 1)       # nor after a question
                self.at("talk-listen").click()
                self.ear("hear", "A")
                self.at("talk-listen").click()                          # "I finished speaking"
                self.sheet.get_by_text("Turned on: A.").wait_for()
                self.assertEqual((self.ear("did"), self.lines()), (["stop"], ["Turned on: A.", "A", "Which light? A or B?", "turn on the light"]))
                self.assertTrue(self.told()[1]["conversation_id"])
                self.shot(f"home-listened-{language}")

    def test_the_language_that_is_spoken(self):
        """Home Assistant may be in English in a home where Hebrew is spoken"""
        home = homes.big("he")
        home.language = "en"
        self.show(home, ears=True, answers=[["בוצע.", False]])
        self.at("talk").click()
        self.assertEqual((self.ear("lang"), self.state(), self.at("talk-he").get_attribute("aria-pressed")), ("he-IL", "Listening…", "true"))
        self.assertIn("תדליק את הדוד לשעה", self.sheet.inner_text())
        self.shot("home-listen-he-in-en")
        width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
        self.assertLessEqual(width, screen)
        self.ear("hear", "the league it's cool")
        self.at("talk-en").click()                  # it begins again, and forgets what it heard
        self.assertEqual((self.js("() => ears.map((e) => [e.lang, e.did])"), self.at("talk-text").input_value(), self.told()), ([["he-IL", ["abort"]], ["en-US", []]], "", []))
        self.assertIn("Turn on the boiler for an hour", self.sheet.inner_text())
        self.at("talk-listen").click()
        self.at("talk-he").click()                  # while it isn't listening it only changes
        self.assertEqual((self.js("() => ears.length"), self.pressed_ear()), (2, False))
        self.page.keyboard.press("Escape")
        self.at("talk").click()
        self.assertEqual(self.ear("lang"), "he-IL")
        self.js("tag => { document.querySelector(tag).remove(); FakeHA.mount(tag); }", PAGE)
        self.at("talk").click()
        self.assertEqual(self.ear("lang"), "he-IL")

    def test_a_language_that_was_chosen_is_remembered(self):
        self.show(homes.big("he"), ears=True)
        self.at("talk").click()
        self.at("talk-en").click()
        self.js("tag => { document.querySelector(tag).remove(); FakeHA.mount(tag); }", PAGE)
        self.at("talk").click()
        self.assertEqual((self.ear("lang"), self.at("talk-en").get_attribute("aria-pressed")), ("en-US", "true"))

    def test_the_end_of_what_was_said(self):
        self.show(homes.big("en"), ears=True, answers=[["Done.", False]] * 4)
        self.at("talk").click()
        self.wait(20)
        self.assertEqual(self.ear("did"), [])       # it waits for the first word as long as the browser does
        self.ear("hear", "what", "what is", "on")   # some phones repeat, some don't
        self.at("talk-send").click()
        self.assertEqual([m["text"] for m in self.told()], ["what is on"])
        self.sheet.get_by_text("Done.").first.wait_for()

        self.at("talk-listen").click()              # a browser that never says that it ended
        self.js("() => { window.mute = true; }")
        self.ear("hear", "what is off")
        self.wait(2 * SLOWER)
        self.assertEqual(self.ear("did"), [])
        self.wait(2 * SLOWER)
        self.assertEqual((self.ear("did"), len(self.told())), (["stop"], 1))
        self.wait(3 * SLOWER)
        self.assertEqual((self.ear("did"), [m["text"] for m in self.told()]), (["stop", "abort"], ["what is on", "what is off"]))
        self.ear("onend")
        self.ear("hear", "and more")
        self.assertEqual((len(self.told()), self.at("talk-text").input_value()), (2, ""))

    def test_listening_that_is_left(self):
        """Typing takes over, and closing or leaving the page ends it. Nothing is sent."""
        self.show(homes.big("en"), ears=True)
        self.at("talk").click()
        self.ear("hear", "turn on")
        self.at("talk-text").press("End")
        self.at("talk-text").press_sequentially(" A")
        self.assertEqual((self.at("talk-text").input_value(), self.focused(), self.pressed_ear(), self.state(), self.ear("did")), ("turn on A", "talk-text", False, None, ["abort"]))
        self.at("talk-listen").click()
        self.assertEqual(self.at("talk-text").input_value(), "")
        self.ear("hear", "turn off")
        self.page.keyboard.press("Escape")
        self.assertEqual((self.sheet.count(), self.ear("did")), (0, ["abort"]))
        self.at("talk").click()
        self.js("tag => document.querySelector(tag).remove()", PAGE)
        self.assertEqual(self.ear("did"), ["abort"])
        self.assertEqual(self.told(), [])

    def test_a_phone_that_is_locked_while_listening(self):
        self.show(homes.big("en"), ears=True)
        self.at("talk").click()
        self.ear("hear", "turn on")
        self.js("() => { Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); }")
        self.assertEqual((self.ear("did"), self.pressed_ear(), self.state(), self.at("talk-text").input_value(), self.told()), (["abort"], False, None, "turn on", []))

    def test_listening_that_fails(self):
        for language, says in (("en", ["didn't hear", "isn't allowed", "can't listen now", "no microphone", "This browser can't"]), ("he", ["לא שמעתי", "אין גישה", "אי אפשר להקשיב עכשיו", "אין כאן מיקרופון", "הדפדפן הזה לא"])):
            with self.subTest(language):
                self.show(homes.big(language), ears=True)
                self.at("talk").click()
                for error, text in zip(("no-speech", "not-allowed", "network", "audio-capture"), says):
                    self.ear("hear", "turn on")
                    self.ear("fail", error)
                    self.assertIn(text, self.state())
                    self.assertEqual(self.at("talk-text").input_value(), "turn on")      # it can still be sent
                    self.shot(f"home-listen-{error}-{language}")
                    self.at("talk-listen").click()
                self.ear("onend")
                self.assertIn(says[0], self.state())        # it ended without a word
                self.at("talk-listen").click()
                self.ear("fail", "service-not-allowed")
                self.assertIn(says[4], self.state())
                self.assertEqual(self.at("talk-listen").count(), 0)
                self.assertEqual(self.told(), [])

    def test_a_browser_that_refuses_to_listen(self):
        self.show(homes.big("en"), ears="refuse")
        self.at("talk").click()
        self.assertIn("This browser can't", self.state())
        self.assertEqual((self.focused(), self.at("talk-listen").count()), ("talk-text", 0))

    def test_where_it_does_not_listen(self):
        """In the app, and at an address that isn't secure"""
        for where in ("() => { window.externalApp = {}; }", "() => Object.defineProperty(window, 'isSecureContext', { value: false })"):
            with self.subTest(where):
                self.show(homes.big("en"), ears=True)
                self.assertEqual(self.at("talk").inner_text().strip(), "Speak")
                self.js(where)
                self.set(light__a="on")
                self.js("tag => document.querySelector(tag).draw()", PAGE)
                self.assertEqual(self.at("talk").inner_text().strip(), "Ask")

    def test_asking(self):
        for language, word in (("en", "Ask"), ("he", "בקשה")):
            with self.subTest(language):
                home = homes.big(language)
                self.show(home, answers=[["Which light? A or B?", True], ["Turned on: A.", False]])
                self.assertEqual(self.at("talk").inner_text().strip(), word)
                self.shot(f"home-talk-button-{language}")
                self.at("talk").click()
                self.assertEqual(self.focused(), "talk-text")       # the keyboard opens at once, and may have a microphone
                self.assertIn(home.t("תדליק את הדוד לשעה", "Turn on the boiler for an hour"), self.sheet.inner_text())
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)
                self.shot(f"home-talk-{language}")
                self.at("talk-send").click()        # nothing was said
                self.assertEqual(self.told(), [])
                self.at("talk-text").fill(" turn on the light ")
                self.page.keyboard.press("Enter")
                self.sheet.get_by_text("Which light?").wait_for()
                self.assertEqual((self.at("talk-text").input_value(), self.focused()), ("", "talk-text"))
                self.at("talk-text").fill("A")
                self.at("talk-send").click()
                self.sheet.get_by_text("Turned on: A.").wait_for()
                self.assertEqual(self.lines(), ["Turned on: A.", "A", "Which light? A or B?", "turn on the light"])
                first, second = self.told()
                self.assertEqual(first, {"text": "turn on the light", "language": language, "agent_id": "conversation.home"})
                self.assertEqual((second["text"], bool(second["conversation_id"])), ("A", True))    # the answer to its question
                self.shot(f"home-talked-{language}")
                self.page.keyboard.press("Escape")
                self.assertEqual((self.sheet.count(), self.focused()), (0, "talk"))

    def test_what_it_suggests_saying_is_understood(self):
        for made_up in (homes.big, homes.lights_only):
            for language in ("en", "he"):
                with self.subTest(made_up.__name__, language=language):
                    home = made_up(language)
                    self.show(home)
                    self.at("talk").click()
                    lines = self.sheet.locator("p").last.inner_text().split('"')[1::2]
                    self.assertGreaterEqual(len(lines), 2)
                    for line in lines:
                        self.assertIn(voice.shown(voice.TIMING.understand(line, voice.home_of(home))).split()[0], ("on", "list", "when", "yes:"), line)

    def test_an_answer_that_does_not_come_is_not_asked_for_again(self):
        self.show(homes.big("en"), answers=[None])
        self.at("talk").click()
        self.at("talk-text").fill("turn off everything")
        self.at("talk-send").click()
        self.assertEqual(self.at("talk-send").get_attribute("aria-busy"), "true")
        self.at("talk-send").click()
        self.wait(46)
        self.assertIn("Look on the page", self.lines()[0])
        self.assertEqual(len(self.told()), 1)
        self.assertIsNone(self.at("talk-send").get_attribute("aria-busy"))

    def test_speaking_that_fails(self):
        self.show(homes.big("en"), faults={"conversation/process": "No such assistant"})
        self.at("talk").click()
        self.at("talk-text").fill("what is on")
        self.at("talk-send").click()
        self.sheet.get_by_text("No such assistant").wait_for()
        self.at("close").click()
        self.assertEqual(self.sheet.count(), 0)

    def test_no_speaking_without_its_part_in_home_assistant(self):
        self.show(homes.big("en"))
        self.assertEqual(self.at("talk").count(), 1)
        self.set(conversation__home="unavailable")
        self.assertEqual(self.at("talk").count(), 0)


if __name__ == "__main__":
    unittest.main()
