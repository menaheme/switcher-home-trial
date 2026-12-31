"""Talks to the Tailscale app of Home Assistant's app store, through the Supervisor: whether it is there, its settings, its log,
and what Tailscale itself says. Only Home Assistant's own operating system has a Supervisor, so all of its code is imported
where it is used. What to do with the app is in remote.py.
"""

import re
from contextlib import contextmanager

from aiohttp import ClientError, ClientTimeout

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.hassio import is_hassio

SLUG = "a0d7b954_tailscale"
SHARE = "share_homeassistant"          # the app's option, and its values
PRIVATE, PUBLIC, NOT_SHARED = "serve", "funnel", "disabled"
STARTED, STOPPED, FAILED = "started", "stopped", "error"   # the Supervisor's words
LOG_LINES = 3000
ANSWERS = ClientTimeout(total=10)      # seconds
SIGN_IN = re.compile(r"https://login\.tailscale\.com/a/\w+")
SAID = {                               # in the log: what the app stops for, and that it shares
    "https": "Tailscale's HTTPS support is disabled",
    "proxy": "Unable to connect to Home Assistant as reverse proxy",
    "shared": "Available within your tailnet",
}


@contextmanager
def _supervisor():
    from aiohasupervisor import SupervisorError

    try:
        yield
    except (SupervisorError, ClientError, TimeoutError) as err:
        raise HomeAssistantError(str(err) or type(err).__name__) from err


def sign_in_link(log):
    """The newest one: an older one doesn't work any more"""
    return next(iter(reversed(SIGN_IN.findall(log))), None)


def said(log, what):
    return SAID[what] in log


class Tailscale:
    def __init__(self, hass):
        self.hass, self._session = hass, None

    @property
    def possible(self):
        return is_hassio(self.hass)

    @property
    def _client(self):
        from homeassistant.components.hassio.handler import get_supervisor_client

        return get_supervisor_client(self.hass)

    async def info(self):
        """The Supervisor's, or None when the app isn't installed"""
        from aiohasupervisor import SupervisorNotFoundError

        with _supervisor():
            try:
                return await self._client.addons.addon_info(SLUG)
            except SupervisorNotFoundError:
                return None

    async def install(self):
        with _supervisor():
            await self._client.store.install_addon(SLUG)   # answers when it is installed

    async def start(self):
        with _supervisor():
            await self._client.addons.start_addon(SLUG)

    async def stop(self):
        with _supervisor():
            await self._client.addons.stop_addon(SLUG)

    async def restart(self):
        with _supervisor():
            await self._client.addons.restart_addon(SLUG)

    async def set(self, options=None, **more):
        """`options` are the app's own and replace all of them; `more` is what the Supervisor does with it: boot, watchdog"""
        from aiohasupervisor.models import AddonBoot, AddonsOptions

        if "boot" in more:
            more["boot"] = AddonBoot(more["boot"])
        with _supervisor():
            await self._client.addons.set_addon_options(SLUG, AddonsOptions(**more, **({} if options is None else {"config": options})))

    async def log(self):
        """Since the app last started"""
        from aiohasupervisor.models import LogsOptions

        with _supervisor():
            lines = await self._client.addons.addon_logs(SLUG, LogsOptions(lines=LOG_LINES, no_colors=True), latest=True, read_timeout=10)
            return "\n".join([line async for line in lines])

    async def status(self, info):
        """What Tailscale says about this machine, as the app's own page gets it; {} while it doesn't answer"""
        for _ in range(2):   # a session of that page lasts some minutes
            if self._session is None:
                self._session = await self._new_session()
            answer = await self._ask(f"/ingress/{info.ingress_entry.rsplit('/', 1)[-1]}/api/data")
            if answer is not None:
                return answer
            self._session = None
        return {}

    async def _new_session(self):
        from aiohasupervisor.models import CreateSessionOptions

        owner = next(user for user in await self.hass.auth.async_get_users() if user.is_owner)   # it is given only to a user
        with _supervisor():
            return await self._client.ingress.create_session(CreateSessionOptions(user_id=owner.id))

    async def _ask(self, path):
        from homeassistant.components.hassio.handler import get_supervisor_connection

        supervisor = get_supervisor_connection(self.hass)
        try:
            async with supervisor.session.get(supervisor.base_url.with_path(path), headers=supervisor.auth_headers,
                                              cookies={"ingress_session": self._session}, timeout=ANSWERS) as response:
                answer = await response.json() if response.status == 200 else None
        except (ClientError, TimeoutError, ValueError):
            return None
        return answer if isinstance(answer, dict) else None
