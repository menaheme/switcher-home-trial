// What someone says, as text: the speech recognition that the browser itself has. Browsers offer it only on a secure (https)
// address, and most send the recording to their maker. It listens only from a tap until the sentence ends, never by itself.

const SILENT_MS = 3000;      // some browsers don't notice by themselves that the sentence ended
const STUCK_MS = 3000;       // or never tell that they stopped

const recognition = () => window.SpeechRecognition || window.webkitSpeechRecognition;

// The Home Assistant app shows its pages in a part of the phone's system that has none, whatever it says
const inApp = (hass) => !!(hass.auth?.external || window.externalApp || window.externalAppV2 || window.webkit?.messageHandlers?.getExternalAuth);

export const canListen = (hass) => !!(window.isSecureContext && recognition() && !inApp(hass));

// Some phones repeat in each result what the earlier ones had
export function textOf(results) {
  let text = "";
  for (const result of results) {
    const next = result[0].transcript.trim();
    text = next.startsWith(text) ? next : text.startsWith(next) ? text : `${text} ${next}`;
  }
  return text;
}

// Listens to one sentence. onText(text) is called while it is spoken and onEnd(text, error) once, unless it was dropped.
// Returns { stop, drop }: `stop` ends the sentence as it is. Throws when the browser refuses to begin.
export function listen(hebrew, onText, onEnd) {
  const ears = new (recognition())();
  let text = "", error = null, timer = null, over = false;
  const end = (tell) => {
    if (over) return;
    over = true;
    clearTimeout(timer);
    document.removeEventListener("visibilitychange", hidden);
    if (tell) onEnd(text, error);
  };
  const stop = () => {
    if (over) return;
    clearTimeout(timer);
    timer = setTimeout(() => { ears.abort(); end(true); }, STUCK_MS);
    ears.stop();
  };
  const hidden = () => {      // the phone was locked, or shows something else
    if (!document.hidden) return;
    error = "aborted";
    ears.abort();
    end(true);
  };
  Object.assign(ears, {
    lang: hebrew ? "he-IL" : navigator.languages.find((l) => /^en-/.test(l)) || "en-US",
    interimResults: true, continuous: false, maxAlternatives: 1,
  });
  ears.onresult = (e) => {
    if (over) return;
    text = textOf(e.results);
    clearTimeout(timer);
    timer = setTimeout(stop, SILENT_MS);
    onText(text);
  };
  ears.onerror = (e) => { error = e.error; };      // the end comes after it
  ears.onend = () => end(true);
  document.addEventListener("visibilitychange", hidden);
  try {
    ears.start();
  } catch (e) {
    end(false);
    throw e;
  }
  return { stop, drop: () => { if (!over) { end(false); ears.abort(); } } };
}
