"""Watch folder: recordings saved into a folder you choose are added to the queue by themselves.

Off until a folder is set (Settings -> General -> Watch folder). Every SCAN_SECONDS the
folder (not its subfolders) is listed. A recording is taken once its size has stayed the
same for one whole scan, so a file still being copied or recorded is left alone until it
is finished. Files are COPIED into NoteRecall; the folder itself is never changed.

What was already taken is remembered in <data>/_watch.json by path, size and modified time,
so a restart does not add them again, and a file that is replaced by a new one is.
"""

import json
import threading
import time
from pathlib import Path

EXTENSIONS = {".mp3", ".wav", ".m4a", ".mp4", ".mkv", ".ogg", ".opus", ".flac", ".aac", ".webm"}
SCAN_SECONDS = 20
STATE_NAME = "_watch.json"
MIN_BYTES = 1024          # skip empty or placeholder files


def folder_status(path: str) -> dict:
    """{"state": "off"|"ok"|"missing"|"not_folder", "path"} for the Settings page."""
    path = (path or "").strip()
    if not path:
        return {"state": "off", "path": ""}
    p = Path(path).expanduser()
    if not p.exists():
        return {"state": "missing", "path": str(p)}
    if not p.is_dir():
        return {"state": "not_folder", "path": str(p)}
    return {"state": "ok", "path": str(p)}


class Watcher:
    """One scan loop. `get_folder()` returns the folder to watch ("" = off), `data_dir()` where
    the state file lives, and `add(path)` queues one recording and returns its meeting id."""

    def __init__(self, get_folder, data_dir, add):
        self.get_folder, self.data_dir, self.add = get_folder, data_dir, add
        self._sizes: dict[str, int] = {}     # path -> size seen at the last scan (not yet stable)
        self._lock = threading.Lock()
        self.last_scan = None
        self.last_added: list[dict] = []     # [{"file", "id", "at"}], newest first, a few kept
        self.last_error = ""

    # -- state on disk
    def _state_path(self) -> Path:
        return Path(self.data_dir()) / STATE_NAME

    def _load(self) -> dict:
        try:
            return json.loads(self._state_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, state: dict):
        p = self._state_path()
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
        tmp.replace(p)

    # -- one pass
    def scan(self) -> list[str]:
        """Look at the folder once; queue every recording that has stopped growing.
        Returns the meeting ids added."""
        with self._lock:
            self.last_scan = time.time()
            status = folder_status(self.get_folder())
            if status["state"] != "ok":
                self._sizes.clear()
                self.last_error = "" if status["state"] == "off" else status["state"]
                return []
            self.last_error = ""
            state = self._load()
            added, seen_now = [], {}
            try:
                entries = sorted(Path(status["path"]).iterdir())
            except OSError as e:
                self.last_error = f"unreadable: {e}"
                return []
            for f in entries:
                if f.suffix.lower() not in EXTENSIONS or f.name.startswith((".", "~$")):
                    continue
                try:
                    st = f.stat()
                except OSError:
                    continue
                if not f.is_file() or st.st_size < MIN_BYTES:
                    continue
                key, sig = str(f.resolve()), f"{st.st_size}:{int(st.st_mtime)}"
                if state.get(key) == sig:
                    continue
                seen_now[key] = st.st_size
                if self._sizes.get(key) != st.st_size:
                    continue          # new or still growing: wait for the next scan
                try:
                    mid = self.add(f)
                except Exception as e:  # one bad file must not stop the rest
                    self.last_error = f"{f.name}: {e}"
                    continue
                state[key] = sig
                added.append(mid)
                self.last_added.insert(0, {"file": f.name, "id": mid, "at": time.time()})
                del self.last_added[5:]
            self._sizes = seen_now
            if added:
                self._save(state)
            return added

    def run_forever(self, stop: threading.Event | None = None):
        stop = stop or threading.Event()
        while not stop.is_set():
            try:
                self.scan()
            except Exception as e:  # never let the loop die
                self.last_error = str(e)
            stop.wait(SCAN_SECONDS)

    def mark_existing(self):
        """Remember everything already in the folder without adding it: used when a folder is
        first chosen, so only recordings saved from now on are taken."""
        with self._lock:
            self.last_added = []   # those came from the old folder: don't report them for the new one
            status = folder_status(self.get_folder())
            if status["state"] != "ok":
                return 0
            state = self._load()
            n = 0
            for f in Path(status["path"]).iterdir():
                if f.suffix.lower() in EXTENSIONS and f.is_file():
                    st = f.stat()
                    state[str(f.resolve())] = f"{st.st_size}:{int(st.st_mtime)}"
                    n += 1
            self._save(state)
            self._sizes.clear()
            return n
