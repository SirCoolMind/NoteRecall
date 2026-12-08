"""Tests for Candidate 4 seams: one-way pipeline -> engines dependency and GPU slot."""

from pathlib import Path
import numpy as np

from noterecall.system import config
from noterecall.pipeline import pipeline


def test_engines_has_no_circular_import_on_pipeline():
    src = Path("noterecall/pipeline/engines.py").read_text(encoding="utf-8")
    assert "import pipeline" not in src


def test_diarize_with_meta_returns_structured_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")
    config.save({"diarizer": "nemotron"})
    monkeypatch.setattr(pipeline, "diarize", lambda a, n, cb=None: [(0.0, 1.0, 0)])

    turns, label, fb = pipeline.diarize_with_meta(np.zeros(1600, dtype=np.float32), 9)
    assert turns == [(0.0, 1.0, 0)]
    assert label == "standard (over 8 speakers)"
    assert fb["code"] == "over_8"


def test_release_gpu_evicts_other_engines(monkeypatch):
    calls = []
    from noterecall.pipeline import nemo_diar
    from noterecall.pipeline import qwen_asr
    monkeypatch.setattr(nemo_diar, "unload", lambda gpu_only=False: calls.append(("nemo", gpu_only)))
    monkeypatch.setattr(qwen_asr, "unload", lambda gpu_only=False: calls.append(("qwen", gpu_only)))
    monkeypatch.setattr(pipeline, "_whisper_model", object())
    monkeypatch.setattr(pipeline, "_whisper_device", "cuda (large-v3)")
    monkeypatch.setattr(pipeline, "unload_whisper", lambda: calls.append(("whisper", True)))

    pipeline.release_gpu(except_engine="nemotron")
    assert ("whisper", True) in calls
    assert ("qwen", True) in calls
    assert ("nemo", True) not in calls
