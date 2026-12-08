"""Direct interface tests for MeetingStore (no HTTP server or global DATA_DIR)."""

import io
import pytest

from noterecall.system import config
from noterecall.storage import meeting_store
from noterecall.storage.meeting_store import MeetingBusyError, MeetingNotFoundError, MeetingStore


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")
    d = tmp_path / "meetings"
    d.mkdir()
    return MeetingStore(d)


def test_create_list_patch_and_delete_meeting(isolated_store):
    mid = isolated_store.create_from_file(io.BytesIO(b"RIFF"), "standup.wav", title="Weekly Sync", language="ms")
    listed = isolated_store.list_meetings()
    assert len(listed) == 1
    assert listed[0]["id"] == mid
    assert listed[0]["title"] == "Weekly Sync"

    meta = isolated_store.patch_meeting(mid, {
        "title": "Q4 Weekly Sync",
        "tags": ["  Planning ", "planning", "Sprint 1"],
        "speaker_names": {"0": "Amina"},
    })
    assert meta["title"] == "Q4 Weekly Sync"
    assert meta["tags"] == ["Planning", "Sprint 1"]
    assert meta["speaker_names"] == {"0": "Amina"}
    assert isolated_store.list_tags() == [{"tag": "Planning", "count": 1}, {"tag": "Sprint 1", "count": 1}]
    assert isolated_store.known_speaker_names() == ["Amina"]

    isolated_store.delete(mid)
    with pytest.raises(MeetingNotFoundError):
        isolated_store.read_meta(mid)


def test_merge_user_fields_preserves_edits_made_during_processing(isolated_store):
    mid = isolated_store.create_from_file(io.BytesIO(b"RIFF"), "a.wav", title="Original")
    stale = isolated_store.read_meta(mid)
    isolated_store.patch_meeting(mid, {"title": "Renamed", "tags": ["Ops"]})

    with isolated_store.lock(mid):
        isolated_store.merge_user_fields(mid, stale)
    assert stale["title"] == "Renamed"
    assert stale["tags"] == ["Ops"]


def test_apply_correction_rejects_busy_meeting(isolated_store):
    mid = isolated_store.create_from_file(io.BytesIO(b"RIFF"), "a.wav", title="Busy")
    meta = isolated_store.read_meta(mid)
    meta["status"] = "done"
    isolated_store.write_meta(mid, meta)
    isolated_store.write_transcript(mid, [{"start": 0.0, "end": 1.0, "speaker": 0, "text": "hello"}])

    with pytest.raises(MeetingBusyError):
        isolated_store.apply_correction(mid, lambda segs, m: ([], None), is_busy=lambda _: True)
