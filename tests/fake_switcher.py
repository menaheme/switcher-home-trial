"""A made-up Breeze, a stand-in for aioswitcher, and a clock that doesn't wait. Nothing here uses the network.

The stand-in has only the parts of aioswitcher that ac_commands.py and ac_settings.py use. It isn't the library: how the real one
builds packets and picks codes is checked only when the real one is installed.
FakeApi writes everything it is asked to do to breeze.trace as (seconds, what, details).
"""

import asyncio
import enum
import importlib
import importlib.util
import sys
import time
import types
from unittest import mock

PARA = "NECX|26|32|10,10|10,2E|10|S|80|01|7E40[80]"
# Codes of the FUJI7001 remote, from aioswitcher's public code database.
ON_AD = {  # labelled "on + dry", fan 0..3
    0: "28C60008087F900C89C0000000000438",
    1: "28C60008087F900C89C0C00000000498",
    2: "28C60008087F900C89C0400000000458",
    3: "28C60008087F900C89C08000000004D8",
}
AD_F0 = "28C60008087F900C0140000000000474"       # dry while on, fan auto
AW_F0 = "28C60008087F900C01C00000000004B4"       # fan while on, fan auto
ON_AR24_F0 = "28C60008087F900C8180000000000474"  # on + cool 24, fan auto
OFF = "28C600080840BF0C81808000000004B4"


class _Display(enum.Enum):
    def __init__(self, code, display):
        self.code = code
        self.display = display


class DeviceState(_Display):
    ON = ("01", "on")
    OFF = ("00", "off")


class ThermostatMode(_Display):
    AUTO = ("aa", "auto")
    DRY = ("ad", "dry")
    FAN = ("aw", "fan")
    COOL = ("ar", "cool")
    HEAT = ("ah", "heat")


class ThermostatFanLevel(_Display):
    AUTO = ("0", "auto")
    LOW = ("1", "low")
    MEDIUM = ("2", "medium")
    HIGH = ("3", "high")


class ThermostatSwing(_Display):
    OFF = ("0", "off")
    ON = ("1", "on")


class SwitcherBreezeCommand:
    def __init__(self, command):
        self.command = command
        self.length = len(command) // 2


class Response:
    def __init__(self, successful=True, session_id="51"):
        self.successful = successful
        self.session_id = session_id


class Clock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds


class Breeze:
    """One AC controller. Every `*_fails` / `rejects` item is the number of the call that goes wrong (1 = first)."""

    device_type, ip_address, device_id, device_key = "BREEZE", "192.0.2.1", "abc123", "18"
    remote_id = "FUJI7001"

    def __init__(self, on=False, flip_after=0.4, call_s=0.05, reads_fail=(), logins_fail=(), rejects=(),
                 writes_fail=(), writes_rejected=(), writes_ignored=0):
        self.clock = Clock()
        self.state = {"state": DeviceState.ON if on else DeviceState.OFF, "mode": ThermostatMode.COOL,
                      "target_temp": 24, "fan_level": ThermostatFanLevel.AUTO, "swing": ThermostatSwing.OFF}
        self.flip_after, self.call_s = flip_after, call_s
        self.fails = {"read": reads_fail, "login": logins_fail, "code": rejects, "write": writes_fail,
                      "write rejected": writes_rejected}
        self.writes_ignored = writes_ignored
        self.flips = []
        self.count = {}
        self.trace = []

    def record(self, what, details=""):
        self.clock.now += self.call_s
        for at in [t for t in self.flips if t <= self.clock.now]:
            self.flips.remove(at)
            self.state["state"] = DeviceState.OFF if self.state["state"] is DeviceState.ON else DeviceState.ON
        self.trace.append((round(self.clock.now, 3), what, details))
        self.count[what] = self.count.get(what, 0) + 1
        return self.count[what]

    def api(self, *args):
        assert args[:4] == (self.device_type, self.ip_address, self.device_id, self.device_key), args
        return FakeApi(self)


class FakeApi:
    def __init__(self, breeze):
        self.breeze = breeze

    async def __aenter__(self):
        self.breeze.record("connect")
        return self

    async def __aexit__(self, *exc):
        self.breeze.record("disconnect")

    async def _login(self):
        b = self.breeze
        n = b.record("login")
        return f"{int(b.clock.now * 1000):08x}", Response(n not in b.fails["login"])

    async def _send_packet(self, kind, packet):
        b = self.breeze
        n = b.record("code", f"{kind} {packet}")
        ok = n not in b.fails["code"]
        if ok and b.flip_after is not None:
            b.flips.append(b.clock.now + b.flip_after)
        return Response(ok)

    async def get_breeze_state(self):
        b = self.breeze
        if b.record("read") in b.fails["read"]:
            raise TimeoutError("no answer")
        return types.SimpleNamespace(state=b.state["state"], mode=b.state["mode"], fan_level=b.state["fan_level"],
                                     target_temperature=b.state["target_temp"], swing=b.state["swing"])

    async def control_breeze_device(self, remote, state=None, mode=None, target_temp=0, fan_level=None, swing=None,
                                    update_state=False):
        b = self.breeze
        want = {"state": state, "mode": mode, "target_temp": target_temp, "fan_level": fan_level, "swing": swing}
        want = {k: v for k, v in want.items() if v}
        shown = " ".join(f"{k}={getattr(v, 'display', v)}" for k, v in want.items())
        if update_state:
            n = b.record("write", shown)
            if n in b.fails["write"]:
                raise TimeoutError("no answer")
            if n in b.fails["write rejected"]:
                return Response(False)
            if n > b.writes_ignored:
                b.state.update(want)
            return Response()
        code = pick_code(remote, b.state["state"], want)
        ok = b.record("code", f"library {shown} -> {code}") not in b.fails["code"]
        if ok:
            b.state.update(want)
            if state is DeviceState.ON:
                b.state["swing"] = ThermostatSwing.ON   # the Breeze's own habit after a power-on code
        return Response(ok)


def pick_code(remote, now, want):
    """The code a toggle remote sends, as aioswitcher picks it: "on_" in front when the AC is off."""
    if want["state"] is DeviceState.OFF:
        return "library's own off"
    mode, fan = want["mode"], want["fan_level"].code
    temp = "" if mode in (ThermostatMode.FAN, ThermostatMode.DRY) else want["target_temp"]
    swing = "_d1" if want.get("swing") is ThermostatSwing.ON else ""
    key = f"{'on_' if now is DeviceState.OFF else ''}{mode.code}{temp}_f{fan}{swing}"
    return remote._ir_wave_map[key]["HexCode"]


def make_remote(off=True, **extra):
    """FUJI7001: the real public codes where a test needs them, else the code's own name."""
    names = [f"{on}{m}{t}_f{f}{d}" for on in ("on_", "") for m in ("aa", "ar", "ah") for t in range(16, 31)
             for f in range(4) for d in ("", "_d1")] + [f"{m}_f{f}" for m in ("ad", "aw") for f in range(4)]
    codes = {name: {"Para": PARA, "HexCode": name} for name in names}
    codes.update({f"on_ad_f{n}": {"Para": PARA, "HexCode": h} for n, h in ON_AD.items()})
    for name, code in [("ad_f0", AD_F0), ("aw_f0", AW_F0), ("on_ar24_f0", ON_AR24_F0)] + [("off", OFF)] * off:
        codes[name] = {"Para": PARA, "HexCode": code}
    codes.update(extra)
    return types.SimpleNamespace(_ir_wave_map=codes, on_off_type=True, separated_swing_command=False)


def remote_with(*names, toggle=False, separate_swing=False):
    """A made-up remote with an off code and these codes. A toggle remote gets each of them twice, as in the database."""
    names = ["off", *names, *(f"on_{name}" for name in names if toggle)]
    return types.SimpleNamespace(_ir_wave_map={name: {"Para": PARA, "HexCode": name} for name in names},
                                 on_off_type=toggle, separated_swing_command=separate_swing)


def codes(mode, temperatures=("",), fans=("_f0", "_f1", "_f2", "_f3"), swings=("", "_d1")):
    return [f"{mode}{t}{fan}{swing}" for t in temperatures for fan in fans for swing in swings]


def library():
    """{module name: stand-in} for sys.modules."""
    mods = {n: types.ModuleType(n) for n in ["aioswitcher", "aioswitcher.api", "aioswitcher.api.messages",
                                             "aioswitcher.api.remotes", "aioswitcher.bridge", "aioswitcher.device"]}
    mods["aioswitcher.api"].SwitcherApi = object   # replaced per run (see use)
    mods["aioswitcher.api"].packets = types.SimpleNamespace(BREEZE_COMMAND_PACKET="session={} time={} device={} length={} {}")
    mods["aioswitcher.api.messages"].SwitcherBaseResponse = lambda response: response
    mods["aioswitcher.api.remotes"].SwitcherBreezeCommand = SwitcherBreezeCommand
    mods["aioswitcher.api.remotes"].SwitcherBreezeRemoteManager = object
    mods["aioswitcher.api.remotes"].MODE_TO_COMMAND = {mode: mode.code for mode in ThermostatMode}
    mods["aioswitcher.api.remotes"].FAN_LEVEL_TO_COMMAND = {fan: f"f{fan.code}" for fan in ThermostatFanLevel}
    mods["aioswitcher.bridge"].SwitcherBridge = object
    device = mods["aioswitcher.device"]
    device.DeviceCategory = types.SimpleNamespace(THERMOSTAT="thermostat")
    for kind in (DeviceState, ThermostatMode, ThermostatFanLevel, ThermostatSwing):
        setattr(device, kind.__name__, kind)
    return mods


def load(path, name):
    """Import a file that uses aioswitcher, with the stand-in."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {**library(), name: module}):   # dataclasses look the module up
        spec.loader.exec_module(module)
    return module


def load_from_package(folder, name):
    """Import a file of the integration that imports others of its files, without running __init__.py (it needs Home Assistant)."""
    package = types.ModuleType("integration")
    package.__path__ = [folder]
    with mock.patch.dict(sys.modules, {**library(), "integration": package}):
        return importlib.import_module(f"integration.{name}")


def use(module, breeze):
    """Point a loaded module at this Breeze and its clock."""
    module.SwitcherApi = breeze.api
    module.asyncio = types.SimpleNamespace(**{**vars(asyncio), "sleep": breeze.clock.sleep})
    module.time = types.SimpleNamespace(**{**vars(time), "monotonic": breeze.clock.monotonic})
