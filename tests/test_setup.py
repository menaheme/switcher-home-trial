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
                self.tap("next", "next")
                self.tap("none-needed")
                self.until("() => FakeHA.known.skipped.includes('timings')")
                self.tap("next")
                self.shot(f"setup-live-{language}-{rooms}")
                self.fits()
                self.tap("all-live")
                self.until("() => FakeHA.known.live.length > 0")
                self.tap("next")
                self.shot(f"setup-care-{language}-{rooms}")
                self.tap("phone-mobile_app_kitchen", "next")
                self.seen(home.t("ההגדרה הושלמה", "Setup is finished"))
                self.assertEqual(self.at("next").count(), 0)
                self.fits()
                self.shot(f"setup-end-{language}-{rooms}")
                self.assertEqual(self.done(), ["check", "devices", "names", "acs", "groups", "days", "timings", "live", "care", "remote"])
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
        self.until("() => FakeHA.world.states['light.shade_spot'].attributes.friendly_name === 'Switcher shade Reading'")   # as Home Assistant
        self.assertEqual(self.row("light.shade_spot").locator(".name").inner_text(), "Reading")

    def test_a_new_name_drops_the_devices(self):
        """A light of a double switch in its device's room gets that room as its own, or Home Assistant puts the device's name first."""
        home = homes.big("en")
        home.entities["light.shade_spot"]["area_id"] = None
        self.show(home, "names")
        self.assertEqual(self.row("light.shade_spot").locator(".name").inner_text(), "Switcher shade Spot")
        self.at("name-light.shade_spot").fill("Reading")
        self.tap("save")
        self.until(f"() => FakeHA.world.entities['light.shade_spot'].area_id === 'studio' && {IDLE}")
        self.assertEqual(self.asked("entity_registry/update"), [{"entity_id": "light.shade_spot", "name": "Reading", "area_id": "studio"}])
        self.assertEqual(self.row("light.shade_spot").locator(".name").inner_text(), "Reading")

    def test_what_each_thermometer_measures(self):
        home, _ = homes.measured("en")
        home.thermometer("probe", "ATC 12", device=True)
        home.thermometer("kitchen_clock", "Kitchen clock")
        home.thermometer("fridge_probe", "Old fridge", device=True)
        self.show(home, "names")
        self.at("measures-sensor.fridge_temperature").wait_for()
        chosen = self.js("""tag => Object.fromEntries([...document.querySelector(tag).shadowRoot.querySelectorAll("[data-id^='measures-']")]
            .map((s) => [s.dataset.id.slice(16).replace('_temperature', ''), s.value]))""", PAGE)
        self.assertEqual(chosen, {"attic_clock": "room", "cellar_clock": "room", "garden_clock": "room", "hall_clock": "room", "fridge": "fridge", "freezer": "freezer",
                                  "tank": "none", "probe": "none", "kitchen_clock": "room", "fridge_probe": "fridge"})     # suggested, by their names and rooms
        self.assertEqual(self.js("() => FakeHA.care.sensors"), {})                               # and nothing is saved by itself
        self.assertEqual(self.at("name-sensor.tank_temperature").count(), 0)                     # it isn't shown, so its name doesn't matter
        self.assertEqual(self.at("room-sensor.kitchen_clock_temperature").input_value(), "new:Kitchen")
        self.at("measures-sensor.probe_temperature").select_option("freezer")
        self.at("name-sensor.probe_temperature").fill("Big freezer")
        self.at("room-sensor.probe_temperature").select_option("new:Kitchen")
        self.shot("setup-thermometers-en")
        self.fits()
        self.tap("save")
        self.until(f"() => FakeHA.world.devices.probe.area_id === 'area_1' && FakeHA.world.entities['sensor.kitchen_clock_temperature'].area_id === 'area_1' && {IDLE}")
        self.assertEqual(self.asked("care/save"), [{"sensors": {**{f"sensor.{k}_temperature": v for k, v in chosen.items() if v != "none"}, "sensor.probe_temperature": "freezer"}}])
        self.assertIn({"device_id": "probe", "name_by_user": "Big freezer", "area_id": "area_1"}, self.asked("device_registry/update"))     # its only temperature
        self.assertEqual(self.row("sensor.probe_temperature").locator(".name").inner_text(), "Big freezer")
        self.assertTrue(self.at("save").is_disabled())
        self.assertEqual(self.calls(), [])
        self.at("measures-sensor.attic_clock_temperature").select_option("none")                 # after all
        self.tap("save")
        self.until("() => FakeHA.care.sensors['sensor.attic_clock_temperature'] === 'none'")

    def test_thermometers_that_can_not_be_saved(self):
        home, _ = homes.measured("he")
        self.show(home, "names", before="FakeHA.faults['switcher_home_trial/care/save'] = 'broken'")
        self.at("measures-sensor.fridge_temperature").select_option("freezer")
        self.assertIn("names", self.done())      # the devices are, and a thermometer is an extra
        self.shot("setup-thermometers-he")
        self.tap("save")
        self.seen("broken")
        self.assertEqual(self.at("measures-sensor.fridge_temperature").input_value(), "freezer")
        self.assertTrue(self.at("save").is_enabled())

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
        self.js("() => { FakeHA.faults.form = 'broken'; }")
        self.tap("create-lights:study")
        self.seen("broken")
        self.assertEqual(self.js("() => Object.keys(FakeHA.flows)"), [])   # no form left open
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("change-lights:study")
        self.at("group-name").fill("Desk")
        self.tap("group-save")
        self.saved()
        self.until("() => !document.querySelector('%s').shadowRoot.querySelector(\"[data-id^='create-']\")" % PAGE)
        groups = [[i["name"], i["area"]] for r in self.js("() => P.discover(FakeHA.hass)")["rooms"] for i in r["items"] if i["kind"] == "light_group"]
        self.assertIn(["Desk", "study"], groups)
        self.go("remote")
        self.seen("Not finished yet: Devices, Timings, Go live, Alerts")

    def group(self, name):
        """[its ID, its room, its members], as the pages find it."""
        return self.js("""name => { const home = P.discover(FakeHA.hass);
            return [...home.whole, ...home.rooms.flatMap((r) => r.items)].filter((i) => i.members && i.name === name)
                .map((i) => [i.id, i.area || null, i.members])[0] || null; }""", name)

    def saved(self):
        self.at("group-save").wait_for(state="detached")

    def test_a_group_of_ones_own(self):
        self.show(homes.lights_only("en"), "groups")
        self.tap("new-group")
        self.assertEqual(self.at("group-kind").count(), 0)   # there are no ACs
        self.assertTrue(self.at("group-save").is_disabled())
        self.at("group-name").press_sequentially("Evening")
        self.assertTrue(self.at("group-save").is_disabled())   # nothing is in it
        self.tap("in-light.study_lamp", "in-light.garden_wall", "in-light.spare", "in-light.spare")
        self.assertEqual(self.at("group-name").input_value(), "Evening")
        self.shot("setup-new-group-en")
        self.fits()
        self.tap("group-save")
        self.saved()
        made, room, members = self.group("Evening")
        self.assertEqual((room, members), (None, ["light.study_lamp", "light.garden_wall"]))
        self.assertEqual(self.js("tag => document.querySelector(tag).shadowRoot.activeElement.dataset.id", PAGE), "new-group")

        self.tap(f"edit-{made}")
        self.at("group-name").fill("Night")
        self.at("group-room").select_option("study")
        self.tap("in-light.garden_wall", "in-light.spare", "group-save")
        self.saved()
        self.assertEqual(self.group("Night"), [made, "study", ["light.study_lamp", "light.spare"]])   # the same entity, so its schedules stay
        self.assertEqual(self.at("fit").count(), 0)   # it was chosen like this

        self.tap(f"edit-{made}", "in-light.spare", "group-cancel")
        self.assertEqual(self.group("Night")[2], ["light.study_lamp", "light.spare"])

    def test_a_group_that_is_not_saved_stays_open(self):
        self.show(homes.lights_only("en"), "groups", before="FakeHA.faults.form = 'broken'")
        self.tap("new-group")
        self.at("group-name").fill("Evening")
        self.tap("in-light.spare", "group-save")
        self.seen("broken")
        self.assertEqual((self.at("group-name").input_value(), self.at("in-light.spare").is_checked()), ("Evening", True))
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("group-save")
        self.saved()
        self.assertEqual(self.group("Evening")[2], ["light.spare"])

    def test_editing_keeps_what_the_page_does_not_show(self):
        """A hidden second switch stays in the group and stays hidden, and so does another brand's light."""
        home = homes.lights_only("en")
        home.states["light.garden_all"]["attributes"]["entity_id"] += ["light.wall_repeat", "light.not_a_switcher"]
        self.show(home, "groups")
        self.tap("edit-light.garden_all")
        self.assertIn("Another brand", self.row("in-others").inner_text())
        self.tap("in-light.garden_path", "group-save")
        self.saved()
        self.until("() => FakeHA.world.entities['light.wall_repeat'].hidden")
        self.assertEqual(self.group("All garden")[2], ["light.garden_wall", "light.wall_repeat", "light.not_a_switcher"])
        self.assertEqual([(f["hide_members"], f["all"]) for f in self.js("() => FakeHA.forms")], [(False, True)])   # as they were

    def test_ac_groups(self):
        self.show(homes.big("en"), "groups", before="FakeHA.known.checked['climate.attic_ac'] = { on: false }")
        self.tap("new-group", "in-light.attic_lamp")
        self.at("group-kind").select_option("ac")
        self.assertEqual(self.at("in-light.attic_lamp").count(), 0)
        self.assertEqual([self.at(f"in-climate.{a}_ac").count() for a in ("attic", "cellar", "studio", "study")], [0, 1, 1, 0])   # failed its check, and not set up
        self.at("group-name").fill("Two ACs")
        self.tap("in-climate.cellar_ac", "in-climate.studio_ac", "group-save")
        self.saved()
        self.assertEqual(self.group("Two ACs")[1:], [None, ["climate.cellar_ac", "climate.studio_ac"]])

        self.tap("edit-switch.upper_acs")
        self.assertTrue(self.at("in-climate.attic_ac").is_checked())   # it was in the group already
        self.at("group-name").fill("Top")
        self.tap("in-climate.attic_ac", "group-save")
        self.saved()
        self.assertEqual(self.group("Top"), ["switch.upper_acs", None, ["climate.cellar_ac", "climate.garden_ac"]])
        self.assertEqual(self.calls(), [])

    def test_remove_a_group(self):
        self.show(homes.big("en"), "groups", before="""FakeHA.schedules = [{ schedule_id: '1', listed: true, entity_id: 'switch.schedule_1',
            timeslots: [{ start: '20:00:00', actions: [{ service: 'light.turn_on', entity_id: 'light.all_lamps' }] }] }]""")
        for group, name, warned in (("light.all_lamps", "All lamps", 1), ("switch.lower_acs", "Lower ACs", 0)):
            with self.subTest(group):
                self.tap(f"edit-{group}", "group-remove", "remove-no", "group-remove")
                self.at("remove-yes").wait_for()
                self.assertEqual(self.row("form").inner_text().count("1 schedule switches this group"), warned)
                self.assertIsNotNone(self.group(name))
                self.tap("remove-yes")
                self.at("new-group").wait_for()
                self.assertIsNone(self.group(name))
        self.assertIsNotNone(self.group("Upper ACs"))

    def test_groups_follow_a_light_to_another_room(self):
        home = homes.lights_only("he")
        home.light("study_wall", "קיר", "study")
        home.group("light.study_all", "group", "אורות העבודה", ["light.study_lamp", "light.study_wall"], area="study")
        self.show(home, "names")
        self.assertEqual(self.at("to-groups").count(), 0)
        self.at("room-light.garden_path").select_option("study")
        self.tap("save", "to-groups")
        self.assertIn("להוציא: שביל", self.row("fit:light.garden_all").inner_text())
        self.assertIn("להוסיף: שביל", self.row("fit:light.study_all").inner_text())
        self.assertNotIn("groups", self.done())
        self.assertEqual(self.group("כל הגינה")[2], ["light.garden_path", "light.garden_wall"])   # nothing changes until it's confirmed
        self.shot("setup-moved-he")
        self.fits()
        self.tap("fit")
        self.at("fit").wait_for(state="detached")
        self.assertEqual((self.group("כל הגינה")[2], self.group("אורות העבודה")[2]),
                         (["light.garden_wall"], ["light.study_lamp", "light.study_wall", "light.garden_path"]))
        self.assertIn("groups", self.done())

    def test_a_group_can_stay_different_from_its_room(self):
        self.show(homes.lights_only("en"), "groups", before="FakeHA.put('devices', 'spare', { area_id: 'garden' })")
        self.tap("skip-fit:light.garden_all")
        self.at("fit").wait_for(state="detached")
        self.assertEqual(self.js("() => FakeHA.known.skipped"), ["fit:light.garden_all"])
        self.assertEqual(len(self.group("All garden")[2]), 2)

    def test_last_step_says_what_is_left(self):
        self.show(homes.fresh("he", 2, 2), "remote")
        self.seen("עוד לא הושלם: מכשירים, חדרים, מזגנים, קבוצות, תזמונים, מעבר, התראות")
        self.assertIn("guide.he.md", self.at("guide").get_attribute("href"))

    SCHEDULE = """FakeHA.seed([['1', 'Evening', 'light.garden_all', true], ['2', 'Study', 'light.study_lamp', false]].map(([schedule_id, name, entity_id, enabled]) => (
        { schedule_id, name, enabled, entity_id: `switch.schedule_${schedule_id}`, timeslots: [{ start: '20:00:00', actions: [{ service: 'light.turn_on', entity_id }] }] })));"""

    def test_timings(self):
        self.show(homes.lights_only("en"), "timings", before=self.SCHEDULE)
        self.assertIn("20:00 on", self.row("s-1").inner_text())
        self.assertEqual(self.page.locator("[data-row^='s-']").count(), 2)      # each once, and no list of devices
        self.assertEqual([self.at(i).count() for i in ("none-needed", "today", "tab-calendar")], [0, 0, 0])
        self.assertIn("timings", self.done())
        self.fits()
        self.shot("setup-timings-en")

    def test_a_timing_is_added_in_the_setup(self):
        self.show(homes.lights_only("he"), "timings")
        self.at("none-needed").wait_for()
        self.assertNotIn("timings", self.done())
        for step in ("add", "pick-light.garden_all", "act-on"):
            self.tap(step)
        self.at("time-0").fill("20:00")
        self.at("name").fill("ער")
        self.at("name").focus()
        self.js("() => { FakeHA.faults['backup/config/info'] = 'x'; document.querySelector('switcher-home-trial-setup').askAll(); }")
        self.go("live")
        self.go("timings")                                                       # what the setup page redraws, and another step, leave the form as it is
        self.assertEqual((self.at("time-0").input_value(), self.at("name").input_value()), ("20:00", "ער"))
        self.shot("setup-timings-add-he")
        self.fits()
        self.at("name").focus()
        self.page.keyboard.press("End")
        self.page.keyboard.type("ב")
        self.js("() => { const page = document.querySelector('switcher-home-trial-setup'); page.shown = ''; page.draw(); }")
        self.page.keyboard.type("!")
        self.assertEqual(self.at("name").input_value(), "ערב!")
        self.tap("save")
        self.page.locator("[data-row^='s-']").wait_for()
        self.until("() => FakeHA.schedules.length === 1")
        self.at("none-needed").wait_for(state="detached")                        # the setup page knows at once
        self.assertIn("timings", self.done())
        self.shot("setup-timings-he")

    def test_timings_that_can_not_be_read(self):
        self.show(homes.lights_only("en"), "timings", before=f"{self.SCHEDULE} FakeHA.faults.scheduler = 'Not now'")
        self.seen("Not now")
        self.assertEqual(self.at("none-needed").count(), 0)
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("again")
        self.row("s-1").wait_for()
        self.assertIn("timings", self.done())

    def test_no_timings_needed(self):
        self.show(homes.one_light("en"), "timings")
        self.assertNotIn("timings", self.done())
        self.tap("none-needed")
        self.seen("You chose that no timings are needed")
        self.assertIn("timings", self.done())
        self.tap("none-needed")   # after all
        self.until("() => !FakeHA.known.skipped.length")

    def test_timings_without_a_scheduler(self):
        home = homes.one_light("en")
        home.config["components"] = []
        self.show(home, "timings")
        self.tap("to-check")
        self.assertEqual(self.at("step-check").get_attribute("aria-current"), "step")

    def test_moving_over_from_the_app(self):
        self.show(homes.lights_only("en"), "live", before=self.SCHEDULE)
        self.assertIn("1 timing, 1 off", self.row("study_lamp").inner_text())
        self.assertIn("No timing", self.row("spare").inner_text())
        self.tap("live-spare", "live-study_lamp", "live-garden_path", "live-spare")   # without waiting in between
        self.until("() => FakeHA.known.live.join() === 'study_lamp,garden_path'")
        self.assertEqual([self.at(f"live-{i}").is_checked() for i in ("spare", "study_lamp", "garden_path")], [False, True, True])
        self.js(f"() => {{ FakeHA.faults['{SETUP}/save'] = 'broken'; }}")
        self.tap("live-spare")
        self.seen("broken")
        self.assertFalse(self.at("live-spare").is_checked())   # it wasn't saved
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("all-live")
        self.until("() => FakeHA.known.live.length === 5")
        self.assertEqual(self.at("all-live").count(), 0)
        self.assertEqual(self.calls(), [])

    def test_what_can_not_be_controlled_stays_in_the_app(self):
        home = homes.fresh("en", 2, 2)
        home.device("old", "Switcher Breeze", name="Old AC")
        self.show(home, "live", before="FakeHA.known.without_codes = ['old']; FakeHA.known.unusable['climate.c1'] = 'no_off'")
        self.assertEqual([self.at(f"live-{i}").count() for i in ("old", "c1", "c0")], [0, 0, 1])
        self.seen("These stay in the app")

    # --- looking after the home ---

    def care(self, home, code="", **props):
        self.show(home, "care", before=f"const {{ guard, updates, phones, alerts }} = FakeHA.care; {code}", **props)

    def test_what_home_assistants_assistant_does_not_get(self):
        for language, says in (("en", "directly, without the boiler's timer"), ("he", "בלי הטיימר של הדוד")):
            with self.subTest(language):
                home = homes.big(language)
                self.care(home)
                self.assertIn(says, self.row("voice-hide").inner_text())
                self.shot(f"setup-voice-{language}")
                self.fits()
                self.assertEqual(self.asked("expose_entity"), [])       # only after someone confirms
                self.tap("voice-hide")
                self.page.locator("[data-row='voice-hide'] .good").wait_for()
                (hidden,) = self.asked("expose_entity")
                self.assertEqual((hidden["assistants"], hidden["should_expose"]), (["conversation"], False))
                kinds = {i.split(".")[0] for i in hidden["entity_ids"]}
                self.assertEqual(kinds, {"climate", "switch"})
                self.assertFalse([i for i in hidden["entity_ids"] if home.entities[i]["platform"] == homes.PRODUCT])

    def test_the_first_page(self):
        for language, says in (("en", "Home Assistant opens with \"Home\""), ("he", "נפתח בדף \"הבית\"")):
            with self.subTest(language):
                self.care(homes.lights_only(language), "FakeHA.system = { core: { default_panel: 'map', onboarded_version: '2026.12.4' } };")
                self.assertEqual(self.asked("set_system_data"), [])
                self.shot(f"setup-first-{language}")
                self.fits()
                self.tap("first")
                self.page.locator("[data-row='first'] .good").wait_for()
                self.assertIn(says, self.row("first").inner_text())
                self.assertEqual(self.js("() => FakeHA.system.core"), {"default_panel": "switcher-home", "onboarded_version": "2026.12.4"})
                self.tap("first")
                self.until("() => !FakeHA.system.core.default_panel")
                self.assertEqual(self.js("() => FakeHA.system.core"), {"onboarded_version": "2026.12.4"})       # what else is kept there stays

    def test_a_first_page_that_is_refused(self):
        self.care(homes.lights_only("en"), "FakeHA.faults['frontend/set_system_data'] = 'Not now';")
        self.tap("first")
        self.seen("Not now")
        self.assertEqual(self.page.locator("[data-row='first'] .good").count(), 0)

    def test_who_is_told(self):
        self.care(homes.lights_only("en"), "phones.there.push({ service: 'mobile_app_hall', name: 'Hall phone' }); phones.chosen = ['mobile_app_old_one']; FakeHA.notSent = ['mobile_app_hall'];")
        self.assertNotIn("care", self.done())          # the only one chosen is no longer there
        self.assertIn("no longer connected", self.row("mobile_app_old_one").inner_text())
        self.tap("phone-mobile_app_kitchen", "phone-mobile_app_hall", "phone-mobile_app_old_one")
        self.until("() => FakeHA.care.phones.chosen.join() === 'mobile_app_kitchen,mobile_app_hall'")
        self.assertIn("care", self.done())
        self.tap("test-phones")
        self.seen("Not sent to: Hall phone")
        self.tap("phone-mobile_app_hall", "test-phones")
        self.seen("Sent. Check that it arrived.")
        self.assertEqual(self.asked("care/test"), [{"phones": ["mobile_app_kitchen", "mobile_app_hall"]}, {"phones": ["mobile_app_kitchen"]}])

    def test_no_alerts_needed(self):
        self.care(homes.lights_only("he"), "phones.there = [];")
        self.seen("עוד אין טלפונים")
        self.tap("no-alerts")
        self.until("() => FakeHA.known.skipped.includes('care')")
        self.seen("בחרתם בלי התראות בטלפון")
        self.assertIn("care", self.done())
        self.tap("no-alerts")
        self.until("() => !FakeHA.known.skipped.includes('care')")

    def test_what_the_guard_does_and_found(self):
        for language, says in (("en", ["Next time: from Fri, Mar 12, 17:29 to Sat, Mar 13, 18:07", "It keeps: Lamp", "two timings ask for opposite things: Morning, Evening",
                                       "was on instead of off", "corrected 2 times"]),
                               ("he", ["בפעם הבאה", "שומר על: ", "שני תזמונים מבקשים דברים הפוכים: Morning, Evening", "היה דולק במקום כבוי", "תוקן 2 פעמים"])):
            with self.subTest(language):
                home = homes.lights_only(language)
                self.care(home, """Object.assign(guard, { start: "2027-03-12T15:29:00+00:00", end: "2027-03-13T16:07:00+00:00", kept: ["light.study_lamp"],
                    warnings: [{ code: "conflict", entity_id: "light.study_lamp", schedules: ["Morning", "Evening"], at: "2027-03-13T05:00:00+00:00" },
                               { code: "not_understood", entity_id: "light.spare", schedules: ["Odd one"] }],
                    found: [{ entity_id: "light.study_lamp", want: "on", schedule: "Morning", from: "2027-03-05T20:00:00+00:00", to: null, fixed: 0, failed: 0, gave_up: 0 },
                            { entity_id: "light.study_lamp", want: "off", schedule: "Evening", from: "2027-03-05T21:00:00+00:00", to: "2027-03-05T21:02:00+00:00", fixed: 2, failed: 0, gave_up: 0 }] });""")
                for text in says:
                    self.seen(text)
                newest = self.row("found-0").inner_text()
                self.assertIn(says[-1], newest)
                self.assertRegex(newest, r"23:00\s?[–-]\s?23:02")
                self.fits()
                self.shot(f"setup-care-guard-{language}")
                self.at("guard").select_option("keep")
                self.until("() => FakeHA.care.guard.choice === 'keep'")
                self.at("guard").select_option("off")
                self.row("guard-next").wait_for(state="detached")
                self.assertEqual(self.asked("care/save"), [{"guard": "keep"}, {"guard": "off"}])

    def test_updates(self):
        for language, says in (("en", ["Not before Wed, Mar 10, 10:00", "A big change: only you install it", "It waits until Shabbat", "no backup was made", "Installed and checked"]),
                               ("he", ["לא לפני", "שינוי גדול, רק אתם מתקינים", "ההתקנה מחכה שהשבת", "לא נוצר גיבוי", "הותקן ונבדק"])):
            with self.subTest(language):
                self.care(homes.lights_only(language), """Object.assign(updates, { choice: "install", why: "holy_day",
                    waiting: [{ kind: "core", from: "2027.2.1", to: "2027.2.3", at: "2027-03-10T08:00:00+00:00", by_itself: true }, { kind: "component", from: "3.3.9", to: "4.0.0", at: "2027-03-01T08:00:00+00:00", by_itself: false },
                              { kind: "card", from: "4.0.1", to: "4.0.2", at: "2027-03-01T08:00:00+00:00", by_itself: true }],
                    log: [{ kind: "os", from: "17.1", to: "17.2", at: "2027-02-20T01:10:00+00:00", problems: [] }, { kind: "core", from: "2027.2.0", to: "2027.2.1", at: "2027-02-22T01:10:00+00:00", problems: ["backup"] }] });""")
                text = self.js("tag => document.querySelector(tag).shadowRoot.querySelector('.page').innerText", PAGE)
                for part in says:
                    self.assertIn(part.lower(), text.lower())
                self.assertEqual(self.page.locator(f"{PAGE} a[href='/config/updates']").count(), 1)
                self.fits()
                self.shot(f"setup-care-updates-{language}")
                self.at("updates").select_option("off")
                self.row("update-core").wait_for(state="detached")

    def test_alerts_are_shown_here_too(self):
        self.care(homes.lights_only("en"), "alerts.open = [{ title: 'A device is not connected', text: 'Hall lamp\\nsince 08:10', at: '2027-03-06T06:10:00+00:00' }]; alerts.told = [{ title: 'Older', text: 'x', at: '2027-03-01T06:10:00+00:00' }, { title: 'Newer', text: 'y', at: '2027-03-02T06:10:00+00:00' }];")
        self.assertIn("since 08:10", self.row("alert-0").inner_text())
        self.assertIn("Newer", self.row("told-0").inner_text())

    def test_a_choice_that_is_not_saved_goes_back(self):
        self.care(homes.lights_only("en"), "FakeHA.faults['switcher_home_trial/care/save'] = 'disk is full';")
        self.at("guard").select_option("keep")
        self.seen("disk is full")
        self.assertEqual(self.at("guard").input_value(), "watch")
        self.tap("phone-mobile_app_kitchen")
        self.until("tag => !document.querySelector(tag).shadowRoot.querySelector(\"[data-id='phone-mobile_app_kitchen']\").checked", PAGE)
        self.assertNotIn("care", self.done())

    def test_care_that_can_not_be_read(self):
        self.show(homes.lights_only("en"), "care", before="FakeHA.faults['switcher_home_trial/care/get'] = \"The integration isn't running\"")
        self.seen("The integration isn't running")
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("retry-care")
        self.row("guard").wait_for()

    # --- reaching the home from outside ---

    APP = """{ supported: true, app: 'started', sharing: 'disabled', status: 'NeedsLogin', link: 'https://login.tailscale.com/a/abc', account: null, address: null,
        key_expires: null, key_expired: false, proxy: false, works: false, doing: null, error: null, why_not: null, used: null, url: null, local_only: [], two_step: true, qr: null }"""
    SIGNED_IN = "status: 'Running', link: null, account: 'dana@example.com', address: 'https://home.example.ts.net', key_expires: '2027-08-20T10:00:00+00:00'"
    WORKS = SIGNED_IN + ", sharing: 'serve', proxy: true, works: true, url: 'https://home.example.ts.net', key_expires: null, qr: ['10101', '01110', '11011', '01010', '10001']"

    def remote(self, home, more="", **props):
        self.show(home, "remote", before=f"FakeHA.remote = {{ ...{self.APP}, {more} }};", **props)

    def state(self, **more):
        self.js("more => Object.assign(FakeHA.remote, more)", more)

    def parts(self):
        return [self.row(f"remote-{part}").get_attribute("data-state") for part in ("install", "sign-in", "connect")]

    def test_reaching_the_home_from_outside(self):
        for language, works in (("en", "The home is connected to Tailscale"), ("he", "הבית מחובר ל-Tailscale")):
            with self.subTest(language):
                self.show(homes.lights_only(language), "remote", before=f"FakeHA.remote = {{ ...{self.APP}, app: null }};")
                self.assertEqual(self.parts(), ["now", "later", "later"])
                self.assertNotIn("remote", self.done())
                self.shot(f"setup-remote-install-{language}")
                self.fits()
                self.tap("install-remote")
                self.row("remote-install").locator("[aria-busy='true']").wait_for()
                self.state(app="started", doing=None)
                self.at("sign-in").wait_for()                       # found by itself
                self.assertEqual([self.at("sign-in").get_attribute(a) for a in ("href", "target", "rel")], ["https://login.tailscale.com/a/abc", "_blank", "noreferrer"])
                self.shot(f"setup-remote-sign-in-{language}")
                self.js(f"() => Object.assign(FakeHA.remote, {{ {self.SIGNED_IN} }})")
                self.at("connect-remote").wait_for()
                self.assertEqual(self.parts(), ["done", "done", "now"])
                self.shot(f"setup-remote-connect-{language}")
                self.fits()
                self.tap("connect-remote")
                self.row("remote-connect").locator("[aria-busy='true']").wait_for()
                self.js("() => { FakeHA.faults['switcher_home_trial/remote/get'] = 'Connection lost'; }")   # Home Assistant restarts
                self.page.wait_for_timeout(3500)
                self.assertEqual(self.page.locator(PAGE).get_by_text("Connection lost").count(), 0)
                self.js(f"() => {{ FakeHA.faults = {{}}; Object.assign(FakeHA.remote, {{ {self.WORKS}, doing: null }}); }}")
                self.seen(works)
                self.assertIn("remote", self.done())
                self.assertIn("dana@example.com", self.row("remote-phone").inner_text())
                self.assertGreater(self.row("remote-phone").locator("img").evaluate("i => i.naturalWidth"), 0)
                self.shot(f"setup-remote-works-{language}")
                self.fits()
                self.assertEqual(self.asked("remote/do"), [{"action": "install"}, {"action": "connect"}])

    def test_remote_when_it_can_not_be_done_here(self):
        self.show(homes.lights_only("en"), "remote")
        self.seen("installed with its own operating system")
        self.assertIn("remote", self.done())

    def test_no_access_from_outside_needed(self):
        self.remote(homes.lights_only("he"), "app: null")
        self.tap("no-remote")
        self.seen("בחרתם בלי גישה מבחוץ")
        self.assertIn("remote", self.done())
        self.tap("no-remote")
        self.at("install-remote").wait_for()
        self.assertNotIn("remote", self.done())

    def test_connecting_waits_when_a_restart_would_disturb(self):
        self.remote(homes.lights_only("en"), self.SIGNED_IN + ", why_not: 'schedule'")
        self.assertTrue(self.at("connect-remote").is_disabled())
        self.seen("A timing is due within a quarter of an hour")
        self.state(proxy=True)          # then nothing restarts
        self.go("care")
        self.go("remote")
        self.seen("doesn't have to restart")
        self.assertFalse(self.at("connect-remote").is_disabled())

    def test_what_went_wrong_with_remote(self):
        for more, says in (("error: { code: 'https', said: null }", "HTTPS Certificates aren't on"), ("error: { code: 'connect', said: 'no room' }", "Connecting didn't work. no room"),
                           ("error: { code: 'busy', said: null }", "busy with a backup"), ("sharing: 'funnel'", "open to the whole internet")):
            with self.subTest(more):
                self.remote(homes.lights_only("en"), f"{self.SIGNED_IN}, {more}")
                self.assertIn(says, self.page.locator(f"{PAGE} [role='alert']").first.inner_text())
                self.assertEqual(self.at("connect-remote").count(), 1)

    def test_what_is_good_to_do_for_remote(self):
        self.remote(homes.lights_only("en"), self.WORKS + ", key_expires: '2027-03-20T10:00:00+00:00', url: 'https://old.example.com', local_only: [{ id: 'u2', name: 'Noa' }], two_step: false, used: '2027-03-06T06:10:00+00:00'")
        self.seen("Someone got in through Tailscale")
        self.assertIn("https://old.example.com", self.row("remote-url").inner_text())
        self.assertIn("The connection ends on", self.row("remote-key").inner_text())
        self.assertEqual(self.row("two-step").count(), 1)
        self.shot("setup-remote-to-do-en")
        self.fits()
        self.assertEqual(self.asked("auth/update"), [])   # only when it is asked for
        self.tap("allow-u2")
        self.row("local-u2").wait_for(state="detached")
        self.assertEqual(self.asked("auth/update"), [{"user_id": "u2", "local_only": False}])
        self.tap("use-address")
        self.assertEqual(self.asked("remote/do"), [{"action": "address"}])

    def test_turning_remote_off_asks_first(self):
        self.remote(homes.lights_only("en"), self.WORKS)
        self.tap("leave-remote", "stay", "leave-remote")
        self.assertEqual(self.asked("remote/do"), [])
        self.tap("leave-now")
        self.seen("Turning off")
        self.state(doing=None, works=False, app="stopped", sharing="disabled", status=None)
        self.at("install-remote").wait_for()
        self.assertEqual(self.asked("remote/do"), [{"action": "stop"}])

    def test_remote_that_can_not_be_read(self):
        self.show(homes.lights_only("en"), "remote", before="FakeHA.faults['switcher_home_trial/remote/get'] = 'The Supervisor is busy'")
        self.seen("The Supervisor is busy")
        self.js("() => { FakeHA.faults = {}; }")
        self.tap("retry-remote")
        self.seen("installed with its own operating system")

    def test_days(self):
        self.show(homes.one_light("en"), "days")
        self.seen("Passover")
        text = lambda row: self.row(row).inner_text().split("\n")   # noqa: E731
        self.assertEqual([text(r)[-1] for r in ("today", "tomorrow", "holiday-0")], ["Shabbat", "Regular day", "Thu, April 22, 2027"])
        self.assertRegex(text("holiday-1")[-1], "Oct.* 2.*Oct.* 3, 2027")   # the day it ends on isn't in it
        self.shot("setup-days-en")
        choice = self.at("choose-day")
        self.assertEqual(choice.input_value(), "auto")
        choice.select_option("holiday_eve")
        self.assertEqual(self.calls(), [["select.select_option", {"entity_id": "select.today", "option": "holiday_eve"}]])
        before = len(self.asked("Z"))
        self.js("() => FakeHA.set({ 'select.today': 'holiday_eve', 'sensor.day_type': 'holiday_eve' })")
        self.assertEqual((text("today")[-1], choice.input_value()), ("Holiday eve", "holiday_eve"))
        self.assertEqual(len(self.asked("Z")), before + 1)   # another day: the year is asked for again
        self.js("() => { FakeHA.faults.service = 'broken'; }")
        choice.select_option("auto")
        self.seen("broken")
        self.assertEqual(choice.input_value(), "holiday_eve")   # as it still is

    def test_holidays_that_can_not_be_read(self):
        self.show(homes.one_light("he"), "days", before="FakeHA.faults.calendar = 'broken'")
        self.seen("broken")
        self.js("() => { FakeHA.faults = {}; FakeHA.holidays = []; }")
        self.tap("retry-holidays")
        self.seen("אין חגים ביומן")
        self.assertEqual(self.at("retry-holidays").count(), 0)

    def test_no_days_yet(self):
        home = homes.one_light("en")
        for gone in ("sensor.day_type", "select.today", "calendar.holidays"):
            del home.states[gone]
        self.show(home, "days")
        self.seen("Not ready yet")
        self.assertNotIn("days", self.done())
        self.assertEqual(self.at("choose-day").count(), 0)

    def test_opens_where_it_was_left(self):
        self.show(homes.one_light(), "names")
        self.js("tag => { document.querySelector(tag).remove(); FakeHA.mount(tag); }", PAGE)
        self.page.locator(f"{PAGE} [aria-current=step][data-id=step-names]").wait_for()

    def test_a_page_that_was_open_during_an_update(self):
        self.show(homes.one_light("en"), "names")
        self.assertEqual(self.at("refresh").count(), 0)
        self.js("""() => { FakeHA.version = '9.9.9'; FakeHA.world = { ...FakeHA.world, connected: false }; FakeHA.build();
            FakeHA.world = { ...FakeHA.world, connected: true, states: { ...FakeHA.world.states } }; FakeHA.build(); }""")
        self.seen("The integration was updated")
        self.assertTrue(self.at("name-light.study_lamp").is_visible())   # what was typed can still be saved
        self.js("async () => { await import('../custom_components/switcher_home_trial/www/setup.js?new'); await import('../custom_components/switcher_home_trial/www/home-cards.js?new'); }")
        with self.page.expect_navigation():
            self.tap("refresh")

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
