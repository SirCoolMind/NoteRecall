"""Record while transcribing: the browser streams the microphone here as 16 kHz mono PCM, and
Whisper writes a first draft a few seconds behind. When the recording stops, the whole file is
transcribed again by the normal pipeline, and compare.py sets the two side by side.

A session cuts the incoming audio into chunks of MIN_CHUNK..MAX_CHUNK seconds, at the quietest
moment it can find, so words are rarely split. The audio goes to audio.pcm as it arrives (so a
crash loses nothing), and the draft to live.json after every chunk.
"""

import json
import threading
import time
import wave
from pathlib import Path

import numpy as np

SR = 16000
MIN_CHUNK = 6.0      # seconds: shorter chunks give Whisper too little context
MAX_CHUNK = 25.0     # seconds: Whisper's window is 30
LOOK_BACK = 3.0      # seconds at the end of a chunk searched for a pause to cut at
FRAME = 0.25         # seconds: loudness is measured over frames this long
IDLE_FINISH = 60.0   # seconds without audio while recording: the browser went away, so finish
PCM_FILE = "audio.pcm"
WAV_FILE = "audio.wav"
DRAFT_FILE = "live.json"


def choose_cut(tail: np.ndarray, final: bool = False) -> int | None:
    """How many samples of `tail` (untranscribed audio, float32) to transcribe now, or None to
    wait for more. Cuts at a pause in the last LOOK_BACK seconds; a chunk at MAX_CHUNK is cut at
    its quietest moment, pause or not. When the recording has stopped, everything goes."""
    n = len(tail)
    if final and n <= MAX_CHUNK * SR:
        return n
    if n < MIN_CHUNK * SR:
        return None
    frame, hop = int(FRAME * SR), int(0.05 * SR)
    forced = n >= MAX_CHUNK * SR
    lo = int((MIN_CHUNK - 2) * SR) if forced else max(int((MIN_CHUNK - 2) * SR), n - int(LOOK_BACK * SR))
    hi = min(n, int(MAX_CHUNK * SR)) - frame
    if hi <= lo:
        return None
    starts = np.arange(lo, hi, hop)
    rms = np.array([float(np.sqrt(np.mean(tail[s:s + frame] ** 2))) for s in starts])
    best = int(np.argmin(rms))
    typical = float(np.sqrt(np.mean(tail[:hi] ** 2))) or 1e-9
    quiet = rms[best] < 0.35 * typical or rms[best] < 0.004
    if not quiet and not forced:
        return None
    return int(starts[best] + frame // 2)


def pcm_to_wav(pcm: Path, wav: Path):
    """Wrap raw 16-bit mono PCM in a wav header, in blocks (a two-hour recording is ~230 MB)."""
    with open(pcm, "rb") as src, wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        while block := src.read(1 << 20):
            w.writeframes(block[: len(block) // 2 * 2])


def read_draft(d: Path) -> dict | None:
    try:
        data = json.loads((d / DRAFT_FILE).read_text(encoding="utf-8"))
        return data if isinstance(data.get("lines"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


class Session:
    """One recording in progress. transcribe(audio, language) -> (segments, detected_language);
    on_end(session) runs once, from the session's thread, after it finished or was cancelled."""

    def __init__(self, mid: str, d: Path, language: str | None, transcribe, on_end):
        self.mid, self.dir, self.language = mid, d, language or None
        self.transcribe, self.on_end = transcribe, on_end
        self.samples = 0            # received
        self.committed = 0          # transcribed (or found silent)
        self.lines: list[dict] = []
        self.state = "recording"    # recording | finishing | done | cancelled
        self.error = ""
        self.detected = None
        self.last_audio = time.monotonic()
        self._cond = threading.Condition()
        self._out = open(d / PCM_FILE, "ab")
        self._thread = threading.Thread(target=self._run, daemon=True, name=f"live-{mid}")
        self._thread.start()

    # -- from the web requests
    def add(self, offset: int, data: bytes) -> int:
        """Append audio that starts at sample `offset`. A repeated chunk (a retried request) is
        skipped and a gap is filled with silence, so the timeline never drifts."""
        with self._cond:
            if self.state != "recording":
                raise RuntimeError("not recording")
            data = data[: len(data) // 2 * 2]
            if offset < self.samples:
                data = data[(self.samples - offset) * 2:]
            elif offset > self.samples:
                gap = min(offset - self.samples, int(MAX_CHUNK * SR))
                self._out.write(b"\0\0" * gap)
                self.samples += gap
            if data:
                self._out.write(data)
                self._out.flush()
                self.samples += len(data) // 2
            self.last_audio = time.monotonic()
            self._cond.notify_all()
            return self.samples

    def finish(self):
        with self._cond:
            if self.state == "recording":
                self.state = "finishing"
                self._cond.notify_all()

    def cancel(self):
        with self._cond:
            if self.state in ("recording", "finishing"):
                self.state = "cancelled"
                self._cond.notify_all()

    def join(self, timeout=None):
        self._thread.join(timeout)

    def view(self, after: int = 0) -> dict:
        with self._cond:
            return {"state": self.state, "error": self.error, "total": len(self.lines),
                    "lines": self.lines[max(0, after):],
                    "recorded": round(self.samples / SR, 1), "transcribed": round(self.committed / SR, 1)}

    # -- the session's own thread
    def _read(self, a: int, b: int) -> np.ndarray:
        with open(self.dir / PCM_FILE, "rb") as f:
            f.seek(a * 2)
            raw = f.read((b - a) * 2)
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

    def _save(self, complete: bool):
        data = {"lines": self.lines, "language": self.detected, "complete": complete, "error": self.error}
        tmp = self.dir / (DRAFT_FILE + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.dir / DRAFT_FILE)

    def _transcribe(self, start: int, audio: np.ndarray):
        if self.error:            # the model failed once: keep recording, stop drafting
            return
        try:
            # Like the full pipeline, which detects the language once: the first chunk with
            # speech decides it, so a mixed meeting does not flip language chunk to chunk.
            segs, lang = self.transcribe(audio, self.language or self.detected)
        except Exception as e:
            print(f"[live] transcription failed: {e}", flush=True)
            with self._cond:
                self.error = str(e) or type(e).__name__
            return
        if segs and not self.language and not self.detected:
            self.detected = lang
        off = start / SR
        new = [{"start": round(s["start"] + off, 2), "end": round(s["end"] + off, 2), "text": s["text"]}
               for s in segs if s.get("text", "").strip()]
        with self._cond:
            self.lines.extend(new)

    def _run(self):
        seen = -1
        try:
            while True:
                with self._cond:
                    while True:
                        if self.state == "cancelled":
                            return
                        if self.state == "recording" and time.monotonic() - self.last_audio > IDLE_FINISH:
                            print(f"[live] {self.mid}: no audio for {IDLE_FINISH:.0f}s, finishing", flush=True)
                            self.state = "finishing"
                        final = self.state == "finishing"
                        pending = self.samples - self.committed
                        if final or (pending >= MIN_CHUNK * SR and self.samples != seen):
                            break
                        self._cond.wait(1.0)
                    start, seen = self.committed, self.samples
                take = min(pending, int(MAX_CHUNK * SR))
                tail = self._read(start, start + take)
                cut = choose_cut(tail, final=final and pending <= MAX_CHUNK * SR)
                if cut is None:
                    continue            # no pause yet: wait for more audio
                if cut:
                    self._transcribe(start, tail[:cut])
                with self._cond:
                    self.committed = start + cut
                    done = final and self.committed >= self.samples
                self._save(complete=False)
                if done:
                    break
            self._out.close()
            pcm_to_wav(self.dir / PCM_FILE, self.dir / WAV_FILE)
            (self.dir / PCM_FILE).unlink(missing_ok=True)
            with self._cond:
                self.state = "done"
            self._save(complete=True)
        except Exception as e:      # never lose the recording over the draft
            print(f"[live] {self.mid} failed: {e}", flush=True)
            with self._cond:
                self.error = self.error or str(e)
                if self.state != "cancelled":
                    self.state = "done"
            try:
                self._out.close()
                if (self.dir / PCM_FILE).exists():
                    pcm_to_wav(self.dir / PCM_FILE, self.dir / WAV_FILE)
                    (self.dir / PCM_FILE).unlink(missing_ok=True)
            except OSError:
                pass
        finally:
            if not self._out.closed:
                self._out.close()
            self.on_end(self)


def recover(d: Path) -> bool:
    """After a restart in the middle of a recording: turn what arrived into audio.wav and mark the
    draft unfinished. True when there is audio to transcribe."""
    pcm = d / PCM_FILE
    if not pcm.exists() or pcm.stat().st_size < SR * 2:     # under a second
        pcm.unlink(missing_ok=True)
        return (d / WAV_FILE).exists()
    pcm_to_wav(pcm, d / WAV_FILE)
    pcm.unlink(missing_ok=True)
    draft = read_draft(d) or {"lines": []}
    draft["complete"] = False
    (d / DRAFT_FILE).write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
    return True
