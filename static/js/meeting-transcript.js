// Transcript lines, speaker popover, inline corrections, speaker merges, and in-meeting search.
import { segmentAt, formatTime, isImplausibleSpeakerCount, sharePercent } from "./ribbon.js";
import { findMatches, lineOfMatch } from "./search.js";

export function meetingTranscript(ctx) {
  return {
    speakersOpen: false,     // the Speakers popover in the ribbon
    speakerFilter: "",
    popRename: null,         // speaker being renamed inside the popover
    popDraft: "",

    renamingLine: -1,        // transcript line whose speaker name is being edited
    nameDraft: "",

    // corrections (see corrections.py): the server keeps the untouched transcript beside the corrected one
    corrected: false,        // an original is being kept, so "Discard corrections" is offered
    knownNames: [],          // names given to speakers in any meeting, suggested while naming
    menuLine: -1,            // transcript line whose menu is open
    editLine: -1,            // transcript line whose text is being edited
    textDraft: "",
    wholeTurn: false,        // the speaker choice in the line menu applies to the whole turn
    delArmed: false,         // "Delete line" was pressed once; the second press deletes
    popMerge: null,          // speaker being merged away, picked in the Speakers popover
    mergeInto: null,         // the speaker it will join, waiting for confirmation

    query: "",
    matchTotal: 0,
    matchLines: {},          // line index -> [{ text, n }] parts, only for lines that hold a match
    current: -1,             // match being shown

    // ------------------------------------------------------------ speakers popover
    get speakerCount() { return this.ranking.filter((r) => r.speaker >= 0).length || this.ranking.length; },
    get showSpeakerFilter() { return this.ranking.length > 10; },
    // Rows for the popover: every speaker by talk time, narrowed by the filter.
    get speakerRows() {
      const q = this.speakerFilter.trim().toLocaleLowerCase();
      return this.ranking
        .map((r) => ({ ...r, name: this.speakerName(r.speaker), color: this.speakerColor(r.speaker),
                       meta: `${formatTime(r.seconds)} \u00b7 ${sharePercent(r.share)}` }))
        .filter((r) => !q || r.name.toLocaleLowerCase().includes(q));
    },
    toggleSpeakers() {
      if (this.speakersOpen) return this.closeSpeakers(true);
      this.speakersOpen = true;
      this.speakerFilter = "";
      this.$nextTick(() => {
        const pop = this.$refs.speakersPop;
        (pop?.querySelector(".spk__filter") || pop?.querySelector(".spk__jump"))?.focus({ preventScroll: true });
        // Make room: scroll the page until the whole popover is on screen (the ribbon sticks, so it always fits).
        const over = pop.getBoundingClientRect().bottom - (window.innerHeight - 16);
        if (over > 0) window.scrollBy({ top: over, behavior: "auto" });
      });
    },
    closeSpeakers(refocus) {
      if (!this.speakersOpen) return;
      this.speakersOpen = false;
      this.popRename = null;
      this.popMerge = null;
      this.mergeInto = null;
      if (refocus) this.$refs.speakersBtn?.focus();
    },
    // Focus leaving the popover (Tab away) closes it, unless it went to the button that toggles it.
    onSpeakersFocusOut(e) {
      const to = e.relatedTarget;
      if (!this.speakersOpen || !to) return;
      if (this.$refs.speakersPop.contains(to) || this.$refs.speakersBtn.contains(to)) return;
      this.closeSpeakers(false);
    },
    pickSpeaker(spk) {
      this.closeSpeakers(false);
      this.jumpToSpeaker(spk);
      this.$refs.track?.focus({ preventScroll: true });
    },
    startPopRename(spk) {
      this.popMerge = null; this.mergeInto = null;
      this.popDraft = this.speakerName(spk);
      this.popRename = spk;
      this.$nextTick(() => this.$refs.speakersPop.querySelector(".spk__input")?.focus());
    },
    cancelPopRename(spk) {
      this.popRename = null;
      this.$nextTick(() => this.$refs.speakersPop.querySelector(`[data-rename-spk="${spk}"]`)?.focus());
    },
    commitPopRename(spk, viaKey = false) {
      if (this.popRename !== spk) return;
      this.popRename = null;
      if (viaKey) this.$nextTick(() => this.$refs.speakersPop.querySelector(`[data-rename-spk="${spk}"]`)?.focus());
      return this.saveSpeakerName(spk, this.popDraft);
    },

    // ------------------------------------------------------------ diarization sanity
    get suspectSpeakers() {
      return this.state === "ready" && isImplausibleSpeakerCount(this.speakerCount, this.total);
    },

    // Names filled in by voice (Settings → Speakers): a guess, so say which ones to check.
    get voiceNote() {
      const found = this.state === "ready" && this.meta?.voice_matches;
      if (!found) return "";
      const names = Object.entries(found)
        .filter(([spk, hit]) => this.meta.speaker_names?.[spk] === hit.name)
        .map(([, hit]) => hit.name);
      return names.length ? this.t("meeting.voices.note", { names: names.join(", ") }) : "";
    },

    // ------------------------------------------------------------ transcript lines
    speakerName(spk) {
      if (spk < 0) return this.t("meeting.speaker_unknown");
      return this.meta?.speaker_names?.[spk] || this.t("meeting.speaker_n", { n: spk + 1 });
    },
    startsRun(i) { return i === 0 || this.segments[i].speaker !== this.segments[i - 1].speaker; },

    onLineClick(i) {
      if (this.editLine === i) return;
      if (String(window.getSelection())) return;   // the user is selecting text to copy, not seeking
      this.seekTo(this.segments[i].start, false);
    },

    // ------------------------------------------------------------ rename a speaker
    startRename(i) {
      const spk = this.segments[i].speaker;
      if (!(spk >= 0)) return;
      this.nameDraft = this.speakerName(spk);
      this.renamingLine = i;
    },
    focusName(i) {
      this.$nextTick(() => ctx.rootEl.querySelector(`[data-line="${i}"] [data-rename]`)?.focus());
    },
    cancelRename(i) {
      this.renamingLine = -1;
      this.focusName(i);
    },
    async commitRename(i, viaKey = false) {
      if (this.renamingLine !== i) return;   // Esc or Enter already settled this edit
      this.renamingLine = -1;
      if (viaKey) this.focusName(i);
      await this.saveSpeakerName(this.segments[i].speaker, this.nameDraft);
    },
    // Optimistic rename: ribbon, list and transcript follow at once; PATCH speaker_names, roll back on failure.
    async saveSpeakerName(spk, draft) {
      const name = draft.trim();
      if (!name || name === this.speakerName(spk)) return;
      const before = this.meta.speaker_names;
      this.actionError = "";
      this.meta.speaker_names = { ...(before || {}), [spk]: name };
      try {
        const res = await fetch(`/api/meetings/${this.id}`, {
          method: "PATCH", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ speaker_names: { [spk]: name } }),
        });
        if (!res.ok) throw new Error(String(res.status));
        if (!this.knownNames.includes(name)) this.knownNames = [...this.knownNames, name].sort((a, b) => a.localeCompare(b));
      } catch (e) {
        if (this.meta) this.meta.speaker_names = before || {};
        this.actionError = this.t("rename.failed");
      }
    },

    // ------------------------------------------------------------ corrections
    // One request, one answer shape: { changed: { index: segment }, removed, meta, summary, corrected }.
    async correct(method, path, body) {
      if (this.busy) return false;
      this.busy = true;
      this.actionError = "";
      const mine = ctx.ticket;
      let data = null;
      try {
        const res = await fetch(`/api/meetings/${this.id}${path}`, {
          method, headers: body ? { "Content-Type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined,
        });
        if (res.ok) data = await res.json();
        else if (res.status === 400 || res.status === 409) this.actionError = this.t("correct.stale");
      } catch (e) { /* reported below */ }
      if (mine !== ctx.ticket) return false;
      this.busy = false;
      if (!data) { if (!this.actionError) this.actionError = this.t("action.failed"); return false; }
      if (Number.isInteger(data.removed)) {
        this.segments.splice(data.removed, 1);
        // line numbers moved up by one: the line being spoken is found again from the time
        this.activeIdx = ctx.player ? segmentAt(this.segments, ctx.player.time) : -1;
      }
      for (const [i, seg] of Object.entries(data.changed || {})) this.segments[Number(i)] = seg;
      this.meta = data.meta;
      this.corrected = !!data.corrected;
      this.setSummary(data.summary);
      this.rebuild();
      return true;
    },
    get hasCorrections() { return this.corrected || this.segments.some((s) => s.orig !== undefined); },

    // ---- the menu on each line
    get menuSpeakers() {
      return this.ranking.filter((r) => r.speaker >= 0)
        .map((r) => ({ speaker: r.speaker, name: this.speakerName(r.speaker), color: this.speakerColor(r.speaker) }));
    },
    turnLength(i) {
      const spk = this.segments[i]?.speaker;
      let lo = i, hi = i;
      while (lo > 0 && this.segments[lo - 1].speaker === spk) lo--;
      while (hi + 1 < this.segments.length && this.segments[hi + 1].speaker === spk) hi++;
      return hi - lo + 1;
    },
    toggleLineMenu(i) {
      if (this.menuLine === i) return this.closeLineMenu(true);
      this.editLine = -1;
      this.wholeTurn = false;
      this.delArmed = false;
      this.menuLine = i;
    },
    // The menu just rendered: focus its first item and make sure all of it is on screen.
    openedLineMenu(el) {
      el.querySelector("[role^=menuitem]")?.focus({ preventScroll: true });
      const over = el.getBoundingClientRect().bottom - (window.innerHeight - 16);
      if (over > 0) { this.userScrolled(); window.scrollBy({ top: over, behavior: "auto" }); }
    },
    closeLineMenu(refocus) {
      const i = this.menuLine;
      if (i < 0) return;
      this.menuLine = -1;
      this.delArmed = false;
      if (refocus) this.$nextTick(() => ctx.rootEl.querySelector(`[data-more="${i}"]`)?.focus({ preventScroll: true }));
    },
    onLineMenuKey(e, i) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); this.closeLineMenu(true); return; }
      const items = [...e.currentTarget.querySelectorAll("[role^=menuitem], input")].filter((el) => el.offsetParent !== null && !el.disabled);
      const at = items.indexOf(document.activeElement);
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (e.key === "Home") items[0]?.focus();
      else if (e.key === "End") items[items.length - 1]?.focus();
      else if (step) items[(at + step + items.length) % items.length]?.focus();
      else if (e.key === "Tab") { this.closeLineMenu(false); return; }
      else return;
      e.preventDefault();
    },

    // ---- a line's text
    editText(i) {
      this.menuLine = -1;
      this.renamingLine = -1;
      this.textDraft = this.segments[i].text;
      this.editLine = i;
    },
    growBox(el) { el.style.height = "auto"; el.style.height = el.scrollHeight + 2 + "px"; },
    focusLine(i) { this.$nextTick(() => ctx.rootEl.querySelector(`[data-more="${i}"]`)?.focus({ preventScroll: true })); },
    cancelText(i) {
      this.editLine = -1;
      this.focusLine(i);
    },
    async saveText(i) {
      const seg = this.segments[i];
      const text = this.textDraft.replace(/\s+/g, " ").trim();
      if (!seg || this.editLine !== i) return;
      if (!text || text === seg.text) return this.cancelText(i);
      if (await this.correct("PATCH", `/segments/${i}`, { start: seg.start, text })) this.cancelText(i);
    },
    replayLine(i) {
      this.seekTo(this.segments[i].start, false);
      if (!this.playing) this.toggle();
    },
    async restoreLine(i) {
      const seg = this.segments[i];
      this.closeLineMenu(true);
      await this.correct("PATCH", `/segments/${i}`, { start: seg.start, restore: true });
    },
    // Deleting needs the same button pressed twice; there is no dialog to click through for every stray line.
    async deleteLine(i) {
      if (!this.delArmed) { this.delArmed = true; return; }
      const seg = this.segments[i];
      this.menuLine = -1;
      this.delArmed = false;
      if (await this.correct("DELETE", `/segments/${i}?start=${encodeURIComponent(seg.start)}`)) {
        this.focusLine(Math.min(i, this.segments.length - 1));
      }
    },

    // ---- who said a line
    async moveLine(i, speaker) {
      const seg = this.segments[i];
      const turn = this.wholeTurn && this.turnLength(i) > 1;
      this.closeLineMenu(true);
      if (speaker === seg.speaker) return;
      await this.correct("PATCH", `/segments/${i}`, { start: seg.start, speaker, turn });
    },

    // ---- merging two speakers, from the Speakers popover
    linesOf(spk) { return this.segments.reduce((n, s) => n + (s.speaker === spk ? 1 : 0), 0); },
    onSpeakerRow(spk) {
      if (this.popMerge === null) return this.pickSpeaker(spk);
      if (spk !== this.popMerge && spk >= 0) this.mergeInto = spk;
      this.$nextTick(() => this.$refs.speakersPop.querySelector(".spk__go")?.focus());
    },
    startMerge(spk) {
      this.popRename = null;
      this.mergeInto = null;
      this.popMerge = spk;
      this.$nextTick(() => this.$refs.speakersPop.querySelector(".spk__cancel")?.focus());
    },
    cancelMerge() {
      const spk = this.popMerge;
      this.popMerge = null;
      this.mergeInto = null;
      this.$nextTick(() => this.$refs.speakersPop?.querySelector(`[data-merge-spk="${spk}"]`)?.focus());
    },
    async confirmMerge() {
      const from = this.popMerge, into = this.mergeInto;
      if (from === null || into === null) return;
      const ok = await this.correct("POST", "/speakers/merge", { from, into });
      this.popMerge = null;
      this.mergeInto = null;
      if (ok) this.$nextTick(() => this.$refs.speakersPop?.querySelector(".spk__jump")?.focus());
    },

    // ---- undo everything
    openDiscard() {
      this.closeActions(false);
      this.$refs.discardDialog.showModal();
    },
    async confirmDiscard() {
      this.busy = true;
      this.actionError = "";
      const mine = ctx.ticket;
      let body = null;
      try {
        const res = await fetch(`/api/meetings/${this.id}/corrections/discard`, { method: "POST" });
        if (res.ok) body = await res.json();
      } catch (e) { /* reported below */ }
      if (mine !== ctx.ticket) return;
      this.busy = false;
      this.$refs.discardDialog.close();
      if (!body) { this.actionError = this.t("action.failed"); return; }
      this.resetReview();
      this.showTranscript(body);
    },
    // Re-transcribing throws corrections away, so it asks first when there are any.
    askRetranscribe() {
      if (!this.hasCorrections) return this.retranscribe();
      this.closeActions(false);
      this.$refs.retxDialog.showModal();
    },

    // ------------------------------------------------------------ search
    // `reveal` false keeps the page where it is: used when a correction changed the text under a search.
    runSearch(reveal = true) {
      const r = findMatches(this.segments, this.query);
      this.matchTotal = r.total;
      this.matchLines = r.lines;
      this.current = r.total ? (reveal ? 0 : Math.min(Math.max(this.current, 0), r.total - 1)) : -1;
      if (r.total && reveal) this.revealMatch();
    },
    stepMatch(dir) {
      if (!this.matchTotal) return;
      this.current = (this.current + dir + this.matchTotal) % this.matchTotal;
      this.revealMatch();
    },
    // Show the current match. Playback stops pulling the transcript for a moment, like a manual scroll,
    // and follows the current line again once that pause ends.
    revealMatch() {
      const line = lineOfMatch(this.matchLines, this.current);
      if (line < 0) return;
      this.pauseFollow();
      this.$nextTick(() => this.bringIntoView(line));
    },
    get countText() {
      return this.matchTotal
        ? this.t("find.count", { n: this.current + 1, total: this.matchTotal })
        : this.t("find.none");
    },
    onFindKey(e) {
      if (e.key === "Enter") { e.preventDefault(); this.stepMatch(e.shiftKey ? -1 : 1); }
      else if (e.key === "Escape" && this.query) { e.preventDefault(); e.stopPropagation(); this.query = ""; }
    },
    clearSearch() {
      this.query = "";
      this.$refs.find?.focus();
    },
  };
}
