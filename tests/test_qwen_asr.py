"""Qwen3-ASR as a second local engine (qwen_asr.py). Every model, download and install here is
a fake: nothing is downloaded and no graphics card is needed."""

import numpy as np
import pytest

from noterecall.system import config
from noterecall.system import installer
from noterecall.pipeline import pipeline
from noterecall.pipeline import qwen_asr
from noterecall import server

SR = qwen_asr.SR


def tone(seconds, amp=0.3):
    t = np.arange(int(seconds * SR)) / SR
    return (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def silence(seconds):
    return np.zeros(int(seconds * SR), dtype=np.float32)


@pytest.fixture
def cfg_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")
    return tmp_path


@pytest.fixture
def fake_model(monkeypatch, cfg_file):
    """qwen_asr.load() hands back a fake that records what it was asked."""
    calls = []

    def run(audios, languages, prompt):
        calls.append({"n": len(audios), "secs": [len(a) / SR for a in audios],
                      "languages": list(languages), "prompt": prompt})
        return [("Selamat pagi semua. Kita mula sekarang.", lang or "Malay") for lang in languages]

    model = {"key": ("Qwen/Qwen3-ASR-1.7B", "cpu"), "device": "cpu", "run": run}
    monkeypatch.setattr(qwen_asr, "load", lambda: model)
    return calls


# ---------------------------------------------------------------- languages

def test_language_codes_and_names():
    assert qwen_asr.language_name("ms") == "Malay" and qwen_asr.language_name("en") == "English"
    assert qwen_asr.language_name("") is None and qwen_asr.language_name(None) is None
    assert qwen_asr.language_code("Malay") == "ms" and qwen_asr.language_code("English") == "en"
    assert qwen_asr.language_code("None") is None and qwen_asr.language_code(None) is None
    assert qwen_asr.language_code("French") == "french"


def test_checkpoints_are_the_transformers_ones():
    assert qwen_asr.hf_repo("Qwen/Qwen3-ASR-1.7B") == "Qwen/Qwen3-ASR-1.7B-hf"
    assert qwen_asr.hf_repo("Qwen/Qwen3-ASR-0.6B") == "Qwen/Qwen3-ASR-0.6B-hf"
    assert qwen_asr.hf_repo("something else") == "Qwen/Qwen3-ASR-1.7B-hf"


# ---------------------------------------------------------------- chunking

def test_chunks_stay_short_and_join_close_speech():
    chunks = qwen_asr.plan_chunks([(0.0, 4.0), (4.5, 8.0), (12.0, 15.0), (17.0, 62.0)])
    assert [(round(s, 1), round(e, 1)) for s, e, _ in chunks] == [(0.0, 8.0), (12.0, 15.0), (17.0, 32.0), (32.0, 47.0), (47.0, 62.0)]
    assert all(e - s <= qwen_asr.MAX_CHUNK for s, e, _ in chunks)
    assert chunks[0][2] == [(0.0, 4.0), (4.5, 8.0)]


def test_loudness_gate_finds_speech_without_vad():
    audio = np.concatenate([silence(1), tone(2), silence(2), tone(1)])
    regions = qwen_asr.energy_regions(audio)
    assert len(regions) == 2
    assert abs(regions[0][0] - 1.0) < 0.1 and abs(regions[0][1] - 3.0) < 0.1
    assert abs(regions[1][0] - 5.0) < 0.1


def test_sentences_are_laid_over_the_speech():
    segs = qwen_asr.lay_out("Satu dua. Tiga empat lima enam!", [(10.0, 12.0), (13.0, 15.0)])
    assert [s["text"] for s in segs] == ["Satu dua.", "Tiga empat lima enam!"]
    assert segs[0]["start"] == 10.0 and segs[-1]["end"] == 15.0
    assert segs[0]["end"] == segs[1]["start"]
    assert all(s["speaker"] == -1 for s in segs)
    assert qwen_asr.lay_out("", [(0, 1)]) == []


# ---------------------------------------------------------------- transcription

def test_transcribe_returns_the_pipeline_shape(fake_model, monkeypatch):
    monkeypatch.setattr(qwen_asr, "speech_regions", lambda a: [(1.0, 5.0), (30.0, 34.0)])
    config.save({"vocabulary": "JKR\nEncik Hafizul"})
    lines, progress = [], []
    segs, lang, duration = qwen_asr.transcribe(silence(40), "ms", progress.append, lines.append)
    assert duration == 40.0 and lang == "ms"
    assert [set(s) for s in segs] == [{"start", "end", "text", "speaker"}] * 4
    assert segs[0]["start"] == 1.0 and segs[2]["start"] == 30.0
    assert lines == segs and progress[-1] == pytest.approx(34 / 40)
    call = fake_model[0]
    assert call["languages"] == ["ms"]                    # the processor takes the code itself
    assert call["prompt"] == "JKR, Encik Hafizul"         # your vocabulary as context
    assert call["secs"][0] == pytest.approx(4.0 + 2 * qwen_asr.PAD)


def test_auto_language_is_the_one_most_spoken(fake_model, monkeypatch):
    monkeypatch.setattr(qwen_asr, "speech_regions", lambda a: [(0.0, 2.0)])
    segs, lang, _ = qwen_asr.transcribe(silence(3), None)
    assert lang == "ms" and fake_model[0]["languages"] == [None]
    _, lang, _ = qwen_asr.transcribe(silence(3), "")
    assert lang == "ms"


def test_batches_on_the_graphics_card(fake_model, monkeypatch):
    monkeypatch.setattr(qwen_asr, "speech_regions", lambda a: [(i * 3.0, i * 3.0 + 1.0) for i in range(6)])
    monkeypatch.setattr(qwen_asr, "load", lambda: {"device": "cuda", "run": _recording_run(fake_model)})
    qwen_asr.transcribe(silence(20), "en")
    assert [c["n"] for c in fake_model] == [4, 2]


def _recording_run(calls):
    def run(audios, languages, prompt):
        calls.append({"n": len(audios)})
        return [("Hello.", "English")] * len(audios)
    return run


def test_silence_gives_no_lines(fake_model, monkeypatch):
    monkeypatch.setattr(qwen_asr, "speech_regions", lambda a: [])
    assert qwen_asr.transcribe(silence(5), None) == ([], None, 5.0)


# ---------------------------------------------------------------- routing

def test_engine_picks_the_transcriber(cfg_file):
    assert pipeline.transcriber({"engine": "qwen3"}) is qwen_asr.transcribe
    assert pipeline.transcriber({"engine": "local"}) is pipeline.transcribe
    assert pipeline.transcriber({"engine": "gemini"}) is pipeline.transcribe     # the live draft
    assert config.load()["engine"] == "local"                                      # Whisper stays the default
    assert config.load()["qwen_asr_model"] == "Qwen/Qwen3-ASR-1.7B"


def test_full_job_with_qwen3(cfg_file, tmp_path, monkeypatch):
    config.save({"engine": "qwen3"})
    used = {}

    def fake_qwen(audio, language, progress_cb=None, line_cb=None):
        used["language"] = language
        if line_cb:
            line_cb({"start": 0.0, "end": 1.0, "text": "Hai.", "speaker": -1})
        return [{"start": 0.0, "end": 1.0, "text": "Hai.", "speaker": -1}], "ms", 2.0

    monkeypatch.setattr(qwen_asr, "transcribe", fake_qwen)
    monkeypatch.setattr(pipeline, "transcribe", lambda *a, **k: pytest.fail("Whisper must not run"))
    monkeypatch.setattr(pipeline, "convert_to_wav", lambda src, dst: dst.write_bytes(b""))
    monkeypatch.setattr(pipeline, "load_wav", lambda p: silence(2))
    monkeypatch.setattr(pipeline, "diarize_labeled", lambda a, n, cb=None: ([(0.0, 1.0, 0)], "standard"))
    stages = []
    result = pipeline.run_job(tmp_path / "a.wav", tmp_path, "ms", None, lambda st, p: stages.append(st))
    assert used["language"] == "ms"
    assert result["segments"][0]["text"] == "Hai." and result["segments"][0]["speaker"] == 0
    assert result["language"] == "ms" and result["num_speakers"] == 1


def test_live_draft_uses_the_chosen_engine(cfg_file, monkeypatch):
    config.save({"engine": "qwen3"})
    monkeypatch.setattr(qwen_asr, "transcribe", lambda a, l, *r: ([{"start": 0, "end": 1, "text": "q"}], "ms", 1.0))
    monkeypatch.setattr(pipeline, "transcribe", lambda a, l, *r: ([{"start": 0, "end": 1, "text": "w"}], "en", 1.0))
    assert pipeline.transcribe_live(silence(1), None)[0][0]["text"] == "q"
    config.save({"engine": "local"})
    assert pipeline.transcribe_live(silence(1), None)[0][0]["text"] == "w"


# ---------------------------------------------------------------- the graphics card

def test_unload_frees_only_what_was_asked(monkeypatch):
    monkeypatch.setattr(qwen_asr, "_loaded", {"key": ("m", "cpu"), "device": "cpu", "run": None})
    assert qwen_asr.unload(gpu_only=True) is False and qwen_asr._loaded is not None
    assert qwen_asr.unload() is True and qwen_asr._loaded is None
    assert qwen_asr.unload() is False


def test_qwen_leaves_the_card_before_nemotron(monkeypatch):
    monkeypatch.setattr(qwen_asr, "_loaded", {"key": ("m", "cuda"), "device": "cuda", "run": None})
    pipeline._release_whisper_gpu()          # what diarize_labeled calls before Nemotron
    assert qwen_asr._loaded is None


def test_loading_on_the_card_moves_the_others_off(cfg_file, monkeypatch):
    from noterecall.pipeline import nemo_diar
    freed = []
    monkeypatch.setattr(qwen_asr, "_loaded", None)
    monkeypatch.setattr(qwen_asr, "_pick_device", lambda setting: "cuda")
    monkeypatch.setattr(qwen_asr, "native_available", lambda: True)
    monkeypatch.setattr(qwen_asr, "_load_native", lambda model, device: (lambda *a: []))
    monkeypatch.setattr(nemo_diar, "unload", lambda gpu_only=False: freed.append("nemo"))
    monkeypatch.setattr(pipeline, "_release_whisper_gpu", lambda: freed.append("whisper"))
    m = qwen_asr.load()
    assert m["device"] == "cuda" and freed == ["nemo", "whisper"]
    assert qwen_asr.load() is m                   # kept, not loaded twice
    config.save({"qwen_asr_model": "Qwen/Qwen3-ASR-0.6B"})
    assert qwen_asr.load() is not m               # another size: loaded again
    qwen_asr.unload()


def test_cpu_setting_is_respected():
    assert qwen_asr._pick_device("cpu") == "cpu"


def test_not_installed_says_how_to_fix(cfg_file, monkeypatch):
    monkeypatch.setattr(qwen_asr, "_loaded", None)
    monkeypatch.setattr(qwen_asr, "native_available", lambda: False)
    monkeypatch.setattr(qwen_asr, "package_available", lambda: False)
    with pytest.raises(RuntimeError, match="not installed"):
        qwen_asr.load()


# ---------------------------------------------------------------- setup

def test_installer_knows_the_qwen_steps():
    assert installer.ORDER.index("qwen_asr_pkg") < installer.ORDER.index("qwen_asr_model")
    assert installer.DEPENDS["qwen_asr_model"] == ("qwen_asr_pkg",)
    steps = installer.default_steps()
    assert steps["qwen_asr_pkg"] is installer.step_qwen_asr_pkg
    assert steps["qwen_asr_model"] is installer.step_qwen_asr_model


def test_which_checks_each_engine_needs():
    assert installer.needed("qwen3", "qwen3") and not installer.needed("qwen3", "local")
    assert installer.needed("speakers", "qwen3") and installer.needed("speakers", "local")
    assert not installer.needed("speakers", "gemini")
    assert not installer.needed("local", "qwen3")     # Whisper is not needed for Qwen3-ASR


def test_install_step_uses_transformers_not_the_pinned_package(monkeypatch):
    import importlib.util
    ran = []
    monkeypatch.setattr(installer, "_pip_install", lambda args, report: ran.append(args))
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: object() if name == "torch" else real(name, *a))
    installer.step_qwen_asr_pkg(lambda *a: None)
    assert ran == [["--upgrade", "transformers>=5.13.0"]]
    assert not any("qwen-asr" in " ".join(a) for a in ran)


def test_model_step_downloads_the_chosen_checkpoint(cfg_file, monkeypatch):
    import huggingface_hub
    got = []
    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda repo, **k: got.append(repo))
    config.save({"qwen_asr_model": "Qwen/Qwen3-ASR-0.6B"})
    installer.step_qwen_asr_model(lambda *a: None)
    assert got == ["Qwen/Qwen3-ASR-0.6B-hf"]


def test_missing_qwen_is_installed_only_for_that_engine():
    def evaluate(engine):
        def f():
            return {"engine": engine, "checks": [
                {"id": "qwen_asr_pkg", "ok": False, "req": "qwen3"},
                {"id": "qwen_asr_model", "ok": False, "req": "qwen3"},
                {"id": "seg_model", "ok": False, "req": "speakers"},
                {"id": "whisper_model", "ok": False, "req": "local"}]}
        return f
    steps = {c: (lambda report: None) for c in installer.STEP_IDS}
    assert installer.Installer(steps, evaluate("qwen3")).missing_unattended() == ["seg_model", "qwen_asr_pkg", "qwen_asr_model"]
    assert installer.Installer(steps, evaluate("local")).missing_unattended() == ["whisper_model", "seg_model"]


def test_model_present_needs_the_weights(tmp_path, monkeypatch):
    monkeypatch.setattr(qwen_asr, "model_cache_dir", lambda model: tmp_path / "cache")
    assert not qwen_asr.model_present("Qwen/Qwen3-ASR-1.7B")
    snap = tmp_path / "cache" / "snapshots" / "abc"
    snap.mkdir(parents=True)
    (snap / "config.json").write_text("{}")
    assert not qwen_asr.model_present("Qwen/Qwen3-ASR-1.7B")     # a started download is not enough
    (snap / "model.safetensors").write_bytes(b"x")
    assert qwen_asr.model_present("Qwen/Qwen3-ASR-1.7B")


def test_settings_and_checks_through_the_server(client, monkeypatch):
    r = client.post("/api/config", json={"engine": "qwen3", "qwen_asr_model": "Qwen/Qwen3-ASR-0.6B"}).json()
    assert r["engine"] == "qwen3" and r["qwen_asr_model"] == "Qwen/Qwen3-ASR-0.6B"
    r = client.post("/api/config", json={"engine": "whisperx", "qwen_asr_model": "Qwen/Other"}).json()
    assert r["engine"] == "qwen3" and r["qwen_asr_model"] == "Qwen/Qwen3-ASR-0.6B"
    monkeypatch.setattr(qwen_asr, "model_present", lambda m: False)
    checks = {c["id"]: c for c in server._evaluate(config.load())["checks"]}
    assert checks["qwen_asr_model"]["req"] == "qwen3" and checks["qwen_asr_model"]["auto"]
    assert checks["qwen_asr_pkg"]["req"] == "qwen3"
    assert checks["seg_model"]["req"] == "speakers" and checks["sherpa_onnx"]["req"] == "speakers"
    assert "Qwen3-ASR-0.6B-hf" in checks["qwen_asr_model"]["fix"]["windows"][0]["cmd"]
