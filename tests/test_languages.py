"""One language on a page: a home that is named in Hebrew on a phone in English, and the other way round (names.js, names.py)."""

import ast
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser  # noqa: E402
import homes  # noqa: E402

HOME, TIMINGS, SETUP = "switcher-home-trial-home", "switcher-home-trial-timings", "switcher-home-trial-setup"
OTHER = {"he": "en", "en": "he"}
LETTERS = {"en": re.compile("[א-ת]"), "he": re.compile("[A-Za-z]")}   # those that a page in this language doesn't have
# Names of products, and what has no Hebrew word on the page
SAME = re.compile(r"Switcher|Home Assistant|Assist|https|Scheduler|Marketplace|HACS|Tailscale|Google Play|App Store|Play Store|Google|Microsoft|Apple|GitHub|Android|iPhone|https?://\S+|Kitchen tablet|°C|\bHA\b|v?\d[\w.]*")

# Everything that is said or shown, in every element's own part too: texts, labels, hints and what is typed in fields
SEEN = """() => {
    const found = [];
    const visit = (node) => {
        if (node.nodeType === Node.TEXT_NODE) return void found.push(node.nodeValue);
        if (node.nodeType === Node.ELEMENT_NODE) {
            if (["STYLE", "SCRIPT"].includes(node.tagName)) return;
            for (const a of ["aria-label", "title", "placeholder"]) found.push(node.getAttribute(a) || "");
            if (["INPUT", "TEXTAREA"].includes(node.tagName) && !["checkbox", "radio"].includes(node.type)) found.push(node.value);
            if (node.shadowRoot) visit(node.shadowRoot);
        }
        node.childNodes.forEach(visit);
    };
    visit(document.querySelector("#app"));
    return [...new Set(found.map((t) => t.trim()).filter(Boolean))];
}"""

BOTH = [   # the same in both directions
    ("אור גינה", "Garden light"), ("מזגנים למעלה", "Upper ACs"), ("כל המנורות", "All lamps"), ("דוד עם טיימר", "Boiler with timer"),
    ("שקע אור סדנה", "Workshop light plug"), ("קבוצת אורות סדנה", "Workshop lights group"),
    ("כיבוי לילה", "Night off"), ("ערב שבת", "Shabbat eve"), ("ראש השנה א׳", "Rosh Hashana I"), ("מזגן חדר עבודה", "Study AC"),
    ("מנורה 2", "Lamp 2"), ("יום כיפור", "Yom Kippur"), ("א׳–ה׳", "Sun–Thu"), ("דוד · א׳–ה׳", "Boiler · Sun–Thu"), ("כיבוי לילה: מטבח", "Night off: Kitchen"),
]
TO_ENGLISH = [("כל הגינה", "All garden"), ("מנורה סלון", "Living room lamp"), ("תאורת הסלון", "Living room light"), ("פסח", "Passover"), ("אור מרתף ראשי", "Main basement light")]
TO_HEBREW = [("Lounge lamp", "מנורת סלון"), ("The workshop light", "אור סדנה"), ("Water heater", "דוד"), ("Pesach", "פסח")]
UNKNOWN = [("מנורת אבוקדו", True), ("Avocado lamp", False)]


class Words(browser.PageTest):
    def setUp(self):
        super().setUp()
        self.open(homes.one_light("en"))

    def translated(self, text, to_hebrew):
        return self.js("([text, he]) => P.translate(text, he)", [text, to_hebrew])

    def test_names_that_are_known(self):
        for he, en in BOTH:
            with self.subTest(he):
                self.assertEqual(self.translated(he, False), en)
                self.assertEqual(self.translated(en, True), he)
        for he, en in TO_ENGLISH:
            with self.subTest(he):
                self.assertEqual(self.translated(he, False), en)
        for en, he in TO_HEBREW:
            with self.subTest(en):
                self.assertEqual(self.translated(en, True), he)

    def test_a_name_is_translated_whole_or_not_at_all(self):
        for text, hebrew in UNKNOWN:
            with self.subTest(text):
                self.assertIsNone(self.translated(text, not hebrew))
                self.assertEqual(self.js("([l, text]) => P.inLanguage({ language: l }, text)", ["en" if hebrew else "he", text]), text)

    def test_a_second_name_comes_before_the_translation(self):
        called = "([l, name, second]) => P.inLanguage({ language: l }, name, second)"
        self.assertEqual(self.js(called, ["en", "אור גינה", "Big lamp"]), "Big lamp")
        self.assertEqual(self.js(called, ["he", "אור גינה", "Big lamp"]), "אור גינה")
        self.assertEqual(self.js(called, ["he", "Big one", "מנורה גדולה"]), "מנורה גדולה")

    def test_only_the_known_parts_of_a_timings_name(self):
        parts = "([l, text]) => P.inParts({ language: l }, text, new Map([['אבוקדו', 'Avocado']]))"
        self.assertEqual(self.js(parts, ["en", "אבוקדו · ערב שבת"]), "Avocado · Shabbat eve")
        self.assertEqual(self.js(parts, ["en", "קרמבו · ערב שבת"]), "קרמבו · Shabbat eve")


def act(entity_id, service):
    return {"service": service, "entity_id": entity_id, "service_data": {}}


def slot(at, entity_id, on=True):
    return {"start": at, "stop": None, "conditions": [], "condition_type": None, "track_conditions": False,
            "actions": [act(entity_id, f"{entity_id.split('.')[0]}.turn_{'on' if on else 'off'}")]}


def timings(home):
    """As people call them, in the home's own language"""
    def one(name, *slots, kind=None):
        when = {"conditions": [{"entity_id": "sensor.day_type", "match_type": "is", "value": kind}], "condition_type": "and"} if kind else {}
        return {"name": name, "weekdays": ["daily"], "start_date": None, "end_date": None, "repeat_type": "repeat", "enabled": True, "tags": [],
                "timeslots": [{**s, **when} for s in slots]}

    t = home.t
    return [
        one(t("כיבוי לילה", "Night off"), slot("23:00:00", "light.attic_lamp", False)),
        one(t("מנורה · א׳–ה׳", "Lamp · Sun–Thu"), slot("18:00:00", "light.garden_lamp")),
        one(t("כל המנורות · ערב שבת", "All lamps · Shabbat eve"), slot("17:00:00", "light.all_lamps"), kind="shabbat_eve"),
        one(t("דוד עם טיימר · בוקר", "Boiler with timer · Morning"), slot("06:00:00", "switch.heater_timed")),
        one(t("מזגן גינה · שבת", "Garden AC · Shabbat"), slot("10:30:00", "switch.garden_ac"), kind="shabbat"),
        one(t("Plug · Night", "שקע · לילה"), slot("22:00:00", "switch.iron")),   # made on a phone in the other language
    ]


class Pages(browser.PageTest):
    def show(self, page, home, language):
        """`home` on a phone in `language`"""
        seeds = timings(home)
        for key, he, en in (("heater", "דוד", "Boiler"), ("iron", "שקע", "Plug"), ("shade", "תריס", "Shutter")):
            home.devices[key]["name"] = home.t(he, en)
        home.language = language
        self.open(home)
        self.js("""([tag, seeds, holidays, by]) => {
            FakeHA.days = { "2027-03-06": "shabbat" };
            FakeHA.holidays = holidays.map(([summary, start, end]) => ({ summary, start: { date: start }, end: { date: end } }));
            FakeHA.logbook = [{ when: 1804320020 - 600, entity_id: "light.attic_lamp", state: "on", context_event_type: "automation_triggered", context_name: by }];
            FakeHA.seed(seeds);
            FakeHA.mount(tag);
        }""", [page, seeds, [["פסח" if language == "en" else "Passover", "2027-04-22", "2027-04-23"]], "הדלקת ערב" if language == "en" else "Evening on"])

    def at(self, data_id):
        return self.page.locator(f"[data-id='{data_id}']")

    def one_language(self, language, where):
        wrong = [text for text in self.js(SEEN) if LETTERS[language].search(SAME.sub("", text))]
        self.assertEqual(wrong, [], f"{where} in {language}")

    def everywhere(self, check):
        for language in ("en", "he"):
            with self.subTest(language):
                check(language, homes.big(OTHER[language]))

    def test_the_home_page(self):
        def check(language, home):
            self.show(HOME, home, language)
            self.page.locator(".item").first.wait_for()
            for by in ("room", "type"):
                self.at(f"by-{by}").click()
                self.one_language(language, f"home by {by}")
                self.shot(f"language-home-by-{by}-{language}")
            self.at("by-room").click()      # a lamp that is in a group has its own row there
            for entity_id in ("light.attic_lamp", "climate.garden_ac", "switch.heater", "switch.iron", "cover.shade", "light.all_lamps", "switch.upper_acs"):
                if entity_id == "light.all_lamps":
                    self.at("by-type").click()
                self.page.locator(f"[data-row='{entity_id}'] button").first.click()
                self.page.locator(".sheet").wait_for()
                self.page.wait_for_timeout(300)
                self.one_language(language, entity_id)
                if entity_id == "light.attic_lamp":
                    self.shot(f"language-sheet-{language}")
                self.page.keyboard.press("Escape")
                self.page.locator(".sheet").wait_for(state="detached")
        self.everywhere(check)

    def test_the_timings_page(self):
        def check(language, home):
            self.show(TIMINGS, home, language)
            self.page.locator("[data-row]").first.wait_for()
            self.one_language(language, "timings")
            more = self.page.locator(".texts .name").all_inner_texts()
            self.assertEqual(sorted(more), sorted(["לילה", "בוקר", "כיבוי לילה"] if language == "he" else ["Night", "Morning", "Night off"]))
            self.shot(f"language-timings-{language}")
            tabs = self.page.locator("[data-id^='tab-']")
            self.assertGreater(tabs.count(), 1)
            for n in range(tabs.count()):
                tabs.nth(n).click()
                self.one_language(language, f"tab {n}")
        self.everywhere(check)

    def test_the_setup_page(self):
        def check(language, home):
            self.show(SETUP, home, language)
            self.page.locator(f"{SETUP} h2.step").wait_for()
            steps = self.page.locator("[data-id^='step-']").evaluate_all("all => all.map((b) => b.dataset.id)")
            self.assertGreater(len(steps), 8)
            for step in steps:
                self.at(step).click()
                self.page.wait_for_timeout(200)
                if step == "step-names":   # its fields have the stored names and the second ones
                    self.shot(f"language-names-{language}")
                    continue
                self.one_language(language, step)
        self.everywhere(check)

    def test_another_language_while_a_page_is_open(self):
        for page in (HOME, TIMINGS):
            with self.subTest(page):
                self.show(page, homes.big("he"), "en")
                self.page.locator("[data-row]").first.wait_for()
                self.one_language("en", page)
                for language, room in (("he", "עליית גג"), ("en", "Attic")):
                    self.js("language => { FakeHA.world = { ...FakeHA.world, language }; FakeHA.build(); }", language)
                    self.page.get_by_text(room).first.wait_for()
                    if language == "en":
                        self.one_language("en", page)


class Sidebar(browser.PageTest):
    """Built as Home Assistant 2026.12 does: the link is inside the item, its text outside it"""
    BUILD = """() => {
        const inside = (tag, parent) => { const e = document.createElement(tag); parent.append(e); return e.attachShadow({ mode: "open" }); };
        const app = inside("home-assistant", document.body), bar = inside("ha-sidebar", inside("home-assistant-main", app));
        document.querySelector("home-assistant").hass = { language: "en" };
        for (const [href, text] of [["/switcher-home", "הבית"], ["/switcher-home-timings", "תזמונים"], ["/switcher-home-setup", "הגדרת הבית"], ["/mine", "תזמונים"]]) {
            const item = inside("ha-list-item-button", bar);
            item.innerHTML = `<a href="${href}"><slot></slot></a>`;
            item.host.innerHTML = `<span class="item-text">${text}</span>`;
        }
        window.bar = bar;
    }"""

    def shown(self, language):
        self.js("language => { document.querySelector('home-assistant').hass = { language }; dispatchEvent(new Event('location-changed')); }", language)
        self.page.wait_for_timeout(600)
        return self.js("() => [...bar.querySelectorAll('.item-text')].map((e) => e.textContent)")

    def test_the_three_pages_and_no_other(self):
        self.open(homes.one_light("en"))
        self.js(self.BUILD)
        self.assertEqual(self.shown("en"), ["Home", "Timings", "Home setup", "תזמונים"])
        self.assertEqual(self.shown("he"), ["הבית", "תזמונים", "הגדרת הבית", "תזמונים"])


class SecondNames(browser.PageTest):
    """Typed on the setup page, and shown everywhere"""

    def start(self):
        home = homes.lights_only("he")
        home.language = "en"
        self.open(home)
        self.js("tag => FakeHA.mount(tag)", SETUP)
        self.page.locator(f"{SETUP} h2.step").wait_for()
        self.at("step-names").click()

    def at(self, data_id):
        return self.page.locator(f"[data-id='{data_id}']")

    def known(self):
        return self.js("() => [FakeHA.known.names, FakeHA.known.rooms]")

    def saved(self):
        self.at("save").click()
        self.page.wait_for_function(f"!document.querySelector('{SETUP}').working.size")

    def test_of_a_device_and_of_a_room(self):
        self.start()
        field = self.at("second-light.garden_path")
        self.assertEqual((field.input_value(), field.get_attribute("placeholder")), ("", "Path"))
        field.fill("Pathway")
        self.at("second-room:garden").fill("Back garden")
        self.saved()
        self.assertEqual(self.known(), [{"light.garden_path": "Pathway"}, {"garden": "Back garden"}])
        self.js("tag => FakeHA.mount(tag)", HOME)
        self.page.locator(HOME).locator("[data-id=by-room]").click()
        self.page.locator(HOME).get_by_text("Pathway").first.wait_for()
        self.page.locator(HOME).get_by_text("Back garden").first.wait_for()

    def test_of_a_device_that_also_has_sensors(self):
        home = homes.one_light("he")
        home.device("avocado", "Switcher Breeze", "study", "מזגן אבוקדו")
        for entity_id in ("sensor.avocado_temperature", "climate.avocado", "button.avocado_assume_on"):
            home.entity(entity_id, "switcher_kis", "off", "מזגן אבוקדו", device="avocado")
        home.language = "en"
        self.open(home)
        self.js("tag => { FakeHA.known.names = { 'climate.avocado': 'Avocado AC' }; FakeHA.mount(tag); }", SETUP)
        self.page.locator(f"{SETUP} h2.step").wait_for()
        for step in ("step-devices", "step-live"):
            self.at(step).click()
            self.page.locator(SETUP).get_by_text("Avocado AC").first.wait_for()
            self.assertEqual(self.page.locator(SETUP).get_by_text("מזגן אבוקדו").count(), 0)

    def test_of_a_device_with_a_code_name(self):
        home = homes.one_light("he")
        home.device("avocado", "Switcher Light SL01", "study", "Switcher Light_0000")
        home.entity("light.avocado", "switcher_kis", "off", "אור אבוקדו", device="avocado")
        self.open(home)
        self.js("tag => { FakeHA.known.names = { 'light.avocado': 'Avocado light' }; FakeHA.mount(tag); }", SETUP)
        self.page.locator(f"{SETUP} h2.step").wait_for()
        self.at("step-devices").click()
        self.page.locator(SETUP).get_by_text("Switcher Light_0000").first.wait_for()
        self.assertEqual(self.page.locator(SETUP).get_by_text("Avocado light").count(), 0)

    def test_the_names_themselves_stay(self):
        self.start()
        self.at("second-light.garden_path").fill("Pathway")
        self.saved()
        self.assertEqual(self.js("() => P.nameOf(FakeHA.hass, 'light.garden_path')"), "שביל")

    def test_an_empty_one_is_forgotten(self):
        self.start()
        self.at("second-light.garden_path").fill("Pathway")
        self.saved()
        self.at("second-light.garden_path").fill("")
        self.saved()
        self.assertEqual(self.known(), [{}, {}])

    def test_one_in_the_same_language_is_refused(self):
        self.start()
        self.at("second-light.garden_path").fill("דרך")
        self.at("second-room:garden").fill("חצר")
        self.saved()
        self.assertEqual(self.known(), [{}, {}])
        self.assertEqual(self.page.locator("[data-row='light.garden_path'] [role=alert], [data-row='room:garden'] [role=alert]").count(), 2)


class Aliases(unittest.TestCase):
    """names.py without Home Assistant: how the second name is chosen among aliases, and replaced"""

    @classmethod
    def setUpClass(cls):
        path = os.path.join(browser.ROOT, "custom_components", "switcher_home_trial", "names.py")
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        tree.body = [n for n in tree.body if isinstance(n, ast.Assign) or getattr(n, "name", "") in ("is_hebrew", "second_of", "replaced")]
        cls.names = {"re": re}
        exec(compile(tree, path, "exec"), cls.names)  # noqa: S102

    def test_the_first_in_the_other_language(self):
        marker = object()
        for name, aliases, want in (
            ("אור", [marker, "מנורה", "Light", "Lamp"], "Light"), ("Light", [marker, "Lamp", "אור"], "אור"),
            ("אור", [marker], None), ("אור", [], None), ("אור", ["12"], None),
        ):
            with self.subTest(name=name, aliases=aliases[1:]):
                self.assertEqual(self.names["second_of"](name, aliases), want)

    def test_only_it_is_replaced(self):
        marker = object()
        for old, new, want in (
            ("Light", "Lamp", [marker, "מנורה", "Lamp", "Spot"]), ("Light", "", [marker, "מנורה", "Spot"]), ("Light", "Spot", [marker, "מנורה", "Spot"]),
            ("Light", "Light", [marker, "מנורה", "Light", "Spot"]), (None, "New", [marker, "מנורה", "Light", "Spot", "New"]),
            (None, "", [marker, "מנורה", "Light", "Spot"]),
        ):
            with self.subTest(old=old, new=new):
                self.assertEqual(self.names["replaced"]([marker, "מנורה", "Light", "Spot"], old, new), want)


if __name__ == "__main__":
    unittest.main()
