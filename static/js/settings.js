// Settings modal contents (one panel per tab). Registered from app.js as Alpine.data("settings").
// Every field autosaves through POST /api/config: choices save at once, text fields after a pause.
// Each section shows its own Saving / Saved / Not saved state; there is no Save button.

import { SPEAKER_CHOICES } from "./segmented.js";
import { notifyState, setNotify } from "./notify.js";

const SECTIONS = ["engine", "device", "defaults", "links", "speakers", "spkmodel", "interface", "ai", "style", "vocab", "notify", "watch", "voices"];
const NEMO_STEPS = ["nemo_toolkit", "nemotron_model"];
const QWEN_STEPS = ["qwen_asr_pkg", "qwen_asr_model"];
export const QWEN_MODELS = ["Qwen/Qwen3-ASR-1.7B", "Qwen/Qwen3-ASR-0.6B"];
const ENGINES = ["local", "qwen3", "gemini"];
const LOCAL_ENGINES = ["local", "qwen3"];
const SAVED_VISIBLE_MS = 2500;
const TEXT_DEBOUNCE_MS = 700;
const WHISPER_MODELS = ["large-v3", "medium"];

// Mirrors installer.needed(): "speakers" (speaker detection) is needed by both local engines.
export function checkState(check, engine) {
  if (check.ok) return "ok";
  const needed = check.req === "always" || check.req === engine
    || (check.req === "speakers" && LOCAL_ENGINES.includes(engine));
  if (needed) return "missing";
  return check.req === "optional" ? "optional" : "not_needed";
}

export function registerSettings(Alpine) {
  Alpine.data("settings", () => ({
    loaded: false,
    loadFailed: false,

    // values (mirrors /api/config)
    engine: "local",
    device: "auto",
    whisperModel: "large-v3",
    qwenModel: QWEN_MODELS[0],
    geminiModel: "",
    defaultLanguage: "",
    defaultSpeakers: "0",
    diarizer: "standard",   // speaker model: "standard" | "nemotron" (experimental)
    nemoConfirm: false,     // the soft-gate warning is open, waiting for "Use anyway"
    youtubeLinks: false,    // optional: Home also takes a YouTube link
    speakerChoices: SPEAKER_CHOICES,
    hasKey: false,
    keyTail: "",
    keyDraft: "",
    keyTest: null,          // { state: "testing" | "ok" | "bad" | "info", detail }

    // your own AI model (OpenAI-compatible) and how summaries are written
    aiEnabled: false,
    aiUrl: "",
    aiUrlLocal: false,
    aiModel: "",
    hasAiKey: false,
    aiKeyTail: "",
    aiKeyDraft: "",
    aiTest: null,           // { state: "testing" | "ok" | "bad" | "net", detail }
    aiProvider: null,       // from /api/status: { kind, model, local } or null
    summaryStyle: "standard",
    summaryPrompt: "",
    vocabulary: "",         // names and terms, one per line
    notify: notifyState(),  // on | off | blocked | unsupported (kept in this browser)
    watchFolder: "",
    rememberVoices: false,
    voiceList: [],          // from /api/voices: [{ name, count }]
    watchInfo: null,        // from /api/watch: { state, path, last_added, every }
    restoring: false,
    hasPassword: false,
    pwCurrent: "", pwNew: "", pwAgain: "", pwBusy: false,
    pwNote: null,           // { kind: "ok" | "bad", text }
    restoreNote: null,      // { kind: "ok" | "bad", text }

    // per-section save state: idle | saving | saved | error
    sec: Object.fromEntries(SECTIONS.map((s) => [s, { state: "idle", inflight: 0, failed: {}, timer: null }])),

    // status from /api/status and /api/setup
    runtime: null,          // device string reported by the server
    checks: null,
    checksState: "idle",    // idle | loading | error

    _chain: Promise.resolve(),
    _statusTimer: null,

    t(key, vars) { return Alpine.store("i18n").t(key, vars); },

    async init() {
      this.$watch("$store.app.setupChecksN", () => {
        const detail = Alpine.store("app").setupChecks;
        if (!detail) return;
        this.checks = detail.checks;
        this.checksState = "idle";
      });
      if (Alpine.store("app").setupChecks) {
        this.checks = Alpine.store("app").setupChecks.checks;
        this.checksState = "idle";
      }
      this.$watch("$store.app.settingsOpenN", () => {
        this.onOpen({ tab: Alpine.store("app").settingsTab });
      });
      await this.loadConfig();
      this.refreshStatus();
    },

    // ---------------------------------------------------------------- load
    async loadConfig() {
      try {
        const res = await fetch("/api/config");
        if (!res.ok) throw new Error(String(res.status));
        this.applyConfig(await res.json());
        this.loaded = true;
        this.loadFailed = false;
      } catch (e) {
        this.loadFailed = true;
      }
    },

    applyConfig(cfg) {
      this.engine = ENGINES.includes(cfg.engine) ? cfg.engine : "local";
      this.qwenModel = QWEN_MODELS.includes(cfg.qwen_asr_model) ? cfg.qwen_asr_model : QWEN_MODELS[0];
      this.device = cfg.device === "cpu" ? "cpu" : "auto";
      this.whisperModel = cfg.whisper_model || "large-v3";
      this.geminiModel = cfg.gemini_model || "";
      this.defaultLanguage = ["ms", "en"].includes(cfg.default_language) ? cfg.default_language : "";
      const n = Number(cfg.default_speakers);
      this.defaultSpeakers = this.speakerChoices.includes(n) ? String(n) : "0";
      this.diarizer = cfg.diarizer === "nemotron" ? "nemotron" : "standard";
      this.youtubeLinks = cfg.youtube_links === true;
      this.aiEnabled = cfg.ai_enabled === true;
      this.aiUrl = cfg.ai_url || "";
      this.aiModel = cfg.ai_model || "";
      this.summaryStyle = cfg.summary_style || "standard";
      this.summaryPrompt = cfg.summary_prompt || "";
      this.vocabulary = cfg.vocabulary || "";
      this.watchFolder = cfg.watch_folder || "";
      this.rememberVoices = cfg.remember_voices === true;
      this.hasPassword = cfg.has_password === true;
      this.noteKey(cfg);
    },

    noteKey(cfg) {
      this.hasKey = !!cfg.has_key;
      const masked = cfg.gemini_api_key_masked || "";
      this.keyTail = masked.startsWith("…") ? masked : "";
      this.hasAiKey = !!cfg.has_ai_key;
      const aiMasked = cfg.ai_api_key_masked || "";
      this.aiKeyTail = aiMasked.startsWith("…") ? aiMasked : "";
      this.aiUrlLocal = !!cfg.ai_url_local;
    },

    // The modal just opened: read the live status again.
    onOpen() { this.notify = notifyState(); this.loadWatch(); this.loadVoices(); return this.refreshStatus(); },

    // ---------------------------------------------------------------- watch folder
    async loadWatch() {
      try { this.watchInfo = await (await fetch("/api/watch")).json(); } catch (e) { this.watchInfo = null; }
    },
    async saveWatch() {
      await this.send("watch", { watch_folder: this.watchFolder.trim() });
      this.loadWatch();
    },
    get watchText() {
      const w = this.watchInfo;
      if (!w || w.state !== "ok") return "";
      const last = (w.last_added || [])[0];
      return last ? this.t("set.watch.ok_last", { file: last.file }) : this.t("set.watch.ok");
    },

    // ---------------------------------------------------------------- optional password
    async savePassword() {
      this.pwNote = null;
      if (this.pwNew && this.pwNew !== this.pwAgain) { this.pwNote = { kind: "bad", text: this.t("set.pw.err.mismatch") }; return; }
      this.pwBusy = true;
      try {
        const res = await fetch("/api/config/password", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ current: this.pwCurrent, new: this.pwNew }),
        });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) {
          const key = "set.pw.err." + out.detail;
          this.pwNote = { kind: "bad", text: this.t(key) === key ? this.t("set.error") : this.t(key) };
        } else {
          const was = this.hasPassword;
          this.hasPassword = !!out.has_password;
          this.pwNote = { kind: "ok", text: this.t(!this.hasPassword ? "set.pw.removed" : was ? "set.pw.changed" : "set.pw.saved") };
          this.pwCurrent = ""; this.pwNew = ""; this.pwAgain = "";
        }
      } catch (e) {
        this.pwNote = { kind: "bad", text: this.t("set.key.net") };
      }
      this.pwBusy = false;
    },
    async signOut() {
      await fetch("/api/logout", { method: "POST" }).catch(() => {});
      location.assign("/login");
    },

    // ---------------------------------------------------------------- backup and restore
    async restoreBackup(e) {
      const file = e.target.files[0];
      e.target.value = "";
      if (!file) return;
      this.restoring = true;
      this.restoreNote = null;
      try {
        const body = new FormData();
        body.append("file", file);
        const res = await fetch("/api/restore", { method: "POST", body });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) {
          const key = "set.backup.err." + out.detail;
          this.restoreNote = { kind: "bad", text: this.t(key) === key ? this.t("set.backup.err.other") : this.t(key) };
        } else {
          const n = (out.restored || []).length;
          this.restoreNote = { kind: "ok", text: this.t(n === 1 ? "set.backup.done.one" : "set.backup.done.other", { n }) };
          Alpine.store("app").notifyMeetingsChanged();
        }
      } catch (err) {
        this.restoreNote = { kind: "bad", text: this.t("set.key.net") };
      }
      this.restoring = false;
    },

    // ---------------------------------------------------------------- remembered voices
    async loadVoices() {
      try { this.voiceList = await (await fetch("/api/voices")).json(); } catch (e) { this.voiceList = []; }
    },
    setVoices(on) {
      this.rememberVoices = on;
      this.send("voices", { remember_voices: on });
    },
    async forgetVoice(name) {
      const ask = name === null ? this.t("set.voices.confirm_all") : this.t("set.voices.confirm", { name });
      if (!window.confirm(ask)) return;
      const url = name === null ? "/api/voices" : "/api/voices/" + encodeURIComponent(name);
      try { await fetch(url, { method: "DELETE" }); } catch (e) { /* the list below says what is left */ }
      await this.loadVoices();
      this.flash("voices");
    },

    async toggleNotify(on) {
      this.notify = await setNotify(on);
      this.flash("notify");
    },

    // ---------------------------------------------------------------- status and checks
    refreshStatus() {
      clearTimeout(this._statusTimer);
      this.checksState = this.checks ? this.checksState : "loading";
      return Promise.all([
        fetch("/api/status").then((r) => (r.ok ? r.json() : Promise.reject(r))).then((s) => { this.runtime = s.device || ""; this.aiProvider = s.ai_provider || null; }).catch(() => {}),
        // The shared setup store owns /api/setup; it announces fresh checks with a "setup-checks" event.
        Alpine.store("setup").refresh().then(() => {
          if (Alpine.store("setup").error && !this.checks) this.checksState = "error";
        }),
      ]);
    },
    refreshSoon() {
      clearTimeout(this._statusTimer);
      this._statusTimer = setTimeout(() => this.refreshStatus(), 400);
    },

    get checkRows() {
      return (this.checks || []).map((c) => ({ id: c.id, state: checkState(c, this.engine) }));
    },
    get missingCount() { return this.checkRows.filter((r) => r.state === "missing").length; },
    checkName(id) {
      const key = "set.check." + id;
      const text = this.t(key);
      return text === key ? ((this.checks || []).find((c) => c.id === id) || {}).name || id : text;
    },
    checkIcon(state) { return state === "ok" ? "check" : state === "missing" ? "alert-triangle" : "minus"; },

    get runtimeText() {
      const d = this.runtime;
      if (d === null) return this.t("set.status.unknown");
      if (d.startsWith("cuda")) return this.t("set.status.gpu");
      if (d.startsWith("cpu")) return this.t("set.status.cpu");
      return this.t("set.status.idle");
    },
    // Which summary writer runs now: a local Ollama model when one is found, else the built-in extractive one.
    get summaryProvider() {
      if (this.aiProvider && this.aiProvider.kind === "custom") return "custom";
      const c = (this.checks || []).find((x) => x.id === "ollama");
      return c && c.ok ? "ollama" : "builtin";
    },
    get modelCheck() { return (this.checks || []).find((c) => c.id === "whisper_model"); },
    get modelText() {
      const c = this.modelCheck;
      if (!c) return this.t("set.status.unknown");
      return c.ok ? this.t("set.status.model_ok") : this.t("set.status.model_missing");
    },

    // ---------------------------------------------------------------- saving
    send(section, patch) {
      const s = this.sec[section];
      clearTimeout(s.timer);
      s.inflight++;
      s.state = "saving";
      const job = this._chain.then(async () => {
        try {
          const res = await fetch("/api/config", {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch),
          });
          if (!res.ok) throw new Error(String(res.status));
          const cfg = await res.json();
          this.noteKey(cfg);
          for (const k of Object.keys(patch)) delete s.failed[k];
          return true;
        } catch (e) {
          Object.assign(s.failed, patch);
          return false;
        } finally {
          s.inflight--;
          if (s.inflight === 0) this.settle(section);
        }
      });
      this._chain = job.catch(() => {});
      return job;
    },

    settle(section) {
      const s = this.sec[section];
      if (Object.keys(s.failed).length) { s.state = "error"; return; }
      s.state = "saved";
      s.timer = setTimeout(() => { if (s.state === "saved") s.state = "idle"; }, SAVED_VISIBLE_MS);
    },

    // Section changes that are not server round-trips (interface prefs live in this browser).
    flash(section) {
      const s = this.sec[section];
      clearTimeout(s.timer);
      s.state = "saved";
      s.timer = setTimeout(() => { if (s.state === "saved") s.state = "idle"; }, SAVED_VISIBLE_MS);
    },

    retry(section) { this.send(section, { ...this.sec[section].failed }).then(() => this.refreshSoon()); },

    stateText(section) {
      const key = { saving: "set.saving", saved: "set.saved", error: "set.error" }[this.sec[section].state];
      return key ? this.t(key) : "";
    },
    stateIcon(section) {
      const state = this.sec[section].state;
      return state === "saved" ? "check" : state === "error" ? "alert-triangle" : state === "saving" ? "loader" : "check";
    },

    // ---------------------------------------------------------------- engine and key
    setEngine(value) {
      this.engine = value;
      this.send("engine", { engine: value }).then(() => this.refreshSoon());
    },
    saveModel() {
      const model = this.geminiModel.trim();
      if (model) this.send("engine", { gemini_model: model });
    },
    async saveKey() {
      const key = this.keyDraft.trim();
      if (!key) return;
      const ok = await this.send("engine", { gemini_api_key: key });
      if (ok && this.keyDraft.trim() === key) this.keyDraft = "";   // never keep the key on screen
      if (ok) { this.keyTest = null; this.refreshSoon(); }
    },
    async testKey() {
      const typed = this.keyDraft.trim();
      if (!typed && !this.hasKey) { this.keyTest = { state: "info", detail: "" }; return; }
      this.keyTest = { state: "testing", detail: "" };
      try {
        const res = await fetch("/api/config/test-gemini", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(typed ? { gemini_api_key: typed } : {}),
        });
        const out = await res.json();
        this.keyTest = { state: out.ok ? "ok" : "bad", detail: out.ok ? "" : String(out.message || "") };
      } catch (e) {
        this.keyTest = { state: "net", detail: "" };
      }
    },
    get keyTestText() {
      const r = this.keyTest;
      if (!r) return "";
      return this.t({ testing: "set.key.testing", ok: "set.key.ok", bad: "set.key.bad", info: "set.key.nokey", net: "set.key.net" }[r.state]);
    },
    get keyTestIcon() {
      const r = this.keyTest;
      return r && r.state === "ok" ? "check" : r && r.state === "testing" ? "loader" : "alert-triangle";
    },

    // ---------------------------------------------------------------- your own AI model
    setAi(patch) {
      if ("ai_enabled" in patch) this.aiEnabled = patch.ai_enabled;
      this.aiTest = null;
      this.send("ai", patch).then(() => this.refreshSoon());
    },
    async saveAiKey() {
      const key = this.aiKeyDraft.trim();
      if (!key) return;
      const ok = await this.send("ai", { ai_api_key: key });
      if (ok && this.aiKeyDraft.trim() === key) this.aiKeyDraft = "";   // never keep the key on screen
      if (ok) { this.aiTest = null; this.refreshSoon(); }
    },
    clearAiKey() { this.send("ai", { ai_api_key_clear: true }); },
    async testAi() {
      this.aiTest = { state: "testing", detail: "" };
      try {
        const res = await fetch("/api/config/test-ai", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ai_url: this.aiUrl.trim(), ai_model: this.aiModel.trim(), ai_api_key: this.aiKeyDraft.trim() }),
        });
        const out = await res.json();
        this.aiTest = { state: out.ok ? "ok" : "bad", detail: out.ok ? "" : String(out.message || "") };
      } catch (e) {
        this.aiTest = { state: "net", detail: "" };
      }
    },
    get aiTestText() {
      const r = this.aiTest;
      if (!r) return "";
      return this.t({ testing: "set.key.testing", ok: "set.ai.ok", bad: "set.ai.bad", net: "set.key.net" }[r.state]);
    },
    setStyle(name) {
      this.summaryStyle = name;
      this.send("style", { summary_style: name });
    },

    // ---------------------------------------------------------------- device and model
    setDevice(value) {
      this.device = value;
      this.send("device", { device: value }).then(() => this.refreshSoon());
    },
    setWhisper(value) {
      this.whisperModel = value;
      this.send("device", { whisper_model: value }).then(() => this.refreshSoon());
    },
    get whisperChoices() {
      return WHISPER_MODELS.includes(this.whisperModel) ? WHISPER_MODELS : [...WHISPER_MODELS, this.whisperModel];
    },
    whisperLabel(name) {
      return WHISPER_MODELS.includes(name) ? this.t("set.whisper." + name) : this.t("set.whisper.other", { name });
    },

    // ---------------------------------------------------------------- speaker model (Nemotron-3 is optional)
    get nemoGate() { return Alpine.store("setup").diarizerGate || { ok: true, reasons: [] }; },
    get nemoGateText() {
      const g = this.nemoGate;
      if (g.ok) return "";
      if (g.reasons.includes("no_gpu")) return this.t("set.spk.nemo.gate.no_gpu");
      return g.reasons.map((r) => this.t("set.spk.nemo.gate." + r, { gb: ((g.vram_mb || 0) / 1024).toFixed(1) })).join(" ");
    },
    nemoCheck(id) { return (this.checks || []).find((c) => c.id === id); },
    get nemoReady() { return NEMO_STEPS.every((id) => (this.nemoCheck(id) || {}).ok); },
    nemoItem(id) { return (Alpine.store("setup").install.items || {})[id] || null; },
    get nemoInstalling() {
      return NEMO_STEPS.some((id) => ["pending", "running"].includes((this.nemoItem(id) || {}).state));
    },
    get nemoProgress() {
      const it = NEMO_STEPS.map((id) => this.nemoItem(id)).find((x) => x && x.state === "running");
      return it && typeof it.progress === "number" ? Math.round(it.progress * 100) : null;
    },
    get nemoStatusText() {
      const running = NEMO_STEPS.find((id) => (this.nemoItem(id) || {}).state === "running");
      if (running) {
        const it = this.nemoItem(running);
        return this.t("set.spk.nemo.step." + running) + (it.message ? " · " + it.message : "");
      }
      if (this.nemoInstalling) return this.t("set.spk.nemo.installing");
      const bad = NEMO_STEPS.map((id) => this.nemoItem(id)).find((x) => x && x.state === "failed");
      if (bad) return this.t("set.spk.nemo.failed", { reason: bad.message });
      return this.t("set.spk.nemo.missing");
    },
    setDiarizer(value, ev) {
      if (value === "nemotron" && !this.nemoGate.ok && this.diarizer !== "nemotron") {
        this.nemoConfirm = true;      // soft gate: ask once; the radio goes back until confirmed
        if (ev) {
          const std = ev.target.closest("fieldset").querySelector('input[value="standard"]');
          if (std) std.checked = true;
        }
        return;
      }
      this.nemoConfirm = false;
      this.diarizer = value;
      this.send("spkmodel", { diarizer: value }).then(() => this.refreshSoon());
    },
    confirmNemo() {
      this.nemoConfirm = false;
      this.diarizer = "nemotron";
      this.send("spkmodel", { diarizer: "nemotron" }).then(() => this.refreshSoon());
    },
    // ---------------------------------------------------------------- Qwen3-ASR engine (optional)
    setQwenModel(value) {
      this.qwenModel = value;
      this.send("engine", { qwen_asr_model: value }).then(() => this.refreshSoon());
    },
    get qwenReady() { return QWEN_STEPS.every((id) => (this.nemoCheck(id) || {}).ok); },
    get qwenInstalling() {
      return QWEN_STEPS.some((id) => ["pending", "running"].includes((this.nemoItem(id) || {}).state));
    },
    get qwenProgress() {
      const it = QWEN_STEPS.map((id) => this.nemoItem(id)).find((x) => x && x.state === "running");
      return it && typeof it.progress === "number" ? Math.round(it.progress * 100) : null;
    },
    get qwenStatusText() {
      const running = QWEN_STEPS.find((id) => (this.nemoItem(id) || {}).state === "running");
      if (running) {
        const it = this.nemoItem(running);
        return this.t("set.qwen.step." + running) + (it.message ? " · " + it.message : "");
      }
      if (this.qwenInstalling) return this.t("set.qwen.installing");
      const bad = QWEN_STEPS.map((id) => this.nemoItem(id)).find((x) => x && x.state === "failed");
      if (bad) return this.t("set.qwen.failed", { reason: bad.message });
      return this.t("set.qwen.missing");
    },
    installQwen() {
      const missing = QWEN_STEPS.filter((id) => !(this.nemoCheck(id) || {}).ok);
      return Alpine.store("setup").start(missing.length ? missing : QWEN_STEPS);
    },
    qwenLabel(name) { return this.t("set.qwen.model." + name.split("-").pop().toLowerCase()); },

    installNemo() {
      const missing = NEMO_STEPS.filter((id) => !(this.nemoCheck(id) || {}).ok);
      return Alpine.store("setup").start(missing.length ? missing : NEMO_STEPS);
    },

    // ---------------------------------------------------------------- YouTube links (optional, off by default)
    setLinks(on) {
      this.youtubeLinks = on;
      Alpine.store("app").setLinksEnabled(on);   // Home shows or hides the field at once
      this.send("links", { youtube_links: on }).then(() => this.refreshSoon());
    },
    get ytCheck() { return this.nemoCheck("yt_dlp"); },
    get ytReady() { return !!(this.ytCheck || {}).ok; },
    get ytInstalling() { return ["pending", "running"].includes((this.nemoItem("yt_dlp") || {}).state); },
    get ytStatusText() {
      if (this.ytInstalling) return this.t("set.links.installing");
      const it = this.nemoItem("yt_dlp");
      if (it && it.state === "failed") return this.t("set.links.failed", { reason: it.message });
      return this.ytReady ? this.t("set.links.ready", { version: this.ytCheck.detail }) : this.t("set.links.missing");
    },
    installYt() { return Alpine.store("setup").start(["yt_dlp"]); },

    // ---------------------------------------------------------------- defaults for new recordings
    setDefaults(section, patch) {
      if ("default_language" in patch) this.defaultLanguage = patch.default_language;
      if ("default_speakers" in patch) this.defaultSpeakers = String(patch.default_speakers);
      // Feed the Home drop slot right away, whether or not the save succeeds.
      Alpine.store("app").setDefaults({ language: this.defaultLanguage, speakers: this.defaultSpeakers });
      this.send(section, patch);
    },

    // ---------------------------------------------------------------- interface (kept in this browser)
    setLang(lang) { Alpine.store("i18n").set(lang); this.flash("interface"); },
    setTheme(mode) { Alpine.store("theme").set(mode); this.flash("interface"); },
    setDesign(name) { Alpine.store("design").set(name); this.flash("interface"); },
  }));
}
