// "Tell me when a recording is ready": a system notification when a meeting finishes or fails while
// this tab is in the background. Off until turned on in Settings → General; the choice lives in this
// browser. Browsers allow notifications only on https or localhost, and only after the person says yes.
const KEY = "noterecall.notify";

export function notifySupported() {
  return typeof window !== "undefined" && "Notification" in window && window.isSecureContext;
}

// "on" | "off" | "blocked" (the browser said no) | "unsupported"
export function notifyState() {
  if (!notifySupported()) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  let on = false;
  try { on = localStorage.getItem(KEY) === "1"; } catch (e) { /* storage blocked */ }
  return on && Notification.permission === "granted" ? "on" : "off";
}

// Must run from a click: browsers only show the permission prompt for a user gesture.
export async function setNotify(on) {
  if (!notifySupported()) return "unsupported";
  if (on && Notification.permission !== "granted") {
    try { await Notification.requestPermission(); } catch (e) { /* old callback-only API: treated as no */ }
  }
  const granted = Notification.permission === "granted";
  try { localStorage.setItem(KEY, on && granted ? "1" : "0"); } catch (e) { /* storage blocked */ }
  return notifyState();
}

// A meeting just changed kind. Notify for ready/failed when the tab is not being looked at.
export function notifyFinished(meeting, kind, t) {
  if (notifyState() !== "on" || !document.hidden) return null;
  if (kind !== "ready" && kind !== "failed") return null;
  try {
    const n = new Notification(t(kind === "ready" ? "notify.ready" : "notify.failed"), {
      body: meeting.title || "", tag: "noterecall-" + meeting.id,
    });
    n.onclick = () => { window.focus(); location.hash = "#/m/" + meeting.id; n.close(); };
    return n;
  } catch (e) {
    return null;   // some browsers only allow notifications from a service worker
  }
}
