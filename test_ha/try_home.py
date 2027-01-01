"""Tries the ACs, the boiler, the lamps, speaking, schedules, the guard and updates in a running, new test Home Assistant that has the made-up Switcher (pack.py) and the
Scheduler component. Run it inside Home Assistant's container:

    docker exec -i <container> python3 - < test_ha/try_home.py

It creates the first user, adds the integrations, and checks every command the made-up devices received. Exits with 1 if a check failed.
Never run it on a Home Assistant that controls a home.
"""

import asyncio
import json
import os
import re
import secrets
import sys
import tempfile
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiohttp

BASE = "http://127.0.0.1:8123"
CONFIG = "/config"
PRODUCT, SWITCHER = "switcher_home_trial", "switcher_kis"
# The made-up Switcher's device IDs, by remote: ten lights come first, and three other devices before the last two ACs
ID = {remote: f"fa{n:04x}" for n, remote in enumerate(
    ["ELEC7001", "BUSH0001", "FUJI7001", "DAIK7001", "AUX07001", "KEREN", "FUJITSU_ASU18RLF_FL", "MITS7004", *[None] * 3, "ELEC7019", "ELEC7022"], 11)
    if remote}
UNUSABLE = {"BUSH0001": "ac_no_on", "KEREN": "ac_no_off", "FUJITSU_ASU18RLF_FL": "ac_no_off", "MITS7004": "ac_no_codes"}
USABLE = [remote for remote in ID if remote not in UNUSABLE]
COOLS_ONLY = "ELEC7019"
BOILER = "fa0013"
LAMP, ITS_SECOND_SWITCH = "fa0001", "fa0002"
SETUP = f"{PRODUCT}/setup"
PAGES = {"switcher-home": "home", "switcher-home-timings": "timings", "switcher-home-setup": "setup"}
FOR_ADMINISTRATORS = ["switcher-home-setup"]
CONFIRMED = ["made-up device 1", "made-up device 2"]
PHONE = "mobile_app_made_up"
STOPPED = "Timings that stopped working"   # an alert's title (texts.py)
failed = []


def check(what, got, want=True):
    good = got == want
    print("ok    " if good else "FAILED", what, "" if good else f"\n         got  {got!r}\n         want {want!r}", flush=True)
    if not good:
        failed.append(what)


async def until(what, test, seconds=120):
    end = time.monotonic() + seconds
    while True:
        try:
            if result := await test():
                return result
        except aiohttp.ClientError:   # not started yet
            pass
        if time.monotonic() > end:
            sys.exit(f"gave up waiting: {what}")
        await asyncio.sleep(1)


def log():
    """What the made-up devices noted so far."""
    path = os.path.join(CONFIG, "made_up_switcher.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file]


class HomeAssistant:
    def __init__(self, session):
        self.session, self.token = session, None

    async def http(self, path, data=None, form=False, method=None):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        body = {} if data is None else {"data" if form else "json": data}
        async with self.session.request(method or ("GET" if data is None else "POST"), BASE + path, headers=headers, **body) as r:
            if r.status >= 400:
                return {"http_error": r.status, "text": await r.text()}
            return await r.json()

    async def ws(self, **command):
        async with self.session.ws_connect(BASE + "/api/websocket", max_msg_size=0) as ws:
            await ws.receive_json()
            await ws.send_json({"type": "auth", "access_token": self.token})
            await ws.receive_json()
            await ws.send_json({"id": 1, **command})
            answer = await ws.receive_json()
            return answer["result"] if answer["success"] else {"error": answer["error"]["message"]}

    async def call(self, action, entity_id=None, **data):
        """The error's text, or None."""
        domain, service = action.split(".")
        target = {"target": {"entity_id": entity_id}} if entity_id else {}
        return (await self.ws(type="call_service", domain=domain, service=service, service_data=data, **target)).get("error")

    async def state(self, entity_id):
        return await self.http(f"/api/states/{entity_id}")

    async def running(self):
        return (await self.http("/api/config")).get("state") == "RUNNING"

    async def restart(self):
        async def stopped():
            try:
                return not await self.running()
            except aiohttp.ClientError:
                return True

        try:
            await self.http("/api/services/homeassistant/restart", {})
        except aiohttp.ClientError:   # it hangs up without an answer
            pass
        await until("the stop", stopped)
        await until("the start", self.running)

    async def errors(self):
        """What Home Assistant logged as an error about this integration, and what it will stop supporting (helpers.frame)."""
        def ours(e):
            if e["name"].endswith("helpers.frame"):
                return PRODUCT in str(e["message"])
            if e["level"] not in ("ERROR", "CRITICAL"):
                return False
            # a message names it for a refused action too, which is no fault; a traceback in one has its folder
            return PRODUCT in f"{e['name']} {e['source']} {e['exception']}" or f"custom_components/{PRODUCT}/" in str(e["message"])

        return [e["message"] for e in await self.ws(type="system_log/list") if ours(e)]

    async def first_user(self):
        client = BASE + "/"
        await until("onboarding", lambda: self.http("/api/onboarding"))
        user = {"client_id": client, "name": "Tester", "username": "tester", "password": secrets.token_urlsafe(18), "language": "en"}
        code = (await self.http("/api/onboarding/users", user))["auth_code"]
        tokens = await self.http("/auth/token", {"client_id": client, "grant_type": "authorization_code", "code": code}, form=True)
        self.token = tokens["access_token"]
        for step in ("core_config", "analytics"):
            await self.http(f"/api/onboarding/{step}", {})
        await self.http("/api/onboarding/integration", {"client_id": client, "redirect_uri": client})

    async def add(self, integration):
        flow = await self.http("/api/config/config_entries/flow", {"handler": integration})
        if flow.get("type") == "form":
            flow = await self.http(f"/api/config/config_entries/flow/{flow['flow_id']}", {})
        check(f"{integration} is added", flow.get("type"), "create_entry")

    async def options(self, *answers):
        """Opens the options, gives these answers in turn, and returns the last step."""
        entry = next(e for e in await self.ws(type="config_entries/get") if e["domain"] == PRODUCT)
        step = await self.http("/api/config/config_entries/options/flow", {"handler": entry["entry_id"]})
        flow = f"/api/config/config_entries/options/flow/{step['flow_id']}"
        for answer in answers:
            step = await self.http(flow, answer)
        if "http_error" in step or step["type"] == "form":
            await self.http(flow, method="DELETE")
        return step


class Acs:
    def __init__(self, ha):
        self.ha, self.switch, self.climate, self.season = ha, {}, {}, None

    async def find(self):
        entities = await self.ha.ws(type="config/entity_registry/list")
        by_id = {e["unique_id"]: e["entity_id"] for e in entities if e["platform"] == PRODUCT}
        self.switch = {remote: by_id[i] for remote, i in ID.items() if i in by_id}
        self.climate = {remote: e["entity_id"] for remote, i in ID.items() for e in entities
                        if e["platform"] == SWITCHER and e["entity_id"].startswith("climate.") and e["unique_id"].startswith(f"{i}-")}
        self.season = next((e for i, e in by_id.items() if i.endswith("-season")), None)
        return len(self.switch) == len(USABLE) and self.season and (await self.ha.state(self.season))["state"] in ("cool", "heat")

    def received(self):
        """Every IR code so far: (remote, its names in the remote's codes)."""
        remote = {i: r for r, i in ID.items()}
        return [(remote[e["id"]], e["keys"]) for e in log() if e["what"] == "ir"]

    async def codes(self, what, action, entity_id, want, error=None, **data):
        """Calls the action and checks the codes that arrived ({remote: name without on_}), and the error. One code each; "off" is sent twice."""
        before = len(self.received())
        text = await self.ha.call(action, entity_id, **data)
        await asyncio.sleep(1.5)
        new = self.received()[before:]
        got = {}
        for remote, keys in new:
            names = {re.sub("^on_", "", key) for key in keys}
            got.setdefault(remote, []).append(want.get(remote) if want.get(remote) in names else sorted(names))
        check(what, got, {remote: [name] * (2 if name == "off" else 1) for remote, name in want.items()})
        if error:
            check(f"{what}: says why", bool(text and error in text) or text, True)
        else:
            check(f"{what}: no error", text, None)

    async def on_means(self, remote):
        attributes = (await self.ha.state(self.switch[remote]))["attributes"]
        return tuple(attributes.get(f"on_{key}") for key in ("mode", "temperature", "fan"))


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as session:
        ha = HomeAssistant(session)
        acs = Acs(ha)
        await ha.first_user()
        await until("the start", ha.running)
        await ha.add(SWITCHER)
        await ha.add(PRODUCT)
        first = (await ha.ws(type="frontend/get_system_data", key="core"))["value"] or {}
        check("Home Assistant opens with the home page", first.get("default_panel"), "switcher-home")
        await until("the AC switches", acs.find, 30)
        check("a switch for each AC that can be controlled", sorted(acs.switch), sorted(USABLE))
        await repairs(ha, "a repair issue for each AC that can't")
        await one_ac(acs)
        await season(ha, acs)
        await settings(ha, acs)
        group = await groups(ha, acs)
        await boiler(ha)
        await linked(ha)
        await panels(ha, True, "the pages are in the sidebar")
        await setup_page(ha, acs)
        await find_lamp(ha)
        await until("the AC switches after the Switcher integration was disabled", lambda: usable(ha, acs), 60)
        await acs.codes("an AC after that", "switch.turn_off", acs.switch["FUJI7001"], {"FUJI7001": "off"})
        await rooms_and_names(ha)
        await not_for_others(ha)
        await speaking(ha, acs)
        await phone(ha)
        await updates(ha)
        await daytime(ha)
        gone = await days(ha)
        renamed = await schedules(ha, acs)
        await guard(ha, renamed)

        await ha.call("select.select_option", acs.season, option="heat")
        check("no errors in the log", await ha.errors(), [])
        await ha.ws(type="frontend/set_system_data", key="core", value={"kept": "yes"})    # someone goes back to its own page
        await ha.restart()
        await until("the AC switches after a restart", acs.find, 60)
        await cared_after_a_restart(ha)
        check("the season survives a restart", (await ha.state(acs.season))["state"], "heat")
        check("an AC's settings survive a restart", await acs.on_means("ELEC7001"), ("heat", 21, "low"))
        await repairs(ha, "the repair issues are there after a restart")
        await acs.codes("the group after a restart", "switch.turn_on", group, {"ELEC7001": "ah21_f1", "FUJI7001": "ah23_f0", "ELEC7022": "ah23_f0"})
        await acs.codes("the group goes off", "switch.turn_off", group, {"ELEC7001": "off", "FUJI7001": "off", "ELEC7022": "off"})

        await boiler_command(ha, "the boiler's time survives a restart", "turn_on", [("on", 3600)])
        await boiler_command(ha, "and it goes off", "turn_off", [("off", 0)])
        known = await ha.ws(type=f"{SETUP}/get")
        check("what the setup page remembers survives a restart", (known["devices"], known["skipped"], known["acs"][acs.climate["ELEC7001"]]["checked"]),
              (CONFIRMED, ["acs"], {"on": True, "off": False}))
        check("what someone chose for today survives a restart", await day(ha), ("shabbat_eve", "shabbat", True))
        check("a holiday that was removed stays away", gone in {e["uid"] for e in await holidays(ha)}, False)
        await back_after_a_restart(ha, renamed)
        await web_settings()
        await removed(ha)
        check("no errors in the log after a restart", await ha.errors(), [])


async def repairs(ha, what):
    issues = (await ha.ws(type="repairs/list_issues"))["issues"]
    got = {i["issue_id"]: (i["translation_key"], i["translation_placeholders"]["remote"]) for i in issues if i["domain"] == PRODUCT}
    devices = {i[1]: d["id"] for d in await ha.ws(type="config/device_registry/list") for i in d["identifiers"] if i[0] == SWITCHER}
    check(what, got, {f"ac-{devices.get(ID[remote])}": (key, remote) for remote, key in UNUSABLE.items()})


async def one_ac(acs):
    for remote, switch in acs.switch.items():
        check(f"{remote}: what on means", await acs.on_means(remote), ("cool", 24, "auto"))
        await acs.codes(f"{remote} on", "switch.turn_on", switch, {remote: "ar24_f0"})
        check(f"{remote} is on", (await acs.ha.state(switch))["state"], "on")
        await acs.codes(f"{remote} off", "switch.turn_off", switch, {remote: "off"})
        check(f"{remote} is off", (await acs.ha.state(switch))["state"], "off")
    ac, action = acs.switch["ELEC7001"], f"{PRODUCT}.turn_on_with"
    await acs.codes("on with settings", action, ac, {"ELEC7001": "ah22_f1"}, mode="heat", temperature=22, fan="low")
    await acs.codes("changed while on", action, ac, {"ELEC7001": "ar20_f0"}, temperature=20)
    await acs.codes("a temperature in dry is refused", action, ac, {}, "no temperature", mode="dry", temperature=24)
    await acs.codes("40 degrees are refused", action, ac, {}, "temperature", temperature=40)
    await acs.codes("heating with an AC that only cools is refused", action, acs.switch[COOLS_ONLY], {}, "no codes for heat", mode="heat")
    await acs.codes("off again", "switch.turn_off", ac, {"ELEC7001": "off"})


async def season(ha, acs):
    await acs.codes("the season sends nothing", "select.select_option", acs.season, {}, option="heat")
    check("the season is heating", (await ha.state(acs.season))["state"], "heat")
    check("on means heating", await acs.on_means("FUJI7001"), ("heat", 23, "auto"))
    await acs.codes("on in the heating season", "switch.turn_on", acs.switch["FUJI7001"], {"FUJI7001": "ah23_f0"})
    await acs.codes("off in the heating season", "switch.turn_off", acs.switch["FUJI7001"], {"FUJI7001": "off"})
    check("an AC that only cools has no on in it", await acs.on_means(COOLS_ONLY), (None, None, None))
    await acs.codes("and isn't turned on", "switch.turn_on", acs.switch[COOLS_ONLY], {}, "no codes for heat")
    await ha.call("select.select_option", acs.season, option="cool")


async def settings(ha, acs):
    menu = {"next_step_id": "ac"}
    step = await ha.options(menu)
    listed = {o["value"] for o in step["data_schema"][0]["selector"]["select"]["options"]}
    check("the form lists the ACs that can be controlled", listed, {ID[remote] for remote in USABLE})
    step = await ha.options(menu, {"ac": ID[COOLS_ONLY]})
    check("a form without heating", "heat" in {f["name"] for f in step["data_schema"]}, False)
    step = await ha.options(menu, {"ac": ID["ELEC7001"]})
    fields = {f["name"]: f.get("default") for f in step["data_schema"]}
    check("the form's values", {k: fields.get(k) for k in ("mode", "cool", "heat", "fan")}, {"mode": "season", "cool": 24, "heat": 23, "fan": "auto"})
    chosen = {**fields, "cool": 26, "heat": 21, "fan": "low"}
    step = await ha.options(menu, {"ac": ID["ELEC7001"]}, chosen)
    check("the settings are saved", step.get("type"), "create_entry")
    await asyncio.sleep(3)   # it reloads
    await until("the AC switches after a reload", acs.find, 30)
    check("what on means now", await acs.on_means("ELEC7001"), ("cool", 26, "low"))
    check("another AC keeps its own", await acs.on_means("FUJI7001"), ("cool", 24, "auto"))
    await acs.codes("on with its own settings", "switch.turn_on", acs.switch["ELEC7001"], {"ELEC7001": "ar26_f1"})
    await acs.codes("and off", "switch.turn_off", acs.switch["ELEC7001"], {"ELEC7001": "off"})


async def groups(ha, acs):
    async def save(**group):
        return await ha.ws(type=f"{SETUP}/group", **group)

    async def shown(entity_id):
        attributes = (await ha.state(entity_id)).get("attributes", {})
        return attributes.get("friendly_name"), attributes.get("entity_id")

    members = [acs.climate[remote] for remote in ("ELEC7001", "FUJI7001", "ELEC7022")]
    for what, entity_id, error in (("an AC that can't be controlled", [*members, acs.climate["KEREN"]], "can be controlled"),
                                   ("a light", [await light_of(ha, LAMP)], "can be controlled"), ("nothing", [], "needs a name and an AC")):
        text = (await save(name="Upstairs", entity_id=entity_id)).get("error")
        check(f"no group of {what}", bool(text and error in text) or text, True)
    group = (await save(name="Upstairs", entity_id=members[:2])).get("entity_id")
    check("the group is there as soon as it's answered", await shown(group), ("Upstairs", members[:2]))
    check("other ACs are put in it, and it's the same entity", await save(group=group, entity_id=members), {"entity_id": group})
    check("it holds them", await shown(group), ("Upstairs", members))
    second = (await save(name="Upstairs", entity_id=members[:1])).get("entity_id")
    check("another group may have the same name", (second not in (None, group), await shown(second)), (True, ("Upstairs", members[:1])))
    await ha.ws(type="config/entity_registry/update", entity_id=group, name="Top floor")
    check("the second is removed", await save(group=second, entity_id=[]), {"entity_id": None})
    left = {e["entity_id"] for e in await ha.ws(type="config/entity_registry/list")}
    check("with its entity, and the first stays", (second in left, group in left), (False, True))
    check("under its new name", await shown(group), ("Top floor", members))
    text = (await save(group=acs.switch["ELEC7001"], entity_id=members)).get("error")
    check("an AC isn't a group", bool(text and "isn't an AC group" in text) or text, True)
    await until("the AC switches after a reload", acs.find, 30)
    await acs.codes("the group: each its own settings", "switch.turn_on", group, {"ELEC7001": "ar26_f1", "FUJI7001": "ar24_f0", "ELEC7022": "ar24_f0"})
    await acs.codes("the group with settings", f"{PRODUCT}.turn_on_with", group, {"ELEC7001": "ah21_f3", "FUJI7001": "ah21_f3", "ELEC7022": "ah21_f3"},
                    mode="heat", temperature=21, fan="high")
    await acs.codes("the group off", "switch.turn_off", group, {"ELEC7001": "off", "FUJI7001": "off", "ELEC7022": "off"})
    return group


async def boiler_switches(ha):
    """The product's switch, and Home Assistant's own."""
    entities = [e for e in await ha.ws(type="config/entity_registry/list")
                if e["entity_id"].startswith("switch.") and e["unique_id"].startswith(BOILER)]
    return [next((e["entity_id"] for e in entities if e["platform"] == platform), None) for platform in (PRODUCT, SWITCHER)]


async def boiler_command(ha, what, action, want, error=None, domain="switch", **data):
    """Checks what the made-up boiler received: on or off, and the seconds until it turns itself off."""
    switch, own = await boiler_switches(ha)
    before = len(log())
    text = await ha.call(f"{domain}.{action}", switch, **data)
    await asyncio.sleep(1.5)
    check(what, [(e["state"], e.get("seconds")) for e in log()[before:] if e["id"] == BOILER], want)
    if error:
        check(f"{what}: says why", bool(text and error in text) or text, True)
    else:
        check(f"{what}: no error", text, None)
        check(f"{what}: both switches show it", [(await ha.state(i))["state"] for i in (switch, own)], [want[-1][0]] * 2)


async def boiler(ha):
    switch, own = await boiler_switches(ha)
    check("the boiler has a switch here", bool(switch and own))
    await boiler_command(ha, "the boiler on, with a time to go off", "turn_on", [("on", 9000)])
    await boiler_command(ha, "on again: its time starts anew", "turn_on", [("on", 9000)])
    await boiler_command(ha, "the boiler off", "turn_off", [("off", 0)])
    await boiler_command(ha, "an AC's settings aren't for a boiler", "turn_on_with", [], "does not support", domain=PRODUCT, mode="cool")

    menu = {"next_step_id": "boiler"}
    step = await ha.options(menu)
    check("one boiler: its form at once", (step.get("step_id"), [f.get("default") for f in step["data_schema"]]), ("boiler_settings", [150]))
    step = await ha.options(menu, {"minutes": 200})
    check("no more than 150 minutes", step.get("http_error"), 400)
    step = await ha.options(menu, {"minutes": 60})
    check("the boiler's time is saved", step.get("type"), "create_entry")
    await until("the boiler after a reload", lambda: shows(ha, switch, off_after_minutes=60), 30)
    await boiler_command(ha, "on for an hour", "turn_on", [("on", 3600)])
    await boiler_command(ha, "and off", "turn_off", [("off", 0)])

    await ha.ws(type="config/entity_registry/update", entity_id=own, disabled_by="user")
    await asyncio.sleep(1)
    await boiler_command(ha, "nothing is sent without Home Assistant's own switch", "turn_on", [], "disabled or not connected")
    await ha.ws(type="config/entity_registry/update", entity_id=own, disabled_by=None)
    ha.enabled_at = time.time()
    entry = next(e for e in await ha.ws(type="config_entries/get") if e["domain"] == SWITCHER)
    await ha.http(f"/api/config/config_entries/entry/{entry['entry_id']}/reload", {})
    await until("Home Assistant's own switch", lambda: shows(ha, own), 30)
    await boiler_command(ha, "on after the Switcher integration was reloaded", "turn_on", [("on", 3600)])
    await boiler_command(ha, "and off again", "turn_off", [("off", 0)])


async def shows(ha, entity_id, **attributes):
    state = await ha.state(entity_id)
    return state.get("state") in ("on", "off") and attributes.items() <= state["attributes"].items()


async def linked(ha):
    async def hidden():
        return [e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["hidden_by"]]

    menu = {"next_step_id": "linked"}
    step = await ha.options(menu)
    lights = [o["value"] for o in step["data_schema"][0]["selector"]["select"]["options"]]
    check("the form lists the Switcher lights", len(lights), 12)
    step = await ha.options(menu, {"entity_id": [lights[3]]})
    check("the second switch is saved", step.get("type"), "create_entry")
    check("it is hidden, and nothing else", await hidden(), [lights[3]])
    check("it still works", (await ha.state(lights[3])).get("state"), "off")
    step = await ha.options(menu)
    check("the form shows what is hidden", step["data_schema"][0].get("description"), {"suggested_value": [lights[3]]})
    await ha.options(menu, {"entity_id": []})
    check("it can be shown again", await hidden(), [])
    await ha.options(menu, {"entity_id": [lights[3]]})
    await ha.options(menu, {})   # a form may leave out an empty list
    check("also when the form sends no list", await hidden(), [])


async def panels(ha, there, what):
    found = {path: panel for path, panel in (await ha.ws(type="get_panels")).items() if path in PAGES}
    check(what, sorted(found), sorted(PAGES) if there else [])
    check("only the setup page is for administrators", [path for path in found if found[path]["require_admin"]], FOR_ADMINISTRATORS if there else [])
    if not found:
        return
    version = (await ha.ws(type=f"{PRODUCT}/home"))["version"]
    for path, panel in found.items():
        page, custom = PAGES[path], panel["config"]["_panel_custom"]
        check(f"{page}: from a path with the version it is told", custom["module_url"], f"/{PRODUCT}/{version}/{page}.js")
        async with ha.session.get(BASE + custom["module_url"]) as r:
            check(f"{page}: its page is served", (r.status, f"switcher-home-trial-{page}" in await r.text(), custom["name"]), (200, True, f"switcher-home-trial-{page}"))


async def setup_page(ha, acs):
    known = await ha.ws(type=f"{SETUP}/get")
    check("nothing was confirmed yet", (known["loaded"], known["devices"], known["skipped"], known["live"]), (True, [], [], []))
    check("the ACs that can't be controlled", {r: f"ac_{known['acs'][i]['unusable']}" for r, i in acs.climate.items() if known["acs"][i]["unusable"]},
          {r: why for r, why in UNUSABLE.items() if why != "ac_no_codes"})
    names = {d["id"]: d["identifiers"] for d in await ha.ws(type="config/device_registry/list")}
    check("and the one without codes, which has no entity", [names.get(i) for i in known["without_codes"]], [[[SWITCHER, ID["MITS7004"]]]])
    check("another temperature to check with", {r: known["acs"][acs.climate[r]]["other_temperature"] for r in USABLE},
          {r: 24 if r == "ELEC7001" else 22 for r in USABLE})   # that one is set to 26
    ac = acs.climate["ELEC7001"]
    await ha.ws(type=f"{SETUP}/save", devices=CONFIRMED)
    await ha.ws(type=f"{SETUP}/save", skipped=["acs"])
    await ha.ws(type=f"{SETUP}/save", live=CONFIRMED[:1])
    known = await ha.ws(type=f"{SETUP}/save", ac={"entity_id": ac, "checked": {"on": True, "off": False}})
    check("each is saved, and the others stay", (known["devices"], known["skipped"], known["live"], known["acs"][ac]["checked"]), (CONFIRMED, ["acs"], CONFIRMED[:1], {"on": True, "off": False}))
    text = (await ha.ws(type=f"{SETUP}/save", ac={"entity_id": "light.no_such", "checked": {}})).get("error")
    check("a check of something else is refused", text, "Not a Switcher device")
    check("the backup's settings are where the page reads them", (await ha.ws(type="backup/config/info"))["config"]["schedule"]["recurrence"], "never")
    config = await ha.ws(type="get_config")
    check("reaching it from outside isn't possible without a Supervisor", await ha.ws(type=f"{PRODUCT}/remote/get"), {"supported": False})
    check("and nothing is tried", (await ha.ws(type=f"{PRODUCT}/remote/do", action="install")).get("error"), "Only Home Assistant's own operating system can do this")
    check("and the home's own", [key for key in ("version", "components", "time_zone", "country", "latitude", "longitude") if key not in config], [])


async def light_of(ha, device_id):
    return next(e["entity_id"] for e in await ha.ws(type="config/entity_registry/list")
                if e["platform"] == SWITCHER and e["entity_id"].startswith("light.") and e["unique_id"].startswith(device_id))


async def find_lamp(ha):
    lamp, second = await light_of(ha, LAMP), await light_of(ha, ITS_SECOND_SWITCH)
    # Home Assistant reloads an integration 30 seconds after one of its entities is enabled again, as boiler() did
    await asyncio.sleep(max(0, ha.enabled_at + 33 - time.time()))
    before = len(log())
    first, busy = await asyncio.gather(ha.ws(type=f"{SETUP}/flash", entity_id=lamp), later(2, ha.ws(type=f"{SETUP}/flash", entity_id=second)))
    check("the lamp's second switch is found", first, {"also": [second]})
    check("one light at a time", busy.get("error"), "Another light is being switched")
    sent = [e for e in log()[before:] if e["what"] == "command"]
    check("only that lamp was switched, on and off", [(e["id"], e["value"]) for e in sent], [(LAMP, "01"), (LAMP, "00")])
    check("with 10 seconds between", len(sent) == 2 and 9.5 < sent[1]["at"] - sent[0]["at"] < 13)
    check("it is as it was", [(await ha.state(i))["state"] for i in (lamp, second)], ["off", "off"])
    check("it is turned on", await ha.call("light.turn_on", lamp), None)
    await asyncio.sleep(1)
    check("and it is on", (await ha.state(lamp))["state"], "on")
    before, start = len(log()), time.time()
    check("a lamp that is on", await ha.ws(type=f"{SETUP}/flash", entity_id=lamp), {"also": [second]})
    sent = [e for e in log()[before:] if e["what"] == "command"]
    check("goes off and on again", [(e["id"], e["value"]) for e in sent], [(LAMP, "00"), (LAMP, "01")])
    check("it wasn't switched right after it went on", len(sent) == 2 and sent[0]["at"] - start > 7)
    await ha.call("light.turn_off", lamp)

    before = len(log())
    await asyncio.gather(ha.ws(type=f"{SETUP}/flash", entity_id=lamp), disconnect(ha, 18, 5))   # it's off for 10 seconds first, then on for 10
    sent = [e for e in log()[before:] if e["what"] == "command"]
    check("a lamp that disconnects is switched back once it's there again", [(e["id"], e["value"]) for e in sent], [(LAMP, "01"), (LAMP, "00")])
    check("after it disconnected", len(sent) == 2 and sent[1]["at"] - sent[0]["at"] > 11)
    text = (await ha.ws(type=f"{SETUP}/flash", entity_id="light.no_such")).get("error")
    check("only a Switcher light", bool(text and "isn't a Switcher light" in text) or text, True)


async def disconnect(ha, after, seconds):
    """The whole Switcher integration."""
    entry = next(e["entry_id"] for e in await ha.ws(type="config_entries/get") if e["domain"] == SWITCHER)
    await asyncio.sleep(after)
    await ha.ws(type="config_entries/disable", entry_id=entry, disabled_by="user")
    await asyncio.sleep(seconds)
    await ha.ws(type="config_entries/disable", entry_id=entry, disabled_by=None)


async def usable(ha, acs):
    return all([(await ha.state(switch) or {}).get("state") in ("on", "off") for switch in acs.switch.values()])


async def later(seconds, work):
    await asyncio.sleep(seconds)
    return await work


async def rooms_and_names(ha):
    """What the page does itself (setup-actions.js), with the same commands."""
    room = await ha.ws(type="config/area_registry/create", name="Made-up room")
    check("a room is created", room.get("area_id") in {a["area_id"] for a in await ha.ws(type="config/area_registry/list")})
    lights = [await light_of(ha, "fa0003"), await light_of(ha, "fa0004")]
    entity = next(e for e in await ha.ws(type="config/entity_registry/list") if e["entity_id"] == lights[0])
    await ha.ws(type="config/device_registry/update", device_id=entity["device_id"], name_by_user="Renamed", area_id=room["area_id"])
    check("a light is called what its device is", (await ha.state(lights[0]))["attributes"]["friendly_name"], "Renamed")

    async def aliases(entity_id):
        return (await ha.ws(type="config/entity_registry/get", entity_id=entity_id))["aliases"]

    async def room_aliases():
        return sorted(next(a["aliases"] for a in await ha.ws(type="config/area_registry/list") if a["area_id"] == room["area_id"]))

    before = await aliases(lights[0])
    await ha.ws(type="config/area_registry/update", area_id=room["area_id"], aliases=["Den", "מאורה"])
    await ha.ws(type=f"{SETUP}/save", names={lights[0]: "שם שני"}, rooms={room["area_id"]: "חדר שני"})
    home = await ha.ws(type=f"{PRODUCT}/home")
    check("a second name is kept as an alias", await aliases(lights[0]), [*before, "שם שני"])
    check("and a room's, next to its others", await room_aliases(), ["Den", "חדר שני"])
    check("the pages are told", (home["names"].get(lights[0]), home["rooms"].get(room["area_id"])), ("שם שני", "חדר שני"))
    await ha.ws(type=f"{SETUP}/save", names={lights[0]: ""}, rooms={room["area_id"]: ""})
    home = await ha.ws(type=f"{PRODUCT}/home")
    check("an empty one is forgotten", (await aliases(lights[0]), await room_aliases()), (before, ["Den"]))
    check("there too", (lights[0] in home["names"], room["area_id"] in home["rooms"]), (False, False))

    flow = "/api/config/config_entries/flow"
    step = await ha.http(flow, {"handler": "group"})
    check("a group's form starts with a menu", (step.get("type"), "light" in step.get("menu_options", [])), ("menu", True))
    step = await ha.http(f"{flow}/{step['flow_id']}", {"next_step_id": "light"})
    check("then a form", step.get("type"), "form")
    step = await ha.http(f"{flow}/{step['flow_id']}", {"name": "Made-up lights", "entities": lights, "hide_members": False, "all": False})
    check("the group is created", step.get("type"), "create_entry")

    async def group():
        return next((e for e in await ha.ws(type="config/entity_registry/list") if e["config_entry_id"] == step["result"]["entry_id"]), None)

    entity = await until("the group's entity", group, 10)
    answer = await ha.ws(type="config/entity_registry/update", entity_id=entity["entity_id"], area_id=room["area_id"])
    check("it is put in the room", answer["entity_entry"]["area_id"], room["area_id"])
    check("it holds the lights", (await ha.state(entity["entity_id"]))["attributes"]["entity_id"], lights)

    # Other lights in it: its form opens at once, with what it is set to
    async def hidden(entity_id):
        return next(e["hidden_by"] for e in await ha.ws(type="config/entity_registry/list") if e["entity_id"] == entity_id)

    async def holds(members):
        return (await ha.state(entity["entity_id"])).get("attributes", {}).get("entity_id") == members

    await ha.ws(type="config/entity_registry/update", entity_id=lights[0], hidden_by="user")
    options = "/api/config/config_entries/options/flow"
    form = await ha.http(options, {"handler": entity["config_entry_id"]})
    now = {f["name"]: f.get("description", {}).get("suggested_value", f.get("default")) for f in form["data_schema"]}
    check("the group's form shows what it is set to", now, {"entities": lights, "hide_members": False, "all": False})
    members = [lights[0], await light_of(ha, "fa0005")]
    form = await ha.http(f"{options}/{form['flow_id']}", {**now, "entities": members})
    check("the change is saved", form.get("type"), "create_entry")
    check("the same entity holds the other lights", bool(await until("the group's change", lambda: holds(members), 10)))
    check("saving it shows a hidden light, so the page hides it again", await hidden(lights[0]), None)
    await ha.ws(type="config/entity_registry/update", entity_id=entity["entity_id"], name="Other lights")
    check("it is renamed", (await ha.state(entity["entity_id"]))["attributes"]["friendly_name"], "Other lights")
    check("and removed", await ha.http(f"/api/config/config_entries/entry/{entity['config_entry_id']}", method="DELETE"), {"require_restart": False})
    check("with its entity", await group(), None)


async def someone(ha, name, group):
    """Another user, of this group, logged in"""
    client, password = BASE + "/", secrets.token_urlsafe(18)
    user = (await ha.ws(type="config/auth/create", name=name, group_ids=[group]))["user"]
    await ha.ws(type="config/auth_provider/homeassistant/create", user_id=user["id"], username=name, password=password)
    step = await ha.http("/auth/login_flow", {"client_id": client, "handler": ["homeassistant", None], "redirect_uri": client})
    step = await ha.http(f"/auth/login_flow/{step['flow_id']}", {"client_id": client, "username": name, "password": password})
    other = HomeAssistant(ha.session)
    other.token = (await other.http("/auth/token", {"client_id": client, "grant_type": "authorization_code", "code": step["result"]}, form=True))["access_token"]
    return other


async def not_for_others(ha):
    """Someone who isn't an administrator has the home and timings pages, and gets none of the setup page's commands."""
    guest = await someone(ha, "guest", "system-users")
    check("the guest is let in", (await guest.ws(type="auth/current_user")).get("is_admin"), False)
    for command, data in (("get", {}), ("save", {"devices": []}), ("flash", {"entity_id": await light_of(ha, LAMP)}), ("group", {"entity_id": []})):
        check(f"but not to {command}", (await guest.ws(type=f"{SETUP}/{command}", **data)).get("error"), "Unauthorized")
    for command, data in (("get", {}), ("save", {"guard": "off"}), ("test", {"phones": []})):
        check(f"nor to {command} what looks after the home", (await guest.ws(type=f"{PRODUCT}/care/{command}", **data)).get("error"), "Unauthorized")
    for command, data in (("get", {}), ("do", {"action": "stop"})):
        check(f"nor to {command} what reaches it from outside", (await guest.ws(type=f"{PRODUCT}/remote/{command}", **data)).get("error"), "Unauthorized")
    check("the guest has the other pages", sorted(path for path in await guest.ws(type="get_panels") if path in PAGES), sorted(set(PAGES) - set(FOR_ADMINISTRATORS)))
    known = await guest.ws(type=f"{PRODUCT}/home")
    check("and what they ask", known, await ha.ws(type=f"{PRODUCT}/home"))
    ac = next(e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["platform"] == PRODUCT and e["unique_id"] == ID["ELEC7001"])
    check("an AC's choices", {mode: (min(has["temperatures"], default=None), max(has["temperatures"], default=None)) for mode, has in known["acs"][ac].items() if mode in ("cool", "dry")},
          {"cool": (16, 30), "dry": (None, None)})
    check("each AC and no group", len(known["acs"]), len(USABLE))
    check("the coming days", ({"shabbat_eve", "shabbat", "holiday_eve", "holiday"} >= set(known["days"].values()), len(known["days"]) > 100), (True, True))


async def say(ha, text, conversation=None, language="he"):
    """As the home page sends it (talk.js): what is answered, whether that is a question, and the conversation's ID"""
    agent = next(e for e in (await ha.ws(type="get_states")) if e["entity_id"].startswith("conversation.") and e["entity_id"] != "conversation.home_assistant")["entity_id"]
    answer = await ha.ws(type="conversation/process", text=text, language=language, agent_id=agent, **({"conversation_id": conversation} if conversation else {}))
    if "error" in answer:
        return answer["error"], None, None
    return answer["response"]["speech"].get("plain", {}).get("speech"), answer["continue_conversation"], answer["conversation_id"]


async def speaking(ha, acs):
    """Whole sentences, up to what the made-up devices received. What sentences mean is tested without Home Assistant (test_voice_rules.py)."""
    light, ac = await light_of(ha, "fa0005"), acs.climate["ELEC7001"]
    lamp, its_name = [(await ha.state(i))["attributes"]["friendly_name"] for i in (light, ac)]

    async def did(what, text, want, answer, who=ha):
        before = len(log())
        said, _, _ = await say(who, text)
        await asyncio.sleep(1.5)
        check(f"said: {what}", [(e["id"], e.get("state") or e.get("value"), *([e["seconds"]] if "seconds" in e else [])) for e in log()[before:]], want)
        check(f"said: {what}: the answer", bool(said and answer in said) or said, True)

    async def ac_did(what, text, name, conversation=None):
        before = len(acs.received())
        said, question, talk = await say(ha, text, conversation)
        await asyncio.sleep(1.5)
        got = [(remote, name in {re.sub("^on_", "", key) for key in keys}) for remote, keys in acs.received()[before:]]
        check(f"said: {what}", set(got), {("ELEC7001", True)} if name else set())
        return said, question, talk

    await did("a light on", f"תדליק את {lamp}", [("fa0005", "01")], "הדלקתי")
    check("it is on", (await ha.state(light))["state"], "on")
    await did("which are on", "אילו אורות דולקים?", [], lamp)
    await did("a light off", f"תכבה את {lamp}", [("fa0005", "00")], "כיביתי")
    said, _, _ = await ac_did("an AC with settings", f"{its_name} על 22 חימום מאוורר חלש", "ah22_f1")
    check("the answer has what was set", "22°" in (said or "") or said, True)
    await ac_did("the AC off", f"תכבה את {its_name}", "off")
    _, question, talk = await ac_did("an AC, but not which", "תדליק את המזגן", None)
    check("it asks which", question, True)
    said, question, _ = await ac_did("the answer to its question, as set for that AC", its_name, "ar26_f1", talk)
    check("that ends the question", (question, "הדלקתי" in (said or "") or said), (False, True))
    await ac_did("and off", f"תכבה את {its_name}", "off")
    await did("the boiler for half an hour", "תדליק את הדוד לחצי שעה", [(BOILER, "on", 1800)], "הדלקתי")

    async def told_off_at():
        """The times in the answer, unless they are half an hour from now"""
        said, _, _ = await say(ha, "מה מצב הדוד?")
        zone, now = ZoneInfo((await ha.ws(type="get_config"))["time_zone"]), datetime.now(ZoneInfo("UTC"))
        good = {f"{(now + timedelta(minutes=m)).astimezone(zone):%H:%M}" for m in (28, 29, 30, 31)}
        times = set(re.findall(r"\d\d:\d\d", said))
        return times - good, bool(times)

    wrong, _ = await told_off_at()
    check("the time from before isn't told", wrong, set())
    await asyncio.sleep(12)      # the Switcher has said its own by then
    check("and then the time is", await told_off_at(), (set(), True))
    await did("when it goes off", "מתי הדוד נכבה?", [], "Scheduler")
    await did("the boiler for longer than it may", "תדליק את הדוד לשעתיים", [(BOILER, "on", 3600)], "הכי הרבה")
    await did("the boiler off", "תכבה את הדוד", [(BOILER, "off", 0)], "כיביתי")
    # A light of a double switch, named and given its device's room (update() in setup-actions.js)
    entities = await ha.ws(type="config/entity_registry/list")
    second = next(e for e in entities if e["platform"] == SWITCHER and e["entity_id"].startswith("light.") and e["unique_id"].endswith("-1"))
    area = await ha.ws(type="config/area_registry/create", name="מרפסת")
    await ha.ws(type="config/entity_registry/update", entity_id=second["entity_id"], name="ספוט", area_id=area["area_id"])
    check("its state's name still starts with its device's", (await ha.state(second["entity_id"]))["attributes"]["friendly_name"].endswith(" ספוט"))
    for verb, done in (("תדליק", "הדלקתי"), ("תכבה", "כיביתי")):
        said, _, _ = await say(ha, f"{verb} את ספוט")
        await asyncio.sleep(1.5)
        check(f"said: {done}: its own name alone", (done in (said or ""), "ספוט" in (said or ""), "תריס" in (said or "")) if said else said, (True, True, False))
    await ha.ws(type="config/entity_registry/update", entity_id=second["entity_id"], name=None, area_id=None)
    await ha.ws(type="config/area_registry/delete", area_id=area["area_id"])
    reader = await someone(ha, "reader", "system-read-only")
    for what, text in (("a light", f"תדליק את {lamp}"), ("the boiler", "תדליק את הדוד"), ("an AC", f"תדליק את {its_name}")):
        await did(f"{what}, by someone who may only look", text, [], "לא הצלחתי", who=reader)
    _, _, talk = await say(ha, "תדליק את המזגן")
    for what, conversation in (("", None), (", also instead of a reply in Hebrew", talk)):
        said, question, _ = await say(ha, "what time is it", conversation, language="en")
        check(f"Home Assistant's own assistant gets the rest{what}", (any(c.isdigit() for c in said or "") or said, question), (True, False))
    room = await ha.ws(type="config/area_registry/create", name="מחסן")
    await did("a light in a room without one", "תדליק את האור במחסן", [], 'לא מצאתי אור ב"מחסן"')
    await ha.ws(type="config/area_registry/delete", area_id=room["area_id"])

    async def hidden():
        return [e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["options"].get("conversation", {}).get("should_expose") is False]

    check("the AC isn't hidden from Home Assistant's assistant at first", ac in await hidden(), False)
    await ha.ws(type="homeassistant/expose_entity", assistants=["conversation"], entity_ids=[ac], should_expose=False)
    check("and is, once the setup page hides it", ac in await hidden(), True)
    await did("the AC is still known here", f"האם {its_name} דולק?", [], "כבוי")


async def care(ha, **choices):
    """The overview that the setup page's step about looking after the home shows, after these choices."""
    return await ha.ws(type=f"{PRODUCT}/care/{'save' if choices else 'get'}", **choices)


def alerts():
    """The titles of what the phone got."""
    return [e["title"] for e in log() if e["what"] == "alert"]


async def phone(ha):
    seen = await care(ha)
    check("at first the guard only watches, updates are only told about, and no phone is chosen", (seen["guard"]["choice"], seen["updates"]["choice"], seen["phones"]["chosen"]),
          ("watch", "tell", []))
    check("the phone is found", seen["phones"]["there"], [{"service": PHONE, "name": "made_up"}])
    check("it is chosen", (await care(ha, phones=[PHONE]))["phones"]["chosen"], [PHONE])
    measures = {"sensor.made_up_fridge": "fridge"}   # it never reports, so no alert comes of it
    check("what a thermometer measures is kept", (await care(ha, sensors=measures))["sensors"], measures)
    check("the home page is told", (await ha.ws(type=f"{PRODUCT}/home"))["sensors"], measures)
    check("it can't be just anything", "error" in await care(ha, sensors={"sensor.made_up_fridge": "oven"}))
    check("a test is sent to it, and it says which one is gone", await ha.ws(type=f"{PRODUCT}/care/test", phones=[PHONE, "mobile_app_gone"]), {"failed": ["mobile_app_gone"]})
    check("the phone got it", alerts(), ["A test"])


async def move(ha, offset):
    """The home to a place where it is this many hours later than UTC, and the sun sets at about 18:00."""
    await ha.ws(type="config/core/update", time_zone=f"Etc/GMT{-offset:+d}", latitude=0, longitude=max(-180, min(180, 15 * offset)))
    today = await until("the choice for today", lambda: entity(ha, "today"), 30)
    await ha.call("select.select_option", today, option="auto")   # the days are looked at again


async def entity(ha, key):
    """The entity ID of one of the integration's own, once it is there."""
    found = next((e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["platform"] == PRODUCT and e["unique_id"].endswith(f"-{key}")), None)
    return found if found and (await ha.state(found)).get("state") not in (None, "unavailable") else None


async def updates(ha):
    """At night, with an update that was first seen a month ago."""
    hour = datetime.now(ZoneInfo("UTC")).hour
    await move(ha, 3 - hour if 3 - hour >= -12 else 27 - hour)
    await ha.ws(type="backup/config/update", create_backup={"agent_ids": ["backup.local"]})
    check("updates are installed at night", (await care(ha, updates="install"))["updates"]["choice"], "install")
    entry = next(e["entry_id"] for e in await ha.ws(type="config_entries/get") if e["domain"] == PRODUCT)
    await ha.ws(type="config_entries/disable", entry_id=entry, disabled_by="user")
    path, since = os.path.join(CONFIG, ".storage", f"{PRODUCT}.care"), (datetime.now(ZoneInfo("UTC")) - timedelta(days=30)).isoformat()
    with open(path, encoding="utf-8") as file:
        stored = json.load(file)
    stored["data"]["updates"]["seen"]["card"] = {"version": "4.1.0", "since": since, "series": "4", "series_since": since}
    with open(path, "w", encoding="utf-8") as file:
        json.dump(stored, file)
    await ha.ws(type="config_entries/disable", entry_id=entry, disabled_by=None)
    await until("the integration", lambda: entity(ha, "today"), 30)

    zone = ZoneInfo((await ha.ws(type="get_config"))["time_zone"])
    coming = [str(datetime.now(zone).date() + timedelta(days=n)) for n in range(3)]
    kinds = (await ha.ws(type=f"{PRODUCT}/home"))["days"]
    holy = any(kinds.get(date) in ("shabbat", "holiday") for date in coming)

    async def looked():
        seen = (await care(ha))["updates"]
        return seen if (seen["why"] == "holy_day" if holy else seen["log"]) else None

    print("      a holy day is near" if holy else "      no holy day is near", flush=True)
    seen = await until("the update", looked, 330 if holy else 660)
    installed = [e["at"] for e in log() if e["what"] == "installed"]
    backups = [datetime.fromisoformat(b["date"]).timestamp() for b in (await ha.ws(type="backup/info"))["backups"]]
    if holy:
        check("nothing is installed near a holy day", (installed, backups), ([], []))
    else:
        check("the update is installed, and checked", [{k: e[k] for k in ("kind", "from", "to", "problems")} for e in seen["log"]],
              [{"kind": "card", "from": "4.0.1", "to": "4.1.0", "problems": []}])
        check("once, after one backup", (len(installed), len(backups), max(backups, default=0) < min(installed, default=0)), (1, 1, True))
        check("nothing else waits", (seen["waiting"], seen["current"]), ([], None))
    check("nobody is woken for it", alerts(), ["A test"])
    await care(ha, updates="tell")


async def daytime(ha):
    """Far from midnight, from sunset, and from the hours in which phones are left alone."""
    hour = datetime.now(ZoneInfo("UTC")).hour
    await move(ha, max(12 - hour, -6) if hour < 21 else 35 - hour)


async def guard(ha, renamed):
    """A holiday on which a lamp isn't as its schedule left it."""
    ids, zone, lamp = await day_entities(ha), ZoneInfo((await ha.ws(type="get_config"))["time_zone"]), await light_of(ha, "fa0007")
    on_duty = await entity(ha, "guard_on_duty")

    def switched():
        return [e["value"] for e in log()[before:] if e["what"] == "command" and e["id"] == "fa0007"]

    async def found():
        return [{k: f[k] for k in ("entity_id", "want", "fixed", "failed", "gave_up")} | {"over": f["to"] is not None} for f in (await care(ha))["guard"]["found"]]

    async def sensor():
        state = await ha.state(on_duty)
        return state["state"], state["attributes"]["wrong"]

    check("the guard isn't on duty on an eve at noon", await sensor(), ("off", []))
    before = len(log())
    await ha.call("select.select_option", ids["today"], option="holiday")
    at = datetime.now(zone) - timedelta(minutes=3)
    # Without seconds, as others may write it
    slot = {"start": f"{at:%H:%M}", "conditions": [{"entity_id": ids["day_type"], "match_type": "is", "value": "holiday"}], "condition_type": "or",
            "actions": [{"service": "light.turn_on", "entity_id": lamp}]}
    await ha.http("/api/scheduler/add", {"name": "On holidays", "weekdays": ["daily"], "repeat_type": "repeat", "timeslots": [slot]})
    wrong = {"entity_id": lamp, "want": "on", "fixed": 0, "failed": 0, "gave_up": False, "over": False}
    await until("the guard", found, 240)
    check("the guard sees that the lamp is off", await found(), [wrong])
    check("it is on duty", await sensor(), ("on", [lamp]))
    check("it keeps only what has a schedule for holidays", (await care(ha))["guard"]["kept"], [lamp])
    check("watching, it switches nothing", switched(), [])

    await care(ha, guard="keep")

    async def over():
        return all(f["over"] for f in await found())

    await until("the correction", over, 240)
    check("then it corrects it", await found(), [{**wrong, "fixed": 1, "over": True}])
    check("with one command", (switched(), (await ha.state(lamp))["state"]), (["01"], "on"))
    await diagnostics(ha)
    schedule = next(s["schedule_id"] for s in await ha.ws(type="scheduler") if s.get("schedule_id") not in (None, renamed))
    await ha.http("/api/scheduler/remove", {"schedule_id": schedule})

    async def stopped():
        return next((a for a in (await care(ha))["alerts"]["open"] if a["title"] == STOPPED), None)

    alert = await until("the alert about the renamed schedule", stopped, 420)
    # Until it is loaded again the Scheduler lists it by its old name, so that is what the pages show too
    check("the schedule that stopped is named as the pages show it", alert["text"].splitlines()[1:], ["- Old name"])
    await asyncio.sleep(65)
    check("on a holiday the phone is left alone", alerts(), ["A test"])
    await ha.call("select.select_option", ids["today"], option="shabbat_eve")

    async def told():
        return STOPPED in alerts()

    await until("the phone", told, 130)
    check("after it, it gets what waited, once", alerts().count(STOPPED), 1)
    check("and the guard goes off duty", await sensor(), ("off", []))
    await ha.call("light.turn_off", lamp)


async def diagnostics(ha):
    """The file for someone who helps: what is wrong is in it, and nothing says whose home it is."""
    entry = next(e["entry_id"] for e in await ha.ws(type="config_entries/get") if e["domain"] == PRODUCT)
    file = await ha.http(f"/api/diagnostics/config_entry/{entry}")
    data = file.get("data", {})
    check("the diagnostics: every device", (data.get("running"), len(data.get("devices", [])) >= len(ID)), (True, True))
    check("the ACs' remotes", sorted(d["remote"] for d in data["devices"] if "remote" in d), sorted(ID))
    check("which can't be controlled", sorted(d["remote"] for d in data["devices"] if "unusable" in d), sorted(UNUSABLE))
    found = data["guard"]["found"]
    check("what the guard found", ([f["fixed"] for f in found], [f["entity"] for f in found]), ([1], data["guard"]["kept"]))
    check("what the thermometers measure", list(data["sensors"].values()), ["fridge"])
    check("the schedules, one without its switch", sorted(s["has_switch"] for s in data["schedules"]), [False, True])
    devices = [d for d in await ha.ws(type="config/device_registry/list") if any(i[0] == SWITCHER for i in d["identifiers"])]
    entities = [e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["platform"] in (PRODUCT, SWITCHER, "scheduler")]
    private = {*entities, "sensor.made_up_fridge", *ID.values(), LAMP, "Made-up room", "Top floor", "New name", "On holidays", PHONE, "127.0.0.1",
               *(d[key] for d in devices for key in ("name", "name_by_user", "id") if d[key]), *(i[1] for d in devices for i in d["identifiers"] + d["connections"])}
    text = json.dumps(data, ensure_ascii=False)
    check("no names, IDs or addresses", [p for p in private if p in text], [])
    text = json.dumps(file["issues"], ensure_ascii=False)
    check("nor in the repair issues", [i for i in [*ID.values(), *(d["name"] for d in devices)] if i in text], [])


async def cared_after_a_restart(ha):
    async def shown():
        return STOPPED in [n["title"] for n in await ha.ws(type="persistent_notification/get")]

    check("what is wrong is shown again after a restart", await until("the notification", shown, 60))
    seen = await care(ha)
    check("the guard's choice and what it found, and the phone, survive a restart",
          (seen["guard"]["choice"], [f["fixed"] for f in seen["guard"]["found"]], seen["phones"]["chosen"]), ("keep", [1], [PHONE]))


async def day_entities(ha):
    """{key: entity ID}"""
    keys = ("day_type", "shabbat_eve", "shabbat", "holiday_eve", "holiday", "holy_day", "holy_day_eve", "holidays", "today")
    found = {e["unique_id"].rsplit("-", 1)[-1]: e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["platform"] == PRODUCT}
    return {key: found.get(key) for key in keys}


async def day(ha):
    """What today is, what tomorrow is, and whether someone chose it."""
    state = await ha.state((await day_entities(ha))["day_type"])
    return state["state"], state["attributes"]["tomorrow"], state["attributes"]["manual"]


async def holidays(ha):
    """The coming year's, asked for as the page does."""
    now = datetime.now(ZoneInfo("UTC"))
    start, end = (f"{when:%Y-%m-%dT%H:%M:%S.000Z}" for when in (now, now + timedelta(days=400)))
    return await ha.http(f"/api/calendars/{(await day_entities(ha))['holidays']}?start={start}&end={end}")


async def days(ha):
    ids = await day_entities(ha)
    check("the entities of the days", [key for key, entity_id in ids.items() if not entity_id], [])
    check("they are called what they are", (ids["day_type"], ids["holidays"]), ("sensor.shabbat_and_holidays_day_type", "calendar.shabbat_and_holidays_holidays"))
    before = await day(ha)

    async def on():
        return [key for key in ids if ids[key].startswith("binary_sensor.") and (await ha.state(ids[key]))["state"] == "on"]

    also = {"shabbat_eve": ["holy_day_eve"], "holiday_eve": ["holy_day_eve"], "shabbat": ["holy_day"], "holiday": ["holy_day"]}
    check("the sensors agree", await on(), [key for key in ids if key in [before[0], *also.get(before[0], [])] and ids[key].startswith("binary_sensor.")])
    found = await holidays(ha)
    check("the calendar holds the holidays", {e["summary"] for e in found},
          {"Passover", "Seventh day of Passover", "Shavuot", "Rosh Hashana", "Yom Kippur", "Sukkot", "Simchat Torah"})

    today = datetime.now(ZoneInfo((await ha.ws(type="get_config"))["time_zone"])).date()

    async def event(what, uid=None, first=None, **more):
        data = {} if first is None else {"event": {"dtstart": str(first), "dtend": str(first + timedelta(days=1)), "summary": "Made-up day", **more}}
        return (await ha.ws(type=f"calendar/event/{what}", entity_id=ids["holidays"], **({"uid": uid} if uid else {}), **data) or {}).get("error")

    async def made_up():
        return [e for e in await holidays(ha) if e["summary"] == "Made-up day"]

    check("a day is added", await event("create", first=today), None)
    check("today is a holiday then", ((await day(ha))[0], (await ha.state(ids["holy_day"]))["attributes"]["reason"]), ("holiday", "holiday"))
    check("and the calendar is on", (await ha.state(ids["holidays"]))["state"], "on")
    added = await made_up()
    check("it is in the calendar", [(e["start"], e["end"]) for e in added], [({"date": str(today)}, {"date": str(today + timedelta(days=1))})])
    check("it is moved to tomorrow", await event("update", added[0]["uid"], today + timedelta(days=1)), None)
    check("tomorrow is a holiday then", (await day(ha))[1], "holiday")
    text = await event("create", first=today, rrule="FREQ=WEEKLY")
    check("a repeating one is refused", bool(text and "Repeating events" in text) or text, True)
    added = await made_up()
    check("and nothing was added", len(added), 1)
    check("the day is removed", await event("delete", added[0]["uid"]), None)
    check("all is as it was", (await day(ha), await made_up()), (before, []))
    gone = found[0]["uid"]
    check("a holiday is removed", await event("delete", gone), None)
    check("and no other", [e["uid"] for e in await holidays(ha)], [e["uid"] for e in found[1:]])
    text = await event("delete", gone)
    check("it can't be removed twice", bool(text and "isn't in the calendar" in text) or text, True)

    await ha.call("select.select_option", ids["today"], option="holiday")
    check("someone says it's a holiday", (await day(ha), await on()), (("holiday", (await day(ha))[1], True), ["holiday", "holy_day"]))
    await ha.call("select.select_option", ids["today"], option="auto")
    check("and that it goes by the calendar", (await day(ha))[::2], (before[0], False))
    await ha.call("select.select_option", ids["today"], option="shabbat_eve")
    check("after an eve comes its holy day", (await day(ha), await on()), (("shabbat_eve", "shabbat", True), ["shabbat_eve", "holy_day_eve"]))
    return gone


async def schedules(ha, acs):
    """What the timings page writes, in a real Scheduler: whether it runs by the kind of day and with an AC's settings, and what a new name does to one."""
    await ha.add("scheduler")
    await asyncio.sleep(11)   # it starts working 10 seconds after it was added
    ids, zone = await day_entities(ha), ZoneInfo((await ha.ws(type="get_config"))["time_zone"])
    kind = (await day(ha))[0]
    lights = [await light_of(ha, f"fa000{n}") for n in (6, 7, 8, 9)]
    at = (datetime.now(zone) + timedelta(seconds=100)).replace(second=0, microsecond=0)

    async def add(name, service, entity_id, conditions=(), **data):
        action = {"service": service, "entity_id": entity_id, **({"service_data": data} if data else {})}
        when = {"conditions": [{"entity_id": ids["day_type"], "match_type": match, "value": value} for match, value in conditions]} if conditions else {}
        when = {**when, "condition_type": "or" if conditions[0][0] == "is" else "and"} if conditions else {}
        answer = await ha.http("/api/scheduler/add", {"name": name, "weekdays": ["daily"], "repeat_type": "repeat", "timeslots": [{"start": f"{at:%H:%M:%S}", **when, "actions": [action]}]})
        check(f"{name}: the Scheduler takes it", answer.get("success"), True)

    async def listed(name):
        return next((s for s in await ha.ws(type="scheduler") if s.get("schedule_id") and s["name"] == name), None)

    await add("Today's kind", "light.turn_on", lights[0], [("is", "holiday"), ("is", kind)])
    await add("Another kind", "light.turn_on", lights[1], [("is", next(k for k in ("shabbat", "holiday") if k != kind))])
    await add("Not on holy days", "light.turn_on", lights[2], [("not", "shabbat"), ("not", "holiday")])
    await add("An AC", f"{PRODUCT}.turn_on_with", acs.switch["ELEC7001"], mode="heat", temperature=22, fan="low")
    await add("Old name", "light.turn_on", lights[3])
    old = await until("the schedules", lambda: listed("Old name"), 10)
    check("a schedule has a switch, and it is on", (await ha.state(old["entity_id"])).get("state"), "on")
    await ha.http("/api/scheduler/edit", {"schedule_id": old["schedule_id"], "name": "New name"})
    await asyncio.sleep(2)
    stopped = [s["schedule_id"] for s in await ha.ws(type="scheduler") if s.get("schedule_id") and "http_error" in await ha.state(s["entity_id"])]
    check("after a new name it has no switch any more (so schedules.js never sends one)", stopped, [old["schedule_id"]])

    said, _, _ = await say(ha, f"מתי {(await ha.state(lights[0]))['attributes']['friendly_name']} נדלק?")
    check("said: when a light turns on", f"{at:%H:%M}" in (said or "") or said, True)

    before, codes = len(log()), len(acs.received())
    check("all were made in time", datetime.now(zone) < at)
    await asyncio.sleep(max(0, (at - datetime.now(zone)).total_seconds()) + 8)
    sent = [e["id"] for e in log()[before:] if e["what"] == "command" and e["value"] == "01"]
    check("the one for this kind of day ran", "fa0006" in sent)
    check("the one for another kind didn't", "fa0007" in sent, False)
    check("nor the one that isn't for holy days, unless today isn't one", "fa0008" in sent, kind not in ("shabbat", "holiday"))
    check("nor the one with a new name", "fa0009" in sent, False)
    got = acs.received()[codes:]
    check("the AC turned on with the schedule's settings", ([remote for remote, _ in got], any(re.sub("^on_", "", key) == "ah22_f1" for _, keys in got for key in keys)), (["ELEC7001"], True))
    await acs.codes("and off", "switch.turn_off", acs.switch["ELEC7001"], {"ELEC7001": "off"})
    await spoken_timings(ha, lights[:2], zone, ids["day_type"])
    for s in await ha.ws(type="scheduler"):
        if s.get("schedule_id") != old["schedule_id"]:
            await ha.http("/api/scheduler/remove", {"schedule_id": s["schedule_id"]})
    await asyncio.sleep(1)
    check("the others are removed", [s.get("schedule_id") for s in await ha.ws(type="scheduler")], [old["schedule_id"]])
    return old["schedule_id"]


async def spoken_timings(ha, lights, zone, day_type):
    """Saved only after a yes, and then run by the Scheduler. What sentences mean is tested without Home Assistant (test_voice_timing.py, test_voice_plan.py)."""
    name, other = [(await ha.state(light))["attributes"]["friendly_name"] for light in lights]

    async def listed():
        return {s["schedule_id"]: s for s in await ha.ws(type="scheduler") if s.get("schedule_id")}

    async def asked(what, text, reply, who=ha):
        """The schedules that were added, after this reply to what was read back"""
        before, sent = await listed(), len(log())
        said, question, talk = await say(who, text)
        check(f"said: {what}: it is read back, as a question", (question, "לשמור?" in (said or "") or said), (True, True))
        check(f"said: {what}: nothing is saved yet", await listed() == before)
        answer, question, _ = await say(who, reply, talk)
        await asyncio.sleep(2)
        check(f"said: {what}: the reply ends it", question, False)
        check(f"said: {what}: nothing is switched", log()[sent:], [])
        return [s for i, s in (await listed()).items() if i not in before], answer

    def slots(schedule):
        return [(t["start"], [a["service"] for a in t["actions"]], [(c["entity_id"], c["value"]) for c in t.get("conditions") or []]) for t in schedule["timeslots"]]

    made, answer = await asked("a timing, and then no", f"תדליק את {name} כל יום בשקיעה", "לא")
    check("after a no nothing is saved", (made, answer), ([], "בסדר, לא עשיתי כלום."))

    made, answer = await asked("every day from sunset to sunrise", f"תדליק את {name} כל יום מהשקיעה עד הזריחה", "yes")
    check("the timing by the sun is saved, and the answer stays in the question's language", ([sorted(slots(s)) for s in made], "נשמר" in (answer or "") or answer),
          ([[("sunrise+00:00:00", ["light.turn_off"], []), ("sunset+00:00:00", ["light.turn_on"], [])]], True))
    for s in made:
        state = await ha.state(s["entity_id"])
        check("it is on, and the Scheduler knows when it is next", (state["state"], len(s["timestamps"]), all(s["timestamps"])), ("on", 2, True))

    made, _ = await asked("half an hour before sunset on Shabbat eves", f"תדליק את {name} כל ערב שבת חצי שעה לפני השקיעה", "כן")
    check("the one for Shabbat eves is saved", [slots(s) for s in made], [[("sunset-00:30:00", ["light.turn_on"], [(day_type, "shabbat_eve")])]])

    said, question, talk = await say(ha, f"תעשה לי תזמון ש{name} ו{other} ידלקו כל יום בשקיעה ויכבו")
    check("said: a timing for two lights: it asks what is missing", (question, "ומתי לכבות?" in (said or "") or said), (True, True))
    before = await listed()
    said, _, _ = await say(ha, "בחצות", talk)
    check("said: a timing for two lights: both are read back", [n in (said or "") or said for n in (name, other)], [True, True])
    await say(ha, "כן", talk)
    await asyncio.sleep(2)
    made = [s for i, s in (await listed()).items() if i not in before]
    check("it is saved as one, for both", [sorted((t["start"], a["service"], a["entity_id"]) for t in s["timeslots"] for a in t["actions"]) for s in made],
          [sorted((start, f"light.turn_{do}", light) for start, do in (("00:00:00", "off"), ("sunset+00:00:00", "on")) for light in lights)])

    reader, before = await someone(ha, "timing reader", "system-read-only"), await listed()
    said, question, _ = await say(reader, f"תדליק את {name} כל יום בשקיעה")
    check("said: a timing, by someone who may only look", (question, "לא הצלחתי" in (said or "") or said, await listed() == before), (False, True, True))

    sent = len(log())
    made, _ = await asked("once, in two minutes", f"תכבה את {name} בעוד 2 דקות", "כן")
    at = datetime.combine(datetime.now(zone).date(), datetime.strptime(made[0]["timeslots"][0]["start"], "%H:%M:%S").time(), zone) if made else None
    check("the one for once is saved, for today", [(s["repeat_type"], s["start_date"] == s["end_date"] == str(at.date())) for s in made], [("single", True)])
    if made:
        await asyncio.sleep(max(0, (at - datetime.now(zone)).total_seconds()) + 8)
        check("it ran, once", [(e["id"], e["value"]) for e in log()[sent:] if e["what"] == "command"], [("fa0006", "00")])

        async def gone():
            return made[0]["schedule_id"] not in await listed()

        check("and then the Scheduler deletes it", bool(await until("the one for once to go", gone, 120)))


async def back_after_a_restart(ha, schedule_id):
    async def works():
        s = next((s for s in await ha.ws(type="scheduler") if s.get("schedule_id") == schedule_id), None)
        return s and (await ha.state(s["entity_id"])).get("state") == "on" and s["name"]

    check("the schedule with the new name works again after a restart", await until("its switch", works, 30), "New name")
    await ha.http("/api/scheduler/remove", {"schedule_id": schedule_id})


async def web_settings():
    """What remote access changes in Home Assistant's web settings, with its own code but in a folder of its own: this Home Assistant
    keeps running with the ones it has."""
    from homeassistant.core import HomeAssistant as Core

    sys.path.insert(0, CONFIG)
    from custom_components.switcher_home_trial import remote, web_settings as web

    with tempfile.TemporaryDirectory() as folder:
        hass = Core(folder)
        store = await web._store(hass)
        before = dict(store.stable)
        await web.async_try(hass)
        same = lambda config: {k: v for k, v in config.items() if k not in (*web.NOT_SETTINGS, "use_x_forwarded_for", "trusted_proxies")}   # noqa: E731
        check("Tailscale is let in from the next start", (store.pending["use_x_forwarded_for"], store.pending["trusted_proxies"]), (True, ["127.0.0.1/32"]))
        check("and nothing else changes", (same(store.pending), dict(store.stable)), (same(before), before))
        check("this start has nothing to confirm", await web.async_keep(hass), False)
        await web.async_forget(hass)
        check("and it can be taken back", store.pending, None)
        await hass.async_stop(force=True)
    code = remote.qr("https://home.example.ts.net")
    check("the code for phones", ({len(row) for row in code}, set("".join(code)), code[0].strip("0")), ({len(code)}, {"0", "1"}, ""))


async def removed(ha):
    entry = next(e["entry_id"] for e in await ha.ws(type="config_entries/get") if e["domain"] == PRODUCT)
    await panels(ha, True, "the pages are there after a restart")

    async def first_page(path):
        await ha.ws(type="frontend/set_system_data", key="core", value={"default_panel": path, "kept": "yes"})

    async def core():
        return (await ha.ws(type="frontend/get_system_data", key="core"))["value"]

    check("whoever went back to Home Assistant's own first page keeps it", await core(), {"kept": "yes"})
    await first_page("switcher-home")
    await ha.ws(type="config_entries/disable", entry_id=entry, disabled_by="user")
    await panels(ha, False, "they go when the integration is disabled")
    check("and Home Assistant opens with its own page", await core(), {"kept": "yes"})
    await first_page("map")
    await ha.ws(type="config_entries/disable", entry_id=entry, disabled_by=None)
    await panels(ha, True, "and come back")
    check("a first page that isn't of the integration stays", await core(), {"default_panel": "map", "kept": "yes"})
    await first_page("switcher-home-timings")
    stored = [os.path.join(CONFIG, ".storage", f"{PRODUCT}.{name}") for name in ("setup", "days", "care")]
    check("what it remembers is stored", [os.path.exists(path) for path in stored], [True] * 3)
    await ha.http(f"/api/config/config_entries/entry/{entry}", method="DELETE")
    await panels(ha, False, "they go when the integration is removed")
    check("and Home Assistant opens with its own page again", await core(), {"kept": "yes"})
    check("with what it remembered", [os.path.exists(path) for path in stored], [False] * 3)
    check("and its entities", [e["entity_id"] for e in await ha.ws(type="config/entity_registry/list") if e["platform"] == PRODUCT], [])


asyncio.run(main())
print(f"{len(failed)} failed")
sys.exit(bool(failed))
