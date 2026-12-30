"""TEST ONLY: takes the place of Home Assistant's Switcher integration, with made-up devices.

Installed as custom_components/switcher_kis on a test Home Assistant (pack.py), where it hides the built-in one. The entities, commands
and Switcher library are the real ones; only discovery is replaced. The devices answer on this machine's own 127.0.0.1, and
nothing is ever sent to, or listened for on, the network.

Every IR code and power change is added to made_up_switcher.jsonl in the configuration folder. A boiler turns itself off after the time that
came with "on", or after its own "auto shutdown".
As real devices do, they keep their state when the integration is reloaded; when Home Assistant restarts they start again.
The action switcher_kis.made_up_unplug makes devices stop answering and reporting. The action notify.mobile_app_made_up is a phone:
what is sent to it is noted there too.

With a made_up_home.json in the configuration folder (such as test_ha/owner_home.json) the devices are those in it, without rooms in Home
Assistant, as an owner finds them. What each one does is written to www/made_up_house.json, which test_ha/house.html (also put in www) shows.
A light or a shutter there can have several lamps ("lamps": 3), and a device can have an address of its own ("mac").
"""

import asyncio
import copy
import json
import os
import re
import time
from datetime import timedelta

from aioswitcher.device import (
    DeviceState, DeviceType, ShutterChildLock, ShutterDirection, SwitcherLight, SwitcherPowerPlug, SwitcherShutter,
    SwitcherSingleShutterDualLight, SwitcherThermostat, SwitcherWaterHeater, ThermostatFanLevel, ThermostatMode, ThermostatSwing)
from aioswitcher.device.tools import sign_packet_with_crc_key

from homeassistant.components.switcher_kis import CONFIG_SCHEMA, PLATFORMS  # noqa: F401
from homeassistant.components.switcher_kis.const import DOMAIN
from homeassistant.components.switcher_kis.coordinator import SwitcherDataUpdateCoordinator
from homeassistant.components.switcher_kis.services import async_setup_services
from homeassistant.components.switcher_kis.utils import async_get_breeze_remote
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.event import async_track_time_interval

from .homes import ROOMS

ADDRESS = "127.0.0.1"
PORTS = (9957, 10000)
REPORT_EVERY = timedelta(seconds=5)
FLIP_AFTER_S = 0.4
LOG = "made_up_switcher.jsonl"
LIGHTS = {1: DeviceType.LIGHT_SL01, 2: DeviceType.LIGHT_SL02, 3: DeviceType.LIGHT_SL03}   # by how many lamps
LINKED = {"fa0001": "fa0002", "fa0002": "fa0001"}   # two wall switches of one lamp, linked in the Switcher app
# Three toggle remotes with an "off" code (BUSH0001 lacks codes to turn on), two plain ones, two without an "off" code, and one without any code.
REMOTES = ["ELEC7001", "BUSH0001", "FUJI7001", "DAIK7001", "AUX07001", "KEREN", "FUJITSU_ASU18RLF_FL", "MITS7004"]
MORE_REMOTES = ["ELEC7019", "ELEC7022"]   # only cools; sends the swing as a code of its own
IR_KEY = re.compile(r"(?:on_)?(aa|ad|aw|ar|ah)(\d\d)?(?:_f(\d))?(_d1)?$")
MODES = {"aa": ThermostatMode.AUTO, "ad": ThermostatMode.DRY, "aw": ThermostatMode.FAN, "ar": ThermostatMode.COOL, "ah": ThermostatMode.HEAT}


def by_value(kind, value):
    return next(member for member in kind if member.value == value)


async def async_setup(hass, config):
    async_setup_services(hass)

    async def alert(call):
        line = {"at": round(time.time(), 2), "id": None, "what": "alert", "title": call.data["title"], "message": call.data["message"]}
        await hass.async_add_executor_job(add_line, hass, json.dumps(line, ensure_ascii=False))

    hass.services.async_register("notify", "mobile_app_made_up", alert)
    return True


def add_line(hass, line):
    with open(hass.config.path(LOG), "a", encoding="utf-8") as file:
        file.write(line + "\n")


async def async_setup_entry(hass, entry):
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.runtime_data = {}
    plan = await hass.async_add_executor_job(read_plan, hass.config.path("made_up_home.json"))
    devices, off_at = hass.data.setdefault(f"{DOMAIN}_made_up", (list(planned_devices(plan) if plan else made_up_devices()), {}))
    home = Home(hass, entry, off_at)
    if plan:
        home.linked = linked_in(plan)
        entry.async_on_unload(async_track_time_interval(hass, HouseFile(home, plan).write, timedelta(seconds=1)))
    for device, room in devices:
        await home.add(device, room)
    for port in PORTS:
        server = await asyncio.start_server(home.answer, ADDRESS, port)
        entry.async_on_unload(server.close)
    entry.async_on_unload(async_track_time_interval(hass, home.report_all, REPORT_EVERY))

    async def unplug(call):
        home.unplugged = set(call.data.get("names", []))

    hass.services.async_register(DOMAIN, "made_up_unplug", unplug)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def read_plan(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def linked_in(plan):
    """Two switches with the same "lamp". Of a device with several lamps it is the first."""
    ids = {}
    for count, item in enumerate(plan, 1):
        if "lamp" in item:
            ids.setdefault(item["lamp"], []).append(f"fb{count:04x}")
    return {a: b for pair in ids.values() for a, b in (pair, pair[::-1])}


def planned_devices(plan):
    """(device, None): the room is known only to who lives there."""
    for count, item in enumerate(plan, 1):
        def base(kind):
            return {"device_type": kind, "device_state": DeviceState.OFF, "device_id": f"fb{count:04x}", "device_key": f"{count:02x}",
                    "ip_address": ADDRESS, "mac_address": item.get("mac", f"02:00:00:00:01:{count:02X}"), "name": item["name"],
                    "token_needed": kind.token_needed}

        lamps = item.get("lamps", 0)
        if item["kind"] == "light":
            device = SwitcherLight(**base(LIGHTS[lamps or 1]), light=[DeviceState.OFF] * (lamps or 1))
        elif item["kind"] == "ac":
            device = SwitcherThermostat(**base(DeviceType.BREEZE), mode=ThermostatMode.COOL, temperature=21.5, target_temperature=24,
                                        fan_level=ThermostatFanLevel.AUTO, swing=ThermostatSwing.OFF, remote_id=item["remote"])
        elif item["kind"] == "boiler":
            device = SwitcherWaterHeater(**base(DeviceType.TOUCH), power_consumption=0, electric_current=0.0, remaining_time="00:00:00", auto_shutdown="03:00:00")
        elif item["kind"] == "plug":
            device = SwitcherPowerPlug(**base(DeviceType.POWER_PLUG), power_consumption=0, electric_current=0.0)
        elif lamps:
            device = SwitcherSingleShutterDualLight(**base(DeviceType.RUNNER_S11), position=[0], direction=[ShutterDirection.SHUTTER_STOP],
                                                    child_lock=[ShutterChildLock.OFF], light=[DeviceState.OFF] * 2)
        else:
            device = SwitcherShutter(**base(DeviceType.RUNNER), position=[0], direction=[ShutterDirection.SHUTTER_STOP], child_lock=[ShutterChildLock.OFF])
        yield device, None


def made_up_devices():
    """(device, room), with names as a person would give them in the Switcher app."""
    count = 0

    def base(kind, name):
        nonlocal count
        count += 1
        return {"device_type": kind, "device_state": DeviceState.OFF, "device_id": f"fa{count:04x}", "device_key": f"{count:02x}",
                "ip_address": ADDRESS, "mac_address": f"02:00:00:00:00:{count:02X}", "name": name, "token_needed": kind.token_needed}

    def breeze(remote, room):
        return SwitcherThermostat(**base(DeviceType.BREEZE, f"מזגן {room}"), mode=ThermostatMode.COOL, temperature=21.5, target_temperature=24,
                                  fan_level=ThermostatFanLevel.AUTO, swing=ThermostatSwing.OFF, remote_id=remote), room

    for _, room, _ in ROOMS:
        yield SwitcherLight(**base(DeviceType.LIGHT_SL01, f"מנורה {room}"), light=[DeviceState.OFF]), room
    for remote, (_, room, _) in zip(REMOTES, ROOMS):
        yield breeze(remote, room)
    yield SwitcherWaterHeater(**base(DeviceType.TOUCH, "דוד"), power_consumption=0, electric_current=0.0, remaining_time="00:00:00",
                              auto_shutdown="03:00:00"), "מרתף"
    yield SwitcherPowerPlug(**base(DeviceType.POWER_PLUG, "שקע"), power_consumption=0, electric_current=0.0), "חדר כביסה"
    yield SwitcherSingleShutterDualLight(**base(DeviceType.RUNNER_S11, "תריס"), position=[0], direction=[ShutterDirection.SHUTTER_STOP],
                                         child_lock=[ShutterChildLock.OFF], light=[DeviceState.OFF, DeviceState.OFF]), "סטודיו"
    for remote, (_, room, _) in zip(MORE_REMOTES, ROOMS[len(REMOTES):]):
        yield breeze(remote, room)


class HouseFile:
    """What someone walking through the house would see."""

    def __init__(self, home, plan):
        self.home, self.plan, self.last = home, plan, None

    def seen(self, item):
        device = self.home.devices[f"fb{self.plan.index(item) + 1:04x}"]
        if item["kind"] == "shutter":
            return {"position": device.position[0]}
        if item["kind"] == "light":
            return {"on": DeviceState.ON in device.light}
        on = {"on": device.device_state is DeviceState.ON}
        return {**on, "mode": device.mode.display, "temperature": device.target_temperature} if item["kind"] == "ac" else on

    async def write(self, now):
        house = [{**item, **self.seen(item)} for item in self.plan]
        if house != self.last:
            self.last = house
            await self.home.hass.async_add_executor_job(self._write, json.dumps(house, ensure_ascii=False))

    def _write(self, text):
        path = self.home.hass.config.path("www", "made_up_house.json")
        with open(path + ".new", "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(path + ".new", path)   # so the page never reads half of it


class Home:
    linked = LINKED

    def __init__(self, hass, entry, off_at):
        self.hass, self.entry = hass, entry
        self.devices, self.remotes, self.unplugged = {}, {}, set()
        self.off_at = off_at   # device ID: when a boiler turns itself off

    async def add(self, device, room):
        self.devices[device.device_id] = device
        if isinstance(device, SwitcherThermostat):
            self.remotes[device.device_id] = await async_get_breeze_remote(self.hass, device.name, device.remote_id)
        registry = dr.async_get(self.hass)
        known = (DOMAIN, device.device_id), self.entry.entry_id
        new = registry.async_get_device_by_identifier(*known) is None
        coordinator = SwitcherDataUpdateCoordinator(self.hass, self.entry, copy.copy(device))
        coordinator.async_setup()
        self.entry.runtime_data[device.device_id] = coordinator
        if new and room:
            area = ar.async_get(self.hass).async_get_or_create(room)
            registry.async_update_device(registry.async_get_device_by_identifier(*known).id, area_id=area.id)

    def report(self, device):
        if device.name not in self.unplugged and (coordinator := self.entry.runtime_data.get(device.device_id)):
            coordinator.async_set_updated_data(copy.copy(device))

    async def report_all(self, now):
        for device in self.devices.values():
            if device.device_id in self.off_at:
                left = max(0, round(self.off_at[device.device_id] - time.time()))
                device.remaining_time = str(timedelta(seconds=left)).zfill(8)
                if not left:
                    del self.off_at[device.device_id]
                    self.power(device, DeviceState.OFF, "time is up")
            self.report(device)

    def log(self, device, what, **details):
        line = json.dumps({"at": round(time.time(), 2), "id": device.device_id, "name": device.name, "what": what, **details}, ensure_ascii=False)
        self.hass.async_add_executor_job(self._write, line)

    def _write(self, line):
        with open(self.hass.config.path(LOG), "a", encoding="utf-8") as file:
            file.write(line + "\n")

    def power(self, device, state, why, **details):
        device.device_state = state
        self.log(device, "power", state=state.display, why=why, **details)

    # -- what a device does with a packet

    async def answer(self, reader, writer):
        try:
            while True:
                start = await reader.readexactly(4)
                packet = (start + await reader.readexactly(int.from_bytes(start[2:4], "little") - 4)).hex()
                answer = self.handle(packet)
                if answer is None:
                    break
                writer.write(answer)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    def handle(self, packet):
        """The answer, or None to hang up."""
        if not packet.startswith("fef0") or sign_packet_with_crc_key(packet[:-8]) != packet:
            return None
        command = packet[12:16]
        if command in ("a600", "a100"):
            return bytes.fromhex("fef0140002320000" + "5e551000" + "00" * 8)
        device = self.devices.get(packet[80:86])
        if device is None or device.name in self.unplugged:
            return None
        if command == "0103":
            return self.breeze_state(device) if isinstance(device, SwitcherThermostat) else None
        if command == "010e":
            self.write_state(device, packet)
        elif command != "0102":
            return None
        elif isinstance(device, SwitcherThermostat):
            self.ir_code(device, packet)
        elif device.device_type.protocol_type == 1:
            on, seconds = packet[167] == "1", int.from_bytes(bytes.fromhex(packet[170:178]), "little")
            self.power(device, DeviceState.ON if on else DeviceState.OFF, "command", seconds=seconds)
            if isinstance(device, SwitcherWaterHeater):
                self.off_at.pop(device.device_id, None)
                if on:
                    hours, minutes, rest = map(int, device.auto_shutdown.split(":"))
                    self.off_at[device.device_id] = time.time() + (seconds or hours * 3600 + minutes * 60 + rest)
        else:
            self.lights_and_shutter(device, packet)
        self.report(device)
        return bytes.fromhex("fef0140002320000" + "00" * 12)

    def breeze_state(self, device):
        answer = bytearray(100)
        answer[76:78] = int(device.temperature * 10).to_bytes(2, "little")
        answer[78] = int(device.device_state.value, 16)
        answer[79] = int(device.mode.value, 16)
        answer[80] = device.target_temperature
        answer[81] = int(device.fan_level.value + device.swing.value, 16)
        answer[84:92] = device.remote_id[:8].encode().ljust(8, b"\0")
        return bytes(answer)

    def write_state(self, device, packet):
        device.device_state = by_value(DeviceState, packet[172:174])
        device.mode = by_value(ThermostatMode, packet[174:176])
        device.target_temperature = int(packet[176:178], 16)
        device.fan_level = by_value(ThermostatFanLevel, packet[178])
        device.swing = by_value(ThermostatSwing, packet[179])
        self.log(device, "stored", state=device.device_state.display)

    def ir_code(self, device, packet):
        """As a Breeze does: an "off" code of a toggle remote flips the stored power a moment later, whatever it was,
        and a power-on code also stores "swing on"."""
        para, code = bytes.fromhex(packet[174:-8]).decode().rsplit("|", 1)
        remote = self.remotes[device.device_id]
        keys = [k for k, wave in remote._ir_wave_map.items() if (wave["Para"], wave["HexCode"]) == (para, code)] if remote else []
        self.log(device, "ir", keys=keys, code=code)
        if "off" in keys:
            if remote.on_off_type:
                self.hass.loop.call_later(FLIP_AFTER_S, self.flip, device)
            else:
                self.power(device, DeviceState.OFF, "off code")
            return
        if device.device_state is DeviceState.OFF:
            device.swing = ThermostatSwing.ON
        self.power(device, DeviceState.ON, "code")
        if keys and (parts := IR_KEY.match(keys[0])):
            mode, temperature, fan, _ = parts.groups()
            device.mode = MODES[mode]
            device.target_temperature = int(temperature or device.target_temperature)
            device.fan_level = by_value(ThermostatFanLevel, fan) if fan else device.fan_level

    def flip(self, device):
        self.power(device, DeviceState.OFF if device.device_state is DeviceState.ON else DeviceState.ON, "flip after an off code")
        self.report(device)

    def lights_and_shutter(self, device, packet):
        kind, index, value = packet[158:162], int(packet[166:168], 16) - 1, packet[168:170]
        if kind == "370a":
            device.light[index] = by_value(DeviceState, value)
            if index == 0 and (other := self.devices.get(self.linked.get(device.device_id))):
                other.light[0] = device.light[0]
                self.hass.loop.call_later(FLIP_AFTER_S, self.report, other)
        elif kind == "3701":
            device.position[0] = int(value, 16)
        elif kind == "3707":
            device.child_lock[0] = by_value(ShutterChildLock, value)
        self.log(device, "command", kind=kind, index=index, value=value)
