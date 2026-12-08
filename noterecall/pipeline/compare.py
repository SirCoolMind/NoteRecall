"""Set the draft written while recording (live.py) beside the transcript made afterwards from the
whole recording, word by word, so the person can see what changed and how much.

Words are compared case- and punctuation-blind. The alignment runs in windows of about a minute
(cut at the final transcript's line starts), which keeps it fast on a two-hour meeting and stops a
repeated phrase from pairing with its twin half an hour away. Each draft word is shown on the
final line it lines up with.
"""

import bisect
import difflib
import re

WINDOW = 60.0   # seconds of final transcript aligned at a time

_STRIP = re.compile(r"[^\w]+", re.UNICODE)


def norm(word: str) -> str:
    return _STRIP.sub("", word.lower())


def _words(text: str) -> list[str]:
    return str(text or "").split()


def compare(live: list[dict], final: list[dict]) -> dict:
    """live: [{start, end, text}] (the draft); final: [{start, end, text, speaker}].
    Returns {rows: [{start, end, speaker, final: [{w, d}], live: [{w, d}], differs}], stats}.
    d marks a word that the other side does not have in that place."""
    rows = [{"start": s.get("start", 0), "end": s.get("end", 0), "speaker": s.get("speaker", -1),
             "final": [], "live": [], "differs": False} for s in final]

    # final words, each knowing its line; windows start at line starts
    fwords = []   # (row, token dict, normalised)
    bounds = []   # window start times
    for i, s in enumerate(final):
        if not bounds or s.get("start", 0) >= bounds[-1] + WINDOW:
            bounds.append(s.get("start", 0))
        for w in _words(s.get("text")):
            tok = {"w": w, "d": False}
            rows[i]["final"].append(tok)
            fwords.append((i, tok, norm(w), len(bounds) - 1))

    # draft words, each put in the window its line's middle falls in
    lwords = []   # (token dict, normalised, window, time)
    for s in live:
        mid = (s.get("start", 0) + s.get("end", s.get("start", 0))) / 2
        win = max(0, bisect.bisect_right(bounds, mid) - 1) if bounds else 0
        for w in _words(s.get("text")):
            lwords.append(({"w": w, "d": False}, norm(w), win, mid))

    starts = [r["start"] for r in rows]

    def nearest_row(t: float) -> int:
        return max(0, bisect.bisect_right(starts, t) - 1)

    same = 0
    for win in range(max(len(bounds), 1)):
        b = [(row, tok, n) for row, tok, n, wi in fwords if wi == win and n]
        a = [(tok, n, t) for tok, n, wi, t in lwords if wi == win]
        a_cmp = [(tok, n, t) for tok, n, t in a if n]
        matcher = difflib.SequenceMatcher(None, [n for _, n, _ in a_cmp], [n for _, _, n in b], autojunk=False)
        place = {}    # id(draft token) -> row
        for op, i1, i2, j1, j2 in matcher.get_opcodes():
            for k in range(i1, i2):
                tok, _, t = a_cmp[k]
                if b:
                    j = j1 + min(k - i1, j2 - j1 - 1) if j2 > j1 else min(j1, len(b) - 1)
                    place[id(tok)] = b[j][0]
                elif rows:
                    place[id(tok)] = nearest_row(t)
                if op == "equal":
                    same += 1
                else:
                    tok["d"] = True
            if op != "equal":
                for j in range(j1, j2):
                    b[j][1]["d"] = True
        # punctuation-only draft tokens ride along with the word before them
        last = None
        for tok, n, t in a:
            row = place.get(id(tok), last if last is not None else (nearest_row(t) if rows else None))
            last = row
            if row is not None:
                rows[row]["live"].append(tok)

    if not rows and lwords:   # nothing came out afterwards: show the draft on its own
        for s in live:
            toks = [{"w": w, "d": bool(norm(w))} for w in _words(s.get("text"))]
            rows.append({"start": s.get("start", 0), "end": s.get("end", 0), "speaker": -1,
                         "final": [], "live": toks, "differs": True})

    for r in rows:
        r["differs"] = any(t["d"] for t in r["final"]) or any(t["d"] for t in r["live"])

    n_live = sum(1 for _, n, _, _ in lwords if n)
    n_final = sum(1 for _, _, n, _ in fwords if n)
    changed = sum(1 for _, tok, n, _ in fwords if n and tok["d"])
    agreement = round(100 * 2 * same / (n_live + n_final)) if n_live + n_final else 100
    return {"rows": rows, "stats": {"live_words": n_live, "final_words": n_final, "same": same,
                                    "changed": changed, "agreement": agreement,
                                    "rows_differ": sum(1 for r in rows if r["differs"])}}
