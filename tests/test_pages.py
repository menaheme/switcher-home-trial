"""The home page on made-up homes (homes.py), and the same devices as a card."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser  # noqa: E402
import homes  # noqa: E402

SECONDS = 1000
CARD = "switcher-home-trial-devices"


class Pages(browser.PageTest):
    def show(self, home, tag=CARD):
        self.open(home)
        self.js("tag => FakeHA.mount(tag)", tag)

    def seen(self):
        """{section title: [row ids]}"""
        return self.js("""tag => Object.fromEntries([...document.querySelector(tag).shadowRoot.querySelectorAll('section')]
            .map((s) => [s.querySelector('h3').textContent, [...s.querySelectorAll('.item')].map((r) => r.dataset.item)]))""", CARD)

    def row(self, entity_id):
        """Its switch"""
        return self.page.locator(f"[data-id='{entity_id}']")

    def state(self, entity_id):
        return self.page.locator(f"[data-item='{entity_id}'] .state").inner_text()

    def set(self, **states):
        """set(light__study_lamp="on")"""
        self.js("s => FakeHA.set(s)", {k.replace("__", "."): v for k, v in states.items()})

    def calls(self):
        return self.js("() => FakeHA.calls")

    def test_empty_home(self):
        for language, text in (("he", "לא נמצאו מכשירי Switcher"), ("en", "No Switcher devices found")):
            with self.subTest(language):
                self.show(homes.empty(language))
                self.assertEqual(self.page.locator(f"{CARD} p").inner_text(), text)

    def test_one_light(self):
        self.show(homes.one_light("en"))
        self.assertEqual(self.seen(), {"Study": ["light.study_lamp"]})   # no empty sections, no groups

    def test_lights_only(self):
        for language, garden, study, no_room in (("he", "גינה", "חדר עבודה", "ללא חדר"), ("en", "Garden", "Study", "No room")):
            with self.subTest(language):
                self.show(homes.lights_only(language))
                seen = self.seen()
                self.assertEqual({k: sorted(v) for k, v in seen.items()}, {
                    study: ["light.study_lamp"], garden: ["light.garden_all", "light.garden_path", "light.garden_wall"], no_room: ["light.spare"]})
                self.assertEqual(seen[garden][0], "light.garden_all")   # the group first
                self.assertEqual(list(seen), [study, garden, no_room])
                self.shot(f"lights-{language}")

    def test_big_home(self):
        for language in ("he", "en"):
            with self.subTest(language):
                home = homes.big(language)
                self.show(home)
                seen = self.seen()
                name = {area: home.t(he, en) for area, he, en in homes.ROOMS}
                self.assertEqual(len(seen), 11)   # 10 rooms and "whole home"
                self.assertEqual(sorted(seen[home.t("כל הבית", "Whole home")]), ["light.all_lamps", "switch.lower_acs", "switch.upper_acs"])
                self.assertEqual(seen[name["cellar"]], ["light.cellar_lamp", "climate.cellar_ac", "switch.heater"])
                self.assertEqual(seen[name["laundry"]], ["light.laundry_lamp", "climate.laundry_ac", "switch.iron"])
                self.assertEqual(seen[name["studio"]], ["light.studio_lamp", "climate.studio_ac", "cover.shade"])
                self.assertIn("light.shade_spot", seen[name["library"]])
                shown = [i for ids in seen.values() for i in ids]
                self.assertEqual(len(shown), len(set(shown)))
                self.assertEqual(sum(i.startswith("climate.") for i in shown), 8)
                self.assertFalse([i for i in shown if "child_lock" in i or i.startswith("sensor.")])
                kinds = self.js("() => Object.fromEntries(P.discover(FakeHA.hass).rooms.flatMap((r) => r.items).map((i) => [i.id, i.kind]))")
                self.assertEqual((kinds["switch.heater"], kinds["switch.iron"]), ("boiler", "plug"))
                width, screen = self.js("() => [document.documentElement.scrollWidth, innerWidth]")
                self.assertLessEqual(width, screen)
                self.assertEqual(self.js("tag => getComputedStyle(document.querySelector(tag)).direction", CARD),
                                 "rtl" if language == "he" else "ltr")
                self.shot(f"big-{language}")

    def test_a_tap_never_uses_climate(self):
        self.show(homes.big("en"))
        self.assertEqual(self.state("climate.cellar_ac"), "On · cooling 23° · room 26°")
        for entity_id in ("light.attic_lamp", "climate.cellar_ac", "climate.attic_ac", "switch.upper_acs", "switch.heater", "cover.shade"):
            self.row(entity_id).click()
            self.assertEqual(self.state(entity_id), "Sending…")
        self.assertEqual(self.calls(), [
            ["light.turn_off", {"entity_id": "light.attic_lamp"}], ["switch.turn_off", {"entity_id": "switch.cellar_ac"}],
            ["switch.turn_on", {"entity_id": "switch.attic_ac"}], ["switch.turn_off", {"entity_id": "switch.upper_acs"}],   # partly on
            ["switch.turn_on", {"entity_id": "switch.heater_timed"}], ["cover.open_cover", {"entity_id": "cover.shade"}]])

    def test_a_boiler_is_never_switched_without_its_cut_off(self):
        home = homes.big("en")
        del home.entities["switch.heater_timed"], home.states["switch.heater_timed"]
        self.show(home)
        self.assertEqual(self.state("switch.heater"), "Not set up yet")
        self.assertTrue(self.row("switch.heater").is_disabled())

    def test_a_second_tap_while_busy_sends_nothing(self):
        self.show(homes.one_light("en"))
        self.row("light.study_lamp").click()
        self.row("light.study_lamp").click()
        self.assertEqual(len(self.calls()), 1)

    def test_the_keyboard_keeps_its_place(self):
        self.show(homes.one_light("en"))
        self.row("light.study_lamp").focus()
        focused = "tag => document.querySelector(tag).shadowRoot.activeElement?.dataset.id"
        self.page.keyboard.press("Enter")
        self.assertEqual(self.state("light.study_lamp"), "Sending…")
        self.assertEqual(self.js(focused, CARD), "light.study_lamp")
        self.set(light__study_lamp="on")
        self.assertEqual((self.state("light.study_lamp"), self.js(focused, CARD)), ("On", "light.study_lamp"))

    def test_an_ac_that_is_not_set_up_is_shown_but_not_switched(self):
        self.show(homes.big("en"))
        self.assertTrue(self.row("climate.study_ac").is_disabled())
        self.assertEqual(self.state("climate.study_ac"), "Not set up yet · room 26°")

    def test_the_season(self):
        for language, cooling, heating in (("he", "קירור", "חימום"), ("en", "Cooling", "Heating")):
            with self.subTest(language):
                self.show(homes.big(language))
                cool, heat = self.row("season-cool"), self.row("season-heat")
                pressed = lambda: (cool.get_attribute("aria-pressed"), heat.get_attribute("aria-pressed"))   # noqa: E731
                self.assertEqual((cool.inner_text(), heat.inner_text(), pressed()), (cooling, heating, ("true", "false")))
                heat.focus()
                self.page.keyboard.press("Enter")
                self.assertEqual(self.calls(), [["select.select_option", {"entity_id": "select.season", "option": "heat"}]])   # no AC is switched
                self.assertEqual(pressed(), ("true", "false"))   # not before Home Assistant says so
                self.set(select__season="heat")
                self.assertEqual(pressed(), ("false", "true"))
                self.assertEqual(self.js("tag => document.querySelector(tag).shadowRoot.activeElement?.dataset.id", CARD), "season-heat")
        self.js("() => { FakeHA.faults.service = 'x'; }")
        cool.click()
        self.assertEqual(self.page.locator(f"{CARD} [role=alert]").inner_text(), "The command failed")
        self.set(select__season="unavailable")
        self.assertTrue(cool.is_disabled())

    def test_no_season_without_an_ac(self):
        home = homes.lights_only("en")
        home.entity("select.season", homes.PRODUCT, "cool", "AC season", translation_key="season")
        self.show(home)
        self.assertEqual(self.page.locator(f"{CARD} .season").count(), 0)

    def test_done_late_and_failed(self):
        self.show(homes.big("en"))
        self.row("light.cellar_lamp").click()
        self.set(light__cellar_lamp="on")
        self.assertEqual(self.state("light.cellar_lamp"), "On")
        self.page.clock.run_for(7 * SECONDS)
        self.row("light.cellar_lamp").click()
        self.page.clock.run_for(5 * SECONDS)
        self.assertEqual(self.state("light.cellar_lamp"), "Sending…")   # the first tap's time limit doesn't end the second
        self.set(light__cellar_lamp="off")
        self.assertEqual(self.state("light.cellar_lamp"), "Off")

        self.row("climate.attic_ac").click()
        self.page.clock.run_for(18 * SECONDS)
        self.assertEqual(self.state("climate.attic_ac"), "Sending…")
        self.page.clock.run_for(3 * SECONDS)
        self.assertEqual(self.state("climate.attic_ac"), "No response")
        self.assertTrue(self.row("climate.attic_ac").is_enabled())

        self.js("() => { FakeHA.faults.service = 'x'; }")
        self.row("light.garden_lamp").click()
        self.assertEqual(self.state("light.garden_lamp"), "The command failed")

    def test_a_group_with_a_disconnected_light(self):
        self.show(homes.lights_only("en"))
        self.set(light__garden_path="unavailable")
        self.assertEqual(self.state("light.garden_path"), "Not connected")
        self.assertTrue(self.row("light.garden_path").is_disabled())
        self.assertEqual(self.state("light.garden_all"), "0 of 2")
        self.row("light.garden_all").click()   # nothing is on, so it turns on
        self.assertEqual(self.calls(), [["light.turn_on", {"entity_id": "light.garden_all"}]])
        self.set(light__garden_wall="on")      # all that can answer did
        self.assertEqual(self.state("light.garden_all"), "1 of 2")
        self.set(light__garden_wall="unavailable")
        self.assertEqual(self.state("light.garden_all"), "Not connected")

    def test_a_new_device_and_a_new_room_appear_without_a_reload(self):
        home = homes.one_light("en")
        self.show(home)
        home.room("attic", "", "Attic")
        home.light("attic_lamp", "Lamp <b>1</b>", "attic")
        self.js("w => FakeHA.start(w)", home.world())
        self.assertEqual(self.seen(), {"Study": ["light.study_lamp"], "Attic": ["light.attic_lamp"]})
        self.assertEqual(self.page.locator("[data-item='light.attic_lamp'] .name").inner_text(), "Lamp <b>1</b>")   # a name is only text

    def test_an_unrelated_change_draws_nothing(self):
        self.show(homes.big("en"))
        self.js("tag => { window.kept = document.querySelector(tag).shadowRoot.querySelector('.item'); }", CARD)
        self.set(sensor__heater_power="12")
        self.assertTrue(self.js("() => kept.isConnected"))


if __name__ == "__main__":
    unittest.main()
