"""Meeting summary generation.

Prefers a language model (your own endpoint, else a local Ollama: see llm.py), which
understands Malay + English. Falls back to a built-in extractive summarizer otherwise.
The model writes in one of several styles (STYLES), or follows your own instructions.
"""

import re
from collections import Counter

from noterecall.ai import llm
from noterecall.pipeline import timing

ollama_model = llm.ollama_model   # kept for callers that ask what Ollama has

# common function words in both languages, so extractive scoring
# focuses on content words
STOPWORDS = set("""
yang dan di ke dari untuk dengan pada ini itu ada tidak tak akan kita kami
saya awak anda dia mereka ia adalah ialah dalam atas bagi juga sudah telah
boleh nak hendak macam sebab kerana jadi kalau bila apa siapa mana bagaimana
kenapa berapa lah kan pun sahaja saja lagi masih baru semua setiap para oleh
the a an and or but if then of to in on at for with from by is are was were
be been being have has had do does did will would can could shall should may
might must not no yes so as it its this that these those i you he she we they
them his her our your my me us am what which who whom when where why how all
""".split())

_LANGUAGE_RULE = ("The meeting may be in Malay, English, or a mix of both. Write in the SAME "
                  "dominant language as the transcript. Use only what the transcript says; "
                  "never invent names, numbers or decisions.")

# style -> the instructions after the language rule. "custom" uses the user's own text.
STYLES = {
    "standard": (
        "Produce markdown with these sections:\n"
        "## Ringkasan / Overview\n"
        "## Perkara Utama / Key Points (bullets)\n"
        "## Keputusan / Decisions (bullets, or '-' if none)\n"
        "## Tindakan / Action Items (bullets with owner if mentioned)"),
    "minutes": (
        "Write formal meeting minutes (minit mesyuarat) in markdown with these sections:\n"
        "## Butiran Mesyuarat / Meeting Details (who spoke, as named in the transcript)\n"
        "## Perkara Dibincangkan / Matters Discussed (numbered items, each a short paragraph)\n"
        "## Keputusan / Resolutions (numbered, or '-' if none)\n"
        "## Tindakan Susulan / Follow-up Actions (a markdown table: Tindakan | Pegawai | Tarikh, "
        "'-' where not said)\n"
        "Use a formal register."),
    "brief": (
        "Write at most 7 short markdown bullets covering only what matters most: "
        "decisions, outcomes and next steps. No headings, no preamble."),
    "actions": (
        "List only the action items as markdown checkboxes, one per line: "
        "'- [ ] <task> — <owner if named> (<deadline if said>)'. "
        "If there are none, write '- Tiada tindakan / No action items'."),
}
DEFAULT_STYLE = "standard"


def style_instructions(style: str, custom: str = "") -> str:
    if style == "custom" and (custom or "").strip():
        return custom.strip()
    return STYLES.get(style, STYLES[DEFAULT_STYLE])


def split_text(text: str, size: int) -> list[str]:
    """Cut the transcript into parts of at most `size` characters, between lines."""
    parts, cur, n = [], [], 0
    for line in text.splitlines():
        line = line[:size]
        if cur and n + len(line) + 1 > size:
            parts.append("\n".join(cur))
            cur, n = [], 0
        cur.append(line)
        n += len(line) + 1
    if cur:
        parts.append("\n".join(cur))
    return parts


_NOTES = ("These are lines {i} of {n} parts of one meeting transcript. Write compact notes of this part: "
          "what was discussed, every decision, every action item with who owns it and any date, and the "
          "numbers and names mentioned. Plain bullet points, no introduction. " + "{rule}")
_FROM_NOTES = ("The meeting was too long to read in one go, so below are notes from its parts, in order. "
               "Treat them as the whole meeting.")


def _summarize_once(text: str, p: dict, style: str, custom: str, from_notes: bool = False) -> str:
    prompt = (f"You are summarizing a meeting transcript. {_LANGUAGE_RULE}\n\n"
              f"{style_instructions(style, custom)}\n\n"
              + (f"{_FROM_NOTES}\n\nNotes:\n" if from_notes else "Transcript:\n") + text)
    return llm.chat([{"role": "user", "content": prompt}], p, temperature=0.3).strip()


def _model_summarize(text: str, p: dict, style: str, custom: str, depth: int = 0) -> str:
    """One request when the transcript fits the model's window; otherwise notes per part, then the
    summary written from the notes (again in parts if even the notes do not fit)."""
    if len(text) <= p["chars"]:
        return _summarize_once(text, p, style, custom, from_notes=depth > 0)
    if depth >= 3:
        return _summarize_once(text[:p["chars"]], p, style, custom, from_notes=True)
    parts = split_text(text, p["chars"])
    notes = []
    for i, part in enumerate(parts, 1):
        ask = _NOTES.format(i=i, n=len(parts), rule=_LANGUAGE_RULE)
        notes.append(llm.chat([{"role": "user", "content": f"{ask}\n\nTranscript part:\n{part}"}],
                              p, temperature=0.2).strip())
    return _model_summarize("\n\n".join(notes), p, style, custom, depth + 1)


def _fit_and_summarize(text: str, p: dict, style: str, custom: str) -> str:
    """Summarize; when the model says the request is too long for it, learn its limit and try again."""
    for _ in range(3):
        try:
            return _model_summarize(text, p, style, custom)
        except llm.ContextTooLong as e:
            smaller = llm.learn_limit(p, e)
            print(f"[summarizer] {p['model']} fits about {smaller} characters at a time; trying again in parts",
                  flush=True)
            p = dict(p, chars=smaller)
    return _model_summarize(text, p, style, custom)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if len(p.strip()) > 20]


def extractive(segments: list[dict], speaker_names: dict) -> str:
    """Frequency-based extractive summary; language-agnostic."""
    full = " ".join(s["text"] for s in segments)
    sents = _sentences(full)
    if not sents:
        return "_Transkrip terlalu pendek untuk diringkaskan. / Transcript too short to summarize._"

    words = re.findall(r"[a-zA-ZÀ-ɏ']+", full.lower())
    freq = Counter(w for w in words if w not in STOPWORDS and len(w) > 2)
    top_words = [w for w, _ in freq.most_common(12)]

    def score(s):
        ws = re.findall(r"[a-zA-ZÀ-ɏ']+", s.lower())
        if not ws:
            return 0
        return sum(freq.get(w, 0) for w in ws if w not in STOPWORDS) / (len(ws) ** 0.5)

    n_pick = max(5, min(12, len(sents) // 15))
    ranked = sorted(range(len(sents)), key=lambda i: score(sents[i]), reverse=True)[:n_pick]
    picked = [sents[i] for i in sorted(ranked)]

    # speaker talk-time
    talk = Counter()
    for s in segments:
        talk[s["speaker"]] += timing.spoken_seconds(s)
    total = sum(talk.values()) or 1
    speaker_lines = []
    for spk, secs in talk.most_common():
        name = speaker_names.get(str(spk), f"Speaker {spk + 1}" if spk >= 0 else "Unknown")
        speaker_lines.append(f"- **{name}**: {secs / 60:.1f} min ({100 * secs / total:.0f}%)")

    return "\n".join([
        "## Perkara Utama / Key Points",
        *[f"- {s}" for s in picked],
        "",
        "## Topik Kerap Disebut / Frequent Topics",
        "- " + ", ".join(top_words),
        "",
        "## Pembahagian Percakapan / Speaking Time",
        *speaker_lines,
        "",
        "> _Ringkasan automatik (extractive). Untuk ringkasan AI yang lebih baik, "
        "pasang [Ollama](https://ollama.com) dan jalankan `ollama pull qwen2.5:7b`, "
        "kemudian tekan butang regenerate. / Automatic extractive summary — install "
        "Ollama for a proper AI-written summary, then hit regenerate._",
    ])


def speaker_name(speaker_names: dict, spk: int) -> str:
    return speaker_names.get(str(spk), f"Speaker {spk + 1}" if spk >= 0 else "?")


def summarize(segments: list[dict], speaker_names: dict, style: str | None = None,
              custom: str | None = None, report: dict | None = None) -> tuple[str, str]:
    """Returns (summary_markdown, engine_name). style/custom default to the settings.
    When the AI model fails, the built-in summary comes back instead, and `report` (if given)
    receives {"error": reason, "model": engine name} so the caller can say so."""
    from noterecall.system import config
    cfg = config.load()
    style = style if style in STYLES or style == "custom" else cfg.get("summary_style", DEFAULT_STYLE)
    custom = custom if custom is not None else cfg.get("summary_prompt", "")
    p = llm.provider(cfg)
    if p and segments:
        text = "\n".join(f"{speaker_name(speaker_names, s['speaker'])}: {s['text']}" for s in segments)
        try:
            out = _fit_and_summarize(text, p, style, custom)
            if out:
                return out, llm.engine_name(p)
            failure = "the model returned an empty answer"
        except Exception as e:
            print(f"[summarizer] {p['kind']} model failed: {e}", flush=True)
            failure = str(e) or type(e).__name__
        if report is not None:
            report.update(error=failure[:400], model=llm.engine_name(p))
    return extractive(segments, speaker_names), "extractive"


# ---- quick summary for the schedule rows ------------------------------------------------------

_OVERVIEW_HEAD = re.compile(r"ringkasan|overview|summary", re.I)


def _plain(line: str) -> str:
    """One markdown line -> plain text: no heading marks, bullets, emphasis, code ticks or link targets."""
    line = re.sub(r"^\s*(?:#{1,6}\s+|>\s*|[-*+]\s+|\d+[.)]\s+)", "", line)
    line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
    line = re.sub(r"[*_`]+", "", line)
    return re.sub(r"\s+", " ", line).strip()


def quick_summary(md: str, limit: int = 280) -> str:
    """A one-paragraph gist of a summary.md: the overview paragraph if there is one, else the first
    plain text, else the first key points joined. Empty string when there is nothing to show."""
    try:
        sections: list[tuple[str, list[tuple[str, str]]]] = [("", [])]   # (heading, [(kind, text)])
        for raw in str(md or "").splitlines():
            s = raw.strip()
            if not s:
                continue
            if s.startswith("#"):
                sections.append((_plain(s), []))
                continue
            kind = "bullet" if re.match(r"[-*+]\s+|\d+[.)]\s+", s) else "quote" if s.startswith(">") else "text"
            text = _plain(s)
            if text and text != "-":
                sections[-1][1].append((kind, text))

        def texts(kind, only=None):
            return [t for h, items in sections if only is None or only(h) for k, t in items if k == kind]

        found = texts("text", lambda h: bool(_OVERVIEW_HEAD.search(h))) or texts("text") \
            or [t for t in texts("bullet")[:3]]
        # key points are whole sentences: drop their full stops so the join does not read ".;"
        out = " ".join(found) if found and texts("text") else "; ".join(t.rstrip(" .;") for t in found)
        out = re.sub(r"\s+", " ", out).strip()
        if len(out) > limit:
            out = out[: limit - 1].rstrip(" ,;:.") + "…"
        return out
    except Exception:
        return ""
