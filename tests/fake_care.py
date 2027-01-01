"""A stand-in for the little of Home Assistant that guard.py, alerts.py, watches.py, updates.py and remote.py use, with a clock that the
test sets. What the schedules want is set by the test too: timings.py is only tried in a running Home Assistant.
"""

import asyncio
import importlib
import os
import sys
import types
from datetime import datetime, timedelta, timezone
from unittest import mock
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "..", "custom_components", "switcher_home_trial")
ZONE = ZoneInfo("Asia/Jerusalem")
MANAGER = "backup_manager"


class HomeAssistantError(Exception):
    pass


class Invalid(Exception):
    pass


class Clock:
    now = datetime(2027, 3, 1, 12, tzinfo=ZONE)


def _module(name, **has):
    module = types.ModuleType(name)
    module.__dict__.update(has)
    return module


def _slug(text):
    return "".join(c if c.isalnum() else "_" for c in text.lower())


def _library():
    dt = _module("homeassistant.util.dt", utcnow=lambda: Clock.now, now=lambda: Clock.now, as_local=lambda t: t.astimezone(ZONE),
                 as_utc=lambda t: t.astimezone(timezone.utc), parse_datetime=lambda text: datetime.fromisoformat(text) if text else None)
    notes = _module("homeassistant.components.persistent_notification",
                    async_create=lambda hass, text, title, key: hass.notes.__setitem__(key.split("-", 1)[1], (title, text)),
                    async_dismiss=lambda hass, key: hass.notes.pop(key.split("-", 1)[1], None))
    commands = _module("websocket_api", websocket_command=lambda _schema: lambda f: f, require_admin=lambda f: f, async_response=lambda f: f)
    registries = {
        "area_registry": _module("ar"),
        "device_registry": _module("dr", async_get=lambda hass: hass, async_entries_for_config_entry=lambda hass, _entry_id: hass.devices),
        "entity_registry": _module("er", async_get=lambda hass: hass,
                                   async_entries_for_device=lambda hass, device_id: [e for e in hass.entities.values() if e.device_id == device_id]),
    }
    has = {
        "probatio": _module("probatio", Invalid=Invalid, Required=lambda key: key, In=lambda some: some),
        "homeassistant.const": _module("const", ATTR_ENTITY_ID="entity_id", STATE_ON="on", STATE_OFF="off", STATE_UNAVAILABLE="unavailable",
                                       UnitOfTemperature=types.SimpleNamespace(CELSIUS="°C")),
        "homeassistant.core": _module("core", callback=lambda f: f, HomeAssistant=object),
        "homeassistant.exceptions": _module("exceptions", HomeAssistantError=HomeAssistantError),
        "homeassistant.components": _module("components", persistent_notification=notes, websocket_api=commands),
        "homeassistant.components.backup.const": _module("backup.const", DATA_MANAGER=MANAGER),
        "homeassistant.components.backup.manager": _module("backup.manager", BackupManagerState=types.SimpleNamespace(IDLE="idle")),
        "homeassistant.helpers": _module("helpers", **registries),
        "homeassistant.helpers.dispatcher": _module("dispatcher", async_dispatcher_send=lambda hass, signal: hass.signals.append(signal)),
        "homeassistant.helpers.hassio": _module("hassio", is_hassio=lambda hass: True),
        "homeassistant.helpers.aiohttp_client": _module("aiohttp_client", async_get_clientsession=None),
        "aiohttp": _module("aiohttp", ClientError=type("ClientError", (Exception,), {}), ClientTimeout=lambda total: total),
        "homeassistant.util": _module("util", dt=dt, slugify=_slug),
        "homeassistant.util.dt": dt,
    }
    for name in list(has):
        while "." in name:
            name = name.rpartition(".")[0]
            has.setdefault(name, _module(name))
    return has


def load():
    """{name: module} of the files that look after the home"""
    package = _module("integration", __path__=[FOLDER])
    asked = _module("integration.timings", schedules=lambda hass: hass.schedules, due=lambda hass, _entry, _after, _now: hass.due.pop(0) if hass.due else {},
                    wanted=lambda hass, _entry, _now: (hass.wanted, hass.warnings), window=lambda hass, _entry, _day: hass.window,
                    next_due=lambda _found: Clock.now + timedelta(hours=4))
    package.timings = asked
    switch = _module("integration.switch", switcher_id=lambda hass, entity_id: hass.entities[entity_id].device_id if entity_id in hass.entities else None)
    with mock.patch.dict(sys.modules, {**_library(), "integration": package, "integration.timings": asked, "integration.switch": switch}):
        return {name: importlib.import_module(f"integration.{name}") for name in ("texts", "guard", "alerts", "watches", "updates", "guard_rules", "remote", "names")}


class State:
    def __init__(self, entity_id, state, attributes, last_changed):
        self.entity_id, self.state, self.attributes, self.last_changed = entity_id, state, attributes, last_changed
        self.name = attributes.get("friendly_name", entity_id)


class Hass:
    """Is its own device and entity registry too."""

    def __init__(self):
        self.data, self.signals, self.notes, self.calls = {}, [], {}, []
        self.devices, self.entities, self._states = [], {}, {}
        self.schedules, self.due, self.wanted, self.warnings, self.window = [], [], {}, [], None
        self.answers = {}   # {"domain.service": what is done when it is called}
        self.phones = ["mobile_app_dana"]
        self.states = types.SimpleNamespace(get=self._states.get, async_all=lambda domain: [s for i, s in self._states.items() if i.startswith(domain + ".")])
        self.services = types.SimpleNamespace(
            async_call=self._call, has_service=lambda _domain, name: name in self.phones,
            async_services_for_domain=lambda _domain: {**dict.fromkeys(self.phones), "persistent_notification": None})
        self.config = types.SimpleNamespace(external_url=None, async_update=self._update)
        self.users = []
        self.auth = types.SimpleNamespace(async_get_users=self._users, async_get_enabled_mfa=self._two_step)
        self.config_entries = types.SimpleNamespace(async_entries=self._entries)

    async def _update(self, external_url):
        self.config.external_url = external_url

    async def _users(self):
        return self.users

    async def _two_step(self, _user):
        return {}

    async def async_add_executor_job(self, work, *data):
        return work(*data)

    def _entries(self, domain, include_disabled=True):
        return [types.SimpleNamespace(entry_id=domain, data={"device_name": "Dana's phone"})]

    def async_get(self, entity_id):
        return self.entities.get(entity_id) or next((d for d in self.devices if d.id == entity_id), None)

    def async_get_entity_id(self, _domain, platform, unique_id):
        return next((i for i, e in self.entities.items() if (e.platform, e.unique_id) == (platform, unique_id)), None)

    def set(self, entity_id, state, **attributes):
        before = self._states.get(entity_id)
        changed = before.last_changed if before and before.state == state else Clock.now
        self._states[entity_id] = State(entity_id, state, {**(before.attributes if before else {}), **attributes}, changed)

    def add(self, entity_id, device_id=None, platform="switcher_kis", unique_id=None, state="off", **attributes):
        self.entities[entity_id] = types.SimpleNamespace(entity_id=entity_id, device_id=device_id, platform=platform, unique_id=unique_id,
                                                         area_id=None, name=None, original_name=None, has_entity_name=True)
        if device_id and all(d.id != device_id for d in self.devices):
            self.devices.append(types.SimpleNamespace(
                id=device_id, identifiers={("switcher_kis", device_id)}, name_by_user=None, name=f"Device {device_id}", disabled_by=None))
        self.set(entity_id, state, **attributes)

    async def _call(self, domain, service, data, blocking):
        self.calls.append((f"{domain}.{service}", data))
        if answer := self.answers.get(f"{domain}.{service}"):
            answer(data)


class Backups:
    """The backup integration's manager"""

    def __init__(self, works=True):
        self.works, self.state, self.made = works, "idle", 0
        data = types.SimpleNamespace(last_completed_automatic_backup=None, last_attempted_automatic_backup=None,
                                     schedule=types.SimpleNamespace(recurrence="daily", next_automatic_backup=None),
                                     create_backup=types.SimpleNamespace(agent_ids=["here"]))
        self.config = types.SimpleNamespace(data=data)

    async def async_create_automatic_backup(self):
        self.config.data.last_attempted_automatic_backup = Clock.now
        if not self.works:
            raise HomeAssistantError("no room")
        self.made += 1
        self.config.data.last_completed_automatic_backup = Clock.now


class Care:
    """Of a home with one lamp and one boiler. `restart()` is what remains after Home Assistant restarted."""

    hebrew = False

    def __init__(self, files, hass=None, saved=None, **options):
        self.files, self.hass, self.saved = files, hass or Hass(), saved if saved is not None else {}
        days = types.SimpleNamespace(saved={"added": [], "removed": [], "manual": {}})
        boilers = {"b": types.SimpleNamespace(entity_id="switch.boiler")}
        self.entry = types.SimpleNamespace(options=options, created_at=Clock.now, entry_id="entry",
                                           async_create_background_task=self._in_background,
                                           runtime_data=types.SimpleNamespace(days=days, boilers=boilers))
        self.logger = mock.Mock()
        self.boot, self.saves = {"id": object(), "at": Clock.now}, 0
        self.guard, self.alerts = files["guard"].Guard(self), files["alerts"].Alerts(self)
        self.watches, self.updates = files["watches"].Watches(self), files["updates"].Updates(self)
        self.remote, self.task = files["remote"].Remote(self), None

    def _in_background(self, _hass, work, _name):
        self.task = asyncio.create_task(work)

    def save(self):
        self.saves += 1

    async def async_save_now(self):
        self.saves += 1

    def name(self, entity_id):
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def restart(self):
        return Care(self.files, self.hass, self.saved, **self.entry.options)

    async def minutes(self, n, part, every=1):
        for _ in range(0, n, every):
            Clock.now += timedelta(minutes=every)
            await getattr(self, part).async_tick(Clock.now)

    @property
    def pushed(self):
        return [data["title"] for name, data in self.hass.calls if name.startswith("notify.")]
