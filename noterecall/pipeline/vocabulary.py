"""Your own vocabulary: names, acronyms and terms the transcriber should spell your way.

One list (Settings -> Transcription -> Your vocabulary), one term per line or separated by
commas. Whisper gets it as `hotwords`, which faster-whisper puts in front of every 30-second
window (an `initial_prompt` would only reach the first window here, because
condition_on_previous_text is off). Gemini gets it as a line in its prompt.

A hint, not a rule: it makes the terms likelier, so keep the list to words that really
come up. A long list of rare words can make Whisper hear them where they were not said.
"""

import re

MAX_TERMS = 100
MAX_TERM_CHARS = 60
# Whisper's prompt shares a 448-token window with the text; keep the hint well under half.
MAX_HINT_CHARS = 600


def terms(text: str) -> list[str]:
    """The list as typed -> clean terms: split on new lines and commas, spaces tidied,
    repeats (ignoring case) and over-long entries dropped, at most MAX_TERMS."""
    out, seen = [], set()
    for raw in re.split(r"[\n,;]", text or ""):
        term = re.sub(r"\s+", " ", raw).strip()
        if not term or len(term) > MAX_TERM_CHARS or term.lower() in seen:
            continue
        seen.add(term.lower())
        out.append(term)
        if len(out) == MAX_TERMS:
            break
    return out


def hint(text: str) -> str:
    """The terms joined for Whisper's hotwords, cut at a whole term to fit MAX_HINT_CHARS.
    Empty string when there are none."""
    picked, used = [], 0
    for term in terms(text):
        add = len(term) + (2 if picked else 0)
        if used + add > MAX_HINT_CHARS:
            break
        picked.append(term)
        used += add
    return ", ".join(picked)


def gemini_line(text: str) -> str:
    """One prompt line for Gemini, or "" when there is no vocabulary."""
    h = hint(text)
    return f"- These names and terms may be spoken; when you hear them, spell them exactly like this: {h}" if h else ""
