"""Tells the owner: in Home Assistant's notifications, and on the phones that were chosen. What is said is in texts.py.

There are two sorts. A condition stays until it is over (show, clear); something that happened is told once (tell). Nothing is
sent to a phone at night or on Shabbat and holidays: it waits, and what is over by then isn't sent.
"""

from homeassistant.components import persistent_notification
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util, slugify

from . import texts
from .const import CONF_PHONES, DOMAIN

NOTIFY = "notify"
PHONE = "mobile_app_"
QUIET_FROM, QUIET_TO = 22, 7   # o'clock
KEPT = 20                      # of what was told


@callback
def dismiss_all(hass, saved):
    """When the integration is removed: nobody would say any more that they are over"""
    for key in saved.get("alerts", {}).get("open", {}):
        persistent_notification.async_dismiss(hass, f"{DOMAIN}-{key}")


class Alerts:
    def __init__(self, care):
        self.care, self.hass, self.entry = care, care.hass, care.entry
        self.saved = care.saved.setdefault("alerts", {"open": {}, "told": [], "waiting": []})

    @property
    def phones(self):
        return self.entry.options.get(CONF_PHONES, [])

    def phones_there(self):
        """[{"service", "name"}]: those with the Home Assistant app that can be sent to"""
        names = {slugify(e.data.get("device_name", "")): e.data.get("device_name") for e in self.hass.config_entries.async_entries("mobile_app")}
        services = sorted(s for s in self.hass.services.async_services_for_domain(NOTIFY) if s.startswith(PHONE))
        return [{"service": s, "name": names.get(s.removeprefix(PHONE)) or s.removeprefix(PHONE)} for s in services]

    @callback
    def async_restore(self):
        """Home Assistant forgets its notifications when it restarts"""
        for key, alert in self.saved["open"].items():
            self._notify(key, alert)

    @callback
    def show(self, key, said, push=True, **facts):
        """A condition. It is shown again only when what it says changed."""
        alert, before = self._alert(said, facts), self.saved["open"].get(key)
        if before and (before["title"], before["text"]) == (alert["title"], alert["text"]):
            return
        self.saved["open"][key] = {**alert, "at": before["at"] if before else alert["at"]}
        self._notify(key, alert)
        if push:
            self._push(key, alert)
        self.care.save()

    @callback
    def clear(self, key):
        if self.saved["open"].pop(key, None):
            self.saved["waiting"] = [w for w in self.saved["waiting"] if w["key"] != key]
            persistent_notification.async_dismiss(self.hass, f"{DOMAIN}-{key}")
            self.care.save()

    @callback
    def tell(self, key, said, push=True, **facts):
        """Something that happened"""
        alert = self._alert(said, facts)
        self.saved["told"] = [*self.saved["told"], alert][-KEPT:]
        self._notify(key, alert)
        if push:
            self._push(key, alert)
        self.care.save()

    async def async_tick(self, now):
        """Sends what waits"""
        hour = dt_util.as_local(now).hour
        if not self.saved["waiting"] or hour >= QUIET_FROM or hour < QUIET_TO or self.care.guard.holy_now(now):
            return
        waiting, self.saved["waiting"] = self.saved["waiting"], []
        self.care.save()
        for alert in waiting:
            await self.async_send(self.phones, alert["key"], alert["title"], alert["text"])

    async def async_test(self, phones):
        """Now, at any hour: someone asked for it. Returns the phones it wasn't sent to."""
        return await self.async_send(phones, "test", *texts.test(self.care.hebrew))

    async def async_send(self, phones, key, title, text):
        failed = []
        for phone in phones:
            if not self.hass.services.has_service(NOTIFY, phone):   # the app was removed from it
                failed.append(phone)
                continue
            try:
                await self.hass.services.async_call(NOTIFY, phone, {"title": title, "message": text, "data": {"tag": f"{DOMAIN}-{key}"}}, blocking=True)
            except HomeAssistantError as err:
                self.care.logger.warning("An alert couldn't be sent to %s: %s", phone, err)
                failed.append(phone)
        return failed

    def _alert(self, said, facts):
        title, text = getattr(texts, said)(self.care.hebrew, **facts)
        return {"title": title, "text": text, "at": dt_util.utcnow().isoformat()}

    def _notify(self, key, alert):
        persistent_notification.async_create(self.hass, alert["text"], alert["title"], f"{DOMAIN}-{key}")

    def _push(self, key, alert):
        """A new one takes the place of what waits under the same key"""
        self.saved["waiting"] = [w for w in self.saved["waiting"] if w["key"] != key]
        if self.phones:
            self.saved["waiting"].append({"key": key, "title": alert["title"], "text": alert["text"]})
