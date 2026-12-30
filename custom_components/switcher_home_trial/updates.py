"""New versions of Home Assistant and of what this home needs in it: tells the owner about them, or installs them at night when
that was chosen. One a night: a backup first, then the installation, a restart, and a check that the devices and the schedules
came back. Which versions and which nights is in update_rules.py.

What is being installed is saved before each step, because Home Assistant restarts in the middle.
"""

from datetime import datetime, timedelta

from homeassistant.components.backup.const import DATA_MANAGER
from homeassistant.components.backup.manager import BackupManagerState
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from . import day_kinds, timings, update_rules as rules
from .const import CONF_UPDATES, SWITCHER, UPDATES_INSTALL, UPDATES_OFF, UPDATES_TELL

UPDATE = "update"
ENTITIES = {   # the platform and the unique ID of each update entity; those of the Marketplace are GitHub's repository numbers
    rules.CORE: ("hassio", "home_assistant_core_version_latest"),
    rules.OS: ("hassio", "home_assistant_os_version_latest"),
    rules.CARD: ("marketplace", "286270157"),
    rules.COMPONENT: ("marketplace", "286186485"),
    rules.PRODUCT: ("marketplace", "1516270632"),
}
EVERY = 5                             # minutes
SETTLES = timedelta(minutes=10)       # after a restart, before it is checked
CARD_SETTLES = timedelta(minutes=2)   # the card needs no restart
GIVES_UP = timedelta(minutes=60)
KEPT = 30                             # of what was installed

BACKUP, INSTALL, RESTART, CHECK = "backup", "install", "restart", "check"   # the steps


class Updates:
    def __init__(self, care):
        """Saved are when each version was first seen, those that failed, the one being installed, when one was tried last, and
        what was installed"""
        self.care, self.hass, self.entry = care, care.hass, care.entry
        self.saved = care.saved.setdefault("updates", {"seen": {}, "failed": {}, "current": None, "last": None, "log": []})
        self.plans, self.why = [], None   # for the setup page: what waits, and why it isn't installed now

    @property
    def choice(self):
        return self.entry.options.get(CONF_UPDATES, UPDATES_TELL)

    async def async_tick(self, now):
        if self.saved["current"]:
            await self._follow(now)
        elif dt_util.as_local(now).minute % EVERY == 0:
            await self.async_look(now)

    async def async_look(self, now):
        """What there is to install, and starts with the first when the time is right"""
        self.plans, ready = [], []
        for kind in rules.KINDS:
            state = self._state(kind)
            if state is None:   # not there, or not yet after a restart
                continue
            old, new = state.attributes.get("installed_version"), state.attributes.get("latest_version")
            seen = rules.see(self.saved["seen"].get(kind), kind, new, now)
            if seen != self.saved["seen"].get(kind):
                self.saved["seen"][kind] = seen
                self.care.save()
            plan = rules.plan(kind, old, new, state.attributes.get("skipped_version"), seen, self.saved["failed"].get(kind, {}), now)
            if plan:
                self.plans.append({"kind": kind, "from": old, "to": new, "at": plan.at.isoformat(), "by_itself": plan.by_itself})
            by_itself = plan and plan.by_itself and self.choice == UPDATES_INSTALL
            if plan and plan.at <= now and by_itself:
                ready.append((kind, state.entity_id, old, new))
            if plan and plan.at <= now and not by_itself and self.choice != UPDATES_OFF:
                self.care.alerts.show(f"update-{kind}", "update_waits", kind=kind, version=new)
            else:
                self.care.alerts.clear(f"update-{kind}")
        self.why = self._why_not_now(now, self.saved["last"]) if ready else None
        if ready and self.why is None:
            await self._install(*ready[0], now)

    def _state(self, kind):
        platform, unique_id = ENTITIES[kind]
        entity_id = er.async_get(self.hass).async_get_entity_id(UPDATE, platform, unique_id)
        state = entity_id and self.hass.states.get(entity_id)
        return state if state and state.state != STATE_UNAVAILABLE else None

    def _why_not_now(self, now, last):
        manager = self.hass.data.get(DATA_MANAGER)
        if manager is None or not manager.config.data.create_backup.agent_ids:
            return "no_backup"   # nowhere to keep one
        days, local = self.entry.runtime_data.days, dt_util.as_local(now)
        updating = any(s.attributes.get("in_progress") for s in self.hass.states.async_all(UPDATE))
        return rules.why_not_now(
            local, [day_kinds.kind(days.saved, local.date() + timedelta(days=n)) for n in range(3)], self.care.guard.on_duty,
            timings.next_due(timings.schedules(self.hass) or []), manager.config.data.schedule.next_automatic_backup,
            updating or manager.state is not BackupManagerState.IDLE, last and datetime.fromisoformat(last))

    async def _install(self, kind, entity_id, old, new, now):
        self.saved["last"] = now.isoformat()
        self.saved["current"] = {"kind": kind, "from": old, "to": new, "at": now.isoformat(), "boot": self.care.boot["id"],
                                 "step": BACKUP, "since": now.isoformat(), **self._there()}
        whole_system = kind in (rules.CORE, rules.OS)
        if not whole_system:   # for those two, installing makes the backup too
            await self._step(BACKUP)
            if not await self._back_up():
                self._finish([BACKUP])
                return
        state = self._state(kind)
        if state is None or state.attributes.get("latest_version") != new or self._why_not_now(dt_util.utcnow(), None):
            self.saved["current"] = None   # making the backup took long, and it's no longer right. Another night
            self.care.save()
            return
        await self._step(INSTALL)
        try:
            await self.hass.services.async_call(
                UPDATE, "install", {ATTR_ENTITY_ID: entity_id, **({"version": new, "backup": True} if whole_system else {})}, blocking=True)
            if kind == rules.CARD:
                await self._step(CHECK)
                return
            await self._step(RESTART)
            if kind == rules.OS:
                await self.hass.services.async_call("hassio", "host_reboot", {}, blocking=True)
            elif kind != rules.CORE:   # that one restarts by itself
                await self.hass.services.async_call("homeassistant", "restart", {}, blocking=True)
        except HomeAssistantError as err:
            step = self.saved["current"]["step"]
            self.care.logger.warning("Updating %s to %s failed (%s): %s", kind, new, step, err)
            self._finish([step])

    async def _step(self, step):
        self.saved["current"] |= {"step": step, "since": dt_util.utcnow().isoformat()}
        await self.care.async_save_now()

    async def _back_up(self):
        """Whether a new backup is really there"""
        manager, before = self.hass.data[DATA_MANAGER], dt_util.utcnow()
        try:
            await manager.async_create_automatic_backup()
        except HomeAssistantError as err:
            self.care.logger.warning("The backup before an update failed: %s", err)
        done = manager.config.data.last_completed_automatic_backup
        return done is not None and done >= before

    def _there(self):
        """What should be there afterwards too"""
        entities = [e.entity_id for e in er.async_get(self.hass).entities.values() if e.platform == SWITCHER]
        return {"devices": sorted(i for i in entities if self._connected(i)), "schedules": len(self._running())}

    def _connected(self, entity_id):
        state = self.hass.states.get(entity_id)
        return state is not None and state.state != STATE_UNAVAILABLE

    def _running(self):
        """The schedules that are on and have their switch"""
        return [s for s in timings.schedules(self.hass) or [] if s.get("enabled") and s.get("entity_id") and self.hass.states.get(s["entity_id"])]

    async def _follow(self, now):
        """The one being installed, after a restart, or while waiting for one"""
        current = self.saved["current"]
        restarted, since = current["boot"] != self.care.boot["id"], datetime.fromisoformat(current["since"])
        if current["step"] == BACKUP or (current["step"] == INSTALL and not restarted):
            self._finish(["interrupted"])
            return
        if current["step"] == RESTART and not restarted:
            if now - since > GIVES_UP:
                self._finish([RESTART])
            return
        began, settles = (self.care.boot["at"], SETTLES) if restarted else (since, CARD_SETTLES)
        if now - began < settles:
            return
        problems = self._problems(current)
        if not problems or now - began > GIVES_UP:
            self._finish(problems)

    def _problems(self, current):
        found, state = [], self._state(current["kind"])
        if state is None or state.attributes.get("installed_version") != current["to"]:
            found.append("version")
        if not all(self._connected(i) for i in current["devices"]):
            found.append("devices")
        if len(self._running()) < current["schedules"]:
            found.append("schedules")
        return found

    def _finish(self, problems):
        current, self.saved["current"] = self.saved["current"], None
        self.plans = [p for p in self.plans if p["kind"] != current["kind"]]   # until the next look
        kind, facts = current["kind"], {"kind": current["kind"], "old": current["from"], "new": current["to"]}
        now = dt_util.utcnow().isoformat()
        self.saved["log"] = [*self.saved["log"], {"kind": kind, "from": current["from"], "to": current["to"], "at": now, "problems": problems}][-KEPT:]
        if problems:
            self.saved["failed"].setdefault(kind, {})[current["to"]] = now
            self.care.alerts.tell(f"updated-{kind}", "update_failed", problems=problems, **facts)
        else:
            self.care.alerts.tell(f"updated-{kind}", "update_done", push=False, **facts)
        self.care.save()
