// The setup page's step about how the home looks after itself. Who is told when something is wrong, what the guard does on
// Shabbat and holidays, and which updates are installed at night. care.py answers with all of it and saves what is chosen;
// this only shows it. What the phones are sent is in texts.py.

import { PRODUCT, shownName } from "./discover.js";
import { el } from "./page.js";

const CARE = `${PRODUCT}/care`;
const UPDATES_LINK = "/config/updates";
const GUIDE_LINK = "https://github.com/menaheme/switcher-home-trial/blob/main/docs/guide.he.md";

export const CARE_TEXT = {
  he: {
    careHelp: "הבית בודק את עצמו ומודיע כשמשהו לא תקין. כאן בוחרים למי להודיע, ומה הוא עושה לבד.",
    phones: "למי להודיע", noPhones: "עוד אין טלפונים. התקינו בטלפון את אפליקציית Home Assistant והתחברו בה לבית, והוא יופיע כאן.", phoneGone: "כבר לא מחובר לבית",
    phonesHelp: "מודיעים על מכשיר שלא מחובר יותר מ-3 שעות, על תזמון שלא בוצע, על מקרר או מקפיא חם מדי, על גיבוי שחסר, על עדכונים ועל מה שהשומר תיקן. בין 22:00 ל-7:00, ובשבת ובחג, ההודעות מחכות.",
    test: "שליחת הודעת בדיקה", testing: "שולח…", tested: "נשלח. בדקו שההודעה הגיעה.", notSent: (names) => `לא נשלח אל: ${names}`,
    noAlerts: "לא צריך התראות", noAlertsChosen: "בחרתם בלי התראות בטלפון. הן מופיעות רק בתוך Home Assistant.",
    guard: "שומר שבת וחג", guardIs: "מה השומר עושה", guards: { off: "כבוי", watch: "רק עוקב", keep: "מתקן" },
    guardHelp: {
      off: "אם מישהו מדליק או מכבה משהו בטעות בשבת או בחג, זה נשאר כך עד התזמון הבא.",
      watch: "השומר רושם מתי מכשיר היה במצב אחר ממה שהתזמון קבע, ולא משנה כלום. כדאי להתחיל כך, ולראות אחרי שבת או שתיים מה הוא היה מתקן.",
      keep: "אם מכשיר הודלק או כובה בטעות, השומר מחזיר אותו למצב שהתזמון קבע. מי שרוצה לשנות משהו בכוונה בשבת או בחג מכבה קודם את השומר.",
    },
    guardNow: (end) => `שומר עכשיו, עד ${end}.`, guardNext: (start, end) => `בפעם הבאה: מ${start} עד ${end}.`,
    kept: (names) => `שומר על: ${names}`, keepsNone: "אין מכשיר עם תזמון לשבת או לחג, ולכן אין לו על מה לשמור.",
    warning: { not_understood: (name, timings) => `${name}: השומר לא נוגע בו, כי יש תזמון שהוא לא מבין: ${timings}`,
      conflict: (name, timings, at) => `${name}: ב${at} שני תזמונים מבקשים דברים הפוכים: ${timings}` },
    found: "מה השומר מצא", was: { on: "היה כבוי במקום דולק", off: "היה דולק במקום כבוי" }, toEnd: "עד הסוף",
    fixed: (n) => (n === 1 ? "תוקן" : `תוקן ${n} פעמים`), fixFailed: "התיקון נכשל", gaveUp: "הופסק אחרי 3 תיקונים בשעה", onlyWatched: "לא תוקן",
    updates: "עדכונים", updatesAre: "מה עושים עם גרסה חדשה", updateChoices: { off: "בלי הודעות", tell: "רק להודיע", install: "להתקין בלילה" },
    updatesHelp: {
      off: "עדכונים מופיעים רק בהגדרות של Home Assistant.",
      tell: "כשגרסה חדשה כבר כמה ימים בחוץ, מגיעה הודעה, ואתם מתקינים.",
      install: "גרסה חדשה מותקנת לבד אחרי כמה ימים, בין 3:00 ל-4:30. קודם נוצר גיבוי, ואחר כך נבדק שהמכשירים והתזמונים חזרו. לא מתקינים בשבת ובחג, ולא ביומיים שלפניהם.",
    },
    updateKinds: { core: "Home Assistant", os: "מערכת ההפעלה", card: "הכרטיס של Scheduler", component: "רכיב Scheduler", product: "בית Switcher" },
    fromTo: (old, now) => `מגרסה ${old} לגרסה ${now}`, noUpdates: "אין גרסה חדשה שמחכה.", installing: "מותקן עכשיו",
    byHand: "שינוי גדול, רק אתם מתקינים", notBefore: (day) => `לא לפני ${day}`, canInstall: "אפשר להתקין", soon: "באחד הלילות הקרובים", toUpdates: "לעדכונים",
    whyNot: { hour: "ההתקנה תתחיל בלילה, בין 3:00 ל-4:30.", holy_day: "ההתקנה מחכה שהשבת או החג יעברו.", schedule: "ההתקנה מחכה, כי יש תזמון קרוב.",
      busy: "ההתקנה מחכה, כי Home Assistant עסוק בגיבוי או בהתקנה אחרת.", recent: "מתקינים עדכון אחד בלילה.", no_backup: "אין גיבוי אוטומטי, ובלעדיו לא מתקינים." },
    installed: "מה הותקן", updateOk: "הותקן ונבדק",
    updateProblems: { backup: "לא נוצר גיבוי, אז לא הותקן כלום", install: "ההתקנה נכשלה", restart: "Home Assistant לא הופעל מחדש", interrupted: "ההתקנה נקטעה באמצע",
      version: "הגרסה לא התחלפה", devices: "יש מכשירים שהיו מחוברים לפני העדכון ולא חזרו", schedules: "יש תזמונים שלא חזרו" },
    open: "דורש טיפול עכשיו", told: "הודעות אחרונות",
    guide: "למדריך הקצר",
  },
  en: {
    careHelp: "The home checks itself and tells you when something is wrong. Choose here who is told, and what it does by itself.",
    phones: "Who is told", noPhones: "There are no phones yet. Install the Home Assistant app on a phone and log in to the home with it, and it appears here.", phoneGone: "no longer connected to the home",
    phonesHelp: "You are told about a device that isn't connected for more than 3 hours, a timing that didn't work, a fridge or a freezer that is too warm, a missing backup, updates, and what the guard corrected. Between 22:00 and 7:00, and on Shabbat and holidays, messages wait.",
    test: "Send a test", testing: "Sending…", tested: "Sent. Check that it arrived.", notSent: (names) => `Not sent to: ${names}`,
    noAlerts: "No alerts needed", noAlertsChosen: "You chose no alerts on phones. They are shown only in Home Assistant.",
    guard: "Shabbat and holiday guard", guardIs: "What the guard does", guards: { off: "Off", watch: "Only watches", keep: "Corrects" },
    guardHelp: {
      off: "Something that is switched by mistake on Shabbat or a holiday stays so until its next timing.",
      watch: "The guard notes when a device wasn't as its timing left it, and changes nothing. A good way to start: after a Shabbat or two, see what it would have corrected.",
      keep: "A device that was switched by mistake is put back as its timing left it. To change something on purpose on Shabbat or a holiday, turn the guard off first.",
    },
    guardNow: (end) => `On duty now, until ${end}.`, guardNext: (start, end) => `Next time: from ${start} to ${end}.`,
    kept: (names) => `It keeps: ${names}`, keepsNone: "No device has a timing for Shabbat or holidays, so there is nothing for it to keep.",
    warning: { not_understood: (name, timings) => `${name}: the guard leaves it alone, because it doesn't understand one of its timings: ${timings}`,
      conflict: (name, timings, at) => `${name}: on ${at} two timings ask for opposite things: ${timings}` },
    found: "What the guard found", was: { on: "was off instead of on", off: "was on instead of off" }, toEnd: "to the end",
    fixed: (n) => (n === 1 ? "corrected" : `corrected ${n} times`), fixFailed: "correcting it failed", gaveUp: "stopped after 3 corrections in an hour", onlyWatched: "not corrected",
    updates: "Updates", updatesAre: "What to do with a new version", updateChoices: { off: "No messages", tell: "Only tell me", install: "Install at night" },
    updatesHelp: {
      off: "Updates are shown only in Home Assistant's settings.",
      tell: "When a new version has been out for some days you get a message, and you install it.",
      install: "A new version is installed by itself after some days, between 3:00 and 4:30. A backup is made first, and afterwards the devices and timings are checked. Never on Shabbat and holidays, or in the two days before them.",
    },
    updateKinds: { core: "Home Assistant", os: "The operating system", card: "The Scheduler card", component: "The Scheduler component", product: "Switcher home" },
    fromTo: (old, now) => `From version ${old} to ${now}`, noUpdates: "No new version is waiting.", installing: "Being installed now",
    byHand: "A big change: only you install it", notBefore: (day) => `Not before ${day}`, canInstall: "Can be installed", soon: "One of the coming nights", toUpdates: "Updates",
    whyNot: { hour: "It starts at night, between 3:00 and 4:30.", holy_day: "It waits until Shabbat or the holiday is over.", schedule: "It waits, because a timing is due soon.",
      busy: "It waits, because Home Assistant is busy with a backup or another installation.", recent: "One update is installed a night.", no_backup: "There is no automatic backup, and without one nothing is installed." },
    installed: "What was installed", updateOk: "Installed and checked",
    updateProblems: { backup: "No backup was made, so nothing was installed", install: "The installation failed", restart: "Home Assistant didn't restart", interrupted: "The installation was interrupted",
      version: "The version didn't change", devices: "Some devices that were connected before didn't come back", schedules: "Some schedules didn't come back" },
    open: "Needs attention now", told: "Last messages",
    guide: "The short guide (in Hebrew)",
  },
};

export const withCare = (Base) => class extends Base {
  care = undefined;       // what care.py answered; null when it can't be read
  wishes = {};            // what was chosen and isn't saved yet: { phones?, guard?, updates? }
  tried = null;           // the phones that the last test wasn't sent to

  // An answer to an older question is dropped
  async askCare(message = { type: `${CARE}/get` }) {
    const question = this.careQuestion = (this.careQuestion || 0) + 1;
    try {
      const care = await this._hass.callWS(message);
      if (question === this.careQuestion) this.care = care;
      this.problems.delete("care");
    } catch (e) {
      if (message.type.endsWith("/save")) throw e;
      if (question === this.careQuestion) {
        this.care ??= null;
        this.problems.set("care", this.why(e));
      }
    }
    this.draw();
  }

  // Several things can be chosen while the first is still being saved
  async wish(key, value) {
    this.wishes = { ...this.wishes, [key]: value };
    const mine = this.wishes;
    this.problems.delete(`care-${key}`);
    this.draw();
    try {
      await this.askCare({ type: `${CARE}/save`, [key]: value });
    } catch (e) {
      if (this.wishes[key] === value) this.problems.set(`care-${key}`, this.why(e));
      this.askCare();
    }
    if (this.wishes === mine) this.wishes = {};
    this.draw();
  }

  get phones() { return this.wishes.phones || this.care?.phones.chosen || []; }

  get careDone() { return this.known.skipped.includes("care") || !!this.care?.phones.there.some((p) => this.phones.includes(p.service)); }

  testPhones() {
    this.tried = null;
    return this.run("test", async () => { this.tried = (await this._hass.callWS({ type: `${CARE}/test`, phones: this.phones })).failed; });
  }

  // "Fri, Jan 1, 16:30", in the home's time zone; with an end, "Fri, Jan 1, 16:30 – 16:32"
  when(at, end) {
    const format = new Intl.DateTimeFormat(this._hass.language, { timeZone: this._hass.config.time_zone, weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    return end ? format.formatRange(new Date(at), new Date(end)) : format.format(new Date(at));
  }

  names(ids) { return ids.map((id) => shownName(this._hass, id)).join(", "); }

  careStep() {
    const t = this.t, soft = (text) => el("p", { className: "soft", textContent: text });
    if (!this.care) {
      return this.care === undefined ? [soft(t.loading)] : [...this.problem("care"), el("div", {}, this.button("retry-care", t.retry, () => this.askCare()))];
    }
    const alert = (a, id) => this.row(id, this.pair(a.title, this.when(a.at)), ...a.text.split("\n").filter(Boolean).map(soft));
    const { open, told } = this.care.alerts;
    return [soft(t.careHelp), ...this.problem("care"),
      ...(open.length ? [this.section(t.open, open.map((a, n) => alert(a, `alert-${n}`)))] : []),
      ...this.phonesPart(soft), ...this.guardPart(soft), ...this.updatesPart(soft), ...this.firstPart(soft), ...this.voicePart(soft),
      ...(told.length ? [this.section(t.told, told.toReversed().map((a, n) => alert(a, `told-${n}`)))] : [])];
  }

  // A name, and what there is to say about it at the other end of the line
  pair(name, state, look = "") {
    return el("div", { className: "line" }, el("span", { className: "name", textContent: name }), el("span", { className: `state ${look}`, textContent: state }));
  }

  phonesPart(soft) {
    const t = this.t, { there } = this.care.phones, chosen = this.phones, declined = this.known.skipped.includes("care");
    const gone = this.care.phones.chosen.filter((id) => !there.some((p) => p.service === id)).map((id) => ({ service: id, name: id.replace(/^mobile_app_/, ""), gone: true }));
    const all = [...there, ...gone], nameOfPhone = (id) => all.find((p) => p.service === id)?.name || id;
    const rows = all.map((p) => {
      const box = el("input", { type: "checkbox", defaultChecked: chosen.includes(p.service) });
      box.dataset.id = `phone-${p.service}`;
      box.addEventListener("change", () => {
        this.tried = null;
        const others = this.phones.filter((id) => id !== p.service);
        this.wish("phones", box.checked ? [...others, p.service] : others);
      });
      return this.row(p.service, el("div", { className: "line" }, el("label", { className: "tick" }, box, p.name), ...(p.gone ? [el("span", { className: "state", textContent: t.phoneGone })] : [])));
    });
    if (!there.length) rows.push(this.row("no-phones", el("p", { textContent: t.noPhones })));
    const parts = [this.section(t.phones, rows), ...this.problem("care-phones"), soft(t.phonesHelp)];
    if (chosen.length) {
      const busy = this.working.has("test");
      parts.push(el("div", {}, this.button("test-phones", busy ? t.testing : t.test, () => this.testPhones(), { busy })), ...this.problem("test"));
      if (this.tried?.length) parts.push(...this.alert(t.notSent(this.tried.map(nameOfPhone).join(", "))));
      else if (this.tried) parts.push(el("p", { className: "good", textContent: `✓ ${t.tested}` }));
    } else {
      parts.push(...(declined ? [el("p", { className: "good", textContent: `✓ ${t.noAlertsChosen}` })] : []), ...this.problem("no-alerts"),
        el("div", {}, this.button("no-alerts", declined ? t.cancel : t.noAlerts, () => this.run("no-alerts", () => this.decline("care", !declined)), { busy: this.working.has("no-alerts") })));
    }
    return parts;
  }

  guardPart(soft) {
    const t = this.t, guard = this.care.guard, choice = this.wishes.guard || guard.choice, name = (id) => shownName(this._hass, id);
    const main = this.row("guard", this.choice("guard", t.guardIs, Object.entries(t.guards), choice, (value) => this.wish("guard", value)), ...this.problem("care-guard"), soft(t.guardHelp[choice]));
    const rows = [main];
    if (choice !== "off" && guard.end) {
      rows.push(this.row("guard-next", el("p", { textContent: guard.on_duty ? t.guardNow(this.when(guard.end)) : t.guardNext(this.when(guard.start), this.when(guard.end)) }),
        soft(guard.kept.length ? t.kept(this.names(guard.kept)) : t.keepsNone)));
      rows.push(...guard.warnings.map((w, n) => this.row(`warning-${n}`, el("p", { textContent: `⚠ ${t.warning[w.code](name(w.entity_id), w.schedules.map((s) => this.called(s)).join(", "), w.at && this.when(w.at))}` }))));
    }
    const found = guard.found.toReversed().map((f, n) => {
      const done = [f.fixed && t.fixed(f.fixed), f.failed && t.fixFailed, f.gave_up && t.gaveUp].filter(Boolean).join(", ") || t.onlyWatched;
      return this.row(`found-${n}`, this.pair(name(f.entity_id), done), soft(`${t.was[f.want]}, ${f.to ? this.when(f.from, f.to) : `${this.when(f.from)} – ${t.toEnd}`}`));
    });
    return [this.section(t.guard, rows), ...(found.length ? [this.section(t.found, found)] : [])];
  }

  updatesPart(soft) {
    const t = this.t, updates = this.care.updates, choice = this.wishes.updates || updates.choice, now = updates.current;
    const rows = [this.row("updates", this.choice("updates", t.updatesAre, Object.entries(t.updateChoices), choice, (value) => this.wish("updates", value)),
      ...this.problem("care-updates"), soft(t.updatesHelp[choice]))];
    const line = (id, u, state, look) => this.row(id, this.pair(t.updateKinds[u.kind], state, look), soft(t.fromTo(u.from, u.to)));
    if (now) rows.push(line("update-now", now, t.installing));
    if (choice !== "off") {
      const waiting = updates.waiting.filter((u) => u.kind !== now?.kind), state = (u) => {
        const ready = new Date(u.at) <= Date.now();
        if (!u.by_itself) return t.byHand;
        return !ready ? t.notBefore(this.when(u.at)) : choice === "install" ? t.soon : t.canInstall;
      };
      rows.push(...waiting.map((u) => line(`update-${u.kind}`, u, state(u))));
      if (!waiting.length && !now) rows.push(this.row("no-updates", soft(t.noUpdates)));
      if (choice === "install" && updates.why) rows.push(this.row("update-why", el("p", { textContent: t.whyNot[updates.why] })));
      if (waiting.some((u) => choice === "tell" || !u.by_itself)) rows.push(this.row("to-updates", el("div", {}, this.link(UPDATES_LINK, t.toUpdates))));
    }
    const log = updates.log.toReversed().map((u, n) => {
      const row = line(`installed-${n}`, u, this.when(u.at));
      row.append(u.problems.length ? el("p", { className: "bad", textContent: u.problems.map((p) => t.updateProblems[p]).join(". ") }) : el("p", { className: "good", textContent: `✓ ${t.updateOk}` }));
      return row;
    });
    return [this.section(t.updates, rows), ...(log.length ? [this.section(t.installed, log)] : [])];
  }

  guideLink() {
    const link = this.link(GUIDE_LINK, this.t.guide);
    Object.assign(link, { target: "_blank", rel: "noreferrer" });
    link.dataset.id = "guide";
    return link;
  }
};
