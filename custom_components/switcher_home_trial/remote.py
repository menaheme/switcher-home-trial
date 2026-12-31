"""Reaching the home from outside, through the owner's own Tailscale account: only phones that are signed in to that account get
to Home Assistant, and nothing is open to the internet. The setup page's optional last step, and a check that it still works.

What is already done is read each time from the Supervisor, from Tailscale and from Home Assistant, so someone who did it by
hand sees it as done. What a person has to do in between (signing in, two switches in Tailscale's settings) can't be done
from here. tailscale.py talks to the app, web_settings.py makes Home Assistant answer what the app passes on.
"""

import asyncio
from datetime import datetime, timedelta
from ipaddress import ip_address, ip_network

import probatio

from homeassistant.components import websocket_api
from homeassistant.components.backup.const import DATA_MANAGER
from homeassistant.components.backup.manager import BackupManagerState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from . import tailscale, timings, web_settings
from .const import DOMAIN

INSTALL, CONNECT, STOP, ADDRESS = ACTIONS = ("install", "connect", "stop", "address")
RUNNING = "Running"                          # Tailscale's word for signed in and connected
ITS_ADDRESSES = ip_network("100.64.0.0/10")  # what Tailscale gives to phones and computers
BEFORE_SCHEDULE = timedelta(minutes=15)      # Home Assistant restarts, and once more when the new settings don't work
LOOKS, LOOK_EVERY = 50, 3                    # times, seconds: the app itself waits up to 90 seconds for Home Assistant
CHECK_EVERY = timedelta(minutes=10)
LASTS = timedelta(minutes=30)                # shorter than this isn't told
SOON = timedelta(days=14)
AT_ONCE = ("public", "key")


class Problem(HomeAssistantError):
    """`code` is what the setup page has words for"""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def qr(text):
    """Rows of 0 and 1, with the empty edge that a camera needs"""
    import pyqrcode

    return pyqrcode.create(text).text(quiet_zone=4).split()


def from_tailscale(address):
    try:
        return bool(address) and ip_address(address) in ITS_ADDRESSES
    except ValueError:
        return False


def wrong(seen, now):
    """What is wrong with what worked before, or None. `status` is None when Tailscale didn't answer: that alone says nothing."""
    if seen["app"] != tailscale.STARTED:
        return "app"
    if seen["sharing"] == tailscale.PUBLIC:
        return "public"
    if seen["key_expired"] or seen["status"] not in (None, RUNNING):
        return "signed_out"
    if seen["sharing"] != tailscale.PRIVATE or not seen["proxy"]:
        return "not_shared"
    if seen["key_expires"] and datetime.fromisoformat(seen["key_expires"]) - now < SOON:
        return "key"
    return None


class Remote:
    def __init__(self, care):
        self.care, self.hass, self.entry = care, care.hass, care.entry
        self.app = tailscale.Tailscale(self.hass)
        # on: it worked, so it is looked after; trying: the run of Home Assistant that saved the new web settings
        self.saved = care.saved.setdefault("remote", {"on": False, "trying": None, "url": None, "error": None, "bad": None})
        self._doing, self._next = None, None

    @property
    def doing(self):
        return self._doing or (CONNECT if self.saved["trying"] else None)

    # --- what there is ---

    async def _look(self):
        info = await self.app.info()
        if info is None:
            return {"app": None}
        status = await self.app.status(info) if info.state == tailscale.STARTED else {}
        signed_in, name, tailnet = status.get("Status") == RUNNING, status.get("DeviceName"), status.get("TailnetName")
        expires = dt_util.parse_datetime(status.get("KeyExpiry") or "")
        return {
            "app": str(info.state), "sharing": info.options.get(tailscale.SHARE, tailscale.NOT_SHARED), "status": status.get("Status"),
            "link": None if signed_in or info.state != tailscale.STARTED else tailscale.sign_in_link(await self._log()),
            "account": (status.get("Profile") or {}).get("LoginName") if signed_in else None,
            "address": f"https://{name}.{tailnet.strip('.')}" if signed_in and name and tailnet else None,
            "key_expires": expires and dt_util.as_utc(expires).isoformat(), "key_expired": bool(status.get("KeyExpired")),
            "proxy": await web_settings.answers(self.hass),
        }

    async def _log(self):
        try:
            return await self.app.log()
        except HomeAssistantError:
            return ""   # it is just being started

    async def overview(self, user):
        """For the setup page"""
        if not self.app.possible:
            return {"supported": False}
        seen, now = await self._look(), dt_util.utcnow()
        works = seen["app"] is not None and wrong(seen, now) in (None, "key")
        if works and not self.saved["on"] and not self.doing:   # done by hand, or by an older installation
            self.saved["on"] = True
            self.care.save()
        users = [u for u in await self.hass.auth.async_get_users() if u.is_active and not u.system_generated]
        used = [t.last_used_at for u in users for t in u.refresh_tokens.values() if t.last_used_at and from_tailscale(t.last_used_ip)]
        address = seen.get("address")
        return {
            "supported": True, **seen, "works": works, "doing": self.doing, "error": self.saved["error"], "why_not": self.why_not(now),
            "used": max(used).isoformat() if used else None, "url": self.hass.config.external_url,
            "local_only": [{"id": u.id, "name": u.name} for u in users if u.local_only],
            "two_step": bool(await self.hass.auth.async_get_enabled_mfa(user)),
            "qr": await self.hass.async_add_executor_job(qr, address) if works and address else None,
        }

    def why_not(self, now):
        """What is in the way of restarting Home Assistant now, or None"""
        if self.care.guard.holy_now(now):
            return "holy_day"
        due, manager = timings.next_due(timings.schedules(self.hass) or []), self.hass.data.get(DATA_MANAGER)
        if due and due - now < BEFORE_SCHEDULE:
            return "schedule"
        if self.care.updates.saved["current"] or (manager and manager.state is not BackupManagerState.IDLE):
            return "busy"
        return None

    # --- what is done ---

    @callback
    def begin(self, action):
        """It goes on in the background: installing takes minutes, and Home Assistant may restart in the middle"""
        if self.doing:
            raise HomeAssistantError("Something else is being done now")
        self._start(action, getattr(self, f"_{action}"))

    @callback
    def async_resume(self):
        """After Home Assistant started: the rest of connecting, when this start is the one that tries the new web settings"""
        if self.saved["trying"] not in (None, self.care.boot["id"]):
            self._start(CONNECT, self._after_restart)

    def _start(self, action, work):
        self._doing, self.saved["error"] = action, None
        self.entry.async_create_background_task(self.hass, self._run(action, work), f"{DOMAIN} remote {action}")

    async def _run(self, action, work):
        try:
            await work()
        except Problem as problem:
            self.saved["error"] = {"code": problem.code, "said": None}
        except Exception as err:
            self.care.logger.warning("Remote access, %s: %s", action, err, exc_info=not isinstance(err, HomeAssistantError))
            self.saved["error"] = {"code": action, "said": str(err)}
        finally:
            self._doing = None
            self.care.save()

    async def _install(self):
        if (info := await self.app.info()) is None:
            await self.app.install()
        if info is None or info.state != tailscale.STARTED:
            await self.app.start()

    async def _connect(self):
        if await web_settings.answers(self.hass):
            return await self._share()
        if why := self.why_not(dt_util.utcnow()):
            raise Problem(why)
        await web_settings.async_try(self.hass)
        self.saved["trying"] = self.care.boot["id"]
        await self.care.async_save_now()
        try:
            await self.hass.services.async_call("homeassistant", "restart", {}, blocking=True)
        except HomeAssistantError:
            self.saved["trying"] = None
            await web_settings.async_forget(self.hass)
            raise

    async def _after_restart(self):
        try:
            if not (await web_settings.answers(self.hass, proxy=False) and await web_settings.answers(self.hass)):
                raise Problem("proxy")   # not confirmed, so Home Assistant returns to its old settings by itself
            await web_settings.async_keep(self.hass)
        finally:
            self.saved["trying"] = None
        await self._share()

    async def _share(self):
        if (info := await self.app.info()) is None:
            raise Problem("app")
        await self.app.set({**info.options, tailscale.SHARE: tailscale.PRIVATE}, boot="auto")
        await self.app.restart()
        if problem := await self._not_shared():
            # The app stops when it can't share. Without sharing it runs, and stays signed in.
            await self.app.set({**info.options, tailscale.SHARE: tailscale.NOT_SHARED}, watchdog=False)
            await self.app.restart()
            raise Problem(problem)
        await self.app.set(watchdog=True)
        self.saved.update(on=True, bad=None)
        self.care.alerts.clear("remote")
        if self.hass.config.external_url is None:
            await self._address()

    async def _not_shared(self):
        """Why the app doesn't share Home Assistant, or None once it does"""
        for _ in range(LOOKS):
            log, info = await self._log(), await self.app.info()
            for problem in ("https", "proxy"):
                if tailscale.said(log, problem):
                    return problem
            if info is None or info.state in (tailscale.STOPPED, tailscale.FAILED):
                return "app"
            if tailscale.said(log, "shared"):
                return None
            await asyncio.sleep(LOOK_EVERY)
        return "app"

    async def _address(self):
        """The address that Home Assistant gives to whoever is outside"""
        if address := (await self._look()).get("address"):
            await self.hass.config.async_update(external_url=address)
            self.saved["url"] = address

    async def _stop(self):
        """The app stays installed and signed in, and Home Assistant's web settings do no harm"""
        if (info := await self.app.info()) is not None:
            await self.app.set({**info.options, tailscale.SHARE: tailscale.NOT_SHARED}, boot="manual", watchdog=False)
            await self.app.stop()
        if self.saved["url"] and self.hass.config.external_url == self.saved["url"]:
            await self.hass.config.async_update(external_url=None)
        self.saved.update(on=False, url=None, bad=None)
        self.care.alerts.clear("remote")

    # --- whether it still works ---

    async def async_tick(self, now):
        if not self.saved["on"] or self.doing or not self.app.possible or (self._next and now < self._next):
            return
        self._next = now + CHECK_EVERY
        try:
            seen = await self._look()
        except HomeAssistantError:
            return   # the Supervisor is busy with itself, for example updating
        what, bad = wrong(seen, now), self.saved["bad"]
        if what is None:
            if bad:
                self.saved["bad"] = None
                self.care.save()
            self.care.alerts.clear("remote")
            return
        if not bad or bad["what"] != what:
            bad = self.saved["bad"] = {"what": what, "since": now.isoformat()}
            self.care.save()
        if what in AT_ONCE or now - datetime.fromisoformat(bad["since"]) >= LASTS:
            until = seen.get("key_expires")
            self.care.alerts.show("remote", "remote", what=what, day=f"{dt_util.as_local(datetime.fromisoformat(until)):%d.%m}" if what == "key" else None)


@callback
def async_setup(hass: HomeAssistant) -> None:
    for command in (ws_get, ws_do):
        websocket_api.async_register_command(hass, command)


def _remote(hass):
    entry = next(iter(hass.config_entries.async_loaded_entries(DOMAIN)), None)
    if entry is None:
        raise HomeAssistantError("The integration isn't running")
    return entry.runtime_data.care.remote


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/remote/get"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    connection.send_result(msg["id"], await _remote(hass).overview(connection.user))


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/remote/do", probatio.Required("action"): probatio.In(ACTIONS)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_do(hass, connection, msg):
    """Answers at once; remote/get says how far it is"""
    remote = _remote(hass)
    if not remote.app.possible:
        raise HomeAssistantError("Only Home Assistant's own operating system can do this")
    remote.begin(msg["action"])
    connection.send_result(msg["id"], {"doing": remote.doing})
