"""Watch folder (recordings saved there are queued once they stop growing) and backup/restore."""

import io
import json
import zipfile

from noterecall.system import config
from noterecall import server
from noterecall.storage import watch
from conftest import make_wav_bytes, wait_for
from test_corrections import seed


# ---------------------------------------------------------------- watch folder

def make_watcher(tmp_path, folder):
    added = []
    w = watch.Watcher(lambda: str(folder), lambda: tmp_path, lambda p: added.append(p.name) or f"id-{p.name}")
    return w, added


def test_folder_status(tmp_path):
    assert watch.folder_status("")["state"] == "off"
    assert watch.folder_status(str(tmp_path / "nope"))["state"] == "missing"
    (tmp_path / "f.txt").write_text("x")
    assert watch.folder_status(str(tmp_path / "f.txt"))["state"] == "not_folder"
    assert watch.folder_status(str(tmp_path))["state"] == "ok"


def test_a_recording_is_taken_once_it_stops_growing(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    w, added = make_watcher(tmp_path, folder)
    rec = folder / "standup.m4a"
    rec.write_bytes(b"x" * 2000)
    (folder / "notes.txt").write_bytes(b"x" * 2000)
    (folder / "tiny.mp3").write_bytes(b"x" * 10)
    assert w.scan() == []                 # first sight: wait
    rec.write_bytes(b"x" * 4000)          # still growing
    assert w.scan() == []
    assert w.scan() == ["id-standup.m4a"]  # same size for a whole scan: taken
    assert w.scan() == [] and added == ["standup.m4a"]
    # remembered across a restart
    w2, added2 = make_watcher(tmp_path, folder)
    w2.scan(); w2.scan()
    assert added2 == []


def test_choosing_a_folder_leaves_what_is_already_there(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "old.mp3").write_bytes(b"x" * 2000)
    w, added = make_watcher(tmp_path, folder)
    assert w.mark_existing() == 1
    (folder / "new.mp3").write_bytes(b"x" * 2000)
    w.scan(); w.scan()
    assert added == ["new.mp3"]



def test_a_new_folder_does_not_report_the_old_folders_last_file(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    w, added = make_watcher(tmp_path, folder)
    (folder / "sync.wav").write_bytes(b"x" * 2000)
    w.scan(); w.scan()
    assert [a["file"] for a in w.last_added] == ["sync.wav"]
    w.mark_existing()                     # what Settings calls when the folder changes
    assert w.last_added == []


def test_watch_setting_and_status_route(client, tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "old.mp3").write_bytes(b"x" * 2000)
    assert client.post("/api/config", json={"watch_folder": str(folder)}).json()["watch_folder"] == str(folder)
    st = client.get("/api/watch").json()
    assert st["state"] == "ok" and st["every"] == watch.SCAN_SECONDS
    # the file that was there before is not taken
    server.watcher.scan(); server.watcher.scan()
    assert client.get("/api/meetings").json() == []


def test_watched_recording_becomes_a_meeting(client, tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    config.save({"watch_folder": str(folder), "default_language": "ms"})
    (folder / "Weekly sync.wav").write_bytes(make_wav_bytes(seconds=0.5))
    server.watcher.scan(); server.watcher.scan()
    items = wait_for(lambda: client.get("/api/meetings").json())
    assert items[0]["title"] == "Weekly sync" and items[0]["language"] == "ms" and items[0]["source"] == "watch"


# ---------------------------------------------------------------- backup and restore

def _zip_of(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_backup_one_and_restore_as_a_copy(client, data_dir):
    mid = seed(data_dir, names={"0": "Aisyah"})
    (data_dir / mid / "audio.wav").write_bytes(make_wav_bytes())
    (data_dir / mid / "audio16k.wav").write_bytes(b"scratch")
    r = client.get(f"/api/meetings/{mid}/backup")
    assert r.status_code == 200 and "Standup.noterecall.zip" in r.headers["content-disposition"]
    names = set(zipfile.ZipFile(io.BytesIO(r.content)).namelist())
    assert names == {f"{mid}/meta.json", f"{mid}/transcript.json", f"{mid}/summary.md", f"{mid}/audio.wav"}

    # the id is taken here, so it comes back as a new meeting
    out = client.post("/api/restore", files={"file": ("b.zip", r.content, "application/zip")}).json()
    new = out["restored"][0]
    assert new != mid
    meta = client.get(f"/api/meetings/{new}").json()["meta"]
    assert meta["title"] == "Standup" and meta["speaker_names"] == {"0": "Aisyah"} and meta["restored_from"] == mid
    assert client.get(f"/api/meetings/{new}/audio").status_code == 200


def test_backup_all_restores_into_an_empty_place(client, data_dir, tmp_path):
    for m in ("a", "b"):
        seed(data_dir, mid=m)
        (data_dir / m / "audio.wav").write_bytes(make_wav_bytes())
    content = client.get("/api/backup").content
    for m in ("a", "b"):
        server.shutil.rmtree(data_dir / m)
    out = client.post("/api/restore", files={"file": ("all.zip", content, "application/zip")}).json()
    assert sorted(out["restored"]) == ["a", "b"]


def test_restore_rejects_unsafe_and_empty_files(client):
    meta = json.dumps({"title": "x", "audio_file": "audio.wav", "status": "done"})
    bad = [
        (b"not a zip", "not_zip"),
        (_zip_of({"../evil/meta.json": meta}), "unsafe"),
        (_zip_of({"m1/sub/meta.json": meta}), "unsafe"),
        (_zip_of({"m1/readme.txt": "hi"}), "empty"),
        (_zip_of({"m1/meta.json": meta}), "empty"),       # its audio is missing
    ]
    for data, code in bad:
        r = client.post("/api/restore", files={"file": ("x.zip", data, "application/zip")})
        assert r.status_code == 400 and r.json()["detail"] == code, code


def test_an_unfinished_meeting_is_queued_again(client, data_dir, fake_pipeline):
    meta = json.dumps({"id": "m9", "title": "Half done", "audio_file": "audio.wav", "status": "transcribing",
                       "created": "2026-01-01T10:00:00", "speaker_names": {}})
    data = _zip_of({"m9/meta.json": meta, "m9/audio.wav": make_wav_bytes()})
    client.post("/api/restore", files={"file": ("x.zip", data, "application/zip")})
    wait_for(lambda: client.get("/api/meetings/m9").json()["meta"]["status"] == "done")
