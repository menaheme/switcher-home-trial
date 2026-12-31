"""The guard of Shabbat and holidays: once a minute it compares the devices with what their schedules left them at, and writes
down what differs. Only when "keep" is chosen it also corrects it. When it is on duty and what it wants is in guard_rules.py,
what it does about it in guard_steps.py.
"""

from datetime import datetime, timedelta

import probatio

from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from . import guard_steps, timings
from .const import CONF_GUARD, DOMAIN, GUARD_KEEP, GUARD_OFF, GUARD_WATCH, SERVICE_TURN_ON_WITH, SIGNAL_GUARD

DAYS_AHEAD = 14    # there is always a Shabbat in them


def _shown(at):
    return dt_util.as_local(datetime.fromisoformat(at)).strftime("%d.%m %H:%M")


class Guard:
    def __init__(self, care):
        """Saved are the log, the run that wasn't told about yet, and the devices that are left alone in it."""
        self.care, self.hass, self.entry = care, care.hass, care.entry
        self.saved = care.saved.setdefault("guard", {"log": [], "run": None, "alone": []})
        self.on_duty, self.window, self.warnings, self.wrong = False, None, [], []

    @property
    def choice(self):
        return self.entry.options.get(CONF_GUARD, GUARD_WATCH)

    @property
    def boilers(self):
        return {b.entity_id for b in self.entry.runtime_data.boilers.values()}

    def holy_now(self, now):
        """Whether it is Shabbat or a holiday now, whatever was chosen for the guard"""
        window = timings.window(self.hass, self.entry, dt_util.as_local(now).date())
        return bool(window and window.start <= now < window.end)

    async def async_tick(self, now):
        window = timings.window(self.hass, self.entry, dt_util.as_local(now).date())
        on_duty = bool(window and window.start <= now < window.end and self.choice != GUARD_OFF and timings.schedules(self.hass) is not None)
        warnings, wrong = [], []
        if on_duty:
            warnings, wrong = await self._look(window, now)
        elif self.saved["run"] and now >= datetime.fromisoformat(self.saved["run"]["end"]):
            self._tell()
        shown = (on_duty, window, warnings, wrong)
        if shown != (self.on_duty, self.window, self.warnings, self.wrong):
            self.on_duty, self.window, self.warnings, self.wrong = shown
            async_dispatcher_send(self.hass, SIGNAL_GUARD)

    async def _look(self, window, now):
        run = {"first": str(window.first), "start": window.start.isoformat(), "end": window.end.isoformat()}
        if self.saved["run"] != run:
            if not self.saved["run"] or self.saved["run"]["first"] != run["first"]:
                if self.saved["run"]:
                    self._tell()
                self.saved["alone"] = []
            self.saved["run"] = run
            self.care.save()
        wanted, warnings = timings.wanted(self.hass, self.entry, now)
        # One that asks something else can be turned off or deleted after it ran, and then nothing says any more that it ran
        alone = {w["entity_id"] for w in warnings if w["code"] == "not_understood"} | set(self.saved["alone"])
        if alone != set(self.saved["alone"]):
            self.saved["alone"] = sorted(alone)
            self.care.save()
        wanted = {device: want for device, want in wanted.items() if device not in alone}
        states = {device: (state.state, state.last_changed) for device in wanted
                  if (state := self.hass.states.get(device)) and state.state in (STATE_ON, STATE_OFF)}
        log = [e for e in self.saved["log"] if e["at"] >= run["start"]]
        for what, device in guard_steps.steps(wanted, states, log, now, self.choice == GUARD_KEEP, self.boilers):
            if what == guard_steps.FIX:
                what = await self._correct(device, wanted[device])
            self._note(what, device, wanted[device])
        return warnings, sorted(device for device, (state, _) in states.items() if (state == STATE_ON) != wanted[device].on)

    async def _correct(self, device, want):
        domain, action = device.split(".")[0], f"turn_{'on' if want.on else 'off'}"
        if want.on and want.settings:
            domain, action = DOMAIN, SERVICE_TURN_ON_WITH
        try:
            await self.hass.services.async_call(domain, action, {ATTR_ENTITY_ID: device, **(want.settings if want.on else {})}, blocking=True)
        except (HomeAssistantError, probatio.Invalid) as err:   # the second: settings that the action doesn't take
            self.care.logger.warning("The guard couldn't switch %s: %s", device, err)
            return guard_steps.FAILED
        return guard_steps.FIXED

    def _note(self, what, device, want):
        self.saved["log"] = [*self.saved["log"], {
            "at": dt_util.utcnow().isoformat(), "what": what, "entity_id": device, "want": "on" if want.on else "off", "schedule": want.schedule,
        }][-guard_steps.KEPT:]
        self.care.save()

    def _tell(self):
        """What happened, once it is over. Nothing when nothing did."""
        run, self.saved["run"] = self.saved["run"], None
        if found := guard_steps.episodes([e for e in self.saved["log"] if run["start"] <= e["at"]]):
            watching = self.choice != GUARD_KEEP and not any(f[guard_steps.FIXED] or f[guard_steps.FAILED] for f in found)
            self.care.alerts.tell("guard", "guard", push=not watching, watching=watching, found=[
                {**f, "name": self.care.name(f["entity_id"]), "from": _shown(f["from"]), "to": f["to"] and _shown(f["to"])} for f in found])
        self.care.save()

    def next(self, now):
        """(the window that is now or next, the devices kept in it, warnings), for the setup page"""
        today = dt_util.as_local(now).date()
        for n in range(DAYS_AHEAD):
            window = timings.window(self.hass, self.entry, today + timedelta(days=n))
            if window and window.end > now:
                return window, *timings.wanted(self.hass, self.entry, window.end)
        return None, {}, []
