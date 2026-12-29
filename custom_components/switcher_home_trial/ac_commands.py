"""Turn a Switcher Breeze AC on with one IR code that holds the whole preset, or off with its own "off" code.

Works around, in aioswitcher and the Breeze:
1. For toggle remotes the library uses the "off" code only while the Breeze's stored power is "on", which can be
   wrong (https://github.com/TomerFi/aioswitcher/issues/944). Otherwise its "off" is a code that switches the AC on.
   turn_off always sends the "off" code itself, twice, because IR can be missed.
2. After a power-on code the Breeze stores "swing on" and sends it with every later command; ACs without
   swing reject those. turn_on puts everything in one code, and the swing is off unless the AC has one.
3. The Breeze flips its stored power on every off code of a toggle remote, up to about 2.3 s later and over
   anything written meanwhile. turn_off waits for the flip and then writes "off".
4. Some power-on codes labelled "dry" really start "fan only", and the "fan" ones are missing (fixed_remote).
5. When a remote has no code for what is asked, the library leaves out the swing, then the fan speed, then the
   temperature, without an error. can_send says whether a code holds the whole preset; choices and why_unusable
   say what a remote can do. All three only look at the code database.
6. For a few remotes the library sends the swing as a second code, even to say "off". turn_on asks for none there.

After each command the Breeze's stored state is set to what was sent (no IR), read back, and retried.

Imports only aioswitcher, so it can be tested without Home Assistant.
"""

import asyncio
import copy
import logging
import time
from binascii import hexlify
from dataclasses import dataclass

from aioswitcher.api import SwitcherApi, packets
from aioswitcher.api.messages import SwitcherBaseResponse
from aioswitcher.api.remotes import FAN_LEVEL_TO_COMMAND, MODE_TO_COMMAND, SwitcherBreezeCommand
from aioswitcher.device import DeviceState, ThermostatFanLevel, ThermostatMode, ThermostatSwing

_LOGGER = logging.getLogger(__name__)

OFF_CODES = 2
OFF_CODE_GAP_S = 3    # from one off code to the next
FLIP_TIMEOUT_S = 3
FLIP_POLL_S = 0.2
STATE_ATTEMPTS = 3
STATE_SETTLE_S = 2
MIN_TEMP, MAX_TEMP = 16, 30
TEMPERATURE_MODES = (ThermostatMode.COOL, ThermostatMode.HEAT)   # the library ignores the temperature in the others

FUJITSU_HEADER = bytes.fromhex("1463001010fe0930")   # bytes 0-7 of a full-state frame, bits un-reversed
FUJITSU_FAN, FUJITSU_DRY = 3, 2                       # mode = low 3 bits of byte 9


class AcCommandError(Exception):
    """The AC may not have done what was asked."""


@dataclass(frozen=True)
class Preset:
    mode: ThermostatMode
    temperature: int
    fan: ThermostatFanLevel
    swing: bool = False   # only for ACs that have one

    def __post_init__(self):
        if not MIN_TEMP <= self.temperature <= MAX_TEMP:
            raise ValueError(f"temperature must be between {MIN_TEMP} and {MAX_TEMP}")


@dataclass(frozen=True)
class Choices:
    """What a remote has codes for in one mode."""

    temperatures: tuple   # none in a mode without a temperature
    fans: tuple           # only AUTO when the AC has no choice of fan speed
    swing: bool


async def turn_on(device, remote, preset: Preset) -> int:
    """Send the preset. Returns how many writes the stored state needed."""
    want = {
        "state": DeviceState.ON,
        "mode": preset.mode,
        "target_temp": preset.temperature,
        "fan_level": preset.fan,
        "swing": ThermostatSwing.ON if preset.swing else ThermostatSwing.OFF,
    }
    remote = fixed_remote(remote)
    asked = {k: v for k, v in want.items() if k != "swing" or not remote.separated_swing_command}
    async with _connect(device) as api:
        response = await _library_command(api, remote, **asked)
        if not response.successful:
            raise AcCommandError("device rejected the on command")
        return await _store_state(api, remote, want)


async def turn_off(device, remote) -> int:
    """Send the off code(s). Returns how many writes the stored state needed."""
    want = {"state": DeviceState.OFF, "swing": ThermostatSwing.OFF}
    async with _connect(device) as api:
        if remote._ir_wave_map.get("off") is None:
            response = await _library_command(api, remote, state=DeviceState.OFF)
            if not response.successful:
                raise AcCommandError("device rejected the library command")
        else:
            await _send_off_codes(api, device, remote, want)
        return await _store_state(api, remote, want)


def choices(remote) -> dict:
    """{mode: Choices} for the modes that can be sent whole. A toggle remote needs each code twice: the Breeze sends one
    when it believes the AC is off, and another when it believes it is on."""
    remote = fixed_remote(remote)
    found = {}
    for mode in ThermostatMode:
        temperatures = range(MIN_TEMP, MAX_TEMP + 1) if mode in TEMPERATURE_MODES else (MIN_TEMP,)
        sent = [(t, fan) for t in temperatures for fan in ThermostatFanLevel if _has_code(remote, Preset(mode, t, fan))]
        if sent:
            found[mode] = Choices(
                tuple(t for t in temperatures if mode in TEMPERATURE_MODES and any(t == s for s, _ in sent)),
                tuple(fan for fan in ThermostatFanLevel if any(fan is s for _, s in sent)),
                any(_has_code(remote, Preset(mode, t, fan, swing=True)) for t, fan in sent))
    return found


def can_send(remote, preset: Preset) -> bool:
    """Whether one code holds the whole preset, whatever the Breeze believes about the AC."""
    return _has_code(fixed_remote(remote), preset)


def why_unusable(remote) -> str | None:
    """None if the AC can be turned on and off, else "no_codes", "no_off" or "no_on"."""
    if remote is None:
        return "no_codes"
    if "off" not in remote._ir_wave_map:   # the library's own way of turning off can turn the AC on
        return "no_off"
    return None if choices(remote) else "no_on"


def _has_code(remote, preset) -> bool:
    codes = remote._ir_wave_map
    if preset.swing and remote.separated_swing_command:
        return False
    key = MODE_TO_COMMAND[preset.mode] + (str(preset.temperature) if preset.mode in TEMPERATURE_MODES else "")
    if any(f"{key}_{fan}" in codes for fan in FAN_LEVEL_TO_COMMAND.values()):
        key += f"_{FAN_LEVEL_TO_COMMAND[preset.fan]}"
    elif preset.fan is not ThermostatFanLevel.AUTO:
        return False
    key += "_d1" if preset.swing else ""
    return key in codes and (not remote.on_off_type or f"on_{key}" in codes)


def _connect(device) -> SwitcherApi:
    return SwitcherApi(device.device_type, device.ip_address, device.device_id, device.device_key)


async def _library_command(api, remote, **want):
    """The library picks the code. Some remotes in its database have none for what is asked: nothing is sent then.

    Its RuntimeError is left alone: it says what is wrong, and is also what a Breeze that doesn't answer gives."""
    try:
        return await api.control_breeze_device(remote, **want)
    except KeyError as err:
        raise AcCommandError("the code database has no code for this on this AC's remote") from err


async def _send_off_codes(api, device, remote, want: dict) -> None:
    command = off_command(remote)
    for n in range(1, OFF_CODES + 1):
        before = await _read_power(api)
        timestamp, login = await api._login()
        if not login.successful:
            raise AcCommandError("login failed" if n == 1 else "login failed (repeat)")
        packet = packets.BREEZE_COMMAND_PACKET.format(
            login.session_id, timestamp, device.device_id, command.length, command.command
        )
        response = SwitcherBaseResponse(await api._send_packet("control", packet))
        sent = time.monotonic()
        if not response.successful:
            raise AcCommandError(f"device rejected the off-code x{OFF_CODES} command")
        await _wait_for_flip(api, before)
        if n < OFF_CODES:
            try:
                await api.control_breeze_device(remote, update_state=True, **want)
            except Exception as err:  # the write after the last code still fixes the state
                _LOGGER.debug("write after off code %s failed: %s", n, type(err).__name__)
            await asyncio.sleep(max(0.0, OFF_CODE_GAP_S - (time.monotonic() - sent)))


async def _read_power(api):
    """The stored power state, or None: a failed read must not keep the off code from going out."""
    try:
        return (await api.get_breeze_state()).state
    except Exception:
        return None


async def _wait_for_flip(api, before) -> None:
    deadline = time.monotonic() + FLIP_TIMEOUT_S
    while time.monotonic() < deadline:
        await asyncio.sleep(FLIP_POLL_S)
        now = await _read_power(api)
        if before is not None and now is not None and now != before:
            return


async def _store_state(api, remote, want: dict) -> int:
    for attempt in range(1, STATE_ATTEMPTS + 1):
        response = await api.control_breeze_device(remote, update_state=True, **want)
        if not response.successful:
            raise AcCommandError("command sent, but updating the stored state failed")
        await asyncio.sleep(STATE_SETTLE_S)
        now = await api.get_breeze_state()
        got = {
            "state": now.state,
            "mode": now.mode,
            "target_temp": now.target_temperature,
            "fan_level": now.fan_level,
            "swing": now.swing,
        }
        if all(got[key] == value for key, value in want.items()):
            return attempt
    raise AcCommandError(f"command sent, but the stored state didn't stick after {STATE_ATTEMPTS} updates")


def off_command(remote) -> SwitcherBreezeCommand:
    wave = remote._ir_wave_map["off"]
    return SwitcherBreezeCommand("00000000" + hexlify(f"{wave['Para']}|{wave['HexCode']}".encode()).decode())


def fixed_remote(remote):
    """A copy of the remote with the mislabelled fan and dry power-on codes fixed.

    A copy, because Home Assistant's own Switcher integration keeps and shares its remotes. Only codes that
    are valid Fujitsu power-on frames in fan mode are touched, so a corrected database stays as it is."""
    codes = dict(remote._ir_wave_map)
    for n in range(4):
        dry_key, fan_key = f"on_ad_f{n}", f"on_aw_f{n}"
        wave = codes.get(dry_key)
        if wave is None or fan_key in codes:
            continue
        frame = fujitsu_frame(wave.get("HexCode"))
        if frame is None or not frame[8] & 1 or frame[9] & 7 != FUJITSU_FAN:
            continue
        codes[fan_key] = dict(wave)
        frame[9] = frame[9] & ~7 | FUJITSU_DRY
        codes[dry_key] = {**wave, "HexCode": fujitsu_hex(frame)}
    fixed = copy.copy(remote)
    fixed._ir_wave_map = codes
    return fixed


def _reverse_bits(byte: int) -> int:
    return int(f"{byte:08b}"[::-1], 2)


def fujitsu_frame(hex_code):
    """The 16 bytes of a Fujitsu full-state frame (bits un-reversed), or None if it isn't one."""
    try:
        frame = [_reverse_bits(b) for b in bytes.fromhex(hex_code)]
    except (TypeError, ValueError):
        return None
    if len(frame) != 16 or bytes(frame[:8]) != FUJITSU_HEADER or sum(frame[7:]) & 0xFF:
        return None
    return frame


def fujitsu_hex(frame: list) -> str:
    """Hex code for a frame, with the checksum (byte 15) recomputed."""
    frame = frame[:15] + [-sum(frame[7:15]) & 0xFF]
    return bytes(_reverse_bits(b) for b in frame).hex().upper()
