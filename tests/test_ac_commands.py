"""Tests for ac_commands.py on a made-up Breeze (fake_switcher.py). Run: python -m unittest discover -s tests"""

import asyncio
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_switcher as F  # noqa: E402

A = F.load(os.path.join(HERE, "..", "custom_components", "switcher_home_trial", "ac_commands.py"), "ac_commands")


def run(command, breeze, *args, remote=None):
    F.use(A, breeze)
    return asyncio.run(command(breeze, remote or F.make_remote(), *args))


def events(breeze, what):
    return [(t, details) for t, kind, details in breeze.trace if kind == what]


class Off(unittest.TestCase):
    def test_sends_the_off_code_twice_and_ends_off(self):
        for on in (True, False):
            for flip_after in (0.4, 2.3):
                with self.subTest(on=on, flip_after=flip_after):
                    b = F.Breeze(on=on, flip_after=flip_after)
                    self.assertEqual(run(A.turn_off, b), 1)
                    codes = events(b, "code")
                    self.assertEqual(len(codes), 2)
                    for _, packet in codes:
                        self.assertIn(f"{F.PARA}|{F.OFF}".encode().hex(), packet)
                    self.assertGreaterEqual(round(codes[1][0] - codes[0][0], 3), A.OFF_CODE_GAP_S)
                    self.assertIs(b.state["state"], F.DeviceState.OFF)

    def test_never_writes_before_the_flip(self):
        b = F.Breeze(on=False, flip_after=2.3)
        run(A.turn_off, b)
        for code_at, _ in events(b, "code"):
            write_at = min(t for t, _ in events(b, "write") if t > code_at)
            self.assertGreater(write_at, code_at + 2.3)

    def test_a_failed_read_or_write_does_not_stop_the_codes(self):
        b = F.Breeze(on=True, reads_fail=(1,), writes_fail=(1,))
        run(A.turn_off, b)
        self.assertEqual(len(events(b, "code")), 2)
        self.assertIs(b.state["state"], F.DeviceState.OFF)

    def test_remote_without_an_off_code_uses_the_library(self):
        b = F.Breeze(on=True)
        run(A.turn_off, b, remote=F.make_remote(off=False))
        self.assertEqual([d for _, d in events(b, "code")], ["library state=off -> library's own off"])

    def test_failures_are_reported(self):
        for faults, text in [({"logins_fail": (1,)}, "login failed"), ({"logins_fail": (2,)}, r"login failed \(repeat\)"),
                             ({"rejects": (1,)}, "rejected"), ({"writes_rejected": (2,)}, "updating the stored state"),
                             ({"writes_ignored": 9, "on": True, "flip_after": None}, "didn't stick")]:
            with self.subTest(faults=faults), self.assertRaisesRegex(A.AcCommandError, text):
                run(A.turn_off, F.Breeze(**faults))


class On(unittest.TestCase):
    def preset(self, mode="COOL", temperature=24, fan="AUTO", **more):
        return A.Preset(F.ThermostatMode[mode], temperature, F.ThermostatFanLevel[fan], **more)

    def test_one_code_with_everything(self):
        b = F.Breeze()
        self.assertEqual(run(A.turn_on, b, self.preset()), 1)
        codes = events(b, "code")
        self.assertEqual(len(codes), 1)
        self.assertTrue(codes[0][1].endswith(F.ON_AR24_F0))
        self.assertIs(b.state["swing"], F.ThermostatSwing.OFF)   # the Breeze had stored "swing on"

    def test_swing_only_when_the_ac_has_one(self):
        b = F.Breeze()
        run(A.turn_on, b, self.preset(swing=True))
        self.assertTrue(events(b, "code")[0][1].endswith("on_ar24_f0_d1"))
        self.assertIs(b.state["swing"], F.ThermostatSwing.ON)

    def test_no_second_code_for_the_swing(self):
        """Such a remote sends the swing as a code of its own, even "off"."""
        b = F.Breeze()
        remote = F.make_remote()
        remote.separated_swing_command = True
        run(A.turn_on, b, self.preset(), remote=remote)
        self.assertEqual([d for _, d in events(b, "code")],
                         [f"library state=on mode=cool target_temp=24 fan_level=auto -> {F.ON_AR24_F0}"])

    def test_fan_and_dry_from_off(self):
        for mode, bits in (("FAN", A.FUJITSU_FAN), ("DRY", A.FUJITSU_DRY)):
            for fan in F.ThermostatFanLevel:
                with self.subTest(mode=mode, fan=fan):
                    b = F.Breeze()
                    run(A.turn_on, b, self.preset(mode, fan=fan.name))
                    frame = A.fujitsu_frame(events(b, "code")[0][1].split(" -> ")[1])
                    self.assertEqual((frame[8] & 1, frame[9] & 7), (1, bits))   # power on, the right mode

    def test_a_code_missing_from_the_database_is_reported_and_nothing_is_sent(self):
        remote = F.make_remote()
        del remote._ir_wave_map["on_ar24_f0"]
        b = F.Breeze()
        with self.assertRaisesRegex(A.AcCommandError, "no code"):
            run(A.turn_on, b, self.preset(), remote=remote)
        self.assertEqual(events(b, "code") + events(b, "write"), [])

    def test_no_answer_is_not_called_a_missing_code(self):
        b = F.Breeze()
        with mock.patch.object(F, "pick_code", side_effect=RuntimeError("login request was not successful")):
            with self.assertRaisesRegex(RuntimeError, "login request"):
                run(A.turn_on, b, self.preset())

    def test_rejected_and_bad_input(self):
        with self.assertRaisesRegex(A.AcCommandError, "rejected"):
            run(A.turn_on, F.Breeze(rejects=(1,)), self.preset())
        for temperature in (15, 31):
            with self.assertRaises(ValueError):
                self.preset(temperature=temperature)


class Codes(unittest.TestCase):
    """What a remote can do, from its codes only. The library drops what it has no code for without an error."""

    COOL, HEAT, FAN = F.ThermostatMode.COOL, F.ThermostatMode.HEAT, F.ThermostatMode.FAN
    AUTO, LOW, HIGH = F.ThermostatFanLevel.AUTO, F.ThermostatFanLevel.LOW, F.ThermostatFanLevel.HIGH

    def test_a_whole_remote(self):
        for toggle in (False, True):
            has = A.choices(F.remote_with(*F.codes("ar", range(17, 31)), *F.codes("aw", swings=("",)), toggle=toggle))
            self.assertEqual(has, {self.COOL: A.Choices(tuple(range(17, 31)), tuple(F.ThermostatFanLevel), True),
                                   self.FAN: A.Choices((), tuple(F.ThermostatFanLevel), False)})

    def test_a_toggle_remote_needs_both_codes(self):
        for missing in ("ar24_f0", "on_ar24_f0"):
            remote = F.remote_with(*F.codes("ar", (23, 24)), toggle=True)
            del remote._ir_wave_map[missing]
            self.assertFalse(A.can_send(remote, A.Preset(self.COOL, 24, self.AUTO)))
            self.assertTrue(A.can_send(remote, A.Preset(self.COOL, 23, self.AUTO)))
            self.assertTrue(A.can_send(remote, A.Preset(self.COOL, 24, self.LOW)))

    def test_codes_without_a_fan_speed(self):
        remote = F.remote_with(*F.codes("ar", (24,), fans=("",)))
        self.assertEqual(A.choices(remote), {self.COOL: A.Choices((24,), (self.AUTO,), True)})
        self.assertFalse(A.can_send(remote, A.Preset(self.COOL, 24, self.HIGH)))
        remote = F.remote_with(*F.codes("ar", (24,), fans=("", "_f1")))   # what the first does to the fan isn't known
        self.assertEqual(A.choices(remote)[self.COOL].fans, (self.LOW,))

    def test_swing(self):
        remote = F.remote_with(*F.codes("ar", (24,), swings=("",)), "FUN_d1", "FUN_d0", separate_swing=True)
        self.assertTrue(A.can_send(remote, A.Preset(self.COOL, 24, self.AUTO)))
        self.assertFalse(A.can_send(remote, A.Preset(self.COOL, 24, self.AUTO, swing=True)))
        self.assertFalse(A.choices(remote)[self.COOL].swing)

    def test_unusable(self):
        self.assertEqual(A.why_unusable(None), "no_codes")
        self.assertEqual(A.why_unusable(F.make_remote(off=False)), "no_off")
        self.assertEqual(A.why_unusable(F.remote_with("on", "on_ar24_f0")), "no_on")
        self.assertIsNone(A.why_unusable(F.make_remote()))

    def test_repaired_codes_count(self):
        self.assertIn(self.FAN, A.choices(F.make_remote(aw_f1={"Para": "X", "HexCode": "aw_f1"})))


class FixedRemote(unittest.TestCase):
    def test_leaves_the_shared_remote_alone(self):
        remote = F.make_remote()
        before = {k: dict(v) for k, v in remote._ir_wave_map.items()}
        fixed = A.fixed_remote(remote)
        self.assertEqual(remote._ir_wave_map, before)
        self.assertEqual({n: fixed._ir_wave_map[f"on_aw_f{n}"]["HexCode"] for n in range(4)}, F.ON_AD)

    def test_corrected_database_stays(self):
        fixed = A.fixed_remote(F.make_remote())
        self.assertEqual(A.fixed_remote(fixed)._ir_wave_map, fixed._ir_wave_map)

    def test_other_remotes_stay(self):
        remote = F.make_remote(**{f"on_ad_f{n}": {"Para": "X", "HexCode": "ABCDEF"} for n in range(4)})
        self.assertEqual(A.fixed_remote(remote)._ir_wave_map, remote._ir_wave_map)

    def test_frames(self):
        for code in [*F.ON_AD.values(), F.AD_F0, F.AW_F0, F.ON_AR24_F0]:
            self.assertEqual(A.fujitsu_hex(A.fujitsu_frame(code)), code)
        for code in (F.OFF, "zz", None, F.ON_AD[0][:-2] + "39"):
            self.assertIsNone(A.fujitsu_frame(code))


if __name__ == "__main__":
    unittest.main()
