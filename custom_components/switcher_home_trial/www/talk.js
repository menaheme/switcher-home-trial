// Speaking to the home, from the home page: a field that is spoken into with the microphone of the phone's own keyboard, so the
// page never listens by itself. What is sent goes to conversation.py through Home Assistant's own Assist, and its answer or its
// question is shown. Nothing is sent twice: a sentence without an answer may have been done.

import { PRODUCT } from "./discover.js";
import { GONE, el } from "./page.js";

const ANSWER_MS = 45000;     // an AC may take 20 seconds, and an evening's "turn everything off" is more than one
const KEPT = 6;              // sentences and answers that are shown

export const TALK_TEXT = {
  he: {
    talk: "דיבור", talkTitle: "מה לעשות?", talkHelp: "מקישים על המיקרופון שבמקלדת, אומרים, ושולחים. אפשר גם להקליד.", talkSend: "שליחה", talkBusy: "רגע…",
    talkNone: "לא הגיעה תשובה. בדקו בדף אם זה בוצע לפני ששולחים שוב.", talkMe: "אמרתם", talkHome: "הבית", talkExamples: "לדוגמה",
    examples: { light: (room) => `תדליק את האור ב${room}`, ac: (room) => `מזגן ב${room} על 24`, boiler: () => "תדליק את הדוד לשעה", timing: () => "כל יום בשש בבוקר תדליק את הדוד לשעה", on: () => "מה דולק?", when: () => "מתי הדוד נדלק?" },
  },
  en: {
    talk: "Speak", talkTitle: "What should I do?", talkHelp: "Tap the microphone on the keyboard, speak, and send. You can also type.", talkSend: "Send", talkBusy: "One moment…",
    talkNone: "There was no answer. Look on the page whether it was done before you send it again.", talkMe: "You", talkHome: "The home", talkExamples: "For example",
    examples: { light: (room) => `Turn on the light in the ${room}`, ac: (room) => `Set the ${room} AC to 24`, boiler: () => "Turn on the boiler for an hour", timing: () => "Turn on the boiler every day at 6 am for an hour", on: () => "What is on?", when: () => "When does the boiler turn on?" },
  },
};

export const TALK_LOOK = `
  header .talk { display: inline-flex; align-items: center; gap: 6px; margin-inline-start: auto; border-radius: 22px; }
  .sheet.top-down { top: 0; bottom: auto; padding-bottom: 20px; border-radius: 0 0 20px 20px; }
  .ask { display: flex; gap: 8px; }
  .ask input { flex: 1; min-height: 48px; }
  .talked { display: grid; gap: 8px; }
  .talked p { padding: 10px 14px; border-radius: 14px; border: 1px solid var(--divider-color); background: var(--card-background-color); font-size: 16px; overflow-wrap: anywhere; }
  .talked .me { margin-inline-start: 32px; border-color: transparent; background: color-mix(in srgb, var(--primary-color) 14%, transparent); }
  .talked .home { margin-inline-end: 32px; }`;

export const withTalk = (Base) => class extends Base {
  talk = null;            // { draft, lines: [{ me, text, bad? }], conversation, busy }, the newest line first

  // Null when the integration's part for this isn't running
  get assistant() {
    const { entities, states } = this._hass;
    return Object.values(entities).find((e) => e.platform === PRODUCT && e.entity_id.startsWith("conversation.") && states[e.entity_id] && states[e.entity_id].state !== GONE[0])?.entity_id || null;
  }

  talkButton() {
    if (!this.assistant || !this.items.length) return [];
    const b = this.button("talk", "", () => this.startTalk(), { main: true });
    b.classList.add("talk");
    b.append(this.icon("microphone"), this.t.talk);
    return [b];
  }

  startTalk() {
    this.talk = { draft: "", lines: [], conversation: null, busy: false };
    this.draw();
    this.shadowRoot.querySelector("[data-id='talk-text']").focus();     // which opens the keyboard
  }

  endTalk() {
    this.talk = null;
    this.draw();
    this.shadowRoot.querySelector("[data-id='talk']")?.focus();
  }

  async sendTalk() {
    const talk = this.talk, text = talk.draft.trim(), t = this.t;
    if (!text || talk.busy) return;
    const line = (more) => { talk.lines = [more, ...talk.lines].slice(0, KEPT); };
    line({ me: true, text });
    Object.assign(talk, { draft: "", busy: true });
    this.draw();
    let timer;
    try {
      const answer = await Promise.race([
        this._hass.callWS({ type: "conversation/process", text, language: this._hass.language, agent_id: this.assistant, ...(talk.conversation ? { conversation_id: talk.conversation } : {}) }),
        new Promise((_, fail) => { timer = setTimeout(() => fail(new Error(t.talkNone)), ANSWER_MS); }),
      ]);
      talk.conversation = answer.conversation_id;
      line({ text: answer.response.speech?.plain?.speech || t.talkNone, bad: answer.response.response_type === "error" });
    } catch (e) {
      line({ text: e?.message || t.lost, bad: true });
    }
    clearTimeout(timer);
    talk.busy = false;
    if (this.talk !== talk) return;      // it was closed meanwhile
    this.draw();
    this.say(talk.lines[0].text);
  }

  // Sentences for what this home has
  talkExamples() {
    const t = this.t, room = (kind) => this.home.rooms.find((r) => r.name && r.items.some((i) => i.kind === kind && i.entity))?.name, boiler = this.items.some((i) => i.kind === "boiler" && i.entity);
    const [light, ac] = [room("light"), room("ac")];
    return [light && t.examples.light(light), ac && t.examples.ac(ac), boiler && t.examples.boiler(), boiler && this.hasScheduler && t.examples.timing(), t.examples.on(), boiler && this.hasScheduler && t.examples.when()].filter(Boolean);
  }

  // At the top of the screen, where the keyboard doesn't cover it
  talkSheet() {
    const t = this.t, { draft, lines, busy } = this.talk;
    const field = this.input("talk-text", "", draft, (text) => { this.talk.draft = text; }, { maxLength: 200, enterKeyHint: "send", placeholder: t.talkTitle });
    field.setAttribute("aria-label", t.talkTitle);
    const form = el("form", { className: "ask" }, field, this.button("talk-send", busy ? t.talkBusy : t.talkSend, () => this.sendTalk(), { main: true, busy }));
    form.dataset.row = "ask";
    form.addEventListener("submit", (e) => { e.preventDefault(); this.sendTalk(); });      // the keyboard's own key
    const said = lines.map((l) => {
      const p = el("p", { className: l.me ? "me" : `home ${l.bad ? "bad" : ""}`.trim(), textContent: l.text });
      p.dir = "auto";
      p.setAttribute("aria-label", `${l.me ? t.talkMe : t.talkHome}: ${l.text}`);
      return p;
    });
    const about = [el("p", { className: "soft", textContent: t.talkHelp }), el("p", { className: "soft", textContent: `${t.talkExamples}: ${this.talkExamples().map((x) => `"${x}"`).join(", ")}` })];
    const parts = this.sheetOf(t.talkTitle, () => this.endTalk(), form, ...(said.length ? [el("div", { className: "talked" }, ...said)] : about));
    parts[1].classList.add("top-down");
    return parts;
  }
};
