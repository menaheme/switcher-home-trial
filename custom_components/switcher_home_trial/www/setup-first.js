// The setup page's part about the page that Home Assistant opens with. Its own first page has no Switcher switches as people
// look for them, so panels.py puts the home page there when the integration is added, unless a page was already chosen, and takes
// that back when it is removed or disabled. Here it can be changed.

import { el } from "./page.js";
import { firstPage, setFirstPage } from "./setup-actions.js";

const HOME = "switcher-home";     // panels.py

export const FIRST_TEXT = {
  he: {
    first: "הדף הראשון", firstHelp: "כשפותחים את Home Assistant מופיע דף כללי שלו. אפשר שבמקומו ייפתח הדף \"הבית\", אצל כל מי שלא בחר לעצמו דף אחר.",
    firstSet: "לפתוח ב\"הבית\"", firstIs: "Home Assistant נפתח בדף \"הבית\", אצל כל מי שלא בחר לעצמו דף אחר.", firstBack: "לחזור לדף של Home Assistant", firstSaving: "שומר…",
  },
  en: {
    first: "The first page", firstHelp: "Home Assistant opens with a general page of its own. It can open with \"Home\" instead, for everyone who didn't choose another page.",
    firstSet: "Open with \"Home\"", firstIs: "Home Assistant opens with \"Home\", for everyone who didn't choose another page.", firstBack: "Back to Home Assistant's own page", firstSaving: "Saving…",
  },
};

export const withFirst = (Base) => class extends Base {
  first = undefined;      // the path of the first page that was chosen for everyone, or null; undefined when that isn't known

  async askFirst() {
    try {
      this.first = await firstPage(this._hass);
      this.problems.delete("first");
    } catch (e) {
      this.problems.set("first", this.why(e));
    }
    this.draw();
  }

  makeFirst(path) {
    return this.run("first", async () => {
      await setFirstPage(this._hass, path);
      this.first = await firstPage(this._hass);
    });
  }

  firstPart(soft) {
    const t = this.t, busy = this.working.has("first"), is = this.first === HOME;
    if (this.first === undefined) return this.problem("first");
    const button = this.button("first", busy ? t.firstSaving : is ? t.firstBack : t.firstSet, () => this.makeFirst(is ? null : HOME), { main: !is, busy });
    return [this.section(t.first, [this.row("first", is ? el("p", { className: "good", textContent: `✓ ${t.firstIs}` }) : soft(t.firstHelp), el("div", {}, button))]), ...this.problem("first")];
  }
};
