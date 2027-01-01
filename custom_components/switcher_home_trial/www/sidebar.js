// The names of the three pages in Home Assistant's sidebar, in the language of whoever looks at it. Home Assistant keeps one
// name for everyone (panels.py). Only the text is changed, and where the sidebar isn't as expected, nothing is.

import { isHebrew } from "./names.js";

const TITLES = {                                   // as in panels.py
  "/switcher-home": ["הבית", "Home"],
  "/switcher-home-timings": ["תזמונים", "Timings"],
  "/switcher-home-setup": ["הגדרת הבית", "Home setup"],
};
const SHOWN = new Set(Object.values(TITLES).flat());
const DEPTH = 12, AFTER_MS = [0, 300, 1000, 2500, 5000];   // the sidebar is built a while after the page was loaded

const app = () => document.querySelector("home-assistant");
let sidebar = null, watched = null, queued = false;

// Every element under it, also in other elements' own parts
function* under(root, depth = 0) {
  if (!root || depth > DEPTH) return;
  for (const e of root.querySelectorAll("*")) {
    yield e;
    if (e.shadowRoot) yield* under(e.shadowRoot, depth + 1);
  }
}

function findSidebar() {
  for (const e of under(app()?.shadowRoot)) if (e.tagName === "HA-SIDEBAR") return e;
  return null;
}

function* texts(root) {
  for (const node of root.childNodes) {
    if (node.nodeType === Node.TEXT_NODE) yield node;
    else yield* texts(node);
  }
}

// The link may be in the item's own part, and its text outside it
function label(link) {
  const item = link.getRootNode().host;
  return [link, ...(item && item !== sidebar ? [item] : [])].flatMap((e) => [...texts(e)]).find((node) => SHOWN.has(node.nodeValue.trim()));
}

function apply() {
  const hass = app()?.hass;
  if (!hass) return;
  if (!sidebar?.isConnected) sidebar = findSidebar();
  if (!sidebar?.shadowRoot) return;
  if (watched !== sidebar) {
    watched = sidebar;
    new MutationObserver(queue).observe(sidebar.shadowRoot, { childList: true, subtree: true, characterData: true });
  }
  for (const link of under(sidebar.shadowRoot)) {
    const titles = TITLES[link.getAttribute("href")];
    if (!titles) continue;
    const title = titles[isHebrew(hass) ? 0 : 1], text = label(link);
    if (text && text.nodeValue.trim() !== title) text.nodeValue = title;
  }
}

function queue() {
  if (queued) return;
  queued = true;
  requestAnimationFrame(() => {
    queued = false;
    try { apply(); } catch (e) { console.warn("The sidebar keeps its own names", e); }
  });
}

const settle = () => AFTER_MS.forEach((ms) => setTimeout(queue, ms));

if (!window.switcherHomeTrialSidebar) {            // a new version is loaded into a page that was open during an update
  window.switcherHomeTrialSidebar = true;
  for (const event of ["location-changed", "popstate"]) window.addEventListener(event, settle);
  settle();
}
