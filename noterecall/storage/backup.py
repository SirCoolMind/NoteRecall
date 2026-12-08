"""Back up meetings to a zip and restore them from one.

A backup holds each meeting's folder as <meeting id>/<file> (audio, transcript, summary,
details, and the original transcript if it was corrected), so one meeting and all meetings
use the same layout. Restoring copies each meeting in as a new folder: one whose id is
already here gets a fresh id, so nothing is ever overwritten.

Restoring reads a zip the user chose, so it is careful: only plain file names (no folders
inside a meeting, no "..", no absolute paths), only meetings that have readable details,
and a cap on how much may be unpacked.
"""

import json
import re
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

SKIP_SUFFIXES = {".tmp"}
SKIP_NAMES = {"audio16k.wav", "_vad.wav", "_full.mp3"}
MAX_UNPACKED = 8 * 1024 ** 3          # 8 GB in all
MAX_RATIO = 200                        # a file may not unpack to more than 200x its packed size
_NAME = re.compile(r"^[A-Za-z0-9._ -]{1,120}$")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class RestoreError(ValueError):
    """The file is not a NoteRecall backup, or holds nothing that can be restored. .code says which."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _files(meeting_dir: Path):
    for f in sorted(meeting_dir.iterdir()):
        if f.is_file() and f.suffix not in SKIP_SUFFIXES and f.name not in SKIP_NAMES:
            yield f


def write_zip(meeting_dirs: list[Path], dest: Path) -> Path:
    """Write the given meeting folders into dest (a .zip). Audio is stored as is (already
    compressed); text is deflated."""
    with zipfile.ZipFile(dest, "w") as z:
        for d in meeting_dirs:
            if not (d / "meta.json").exists():
                continue
            for f in _files(d):
                packed = zipfile.ZIP_STORED if f.name.startswith("audio") else zipfile.ZIP_DEFLATED
                z.write(f, f"{d.name}/{f.name}", compress_type=packed)
    return dest


def temp_zip(meeting_dirs: list[Path]) -> Path:
    fd = tempfile.NamedTemporaryFile(prefix="noterecall-backup-", suffix=".zip", delete=False)
    fd.close()
    return write_zip(meeting_dirs, Path(fd.name))


def _plan(z: zipfile.ZipFile) -> dict[str, list[zipfile.ZipInfo]]:
    """Group the zip's files by meeting folder, rejecting anything unsafe."""
    total, groups = 0, {}
    for info in z.infolist():
        if info.is_dir():
            continue
        parts = info.filename.replace("\\", "/").split("/")
        if len(parts) != 2 or not _ID.match(parts[0]) or not _NAME.match(parts[1]) or parts[1] in (".", ".."):
            raise RestoreError("unsafe")
        if info.file_size > max(info.compress_size, 1) * MAX_RATIO and info.file_size > 1024 ** 2:
            raise RestoreError("unsafe")
        total += info.file_size
        if total > MAX_UNPACKED:
            raise RestoreError("too_big")
        groups.setdefault(parts[0], []).append(info)
    return groups


def restore(zip_path: Path, data_dir: Path, new_id, on_restored=None) -> list[str]:
    """Copy every meeting in the backup into data_dir. new_id() makes a fresh id when the backup's
    id is taken. on_restored(mid, meta) runs after each one. Returns the ids written."""
    try:
        z = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError):
        raise RestoreError("not_zip")
    restored = []
    with z:
        groups = _plan(z)
        for old_id, infos in groups.items():
            names = {Path(i.filename).name: i for i in infos}
            if "meta.json" not in names:
                continue
            try:
                meta = json.loads(z.read(names["meta.json"]).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if not isinstance(meta, dict) or not isinstance(meta.get("title"), str):
                continue
            audio = meta.get("audio_file")
            if not isinstance(audio, str) or audio not in names:
                continue
            mid = old_id if not (data_dir / old_id).exists() else new_id()
            tmp = data_dir / f".restore-{mid}"
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir()
            try:
                for name, info in names.items():
                    if name == "meta.json":
                        continue
                    with z.open(info) as src, open(tmp / name, "wb") as out:
                        shutil.copyfileobj(src, out)
                meta["id"] = mid
                meta.setdefault("created", datetime.now().isoformat(timespec="seconds"))
                meta["restored_from"] = old_id
                if meta.get("status") not in ("done", "error"):
                    meta.update(status="queued", progress=0)   # interrupted when backed up: run it again
                # The list only shows folders with a meta.json: give it its real name last.
                (tmp / "meta.part").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
                tmp.rename(data_dir / mid)
                (data_dir / mid / "meta.part").replace(data_dir / mid / "meta.json")
            except Exception:
                shutil.rmtree(tmp, ignore_errors=True)
                raise
            restored.append(mid)
            if on_restored:
                on_restored(mid, meta)
    if not restored:
        raise RestoreError("empty")
    return restored
