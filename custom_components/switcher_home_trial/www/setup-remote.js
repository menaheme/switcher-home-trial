// The setup page's last step, for whoever wants it: reaching the home from outside with Tailscale. remote.py says how far it is
// and does what can be done from here; signing in and two settings are done by a person at Tailscale. While something is going
// on it is asked again every few seconds, also while Home Assistant restarts.

import { PRODUCT } from "./discover.js";
import { el } from "./page.js";

const REMOTE = `${PRODUCT}/remote`;
const DNS_LINK = "https://login.tailscale.com/admin/dns";
const MACHINES_LINK = "https://login.tailscale.com/admin/machines";
const SECURITY_LINK = "/profile/security";
const AGAIN_MS = 3000, FOR_A_PHONE_MS = 10000;

export const REMOTE_TEXT = {
  he: {
    remoteHelp: "כאן מחברים את הבית ל-Tailscale, רשת פרטית שרק הטלפונים שלכם נמצאים בה. שום דבר לא נפתח לאינטרנט. השלב הזה לא חובה, ובלעדיו האפליקציה פועלת רק כשהטלפון ב-Wi-Fi של הבית.",
    remoteNeeds: "צריך חשבון Google, Microsoft, Apple או GitHub, כי ל-Tailscale לא נרשמים עם כתובת מייל. כדאי שזה יהיה חשבון של בעלי הבית. לשימוש פרטי יש תוכנית חינם.",
    notSupported: "אפשר לעשות את זה מכאן רק כש-Home Assistant מותקן עם מערכת ההפעלה שלו. כאן הוא מותקן אחרת, אז אין מה לעשות בשלב הזה.",
    remoteNo: "לא צריך גישה מבחוץ", remoteNoChosen: "בחרתם בלי גישה מבחוץ.",
    remoteParts: "מה עושים", nowThis: "עכשיו",
    install: "התקנת Tailscale", installHelp: "אפליקציה של Home Assistant. ההתקנה נמשכת כמה דקות.", installIt: "התקנה", startIt: "הפעלה", installingIt: "מתקין… זה יכול לקחת כמה דקות.",
    signIn: "כניסה לחשבון", signInHelp: "הקישור נפתח בדף חדש. נכנסים עם החשבון ומאשרים את חיבור הבית, ואז חוזרים לכאן.", toSignIn: "כניסה ל-Tailscale",
    waitsForLink: "מחכה לקישור מ-Tailscale… אם הוא לא מופיע תוך דקה: הגדרות ← אפליקציות ← Tailscale ← פתיחת ממשק המשתמש.",
    approve: "החשבון דורש אישור לכל מכשיר חדש. אשרו שם את הבית.", toMachines: "למכשירים ב-Tailscale",
    atTailscale: "שתי הגדרות ב-Tailscale", dnsHelp: "בדף DNS בודקים ש-MagicDNS פועל, ולמטה ב-HTTPS Certificates לוחצים Enable HTTPS.", toDns: "לדף DNS",
    keyHelp: "בדף המכשירים, ליד המכשיר של הבית: ⋯ ואז Disable key expiry. בלי זה החיבור נפסק אחרי חצי שנה.", keyOff: "התפוגה בוטלה.",
    connect: "חיבור הבית", connectHelp: "Home Assistant יופעל מחדש ולא יהיה זמין כדקה. אם משהו לא יעבוד, הוא יחזור לבד להגדרות הקודמות.", connectOnly: "ההגדרות של Home Assistant כבר מתאימות, ולכן אין צורך להפעיל אותו מחדש.",
    connectRestart: "לחבר ולהפעיל מחדש", connectIt: "חיבור", connecting: "מתחבר… זה לוקח 2 עד 5 דקות. אפשר להשאיר את הדף פתוח, והוא יתעדכן לבד.",
    notNow: { holy_day: "עכשיו שבת או חג, ולכן לא מפעילים מחדש. חזרו לכאן אחר כך.", schedule: "יש תזמון ברבע השעה הקרובה, ולכן לא מפעילים מחדש. חזרו לכאן אחריו.", busy: "Home Assistant עסוק בגיבוי או בעדכון. חזרו לכאן בעוד כמה דקות." },
    remoteProblems: {
      https: "ב-Tailscale עוד לא הופעלו HTTPS Certificates. הפעילו אותם בדף DNS ונסו שוב.",
      proxy: "Home Assistant לא קיבל את החיבור של Tailscale. אם ההגדרות שלו השתנו, הוא יחזור לקודמות תוך 5 דקות ויופעל מחדש. אחר כך אפשר לנסות שוב.",
      app: "האפליקציה Tailscale נעצרה. נסו שוב, ואם זה חוזר, מה שקרה כתוב ביומן שלה: הגדרות ← אפליקציות ← Tailscale.",
      install: "ההתקנה לא הצליחה.", connect: "החיבור לא הצליח.", stop: "הניתוק לא הצליח.", address: "הכתובת לא נשמרה.",
    },
    isPublic: "ההגדרה של Tailscale היא funnel, והבית פתוח לכל האינטרנט. \"חיבור\" יחזיר אותו לרשת הפרטית.",
    remoteWorks: "הבית מחובר ל-Tailscale", itsAddress: "הכתובת מבחוץ",
    onPhone: "בכל טלפון", phoneSteps: (account) => ["מתקינים את Tailscale מחנות האפליקציות.", account ? `נכנסים בו עם אותו חשבון: ${account}` : "נכנסים בו עם אותו חשבון.",
      "סורקים את הקוד, או פותחים את הכתובת בדפדפן. בפעם הראשונה זה יכול לקחת דקה.", "באפליקציית Home Assistant: הגדרות ← אפליקציית המלווה ← השרת, ושם מכניסים את הכתובת ככתובת החיצונית."],
    code: "קוד עם הכתובת של הבית", tryIt: "כדי לבדוק, מכבים בטלפון את ה-Wi-Fi ופותחים את הבית.", usedAt: (at) => `נכנסו דרך Tailscale: ${at}`, notUsed: "עוד לא נכנסו לבית דרך Tailscale.",
    keyEnds: (at) => `החיבור יפוג ב${at}.`, goodToDo: "כדאי לסדר",
    otherUrl: (url) => `הכתובת החיצונית שרשומה ב-Home Assistant היא אחרת: ${url}`, useIt: "להשתמש בכתובת של Tailscale",
    localOnly: (name) => `${name}: יכול להיכנס רק מהבית.`, allow: "לאפשר גם מבחוץ",
    twoStep: "לכניסה שלכם אין אימות דו-שלבי. לא חובה, אבל כדאי כשהבית נגיש מבחוץ.", toSecurity: "לאימות דו-שלבי",
    disconnect: "ניתוק הגישה מבחוץ", disconnectHelp: "הטלפונים יגיעו לבית רק מה-Wi-Fi שלו. אם אתם עכשיו מחוץ לבית, הדף הזה יתנתק ותוכלו לחבר שוב רק מהבית.", disconnectIt: "לנתק", disconnecting: "מנתק…",
  },
  en: {
    remoteHelp: "This connects the home to Tailscale, a private network that only your phones are in. Nothing is opened to the internet. This step is optional: without it, the app works only when the phone is on the home's Wi-Fi.",
    remoteNeeds: "You need a Google, Microsoft, Apple or GitHub account, because Tailscale has no sign-up by e-mail. It should be an account of the home's owner. There is a free plan for personal use.",
    notSupported: "This can be done from here only when Home Assistant is installed with its own operating system. Here it is installed differently, so there is nothing to do in this step.",
    remoteNo: "No access from outside needed", remoteNoChosen: "You chose no access from outside.",
    remoteParts: "What to do", nowThis: "Now",
    install: "Install Tailscale", installHelp: "An app of Home Assistant. Installing it takes some minutes.", installIt: "Install", startIt: "Start", installingIt: "Installing… This can take some minutes.",
    signIn: "Sign in", signInHelp: "The link opens a new page. Sign in with the account, approve connecting the home, and come back here.", toSignIn: "Sign in to Tailscale",
    waitsForLink: "Waiting for a link from Tailscale… If it doesn't appear within a minute: Settings → Apps → Tailscale → Open web UI.",
    approve: "This account wants every new machine to be approved. Approve the home there.", toMachines: "Machines at Tailscale",
    atTailscale: "Two settings at Tailscale", dnsHelp: "On the DNS page, check that MagicDNS is on, and under HTTPS Certificates press Enable HTTPS.", toDns: "The DNS page",
    keyHelp: "On the machines page, next to the home's machine: ⋯ and then Disable key expiry. Without this the connection ends after half a year.", keyOff: "Expiry is off.",
    connect: "Connect the home", connectHelp: "Home Assistant restarts, and isn't available for about a minute. If something doesn't work, it returns to its earlier settings by itself.", connectOnly: "Home Assistant's settings already fit, so it doesn't have to restart.",
    connectRestart: "Connect and restart", connectIt: "Connect", connecting: "Connecting… This takes 2 to 5 minutes. You can leave the page open: it updates by itself.",
    notNow: { holy_day: "It is Shabbat or a holiday, so nothing is restarted now. Come back afterwards.", schedule: "A timing is due within a quarter of an hour, so nothing is restarted now. Come back after it.", busy: "Home Assistant is busy with a backup or an update. Come back in some minutes." },
    remoteProblems: {
      https: "HTTPS Certificates aren't on at Tailscale yet. Turn them on on the DNS page, and try again.",
      proxy: "Home Assistant didn't accept Tailscale's connection. If its settings were changed, it returns to the earlier ones within 5 minutes and restarts. Then you can try again.",
      app: "The Tailscale app stopped. Try again. If it happens again, its log says why: Settings → Apps → Tailscale.",
      install: "Installing didn't work.", connect: "Connecting didn't work.", stop: "Disconnecting didn't work.", address: "The address wasn't saved.",
    },
    isPublic: "Tailscale is set to funnel, so the home is open to the whole internet. \"Connect\" returns it to the private network.",
    remoteWorks: "The home is connected to Tailscale", itsAddress: "The address from outside",
    onPhone: "On each phone", phoneSteps: (account) => ["Install Tailscale from the app store.", account ? `Sign in to it with the same account: ${account}` : "Sign in to it with the same account.",
      "Scan the code, or open the address in the browser. The first time can take a minute.", "In the Home Assistant app: Settings → Companion app → the server, and enter the address as the external URL."],
    code: "A code with the home's address", tryIt: "To try it, turn off the phone's Wi-Fi and open the home.", usedAt: (at) => `Someone got in through Tailscale: ${at}`, notUsed: "Nobody got in through Tailscale yet.",
    keyEnds: (at) => `The connection ends on ${at}.`, goodToDo: "Good to do",
    otherUrl: (url) => `Home Assistant has another external address: ${url}`, useIt: "Use Tailscale's address",
    localOnly: (name) => `${name}: can log in only at home.`, allow: "Allow from outside too",
    twoStep: "Your login has no two-step verification. It isn't required, but good to have when the home can be reached from outside.", toSecurity: "Two-step verification",
    disconnect: "Turn off access from outside", disconnectHelp: "Phones will reach the home only on its Wi-Fi. If you are away now, this page disconnects, and you can connect again only at home.", disconnectIt: "Turn off", disconnecting: "Turning off…",
  },
};

// A QR code of rows of 0 and 1, black on white also when the page is dark
function picture(rows, alt) {
  const size = rows.length, path = rows.flatMap((row, y) => [...row.matchAll(/1+/g)].map((m) => `M${m.index} ${y}h${m[0].length}v1h-${m[0].length}z`)).join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h${size}v${size}h-${size}z"/><path d="${path}"/></svg>`;
  return el("img", { alt, width: 200, height: 200, src: `data:image/svg+xml,${encodeURIComponent(svg)}` });
}

export const withRemote = (Base) => class extends Base {
  remote = undefined;     // what remote.py answered; null when it can't be read
  leaving = false;        // turning it off was asked for, and not confirmed yet

  async askRemote() {
    const question = this.remoteQuestion = (this.remoteQuestion || 0) + 1;
    try {
      const remote = await this._hass.callWS({ type: `${REMOTE}/get` });
      if (question !== this.remoteQuestion) return;
      this.remote = remote;
      this.problems.delete("remote");
    } catch (e) {
      if (question !== this.remoteQuestion) return;
      if (!this.remote?.doing) {   // Home Assistant restarts in the middle of connecting
        this.remote ??= null;
        this.problems.set("remote", this.why(e));
      }
    }
    this.draw();
    clearTimeout(this.remoteTimer);
    if (this.isConnected && this.step === "remote" && this.remoteWaits) this.remoteTimer = setTimeout(() => this.askRemote(), this.remote.works && !this.remote.doing ? FOR_A_PHONE_MS : AGAIN_MS);
  }

  // For something that is going on, or that someone does at Tailscale or on the phone
  get remoteWaits() {
    const r = this.remote;
    return !!r?.supported && (!!r.doing || (r.works ? !r.used : r.app === "started" && r.status !== "Running"));
  }

  get remoteDone() { return this.known.skipped.includes("remote") || this.remote?.supported === false || !!this.remote?.works; }

  doRemote(action) {
    this.leaving = false;
    return this.run("remote-do", async () => {
      this.remote = { ...this.remote, ...await this._hass.callWS({ type: `${REMOTE}/do`, action }), error: null };
      this.askRemote();
    });
  }

  allowOutside(id) {
    return this.run(`allow-${id}`, async () => {
      await this._hass.callWS({ type: "config/auth/update", user_id: id, local_only: false });
      await this.askRemote();
    });
  }

  outside(id, href, text) {
    const link = this.link(href, text);
    Object.assign(link, { target: "_blank", rel: "noreferrer" });
    link.dataset.id = id;
    return link;
  }

  remoteStep() {
    const t = this.t, r = this.remote, soft = (text) => el("p", { className: "soft", textContent: text });
    if (!r) return r === undefined ? [soft(t.loading)] : [...this.problem("remote"), el("div", {}, this.button("retry-remote", t.retry, () => this.askRemote()))];
    if (!r.supported) return [el("p", { textContent: t.notSupported })];
    const error = r.error && (!r.works || ["stop", "address"].includes(r.error.code)) ? [t.remoteProblems[r.error.code] || t.notNow[r.error.code] || r.error.code, r.error.said].filter(Boolean).join(" ") : null;
    const problems = [...this.problem("remote"), ...this.problem("remote-do"), ...this.alert(error), ...this.alert(r.sharing === "funnel" && r.app === "started" ? t.isPublic : null)];
    if (r.works) return [...problems, ...this.remoteReady(soft)];
    const declined = this.known.skipped.includes("remote"), busy = this.working.has("no-remote");
    const decline = this.button("no-remote", declined ? t.cancel : t.remoteNo, () => this.run("no-remote", () => this.decline("remote", !declined)), { busy });
    const no = r.doing ? [] : [...(declined ? [el("p", { className: "good", textContent: `✓ ${t.remoteNoChosen}` })] : []), ...this.problem("no-remote"), el("div", {}, decline)];
    return declined ? [soft(t.remoteHelp), ...no] : [soft(t.remoteHelp), soft(t.remoteNeeds), ...problems, this.section(t.remoteParts, this.remoteParts(soft)), ...no];
  }

  // Three things, one after the other. Only the one to do now is explained.
  remoteParts(soft) {
    const t = this.t, r = this.remote, started = r.app === "started", signedIn = started && r.status === "Running";
    const now = !started || r.doing === "install" ? 0 : !signedIn && r.doing !== "connect" ? 1 : 2;
    const working = (text) => {
      const p = el("p", { textContent: text });
      p.setAttribute("aria-busy", "true");
      return [p];
    };
    const install = () => (r.doing ? working(t.installingIt)
      : [soft(t.installHelp), el("div", {}, this.button("install-remote", r.app ? t.startIt : t.installIt, () => this.doRemote("install"), { main: true, busy: this.working.has("remote-do") }))]);
    const signIn = () => {
      if (r.status === "NeedsMachineAuth") return [el("p", { textContent: t.approve }), el("div", {}, this.outside("to-machines", MACHINES_LINK, t.toMachines))];
      return r.link ? [soft(t.signInHelp), el("div", {}, this.outside("sign-in", r.link, t.toSignIn))] : [soft(t.waitsForLink)];
    };
    const connect = () => {
      if (r.doing) return working(r.doing === "stop" ? t.disconnecting : t.connecting);
      const waits = !r.proxy && r.why_not;
      return [
        el("p", { textContent: t.atTailscale }), soft(t.dnsHelp), el("div", {}, this.outside("to-dns", DNS_LINK, t.toDns)),
        ...(r.key_expires ? [soft(t.keyHelp), el("div", {}, this.outside("to-machines", MACHINES_LINK, t.toMachines))] : [el("p", { className: "good", textContent: `✓ ${t.keyOff}` })]),
        soft(r.proxy ? t.connectOnly : t.connectHelp), ...(waits ? [el("p", { textContent: t.notNow[r.why_not] })] : []),
        el("div", {}, this.button("connect-remote", r.proxy ? t.connectIt : t.connectRestart, () => this.doRemote("connect"), { main: true, disabled: !!waits, busy: this.working.has("remote-do") })),
      ];
    };
    return [["install", t.install, install], ["sign-in", t.signIn, signIn], ["connect", t.connect, connect]].map(([id, title, body], n) => {
      const row = this.row(`remote-${id}`, this.pair(`${n + 1}. ${title}`, n < now ? `✓ ${t.done}` : n === now ? t.nowThis : "", n < now ? "good" : ""), ...(n === now ? body() : []));
      row.dataset.state = n < now ? "done" : n === now ? "now" : "later";
      return row;
    });
  }

  remoteReady(soft) {
    const t = this.t, r = this.remote, todo = [];
    const ready = [this.row("remote-works", el("p", { className: "good", textContent: `✓ ${t.remoteWorks}` }), ...(r.address ? [soft(t.itsAddress), this.outside("remote-address", r.address, r.address)] : []))];
    const steps = el("ol", {}, ...t.phoneSteps(r.account).map((text) => el("li", { textContent: text })));
    const phone = this.row("remote-phone", ...(r.qr ? [picture(r.qr, t.code)] : []), steps, soft(t.tryIt),
      r.used ? el("p", { className: "good", textContent: `✓ ${t.usedAt(this.when(r.used))}` }) : soft(t.notUsed));
    if (r.key_expires) todo.push(this.row("remote-key", el("p", { textContent: t.keyEnds(this.when(r.key_expires)) }), soft(t.keyHelp), el("div", {}, this.outside("to-machines", MACHINES_LINK, t.toMachines))));
    if (r.address && r.url !== r.address) {
      todo.push(this.row("remote-url", ...(r.url ? [el("p", { textContent: t.otherUrl(r.url) })] : []), el("div", {}, this.button("use-address", t.useIt, () => this.doRemote("address"), { busy: r.doing === "address" }))));
    }
    todo.push(...r.local_only.map((u) => this.row(`local-${u.id}`, el("p", { textContent: t.localOnly(u.name) }), ...this.problem(`allow-${u.id}`),
      el("div", {}, this.button(`allow-${u.id}`, t.allow, () => this.allowOutside(u.id), { busy: this.working.has(`allow-${u.id}`) })))));
    if (!r.two_step) todo.push(this.row("two-step", soft(t.twoStep), el("div", {}, this.link(SECURITY_LINK, t.toSecurity))));
    const leave = r.doing === "stop" ? [soft(t.disconnecting)]
      : !this.leaving ? [this.button("leave-remote", t.disconnect, () => { this.leaving = true; this.draw(); })]
        : [el("p", { textContent: t.disconnectHelp }), el("div", { className: "line" }, this.button("leave-now", t.disconnectIt, () => this.doRemote("stop")), this.button("stay", t.cancel, () => { this.leaving = false; this.draw(); }))];
    return [this.section(null, ready), this.section(t.onPhone, [phone]), ...(todo.length ? [this.section(t.goodToDo, todo)] : []), el("div", { className: "page" }, ...leave)];
  }
};
