"""Recognise speakers across meetings (opt-in: Settings -> Speakers -> Recognise speakers).

How it works:
  1. After speaker detection, each speaker in a meeting gets one voiceprint: the TitaNet
     embedding (the same model the speaker detection uses) averaged over up to a minute of their
     longest lines. It is saved with the meeting as voices.json.
  2. When you name a speaker, that voiceprint is added to a small library under the name
     (<data>/_voices.json), averaged with what was there before.
  3. When a new meeting finishes, each unnamed speaker is compared with the library. A name is
     filled in only when the match is clearly good (MATCH_SCORE) and clearly better than the
     next best name (MATCH_MARGIN). The page says which names were filled in this way.

A voiceprint is a list of numbers that describes how a voice sounds; it is not audio and the
words cannot be recovered from it. It never leaves this computer. "Forget" removes it.
"""

import json
import math
import threading
import time
from pathlib import Path

LIBRARY_NAME = "_voices.json"
MEETING_FILE = "voices.json"
MIN_LINE_SECONDS = 1.0
MAX_SECONDS_PER_SPEAKER = 60.0
MAX_LINES_PER_SPEAKER = 20
MATCH_SCORE = 0.62
MATCH_MARGIN = 0.06
SAMPLE_RATE = 16000

_lock = threading.Lock()


# ---------------------------------------------------------------- vectors

def normalize(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v] if n else list(v)


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return -1.0
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else -1.0


def mean(vectors: list[list[float]], weights: list[float] | None = None) -> list[float]:
    weights = weights or [1.0] * len(vectors)
    total = sum(weights) or 1.0
    return [sum(w * v[i] for v, w in zip(vectors, weights)) / total for i in range(len(vectors[0]))]


# ---------------------------------------------------------------- voiceprints from audio

def pick_lines(segments: list[dict]) -> dict[int, list[tuple[float, float]]]:
    """For each speaker, the (start, end) of their longest lines, up to MAX_SECONDS_PER_SPEAKER."""
    by: dict[int, list[tuple[float, float]]] = {}
    for s in segments:
        spk = s.get("speaker", -1)
        if spk is None or spk < 0:
            continue
        start, end = float(s["start"]), float(s["end"])
        if end - start >= MIN_LINE_SECONDS:
            by.setdefault(spk, []).append((start, end))
    out = {}
    for spk, lines in by.items():
        lines.sort(key=lambda r: r[1] - r[0], reverse=True)
        chosen, used = [], 0.0
        for start, end in lines[:MAX_LINES_PER_SPEAKER]:
            if used >= MAX_SECONDS_PER_SPEAKER:
                break
            end = min(end, start + (MAX_SECONDS_PER_SPEAKER - used) + MIN_LINE_SECONDS)
            chosen.append((start, end))
            used += end - start
        out[spk] = chosen
    return out


def make_extractor(model_path: str, provider: str = "cpu", threads: int = 2):
    import sherpa_onnx
    return sherpa_onnx.SpeakerEmbeddingExtractor(sherpa_onnx.SpeakerEmbeddingExtractorConfig(
        model=str(model_path), num_threads=threads, provider=provider))


def embed(extractor, samples) -> list[float]:
    stream = extractor.create_stream()
    stream.accept_waveform(SAMPLE_RATE, samples)
    stream.input_finished()
    return list(extractor.compute(stream))


def speaker_voiceprints(audio, segments: list[dict], extractor) -> dict[str, list[float]]:
    """{str(speaker): voiceprint} for every speaker with enough clear speech. audio is 16 kHz
    mono float32 (pipeline.load_wav). Speakers with nothing long enough are left out."""
    out = {}
    for spk, lines in pick_lines(segments).items():
        vecs, weights = [], []
        for start, end in lines:
            chunk = audio[int(start * SAMPLE_RATE):int(end * SAMPLE_RATE)]
            if len(chunk) < MIN_LINE_SECONDS * SAMPLE_RATE:
                continue
            vecs.append(normalize(embed(extractor, chunk)))
            weights.append(end - start)
        if vecs:
            out[str(spk)] = [round(x, 6) for x in normalize(mean(vecs, weights))]
    return out


def remap(prints: dict[str, list[float]], order: dict[int, int]) -> dict[str, list[float]]:
    """Voiceprints keyed by raw cluster id -> keyed by the speaker number shown (pipeline.speaker_order)."""
    return {str(order[int(k)]): v for k, v in prints.items() if int(k) in order}


# ---------------------------------------------------------------- per meeting

def save_meeting(meeting_dir: Path, prints: dict[str, list[float]]):
    p = Path(meeting_dir) / MEETING_FILE
    if prints:
        p.write_text(json.dumps(prints), encoding="utf-8")
    else:
        p.unlink(missing_ok=True)


def load_meeting(meeting_dir: Path) -> dict[str, list[float]]:
    try:
        return json.loads((Path(meeting_dir) / MEETING_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- the library of named voices

def _library_path(data_dir: Path) -> Path:
    return Path(data_dir) / LIBRARY_NAME


def load_library(data_dir: Path) -> list[dict]:
    try:
        data = json.loads(_library_path(data_dir).read_text(encoding="utf-8"))
        return [p for p in data.get("profiles", []) if p.get("name") and p.get("embedding")]
    except (OSError, ValueError, AttributeError):
        return []


def _save_library(data_dir: Path, profiles: list[dict]):
    p = _library_path(data_dir)
    if not profiles:
        p.unlink(missing_ok=True)
        return
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": 1, "profiles": profiles}), encoding="utf-8")
    tmp.replace(p)


def learn(data_dir: Path, name: str, voiceprint: list[float], source: str = "") -> dict:
    """Add a voiceprint to the named voice (created if new), as a running average.
    The same meeting speaker taught twice under one name counts once."""
    name = " ".join(str(name).split())[:80]
    with _lock:
        profiles = load_library(data_dir)
        prof = next((p for p in profiles if p["name"].lower() == name.lower()), None)
        if prof is None:
            prof = {"name": name, "embedding": normalize(voiceprint), "count": 1, "sources": [source] if source else []}
            profiles.append(prof)
        elif not source or source not in prof.get("sources", []):
            n = prof.get("count", 1)
            prof["embedding"] = normalize(mean([prof["embedding"], voiceprint], [n, 1]))
            prof["count"] = n + 1
            if source:
                prof["sources"] = (prof.get("sources", []) + [source])[-50:]
        prof["embedding"] = [round(x, 6) for x in prof["embedding"]]
        prof["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _save_library(data_dir, profiles)
        return prof


def forget(data_dir: Path, name: str | None = None) -> int:
    """Forget one named voice, or every voice when name is None. Returns how many were removed."""
    with _lock:
        profiles = load_library(data_dir)
        keep = [] if name is None else [p for p in profiles if p["name"].lower() != name.lower()]
        _save_library(data_dir, keep)
        return len(profiles) - len(keep)


def match(prints: dict[str, list[float]], profiles: list[dict], skip: set[str] = frozenset()) -> dict[str, dict]:
    """{speaker: {"name", "score"}} for the speakers that clearly sound like a named voice.
    Each name is given to at most one speaker (the best-scoring one); speakers in skip are left out."""
    candidates = []
    for spk, vec in prints.items():
        if spk in skip:
            continue
        scores = sorted(((cosine(vec, p["embedding"]), p["name"]) for p in profiles), reverse=True)
        if not scores:
            continue
        best, name = scores[0]
        runner = scores[1][0] if len(scores) > 1 else -1.0
        if best >= MATCH_SCORE and best - runner >= MATCH_MARGIN:
            candidates.append((best, spk, name))
    out, used = {}, set()
    for score, spk, name in sorted(candidates, reverse=True):
        if name.lower() in used:
            continue
        used.add(name.lower())
        out[spk] = {"name": name, "score": round(score, 3)}
    return out
