// The setup page's part about speaking to the home. This integration's own assistant switches ACs and boilers only through its
// own switches. Home Assistant's assistant, which a phone's Assist button uses unless another is chosen, would also switch a
// boiler without its timer and an AC without its settings: here they are hidden from it, after someone confirms.

import { PRODUCT } from "./discover.js";
import { el } from "./page.js";
import { hiddenFromVoice, hideFromVoice } from "./setup-actions.js";

const ASSISTANTS_LINK = "/config/voice-assistants/assistants";

export const VOICE_TEXT = {
  he: {
    voice: "דיבור אל הבית", voiceHelp: "בדף הבית יש כפתור \"דיבור\": מקישים, מאשרים את המיקרופון בפעם הראשונה, ואומרים מה לעשות. זה עובד בלי מנוי ובלי מכשיר נוסף, אבל רק בכתובת מאובטחת (https) ובדפדפן שיודע להקשיב. במקום אחר, וגם באפליקציה, הכפתור נקרא \"בקשה\" וכותבים בו.",
    voiceSafe: (names) => `המסייע של Home Assistant עצמו (הכפתור Assist באפליקציה) יכול להדליק את אלה ישירות, בלי הטיימר של הדוד ובלי ההגדרות של המזגן: ${names}`,
    voiceHide: "להסתיר אותם מהמסייע", voiceHiding: "מסתיר…", voiceHidden: "המסייע של Home Assistant לא מדליק ישירות את הדוד ואת המזגנים.",
    voiceAssist: "כדי שגם הכפתור Assist ידבר עם הבית, בוחרים \"בית Switcher\" כסוכן השיחה במסייע.", voiceTo: "למסייעים הקוליים",
  },
  en: {
    voice: "Speaking to the home", voiceHelp: "The home page has a \"Speak\" button: tap it, allow the microphone the first time, and say what to do. It needs no subscription and no other device, but works only at a secure (https) address and in a browser that can listen. Elsewhere, and in the app, the button is \"Ask\" and you type.",
    voiceSafe: (names) => `Home Assistant's own assistant (the Assist button in the app) can turn these on directly, without the boiler's timer and the AC's settings: ${names}`,
    voiceHide: "Hide them from the assistant", voiceHiding: "Hiding…", voiceHidden: "Home Assistant's assistant doesn't switch the boiler and the ACs directly.",
    voiceAssist: "For the Assist button to speak with the home too, choose \"Switcher home\" as the assistant's conversation agent.", voiceTo: "Voice assistants",
  },
};

export const withVoice = (Base) => class extends Base {
  hidden = undefined;     // the entities that Home Assistant's assistant doesn't get; null when that can't be read

  async askVoice() {
    try {
      this.hidden = await hiddenFromVoice(this._hass);
      this.problems.delete("voice");
    } catch (e) {
      this.hidden ??= null;
      this.problems.set("voice", this.why(e));
    }
    this.draw();
  }

  hideAll(ids) {
    return this.run("voice", async () => {
      await hideFromVoice(this._hass, ids);
      this.hidden = await hiddenFromVoice(this._hass);
    });
  }

  voicePart(soft) {
    const t = this.t, busy = this.working.has("voice");
    if (!Object.values(this._hass.entities).some((e) => e.platform === PRODUCT && e.entity_id.startsWith("conversation."))) return [];
    const plain = this.items.filter((i) => ["ac", "boiler"].includes(i.kind)), open = this.hidden ? plain.filter((i) => !this.hidden.includes(i.id)) : [];
    const rows = [this.row("voice", el("p", { textContent: t.voiceHelp }))];
    if (open.length) {
      rows.push(this.row("voice-hide", el("p", { textContent: `⚠ ${t.voiceSafe(open.map((i) => i.name).join(", "))}` }),
        el("div", {}, this.button("voice-hide", busy ? t.voiceHiding : t.voiceHide, () => this.hideAll(open.map((i) => i.id)), { main: true, busy }))));
    } else if (plain.length && this.hidden) rows.push(this.row("voice-hide", el("p", { className: "good", textContent: `✓ ${t.voiceHidden}` })));
    rows.push(this.row("voice-assist", soft(t.voiceAssist), el("div", {}, this.link(ASSISTANTS_LINK, t.voiceTo))));
    return [this.section(t.voice, rows), ...this.problem("voice")];
  }
};
