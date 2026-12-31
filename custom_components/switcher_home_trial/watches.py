"""What the owner is alerted to: devices that lost their connection, timings that didn't switch or stopped working, backups, and
fridges and freezers that are too warm. Looked at once a minute. How it is told is in alerts.py.
"""

from datetime import datetime, timedelta

from homeassistant.components.backup.const import DATA_MANAGER
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, UnitOfTemperature
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from . import timings
from .const import CONF_SENSORS, SENSOR_FREEZER, SENSOR_FRIDGE, SWITCHER
from .names import measured_name
from .switch import switcher_id

OFFLINE = timedelta(hours=3)
SWITCHED_BY = timedelta(minutes=12)   # the Scheduler waits up to 10 minutes for a device that isn't connected
GAP = timedelta(minutes=5)            # after a longer one Home Assistant wasn't running, and neither were the schedules
STOPPED = timedelta(minutes=5)
BACKUP_DAILY, BACKUP_OTHER = timedelta(days=3), timedelta(days=8)
BACKUP_TAKES = timedelta(hours=1)
WARMEST = {SENSOR_FRIDGE: 8, SENSOR_FREEZER: -12}   # °C (LIMITS in www/sensors.js)
WARM = timedelta(minutes=5)           # a door that is opened for a moment isn't a problem


class Watches:
    def __init__(self, care):
        """Saved is since when each device is offline, and what the alerts already told about"""
        self.care, self.hass, self.entry = care, care.hass, care.entry
        self.saved = care.saved.setdefault("watches", {"offline": {}})
        self._last = None      # when it looked before
        self._queue = {}       # {device: (what a schedule wanted, when to look)}
        self._stopped = {}     # {schedule ID: since when it has no switch}
        self._warm = {}        # {sensor: since when it is too warm}

    async def async_tick(self, now):
        long_offline = self._offline(now)
        self._schedules(now, long_offline)
        self._stopped_schedules(now)
        self._backup(now)
        self._too_warm(now)

    def _offline(self, now):
        """The Switcher device IDs that are in the alert"""
        devices, entities = dr.async_get(self.hass), er.async_get(self.hass)
        names, since = {}, {}
        for entry in self.hass.config_entries.async_entries(SWITCHER, include_disabled=False):
            for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
                switcher = next((i for kind, i in device.identifiers if kind == SWITCHER), None)
                own = [e.entity_id for e in er.async_entries_for_device(entities, device.id) if e.platform == SWITCHER]
                if switcher is None or device.disabled_by or not own:
                    continue
                if all((state := self.hass.states.get(i)) is None or state.state == STATE_UNAVAILABLE for i in own):
                    names[switcher] = device.name_by_user or device.name or switcher
                    since[switcher] = self.saved["offline"].get(switcher, now.isoformat())
        if since != self.saved["offline"]:
            self.saved["offline"] = since
            self.care.save()
        long = {i for i, at in since.items() if now - datetime.fromisoformat(at) >= OFFLINE}
        if long:
            told = set(self.saved.get("told", []))
            self.care.alerts.show("offline", "offline", push=not long <= told, names=sorted(names[i] for i in long))
        else:
            self.care.alerts.clear("offline")
        if sorted(long) != self.saved.get("told", []):
            self.saved["told"] = sorted(long)
            self.care.save()
        return long

    def _schedules(self, now, long_offline):
        """Whether the devices did what their schedules asked. It is noted when a schedule is due, so what is changed in it
        later doesn't matter, and a later time of the same device takes its place."""
        after = self._last if self._last and now - self._last < GAP else now - timedelta(minutes=1)
        self._last = now
        for device, want in timings.due(self.hass, self.entry, after, now).items():
            self._queue[device] = (want, want.since + SWITCHED_BY)
        found = []
        for device in [d for d, (_, at) in self._queue.items() if at <= now]:
            want, _ = self._queue.pop(device)
            if switcher_id(self.hass, device) in long_offline:
                continue
            state, to = self.hass.states.get(device), "on" if want.on else "off"
            if state is None or state.state == STATE_UNAVAILABLE:
                why = "not_connected"
            elif (state.state == STATE_ON) != want.on and state.last_changed < want.since:   # changed after it: someone did
                why = "not_switched"
            else:
                continue
            found.append({"name": self.care.name(device), "at": dt_util.as_local(want.since).strftime("%H:%M"), "want": to, "why": why})
        if found:
            self.care.alerts.tell(f"missed-{int(now.timestamp()) // 60}", "missed", found=found)

    def _stopped_schedules(self, now):
        """A schedule without its switch doesn't run. The Scheduler component leaves it so when a schedule is renamed."""
        without = {s["schedule_id"]: s.get("name") or s["schedule_id"] for s in timings.schedules(self.hass) or []
                   if s.get("enabled") and not (s.get("entity_id") and self.hass.states.get(s["entity_id"]))}
        self._stopped = {i: self._stopped.get(i, now) for i in without}
        if names := sorted(without[i] for i, since in self._stopped.items() if now - since >= STOPPED):
            self.care.alerts.show("stopped", "broken", names=names)
        else:
            self.care.alerts.clear("stopped")

    def _backup(self, now):
        manager = self.hass.data.get(DATA_MANAGER)
        if manager is None:
            return
        why, last = backup_problem(manager.config.data, self.entry.created_at, now)
        if why:
            self.care.alerts.show("backup", "backup", why=why, last=dt_util.as_local(last).strftime("%d.%m.%Y") if last else None)
        else:
            self.care.alerts.clear("backup")

    def _too_warm(self, now):
        """A sensor that can't be read raises nothing, but one that is in the alert stays there until it says that it is cold again"""
        told, warm, since = self.saved.get("warm", []), {}, {}
        for entity_id, kind in self.entry.options.get(CONF_SENSORS, {}).items():
            limit, degrees = WARMEST.get(kind), self._degrees(entity_id)
            if limit is None:
                continue
            if degrees is None:
                if entity_id in told:
                    warm[entity_id] = limit
            elif degrees > limit:
                since[entity_id] = self._warm.get(entity_id, now)
                if entity_id in told or now - since[entity_id] >= WARM:
                    warm[entity_id] = limit
        self._warm = since
        if warm:
            found = sorted(({"name": measured_name(self.hass, i), "limit": limit} for i, limit in warm.items()), key=lambda f: f["name"])
            self.care.alerts.show("warm", "too_warm", push=not set(warm) <= set(told), found=found)
        else:
            self.care.alerts.clear("warm")
        if sorted(warm) != told:
            self.saved["warm"] = sorted(warm)
            self.care.save()

    def _degrees(self, entity_id):
        state = self.hass.states.get(entity_id)
        if state is None or state.attributes.get("unit_of_measurement") != UnitOfTemperature.CELSIUS:
            return None
        try:
            return float(state.state)
        except ValueError:   # unavailable or unknown
            return None


def backup_problem(data, installed, now):
    """(None, "off", "failed" or "old"; when the last automatic backup was made or None)"""
    done, tried, plan = data.last_completed_automatic_backup, data.last_attempted_automatic_backup, data.schedule.recurrence
    if tried and (done is None or tried > done) and now - tried > BACKUP_TAKES:
        return "failed", done
    sparse = plan == "custom_days" or (plan == "never" and done)
    if now - (done or installed) <= (BACKUP_OTHER if sparse else BACKUP_DAILY):
        return None, done
    return "off" if plan == "never" else "old", done
