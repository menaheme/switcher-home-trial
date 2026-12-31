"""Made-up homes for the page tests, in the form Home Assistant gives a page: states, entities, devices, areas."""

PRODUCT, SWITCHER = "switcher_home_trial", "switcher_kis"


class Home:
    def __init__(self, language="he"):
        self.language = language
        self.states, self.entities, self.devices, self.areas = {}, {}, {}, {}
        self.config = {"version": "2026.12.4", "components": ["scheduler", "marketplace", "logbook"], "time_zone": "Asia/Jerusalem", "country": "IL",
                       "latitude": 31, "longitude": 35}
        for entity_id, state, more in (("sensor.day_type", "shabbat", {"attributes": {"tomorrow": "regular"}}), ("select.today", "auto", {}),
                                       ("calendar.holidays", "off", {}), ("binary_sensor.guard_on_duty", "off", {})):   # the tests' day is a Saturday
            self.entity(entity_id, PRODUCT, state, entity_id, device="days", translation_key=entity_id.split(".")[1], **more)
        self.entity("conversation.home", PRODUCT, "unknown", self.t("בית Switcher", "Switcher home"), translation_key="voice")
        self.entity("sun.sun", "sun", "above_horizon", "Sun", attributes={"next_rising": "2027-03-07T04:01:00+00:00", "next_setting": "2027-03-06T15:43:00+00:00"})

    def t(self, he, en):
        return he if self.language == "he" else en

    def room(self, area, he, en):
        self.areas[area] = {"area_id": area, "name": self.t(he, en)}
        return area

    def entity(self, entity_id, platform, state, friendly_name, device=None, area=None, **more):
        """`name`: the entity's own, which its device's main one doesn't have. Its state's name starts with the device's."""
        if device and more.get("name"):
            friendly_name = f"{self.devices[device]['name']} {more['name']}"
        attributes = {"friendly_name": friendly_name, **more.pop("attributes", {})}
        self.states[entity_id] = {"entity_id": entity_id, "state": state, "attributes": attributes}
        self.entities[entity_id] = {"entity_id": entity_id, "platform": platform, "device_id": device, "area_id": area, **more}
        return entity_id

    def device(self, key, model, area=None, name=None):
        self.devices[key] = {"id": key, "model": model, "name": name or f"Switcher {key}", "name_by_user": None, "area_id": area}
        return key

    def light(self, key, name, area=None, state="off", **more):
        self.device(key, "Switcher Light SL01", area, name)
        return self.entity(f"light.{key}", SWITCHER, state, name, device=key, **more)

    def ac(self, key, name, area=None, state="off", ready=True):
        """`ready`: set up in the product, which then has a switch on the same device."""
        self.device(key, "Switcher Breeze", area, name)
        self.entity(f"climate.{key}", SWITCHER, state, name, device=key, attributes={"temperature": 23, "fan_mode": "low", "current_temperature": 26})
        self.entity(f"switch.{key}_child_lock", SWITCHER, "off", f"{name} lock", device=key, entity_category="config")
        if ready:
            self.entity(f"switch.{key}", PRODUCT, "off" if state == "off" else "on", name, device=key,
                        attributes={"on_mode": "cool", "on_temperature": 24, "on_fan": "auto"})
        return f"climate.{key}"

    def thermometer(self, key, name, area=None, degrees="21", device=False, **parts):
        """`parts`: its humidity and its battery. With a device, only that has the name and the room, and each entity says what it measures."""
        if device:
            self.device(key, "Thermometer", area, name)
        units = {"temperature": "°C", "humidity": "%", "battery": "%"}
        words = {"temperature": self.t("טמפרטורה", "Temperature"), "humidity": self.t("לחות", "Humidity"), "battery": self.t("סוללה", "Battery")}
        for kind, value in {"temperature": degrees, **parts}.items():
            more = {"device": key, "name": words[kind]} if device else {"area": area, "name": f"{name} {words[kind]}"}
            if kind == "battery":
                more["entity_category"] = "diagnostic"
            self.entity(f"sensor.{key}_{kind}", "other_brand", value, f"{name} {words[kind]}", attributes={"device_class": kind, "unit_of_measurement": units[kind]}, **more)
        return f"sensor.{key}_temperature"

    def group(self, entity_id, platform, name, members, area=None):
        return self.entity(entity_id, platform, "off", name, area=area, attributes={"entity_id": members}, config_entry_id=f"entry_{entity_id}")

    def world(self):
        return {"states": self.states, "entities": self.entities, "devices": self.devices, "areas": self.areas, "language": self.language,
                "config": self.config}


def empty(language="he"):
    home = Home(language)
    home.room("study", "חדר עבודה", "Study")
    return home


def one_light(language="he"):
    home = empty(language)
    home.light("study_lamp", home.t("מנורה", "Lamp"), "study")
    return home


def lights_only(language="he"):
    home = one_light(language)
    home.room("garden", "גינה", "Garden")
    path = home.light("garden_path", home.t("שביל", "Path"), "garden", state="on")
    wall = home.light("garden_wall", home.t("קיר", "Wall"), "garden")
    home.light("spare", home.t("רזרבה", "Spare"))   # no room yet
    home.light("wall_repeat", "Repeats another light", "garden", hidden=True)
    home.group("light.garden_all", "group", home.t("כל הגינה", "All garden"), [path, wall], area="garden")
    home.group("light.other_brand", "group", "Another brand's lights", ["light.not_a_switcher"])
    home.entity("light.not_a_switcher", "hue", "on", "Another brand", area="garden")
    return home


ROOMS = [("attic", "עליית גג", "Attic"), ("cellar", "מרתף", "Cellar"), ("garden", "גינה", "Garden"), ("laundry", "חדר כביסה", "Laundry"),
         ("library", "ספרייה", "Library"), ("nursery", "חדר תינוקות", "Nursery"), ("studio", "סטודיו", "Studio"), ("study", "חדר עבודה", "Study"),
         ("workshop", "סדנה", "Workshop"), ("guest", "חדר אורחים", "Guests")]


def big(language="he"):
    """10 rooms, 8 ACs of which one isn't set up, two AC groups, a boiler, a plug and a shutter."""
    home = Home(language)
    lights, acs = [], []
    for n, (area, he, en) in enumerate(ROOMS):
        name = home.t(he, en)
        home.room(area, he, en)
        lights.append(home.light(f"{area}_lamp", home.t("מנורה", "Lamp"), area, state="on" if n % 3 == 0 else "off"))
        if n < 8:
            acs.append(home.ac(f"{area}_ac", home.t(f"מזגן {name}", f"{name} AC"), area, state="cool" if n == 1 else "off", ready=n != 7))
    home.group("light.all_lamps", "group", home.t("כל המנורות", "All lamps"), lights)
    home.group("switch.upper_acs", PRODUCT, home.t("מזגנים למעלה", "Upper ACs"), acs[:3])
    home.group("switch.lower_acs", PRODUCT, home.t("מזגנים למטה", "Lower ACs"), acs[3:7])
    home.entity("select.season", PRODUCT, "cool", "AC season", translation_key="season")
    home.device("heater", "Switcher Touch", "cellar")
    home.entity("switch.heater", SWITCHER, "off", home.t("דוד", "Boiler"), device="heater")
    home.entity("switch.heater_timed", PRODUCT, "off", home.t("דוד עם טיימר", "Boiler with timer"), device="heater", attributes={"off_after_minutes": 60})
    home.device("iron", "Switcher Power Plug", "laundry")
    home.entity("switch.iron", SWITCHER, "off", home.t("שקע", "Plug"), device="iron")
    home.device("shade", "Switcher Runner S11", "studio")
    home.entity("cover.shade", SWITCHER, "closed", home.t("תריס", "Shutter"), device="shade")
    home.entity("light.shade_spot", SWITCHER, "off", home.t("ספוט", "Spot"), device="shade", area="library",
                name=home.t("ספוט", "Spot"))   # its own room wins
    home.entity("sensor.heater_power", SWITCHER, "0", "Power", device="heater", attributes={"device_class": "power", "unit_of_measurement": "W"})
    home.entity("sensor.heater_off_at", SWITCHER, "unknown", "Turns off at", device="heater", translation_key="shutdown_time")
    return home


def measured(language="he"):
    """The big home with thermometers, and what was chosen for each: rooms, one of which has nothing else, a fridge, a freezer and a tank"""
    home = big(language)
    home.room("hall", "מסדרון", "Hallway")
    chosen = {
        home.thermometer("attic_clock", home.t("שעון", "Clock"), "attic", "23.44", device=True, humidity="48.4", battery="71"): "room",
        home.thermometer("cellar_clock", home.t("שעון", "Clock"), "cellar", "24.1", humidity="51", battery="14"): "room",       # an AC that is on
        home.thermometer("garden_clock", home.t("שעון", "Clock"), "garden", "unavailable", battery="80"): "room",
        home.thermometer("hall_clock", home.t("שעון", "Clock"), "hall", "19"): "room",
        home.thermometer("fridge", home.t("מקרר", "Fridge"), "laundry", "9.6", battery="55"): "fridge",
        home.thermometer("freezer", home.t("מקפיא", "Freezer"), "laundry", "-18.5"): "freezer",
        home.thermometer("tank", home.t("דוד", "Boiler"), "laundry", "60"): "none"}
    return home, chosen


FRESH_ROOMS = [("סלון", "Living room"), ("מטבח", "Kitchen"), ("חדר הורים", "Parents' room"), ("חדר ילדים", "Kids' room"), ("חדר עבודה", "Study"),
               ("חדר אורחים", "Guest room"), ("פינת אוכל", "Dining room"), ("חדר שינה", "Bedroom"), ("מרפסת", "Balcony"), ("מסדרון", "Hallway")]


def fresh(language="he", rooms=10, acs=8):
    """Switcher was just added: names from the app, no rooms, no groups. Two lights and up to one AC per room."""
    home = Home(language)
    for n, (he, en) in enumerate(FRESH_ROOMS[:rooms]):
        room = home.t(he, en)
        home.light(f"a{n}", home.t(f"מנורה {room}", f"{room} lamp"))
        home.light(f"b{n}", home.t(f"קיר {room}", f"{room} wall"))
        if n < acs:
            home.ac(f"c{n}", home.t(f"מזגן {room}", f"{room} AC"))
    if acs:
        home.entity("select.season", PRODUCT, "cool", "AC season", translation_key="season")
    return home
