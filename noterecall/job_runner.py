"""Deep module for background transcription jobs, live recording sessions, and recovery.

Owns the job queue, worker loop, in-memory live progress/lines, active live
recording sessions, post-live Opus compression, and restart re-queuing.
"""

import json
import queue
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from noterecall.system import config
from noterecall.storage import corrections
from noterecall.pipeline import linkfetch
from noterecall.pipeline import live as live_mod
from noterecall.pipeline import pipeline
from noterecall.ai import summarizer
from noterecall.storage import voices as voices_mod
from noterecall.storage.meeting_store import MeetingStore

DOWNLOAD_SHARE = 4   # a link's download fills 0..4 %, just under "converting"
MAX_LIVE_BODY = live_mod.SR * 2 * 120   # two minutes of audio in one request is plenty


def _note_diarizer(meta: dict, result: dict):
    """Which speaker model ran, and when Nemotron-3 was chosen but Standard ran
    instead, why (diarizer_fallback: {'code', 'detail'}); a clean run clears it."""
    if result.get("diarizer"):
        meta["diarizer"] = result["diarizer"]
    if result.get("diarizer_fallback"):
        meta["diarizer_fallback"] = result["diarizer_fallback"]
    else:
        meta.pop("diarizer_fallback", None)


def _compress_recording(d: Path) -> str:
    """audio.wav -> audio.ogg (Opus, a tenth of the size) once it has been transcribed twice.
    Returns the new file name, or '' to keep the wav (no Opus in this ffmpeg, or it failed)."""
    src, dst = d / live_mod.WAV_FILE, d / "audio.ogg"
    try:
        r = subprocess.run(
            [pipeline.FFMPEG, "-y", "-i", str(src), "-c:a", "libopus", "-b:a", "32k", str(dst)],
            capture_output=True, timeout=1800,
        )
        if r.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
            dst.unlink(missing_ok=True)
            return ""
    except Exception as e:
        print(f"[server] keeping the wav: {e}", flush=True)
        dst.unlink(missing_ok=True)
        return ""
    try:
        src.unlink()
    except OSError:
        pass   # still being played: it goes with the meeting
    return dst.name


class JobRunner:
    """Coordinates queued transcription/diarization jobs and active live recordings."""

    def __init__(self, store: MeetingStore):
        self.store = store
        self.jobs: "queue.Queue[tuple]" = queue.Queue()
        self.live_status: dict[str, dict] = {}  # id -> {stage, progress}
        # id -> lines transcribed so far in the running job. Memory only: nothing is
        # written until the job finishes, so an interrupted job leaves no half transcript.
        self.live_lines: dict[str, list] = {}
        self.live_sessions: dict[str, live_mod.Session] = {}  # id -> recording in progress
        self.live_sessions_lock = threading.Lock()
        self._started = False
        self._start_lock = threading.Lock()

    def enqueue(self, kind: str, mid: str, arg=None):
        self.jobs.put((kind, mid, arg))

    def queue_size(self) -> int:
        return self.jobs.qsize()

    def is_busy(self, mid: str | None = None) -> bool:
        if mid is not None:
            return mid in self.live_status
        return self.jobs.unfinished_tasks > 0 or bool(self.live_status)

    def _fetch_link(self, mid: str, d: Path, meta: dict, status):
        """Download a link meeting's audio (worker thread). Raises linkfetch.LinkError."""
        status("downloading", 0)
        got = linkfetch.fetch(
            meta["source_url"], d,
            lambda f: status("downloading", f * DOWNLOAD_SHARE),
        )
        meta["audio_file"] = got["file"]
        with self.store.lock(mid):
            self.store.merge_user_fields(mid, meta)
            # the video's own title, unless the user typed one or renamed it meanwhile
            if got["title"] and meta.get("title") == linkfetch.PLACEHOLDER_TITLE:
                meta["title"] = got["title"]
            self.store.write_meta_unlocked(mid, meta)

    def worker(self):
        while True:
            kind, mid, arg = self.jobs.get()
            d = self.store.data_dir / mid
            try:
                meta = self.store.read_meta(mid)
            except Exception:
                self.jobs.task_done()
                continue

            def status(stage, progress):
                progress = round(progress)
                changed = (meta.get("status") != stage or meta.get("progress") != progress)
                meta["status"], meta["progress"] = stage, progress
                if changed:  # progress callbacks fire very often; only hit disk on change
                    with self.store.lock(mid):
                        self.store.merge_user_fields(mid, meta)
                        self.store.write_meta_unlocked(mid, meta)
                # after the file: a reader that sees "error" here must also find the reason on disk
                self.live_status[mid] = {"stage": stage, "progress": progress}

            def line(seg):
                self.live_lines.setdefault(mid, []).append(
                    {"start": seg.get("start", 0), "text": seg.get("text", "")})

            # run_job only takes the status callback, so the line callback rides on it
            status.line = line

            try:
                t0 = time.time()
                if kind == "rediarize":
                    segments = self.store.read_transcript(mid)
                    result = pipeline.rediarize_job(
                        d / meta["audio_file"], d, segments, arg or None, status)
                    meta["num_speakers"] = arg or 0
                    _note_diarizer(meta, result)
                    # re-detecting speakers intentionally resets the names; persist
                    # the reset now so later merges pick up the empty dict from disk
                    with self.store.lock(mid):
                        self.store.merge_user_fields(mid, meta, skip=("speaker_names",))
                        meta["speaker_names"] = {}
                        self.store.write_meta_unlocked(mid, meta)
                else:
                    if meta.get("source_url") and not self.store.has_audio_in(d, meta):
                        self._fetch_link(mid, d, meta, status)
                    result = pipeline.run_job(
                        d / meta["audio_file"], d,
                        meta.get("language") or None,
                        meta.get("num_speakers") or None,
                        status,
                    )
                    meta.update(duration=result["duration"],
                                detected_language=result["language"])
                    if result.get("speakers_by"):
                        meta["speakers_by"] = result["speakers_by"]
                    _note_diarizer(meta, result)
                    if result.get("chunks"):
                        meta["chunks"] = result["chunks"]
                # clustering returns arbitrary ids; present them as Speaker 1..N
                order = pipeline.speaker_order(result["segments"])
                n_speakers = pipeline.compact_speakers(result["segments"])
                self.store.write_transcript(mid, result["segments"])
                # a fresh transcript or fresh speakers is the new original
                corrections.drop_backup(d)
                meta.pop("summary_stale", None)
                meta.update(
                    num_speakers_found=n_speakers or result["num_speakers"],
                    processing_seconds=round(time.time() - t0),
                )
                prints = voices_mod.remap(result.get("voiceprints") or {}, order)
                voices_mod.save_meeting(d, prints)
                meta.pop("voice_matches", None)
                with self.store.lock(mid):
                    self.store.merge_user_fields(mid, meta)
                    if self.store.recognise_voices(meta, prints):
                        self.store.write_meta_unlocked(mid, meta)  # on disk now, so later merges keep the names
                summary, engine = summarizer.summarize(
                    result["segments"], meta.get("speaker_names", {}))
                self.store.write_summary(mid, summary)
                meta["summary_engine"] = engine
                if meta.get("live") and meta.get("audio_file") == live_mod.WAV_FILE:
                    meta["audio_file"] = _compress_recording(d) or meta["audio_file"]
                meta.pop("error", None)
                meta.pop("error_code", None)
                self.live_lines.pop(mid, None)  # before "done" is visible: the real transcript takes over
                status("done", 100)
            except Exception as e:
                import traceback
                traceback.print_exc()
                meta["error"] = str(e)
                # link failures carry a code the screens translate; anything else clears it
                if isinstance(e, linkfetch.LinkError):
                    meta["error_code"] = "link_" + e.code
                else:
                    meta.pop("error_code", None)
                self.live_lines.pop(mid, None)
                status("error", 0)
            finally:
                self.live_status.pop(mid, None)
                self.live_lines.pop(mid, None)
                self.jobs.task_done()

    def requeue_unfinished(self):
        """Jobs interrupted by a server restart get re-run from scratch."""
        for d in sorted(self.store.data_dir.iterdir()):
            mp = d / "meta.json"
            if not mp.exists():
                continue
            try:
                m = json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if m.get("status") == "recording":
                if not live_mod.recover(d):
                    shutil.rmtree(d, ignore_errors=True)
                    continue
                m.update(status="queued", progress=0)
                self.store.write_meta(m["id"], m)
            if m.get("status") not in ("done", "error"):
                print(f"[server] re-queuing interrupted job {m['id']}", flush=True)
                self.enqueue("full", m["id"], None)

    def start_worker(self) -> bool:
        """Start the worker thread once. Returns True if started by this call."""
        with self._start_lock:
            if self._started:
                return False
            self._started = True
            self.store.ensure_dir()
            threading.Thread(target=self.worker, daemon=True).start()
            return True

    def retranscribe(self, mid: str) -> dict:
        """Re-run the whole pipeline on stored audio using the currently configured engine."""
        with self.store.lock(mid):
            meta = self.store.read_meta(mid)
            meta["engine"] = config.load()["engine"]
            meta["status"], meta["progress"] = "queued", 0
            self.store.write_meta_unlocked(mid, meta)
        self.enqueue("full", mid, None)
        return {"ok": True, "engine": meta["engine"]}

    def rediarize(self, mid: str, num_speakers: int = 0) -> dict:
        """Re-run speaker detection only (keeps the transcript text)."""
        if not self.store.read_transcript(mid):
            raise ValueError("no transcript yet")
        with self.store.lock(mid):
            meta = self.store.read_meta(mid)
            meta["status"], meta["progress"] = "queued", 0
            self.store.write_meta_unlocked(mid, meta)
        self.enqueue("rediarize", mid, num_speakers if num_speakers > 0 else None)
        return {"ok": True}

    # ---------------------------------------------------------------- live recordings

    def _live_ended(self, session):
        """A recording stopped (or was discarded): queue the full transcript, or remove it all."""
        with self.live_sessions_lock:
            self.live_sessions.pop(session.mid, None)
        d = session.dir
        if session.state == "cancelled" or session.samples == 0 or not (d / live_mod.WAV_FILE).exists():
            shutil.rmtree(d, ignore_errors=True)
            return
        with self.store.lock(session.mid):
            meta = self.store.read_meta(session.mid)
            meta.update(status="queued", progress=0)
            self.store.write_meta_unlocked(session.mid, meta)
        self.enqueue("full", session.mid, None)

    def live_start(self, body: dict | None = None) -> dict:
        body = body or {}
        language = body.get("language") if body.get("language") in ("ms", "en") else ""
        try:
            speakers = max(0, int(body.get("num_speakers") or 0))
        except (TypeError, ValueError):
            speakers = 0
        title = " ".join(str(body.get("title") or "").split())[:200] or \
            "Recording " + datetime.now().strftime("%Y-%m-%d %H-%M")
        mid, d = self.store.create_live(title, language, speakers)
        session = live_mod.Session(mid, d, language or None, pipeline.transcribe_live, self._live_ended)
        with self.live_sessions_lock:
            self.live_sessions[mid] = session
        return {"id": mid, "sample_rate": live_mod.SR}

    def get_live_session(self, mid: str):
        return self.live_sessions.get(mid)

    def live_view(self, mid: str, after: int = 0) -> dict | None:
        session = self.live_sessions.get(mid)
        if session:
            return session.view(after)
        draft = live_mod.read_draft(self.store.meeting_dir(mid))
        if draft is None:
            return None
        lines = draft["lines"]
        return {"state": "done", "error": draft.get("error", ""), "total": len(lines),
                "lines": lines[max(0, after):], "recorded": None, "transcribed": None}

    def live_cancel(self, mid: str):
        session = self.live_sessions.get(mid)
        if session:
            session.cancel()

    def get_live_lines(self, mid: str, after: int = 0) -> dict:
        meta = self.store.read_meta(mid)
        live = self.live_status.get(mid)
        if live:
            meta.update(status=live["stage"], progress=live["progress"])
        lines = self.live_lines.get(mid) or []
        session = self.live_sessions.get(mid)
        if session:
            lines = [{"start": x["start"], "text": x["text"]} for x in session.view()["lines"]]
        after = max(0, after)
        return {"status": meta.get("status"), "progress": meta.get("progress", 0),
                "total": len(lines), "lines": lines[after:]}

    def delete_or_cancel(self, mid: str):
        session = self.live_sessions.get(mid)
        if session:
            session.cancel()
            return
        self.store.delete(mid)
