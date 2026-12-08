// The Compare tab, for meetings recorded here: the draft written while recording beside the
// transcript made afterwards from the whole recording, with the words that differ marked.
// Spread into the meeting component; it supplies `id`, `meta`, `seekTo()`, `speakerName()`
// and `t()`. Methods only: a getter in a spread object would be read once and frozen.

export function comparePart() {
  return {
    cmp: null,             // { rows, stats, complete, error, corrected } from /compare
    cmpState: "idle",      // idle | loading | ready | error
    cmpOnlyDiff: false,

    resetCompare() { this.cmp = null; this.cmpState = "idle"; this.cmpOnlyDiff = false; },
    hasDraft() { return !!this.meta?.live; },

    async loadCompare() {
      if (this.cmpState === "loading") return;
      const id = this.id;
      this.cmpState = "loading";
      try {
        const res = await fetch(`/api/meetings/${id}/compare`);
        if (!res.ok) throw new Error(String(res.status));
        const data = await res.json();
        if (id !== this.id) return;
        this.cmp = data;
        this.cmpState = "ready";
      } catch (e) {
        if (id === this.id) this.cmpState = "error";
      }
    },

    cmpRows() {
      const rows = this.cmp?.rows || [];
      return this.cmpOnlyDiff ? rows.filter((r) => r.differs) : rows;
    },
    cmpHeadline() {
      const st = this.cmp?.stats;
      return st ? this.t("cmp.agreement", { pct: st.agreement }) : "";
    },
    cmpDetail() {
      const st = this.cmp?.stats;
      if (!st) return "";
      return this.t("cmp.detail", { live: st.live_words, final: st.final_words, changed: st.changed, rows: st.rows_differ });
    },
    cmpWho(row) { return row.speaker >= 0 ? this.speakerName(row.speaker) : ""; },
    cmpPlay(row) { this.seekTo(row.start, false); },
  };
}
