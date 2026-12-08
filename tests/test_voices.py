"""Recognising speakers across meetings: voiceprints, the named-voice library, and matching."""

import math

import numpy as np
import pytest

from noterecall.system import config
from noterecall.pipeline import pipeline
from noterecall.storage import voices
from conftest import CANNED_SEGMENTS, wait_for


def unit(*xs):
    return voices.normalize(list(xs))


AMINAH = unit(1, 0, 0, 0)
RAVI = unit(0, 1, 0, 0)


def near(v, noise=0.15, axis=2):
    w = list(v)
    w[axis] += noise
    return voices.normalize(w)


def test_vector_helpers():
    assert math.isclose(voices.cosine(AMINAH, AMINAH), 1.0)
    assert math.isclose(voices.cosine(AMINAH, RAVI), 0.0, abs_tol=1e-9)
    assert voices.cosine([], AMINAH) == -1.0
    assert voices.mean([[1, 0], [0, 1]], [3, 1]) == [0.75, 0.25]


def test_pick_lines_prefers_long_lines_and_caps_time():
    segs = [{"start": i * 10.0, "end": i * 10.0 + d, "speaker": 0} for i, d in enumerate([0.5, 8, 3, 9])]
    segs.append({"start": 100, "end": 105, "speaker": -1})
    picked = voices.pick_lines(segs)
    assert list(picked) == [0]
    assert [round(e - s) for s, e in picked[0]] == [9, 8, 3]   # the 0.5 s line is too short


def test_speaker_voiceprints_average_per_speaker():
    class FakeExtractor:
        """Says 'Aminah' for clips whose first sample is positive, 'Ravi' otherwise."""
        def create_stream(self):
            return type("S", (), {"accept_waveform": lambda s, r, x: setattr(s, "x", x), "input_finished": lambda s: None})()

        def compute(self, stream):
            return AMINAH if stream.x[0] > 0 else RAVI

    audio = np.concatenate([np.full(16000 * 3, 0.1, np.float32), np.full(16000 * 3, -0.1, np.float32)])
    segs = [{"start": 0, "end": 3, "speaker": 7}, {"start": 3, "end": 6, "speaker": 4}]
    prints = voices.speaker_voiceprints(audio, segs, FakeExtractor())
    assert prints == {"7": [round(x, 6) for x in AMINAH], "4": [round(x, 6) for x in RAVI]}
    assert voices.remap(prints, {7: 0, 4: 1}) == {"0": prints["7"], "1": prints["4"]}


def test_library_learns_averages_and_forgets(tmp_path):
    voices.learn(tmp_path, "Aminah", AMINAH, source="m1:0")
    voices.learn(tmp_path, "aminah", near(AMINAH), source="m2:0")
    voices.learn(tmp_path, "Aminah", near(AMINAH), source="m2:0")    # same speaker again: counted once
    voices.learn(tmp_path, "Ravi", RAVI)
    lib = voices.load_library(tmp_path)
    assert [(p["name"], p["count"]) for p in lib] == [("Aminah", 2), ("Ravi", 1)]
    assert voices.forget(tmp_path, "ravi") == 1
    assert voices.forget(tmp_path) == 1
    assert voices.load_library(tmp_path) == [] and not (tmp_path / voices.LIBRARY_NAME).exists()


def test_match_needs_a_clear_winner_and_gives_each_name_once():
    lib = [{"name": "Aminah", "embedding": AMINAH}, {"name": "Ravi", "embedding": RAVI}]
    got = voices.match({"0": near(AMINAH), "1": near(RAVI), "2": unit(0, 0, 1, 0)}, lib)
    assert {k: v["name"] for k, v in got.items()} == {"0": "Aminah", "1": "Ravi"}
    # two speakers sound like Aminah: only the closer one gets the name
    got = voices.match({"0": near(AMINAH, 0.4), "1": near(AMINAH, 0.1)}, lib)
    assert list(got) == ["1"]
    # halfway between two voices: no name
    assert voices.match({"0": unit(1, 1, 0, 0)}, lib) == {}
    # named by the user already: left alone
    assert voices.match({"0": AMINAH}, lib, skip={"0"}) == {}


@pytest.fixture
def with_prints(fake_pipeline, monkeypatch):
    """The fake pipeline also returns voiceprints: speaker 0 sounds like the first voice given."""
    run = fake_pipeline.run_job
    prints = {"value": {}}

    def run_job(*a, **k):
        out = run(*a, **k)
        out["voiceprints"] = prints["value"]
        return out
    monkeypatch.setattr(pipeline, "run_job", run_job)
    return prints


def test_name_once_recognised_next_time(client, upload, with_prints, data_dir):
    config.save({"remember_voices": True})
    with_prints["value"] = {"0": AMINAH, "1": RAVI}
    first = upload()
    wait_for(lambda: client.get(f"/api/meetings/{first}").json()["meta"]["status"] == "done")
    assert voices.load_meeting(data_dir / first) == {"0": AMINAH, "1": RAVI}
    client.patch(f"/api/meetings/{first}", json={"speaker_names": {"0": "Aminah"}})
    assert [p["name"] for p in client.get("/api/voices").json()] == ["Aminah"]

    with_prints["value"] = {"0": RAVI, "1": near(AMINAH)}       # she speaks second this time
    second = upload()
    wait_for(lambda: client.get(f"/api/meetings/{second}").json()["meta"]["status"] == "done")
    meta = client.get(f"/api/meetings/{second}").json()["meta"]
    assert meta["speaker_names"] == {"1": "Aminah"}
    assert meta["voice_matches"]["1"]["name"] == "Aminah"
    # confirming (or changing) the name clears the "recognised" note
    meta = client.patch(f"/api/meetings/{second}", json={"speaker_names": {"1": "Aminah"}}).json()
    assert "voice_matches" not in meta

    assert client.delete("/api/voices/Aminah").json() == {"forgotten": 1}
    assert client.get("/api/voices").json() == []


def test_nothing_is_learned_or_matched_when_off(client, upload, with_prints, data_dir):
    with_prints["value"] = {"0": AMINAH}
    mid = upload()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    client.patch(f"/api/meetings/{mid}", json={"speaker_names": {"0": "Aminah"}})
    assert client.get("/api/voices").json() == []


def test_setting_round_trips(client):
    assert client.post("/api/config", json={"remember_voices": True}).json()["remember_voices"] is True


def test_voiceprints_are_skipped_when_off_and_never_raise(monkeypatch, data_dir):
    assert pipeline.voiceprints(np.zeros(16000, np.float32), CANNED_SEGMENTS) == {}
    config.save({"remember_voices": True})
    monkeypatch.setattr(voices, "make_extractor", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model")))
    assert pipeline.voiceprints(np.zeros(16000, np.float32), CANNED_SEGMENTS) == {}
