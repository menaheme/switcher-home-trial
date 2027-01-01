// Speaking to the home, from the home page. The button listens at once (listen.js) and the sentence is sent when it ends. Where
// the browser can't listen it opens a field to type in, or to speak into with the microphone of the phone's own keyboard. After
// an answer or a question it doesn't listen again until someone taps. A browser listens in one language, which may not be the
// one Home Assistant is shown in: it is chosen here, and remembered in this browser.
//
// What is sent goes to conversation.py through Home Assistant's own Assist, and its answer or its question is shown. Nothing is
// sent twice: a sentence without an answer may have been done.

import { PRODUCT } from "./discover.js";
import { canListen, listen } from "./listen.js";
import { isHebrew, secondIsHebrew, secondRoom } from "./names.js";
import { GONE, el } from "./page.js";

const ANSWER_MS = 45000;     // an AC may take 20 seconds, and an evening's "turn everything off" is more than one
const KEPT = 6;              // sentences and answers that are shown
const LANGUAGES = { he: "עברית", en: "English" };
const REMEMBERED = `${PRODUCT}-talk-language`;
const PASSING = { "not-allowed": "talkBlocked", "audio-capture": "talkNoMic", network: "talkOffline", "no-speech": "talkNothing" };   // after any other error it can't listen here

export const TALK_TEXT = {
  he: {
    talk: "דיבור", talkType: "בקשה", talkTitle: "מה לעשות?", talkSend: "שליחה", talkBusy: "רגע…", talkStart: "להקשיב", talkStop: "סיימתי לדבר", talkListening: "מקשיב…", talkIn: "באיזו שפה מדברים",
    talkHelp: "אומרים מה לעשות, וזה נשלח כשמפסיקים לדבר. אפשר גם להקליד. הדפדפן עשוי לשלוח את ההקלטה לחברה שמפתחת אותו, כדי להפוך אותה לטקסט.",
    talkHelpType: "כותבים מה לעשות ושולחים. אפשר גם להקיש על המיקרופון שבמקלדת של הטלפון, ולומר.", talkNothing: "לא שמעתי כלום. הקישו על המיקרופון ונסו שוב.",
    talkBlocked: "אין גישה למיקרופון. אפשר לאשר אותה בהגדרות האתר בדפדפן, או להקליד.", talkOffline: "אי אפשר להקשיב עכשיו: שירות הזיהוי של הדפדפן לא עונה. אפשר להקליד.",
    talkNoMic: "אין כאן מיקרופון, או שמשהו אחר משתמש בו עכשיו, למשל שיחה. אפשר להקליד.",
    talkDeaf: "הדפדפן הזה לא יכול להקשיב. אפשר להקליד, או להקיש על המיקרופון שבמקלדת של הטלפון.",
    talkNone: "לא הגיעה תשובה. בדקו בדף אם זה בוצע לפני ששולחים שוב.", talkMe: "אמרתם", talkHome: "הבית", talkExamples: "לדוגמה",
    examples: { light: (room) => `תדליק את האור ב${room}`, ac: (room) => `מזגן ב${room} על 24`, boiler: () => "תדליק את הדוד לשעה", timing: () => "כל יום בשש בבוקר תדליק את הדוד לשעה", on: () => "מה דולק?", when: () => "מתי הדוד נדלק?" },
  },
  en: {
    talk: "Speak", talkType: "Ask", talkTitle: "What should I do?", talkSend: "Send", talkBusy: "One moment…", talkStart: "Listen", talkStop: "I finished speaking", talkListening: "Listening…", talkIn: "The language you speak",
    talkHelp: "Say what to do, and it is sent when you stop speaking. You can also type. The browser may send the recording to the company that makes it, to turn it into text.",
    talkHelpType: "Type what to do and send it. You can also tap the microphone on the phone's keyboard, and say it.", talkNothing: "I didn't hear anything. Tap the microphone and try again.",
    talkBlocked: "The microphone isn't allowed. You can allow it in the browser's settings for this site, or type.", talkOffline: "I can't listen now: the browser's speech service doesn't answer. You can type.",
    talkNoMic: "There is no microphone, or something else is using it, such as a call. You can type.",
    talkDeaf: "This browser can't listen. You can type, or tap the microphone on the phone's keyboard.",
    talkNone: "There was no answer. Look on the page whether it was done before you send it again.", talkMe: "You", talkHome: "The home", talkExamples: "For example",
    examples: { light: (room) => `Turn on the light in the ${room}`, ac: (room) => `Set the ${room} AC to 24`, boiler: () => "Turn on the boiler for an hour", timing: () => "Turn on the boiler every day at 6 am for an hour", on: () => "What is on?", when: () => "When does the boiler turn on?" },
  },
};

export const TALK_LOOK = `
  header .talk { display: inline-flex; align-items: center; gap: 6px; margin-inline-start: auto; border-radius: 22px; }
  .sheet.top-down { top: 0; bottom: auto; padding-bottom: 20px; border-radius: 0 0 20px 20px; }
  .ask { display: flex; gap: 8px; }
  .ask input { flex: 1; min-width: 0; min-height: 48px; }
  .ask .listen { flex: none; width: 48px; padding: 0; border-radius: 50%; }
  .spoken { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .listen[aria-pressed="true"] { background: var(--error-color, #b42318); border-color: transparent; animation: listening 1.2s ease-in-out infinite alternate; }
  @keyframes listening { to { box-shadow: 0 0 0 8px color-mix(in srgb, var(--error-color, #b42318) 25%, transparent); } }
  @media (prefers-reduced-motion: reduce) { .listen[aria-pressed="true"] { animation: none; } }
  .talked { display: grid; gap: 8px; }
  .talked p { padding: 10px 14px; border-radius: 14px; border: 1px solid var(--divider-color); background: var(--card-background-color); font-size: 16px; overflow-wrap: anywhere; }
  .talked .me { margin-inline-start: 32px; border-color: transparent; background: color-mix(in srgb, var(--primary-color) 14%, transparent); }
  .talked .home { margin-inline-end: 32px; }`;

export const withTalk = (Base) => class extends Base {
  talk = null;            // { draft, lines: [{ me, text, bad? }], conversation, busy, ears, trouble }, the newest line first
  deaf = false;           // whether it turned out that this browser can't listen

  disconnectedCallback() {
    super.disconnectedCallback();
    this.talk?.ears?.drop();
  }

  get listens() { return !this.deaf && canListen(this._hass); }

  // Until someone chooses: Hebrew also where Home Assistant is in English and the rooms aren't, as sentences have their names
  get spoken() {
    let kept = this.chosenSpoken;
    try { kept ||= localStorage.getItem(REMEMBERED); } catch (e) { /* not allowed here */ }
    return kept in LANGUAGES ? kept : isHebrew(this._hass) || this.home.rooms.some((r) => /[א-ת]/.test(r.own || "")) ? "he" : "en";
  }

  // It begins again in that language if it was listening
  speakIn(language) {
    const { ears } = this.talk;
    this.chosenSpoken = language;
    try { localStorage.setItem(REMEMBERED, language); } catch (e) { /* it is only not remembered */ }
    if (!ears) return this.draw();
    ears.drop();
    this.talk.ears = null;
    return this.startListening();
  }

  // Null when the integration's part for this isn't running
  get assistant() {
    const { entities, states } = this._hass;
    return Object.values(entities).find((e) => e.platform === PRODUCT && e.entity_id.startsWith("conversation.") && states[e.entity_id] && states[e.entity_id].state !== GONE[0])?.entity_id || null;
  }

  talkButton() {
    if (!this.assistant || !this.items.length) return [];
    const b = this.button("talk", "", () => this.startTalk(), { main: true });
    b.classList.add("talk");
    b.append(...(this.listens ? [this.icon("microphone"), this.t.talk] : [this.icon("message-text-outline"), this.t.talkType]));
    return [b];
  }

  startTalk() {
    this.talk = { draft: "", lines: [], conversation: null, busy: false, ears: null, trouble: null };
    if (this.listens) this.startListening();      // in the tap itself: later, a browser may refuse
    else this.draw();
    this.shadowRoot.querySelector(`[data-id='${this.listens ? "talk-listen" : "talk-text"}']`).focus();     // the field opens the keyboard
  }

  startListening() {
    const talk = this.talk;
    if (talk.busy || talk.ears) return;
    Object.assign(talk, { draft: "", trouble: null });
    try {
      talk.ears = listen(this.spoken === "he", (text) => {
        talk.draft = text;
        const field = this.shadowRoot.querySelector("[data-id='talk-text']");
        field.value = text;
        field.scrollLeft = field.scrollWidth * (this.dir === "rtl" ? -1 : 1);     // its end is seen
      }, (text, error) => this.heard(talk, text, error));
    } catch (e) {
      this.heard(talk, "", "failed");
    }
    this.draw();
  }

  // The sentence ended. What was heard before an error stays in the field, and isn't sent
  heard(talk, text, error) {
    talk.ears = null;
    if (text && !error) return this.sendTalk();
    if (error !== "aborted") {
      const why = PASSING[error || "no-speech"];
      this.deaf ||= !why;
      talk.trouble = this.t[why || "talkDeaf"];
    }
    return this.draw();
  }

  // The send button, and the keyboard's own key
  finishTalk() { return this.talk.ears ? this.talk.ears.stop() : this.sendTalk(); }

  endTalk() {
    this.talk.ears?.drop();
    this.talk = null;
    this.draw();
    this.shadowRoot.querySelector("[data-id='talk']")?.focus();
  }

  async sendTalk() {
    const talk = this.talk, text = talk.draft.trim(), t = this.t;
    if (!text || talk.busy) return;
    const line = (more) => { talk.lines = [more, ...talk.lines].slice(0, KEPT); };
    line({ me: true, text });
    Object.assign(talk, { draft: "", busy: true, trouble: null });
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
  // A room's name as it is kept, in that language if it has one: a translation that wasn't saved isn't understood (conversation.py)
  talkExamples() {
    const hebrew = this.listens ? this.spoken === "he" : isHebrew(this._hass), called = (r) => r && ((secondIsHebrew(r.own) === hebrew && secondRoom(r.id)) || r.own);
    const t = this.listens ? TALK_TEXT[this.spoken] : this.t, room = (kind) => called(this.home.rooms.find((r) => r.name && r.items.some((i) => i.kind === kind && i.entity))), boiler = this.items.some((i) => i.kind === "boiler" && i.entity);
    const [light, ac] = [room("light"), room("ac")];
    return [light && t.examples.light(light), ac && t.examples.ac(ac), boiler && t.examples.boiler(), boiler && this.hasScheduler && t.examples.timing(), t.examples.on(), boiler && this.hasScheduler && t.examples.when()].filter(Boolean);
  }

  // At the top of the screen, where the keyboard doesn't cover it
  talkSheet() {
    const t = this.t, { draft, lines, busy, ears, trouble } = this.talk;
    const field = this.input("talk-text", "", draft, (text) => {      // typing takes over from listening
      this.talk.ears?.drop();
      Object.assign(this.talk, { draft: text, ears: null, trouble: null });
    }, { maxLength: 200, enterKeyHint: "send", placeholder: t.talkTitle });
    field.setAttribute("aria-label", t.talkTitle);
    const send = this.button("talk-send", busy ? t.talkBusy : t.talkSend, () => this.finishTalk(), { main: true, busy });
    const form = el("form", { className: "ask" }, field, ...(this.listens ? [this.listenButton()] : []), send);
    form.dataset.row = "ask";
    form.addEventListener("submit", (e) => { e.preventDefault(); this.finishTalk(); });
    const state = el("p", { className: trouble ? "bad" : "soft", textContent: trouble || (ears ? t.talkListening : ""), hidden: !trouble && !ears });
    state.dataset.part = "talk-state";
    if (trouble) state.setAttribute("role", "alert");
    const spoken = el("div", { className: "spoken" }, state, el("div", { className: "chips" }, ...Object.keys(LANGUAGES).map((l) => this.chip(`talk-${l}`, LANGUAGES[l], this.spoken === l, () => this.speakIn(l)))));
    spoken.lastChild.setAttribute("role", "group");
    spoken.lastChild.setAttribute("aria-label", t.talkIn);
    const said = lines.map((l) => {
      const p = el("p", { className: l.me ? "me" : `home ${l.bad ? "bad" : ""}`.trim(), textContent: l.text });
      p.dir = "auto";
      p.setAttribute("aria-label", `${l.me ? t.talkMe : t.talkHome}: ${l.text}`);
      return p;
    });
    const about = [el("p", { className: "soft", textContent: this.listens ? t.talkHelp : t.talkHelpType }), el("p", { className: "soft" }, `${t.talkExamples}: `, ...this.talkExamples().flatMap((x, n) => [n ? ", " : "", el("bdi", { textContent: `"${x}"` })]))];
    const parts = this.sheetOf(t.talkTitle, () => this.endTalk(), form, this.listens ? spoken : state, ...(said.length ? [el("div", { className: "talked" }, ...said)] : about));
    parts[1].classList.add("top-down");
    return parts;
  }

  listenButton() {
    const t = this.t, { ears } = this.talk;
    const b = this.button("talk-listen", "", () => (this.talk.ears ? this.talk.ears.stop() : this.startListening()), { main: true });
    b.classList.add("listen");
    b.dataset.part = "talk-listen";
    b.setAttribute("aria-label", ears ? t.talkStop : t.talkStart);
    b.setAttribute("aria-pressed", !!ears);
    b.append(this.icon(ears ? "stop" : "microphone"));
    return b;
  }
};
