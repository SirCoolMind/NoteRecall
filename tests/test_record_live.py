"""Record while transcribing (live.py), and the comparison with the full transcript (compare.py)."""

import json
import wave

import numpy as np

from noterecall.pipeline import compare
from noterecall.pipeline import live
from noterecall import server
from conftest import wait_for

SR = live.SR


def tone(seconds, amp=0.3):
    t = np.arange(int(seconds * SR)) / SR
    return (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def silence(seconds):
    return np.zeros(int(seconds * SR), dtype=np.float32)


def pcm(audio):
    return (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()


# ---------------------------------------------------------------- where a chunk is cut

def test_cut_waits_for_enough_audio_then_cuts_at_the_pause():
    assert live.choose_cut(tone(4)) is None
    speech = np.concatenate([tone(5), silence(0.6), tone(1.5)])
    cut = live.choose_cut(speech)
    assert 5.0 * SR <= cut <= 5.6 * SR          # inside the pause


def test_cut_waits_when_there_is_no_pause_yet_but_not_forever():
    assert live.choose_cut(tone(10)) is None
    cut = live.choose_cut(tone(26))
    assert cut is not None and cut <= live.MAX_CHUNK * SR


def test_cut_takes_everything_when_the_recording_stopped():
    assert live.choose_cut(tone(2), final=True) == 2 * SR
    assert live.choose_cut(silence(0), final=True) == 0


# ---------------------------------------------------------------- a session

def make_session(tmp_path, chunks, ended, language=None):
    def transcribe(audio, lang):
        chunks.append((len(audio), lang))
        return [{"start": 0.0, "end": len(audio) / SR, "text": f"chunk {len(chunks)}"}], "ms"
    return live.Session("m", tmp_path, language, transcribe, ended.append)


def test_session_drafts_as_audio_arrives_and_keeps_the_recording(tmp_path):
    chunks, ended = [], []
    s = make_session(tmp_path, chunks, ended)
    audio = np.concatenate([tone(5), silence(0.8), tone(3)])
    step = SR // 2
    for i in range(0, len(audio), step):
        s.add(i, pcm(audio[i:i + step]))
    wait_for(lambda: s.view()["total"] >= 1)
    s.finish()
    s.join(10)
    assert ended == [s] and s.state == "done"
    view = s.view()
    assert [x["text"] for x in view["lines"]] == ["chunk 1", "chunk 2"]
    assert view["lines"][1]["start"] > 5.0                 # times are from the start of the recording
    assert chunks[1][1] == "ms"                            # the first chunk's language is kept
    with wave.open(str(tmp_path / live.WAV_FILE)) as w:
        assert w.getframerate() == SR and w.getnframes() == len(audio)
    assert not (tmp_path / live.PCM_FILE).exists()
    draft = live.read_draft(tmp_path)
    assert draft["complete"] is True and len(draft["lines"]) == 2


def test_a_retried_chunk_is_not_added_twice_and_a_gap_is_silence(tmp_path):
    s = make_session(tmp_path, [], [])
    a = pcm(tone(1))
    assert s.add(0, a) == SR
    assert s.add(0, a) == SR                    # the same request again
    assert s.add(2 * SR, a) == 3 * SR           # a lost second is filled in
    s.finish()
    s.join(10)
    with wave.open(str(tmp_path / live.WAV_FILE)) as w:
        assert w.getnframes() == 3 * SR


def test_a_failing_model_keeps_recording(tmp_path):
    ended = []

    def broken(audio, lang):
        raise RuntimeError("no model")
    s = live.Session("m", tmp_path, None, broken, ended.append)
    s.add(0, pcm(np.concatenate([tone(5), silence(1), tone(2)])))
    s.finish()
    s.join(10)
    assert s.state == "done" and s.error == "no model"
    assert (tmp_path / live.WAV_FILE).exists()


def test_recover_after_a_restart(tmp_path):
    (tmp_path / live.PCM_FILE).write_bytes(pcm(tone(2)))
    (tmp_path / live.DRAFT_FILE).write_text(json.dumps({"lines": [{"start": 0, "end": 1, "text": "hi"}]}))
    assert live.recover(tmp_path) is True
    assert (tmp_path / live.WAV_FILE).exists() and not (tmp_path / live.PCM_FILE).exists()
    assert live.read_draft(tmp_path)["complete"] is False


# ---------------------------------------------------------------- comparing

def test_compare_marks_the_words_that_changed():
    draft = [{"start": 0, "end": 4, "text": "Selamat pagi semua kita mula"},
             {"start": 4, "end": 8, "text": "bajet projek sudah diluluskan."}]
    final = [{"start": 0, "end": 4, "text": "Selamat pagi semua, kita mula.", "speaker": 0},
             {"start": 4, "end": 8, "text": "Bajet untuk projek ini sudah diluluskan.", "speaker": 1}]
    out = compare.compare(draft, final)
    r0, r1 = out["rows"]
    assert not r0["differs"]                                      # punctuation and case do not count
    assert [t["w"] for t in r1["final"] if t["d"]] == ["untuk", "ini"]
    assert not any(t["d"] for t in r1["live"])
    st = out["stats"]
    assert st["live_words"] == 9 and st["final_words"] == 11 and st["same"] == 9 and st["changed"] == 2
    assert st["agreement"] == round(100 * 18 / 20) and st["rows_differ"] == 1


def test_compare_puts_draft_words_on_the_line_they_match():
    draft = [{"start": 0, "end": 10, "text": "one two three four"}]   # one long draft line
    final = [{"start": 0, "end": 5, "text": "one two"}, {"start": 5, "end": 10, "text": "three for"}]
    rows = compare.compare(draft, final)["rows"]
    assert [t["w"] for t in rows[0]["live"]] == ["one", "two"]
    assert [(t["w"], t["d"]) for t in rows[1]["live"]] == [("three", False), ("four", True)]
    assert [(t["w"], t["d"]) for t in rows[1]["final"]] == [("three", False), ("for", True)]


def test_compare_with_one_side_empty():
    out = compare.compare([], [{"start": 0, "end": 1, "text": "hello there"}])
    assert out["stats"]["agreement"] == 0 and out["rows"][0]["differs"]
    out = compare.compare([{"start": 0, "end": 1, "text": "hello"}], [])
    assert out["rows"][0]["live"][0]["w"] == "hello" and out["stats"]["final_words"] == 0
    assert compare.compare([], [])["stats"]["agreement"] == 100


# ---------------------------------------------------------------- through the server

def record(client, audio, **body):
    mid = client.post("/api/live", json=body).json()["id"]
    step = SR
    for i in range(0, len(audio), step):
        r = client.post(f"/api/live/{mid}/audio?offset={i}", content=pcm(audio[i:i + step]))
        assert r.status_code == 200
    return mid


def test_record_finish_then_full_transcript_and_compare(client, data_dir, fake_pipeline):
    mid = record(client, np.concatenate([tone(5), silence(0.8), tone(2)]), language="ms", title="Standup")
    meta = client.get(f"/api/meetings/{mid}").json()["meta"]
    assert meta["status"] == "recording" and meta["live"] is True and meta["title"] == "Standup"
    wait_for(lambda: client.get(f"/api/live/{mid}").json()["total"] >= 1)
    # the meeting's waiting page shows the draft too
    assert client.get(f"/api/meetings/{mid}/live").json()["lines"][0]["text"] == "Draft chunk 1."
    assert client.post(f"/api/live/{mid}/finish").json() == {"ok": True}
    done = wait_for(lambda: (m := client.get(f"/api/meetings/{mid}").json()["meta"])["status"] == "done" and m)
    assert done["audio_file"] in ("audio.ogg", "audio.wav")
    assert (data_dir / mid / done["audio_file"]).exists()
    view = client.get(f"/api/live/{mid}").json()
    assert view["state"] == "done" and [x["text"] for x in view["lines"]] == ["Draft chunk 1.", "Draft chunk 2."]
    out = client.get(f"/api/meetings/{mid}/compare").json()
    assert out["complete"] is True and out["rows"] and "agreement" in out["stats"]


def test_discarding_removes_the_recording(client, data_dir):
    mid = record(client, tone(2))
    client.post(f"/api/live/{mid}/cancel")
    wait_for(lambda: not (data_dir / mid).exists())
    assert client.post(f"/api/live/{mid}/audio?offset=0", content=b"\0\0").status_code == 404


def test_deleting_a_recording_in_progress(client, data_dir):
    mid = record(client, tone(1))
    assert client.delete(f"/api/meetings/{mid}").json() == {"ok": True}
    wait_for(lambda: not (data_dir / mid).exists())


def test_no_compare_without_a_draft(client, upload):
    mid = upload()
    assert client.get(f"/api/meetings/{mid}/compare").status_code == 404


def test_restart_mid_recording_queues_what_arrived(data_dir, fake_pipeline, monkeypatch):
    d = data_dir / "20261208-100000-abcdef"
    d.mkdir()
    (d / "meta.json").write_text(json.dumps({"id": d.name, "title": "R", "status": "recording",
                                             "audio_file": "audio.wav", "live": True}))
    (d / live.PCM_FILE).write_bytes(pcm(tone(2)))
    queued = []
    monkeypatch.setattr(server.jobs, "put", queued.append)
    server.requeue_unfinished()
    assert queued == [("full", d.name, None)]
    assert json.loads((d / "meta.json").read_text())["status"] == "queued"
    assert (d / "audio.wav").exists()
