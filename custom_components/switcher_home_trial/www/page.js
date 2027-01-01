// What the cards and the pages share: building elements, the language, the look, the choice of cooling or heating, and
// drawing a page with buttons and fields without losing a tap or the keyboard.

import { discover } from "./discover.js";
import { inParts, isHebrew, secondOf, secondRoom } from "./names.js";

export const GONE = ["unavailable", "unknown"];

const TEXT = {
  he: { season: "המזגנים נדלקים על", cool: "קירור", heat: "חימום", rejected: "הפקודה נכשלה" },
  en: { season: "ACs turn on with", cool: "Cooling", heat: "Heating", rejected: "The command failed" },
};
export const pick = (texts, hass) => texts[isHebrew(hass) ? "he" : "en"];

export const STYLE = `
  :host { display: block; color: var(--primary-text-color); }
  * { box-sizing: border-box; }
  .wrap { max-width: 720px; margin: 0 auto; display: flex; flex-direction: column; gap: 18px; }
  h2 { margin: 0 4px 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  .list { border: 1px solid var(--divider-color); border-radius: 14px; overflow: hidden; background: var(--card-background-color); }
  .name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .state { flex: none; font-size: 13px; color: var(--secondary-text-color); }
  [role="alert"] { color: var(--error-color, #b42318); }
  .season { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 0 4px; font-size: 14px; }
  .season .name { flex: 1 0 auto; }
  .season button { font: inherit; min-height: 44px; min-width: 84px; padding: 0 12px; border-radius: 22px; border: 1px solid var(--divider-color);
    color: inherit; background: var(--card-background-color); cursor: pointer; }
  .season button[aria-pressed="true"] { color: var(--text-primary-color, #fff); background: var(--primary-color); border-color: var(--primary-color); }
  .season button:disabled { opacity: .6; cursor: default; }
  .season button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }`;

export function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

export class HomeCard extends HTMLElement {
  static style = STYLE;
  problems = new Map();   // entity ID -> text of what went wrong

  setConfig(config) { this.config = config; }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (old && ["states", "entities", "devices", "areas", "language", "config"].every((k) => old[k] === hass[k])) return;
    this.dir = isHebrew(hass) ? "rtl" : "ltr";
    this.reread();
    this.changed();
  }

  // Also after an answer with names in the other language
  reread() {
    this.home = discover(this._hass);
    this.items = [...this.home.whole, ...this.home.rooms.flatMap((r) => r.items)];
  }

  // What someone called a schedule, with the names of devices and rooms in it as they are on the page
  called(text) {
    const names = [...this.items.map((i) => [i, secondOf(i.id)]), ...this.home.rooms.map((r) => [r, secondRoom(r.id)])];
    return inParts(this._hass, text, new Map(names.flatMap(([x, second]) => [[second, x.name], [x.own, x.name]])));
  }

  get root() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: this.constructor.style }), el("div", { className: "wrap" }));
    }
    return this.shadowRoot.querySelector(".wrap");
  }

  getCardSize() { return 6; }

  // Changes what the ACs get the next time they are turned on. Sends nothing to them now.
  async choose(option) {
    const id = this.home.season;
    this.problems.delete(id);
    this.draw();
    try {
      await this._hass.callService("select", "select_option", { entity_id: id, option });
    } catch (e) {
      this.problems.set(id, pick(TEXT, this._hass).rejected);
      this.draw();
    }
  }

  // What the choice shows now, or null when there is none
  seasonLook() {
    const id = this.home.season, now = id && this._hass.states[id].state;
    return id && { now, gone: GONE.includes(now), problem: this.problems.get(id) };
  }

  seasonRow(look) {
    const t = pick(TEXT, this._hass);
    const button = (option) => {
      const b = el("button", { type: "button", textContent: t[option], disabled: look.gone });
      b.dataset.id = `season-${option}`;
      b.setAttribute("aria-pressed", look.now === option);
      b.addEventListener("click", () => this.choose(option));
      return b;
    };
    const row = el("div", { className: "season" }, el("span", { className: "name", textContent: t.season }), button("cool"), button("heat"));
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", t.season);
    if (look.problem) {
      row.append(el("span", { textContent: look.problem }));
      row.lastChild.setAttribute("role", "alert");
    }
    return row;
  }
}

export const COMMON = {
  he: {
    menu: "תפריט", loading: "טוען…", retry: "ניסיון נוסף", lost: "אין חיבור ל-Home Assistant", failed: (why) => `לא הצליח: ${why}`,
    updated: "התוסף עודכן מאז שהדף נפתח.", refresh: "רענון הדף", gone: "לא מחובר", noRoom: "ללא חדר", today: "היום", tomorrow: "מחר",
    dayKinds: { auto: "לפי היומן", regular: "יום רגיל", shabbat_eve: "ערב שבת", shabbat: "שבת", holiday_eve: "ערב חג", holiday: "חג" },
    modes: { cool: "קירור", heat: "חימום", dry: "ייבוש", fan: "מאוורר", auto: "אוטומטי" },
  },
  en: {
    menu: "Menu", loading: "Loading…", retry: "Try again", lost: "No connection to Home Assistant", failed: (why) => `That didn't work: ${why}`,
    updated: "The integration was updated since this page was opened.", refresh: "Refresh", gone: "Not connected", noRoom: "No room", today: "Today", tomorrow: "Tomorrow",
    dayKinds: { auto: "By the calendar", regular: "Regular day", shabbat_eve: "Shabbat eve", shabbat: "Shabbat", holiday_eve: "Holiday eve", holiday: "Holiday" },
    modes: { cool: "cooling", heat: "heating", dry: "drying", fan: "fan", auto: "automatic" },
  },
};
const VERSION = new URL(import.meta.url).pathname.split("/").at(-2);   // the integration's, which is in the path (__init__.py)

export const PAGE_STYLE = `${STYLE}
  :host { min-height: 100%; padding: 0 12px calc(24px + env(safe-area-inset-bottom)); background: var(--primary-background-color); }
  .page { display: grid; gap: 16px; }
  header { display: flex; align-items: center; gap: 8px; min-height: 56px; }
  h1 { margin: 0; font-size: 20px; font-weight: 500; }
  h2.step { margin: 0; font-size: 18px; color: inherit; outline: none; }
  h3 { margin: 4px 4px 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  p { margin: 0; font-size: 14px; line-height: 1.5; }
  .soft { color: var(--secondary-text-color); font-size: 13px; }
  button, input, select, a.link { font: inherit; font-size: 15px; min-height: 44px; border-radius: 10px; border: 1px solid var(--divider-color);
    color: var(--primary-text-color); background: var(--card-background-color); }
  button { padding: 0 14px; cursor: pointer; }
  button:disabled { opacity: .55; cursor: default; }
  button.main { color: var(--text-primary-color, #fff); background: var(--primary-color); border-color: var(--primary-color); }
  button.menu { min-width: 44px; padding: 0; border: 0; background: none; font-size: 20px; }
  a.link { display: inline-flex; align-items: center; padding: 0 14px; text-decoration: none; color: var(--primary-color); }
  input, select { width: 100%; min-width: 0; padding: 0 10px; background: var(--primary-background-color); font-size: 16px; }
  :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .row { display: grid; gap: 8px; padding: 12px 14px; }
  .row + .row { border-top: 1px solid var(--divider-color); }
  .line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .line .state { margin-inline-start: auto; }
  .badge { padding: 1px 8px; border-radius: 10px; font-size: 12px; color: var(--primary-color); border: 1px solid currentColor; }
  .fields { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; align-items: start; }
  label { display: grid; gap: 4px; min-width: 0; font-size: 13px; color: var(--secondary-text-color); }
  label + label { margin-top: 8px; }
  .fields label { margin: 0; }
  .fields .wide { grid-column: 1 / -1; }
  label.tick { display: flex; align-items: center; gap: 10px; min-height: 44px; margin: 0; font-size: 15px; color: inherit; cursor: pointer; }
  .tick input { flex: none; width: 22px; min-height: 22px; height: 22px; margin: 0; accent-color: var(--primary-color); }
  .bad { color: var(--error-color, #b42318); }
  .good { color: var(--success-color, #1b7a3d); }
  .save { position: sticky; bottom: 0; padding: 8px 0; background: var(--primary-background-color); }
  .save button, .wide { width: 100%; }
  .save > * + button { margin-top: 8px; }
  .ends { display: flex; justify-content: space-between; gap: 8px; }
  .said { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }`;

export const wait = (ms) => new Promise((done) => setTimeout(done, ms));

// A whole page, or a card with buttons and fields. Each has `text` (its own words, by language), `known` (what the
// integration answered, with its version) and build(), which returns all that is shown.
export class Page extends HomeCard {
  static style = PAGE_STYLE;
  working = new Set();    // what waits for an answer from Home Assistant

  set narrow(narrow) { this._narrow = narrow; if (this._hass) this.draw(); }

  get t() {
    const hebrew = isHebrew(this._hass);
    if (this.words?.hebrew !== hebrew) this.words = { hebrew, ...pick(COMMON, this._hass), ...pick(this.constructor.text, this._hass) };
    return this.words;
  }

  why(e) { return this.t.failed(e?.message || e?.body?.message || e?.error || this.t.lost); }

  // Runs one thing at a time per key; what goes wrong is shown where the key is
  async run(key, work) {
    if (this.working.has(key)) return;
    this.working.add(key);
    this.problems.delete(key);
    this.draw();
    try {
      await work();
    } catch (e) {
      this.problems.set(key, this.why(e));
    }
    this.working.delete(key);
    this.draw();
  }

  // Home Assistant tells the page about a change a moment after it was made
  async until(seen) { for (let i = 0; i < 30 && !seen(); i++) await wait(100); }

  say(text) { this.shadowRoot.querySelector(".said").textContent = text; }

  // Built whole each time, and put on the page only when it differs: Home Assistant sends a new state every few seconds,
  // and a page that didn't change keeps its taps and its keyboard
  draw() {
    const page = this.build(), html = page.outerHTML;
    if (html === this.shown) return;
    this.shown = html;
    const root = this.root;
    if (!this.shadowRoot.querySelector(".said")) {
      const said = el("div", { className: "said" });
      said.setAttribute("role", "status");
      root.after(said);
    }
    const old = this.shadowRoot.activeElement, row = old?.closest("[data-row]")?.dataset.row, caret = old?.selectionStart;
    const scrolled = [...root.querySelectorAll("[data-scroll]")].map((part) => [part.dataset.scroll, part.scrollTop]);
    root.replaceChildren(page);
    for (const [part, top] of scrolled) for (const now of page.querySelectorAll(`[data-scroll="${part}"]`)) now.scrollTop = top;
    if (!old) return;
    const by = (name, value) => value && page.querySelector(`[data-${name}="${CSS.escape(value)}"]`);
    const same = by("id", old.dataset.id);
    const next = same && !same.disabled ? same : by("row", row)?.querySelector("button:enabled") || page.querySelector("h2.step");
    next?.focus({ preventScroll: true });
    if (next === same && typeof caret === "number") same.setSelectionRange(old.selectionStart, old.selectionEnd);
  }

  // While someone types: everything that follows from it, but not the field itself
  typed() {
    const page = this.build(), active = this.shadowRoot.activeElement;
    this.shown = page.outerHTML;
    for (const part of page.querySelectorAll("[data-part]")) {
      const old = this.root.querySelector(`[data-part="${CSS.escape(part.dataset.part)}"]`);
      if (old && !old.contains(active) && old.outerHTML !== part.outerHTML) old.replaceWith(part);
    }
  }

  button(id, text, onClick, { main, disabled = false, busy } = {}) {
    const b = el("button", { type: "button", textContent: text, disabled, className: main ? "main" : "" });
    b.dataset.id = id;
    if (busy) b.setAttribute("aria-busy", "true");   // not disabled: that would lose the keyboard focus
    b.addEventListener("click", onClick);
    return b;
  }

  // `value` is what is saved and `draft` what was typed: only the first is in the HTML, so typing doesn't redraw the page
  input(id, value, draft, onInput, more = {}) {
    const i = el("input", { type: "text", defaultValue: value, value: draft ?? value, autocomplete: "off", maxLength: 60, ...more });
    i.dataset.id = id;
    i.addEventListener("input", () => { onInput(i.value); this.typed(); });
    return i;
  }

  problem(key) { return this.alert(this.problems.get(key)); }

  alert(text) {
    if (!text) return [];
    const p = el("p", { textContent: text });
    p.setAttribute("role", "alert");
    return [p];
  }

  link(href, text) { return el("a", { className: "link", href, textContent: text }); }

  row(id, ...children) {
    const row = el("div", { className: "row" }, ...children);
    row.dataset.row = id;
    return row;
  }

  section(title, rows) { return el("section", {}, ...(title ? [el("h3", { textContent: title })] : []), el("div", { className: "list" }, ...rows)); }

  choice(id, label, options, value, onChange) {
    const select = el("select", {}, ...options.map(([v, text]) => el("option", { value: v, textContent: text, defaultSelected: v === value })));
    select.dataset.id = id;
    select.addEventListener("change", () => { onChange(select.value); this.draw(); });
    return el("label", {}, label, select);
  }

  // The title with the menu button, and a notice when the integration was updated since the page was opened
  header(title) {
    const t = this.t, header = el("header", {});
    if (this._narrow) {
      const menu = this.button("menu", "☰", () => this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })));
      menu.className = "menu";
      menu.setAttribute("aria-label", t.menu);
      header.append(menu);
    }
    header.append(el("h1", { textContent: title }));
    if (!this.known || this.known.version === VERSION) return [header];
    return [header, el("div", { className: "line" }, ...this.alert(t.updated), this.button("refresh", t.refresh, () => location.reload(), { main: true }))];
  }
}
