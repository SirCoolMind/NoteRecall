// Ask the meeting: questions about one transcript, answered by your AI model with links to the
// moments it used. Spread into the meeting component; it supplies `id`, `seekTo()` and `t()`.
// Answers come from a model, so nothing here builds HTML: text reaches the page through x-text only.
import { parseInline } from "./summary.js";

const CITE = /\[(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\]/g;
const MAX_TURNS = 20;   // kept on screen per meeting; the server only sees the last few

// "[1:02:03]" -> 3723 seconds
export function citeSeconds(h, m, s) {
  return Number(h || 0) * 3600 + Number(m) * 60 + Number(s);
}

// One answer -> lines -> parts: { cite: seconds, label } for a time, else { runs } of inline text.
export function answerLines(text) {
  return String(text || "").split(/\r?\n/).filter((l) => l.trim()).map((line) => {
    const parts = [];
    let last = 0;
    for (const m of line.matchAll(CITE)) {
      if (m.index > last) parts.push({ runs: parseInline(line.slice(last, m.index)) });
      parts.push({ cite: citeSeconds(m[1], m[2], m[3]), label: m[0].slice(1, -1) });
      last = m.index + m[0].length;
    }
    if (last < line.length) parts.push({ runs: parseInline(line.slice(last)) });
    return { bullet: /^\s*[-*]\s+/.test(line), parts: parts.map((p) => (p.runs ? { runs: stripBullet(p.runs) } : p)) };
  });
}

function stripBullet(runs) {
  if (runs.length && runs[0].text) runs[0] = { ...runs[0], text: runs[0].text.replace(/^\s*[-*]\s+/, "") };
  return runs;
}

export function askPanel() {
  return {
    askQuestion: "",
    askTurns: [],        // [{ q, a, lines, error }]
    askBusy: false,
    askModel: undefined, // undefined = not checked yet, null = none set up, else { kind, model, local }

    resetAsk() {
      this.askQuestion = ""; this.askTurns = []; this.askBusy = false;
    },
    async checkAskModel() {
      try {
        const s = await (await fetch("/api/status")).json();
        this.askModel = s.ai_provider || null;
      } catch (e) {
        this.askModel = null;
      }
    },
    askModelText() {
      const p = this.askModel;
      if (!p) return "";
      return this.t(p.local ? "ask.model.local" : "ask.model.remote", { model: p.model });
    },
    async sendAsk() {
      const q = this.askQuestion.trim();
      if (!q || this.askBusy) return;
      const mid = this.id;
      const history = this.askTurns.filter((t) => t.a).map((t) => ({ q: t.q, a: t.a }));
      this.askTurns = [...this.askTurns, { q, a: "", lines: [], error: "" }].slice(-MAX_TURNS);
      // Fill the answer in through the reactive copy, so the page sees it change.
      const turn = this.askTurns[this.askTurns.length - 1];
      this.askQuestion = "";
      this.askBusy = true;
      try {
        const res = await fetch(`/api/meetings/${mid}/ask`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: q, history }),
        });
        if (this.id !== mid) return;
        if (res.status === 409) { this.askModel = null; throw new Error("no_model"); }
        if (!res.ok) throw new Error("failed");
        const out = await res.json();
        turn.a = out.answer || "";
        turn.lines = answerLines(turn.a);
      } catch (e) {
        if (this.id !== mid) return;
        turn.error = this.t(e.message === "no_model" ? "ask.no_model" : "ask.failed");
      } finally {
        if (this.id === mid) {
          this.askBusy = false;
          this.$nextTick(() => this.$refs.askInput?.focus());
        }
      }
    },
    onAskKey(e) {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); this.sendAsk(); }
    },
    playCite(seconds) { this.seekTo(seconds, false); },
  };
}
