// Record while transcribing. The microphone is turned into 16 kHz mono PCM on the audio thread
// (pcm-worklet.js) and streamed to the server, which writes a first draft of the transcript a few
// seconds behind (live.py) and shows it here as it comes. On Stop the whole recording is
// transcribed again by the normal queue, and the meeting's Compare tab sets the two side by side.
// Spread into the Home component; it supplies t(), language, speakers and announcement.
// Browsers allow the microphone only on https or localhost, after the person says yes.

const POLL_MS = 1500;
const BEHIND_SECONDS = 30;     // the draft is this far behind the recording: say so

export function recordingSupported() {
  return typeof window !== "undefined" && window.isSecureContext && !!navigator.mediaDevices?.getUserMedia
    && typeof window.AudioWorkletNode === "function";
}

// "Recording 2026-12-08 14-05": the first title of the meeting.
export function recordingTitle(date) {
  const p = (n) => String(n).padStart(2, "0");
  return `Recording ${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())} ${p(date.getHours())}-${p(date.getMinutes())}`;
}

export function elapsedLabel(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  const p = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${p(m)}:${p(r)}` : `${p(m)}:${p(r)}`;
}

// Joins blocks of samples into one request body.
export function joinBlocks(blocks) {
  const out = new Int16Array(blocks.reduce((n, b) => n + b.length, 0));
  let at = 0;
  for (const b of blocks) { out.set(b, at); at += b.length; }
  return out;
}

const pause = (ms) => new Promise((r) => setTimeout(r, ms));

export function recorderPart() {
  // Not reactive on purpose: media objects must not be wrapped in proxies.
  let stream = null, ctx = null, node = null, mid = null;
  let blocks = [], sent = 0, sending = false, gone = false;
  let clock = 0, poller = 0, startedAt = 0;

  // Leaving mid-recording stops it: let the browser ask first.
  const warnLeave = (e) => { e.preventDefault(); e.returnValue = ""; };

  const release = () => {
    clearInterval(clock); clearInterval(poller);
    stream?.getTracks().forEach((t) => t.stop());
    try { node?.disconnect(); } catch (e) { /* already gone */ }
    ctx?.close().catch(() => {});
    stream = null; ctx = null; node = null;
    window.removeEventListener("beforeunload", warnLeave);
  };

  return {
    canRecord: recordingSupported(),
    recState: "idle",      // idle | asking | recording | finishing | error
    recSeconds: 0,
    recError: "",
    recId: "",             // the meeting being recorded (and, after Stop, the one to open)
    liveLines: [],         // the draft so far: [{ start, end, text }]
    liveError: "",         // the draft stopped (the recording goes on)
    liveBehind: false,
    liveLost: false,       // the server did not take the last audio; it is kept and sent again
    liveDone: false,       // stopped and queued: the panel stays until closed

    async startRecording() {
      if (!["idle", "error"].includes(this.recState) || this.locked) return;
      const self = this;
      Object.assign(this, { recError: "", recState: "asking", liveLines: [], liveError: "", liveBehind: false,
                            liveLost: false, liveDone: false, recId: "" });
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
      } catch (e) {
        release();
        this.recState = "error";
        this.recError = this.t(e && e.name === "NotAllowedError" ? "rec.denied" : "rec.no_mic");
        return;
      }
      try {
        const res = await fetch("/api/live", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ language: this.language, num_speakers: Number(this.speakers) || 0, title: recordingTitle(new Date()) }),
        });
        if (!res.ok) throw new Error(String(res.status));
        mid = (await res.json()).id;
        ctx = new AudioContext();
        await ctx.audioWorklet.addModule("/static/js/pcm-worklet.js");
        const source = ctx.createMediaStreamSource(stream);
        node = new AudioWorkletNode(ctx, "pcm-tap");
        const mute = ctx.createGain();
        mute.gain.value = 0;   // the node must reach the speakers to run; silently
        source.connect(node); node.connect(mute); mute.connect(ctx.destination);
      } catch (e) {
        if (mid) fetch(`/api/live/${mid}/cancel`, { method: "POST" }).catch(() => {});
        release();
        mid = null;
        this.recState = "error";
        this.recError = this.t("rec.server");
        return;
      }
      blocks = []; sent = 0; sending = false; gone = false;
      this.recId = mid;

      // One request at a time, carrying everything waiting; a failed one is sent again.
      const pump = async () => {
        if (sending || gone || !blocks.length) return;
        sending = true;
        const n = blocks.length, body = joinBlocks(blocks);
        try {
          const res = await fetch(`/api/live/${mid}/audio?offset=${sent}`, {
            method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: body.buffer,
          });
          if (res.status === 404 || res.status === 409) gone = true;   // stopped on the server
          else if (!res.ok) throw new Error(String(res.status));
          blocks.splice(0, n); sent += body.length;
          self.liveLost = false;
        } catch (e) {
          self.liveLost = true;
          await pause(1000);
        }
        sending = false;
        if (blocks.length) pump();
      };
      node.port.onmessage = (e) => { blocks.push(new Int16Array(e.data)); pump(); };
      this._pump = pump;
      this._drained = async (ms) => {
        const until = Date.now() + ms;
        while ((sending || blocks.length) && !gone && Date.now() < until) { pump(); await pause(100); }
      };

      startedAt = Date.now();
      this.recSeconds = 0;
      this.recState = "recording";
      clock = setInterval(() => { self.recSeconds = (Date.now() - startedAt) / 1000; }, 250);
      poller = setInterval(() => self.pollDraft(), POLL_MS);
      window.addEventListener("beforeunload", warnLeave);
      this.announcement = this.t("rec.started");
      this.refresh?.();   // the schedule lists it as recording
    },

    // The draft lines written since the last look.
    async pollDraft() {
      const id = this.recId;
      if (!id) return null;
      try {
        const res = await fetch(`/api/live/${id}?after=${this.liveLines.length}`);
        if (!res.ok) return null;
        const v = await res.json();
        if (id !== this.recId) return null;
        if (v.lines.length) this.liveLines.push(...v.lines);
        this.liveError = v.error ? this.t("rec.live.failed") : "";
        this.liveBehind = v.recorded != null && v.recorded - v.transcribed > BEHIND_SECONDS;
        if (v.lines.length) this.$nextTick(() => {
          const box = this.$refs.liveLines;
          if (box && box.scrollHeight - box.scrollTop - box.clientHeight < 80) box.scrollTop = box.scrollHeight;
        });
        return v;
      } catch (e) {
        return null;
      }
    },

    async stopRecording() {
      if (this.recState !== "recording") return;
      this.recState = "finishing";
      clearInterval(clock);
      this.announcement = this.t("rec.stopped");
      node?.port.postMessage("flush");
      await pause(150);                 // the last half second comes back from the audio thread
      stream?.getTracks().forEach((t) => t.stop());
      await this._drained(20000);
      await fetch(`/api/live/${mid}/finish`, { method: "POST" }).catch(() => {});
      clearInterval(poller);
      // The end of the recording is transcribed now; wait for it (briefly) so the draft is whole.
      for (let i = 0; i < 40; i++) {
        const v = await this.pollDraft();
        if (!v || v.state === "done") break;
        await pause(750);
      }
      release();
      mid = null;
      this.recState = "idle";
      this.recSeconds = 0;
      this.liveDone = true;
      this.liveBehind = false;
      this.announcement = this.t("rec.queued");
      this.refresh?.();
    },

    async cancelRecording() {
      if (!["recording", "finishing"].includes(this.recState)) return;
      const id = mid;
      release();
      gone = true; blocks = []; mid = null;
      if (id) await fetch(`/api/live/${id}/cancel`, { method: "POST" }).catch(() => {});
      Object.assign(this, { recState: "idle", recSeconds: 0, recId: "", liveLines: [], liveDone: false, liveError: "" });
      this.announcement = this.t("rec.cancelled");
      this.refresh?.();
    },

    closeDraft() {
      Object.assign(this, { liveLines: [], liveDone: false, recId: "", liveError: "" });
    },

    recClock() { return elapsedLabel(this.recSeconds); },
    liveTime(s) { return elapsedLabel(s); },
    showDraft() { return this.recState === "recording" || this.recState === "finishing" || this.liveDone; },
  };
}
