"""Tests for ac_settings.py on made-up remotes (fake_switcher.py)."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402

S = F.load_from_package(os.path.join(HERE, "..", "custom_components", "switcher_home_trial"), "ac_settings")

ALL = F.remote_with(*F.codes("ar", range(16, 31)), *F.codes("ah", range(16, 29)), *F.codes("ad", fans=("",), swings=("",)))
COOL_ONLY = F.remote_with(*F.codes("ar", range(18, 31)))
DRY_FAN = F.remote_with(*F.codes("ad", fans=("",), swings=("",)), *F.codes("aw", swings=("",)))
NO_AUTO_FAN = F.remote_with(*F.codes("ar", range(16, 31), fans=("_f1", "_f2", "_f3")))


def sent(remote, saved=None, season="cool", **asked):
    p = S.preset(remote, S.setting_of(remote, saved), season, **asked)
    return p.mode.name.lower(), p.temperature, p.fan.name.lower(), p.swing


class Defaults(unittest.TestCase):
    def test_each_kind_of_remote(self):
        self.assertEqual(S.defaults(ALL), {"mode": "season", "cool": 24, "heat": 23, "fan": "auto", "swing": False})
        self.assertEqual(S.defaults(NO_AUTO_FAN)["fan"], "medium")
        self.assertEqual(S.defaults(DRY_FAN)["mode"], "dry")
        self.assertEqual(S.defaults(F.remote_with(*F.codes("ar", range(26, 31))))["cool"], 26)

    def test_can_be_sent_and_saved(self):
        for remote in (ALL, COOL_ONLY, DRY_FAN, NO_AUTO_FAN, F.make_remote()):
            self.assertIsNone(S.wrong_field(remote, S.defaults(remote)))

    def test_saved_values_win_and_unknown_ones_are_dropped(self):
        setting = S.setting_of(ALL, {"cool": 26, "old": 1})
        self.assertEqual(setting, {"mode": "season", "cool": 26, "heat": 23, "fan": "auto", "swing": False})


class Preset(unittest.TestCase):
    def test_follows_the_season_or_its_own_mode(self):
        self.assertEqual(sent(ALL), ("cool", 24, "auto", False))
        self.assertEqual(sent(ALL, season="heat"), ("heat", 23, "auto", False))
        self.assertEqual(sent(ALL, {"mode": "cool", "cool": 22}, season="heat"), ("cool", 22, "auto", False))

    def test_a_cooling_only_ac_never_cools_in_the_heating_season(self):
        with self.assertRaisesRegex(S.NotPossible, "no codes for heat"):
            sent(COOL_ONLY, season="heat")

    def test_asked_for_once(self):
        self.assertEqual(sent(ALL, {"fan": "low"}, mode="heat", temperature=20), ("heat", 20, "low", False))
        self.assertEqual(sent(ALL, {"swing": True}, swing=False, fan="high"), ("cool", 24, "high", False))
        self.assertEqual(sent(ALL, mode="heat"), ("heat", 23, "auto", False))   # its own heating temperature

    def test_what_was_asked_is_sent_or_refused(self):
        for asked, text in [({"mode": "fan"}, "no codes for fan"), ({"mode": "dry", "temperature": 24}, "no temperature"),
                            ({"mode": "heat", "temperature": 30}, "heat, 30°"), ({"mode": "dry", "fan": "high"}, "dry, high fan"),
                            ({"mode": "dry", "swing": True}, "dry, swing")]:
            with self.subTest(asked=asked), self.assertRaisesRegex(S.NotPossible, text):
                sent(ALL, **asked)

    def test_own_fan_and_swing_give_way_to_what_the_mode_has(self):
        self.assertEqual(sent(ALL, {"fan": "high", "swing": True}, mode="dry")[2:], ("auto", False))

    def test_a_hole_in_the_codes_is_never_sent_as_something_else(self):
        remote = F.remote_with(*F.codes("ar", range(16, 31)))
        for fan in range(4):
            del remote._ir_wave_map[f"ar30_f{fan}"]
        with self.assertRaisesRegex(S.NotPossible, "cool, 30°"):
            sent(remote, temperature=30)


class OtherTemperature(unittest.TestCase):
    def other(self, remote, season="cool", **saved):
        return S.other_temperature(remote, S.setting_of(remote, saved), season)

    def test_about_two_degrees_away(self):
        self.assertEqual((self.other(ALL), self.other(ALL, "heat"), self.other(ALL, cool=16)), (22, 21, 18))
        self.assertEqual(self.other(F.remote_with(*F.codes("ar", range(23, 26)))), 23)

    def test_only_with_the_same_fan_and_swing(self):
        remote = F.remote_with(*F.codes("ar", range(16, 31)))
        del remote._ir_wave_map["ar22_f0"]
        self.assertEqual((self.other(remote), self.other(remote, fan="low")), (26, 22))

    def test_none(self):
        for remote, season in ((DRY_FAN, "cool"), (COOL_ONLY, "heat"), (F.remote_with("ar24"), "cool")):
            self.assertIsNone(self.other(remote, season))


class Form(unittest.TestCase):
    def test_offers_only_real_choices(self):
        self.assertEqual({k: list(v) for k, v in S.offered(ALL).items()},
                         {"mode": ["season", "dry", "cool", "heat"], "cool": list(range(16, 31)), "heat": list(range(16, 29)),
                          "fan": ["auto", "low", "medium", "high"], "swing": [False, True]})
        self.assertEqual(list(S.offered(F.remote_with("ar24"))), ["mode"])
        self.assertEqual(S.offered(DRY_FAN)["mode"], ["dry", "fan"])

    def test_names_the_field_that_can_not_be_sent(self):
        remote = F.remote_with(*F.codes("ar", range(16, 31)), *F.codes("ah", range(16, 29), swings=("",)), "ad")
        for change, field in [({}, None), ({"heat": 30}, "heat"), ({"mode": "fan"}, "mode"),
                              ({"mode": "dry", "fan": "high"}, "fan"), ({"mode": "heat", "swing": True}, "swing"),
                              ({"swing": True}, None)]:   # cooling has it, and heating goes without
            with self.subTest(change=change):
                self.assertEqual(S.wrong_field(remote, {**S.defaults(remote), **change}), field)


if __name__ == "__main__":
    unittest.main()
