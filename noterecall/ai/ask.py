"""Ask the meeting: answer a question from one transcript, citing the moments it used.

The model sees each line with its time as [mm:ss] (or [h:mm:ss]) and is told to cite
those times. The page turns each citation into a link that plays that moment, so every
answer can be checked by ear.
"""

import re

from noterecall.ai import llm
from noterecall.ai import summarizer

MAX_QUESTION = 1000
MAX_HISTORY = 6     # earlier question/answer pairs kept for follow-up questions

_CITE = re.compile(r"\[(\d{1,2}:)?(\d{1,2}):(\d{2})\]")


def stamp(seconds: float) -> str:
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def transcript_text(segments: list[dict], speaker_names: dict) -> str:
    return "\n".join(f"[{stamp(s['start'])}] {summarizer.speaker_name(speaker_names, s['speaker'])}: {s['text']}"
                     for s in segments)


def citations(answer: str) -> list[float]:
    """The times an answer cites, in seconds, first-seen order, no repeats."""
    out = []
    for h, m, s in _CITE.findall(answer or ""):
        t = int(h[:-1] or 0) * 3600 + int(m) * 60 + int(s)
        if t not in out:
            out.append(t)
    return out


def build_messages(question: str, segments: list[dict], speaker_names: dict,
                   history: list[dict], chars: int) -> list[dict]:
    text = transcript_text(segments, speaker_names)
    cut = len(text) > chars
    system = (
        "You answer questions about one meeting, using only its transcript below. "
        "The meeting may be in Malay, English, or both; answer in the language the question is asked in. "
        "After each claim, cite the line(s) it comes from by their time exactly as written, e.g. [12:34]. "
        "If the transcript does not say, answer that it is not mentioned; never guess or invent.\n\n"
        + ("Only the first part of the transcript fits; say so if the answer may be later.\n\n" if cut else "")
        + "Transcript:\n" + text[:chars])
    messages = [{"role": "system", "content": system}]
    for turn in (history or [])[-MAX_HISTORY:]:
        q, a = str(turn.get("q", ""))[:MAX_QUESTION], str(turn.get("a", ""))[:4000]
        if q and a:
            messages += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    messages.append({"role": "user", "content": question})
    return messages


def ask(question: str, segments: list[dict], speaker_names: dict, history: list[dict] | None = None) -> dict:
    """{"answer", "citations", "engine"}. Raises LookupError when no model is set up,
    ValueError for an empty question, RuntimeError when the model call fails."""
    question = (question or "").strip()[:MAX_QUESTION]
    if not question:
        raise ValueError("empty question")
    p = llm.provider()
    if not p:
        raise LookupError("no language model available")
    answer = llm.chat(build_messages(question, segments, speaker_names, history or [], p["chars"]),
                      p, temperature=0.2).strip()
    return {"answer": answer, "citations": citations(answer), "engine": llm.engine_name(p)}
