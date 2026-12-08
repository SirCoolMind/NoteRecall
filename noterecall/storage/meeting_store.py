"""Deep module for on-disk meeting storage, per-meeting locking, and atomic I/O.

Owns everything under DATA_DIR/<meeting_id>/: meta.json, transcript.json,
summary.md, audio files, tags, speaker names, corrections, and voice hooks.
"""

import json
import os
import shutil
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable

from noterecall.system import config
from noterecall.storage import corrections
from noterecall.pipeline import linkfetch
from noterecall.pipeline import live as live_mod
from noterecall.ai import summarizer
from noterecall.storage import voices as voices_mod

USER_FIELDS = ("title", "speaker_names", "tags")  # editable by the user at any time
MAX_TAGS, MAX_TAG_CHARS = 12, 30


class MeetingNotFoundError(FileNotFoundError):
    """Raised when a meeting directory does not exist."""


class MeetingBusyError(RuntimeError):
    """Raised when a mutation is attempted on a meeting currently being processed."""


def new_meeting_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]


def clean_tags(value) -> list[str]:
    """Tags as sent -> a tidy list: trimmed, spaces collapsed, no repeats (ignoring case),
    at most MAX_TAGS of at most MAX_TAG_CHARS each. Order kept."""
    if not isinstance(value, list):
        return []
    out, seen = [], set()
    for raw in value:
        tag = " ".join(str(raw).split())[:MAX_TAG_CHARS].strip()
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
        if len(out) == MAX_TAGS:
            break
    return out


def speaker_label(meta: dict, spk: int) -> str:
    if spk < 0:
        return "?"
    return meta.get("speaker_names", {}).get(str(spk), f"Speaker {spk + 1}")


def _replace_file(tmp: Path, p: Path, data: str):
    """Windows-safe atomic file replacement with retry on transient PermissionError."""
    for _ in range(25):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            # Windows: replace fails while a reader has the file open
            time.sleep(0.02)
    tmp.unlink(missing_ok=True)
    p.write_text(data, encoding="utf-8")  # last resort, non-atomic


class MeetingStore:
    """Owns meeting persistence, per-meeting locks, and atomic updates under data_dir."""

    def __init__(self, data_dir: Path | Callable[[], Path]):
        self._data_dir = data_dir
        self._meta_locks: dict[str, threading.RLock] = {}
        self._meta_locks_guard = threading.Lock()

    @property
    def data_dir(self) -> Path:
        return self._data_dir() if callable(self._data_dir) else self._data_dir

    def ensure_dir(self):
        self.data_dir.mkdir(exist_ok=True)

    def meeting_dir(self, mid: str) -> Path:
        d = self.data_dir / mid
        if not d.is_dir():
            raise MeetingNotFoundError("meeting not found")
        return d

    def lock(self, mid: str) -> threading.RLock:
        """Per-meeting lock: serialises every read-modify-write of meta.json."""
        with self._meta_locks_guard:
            return self._meta_locks.setdefault(mid, threading.RLock())

    def read_meta(self, mid: str) -> dict:
        p = self.meeting_dir(mid) / "meta.json"
        for attempt in range(3):
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                if attempt == 2:
                    raise
                time.sleep(0.05)

    def write_meta_unlocked(self, mid: str, meta: dict):
        # atomic: write to temp file then replace, so readers never see a partial file
        p = self.data_dir / mid / "meta.json"
        tmp = p.with_suffix(".json.tmp")
        data = json.dumps(meta, ensure_ascii=False, indent=1)
        tmp.write_text(data, encoding="utf-8")
        _replace_file(tmp, p, data)

    def write_meta(self, mid: str, meta: dict):
        with self.lock(mid):
            self.write_meta_unlocked(mid, meta)

    def merge_user_fields(self, mid: str, meta: dict, skip=()):
        """Pull user-editable fields from disk into a worker's stale copy.
        Caller must hold lock(mid)."""
        try:
            disk = self.read_meta(mid)
        except Exception:
            return
        for k in USER_FIELDS:
            if k in disk and k not in skip:
                meta[k] = disk[k]

    def write_transcript(self, mid: str, segments: list):
        """Atomic like meta.json, so a reader never sees half a transcript."""
        p = self.data_dir / mid / "transcript.json"
        tmp = p.with_suffix(".json.tmp")
        data = json.dumps(segments, ensure_ascii=False)
        tmp.write_text(data, encoding="utf-8")
        _replace_file(tmp, p, data)

    def read_transcript(self, mid: str) -> list[dict]:
        p = self.meeting_dir(mid) / "transcript.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    def read_summary(self, mid: str) -> str:
        p = self.data_dir / mid / "summary.md"
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def write_summary(self, mid: str, text: str):
        (self.data_dir / mid / "summary.md").write_text(text, encoding="utf-8")

    @staticmethod
    def quick_summary(d: Path) -> str:
        """The gist shown on a schedule row; empty when there is no (readable) summary.md."""
        try:
            return summarizer.quick_summary((d / "summary.md").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""

    @staticmethod
    def has_audio_in(d: Path, meta: dict) -> bool:
        name = meta.get("audio_file")
        return bool(name) and (d / name).is_file()

    def audio_path(self, mid: str) -> Path:
        meta = self.read_meta(mid)
        d = self.data_dir / mid
        if not self.has_audio_in(d, meta):
            raise MeetingNotFoundError("no audio yet")
        return d / meta["audio_file"]

    def all_meeting_dirs(self) -> list[Path]:
        return [d for d in sorted(self.data_dir.iterdir()) if d.is_dir() and (d / "meta.json").exists()]

    # ---------------------------------------------------------------- voices

    def recognise_voices(self, meta: dict, prints: dict) -> dict:
        """Fill in names for speakers who sound like a voice named in an earlier meeting
        (only when 'Recognise speakers' is on, and never over a name the user gave)."""
        if not prints or not config.load().get("remember_voices"):
            return {}
        names = meta.setdefault("speaker_names", {})
        found = voices_mod.match(prints, voices_mod.load_library(self.data_dir), skip=set(names))
        for spk, hit in found.items():
            names[spk] = hit["name"]
        if found:
            meta["voice_matches"] = found
        return found

    def learn_voices(self, mid: str, named: dict):
        """The user named speakers: remember how each of them sounds under that name."""
        if not named or not config.load().get("remember_voices"):
            return
        prints = voices_mod.load_meeting(self.data_dir / mid)
        for spk, name in named.items():
            if spk in prints and name:
                voices_mod.learn(self.data_dir, name, prints[spk], source=f"{mid}:{spk}")

    # ---------------------------------------------------------------- create & query

    def create_from_file(self, src, filename: str, title: str = "", language: str = "",
                         num_speakers: int = 0, extra: dict | None = None) -> str:
        """Create a meeting directory and meta.json from a readable binary file object."""
        mid = new_meeting_id()
        d = self.data_dir / mid
        d.mkdir()
        safe_name = "audio" + Path(filename or "audio.mp3").suffix.lower()
        with open(d / safe_name, "wb") as f:
            shutil.copyfileobj(src, f)
        meta = {
            "id": mid,
            "title": title.strip() or Path(filename or "Meeting").stem,
            "created": datetime.now().isoformat(timespec="seconds"),
            "audio_file": safe_name,
            "language": language if language in ("ms", "en") else "",
            "num_speakers": num_speakers if num_speakers > 0 else 0,
            "status": "queued", "progress": 0,
            "speaker_names": {},
            "engine": config.load()["engine"],
            **(extra or {}),
        }
        self.write_meta(mid, meta)
        return mid

    def create_from_link(self, url: str, title: str = "", language: str = "", num_speakers: int = 0) -> str:
        """Create a meeting record for a YouTube link; audio is downloaded by the worker."""
        mid = new_meeting_id()
        (self.data_dir / mid).mkdir()
        meta = {
            "id": mid,
            "title": title.strip() or linkfetch.PLACEHOLDER_TITLE,
            "created": datetime.now().isoformat(timespec="seconds"),
            "audio_file": "",
            "source_url": url,
            "language": language if language in ("ms", "en") else "",
            "num_speakers": num_speakers,
            "status": "queued", "progress": 0,
            "speaker_names": {},
            "engine": config.load()["engine"],
        }
        self.write_meta(mid, meta)
        return mid

    def create_live(self, title: str, language: str = "", num_speakers: int = 0) -> tuple[str, Path]:
        """Create a meeting directory in 'recording' status for live browser capture."""
        mid = new_meeting_id()
        d = self.data_dir / mid
        d.mkdir()
        self.write_meta(mid, {
            "id": mid, "title": title,
            "created": datetime.now().isoformat(timespec="seconds"),
            "audio_file": live_mod.WAV_FILE,
            "language": language, "num_speakers": num_speakers,
            "status": "recording", "progress": 0,
            "speaker_names": {}, "engine": config.load()["engine"],
            "live": True,
        })
        return mid, d

    def list_meetings(self, live_status: dict | None = None) -> list[dict]:
        out = []
        live_status = live_status or {}
        for d in sorted(self.data_dir.iterdir(), reverse=True):
            if (d / "meta.json").exists():
                m = json.loads((d / "meta.json").read_text(encoding="utf-8"))
                live = live_status.get(m["id"])
                if live:
                    m.update(status=live["stage"], progress=live["progress"])
                m["quick_summary"] = self.quick_summary(d)
                out.append(m)
        return out

    def get_meeting(self, mid: str, live_status: dict | None = None) -> dict:
        meta = self.read_meta(mid)
        live = (live_status or {}).get(mid)
        if live:
            meta.update(status=live["stage"], progress=live["progress"])
        return {
            "meta": meta,
            "segments": self.read_transcript(mid),
            "summary": self.read_summary(mid),
            # True while the untouched transcript is kept beside a corrected one
            "corrected": corrections.has_backup(self.data_dir / mid),
            "known_names": self.known_speaker_names(),
        }

    def list_tags(self) -> list[dict]:
        """Every tag in use, most used first, with how many meetings carry it."""
        counts: dict[str, list] = {}
        for d in self.data_dir.iterdir():
            p = d / "meta.json"
            if not p.exists():
                continue
            try:
                tags = json.loads(p.read_text(encoding="utf-8")).get("tags") or []
            except (OSError, json.JSONDecodeError):
                continue
            for t in tags:
                entry = counts.setdefault(t.lower(), [t, 0])
                entry[1] += 1
        return [{"tag": t, "count": n} for t, n in sorted(counts.values(), key=lambda x: (-x[1], x[0].lower()))]

    def known_speaker_names(self) -> list[str]:
        """Every name the user has given a speaker, in any meeting."""
        names = set()
        for d in self.data_dir.iterdir():
            try:
                m = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            names.update(str(v).strip() for v in (m.get("speaker_names") or {}).values() if str(v).strip())
        return sorted(names, key=str.casefold)

    # ---------------------------------------------------------------- mutations & corrections

    def refresh_summary(self, mid: str, meta: dict, segments: list, names_only: bool = False) -> str:
        """After a correction. The built-in summary is instant, so it is rewritten
        on the spot. An AI-written one is kept and marked stale. Caller holds lock(mid)."""
        p = self.data_dir / mid / "summary.md"
        if meta.get("summary_engine") == "extractive" and segments:
            text = summarizer.extractive(segments, meta.get("speaker_names", {}))
            p.write_text(text, encoding="utf-8")
            meta.pop("summary_stale", None)
            return text
        if not names_only:
            meta["summary_stale"] = True
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def patch_meeting(self, mid: str, body: dict) -> dict:
        with self.lock(mid):
            meta = self.read_meta(mid)
            if "title" in body:
                meta["title"] = str(body["title"]).strip() or meta["title"]
            if "tags" in body:
                meta["tags"] = clean_tags(body["tags"])
            named = {}
            if "speaker_names" in body:
                named = {str(k): str(v).strip() for k, v in body["speaker_names"].items() if str(v).strip()}
                meta.setdefault("speaker_names", {}).update(named)
                matches = meta.get("voice_matches") or {}
                for k in named:
                    matches.pop(k, None)     # the user has now chosen this name themselves
                if "voice_matches" in meta and not matches:
                    meta.pop("voice_matches")
                if meta.get("status") == "done":
                    # the built-in summary prints names in its speaking-time list
                    self.refresh_summary(mid, meta, self.read_transcript(mid), names_only=True)
            self.write_meta_unlocked(mid, meta)
        self.learn_voices(mid, named)
        return meta

    def apply_correction(self, mid: str, change, is_busy: Callable[[str], bool]) -> dict:
        """Run change(segments, meta) -> (changed indexes, removed index or None)
        on a finished meeting and save the result."""
        d = self.meeting_dir(mid)
        with self.lock(mid):
            meta = self.read_meta(mid)
            if meta.get("status") != "done" or is_busy(mid):
                raise MeetingBusyError("this meeting is being processed")
            segments = self.read_transcript(mid)
            before = json.dumps(segments, ensure_ascii=False)
            names_before = dict(meta.get("speaker_names") or {})
            meta.setdefault("speaker_names", {})
            changed, removed = change(segments, meta)
            summary = None
            if changed or removed is not None:
                corrections.backup_once(d, json.loads(before), names_before)
                self.write_transcript(mid, segments)
                meta["num_speakers_found"] = len(corrections.speakers_in(segments))
                summary = self.refresh_summary(mid, meta, segments)
                self.write_meta_unlocked(mid, meta)
            if summary is None:
                summary = self.read_summary(mid)
            return {
                "changed": {str(i): segments[i] for i in changed},
                "removed": removed,
                "meta": meta,
                "summary": summary,
                "corrected": corrections.has_backup(d),
            }

    def discard_corrections(self, mid: str, is_busy: Callable[[str], bool],
                            live_status: dict | None = None) -> dict:
        """Put the transcript back as the pipeline wrote it and forget every correction."""
        d = self.meeting_dir(mid)
        with self.lock(mid):
            meta = self.read_meta(mid)
            if meta.get("status") != "done" or is_busy(mid):
                raise MeetingBusyError("this meeting is being processed")
            if not corrections.has_backup(d):
                raise ValueError("nothing to discard")
            original = corrections.read_backup(d)
            self.write_transcript(mid, original["segments"])
            meta["speaker_names"] = original["speaker_names"]
            meta["num_speakers_found"] = len(corrections.speakers_in(original["segments"]))
            self.refresh_summary(mid, meta, original["segments"])
            self.write_meta_unlocked(mid, meta)
            corrections.drop_backup(d)
        return self.get_meeting(mid, live_status)

    def resummarize(self, mid: str, style: str | None = None) -> dict:
        """Write the summary again; keeps existing summary if the AI model fails."""
        meta = self.read_meta(mid)
        segments = self.read_transcript(mid)
        if not segments:
            raise ValueError("no transcript yet")
        if style not in (*summarizer.STYLES, "custom"):
            style = meta.get("summary_style")
        report = {}
        summary, engine = summarizer.summarize(
            segments, meta.get("speaker_names", {}), style=style, report=report)
        old = self.data_dir / mid / "summary.md"
        if report.get("error") and old.exists() and old.read_text(encoding="utf-8").strip():
            return {"summary": old.read_text(encoding="utf-8"), "engine": meta.get("summary_engine", ""),
                    "error": report["error"], "model": report.get("model", ""), "kept": True}
        old.write_text(summary, encoding="utf-8")
        with self.lock(mid):
            meta = self.read_meta(mid)  # re-read: names may have changed during the summary
            meta["summary_engine"] = engine
            if style:
                meta["summary_style"] = style
            meta.pop("summary_stale", None)
            self.write_meta_unlocked(mid, meta)
        return {"summary": summary, "engine": engine, "error": report.get("error", ""),
                "model": report.get("model", ""), "kept": False}

    def delete(self, mid: str):
        shutil.rmtree(self.meeting_dir(mid))
