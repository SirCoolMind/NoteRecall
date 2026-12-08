// Summary rendering, rewrite actions, overflow menu, and download menu for the Meeting view.
import { LOCALES } from "./format.js";
import { FORMATS, loadFormat, saveFormat } from "./download.js";
import { NEUTRAL } from "./ribbon.js";
import { SPEAKER_CHOICES } from "./segmented.js";
import { parseSummary, withTalkBlocks, speakerIndexByName } from "./summary.js";

// What Rewrite says afterwards: who wrote the summary, or why the AI model could not.
export function rewriteNote(body, t) {
  const model = (name) => String(name || "").split(":").slice(1).join(":");
  if (body.error) {
    return { kind: "error", text: t(body.kept ? "summary.rewrite.failed_kept" : "summary.rewrite.failed_basic",
                                    { model: model(body.model), reason: body.error }) };
  }
  if (!body.engine || body.engine === "extractive") return { kind: "ok", text: t("summary.rewrite.basic") };
  return { kind: "ok", text: t("summary.rewrite.done", { model: model(body.engine) }) };
}

export function meetingSummary(ctx, Alpine) {
  return {
    format: loadFormat(),
    formats: FORMATS,
    menuOpen: false,

    summaryStyle: "",        // the style picked on the Summary tab ("" = the setting)
    summary: "",
    summaryBlocks: [],
    summaryBusy: false,
    summaryNote: null,       // { kind: "ok" | "error", text } after Rewrite
    actionsOpen: false,
    actionError: "",
    busy: false,             // a menu action is on its way to the server
    redoCount: "0",
    speakerChoices: SPEAKER_CHOICES,

    // ------------------------------------------------------------ summary
    setSummary(md) {
      this.summary = md || "";
      this.summaryBlocks = withTalkBlocks(parseSummary(this.summary));
    },
    // Speaking-time rows with the speaker's colour and current name.
    talkRows(block) {
      const names = this.meta?.speaker_names;
      const lang = LOCALES[Alpine.store("i18n").lang] || "en-GB";
      const one = { maximumFractionDigits: 1, minimumFractionDigits: 1 };
      return block.rows.map((r) => {
        const idx = speakerIndexByName(r.name, names, (n) => this.t("meeting.speaker_n", { n: n + 1 }));
        return {
          name: idx >= 0 ? this.speakerName(idx) : r.name,
          color: idx >= 0 ? this.speakerColor(idx) : NEUTRAL,
          percent: r.percent,
          minutes: this.t("summary.min", { n: r.minutes.toLocaleString(lang, one) }),
        };
      });
    },

    // ------------------------------------------------------------ overflow menu
    get canRework() { return this.kind === "ready" && this.segments.length > 0; },
    toggleActions() {
      this.actionsOpen = !this.actionsOpen;
      if (this.actionsOpen) this.$nextTick(() => this.actionItems()[0]?.focus());
    },
    closeActions(refocus) {
      if (!this.actionsOpen) return;
      this.actionsOpen = false;
      if (refocus) this.$refs.actionsBtn.focus();
    },
    actionItems() { return [...this.$refs.actionsMenu.querySelectorAll("[role=menuitem]")].filter((el) => el.offsetParent !== null); },
    onActionsKey(e) {
      const items = this.actionItems();
      const at = items.indexOf(document.activeElement);
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (e.key === "Home") items[0].focus();
      else if (e.key === "End") items[items.length - 1].focus();
      else if (step) items[(at + step + items.length) % items.length].focus();
      else if (e.key === "Tab") { this.closeActions(false); return; }
      else return;
      e.preventDefault();
    },
    afterDialog() { this.$refs.actionsBtn?.focus(); },

    // Re-queued jobs send the meeting back to processing: drop the reading view and poll until it is ready again.
    async reprocess(url) {
      this.actionError = "";
      let ok = false;
      try { ok = (await fetch(url, { method: "POST" })).ok; } catch (e) { /* reported below */ }
      if (!ok) { this.actionError = this.t("action.failed"); return false; }
      ctx.ticket++;
      clearTimeout(ctx.pollTimer);
      if (ctx.player) { ctx.player.destroy(); ctx.player = null; }
      this.segments = []; this.slots = []; this.lanes = []; this.ticks = []; this.ranking = []; this.colors = new Map();
      this.now = 0; this.activeIdx = -1; this.playing = false; this.audioError = false;
      this.resetReview();
      this.setSummary("");
      this.corrected = false;
      if (this.meta) { this.meta.status = "queued"; this.meta.progress = 0; }
      this.kind = "queued";
      this.state = "waiting";
      this.load();
      return true;
    },
    retranscribe() {
      this.closeActions(false);
      return this.reprocess(`/api/meetings/${this.id}/retranscribe`);
    },
    openRedetect() {
      this.closeActions(false);
      // Preselect the current count when a fixed number can express it, otherwise Auto.
      const n = this.speakerCount;
      this.redoCount = SPEAKER_CHOICES.includes(n) ? String(n) : "0";
      this.$refs.redoDialog.showModal();
    },
    async confirmRedetect() {
      this.$refs.redoDialog.close();
      await this.reprocess(`/api/meetings/${this.id}/rediarize?num_speakers=${Number(this.redoCount) || 0}`);
    },
    // Regenerating the summary runs inside one request, so the Summary tab shows the wait itself.
    async resummarize(style) {
      this.closeActions(false);
      this.actionError = "";
      this.selectTab("summary");
      this.summaryBusy = true;
      const mine = ctx.ticket;
      try {
        const res = await fetch(`/api/meetings/${this.id}/resummarize`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(style ? { style } : {}),
        });
        if (!res.ok) throw new Error(String(res.status));
        const body = await res.json();
        if (mine === ctx.ticket) {
          this.setSummary(body.summary);
          if (style && this.meta && !body.kept) this.meta.summary_style = style;
          this.summaryNote = rewriteNote(body, this.t);
        }
      } catch (e) {
        if (mine === ctx.ticket) this.summaryNote = { kind: "error", text: this.t("summary.rewrite.unreachable") };
      }
      if (mine === ctx.ticket) this.summaryBusy = false;
    },
    openDelete() {
      this.closeActions(false);
      this.$refs.delDialog.showModal();
    },
    async confirmDelete() {
      this.busy = true;
      this.actionError = "";
      let ok = false;
      try { ok = (await fetch(`/api/meetings/${this.id}`, { method: "DELETE" })).ok; } catch (e) { /* reported below */ }
      this.busy = false;
      this.$refs.delDialog.close();
      if (!ok) { this.actionError = this.t("action.failed"); return; }
      ctx.ticket++;
      clearTimeout(ctx.pollTimer);
      location.hash = "#/";    // back to the schedule; Home reloads the list
      document.getElementById("view")?.focus();
    },

    // ------------------------------------------------------------ download
    get exportHref() {
      const lang = Alpine.store("i18n").lang === "ms" ? "ms" : "en";
      const fmt = this.format === "pdf" ? "html&print=1" : this.format;
      return `/api/meetings/${this.id}/export?format=${fmt}&lang=${lang}`;
    },
    toggleMenu() {
      this.menuOpen = !this.menuOpen;
      if (this.menuOpen) this.$nextTick(() => this.$refs.menu.querySelector("[aria-checked=true]")?.focus());
    },
    closeMenu(refocus) {
      if (!this.menuOpen) return;
      this.menuOpen = false;
      if (refocus) this.$refs.menuBtn.focus();
    },
    chooseFormat(f) {
      this.format = f;
      saveFormat(f);
      this.closeMenu(true);
      // Choosing a format is asking for that file: download it now, and keep it as the default.
      this.$nextTick(() => ctx.rootEl.querySelector(".split__main")?.click());
    },
    onMenuKey(e) {
      const items = [...this.$refs.menu.querySelectorAll("[role=menuitemradio]")];
      const at = items.indexOf(document.activeElement);
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (e.key === "Home") items[0].focus();
      else if (e.key === "End") items[items.length - 1].focus();
      else if (step) items[(at + step + items.length) % items.length].focus();
      else if (e.key === "Tab") { this.closeMenu(false); return; }
      else return;
      e.preventDefault();
    },
  };
}
