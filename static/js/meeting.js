// Meeting view coordinator: lifecycle, polling, tabs, and metadata.
// Composes meeting-player, meeting-transcript, and meeting-summary along domain seams.
import { statusKind } from "./home.js";
import { LOCALES, durationLabel } from "./format.js";
import { titleEditing } from "./title-edit.js";
import { askPanel } from "./ask.js";
import { comparePart } from "./compare.js";
import { tagEditing } from "./tags.js";
import { buildSlots, segmentAt, formatTime, rankSpeakers, speakerColors } from "./ribbon.js";
import { setTabTitle } from "./tabtitle.js";
import { meetingPlayer } from "./meeting-player.js";
import { meetingTranscript } from "./meeting-transcript.js";
import { meetingSummary, rewriteNote } from "./meeting-summary.js";

export { rewriteNote };

const POLL_MS = 2000;
const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Preserve getter descriptors when composing sub-modules (object spread would evaluate them early).
function compose(...parts) {
  const out = {};
  for (const part of parts) Object.defineProperties(out, Object.getOwnPropertyDescriptors(part));
  return out;
}

export function registerMeeting(Alpine) {
  Alpine.data("meeting", () => {
    // Non-reactive handles shared with player, transcript, and summary sub-modules.
    const ctx = {
      player: null,
      pollTimer: 0,
      followUntil: 0,
      ticket: 0,        // invalidates responses that arrive after the route changed
      plotObserver: null,
      rootEl: null,
      quietQuery: null, // a search set from a moment link: its watcher run must not jump to the first match
    };

    return compose(
      titleEditing(),
      askPanel(),
      comparePart(),
      tagEditing(),
      meetingPlayer(ctx),
      meetingTranscript(ctx),
      meetingSummary(ctx, Alpine),
      {

      id: null,
      state: "idle",   // idle | loading | missing | offline | waiting | ready
      meta: null,
      kind: "",        // queued | processing | ready | failed
      segments: [],
      ranking: [],     // speakers by talk time: [{ speaker, seconds, share, rank }]
      colors: new Map(),   // speaker -> colour, assigned by rank
      liveLines: [],   // while processing: lines transcribed so far, without speakers
      tab: "transcript",   // transcript | summary | ask | compare

      t(key, vars) { return Alpine.store("i18n").t(key, vars); },
      fmt: formatTime,

      init() {
        ctx.rootEl = this.$root;
        this.$watch("$store.route.id", (id) => this.open(id));
        // The same meeting at another moment (a second search result, a pasted link).
        this.$watch("$store.route.n", () => {
          if (this.state === "ready" && Alpine.store("route").id === this.id) this.applyMoment();
        });
        this.$watch("$store.app.titleVersion", () => {
          const d = Alpine.store("app").lastTitle;
          if (d) this.applyTitle(d.id, d.title);
        });
        this.$watch("query", () => {
          if (ctx.quietQuery === this.query) { ctx.quietQuery = null; return; }   // applyMoment already searched
          ctx.quietQuery = null;
          this.runSearch();
        });
        this.open(Alpine.store("route").id);
      },

      // ------------------------------------------------------------ loading
      open(id) {
        this.teardown();
        this.id = id;
        if (!id) { this.state = "idle"; return; }
        this.state = "loading";
        window.scrollTo(0, 0);
        this.load();
      },

      teardown() {
        ctx.ticket++;
        if (ctx.plotObserver) { ctx.plotObserver.disconnect(); ctx.plotObserver = null; }
        clearTimeout(ctx.pollTimer);
        if (ctx.player) { ctx.player.destroy(); ctx.player = null; }
        this.meta = null; this.kind = ""; this.segments = []; this.slots = []; this.lanes = []; this.ticks = []; this._plotW = 0;
        this.liveLines = [];
        this.ranking = []; this.colors = new Map(); this.speakersOpen = false; this.speakerFilter = ""; this.popRename = null;
        this.corrected = false; this.popMerge = null; this.mergeInto = null;
        this.total = 0; this.now = 0; this.activeIdx = -1;
        this.playing = false; this.audioError = false; this.menuOpen = false; this.editing = null;
        this.resetReview();
        this.summary = ""; this.summaryBlocks = []; this.summaryBusy = false; this.summaryNote = null; this.actionError = ""; this.busy = false;
        this.summaryStyle = "";
        this.tagDraft = ""; this.tagError = "";
        this.resetAsk();
        this.resetCompare();
      },

      // Back to a clean transcript view: no search, no rename, no open menu.
      resetReview() {
        this.tab = "transcript"; this.actionsOpen = false; this.renamingLine = -1;
        this.menuLine = -1; this.editLine = -1; this.delArmed = false;
        this.query = ""; this.matchTotal = 0; this.matchLines = {}; this.current = -1;
      },

      async load() {
        const mine = ctx.ticket;
        const again = () => { if (mine === ctx.ticket) ctx.pollTimer = setTimeout(() => this.load(), POLL_MS); };
        let res;
        try {
          res = await fetch(`/api/meetings/${this.id}`);
        } catch (e) {
          if (mine === ctx.ticket && !this.meta) this.state = "offline";
          return again();
        }
        if (mine !== ctx.ticket) return;
        if (res.status === 404) { this.state = "missing"; return; }
        if (!res.ok) { if (!this.meta) this.state = "offline"; return again(); }
        const body = await res.json();
        if (mine !== ctx.ticket) return;

        // Keep a title the user is editing or just saved; everything else comes from the server.
        const wasReady = this.state === "ready";
        this.meta = body.meta;
        this.kind = statusKind(body.meta.status);
        this.syncTitle();
        if (this.kind !== "ready") {
          this.state = "waiting";
          if (this.kind === "processing") await this.pullLive(mine);
          else this.liveLines = [];
          return again();
        }
        if (wasReady) return;
        this.liveLines = [];
        this.showTranscript(body);
        this.state = "ready";
        this.$nextTick(() => this.mountPlayer());
      },

      // While the recording is processed: fetch the lines transcribed since the last poll.
      async pullLive(mine) {
        let body;
        try {
          const res = await fetch(`/api/meetings/${this.id}/live?after=${this.liveLines.length}`);
          if (!res.ok) return;
          body = await res.json();
        } catch (e) { return; }   // the next poll tries again
        if (mine !== ctx.ticket) return;
        // fewer lines than we hold means a new job started (re-transcribe): start over
        if (body.total < this.liveLines.length) { this.liveLines = []; return; }
        if (!body.lines.length) return;
        // keep the reading position: follow the newest line only when the reader has scrolled to the end
        const doc = document.documentElement;
        const atEnd = window.scrollY > 0 && window.innerHeight + window.scrollY >= doc.scrollHeight - 80;
        this.liveLines.push(...body.lines);
        if (atEnd && this.liveLines.length > body.lines.length) {
          this.$nextTick(() => window.scrollTo({ top: doc.scrollHeight, behavior: reducedMotion() ? "auto" : "smooth" }));
        }
      },

      // The browser tab shows the meeting, and the percentage while it is processed.
      syncTitle() {
        if (!this.meta || Alpine.store("route").id !== this.id) return;
        setTabTitle({
          name: this.meta.title || "",
          progress: this.kind === "processing" ? this.meta.progress || 0 : null,
          failed: this.kind === "failed",
        });
      },

      // Put a finished meeting's transcript on screen (first load, or after corrections were discarded).
      showTranscript(body) {
        this.meta = body.meta;
        this.segments = body.segments || [];
        this.corrected = !!body.corrected;
        this.knownNames = body.known_names || [];
        this.setSummary(body.summary);
        this.total = Math.max(this.total, this.recordingLength(body.meta.duration));
        this.rebuild();
      },

      // Everything derived from the segments: talk-time ranking, colours, turns, and the ribbon lanes.
      rebuild() {
        this.ranking = rankSpeakers(this.segments);
        this.colors = speakerColors(this.ranking);
        this.slots = buildSlots(this.segments, this.total);
        this._plotW = 0;
        this.layoutRibbon();
        if (this.query.trim()) this.runSearch(false);
      },

      recordingLength(fromAudio) {
        const lastEnd = this.segments.reduce((m, s) => Math.max(m, s.end || 0), 0);
        return Math.max(fromAudio || 0, lastEnd);
      },

      // '#/m/<id>?t=754&q=firewall': open at that second, with the search filled in and that line's match current.
      applyMoment() {
        const { t, q } = Alpine.store("route");
        if (!q && t === null) return;
        this.selectTab("transcript");
        if (q) {
          if (q !== this.query) ctx.quietQuery = q;
          this.query = q;
          this.runSearch(t === null);
        }
        if (t === null) return;
        const idx = segmentAt(this.segments, t + 0.01);
        const here = (this.matchLines[idx] || []).find((p) => p.n >= 0);
        if (here) this.current = here.n;
        this.seekTo(t, false);
        this.pauseFollow();   // the search watcher must not pull the page elsewhere
        this.$nextTick(() => this.bringIntoView(idx));
      },

      retry() { return this.reprocess(`/api/meetings/${this.id}/retranscribe`); },

      // ------------------------------------------------------------ title
      applyTitle(id, title) { if (this.meta && this.meta.id === id) { this.meta.title = title; this.syncTitle(); } },
      titleSaved() {},

      // ------------------------------------------------------------ tabs
      selectTab(name, focus = false) {
        this.tab = name;
        if (name === "compare" && this.cmpState !== "ready") this.loadCompare();
        if (name === "ask") {
          this.checkAskModel();
          this.$nextTick(() => { if (!focus) this.$refs.askInput?.focus(); });
        }
        if (focus) this.$nextTick(() => ctx.rootEl.querySelector(`#tab-${name}`)?.focus());
      },
      onTabKey(e) {
        const names = ["transcript", "summary", "ask", ...(this.kind === "ready" && this.hasDraft() ? ["compare"] : [])];
        const at = names.indexOf(this.tab);
        let to = null;
        if (e.key === "ArrowRight") to = names[(at + 1) % names.length];
        else if (e.key === "ArrowLeft") to = names[(at + names.length - 1) % names.length];
        else if (e.key === "Home") to = names[0];
        else if (e.key === "End") to = names[names.length - 1];
        else return;
        e.preventDefault();
        this.selectTab(to, true);
      },

      // ------------------------------------------------------------ meta line & status
      get metaLine() {
        const m = this.meta;
        if (!m) return "";
        const lang = LOCALES[Alpine.store("i18n").lang] || "en-GB";
        const when = new Date(m.created);
        const parts = [
          when.toLocaleDateString(lang, { weekday: "short", day: "numeric", month: "short" }) + " " +
            when.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit", hour12: false }),
        ];
        if (m.duration) parts.push(durationLabel(m.duration, (k, v) => this.t(k, v)));
        const n = m.num_speakers_found;
        if (n) parts.push(this.t(n === 1 ? "meeting.speakers.one" : "meeting.speakers.other", { n }));
        if (m.detected_language) {
          const known = ["ms", "en"].includes(m.detected_language);
          parts.push(this.t("meeting.lang", { lang: known ? this.t("lang." + m.detected_language) : m.detected_language.toUpperCase() }));
        }
        if (m.diarizer) parts.push(this.t("meeting.spkby", { model: this.diarizerName(m.diarizer) }));
        return parts.join(" · ");
      },
      diarizerName(d) {
        if (d === "nemotron") return this.t("meeting.spkby.nemotron");
        if (d === "standard") return this.t("meeting.spkby.standard");
        return this.t("meeting.spkby.fellback");   // "standard (...)": Nemotron was chosen but not used
      },

      get fellBack() { return this.state === "ready" && String(this.meta?.diarizer || "").startsWith("standard ("); },
      get fallbackReason() {
        const fb = this.meta?.diarizer_fallback;
        if (!fb) return this.t("fb.reason.unknown");
        const key = "fb.reason." + fb.code;
        const text = this.t(key);
        return text === key ? this.t("fb.reason.error") : text;
      },
      get fallbackDetail() {
        const fb = this.meta?.diarizer_fallback;
        return fb && ["error", "out_of_memory"].includes(fb.code) ? fb.detail : "";
      },

      stageName() {
        const key = `stage.${this.meta?.status}`;
        const text = this.t(key);
        return text === key ? this.t("stage.unknown") : text;
      },
      errorText() {
        const key = this.meta?.error_code ? "error." + this.meta.error_code : "";
        const text = key ? this.t(key) : "";
        return text && text !== key ? text : this.meta?.error || this.t("row.error_unknown");
      },
      },
    );
  });
}
