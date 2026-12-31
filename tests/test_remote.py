"""Reaching the home from outside (remote.py), with a stand-in for Home Assistant (fake_care.py) and for the Tailscale app."""

import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_care as F  # noqa: E402

FILES = F.load()
REMOTE = FILES["remote"]
ADDRESS = "https://home.example.ts.net"
LINK = "https://login.tailscale.com/a/"
SAYS = REMOTE.tailscale.SAID


class App:
    """The Tailscale app. `https`: whether HTTPS is on in the account; `web`: the home's web settings."""

    possible = True

    def __init__(self, web, installed=True, signed_in=True, sharing="disabled", https=True):
        self.web, self.signed_in, self.https, self.does, self.kept = web, signed_in, https, [], {}
        self.key = ""
        self.what = types.SimpleNamespace(state="started", options={"share_homeassistant": sharing, "other": 1}) if installed else None

    async def info(self):
        return self.what and types.SimpleNamespace(state=self.what.state, options=dict(self.what.options))

    async def install(self):
        self.does.append("install")
        self.what = types.SimpleNamespace(state="stopped", options={"share_homeassistant": "disabled", "other": 1})

    async def start(self):
        self.does.append("start")
        self.what.state = "started"

    async def stop(self):
        self.does.append("stop")
        self.what.state = "stopped"

    async def restart(self):
        self.does.append("restart")
        self.what.state = "started" if self.shares or self.what.options["share_homeassistant"] == "disabled" else "error"

    async def set(self, options=None, **more):
        self.kept.update(more)
        if options is not None:
            self.what.options = options

    @property
    def shares(self):
        return self.what.options["share_homeassistant"] != "disabled" and self.https and self.web.proxy

    async def log(self):
        if not self.signed_in:
            return f"visit {LINK}old1\nvisit {LINK}new2\n"
        if self.what.options["share_homeassistant"] == "disabled":
            return "started\n"
        return SAYS["shared"] if self.shares else SAYS["proxy"] if self.https else SAYS["https"]

    async def status(self, _info):
        if not self.signed_in:
            return {"Status": "NeedsLogin"}
        return {"Status": "Running", "DeviceName": "home", "TailnetName": "example.ts.net", "Profile": {"LoginName": "dana@example.com"}, "KeyExpiry": self.key, "KeyExpired": False}


class Web:
    """Home Assistant's web settings"""

    def __init__(self, proxy=False, works=True):
        self.proxy, self.works, self.pending, self.kept = proxy, works, False, False

    async def answers(self, _hass, proxy=True):
        return self.proxy or not proxy

    async def async_try(self, _hass):
        self.pending = True

    async def async_forget(self, _hass):
        self.pending = False

    async def async_keep(self, _hass):
        self.kept, self.pending = True, False
        return True

    def restarted(self):
        self.proxy = self.pending and self.works


class Remote(unittest.IsolatedAsyncioTestCase):
    def home(self, web=None, **app):
        F.Clock.now = datetime(2027, 3, 1, 12, tzinfo=F.ZONE)
        self.web = web or Web()
        self.app = App(self.web, **app)
        for change in (mock.patch.object(REMOTE.tailscale, "Tailscale", lambda _hass: self.app), mock.patch.object(REMOTE, "web_settings", self.web),
                       mock.patch.object(REMOTE, "LOOK_EVERY", 0), mock.patch.object(REMOTE, "qr", lambda text: ["1"])):
            change.start()
            self.addCleanup(change.stop)
        self.care = F.Care(FILES)
        return self.care

    async def do(self, action):
        self.care.remote.begin(action)
        await self.care.task

    async def restart(self):
        self.web.restarted()
        self.care = self.care.restart()
        self.care.remote.async_resume()
        if self.care.task:
            await self.care.task

    async def seen(self):
        return await self.care.remote.overview(user=None)

    def told(self):
        return self.care.hass.notes.get("remote", (None,))[0]

    async def test_a_home_without_the_app(self):
        self.home(installed=False, signed_in=False)
        seen = await self.seen()
        self.assertEqual((seen["app"], seen["works"], seen["doing"], seen["error"]), (None, False, None, None))
        await self.do("install")
        self.assertEqual(self.app.does, ["install", "start"])
        self.assertEqual((await self.seen())["link"], LINK + "new2")   # the older one doesn't work any more

    async def test_connecting(self):
        self.home()
        await self.do("connect")
        self.assertEqual([c[0] for c in self.care.hass.calls], ["homeassistant.restart"])
        self.assertEqual(self.app.what.options["share_homeassistant"], "disabled")   # not before Home Assistant accepts it
        self.assertEqual(self.care.remote.doing, "connect")                           # also in the start that comes now
        await self.restart()
        self.assertTrue(self.web.kept)
        self.assertEqual(self.app.what.options, {"share_homeassistant": "serve", "other": 1})
        self.assertEqual(self.app.kept, {"boot": "auto", "watchdog": True})
        self.assertEqual(self.care.hass.config.external_url, ADDRESS)
        seen = await self.seen()
        self.assertEqual((seen["works"], seen["doing"], seen["error"], seen["address"], seen["qr"]), (True, None, None, ADDRESS, ["1"]))
        await self.restart()   # the next start has nothing to do
        self.assertIsNone(self.care.task)

    async def test_settings_that_do_not_work_are_not_kept(self):
        self.home(Web(works=False))
        await self.do("connect")
        await self.restart()
        self.assertFalse(self.web.kept)
        self.assertEqual((await self.seen())["error"], {"code": "proxy", "said": None})
        self.assertEqual((self.care.remote.doing, self.app.does), (None, []))

    async def test_without_https_the_app_stays_signed_in(self):
        self.home(Web(proxy=True), https=False)
        await self.do("connect")
        seen = await self.seen()
        self.assertEqual((seen["error"]["code"], seen["app"], seen["sharing"], seen["status"]), ("https", "started", "disabled", "Running"))
        self.assertFalse(self.app.kept["watchdog"])
        self.app.https = True
        await self.do("connect")
        self.assertTrue((await self.seen())["works"])
        self.assertEqual(self.care.hass.calls, [])   # and nothing restarted

    async def test_no_restart_when_it_would_disturb(self):
        self.home()
        with mock.patch.object(self.care.guard, "holy_now", lambda _now: True, create=True):
            await self.do("connect")
        self.assertEqual(((await self.seen())["error"]["code"], self.web.pending, self.care.hass.calls), ("holy_day", False, []))
        with mock.patch.object(REMOTE.timings, "next_due", lambda _found: F.Clock.now + timedelta(minutes=5)):
            self.assertEqual((await self.seen())["why_not"], "schedule")
        self.care.hass.data[F.MANAGER] = types.SimpleNamespace(state="creating")
        self.assertEqual((await self.seen())["why_not"], "busy")

    async def test_a_refused_restart_leaves_nothing_behind(self):
        self.home()

        def refuse(_data):
            raise F.HomeAssistantError("the configuration is wrong")

        self.care.hass.answers["homeassistant.restart"] = refuse
        await self.do("connect")
        self.assertEqual((self.web.pending, self.care.remote.doing), (False, None))
        self.assertEqual((await self.seen())["error"], {"code": "connect", "said": "the configuration is wrong"})

    async def test_one_thing_at_a_time(self):
        self.home()
        self.care.remote.begin("install")
        with self.assertRaises(F.HomeAssistantError):
            self.care.remote.begin("connect")
        await self.care.task

    async def test_another_address_stays(self):
        self.home(Web(proxy=True))
        self.care.hass.config.external_url = "https://old.example.com"
        await self.do("connect")
        self.assertEqual(self.care.hass.config.external_url, "https://old.example.com")
        await self.do("stop")
        self.assertEqual(self.care.hass.config.external_url, "https://old.example.com")

    async def test_turning_it_off(self):
        self.home(Web(proxy=True))
        await self.do("connect")
        await self.do("stop")
        self.assertEqual((self.app.what.state, self.app.what.options["share_homeassistant"], self.app.kept), ("stopped", "disabled", {"boot": "manual", "watchdog": False}))
        self.assertIsNone(self.care.hass.config.external_url)
        await self.care.minutes(60, "remote", 5)
        self.assertIsNone(self.told())   # it isn't missed

    async def test_what_was_done_by_hand_counts(self):
        self.home(Web(proxy=True), sharing="serve")
        self.assertTrue((await self.seen())["works"])
        self.assertTrue(self.care.remote.saved["on"])

    async def test_told_when_it_stops_working(self):
        self.home(Web(proxy=True), sharing="serve")
        await self.seen()
        self.app.what.state = "stopped"
        await self.care.minutes(20, "remote", 5)
        self.assertIsNone(self.told())            # an update of the app looks the same
        await self.care.minutes(30, "remote", 5)
        self.assertEqual(self.told(), "The home can't be reached from outside")
        self.app.what.state = "started"
        await self.care.minutes(15, "remote", 5)
        self.assertIsNone(self.told())

    async def test_open_to_the_internet_is_told_at_once(self):
        self.home(Web(proxy=True), sharing="serve")
        await self.seen()
        self.app.what.options["share_homeassistant"] = "funnel"
        await self.care.minutes(1, "remote")
        self.assertEqual(self.told(), "The home is open to the internet")
        await self.do("connect")                  # closes it
        self.assertEqual((self.app.what.options["share_homeassistant"], self.told()), ("serve", None))

    async def test_a_key_that_ends_soon(self):
        self.home(Web(proxy=True), sharing="serve")
        self.app.key = "2027-03-10T10:00:00+00:00"
        self.assertTrue((await self.seen())["works"])
        await self.care.minutes(1, "remote")
        self.assertIn("10.03", self.care.hass.notes["remote"][1])

    async def test_who_got_in(self):
        self.home(Web(proxy=True), sharing="serve")
        at = datetime(2027, 3, 1, 8, tzinfo=timezone.utc)
        token = lambda ip, hour: types.SimpleNamespace(last_used_at=at + timedelta(hours=hour), last_used_ip=ip)   # noqa: E731
        person = types.SimpleNamespace(id="u1", name="Dana", is_active=True, system_generated=False, local_only=True,
                                       refresh_tokens={"a": token("100.101.102.103", 0), "b": token("192.0.2.7", 1), "c": token(None, 2)})
        self.care.hass.users = [person]
        seen = await self.seen()
        self.assertEqual((seen["used"], seen["local_only"], seen["two_step"]), (at.isoformat(), [{"id": "u1", "name": "Dana"}], False))


if __name__ == "__main__":
    unittest.main()
