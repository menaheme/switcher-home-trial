"""Tests for what looks after the home: the guard's corrections, the alerts and what they are about, and the steps of an update."""

import os
import sys
import unittest
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_care as F  # noqa: E402

FILES = F.load()
Wanted, Window = FILES["guard_rules"].Wanted, FILES["guard_rules"].Window
MONDAY = datetime(2027, 3, 1, tzinfo=F.ZONE)     # nothing special until Friday
FRIDAY = datetime(2027, 3, 5, tzinfo=F.ZONE)
PHONE = {"phones": ["mobile_app_dana"]}


def at(day, hour, minute=0):
    F.Clock.now = day + timedelta(hours=hour, minutes=minute)
    return F.Clock.now


class Guard(unittest.IsolatedAsyncioTestCase):
    def evening(self, on=True, settings=None, device="light.lamp", **options):
        start = at(FRIDAY, 18)
        care = F.Care(FILES, **options)
        care.hass.add("light.lamp", "l", state="on" if on else "off", friendly_name="Lamp")
        care.hass.add("switch.boiler", "b", state="off", friendly_name="Boiler")
        care.hass.window = Window(FRIDAY.date(), start - timedelta(hours=1), start + timedelta(hours=25))
        care.hass.wanted = {device: Wanted(on, start, "Evening", settings or {})}
        for service, to in (("light.turn_on", "on"), ("light.turn_off", "off"), ("switcher_home_trial.turn_on_with", "on")):
            care.hass.answers[service] = lambda data, to=to: care.hass.set(data["entity_id"], to)
        return care

    async def test_corrects_when_chosen(self):
        care = self.evening(guard="keep")
        await care.minutes(10, "guard")
        self.assertTrue(care.guard.on_duty)
        care.hass.set("light.lamp", "off")
        await care.minutes(3, "guard")
        self.assertEqual(care.hass.calls, [("light.turn_on", {"entity_id": "light.lamp"})])
        self.assertEqual(care.guard.wrong, [])

    async def test_only_watches_by_default(self):
        care = self.evening()
        await care.minutes(10, "guard")
        care.hass.set("light.lamp", "off")
        await care.minutes(10, "guard")
        self.assertEqual((care.hass.calls, care.guard.wrong), ([], ["light.lamp"]))
        self.assertIn("switcher_home_trial_guard", care.hass.signals)

    async def test_off_does_nothing(self):
        care = self.evening(guard="off")
        care.hass.set("light.lamp", "off")
        await care.minutes(10, "guard")
        self.assertEqual((care.guard.on_duty, care.saved["guard"]["log"]), (False, []))

    async def test_an_ac_gets_its_schedules_settings(self):
        care = self.evening(settings={"mode": "heat"}, guard="keep")
        care.hass.set("light.lamp", "off")
        await care.minutes(4, "guard")
        self.assertEqual(care.hass.calls, [("switcher_home_trial.turn_on_with", {"entity_id": "light.lamp", "mode": "heat"})])

    async def test_a_boiler_is_never_turned_on(self):
        care = self.evening(device="switch.boiler", guard="keep")
        await care.minutes(10, "guard")
        self.assertEqual((care.hass.calls, care.guard.wrong), ([], ["switch.boiler"]))

    async def test_settings_that_are_refused_are_a_failure(self):
        def refuse(_data):
            raise F.Invalid

        care = self.evening(settings={"mode": "bake"}, guard="keep")
        care.hass.answers["switcher_home_trial.turn_on_with"] = refuse
        care.hass.set("light.lamp", "off")
        await care.minutes(6, "guard")
        self.assertEqual([e["what"] for e in care.saved["guard"]["log"]], ["saw", "failed", "failed", "failed", "gave_up"])

    async def test_a_schedule_it_does_not_understand_stays_alone_until_the_end(self):
        care = self.evening(guard="keep")
        care.hass.warnings = [{"code": "not_understood", "entity_id": "light.lamp", "schedules": ["Once"]}]
        await care.minutes(1, "guard")
        care.hass.warnings = []   # it ran, and turned itself off
        care.hass.set("light.lamp", "off")
        await care.minutes(10, "guard")
        self.assertEqual(care.hass.calls, [])

    async def test_tells_afterwards(self):
        care = self.evening(guard="keep", **PHONE)
        await care.minutes(10, "guard")
        care.hass.set("light.lamp", "off")
        await care.minutes(5, "guard")
        self.assertEqual(care.hass.notes, {})
        at(FRIDAY, 44)
        care = care.restart()   # it is saved
        await care.minutes(1, "guard")
        title, text = care.hass.notes["guard"]
        self.assertEqual(title, "What the guard found")
        self.assertEqual(text, "- Lamp, 05.03 18:11–05.03 18:12: was off instead of on. Corrected")
        self.assertEqual(len(care.saved["alerts"]["waiting"]), 1)
        await care.minutes(5, "guard")
        self.assertEqual(len(care.saved["alerts"]["told"]), 1)

    async def test_nothing_to_tell(self):
        care = self.evening(guard="keep", **PHONE)
        await care.minutes(10, "guard")
        at(FRIDAY, 44)
        await care.minutes(2, "guard")
        self.assertEqual((care.hass.notes, care.saved["guard"]["run"]), ({}, None))


class Alerts(unittest.IsolatedAsyncioTestCase):
    async def test_a_condition_is_told_once_until_it_changes(self):
        at(MONDAY, 12)
        care = F.Care(FILES, **PHONE)
        for names in (["A"], ["A"], ["A", "B"]):
            care.alerts.show("offline", "offline", names=names)
            await care.minutes(1, "alerts")
        self.assertEqual(len(care.pushed), 2)
        self.assertIn("- B", care.hass.notes["offline"][1])
        care.alerts.clear("offline")
        self.assertEqual((care.hass.notes, care.saved["alerts"]["open"]), ({}, {}))

    async def test_a_phone_is_not_disturbed_at_night(self):
        at(MONDAY, 23)
        care = F.Care(FILES, **PHONE)
        care.alerts.show("offline", "offline", names=["A"])
        care.alerts.tell("missed-1", "missed", found=[{"name": "Lamp", "at": "22:40", "want": "on", "why": "not_connected"}])
        await care.minutes(60, "alerts")
        self.assertEqual((care.pushed, set(care.hass.notes)), ([], {"offline", "missed-1"}))
        care.alerts.clear("offline")   # over before the morning
        await care.minutes(8 * 60, "alerts", every=10)
        self.assertEqual(care.pushed, ["A timing didn't work"])

    async def test_nor_on_shabbat(self):
        now = at(FRIDAY, 20)
        care = F.Care(FILES, **PHONE)
        care.hass.window = Window(FRIDAY.date(), now - timedelta(hours=3), now + timedelta(hours=22))
        care.alerts.show("backup", "backup", why="off")
        await care.minutes(20 * 60, "alerts", every=30)
        self.assertEqual(care.pushed, [])
        self.assertEqual(care.saved["alerts"]["waiting"][0]["key"], "backup")

    async def test_shown_again_after_a_restart(self):
        at(MONDAY, 12)
        care = F.Care(FILES)
        care.alerts.show("offline", "offline", names=["A"])
        care.hass.notes.clear()
        care.restart().alerts.async_restore()
        self.assertIn("offline", care.hass.notes)

    async def test_a_phone_that_is_gone(self):
        care = F.Care(FILES)
        self.assertEqual(await care.alerts.async_test(["mobile_app_dana", "mobile_app_old"]), ["mobile_app_old"])
        self.assertEqual(care.pushed, ["A test"])

    async def test_the_phones_that_can_be_chosen(self):
        care = F.Care(FILES)
        care.hass.phones = ["mobile_app_dana_s_phone", "mobile_app_other"]
        self.assertEqual(care.alerts.phones_there(), [{"service": "mobile_app_dana_s_phone", "name": "Dana's phone"}, {"service": "mobile_app_other", "name": "other"}])


class Watches(unittest.IsolatedAsyncioTestCase):
    def home(self, **options):
        at(MONDAY, 12)
        care = F.Care(FILES, **options)
        care.hass.add("light.lamp", "1", state="on", friendly_name="Lamp")
        care.hass.add("light.other", "2", state="on")
        return care

    def cold(self):
        """A kitchen with two cold ones, a room's clock and one that isn't shown"""
        care = self.home(**PHONE, sensors={"sensor.fridge": "fridge", "sensor.freezer": "freezer", "sensor.study": "room", "sensor.tank": "none"})
        for name, state in (("fridge", "4.2"), ("freezer", "-18.5"), ("study", "31"), ("tank", "60")):
            care.hass.add(f"sensor.{name}", platform="made_up", state=state, friendly_name=f"{name.title()} temperature", unit_of_measurement="°C")
        return care

    async def test_a_fridge_that_is_too_warm(self):
        care = self.cold()
        await care.minutes(10, "watches")
        self.assertNotIn("warm", care.hass.notes)
        care.hass.set("sensor.fridge", "9.6")
        await care.minutes(5, "watches")
        self.assertNotIn("warm", care.hass.notes)
        await care.minutes(2, "watches")
        await care.minutes(1, "alerts")
        self.assertIn("- Fridge: above \u200e8°", care.hass.notes["warm"][1])
        self.assertNotIn("Freezer", care.hass.notes["warm"][1])
        care.hass.set("sensor.fridge", "11")       # still the same alert
        await care.minutes(10, "watches")
        await care.minutes(1, "alerts")
        self.assertEqual(care.pushed, ["A fridge or a freezer is too warm"])
        care.hass.set("sensor.freezer", "-11.9")   # another one
        await care.minutes(7, "watches")
        await care.minutes(1, "alerts")
        self.assertEqual(len(care.pushed), 2)
        care.hass.set("sensor.fridge", "8")
        care.hass.set("sensor.freezer", "-12")
        await care.minutes(1, "watches")
        self.assertNotIn("warm", care.hass.notes)

    async def test_a_door_that_was_opened_for_a_moment(self):
        care = self.cold()
        for state in ("9.6", "7", "9.6"):
            care.hass.set("sensor.fridge", state)
            await care.minutes(4, "watches")
        self.assertNotIn("warm", care.hass.notes)

    async def test_a_fridge_that_does_not_report(self):
        care = self.cold()
        care.hass.set("sensor.fridge", "unavailable")
        await care.minutes(20, "watches")
        self.assertNotIn("warm", care.hass.notes)
        care.hass.set("sensor.fridge", "9.6")
        await care.minutes(7, "watches")
        await care.minutes(1, "alerts")
        care = care.restart()
        for state in ("unknown", "9.6"):           # nobody knows whether it is cold again
            care.hass.set("sensor.fridge", state)
            await care.minutes(7, "watches")
            await care.minutes(1, "alerts")
            self.assertIn("warm", care.hass.notes)
        self.assertEqual(len(care.pushed), 1)
        care.entry.options["sensors"] = {}         # it isn't a fridge after all
        await care.minutes(1, "watches")
        self.assertNotIn("warm", care.hass.notes)

    async def test_a_device_that_is_not_connected_for_long(self):
        care = self.home(**PHONE)
        care.hass.set("light.lamp", "unavailable")
        await care.minutes(178, "watches")
        self.assertNotIn("offline", care.hass.notes)
        care = care.restart()   # since when is saved
        await care.minutes(5, "watches")
        self.assertIn("Device 1", care.hass.notes["offline"][1])
        self.assertEqual(len(care.saved["alerts"]["waiting"]), 1)
        care.hass.set("light.lamp", "off")
        await care.minutes(1, "watches")
        self.assertNotIn("offline", care.hass.notes)

    async def test_one_that_returned_in_between(self):
        care = self.home()
        for state in ("unavailable", "on", "unavailable"):
            care.hass.set("light.lamp", state)
            await care.minutes(100, "watches")
        self.assertNotIn("offline", care.hass.notes)

    async def missed(self, before, after, minutes=12):
        """The alert's text about a schedule for the lamp that is due in a minute"""
        care = self.home()
        care.hass.set("light.lamp", before)
        await care.minutes(5, "watches")
        care.hass.due = [{"light.lamp": Wanted(True, F.Clock.now + timedelta(minutes=1), "Noon")}]
        await care.minutes(1, "watches")
        care.hass.set("light.lamp", after)
        await care.minutes(minutes, "watches")
        return next((text for key, (_, text) in care.hass.notes.items() if key.startswith("missed-")), None)

    async def test_a_schedule_that_did_not_switch(self):
        self.assertEqual(await self.missed("off", "off"), "- Lamp: should be on since 12:06, but didn't respond")
        self.assertIsNone(await self.missed("off", "off", minutes=10))

    async def test_one_that_was_not_connected(self):
        self.assertEqual(await self.missed("unavailable", "unavailable"), "- Lamp: should be on since 12:06, but wasn't connected")

    async def test_one_that_switched_or_that_someone_turned_off_after_it(self):
        self.assertIsNone(await self.missed("off", "on"))
        self.assertIsNone(await self.missed("on", "off"))

    async def test_a_schedule_without_its_switch(self):
        care = self.home()
        care.hass.schedules = [{"schedule_id": "a", "name": "Renamed", "enabled": True, "entity_id": "switch.schedule_old"},
                               {"schedule_id": "b", "name": "Off", "enabled": False, "entity_id": "switch.schedule_off"}]
        await care.minutes(4, "watches")
        self.assertNotIn("stopped", care.hass.notes)
        await care.minutes(3, "watches")
        self.assertIn("- Renamed", care.hass.notes["stopped"][1])
        self.assertNotIn("Off", care.hass.notes["stopped"][1])
        care.hass.set("switch.schedule_old", "on")
        await care.minutes(1, "watches")
        self.assertNotIn("stopped", care.hass.notes)

    def test_backups(self):
        now = at(MONDAY, 12)
        problem = FILES["watches"].backup_problem

        def of(done=None, tried=None, plan="daily", installed=30):
            data = F.Backups().config.data
            data.schedule.recurrence = plan
            data.last_completed_automatic_backup = done and now - timedelta(days=done)
            data.last_attempted_automatic_backup = now - timedelta(days=tried or done) if tried or done else None
            return problem(data, now - timedelta(days=installed), now)[0]

        self.assertIsNone(of(done=1))
        self.assertEqual(of(done=4), "old")
        self.assertIsNone(of(done=4, plan="custom_days"))
        self.assertEqual(of(done=9, plan="custom_days"), "old")
        self.assertEqual(of(done=2, tried=1), "failed")
        self.assertIsNone(of(done=2, tried=0.01))   # it is being made
        self.assertIsNone(of(plan="never", installed=1))
        self.assertEqual(of(plan="never"), "off")
        self.assertEqual(of(plan="never", done=9), "off")


class Updates(unittest.IsolatedAsyncioTestCase):
    """At 3:05 at night there is a new version that has waited long enough."""

    def home(self, kind="card", old="1.0.0", new="1.0.1", works=True, **options):
        at(MONDAY, 3)
        care = F.Care(FILES, **{"updates": "install", **options})
        hass = care.hass
        hass.data[F.MANAGER] = F.Backups(works)
        platform, unique_id = FILES["updates"].ENTITIES[kind]
        hass.add("update.it", platform=platform, unique_id=unique_id, state="on", installed_version=old, latest_version=new, in_progress=False, skipped_version=None)
        hass.add("light.lamp", "1", state="on")
        hass.schedules = [{"schedule_id": "a", "name": "A", "enabled": True, "entity_id": "switch.schedule_a"}]
        hass.set("switch.schedule_a", "on")
        long_ago = (F.Clock.now - timedelta(days=40)).isoformat()
        care.updates.saved["seen"][kind] = {"version": new, "since": long_ago, "series": "", "series_since": long_ago}
        hass.answers["update.install"] = lambda data: hass.set("update.it", "off", installed_version=new)
        return care

    def services(self, care):
        return [name for name, _ in care.hass.calls if not name.startswith("notify.")]

    def result(self, care):
        return [(e["to"], e["problems"]) for e in care.saved["updates"]["log"]]

    async def test_the_card_without_a_restart(self):
        care = self.home()
        await care.minutes(8, "updates")
        self.assertEqual(care.hass.calls, [("update.install", {"entity_id": "update.it"})])
        self.assertEqual((care.hass.data[F.MANAGER].made, self.result(care)), (1, [("1.0.1", [])]))
        self.assertEqual(care.hass.notes["updated-card"][0], "Updated: The Scheduler card")

    async def test_it_no_longer_waits_once_it_is_installed(self):
        care = self.home()
        while not self.result(care):
            await care.minutes(1, "updates")
        self.assertEqual(care.updates.plans, [])

    async def test_a_component_with_a_restart(self):
        care = self.home("component")
        await care.minutes(10, "updates")
        self.assertEqual(self.services(care), ["update.install", "homeassistant.restart"])
        self.assertEqual(self.result(care), [])
        care = care.restart()
        care.hass.set("light.lamp", "unavailable")
        await care.minutes(15, "updates")   # it isn't there yet
        self.assertEqual(self.result(care), [])
        care.hass.set("light.lamp", "on")
        await care.minutes(1, "updates")
        self.assertEqual(self.result(care), [("1.0.1", [])])

    async def test_home_assistant_makes_the_backup_itself(self):
        care = self.home("core", "2027.2.1", "2027.2.3")
        await care.minutes(5, "updates")
        self.assertEqual(care.hass.calls, [("update.install", {"entity_id": "update.it", "version": "2027.2.3", "backup": True})])
        self.assertEqual(care.hass.data[F.MANAGER].made, 0)

    async def test_the_operating_system_restarts_the_machine(self):
        care = self.home("os", "17.1", "17.2")
        await care.minutes(5, "updates")
        self.assertEqual(self.services(care), ["update.install", "hassio.host_reboot"])

    async def test_nothing_without_a_backup(self):
        care = self.home(works=False)
        await care.minutes(30, "updates")
        self.assertEqual((care.hass.calls, self.result(care)), ([], [("1.0.1", ["backup"])]))
        self.assertIn("no backup was made", care.hass.notes["updated-card"][1])

    async def test_nowhere_to_keep_a_backup(self):
        care = self.home()
        care.hass.data[F.MANAGER].config.data.create_backup.agent_ids = []
        await care.minutes(30, "updates")
        self.assertEqual((care.hass.calls, care.updates.why), ([], "no_backup"))

    async def test_what_did_not_come_back(self):
        care = self.home("component")
        care.hass.answers["update.install"] = None
        await care.minutes(5, "updates")
        care = care.restart()
        care.hass.set("light.lamp", "unavailable")
        care.hass.schedules = []
        await care.minutes(70, "updates")
        self.assertEqual(self.result(care), [("1.0.1", ["version", "devices", "schedules"])])
        care.hass.calls.clear()
        at(MONDAY, 27)
        await care.minutes(30, "updates")
        self.assertEqual(care.hass.calls, [])   # that version isn't tried again

    async def test_a_restart_that_did_not_happen(self):
        care = self.home("component")
        await care.minutes(80, "updates")
        self.assertEqual(self.result(care), [("1.0.1", ["restart"])])

    async def test_the_power_went_out_during_the_backup(self):
        care = self.home()
        care.updates.saved["current"] = {"kind": "card", "from": "1.0.0", "to": "1.0.1", "step": "backup", "since": F.Clock.now.isoformat(), "boot": "before",
                                         "devices": [], "schedules": 0}
        await care.minutes(1, "updates")
        self.assertEqual(self.result(care), [("1.0.1", ["interrupted"])])

    async def test_an_error(self):
        def refuse(_data):
            raise F.HomeAssistantError("no internet")

        care = self.home()
        care.hass.answers["update.install"] = refuse
        await care.minutes(5, "updates")
        self.assertEqual(self.result(care), [("1.0.1", ["install"])])

    async def test_only_tells(self):
        care = self.home(updates="tell", **PHONE)
        await care.minutes(30, "updates")
        self.assertEqual((care.hass.calls, len(care.saved["alerts"]["waiting"])), ([], 1))
        self.assertEqual(care.hass.notes["update-card"][0], "An update: The Scheduler card")
        care.hass.set("update.it", "off", installed_version="1.0.1")   # the owner installed it
        await care.minutes(5, "updates")
        self.assertEqual((care.hass.notes, care.saved["alerts"]["waiting"]), ({}, []))

    async def test_a_new_major_version_is_only_told(self):
        care = self.home(new="2.0.0")
        await care.minutes(30, "updates")
        self.assertEqual((care.hass.calls, list(care.hass.notes)), ([], ["update-card"]))

    async def test_off(self):
        care = self.home(updates="off")
        await care.minutes(30, "updates")
        self.assertEqual((care.hass.calls, care.hass.notes), ([], {}))

    async def test_not_before_shabbat(self):
        care = self.home()
        at(FRIDAY, 3)
        await care.minutes(30, "updates")
        self.assertEqual((care.hass.calls, care.updates.why), ([], "holy_day"))


class Texts(unittest.TestCase):
    FACTS = {
        "offline": {"names": [f"Device {n}" for n in range(20)]},
        "missed": {"found": [{"name": "Lamp", "at": "8:00", "want": want, "why": why} for want in ("on", "off") for why in ("not_connected", "not_switched")]},
        "broken": {"names": ["A"]},
        "too_warm": {"found": [{"name": "Fridge", "limit": 8}, {"name": "Freezer", "limit": -12}]},
        "guard": {"watching": False, "found": [{"name": "Lamp", "from": "5.3 18:00", "to": to, "want": "on", "fixed": n, "failed": n, "gave_up": n} for to, n in ((None, 0), ("5.3 19:00", 2))]},
        "update_done": {"kind": "core", "old": "1", "new": "2"},
        "test": {},
    }

    def test_each_in_both_languages(self):
        texts = FILES["texts"]
        cases = [*self.FACTS.items(), ("guard", {**self.FACTS["guard"], "watching": True})]
        cases += [("backup", {"why": why, "last": last}) for why in ("off", "failed", "old") for last in (None, "1.3.2027")]
        cases += [("update_waits", {"kind": kind, "version": "2"}) for kind in texts.KINDS]
        cases += [("update_failed", {"kind": "os", "old": "1", "new": "2", "problems": [p]}) for p in texts.PROBLEMS]
        for name, facts in cases:
            for hebrew in (True, False):
                with self.subTest(name, hebrew=hebrew):
                    title, text = getattr(texts, name)(hebrew, **facts)
                    self.assertTrue(title and text)
                    self.assertEqual(any("א" <= c <= "ת" for c in title), hebrew)

    def test_a_long_list_is_cut(self):
        text = FILES["texts"].offline(False, **self.FACTS["offline"])[1]
        self.assertIn("- and 8 more", text)
        self.assertNotIn("Device 12", text)


class Names(unittest.TestCase):
    def test_a_light_of_a_double_switch(self):
        hass, shown = F.Hass(), FILES["names"].shown_name
        hass.add("light.second", "double", friendly_name="Double switch Spot")
        light = hass.entities["light.second"]
        self.assertEqual(shown(hass, "light.second"), "Double switch Spot")
        light.original_name, light.area_id = "Light 2", "study"
        self.assertEqual(shown(hass, "light.second"), "Light 2")
        light.name = "Spot"
        self.assertEqual(shown(hass, "light.second"), "Spot")
        light.area_id = None       # its device's name is in front again, as Home Assistant does
        self.assertEqual(shown(hass, "light.second"), "Double switch Spot")

    def test_what_a_thermometer_measures(self):
        hass, measured = F.Hass(), FILES["names"].measured_name
        for name, short in (("Fridge temperature", "Fridge"), ("מקרר שמאל טמפרטורה", "מקרר שמאל"), ("fridge_left_temperature", "fridge_left"), ("Attic", "Attic")):
            hass.add("sensor.one", friendly_name=name)
            self.assertEqual(measured(hass, "sensor.one"), short)
        hass.add("sensor.clock", "c", friendly_name="Clock Temperature")
        hass.entities["sensor.clock"].original_name, hass.entities["sensor.clock"].area_id = "Temperature", "attic"
        self.assertEqual(measured(hass, "sensor.clock"), "Device c")

    def test_others(self):
        hass, shown = F.Hass(), FILES["names"].shown_name
        hass.add("switch.boiler", "b", friendly_name="Boiler")
        hass.entities["switch.boiler"].area_id = "cellar"     # no name of its own
        self.assertEqual((shown(hass, "switch.boiler"), shown(hass, "light.unknown")), ("Boiler", "light.unknown"))


if __name__ == "__main__":
    unittest.main()
