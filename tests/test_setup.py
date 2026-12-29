"""The setup page on made-up homes (homes.py), with a stand-in for Home Assistant (fake_ha.js)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser  # noqa: E402
import homes  # noqa: E402

PAGE = "switcher-home-trial-setup"
SETUP = "switcher_home_trial/setup"
IDLE = f"!document.querySelector('{PAGE}').working.size"


class Setup(browser.PageTest):
    def show(self, home, step=None, before="", **props):
        self.open(home)
        if before:
            self.js(f"() => {{ {before} }}")
        self.js("([tag, props]) => FakeHA.mount(tag, props)", [PAGE, props])
        self.page.locator(f"{PAGE} h2.step").wait_for()
        if step:
            self.go(step)

    def at(self, data_id):
        return self.page.locator(f"[data-id='{data_id}']")

    def row(self, data_id):
        return self.page.locator(f"[data-row='{data_id}']")

    def go(self, step):
        self.at(f"step-{step}").click()

    def tap(self, *ids):
        for i in ids:
            self.at(i).click()

    def text(self):
        return self.page.locator(PAGE).inner_text()

    def until(self, code, arg=None):
        self.page.wait_for_function(code, arg=arg)

    def seen(self, text):
        self.page.locator(PAGE).get_by_text(text).first.wait_for()

    def calls(self):
        return self.js("() => FakeHA.calls")

    def asked(self, end):
        return self.js("end => FakeHA.asked.filter((m) => m.type.endsWith(end)).map(({ type, ...m }) => m)", end)

    def done(self):
        """The steps marked as done."""
        return self.js("""tag => [...document.querySelector(tag).shadowRoot.querySelectorAll('nav button')]
            .filter((b) => b.textContent.includes('✓')).map((b) => b.dataset.id.slice(5))""", PAGE)

    def fits(self):
        width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
        self.assertLessEqual(width, screen)

    def check_ac(self, ac):
        for _ in range(3):
            self.tap(f"send-{ac}", f"yes-{ac}")
        self.at(f"again-{ac}").wait_for()

    def test_a_whole_home_from_this_page_alone(self):
        for language, rooms, acs in (("he", 10, 8), ("en", 10, 8), ("he", 1, 0)):
            with self.subTest(language=language, rooms=rooms):
                home = homes.fresh(language, rooms, acs)
                self.show(home)
                self.assertEqual(self.at("step-devices").get_attribute("aria-current"), "step")   # the first that isn't done
                self.shot(f"setup-devices-{language}-{rooms}")
                self.tap("confirm")
                self.until(f"() => FakeHA.known.devices.length === {rooms * 2 + acs}")
                self.tap("next")
                self.shot(f"setup-names-{language}-{rooms}")
                self.fits()
                self.tap("save")
                self.until(f"n => Object.keys(FakeHA.world.areas).length === n && {IDLE}", rooms)
                self.assertEqual(sorted(a["name"] for a in self.js("() => Object.values(FakeHA.world.areas)")),
                                 sorted(home.t(*r) for r in homes.FRESH_ROOMS[:rooms]))
                self.assertIn("names", self.done())
                self.tap("next")
                for n in range(acs):
                    self.check_ac(f"climate.c{n}")
                self.shot(f"setup-acs-{language}-{rooms}")
                self.tap("next")
                self.shot(f"setup-groups-{language}-{rooms}")
                self.fits()
                for _ in range(rooms + (acs > 1)):
                    self.page.locator("[data-id^='create-']").first.click()
                    self.until(f"() => {IDLE}")
                self.seen(home.t("ההגדרה הושלמה", "Setup is finished"))
                self.shot(f"setup-end-{language}-{rooms}")
                self.assertEqual(self.done(), ["check", "devices", "names", "acs", "groups"])
                found = self.js("() => P.discover(FakeHA.hass)")
                self.assertEqual([[i["kind"] for i in r["items"]].count("light_group") for r in found["rooms"]], [1] * rooms)
                self.assertEqual([len(g["members"]) for g in found["whole"]], [acs] * (acs > 1))
                self.assertFalse([c for c in self.calls() if c[0].startswith("climate.")])

    def test_check_says_what_is_missing_and_where(self):
        home = homes.empty("en")
        home.config.update(version="2026.11.3", components=[], time_zone="UTC", country=None, latitude=0, longitude=0)
        self.show(home, before="FakeHA.backup = 'never'")
        self.until("tag => document.querySelector(tag).shadowRoot.querySelector(\"[data-row='backup']\").dataset.state === 'bad'", PAGE)
        states = self.js("""tag => Object.fromEntries([...document.querySelector(tag).shadowRoot.querySelectorAll('[data-state]')]
            .map((r) => [r.dataset.row, r.dataset.state]))""", PAGE)
        self.assertEqual(set(states.values()), {"bad", "ok"})
        self.assertEqual([k for k, v in states.items() if v == "ok"], ["loaded"])
        self.assertTrue(self.at("next").is_disabled())
        self.shot("setup-check-en")

    def test_a_check_that_can_not_be_made(self):
        self.show(homes.one_light("en"), "check", before="FakeHA.faults['backup/config/info'] = 'Unauthorized'")
        self.until("tag => document.querySelector(tag).shadowRoot.querySelector(\"[data-row='backup']\").dataset.state === 'unknown'", PAGE)
        self.assertTrue(self.at("next").is_enabled())

    def test_no_answer_from_the_integration(self):
        self.open(homes.one_light("en"))
        self.js(f"() => {{ FakeHA.faults['{SETUP}/get'] = 'broken'; FakeHA.mount('{PAGE}'); }}")
        self.seen("broken")
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("retry")
        self.page.locator(f"{PAGE} h2.step").wait_for()

    def test_new_and_missing_devices(self):
        self.show(homes.lights_only("en"), "devices", before="FakeHA.known.devices = ['study_lamp', 'gone_since']")
        self.assertEqual(self.page.locator(f"{PAGE} .badge").count(), 4)
        self.js("() => FakeHA.set({ 'light.spare': 'unavailable' })")
        self.assertIn("Not connected", self.row("spare").inner_text())
        self.tap("confirm")
        self.until("() => FakeHA.known.devices.length === 5")
        self.assertEqual(self.page.locator(f"{PAGE} .badge").count(), 0)

    def test_names_and_rooms(self):
        self.show(homes.lights_only("en"), "names")
        self.assertTrue(self.at("save").is_disabled())
        name = self.at("name-light.spare")
        name.press("End")
        name.press_sequentially(" kitchen")
        self.assertEqual(self.at("room-light.spare").input_value(), "new:Kitchen")   # suggested while typing
        self.js("() => FakeHA.set({ 'light.garden_wall': 'unavailable' })")          # the page is drawn again
        self.assertEqual((name.input_value(), name.evaluate("e => e.getRootNode().activeElement === e && e.selectionStart")), ("Spare kitchen", 13))
        self.at("room-light.garden_path").select_option("other")
        self.at("other-light.garden_path").press_sequentially("study")               # a room it has, typed again
        self.tap("save")
        self.until(f"() => FakeHA.world.areas.area_1 && {IDLE}")
        self.assertEqual({m["device_id"]: m for m in self.asked("device_registry/update")}, {
            "garden_path": {"device_id": "garden_path", "area_id": "study"},
            "spare": {"device_id": "spare", "name_by_user": "Spare kitchen", "area_id": "area_1"}})
        self.assertEqual(self.asked("area_registry/create"), [{"name": "Kitchen"}])
        self.assertEqual(self.asked("entity_registry/update"), [])
        self.assertTrue(self.at("save").is_disabled())

    def test_a_light_with_its_own_name(self):
        """The second light of a double device: its own name and room change, not its device's."""
        self.show(homes.big("en"), "names")
        self.at("name-light.shade_spot").fill("Reading")
        self.at("room-light.shade_spot").select_option("attic")
        self.tap("save")
        self.until(f"() => FakeHA.world.entities['light.shade_spot'].area_id === 'attic' && {IDLE}")
        self.assertIn({"entity_id": "light.shade_spot", "name": "Reading", "area_id": "attic"}, self.asked("entity_registry/update"))
        self.assertNotIn("shade", [m["device_id"] for m in self.asked("device_registry/update")])

    def test_one_that_fails_does_not_stop_the_others(self):
        self.show(homes.fresh("en", 2, 0), "names", before="FakeHA.faults['config/area_registry/create'] = 'no more rooms'")
        self.at("name-light.a0").fill("First")
        self.at("room-light.a0").select_option("")
        self.tap("save")
        self.until(f"() => FakeHA.world.devices.a0.name_by_user === 'First' && {IDLE}")
        self.assertIn("no more rooms", self.row("light.b1").inner_text())
        self.assertNotIn("no more rooms", self.row("light.a0").inner_text())
        self.assertIn("3", self.at("save").inner_text())

    def test_find_a_lamp_and_its_second_switch(self):
        self.show(homes.lights_only("en"), "names", before="FakeHA.also = ['light.garden_wall', 'light.wall_repeat']")
        self.tap("find-light.garden_path")
        self.at("linked-light.garden_wall").wait_for()
        self.assertEqual(self.page.locator("[data-id^='linked-']").count(), 1)   # not the one that is hidden already
        self.shot("setup-find-en")
        self.tap("linked-light.garden_wall")
        self.at("show-light.garden_wall").wait_for()
        self.tap("show-light.garden_wall")
        self.at("name-light.garden_wall").wait_for()
        self.assertEqual([m["hidden_by"] for m in self.asked("entity_registry/update")], ["user", None])
        self.assertEqual(self.calls(), [])

    def test_ac_checks(self):
        self.show(homes.fresh("en", 3, 3), "acs", before="FakeHA.known.unusable['climate.c2'] = 'no_off'")
        self.assertEqual(self.at("send-climate.c2").count(), 0)
        self.check_ac("climate.c0")
        self.assertEqual(self.calls(), [["switch.turn_on", {"entity_id": "switch.c0"}],
                                        ["switcher_home_trial.turn_on_with", {"entity_id": "switch.c0", "temperature": 22}],
                                        ["switch.turn_off", {"entity_id": "switch.c0"}]])
        self.tap("send-climate.c1", "resend-climate.c1", "no-climate.c1")   # didn't turn on: no temperature, but off all the same
        self.tap("send-climate.c1", "yes-climate.c1")
        self.at("again-climate.c1").wait_for()
        self.assertEqual(self.js("() => FakeHA.known.checked"), {"climate.c0": {"on": True, "temperature": True, "off": True},
                                                                 "climate.c1": {"on": False, "off": True}})
        self.go("groups")
        self.assertEqual(self.row("acs").count(), 0)   # only one works
        self.go("acs")
        self.tap("again-climate.c0")
        self.assertTrue(self.at("send-climate.c0").is_disabled())   # a minute of rest

    def test_ac_without_codes(self):
        """It has no entity, so without this the owner would look for it and not find it."""
        home = homes.fresh("en", 1, 0)
        home.device("old", "Switcher Breeze", name="Old AC")
        self.show(home, "devices", before="FakeHA.known.without_codes = ['old', 'not_told_yet']")
        self.assertIn("Old AC", self.row("old").inner_text())
        self.tap("confirm")
        self.until("() => FakeHA.known.devices.includes('old')")
        self.go("acs")
        self.assertIn("no codes for this AC's remote", self.row("old").inner_text())
        self.assertEqual(self.row("old").locator("button").count(), 0)

    def test_ac_that_is_not_ready_or_can_not_do_the_season(self):
        home = homes.fresh("en", 3, 3)
        home.states["switch.c0"]["attributes"]["on_mode"] = None
        home.states["switch.c1"]["state"] = "unavailable"
        self.show(home, "acs")
        self.assertFalse([n for n in (0, 1) if self.at(f"send-climate.c{n}").count() and self.at(f"send-climate.c{n}").is_enabled()])
        self.tap("season-heat")
        self.assertEqual(self.calls(), [["select.select_option", {"entity_id": "select.season", "option": "heat"}]])
        self.js("() => { FakeHA.faults.service = 'no answer from the AC'; }")
        self.tap("send-climate.c2")
        self.seen("no answer from the AC")
        self.assertEqual(self.at("yes-climate.c2").count(), 0)   # nothing was sent, so nothing to ask

    def test_groups(self):
        self.show(homes.lights_only("en"), "groups")
        self.assertEqual(self.page.locator("[data-id^='create-']").count(), 0)   # the garden has one, the study only one light
        self.js("() => FakeHA.put('devices', 'spare', { area_id: 'study' })")
        self.tap("skip-lights:study")
        self.tap("suggest-lights:study")
        self.at("group-lights:study").fill("Desk")
        self.js("() => { FakeHA.faults.form = 'broken'; }")
        self.tap("create-lights:study")
        self.seen("broken")
        self.assertEqual(self.js("() => Object.keys(FakeHA.flows)"), [])   # no form left open
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("create-lights:study")
        self.until("() => !document.querySelector('%s').shadowRoot.querySelector(\"[data-id^='create-']\")" % PAGE)
        groups = [[i["name"], i["area"]] for r in self.js("() => P.discover(FakeHA.hass)")["rooms"] for i in r["items"] if i["kind"] == "light_group"]
        self.assertIn(["Desk", "study"], groups)
        self.seen("Not finished yet: Devices")

    def test_last_step_says_what_is_left(self):
        self.show(homes.fresh("he", 2, 2), "groups")
        self.seen("עוד לא הושלם: מכשירים, חדרים, מזגנים")

    def test_opens_where_it_was_left(self):
        self.show(homes.one_light(), "names")
        self.js("tag => { document.querySelector(tag).remove(); FakeHA.mount(tag); }", PAGE)
        self.page.locator(f"{PAGE} [aria-current=step][data-id=step-names]").wait_for()

    def test_menu_on_a_phone(self):
        self.show(homes.one_light(), narrow=True)
        self.js("() => { window.menus = 0; document.addEventListener('hass-toggle-menu', () => { menus++; }); }")
        self.tap("menu")
        self.assertEqual(self.js("() => menus"), 1)

    def test_a_page_that_did_not_change_is_not_drawn_again(self):
        self.show(homes.fresh("he", 2, 2), "names")
        self.js("tag => { window.save = document.querySelector(tag).shadowRoot.querySelector(\"[data-id='save']\"); }", PAGE)
        self.js("() => FakeHA.set({ 'light.a0': 'on', 'switch.c0': 'on' })")
        self.assertTrue(self.js("() => window.save.isConnected"))


class Rooms(browser.PageTest):
    def test_suggestions(self):
        self.open(homes.empty())
        areas = [{"area_id": "living", "name": "Living Room"}, {"area_id": "own", "name": "החדר של פלוני"},
                 {"area_id": "kids", "name": "חדר ילדים"}, {"area_id": "study", "name": "חדר עבודה"}]
        for name, expected in {
            "מנורה בסלון": {"id": "living"},            # the same room in the other language
            "Study lamp": {"id": "study"},
            "מזגן החדר של פלוני": {"id": "own"},
            "מנורת חדר הילדים": {"id": "kids"},
            "נברשת מטבח": {"new": "מטבח"}, "Kitchen-Light 2": {"new": "Kitchen"},
            "ממ\"ד": {"new": "ממד"}, "שירותי אורחים": {"new": "שירותי אורחים"}, "Guest toilet": {"new": "Guest toilet"},
            "Bathroom": {"new": "Bathroom"},
            "מנורה": None, "Switcher Light 4A1B": None, "Hallmark": None, "": None,
        }.items():
            with self.subTest(name):
                self.assertEqual(self.js("([n, a]) => P.suggestRoom(n, a)", [name, areas]), expected)


if __name__ == "__main__":
    unittest.main()
