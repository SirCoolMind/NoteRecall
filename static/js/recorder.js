// Record in the browser: the microphone straight into the queue, as a .webm (Opus) file, which the
// server already accepts. Spread into the Home component; it supplies acceptFiles() and t().
// Browsers allow the microphone only on https or localhost, after the person says yes.

const TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];

export function recordingSupported() {
  return typeof window !== "undefined" && window.isSecureContext && !!navigator.mediaDevices?.getUserMedia
    && typeof window.MediaRecorder === "function";
}

export function pickType(isSupported = (t) => window.MediaRecorder.isTypeSupported(t)) {
  return TYPES.find((t) => { try { return isSupported(t); } catch (e) { return false; } }) || "";
}

export function extensionFor(type) {
  if (type.startsWith("audio/ogg")) return "ogg";
  if (type.startsWith("audio/mp4")) return "m4a";
  return "webm";
}

// "Recording 2026-12-08 14-05" — the server uses the file name as the first title.
export function recordingName(date, ext) {
  const p = (n) => String(n).padStart(2, "0");
  return `Recording ${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())} ${p(date.getHours())}-${p(date.getMinutes())}.${ext}`;
}

export function elapsedLabel(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  const p = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${p(m)}:${p(r)}` : `${p(m)}:${p(r)}`;
}

export function recorderPart() {
  // Not reactive on purpose: media objects must not be wrapped in proxies.
  let rec = null, stream = null, chunks = [], timer = 0, startedAt = 0, keep = true;

  const release = () => {
    clearInterval(timer);
    stream?.getTracks().forEach((t) => t.stop());
    stream = null; rec = null;
    window.removeEventListener("beforeunload", warnLeave);
  };
  // Leaving mid-recording loses it: let the browser ask first.
  const warnLeave = (e) => { e.preventDefault(); e.returnValue = ""; };

  return {
    canRecord: recordingSupported(),
    recState: "idle",      // idle | asking | recording | error
    recSeconds: 0,
    recError: "",

    async startRecording() {
      if (this.recState !== "idle" && this.recState !== "error") return;
      if (this.locked) return;
      this.recError = "";
      this.recState = "asking";
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      } catch (e) {
        release();
        this.recState = "error";
        this.recError = this.t(e && e.name === "NotAllowedError" ? "rec.denied" : "rec.no_mic");
        return;
      }
      const type = pickType();
      rec = new MediaRecorder(stream, type ? { mimeType: type, audioBitsPerSecond: 64000 } : undefined);
      chunks = []; keep = true;
      rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
      rec.onstop = () => {
        const used = rec?.mimeType || type || "audio/webm";
        const ext = extensionFor(used);
        const blob = new Blob(chunks, { type: used.split(";")[0] });
        const started = new Date(startedAt);
        release();
        chunks = [];
        this.recState = "idle";
        this.recSeconds = 0;
        if (keep && blob.size) this.acceptFiles([new File([blob], recordingName(started, ext), { type: blob.type })]);
      };
      rec.start(1000);   // a chunk a second, so a crash mid-way loses little
      startedAt = Date.now();
      this.recSeconds = 0;
      this.recState = "recording";
      timer = setInterval(() => { this.recSeconds = (Date.now() - startedAt) / 1000; }, 250);
      window.addEventListener("beforeunload", warnLeave);
      this.announcement = this.t("rec.started");
    },
    stopRecording() {
      if (this.recState !== "recording" || !rec) return;
      keep = true;
      rec.stop();
      this.announcement = this.t("rec.stopped");
    },
    cancelRecording() {
      if (!rec) return;
      keep = false;
      rec.stop();
      this.announcement = this.t("rec.cancelled");
    },
    recClock() { return elapsedLabel(this.recSeconds); },
  };
}
