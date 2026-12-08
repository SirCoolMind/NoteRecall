"""Audio -> transcript pipeline: ffmpeg convert, faster-whisper transcribe,
sherpa-onnx speaker diarization, merge."""

import os
import shutil
import subprocess
import sys
import threading
import wave
from pathlib import Path

import numpy as np

from noterecall import ROOT_DIR
from noterecall.pipeline import ffmpeg_tools
from noterecall.pipeline import timing

BASE_DIR = ROOT_DIR
MODELS_DIR = BASE_DIR / "models"
FFMPEG = ffmpeg_tools.ffmpeg_exe()

SEG_MODEL = MODELS_DIR / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
EMB_MODEL = MODELS_DIR / "nemo_en_titanet_large.onnx"

# Thread cap for CPU work (diarization here, Whisper in get_whisper).
# Do NOT raise this. Measured on 95s of audio, large-v3 int8, 20-thread CPU:
#   8 threads -> 38.5s (2.5x realtime)   <- best
#  16 threads -> 134.1s (0.7x realtime)  <- 3.5x SLOWER
#  20 threads -> 187.7s (0.5x realtime)  <- 5x slower
# More threads oversubscribe the P/E-core mix and thrash; it also keeps the
# machine usable while a job runs.
CPU_THREADS = min(8, os.cpu_count() or 8)
DIAR_THREADS = CPU_THREADS
# cosine-distance threshold for auto speaker clustering. Tuned on real meeting
# audio: lower values over-split one voice into many "speakers". If the auto
# count still looks too high, prefer setting the speaker count explicitly.
DIAR_THRESHOLD = 1.0

_whisper_model = None
_whisper_device = None
_whisper_key = None  # (model_name, device) the cache was loaded with
_whisper_lock = threading.RLock()  # the live draft (live.py) and the queue can ask at once


# pip-installed CUDA libraries, in load order (a library's deps come first).
# ctranslate2 (Whisper) needs cublas + cudnn; sherpa-onnx's CUDA build
# (diarization) also needs the runtime, cufft (+ nvjitlink) and curand.
_CUDA_LIBS = ("cuda_runtime", "cublas", "cudnn", "nvjitlink", "cufft", "curand")


def _preload_sherpa_ort():
    """Windows: load sherpa-onnx's own onnxruntime_providers_shared.dll first.

    faster-whisper's voice filter (Silero VAD) uses the separate pip onnxruntime,
    which ships a DLL with the same name. Windows reuses a DLL already loaded by
    name, so once Whisper has run, sherpa's CUDA provider binds to the wrong
    copy and fails ("Error 1114 ... Failed to load shared library"), dropping
    speaker detection to the CPU. Loading sherpa's copy first fixes both: the
    pip onnxruntime still works with it."""
    if os.name != "nt":
        return
    try:
        import ctypes
        import importlib.util
        spec = importlib.util.find_spec("sherpa_onnx")
        if spec is None or not spec.origin:
            return
        libdir = Path(spec.origin).parent / "lib"
        if (libdir / "onnxruntime_providers_cuda.dll").exists():   # CUDA build only
            ctypes.WinDLL(str(libdir / "onnxruntime_providers_shared.dll"))
    except Exception as e:
        print(f"[pipeline] sherpa-onnx preload skipped: {e}", flush=True)


def _setup_cuda_dlls():
    """Make the pip-installed CUDA libraries visible to ctranslate2 / onnxruntime.

    Windows and Linux need completely different treatment:
      * Windows: register the DLL directory (os.add_dll_directory doesn't exist
        on Linux, so this must never run there).
      * Linux: the dynamic loader reads LD_LIBRARY_PATH at process start, so
        setting it now would be ignored — preload the .so files instead."""
    _preload_sherpa_ort()
    try:
        import sysconfig
        nvidia = Path(sysconfig.get_paths()["purelib"]) / "nvidia"
        if not nvidia.is_dir():
            return
        if os.name == "nt":
            for sub in _CUDA_LIBS:
                bindir = nvidia / sub / "bin"
                if bindir.is_dir():
                    os.add_dll_directory(str(bindir))
                    os.environ["PATH"] = str(bindir) + os.pathsep + os.environ.get("PATH", "")
        else:
            import ctypes
            import glob
            for sub in _CUDA_LIBS:
                for so in sorted(glob.glob(str(nvidia / sub / "lib" / "*.so*"))):
                    try:
                        ctypes.CDLL(so, mode=ctypes.RTLD_GLOBAL)
                    except OSError:
                        pass
    except Exception as e:
        print(f"[pipeline] CUDA library setup skipped: {e}", flush=True)


def get_whisper():
    """Load whisper per config: device auto (NVIDIA GPU -> CPU fallback) or cpu.

    Reloads automatically when the configured model/device changes."""
    with _whisper_lock:
        return _load_whisper()


def _load_whisper():
    global _whisper_model, _whisper_device, _whisper_key
    from noterecall.system import config as appconfig
    cfg = appconfig.load()
    model_name = cfg.get("whisper_model") or "large-v3"
    device = cfg.get("device") or "auto"
    key = (model_name, device)
    if _whisper_model is not None and _whisper_key == key:
        return _whisper_model, _whisper_device

    _setup_cuda_dlls()
    from faster_whisper import WhisperModel

    _whisper_model = None
    if device != "cpu":
        release_gpu(except_engine="whisper")
        try:
            m = WhisperModel(model_name, device="cuda", compute_type="float16")
            # force weight load / cuda init so failure happens here, not mid-job
            m.transcribe(np.zeros(16000, dtype=np.float32), language="en")
            _whisper_model, _whisper_device = m, f"cuda ({model_name})"
        except Exception as e:
            print(f"[pipeline] CUDA unavailable ({e}); falling back to CPU", flush=True)
    if _whisper_model is None:
        # Never silently swap the model on CPU. Measured on 95s of real
        # Malay/English meeting audio (20-core CPU, int8): large-v3 runs at
        # 2.5x realtime vs base at 5.5x — barely faster — while the smaller
        # models TRANSLATE the English into Malay instead of transcribing it.
        # A quiet downgrade would hand back wrong-language text; make the user
        # choose a smaller model deliberately in Setup instead.
        m = WhisperModel(model_name, device="cpu", compute_type="int8",
                         cpu_threads=CPU_THREADS)
        _whisper_model, _whisper_device = m, f"cpu ({model_name})"
    _whisper_key = key
    return _whisper_model, _whisper_device


def convert_to_wav(src: Path, dst: Path):
    """Convert any audio/video file to 16 kHz mono PCM wav.

    highpass removes room rumble; speechnorm boosts quiet/distant voices so
    far-from-mic speakers are still detected."""
    cmd = [FFMPEG, "-y", "-i", str(src), "-ac", "1", "-ar", "16000",
           "-af", "highpass=f=70,speechnorm=e=12:r=0.0001:l=1",
           "-vn", "-f", "wav", str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-800:]}")


def load_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1
        data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe(audio: np.ndarray, language: str | None, progress_cb=None, line_cb=None):
    """Run whisper on 16 kHz mono float32 audio (from load_wav).

    line_cb(segment) is called with each line as Whisper produces it, so the
    waiting page can show the text before speakers and summary are done.

    Takes an array, not a path: a path makes faster-whisper decode through
    PyAV, and its decode_audio breaks on PyAV 19 (dropped `metadata_errors`).
    Returns (segments list, detected language, duration)."""
    model, _ = get_whisper()
    from noterecall.system import config as app_config
    from noterecall.pipeline import vocabulary
    hotwords = vocabulary.hint(app_config.load().get("vocabulary", "")) or None
    segments, info = model.transcribe(
        audio,
        language=language or None,
        hotwords=hotwords,      # your vocabulary, in front of every window (see vocabulary.py)
        beam_size=5,
        vad_filter=True,
        # threshold below default 0.5 so quiet / far-from-mic speech still passes
        vad_parameters={"min_silence_duration_ms": 700, "threshold": 0.35},
        condition_on_previous_text=False,
    )
    out = []
    duration = info.duration or 1.0
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        line = {"start": round(seg.start, 2), "end": round(seg.end, 2),
                "text": text, "speaker": -1}
        # Whisper can stretch a short line across a long silence; see timing.py
        line["end"] = timing.spoken_end(line)
        out.append(line)
        if line_cb:
            line_cb(out[-1])
        if progress_cb:
            progress_cb(min(seg.end / duration, 1.0))
    return out, info.language, duration


def diarize(audio: np.ndarray, num_speakers: int | None, progress_cb=None):
    """Return list of (start, end, speaker_int) turns."""
    import sherpa_onnx
    from noterecall.system import config as app_config

    def build(emb_provider):
        return sherpa_onnx.OfflineSpeakerDiarization(sherpa_onnx.OfflineSpeakerDiarizationConfig(
            # Segmentation always stays on CPU: it's a tiny model run one
            # window at a time, so GPU transfer overhead made it 2.6x SLOWER
            # (15 min of meeting audio, RTX 4050: 79s GPU vs 30s CPU).
            segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
                pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                    model=str(SEG_MODEL)),
                num_threads=DIAR_THREADS,
                provider="cpu",
            ),
            # TitaNet embeddings do gain from the GPU (50s vs 74s); needs the
            # CUDA build of sherpa-onnx from requirements-gpu.txt.
            embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=str(EMB_MODEL),
                num_threads=DIAR_THREADS,
                provider=emb_provider,
            ),
            clustering=sherpa_onnx.FastClusteringConfig(
                num_clusters=num_speakers or -1,
                threshold=DIAR_THRESHOLD,
            ),
            min_duration_on=0.3,
            min_duration_off=0.5,
        ))

    sd = None
    if (app_config.load().get("device") or "auto") != "cpu":
        _setup_cuda_dlls()
        try:
            sd = build("cuda")
        except Exception as e:  # CPU-only sherpa-onnx build or missing CUDA libs
            print(f"[pipeline] diarization on CPU (CUDA unavailable: {e})", flush=True)
    if sd is None:
        sd = build("cpu")

    def cb(done, total, arg=None):
        if progress_cb:
            progress_cb(done / max(total, 1))
        return 0

    result = sd.process(audio, callback=cb).sort_by_start_time()
    return [(r.start, r.end, r.speaker) for r in result]


def unload_whisper() -> bool:
    """Drop the cached Whisper model (frees its RAM or graphics memory). It
    loads again by itself on the next transcription. True if one was loaded."""
    global _whisper_model, _whisper_device, _whisper_key
    if _whisper_model is None:
        return False
    _whisper_model, _whisper_device, _whisper_key = None, None, None
    import gc
    gc.collect()
    return True


def release_gpu(except_engine: str | None = None):
    """Central GPU-slot coordinator: keep at most one model resident in VRAM."""
    if except_engine != "whisper" and _whisper_model is not None and str(_whisper_device).startswith("cuda"):
        unload_whisper()
    if except_engine != "qwen3":
        from noterecall.pipeline import qwen_asr
        qwen_asr.unload(gpu_only=True)
    if except_engine != "nemotron":
        from noterecall.pipeline import nemo_diar
        nemo_diar.unload(gpu_only=True)


def _release_whisper_gpu():
    """Compatibility alias: evict GPU models before Nemotron runs."""
    release_gpu(except_engine="nemotron")


def loaded_device(engine: str | None = None) -> str:
    """Human-readable active compute device for status reporting."""
    if engine == "qwen3":
        from noterecall.pipeline import qwen_asr
        return qwen_asr.loaded_device() or "not loaded yet"
    return _whisper_device or "not loaded yet"


# Why the last diarize_labeled() call fell back from Nemotron-3, or None.
# One worker thread runs jobs, so the job that just called it reads its own value.
last_fallback = None


def fallback_reason(e: Exception) -> dict:
    """A Nemotron failure -> {"code", "detail"} for the meeting page. code:
    out_of_memory | not_installed | model_missing | error."""
    text = f"{type(e).__name__}: {e}"
    low = text.lower()
    if "out of memory" in low or "outofmemory" in low:
        code = "out_of_memory"
    elif isinstance(e, ImportError):
        code = "not_installed"
    elif "is missing from models" in low:
        code = "model_missing"
    else:
        code = "error"
    return {"code": code, "detail": text[:300]}


def diarize_with_meta(audio: np.ndarray, num_speakers: int | None, progress_cb=None):
    """Diarize honouring the 'diarizer' setting. Returns (turns, label, fallback).
    Never raises because of Nemotron: any failure falls back to the standard diarizer."""
    global last_fallback
    from noterecall.system import config as appconfig
    fallback = None
    label = "standard"
    if appconfig.load().get("diarizer") == "nemotron":
        from noterecall.pipeline import nemo_diar
        if (num_speakers or 0) > nemo_diar.MAX_SPEAKERS:
            label = "standard (over 8 speakers)"
            fallback = {"code": "over_8", "detail": f"{num_speakers} speakers asked for"}
        else:
            try:
                _release_whisper_gpu()
                last_fallback = None
                return nemo_diar.diarize(audio, num_speakers, progress_cb), "nemotron", None
            except Exception as e:
                print(f"[pipeline] Nemotron diarization failed ({e}); using standard", flush=True)
                label = "standard (nemotron failed)"
                fallback = fallback_reason(e)
    last_fallback = fallback
    return diarize(audio, num_speakers, progress_cb), label, fallback


def diarize_labeled(audio: np.ndarray, num_speakers: int | None, progress_cb=None):
    """Compatibility wrapper returning (turns, label) and updating last_fallback."""
    turns, label, _fallback = diarize_with_meta(audio, num_speakers, progress_cb)
    return turns, label


def assign_speakers(segments, turns):
    """Give each transcript segment the speaker with the largest time overlap."""
    for seg in segments:
        best, best_ov = -1, 0.0
        for ts, te, spk in turns:
            ov = min(seg["end"], te) - max(seg["start"], ts)
            if ov > best_ov:
                best_ov, best = ov, spk
        if best == -1 and turns:
            # no overlap (e.g. VAD mismatch): use nearest turn by midpoint
            mid = (seg["start"] + seg["end"]) / 2
            best = min(turns, key=lambda t: abs((t[0] + t[1]) / 2 - mid))[2]
        seg["speaker"] = int(best)
    return segments


def speaker_order(segments: list) -> dict[int, int]:
    """Raw cluster id -> the speaker number shown (0..n-1, in order of first speaking)."""
    order: dict[int, int] = {}
    for s in segments:
        spk = s.get("speaker", -1)
        if spk >= 0 and spk not in order:
            order[spk] = len(order)
    return order


def voiceprints(audio: np.ndarray, segments: list) -> dict:
    """One voiceprint per speaker for recognising them in later meetings (voices.py), keyed by
    raw cluster id. Only when "Recognise speakers" is on; {} when off or on any failure, because
    it must never cost a meeting its transcript. Runs on the CPU: a few dozen short clips."""
    from noterecall.system import config as app_config
    if not app_config.load().get("remember_voices") or not EMB_MODEL.exists():
        return {}
    try:
        from noterecall.storage import voices
        return voices.speaker_voiceprints(audio, segments, voices.make_extractor(EMB_MODEL, "cpu", DIAR_THREADS))
    except Exception as e:
        print(f"[pipeline] voiceprints skipped: {e}", flush=True)
        return {}


def compact_speakers(segments: list) -> int:
    """Renumber speakers 0..n-1 in order of first speaking.

    Clustering hands back arbitrary cluster ids, so without this a meeting
    with 5 voices can show up as "Speaker 11" / "Speaker 12"."""
    order = speaker_order(segments)
    for s in segments:
        spk = s.get("speaker", -1)
        s["speaker"] = order.get(spk, -1) if spk >= 0 else -1
    return len(order)


def transcriber(cfg: dict):
    """The local speech-to-text for the configured engine: Qwen3-ASR for "qwen3", else Whisper.
    Both take (audio, language, progress_cb, line_cb) and return (segments, language, duration)."""
    if cfg.get("engine") == "qwen3":
        from noterecall.pipeline import qwen_asr
        return qwen_asr.transcribe
    return transcribe


def transcribe_live(audio: np.ndarray, language: str | None):
    """One chunk of a recording in progress (live.py): the same engine and settings as the
    full transcript (Qwen3-ASR when chosen, otherwise Whisper; Gemini drafts with Whisper),
    so the comparison afterwards shows what the whole recording adds."""
    from noterecall.system import config
    segments, lang, _ = transcriber(config.load())(audio, language)
    return segments, lang


def run_job(audio_path: Path, work_dir: Path, language: str | None,
            num_speakers: int | None, status_cb):
    """Full pipeline: audio prep -> transcriber adapter -> diarizer seam -> voiceprints.
    Engine is chosen from config.json: 'local' (Whisper), 'qwen3', or 'gemini'."""
    from noterecall.system import config
    cfg = config.load()
    wav = work_dir / "audio16k.wav"
    status_cb("converting", 2)
    convert_to_wav(audio_path, wav)

    if cfg.get("engine") == "gemini":
        from noterecall.pipeline import engines
        gem = engines.transcribe_gemini(audio_path, wav, work_dir, language, cfg, FFMPEG, status_cb)
        segments = gem["segments"]
        status_cb("diarizing", 88)
        speakers_by = "gemini (per chunk)"
        diarizer = fallback = None
        prints = {}
        try:
            if SEG_MODEL.exists() and EMB_MODEL.exists():
                audio = load_wav(wav)
                turns, diarizer = diarize_labeled(audio, num_speakers,
                                                  lambda f: status_cb("diarizing", 88 + f * 6))
                fallback = last_fallback
                if turns:
                    for s in segments:
                        s["speaker"] = -1
                    assign_speakers(segments, turns)
                    speakers_by = "local diarization"
                    prints = voiceprints(audio, segments)
        except Exception as e:
            print(f"[gemini] local diarization unavailable ({e}); using Gemini labels", flush=True)
        wav.unlink(missing_ok=True)
        if speakers_by != "local diarization":
            ids: dict[str, int] = {}
            for s in segments:
                ids.setdefault(s["speaker_raw"], len(ids))
                s["speaker"] = ids[s["speaker_raw"]]
        for s in segments:
            s.pop("speaker_raw", None)
        status_cb("summarizing", 95)
        return {"segments": segments, "language": gem["language"],
                "duration": gem["duration"],
                "num_speakers": len({s["speaker"] for s in segments}),
                "speakers_by": speakers_by, "chunks": gem["chunks"],
                "diarizer": diarizer if speakers_by == "local diarization" else None,
                "diarizer_fallback": fallback if speakers_by == "local diarization" else None,
                "voiceprints": prints}

    audio = load_wav(wav)
    status_cb("transcribing", 5)
    segments, lang, duration = transcriber(cfg)(
        audio, language, lambda f: status_cb("transcribing", 5 + f * 60),
        # optional: the server hangs a .line on its callback to show lines live
        getattr(status_cb, "line", None))

    status_cb("diarizing", 66)
    diarizer = None
    try:
        turns, diarizer = diarize_labeled(audio, num_speakers,
                                          lambda f: status_cb("diarizing", 66 + f * 28))
        segments = assign_speakers(segments, turns)
        n_speakers = len({s for _, _, s in turns}) if turns else 0
    except Exception as e:
        print(f"[pipeline] diarization failed: {e}", flush=True)
        n_speakers = 0
    prints = voiceprints(audio, segments) if n_speakers else {}

    wav.unlink(missing_ok=True)
    status_cb("summarizing", 95)
    return {"segments": segments, "language": lang,
            "duration": round(duration, 1), "num_speakers": n_speakers,
            "diarizer": diarizer, "diarizer_fallback": last_fallback if diarizer else None,
            "voiceprints": prints}


def rediarize_job(audio_path: Path, work_dir: Path, segments: list,
                  num_speakers: int | None, status_cb):
    """Re-run speaker detection on an existing transcript (text unchanged)."""
    wav = work_dir / "audio16k.wav"
    status_cb("converting", 5)
    convert_to_wav(audio_path, wav)
    status_cb("diarizing", 10)
    audio = load_wav(wav)
    turns, diarizer = diarize_labeled(audio, num_speakers,
                                      lambda f: status_cb("diarizing", 10 + f * 85))
    for s in segments:
        s["speaker"] = -1
    segments = assign_speakers(segments, turns)
    prints = voiceprints(audio, segments) if turns else {}
    wav.unlink(missing_ok=True)
    status_cb("summarizing", 95)
    n_speakers = len({s for _, _, s in turns}) if turns else 0
    return {"segments": segments, "num_speakers": n_speakers, "diarizer": diarizer,
            "diarizer_fallback": last_fallback, "voiceprints": prints}
