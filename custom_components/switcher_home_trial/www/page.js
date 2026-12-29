// What the cards and the setup page share: building elements, the language, the look, and the choice of cooling or heating.

import { discover } from "./discover.js";

export const GONE = ["unavailable", "unknown"];

const TEXT = {
  he: { season: "המזגנים נדלקים על", cool: "קירור", heat: "חימום", rejected: "הפקודה נכשלה" },
  en: { season: "ACs turn on with", cool: "Cooling", heat: "Heating", rejected: "The command failed" },
};
export const isHebrew = (hass) => /^(he|iw)/.test(hass.language || "");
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
    this.home = discover(hass);
    this.changed();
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
