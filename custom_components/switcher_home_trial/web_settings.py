"""Home Assistant's own web settings: that it answers what Tailscale passes on to it, which it refuses until 127.0.0.1 is one of
its trusted proxies. Home Assistant tries new web settings for one start: unless someone confirms them within 5 minutes, it
returns to the old ones by itself and restarts again. So a mistake here can't lock anyone out for longer than that.

These are Home Assistant's internals. When they change, whatever goes wrong becomes a HomeAssistantError before anything is saved.
"""

from contextlib import contextmanager

from aiohttp import ClientError, ClientTimeout

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

HERE = "127.0.0.1"
SOMEONE = "100.64.0.9"   # an address as Tailscale gives them
NOT_SETTINGS = ("created_at", "error", "error_message")
ANSWERS = ClientTimeout(total=10)   # seconds


@contextmanager
def _internals():
    try:
        yield
    except HomeAssistantError:
        raise
    except Exception as err:
        raise HomeAssistantError(f"Home Assistant's web settings: {type(err).__name__}: {err}") from err


async def answers(hass, proxy=True):
    """Whether Home Assistant answers, asked as Tailscale does or directly"""
    api = hass.config.api
    url = f"{'https' if api.use_ssl else 'http'}://{HERE}:{api.port}/manifest.json"
    try:
        async with async_get_clientsession(hass, verify_ssl=False).get(
                url, headers={"X-Forwarded-For": SOMEONE} if proxy else {}, timeout=ANSWERS) as response:
            return response.status == 200
    except (ClientError, TimeoutError):
        return False


async def _store(hass):
    from homeassistant.components.http.config import async_get_and_load_store

    return await async_get_and_load_store(hass)


async def async_try(hass):
    """For the next start. Everything else stays as it is."""
    with _internals():
        from homeassistant.components.http.config import HTTP_STORAGE_SCHEMA

        store = await _store(hass)
        if store.pending and not store.pending.get("error"):
            raise HomeAssistantError("Other web settings are being tried now")
        config = {key: value for key, value in store.stable.items() if key not in NOT_SETTINGS}
        proxies = config.get("trusted_proxies") or []
        await store.async_set_pending(HTTP_STORAGE_SCHEMA({
            **config, "use_x_forwarded_for": True, "trusted_proxies": [*proxies, *([] if f"{HERE}/32" in proxies else [HERE])]}))


async def async_forget(hass):
    """When Home Assistant didn't restart after all: otherwise its next start would try them"""
    with _internals():
        await (await _store(hass)).async_set_pending(None)


async def async_keep(hass):
    """Confirms what is being tried. False when this start isn't the one that tries it."""
    with _internals():
        store = await _store(hass)
        if store.active_config_type != "pending":
            return False
        await store.async_promote_pending()
        return True
