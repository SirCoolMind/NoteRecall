"""Deep module for environment diagnostics, manual fix instructions, and setup payloads.

Unifies the setup check probes, per-OS fix commands (sharing URLs with installer.py),
diarizer soft-gate verdict, and architecture metadata that previously lived in server.py.
"""

import os
import platform
import shutil
import sys
from pathlib import Path

from noterecall.pipeline import ffmpeg_tools
from noterecall.system import installer as installer_mod
from noterecall.pipeline import linkfetch
from noterecall.pipeline import nemo_diar
from noterecall.pipeline import pipeline
from noterecall.pipeline import qwen_asr
from noterecall.ai import summarizer

# venv paths differ per platform. These must follow the OS the instruction is
# FOR (the page lets you view either), not the OS the server happens to run on.
WIN_PY, WIN_PIP = r".venv\Scripts\python.exe", r".venv\Scripts\pip.exe"
LNX_PY, LNX_PIP = "./.venv/bin/python", "./.venv/bin/pip"

_gate_cache = None


def python_exe() -> str:
    """The interpreter path for THIS machine (used in the AI prompt)."""
    return WIN_PY if os.name == "nt" else LNX_PY


def check_state(ok: bool, req: str, engine: str) -> str:
    """Compute UI state for one check: ok | missing | optional | not_needed."""
    if ok:
        return "ok"
    if installer_mod.needed(req, engine):
        return "missing"
    return "optional" if req == "optional" else "not_needed"


def fixes(cfg: dict) -> dict:
    """Per-check installation steps keyed by check id; each OS gets ordered steps.
    Reuses canonical URLs and package specs from installer.py."""
    wm = cfg.get("whisper_model", "large-v3")
    q_repo = qwen_asr.hf_repo(cfg.get("qwen_asr_model") or qwen_asr.DEFAULT_MODEL)

    def dl_whisper(py):
        return (f'{py} -c "from huggingface_hub import snapshot_download; '
                f"snapshot_download('Systran/faster-whisper-{wm}')\"")

    return {
        "python": {
            "windows": [{"do": "Install Python 3.10 or newer, then re-create the virtual environment",
                         "cmd": "winget install -e --id Python.Python.3.13"},
                        {"do": "Create the virtual environment in the app folder",
                         "cmd": "py -3 -m venv .venv"}],
            "linux": [{"do": "Install Python 3 and the venv module. On Debian/Ubuntu the venv "
                             "module is a SEPARATE package — without it 'python3 -m venv' fails "
                             "with “ensurepip is not available”",
                       "cmd": "sudo apt install -y python3 python3-venv python3-pip"},
                      {"do": "Create the virtual environment in the app folder",
                       "cmd": "python3 -m venv .venv"}],
        },
        "core": {
            "windows": [{"do": "Install the web-server packages", "cmd": f"{WIN_PIP} install -r requirements.txt"}],
            "linux": [{"do": "Install the web-server packages", "cmd": f"{LNX_PIP} install -r requirements.txt"}],
        },
        "ffmpeg": {
            "windows": [{"do": "Install the bundled ffmpeg", "cmd": f"{WIN_PIP} install imageio-ffmpeg"},
                        {"do": "ffmpeg is bundled via requirements.txt (imageio-ffmpeg); a manual install is optional",
                         "cmd": "winget install -e --id Gyan.FFmpeg"},
                        {"do": "Optional: after a manual install, reopen your terminal and check it is on PATH",
                         "cmd": "ffmpeg -version"}],
            "linux": [{"do": "Install the bundled ffmpeg", "cmd": f"{LNX_PIP} install imageio-ffmpeg"},
                      {"do": "Bundled via requirements.txt; manual install is optional — Debian/Ubuntu", "cmd": "sudo apt install -y ffmpeg"},
                      {"do": "Fedora/RHEL", "cmd": "sudo dnf install -y ffmpeg"},
                      {"do": "Arch", "cmd": "sudo pacman -S ffmpeg"},
                      {"do": "Verify", "cmd": "ffmpeg -version"}],
        },
        "faster_whisper": {
            "windows": [{"do": "Install the Whisper engine (also brings CTranslate2 and Silero VAD)",
                         "cmd": f"{WIN_PIP} install faster-whisper"}],
            "linux": [{"do": "Install the Whisper engine (also brings CTranslate2 and Silero VAD)",
                       "cmd": f"{LNX_PIP} install faster-whisper"}],
        },
        "ctranslate2": {
            "windows": [{"do": "Comes with faster-whisper; install it directly if missing",
                         "cmd": f"{WIN_PIP} install ctranslate2"}],
            "linux": [{"do": "Comes with faster-whisper; install it directly if missing",
                       "cmd": f"{LNX_PIP} install ctranslate2"}],
        },
        "sherpa_onnx": {
            "windows": [{"do": "Install the speaker-detection runtime (CPU only, no PyTorch)",
                         "cmd": f"{WIN_PIP} install sherpa-onnx"}],
            "linux": [{"do": "Install the speaker-detection runtime (CPU only, no PyTorch)",
                       "cmd": f"{LNX_PIP} install sherpa-onnx"}],
        },
        "cuda": {
            "windows": [{"do": "Only for NVIDIA GPUs. First check the driver sees your card", "cmd": "nvidia-smi"},
                        {"do": "Install the CUDA libraries (~2.3 GB — skip on CPU-only machines)",
                         "cmd": f"{WIN_PIP} install -r requirements-gpu.txt"},
                        {"do": "No NVIDIA GPU? Nothing to install — choose “CPU only” above and a "
                               "smaller Whisper model. The app works fine, just slower."}],
            "linux": [{"do": "Only for NVIDIA GPUs. First check the driver sees your card", "cmd": "nvidia-smi"},
                      {"do": "If nvidia-smi is missing, install the driver (Ubuntu)",
                       "cmd": "sudo ubuntu-drivers autoinstall && sudo reboot"},
                      {"do": "Install the CUDA libraries (~2.3 GB — skip on CPU-only servers)",
                       "cmd": f"{LNX_PIP} install -r requirements-gpu.txt"},
                      {"do": "No NVIDIA GPU? Nothing to install — choose “CPU only” above and a "
                             "smaller Whisper model. The app works fine, just slower."}],
        },
        "whisper_model": {
            "windows": [{"do": "It downloads by itself on the first local transcription. To fetch it now",
                         "cmd": dl_whisper(WIN_PY)}],
            "linux": [{"do": "It downloads by itself on the first local transcription. To fetch it now",
                       "cmd": dl_whisper(LNX_PY)}],
        },
        "seg_model": {
            "windows": [{"do": "Download the speaker segmentation model into models\\",
                         "cmd": f"curl.exe -L -o models\\seg.tar.bz2 {installer_mod.SEG_URL}"},
                        {"do": "Unpack it", "cmd": "tar -xjf models\\seg.tar.bz2 -C models"}],
            "linux": [{"do": "Download the speaker segmentation model into models/",
                       "cmd": f"mkdir -p models && curl -L -o models/seg.tar.bz2 {installer_mod.SEG_URL}"},
                      {"do": "Unpack it", "cmd": "tar -xjf models/seg.tar.bz2 -C models && rm models/seg.tar.bz2"}],
        },
        "emb_model": {
            "windows": [{"do": "Download the voice-fingerprint model into models\\",
                         "cmd": f"curl.exe -L -o models\\nemo_en_titanet_large.onnx {installer_mod.EMB_URL}"}],
            "linux": [{"do": "Download the voice-fingerprint model into models/",
                       "cmd": f"mkdir -p models && curl -L -o models/nemo_en_titanet_large.onnx {installer_mod.EMB_URL}"}],
        },
        "ollama": {
            "windows": [{"do": "Optional — gives proper AI-written summaries instead of extractive ones",
                         "cmd": "winget install -e --id Ollama.Ollama"},
                        {"do": "Pull a model that handles Malay well (~4.7 GB)", "cmd": "ollama pull qwen2.5:7b"}],
            "linux": [{"do": "Optional — gives proper AI-written summaries instead of extractive ones",
                       "cmd": "curl -fsSL https://ollama.com/install.sh | sh"},
                      {"do": "Pull a model that handles Malay well (~4.7 GB)", "cmd": "ollama pull qwen2.5:7b"}],
        },
        "gemini_key": {
            "windows": [{"do": "Create a free API key at https://aistudio.google.com/apikey, then paste it in the Google Gemini settings above and press Save"}],
            "linux": [{"do": "Create a free API key at https://aistudio.google.com/apikey, then paste it in the Google Gemini settings above and press Save"}],
        },
        "nemo_toolkit": {
            "windows": [{"do": "Optional, experimental. Easiest: Settings → Speakers → Nemotron-3 → Install now. "
                               "By hand: PyTorch first (CUDA build for NVIDIA cards), then the NeMo packages",
                         "cmd": f"{WIN_PIP} install torch --index-url {installer_mod.TORCH_CUDA_INDEX}"},
                        {"do": "Then", "cmd": f"{WIN_PIP} install -r requirements-nemo.txt"}],
            "linux": [{"do": "Optional, experimental. Easiest: Settings → Speakers → Nemotron-3 → Install now. "
                             "By hand: PyTorch first (CUDA build for NVIDIA cards), then the NeMo packages",
                       "cmd": f"{LNX_PIP} install torch --index-url {installer_mod.TORCH_CUDA_INDEX}"},
                      {"do": "Then", "cmd": f"{LNX_PIP} install -r requirements-nemo.txt"}],
        },
        "qwen_asr_pkg": {
            "windows": [{"do": "Easiest: Settings → Transcription → Qwen3-ASR → Install now. By hand: PyTorch first "
                               "(CUDA build for NVIDIA cards; skip if already installed)",
                         "cmd": f"{WIN_PIP} install torch --index-url {installer_mod.TORCH_CUDA_INDEX}"},
                        {"do": "Then Transformers with Qwen3-ASR built in",
                         "cmd": f'{WIN_PIP} install -U "{installer_mod.QWEN_TRANSFORMERS}"'}],
            "linux": [{"do": "Easiest: Settings → Transcription → Qwen3-ASR → Install now. By hand: PyTorch first "
                             "(CUDA build for NVIDIA cards; skip if already installed)",
                       "cmd": f"{LNX_PIP} install torch --index-url {installer_mod.TORCH_CUDA_INDEX}"},
                      {"do": "Then Transformers with Qwen3-ASR built in",
                       "cmd": f'{LNX_PIP} install -U "{installer_mod.QWEN_TRANSFORMERS}"'}],
        },
        "qwen_asr_model": {
            "windows": [{"do": "Download the Qwen3-ASR model",
                         "cmd": f'{WIN_PY} -c "from huggingface_hub import snapshot_download; '
                                f"snapshot_download('{q_repo}')\""}],
            "linux": [{"do": "Download the Qwen3-ASR model",
                       "cmd": f'{LNX_PY} -c "from huggingface_hub import snapshot_download; '
                              f"snapshot_download('{q_repo}')\""}],
        },
        "yt_dlp": {
            "windows": [{"do": "Install or update the YouTube downloader", "cmd": f"{WIN_PIP} install -U yt-dlp"}],
            "linux": [{"do": "Install or update the YouTube downloader", "cmd": f"{LNX_PIP} install -U yt-dlp"}],
        },
        "nemotron_model": {
            "windows": [{"do": "Download the Nemotron-3 speaker model into models\\nemotron-3-diarization",
                         "cmd": f'{WIN_PY} -c "from huggingface_hub import hf_hub_download; '
                                f"hf_hub_download('{nemo_diar.REPO_ID}', '{nemo_diar.MODEL_FILENAME}', local_dir='models/nemotron-3-diarization')\""}],
            "linux": [{"do": "Download the Nemotron-3 speaker model into models/nemotron-3-diarization",
                       "cmd": f'{LNX_PY} -c "from huggingface_hub import hf_hub_download; '
                              f"hf_hub_download('{nemo_diar.REPO_ID}', '{nemo_diar.MODEL_FILENAME}', local_dir='models/nemotron-3-diarization')\""}],
        },
        "disk": {
            "windows": [{"do": "Free up space, or move the app folder to a bigger drive. Old meetings can be deleted from the meeting list."}],
            "linux": [{"do": "Free up space, or move the app folder to a bigger disk. Old meetings can be deleted from the meeting list."}],
        },
    }


def diarizer_gate(override: dict | None = None) -> dict:
    """Soft-gate verdict for Nemotron-3 on this PC (cached: the GPU does not change)."""
    if override is not None:
        return override
    global _gate_cache
    if _gate_cache is None:
        gpu = nemo_diar.gpu_info()
        osname = "mac" if sys.platform == "darwin" else ("windows" if os.name == "nt" else "linux")
        _gate_cache = nemo_diar.gate(gpu["count"], gpu["vram_mb"], osname, gpu["driver"])
    return _gate_cache


def evaluate(cfg: dict, data_dir: Path, gate_override: dict | None = None) -> dict:
    """Run every setup check and attach its computed state and per-OS fix steps."""
    checks = []
    fix_map = fixes(cfg)
    engine = cfg["engine"]
    osname = "windows" if os.name == "nt" else "linux"

    def add(cid, name, ok, detail, hint="", req="always"):
        ok_b = bool(ok)
        checks.append({
            "id": cid, "name": name, "ok": ok_b, "detail": detail,
            "hint": hint, "req": req,
            "state": check_state(ok_b, req, engine),
            "auto": cid in installer_mod.STEP_IDS,
            "fix": fix_map.get(cid, {"windows": [], "linux": []}),
        })

    pv = platform.python_version()
    add("python", "Python 3.10+", tuple(map(int, pv.split(".")[:2])) >= (3, 10), pv)
    add("core", "Web server packages", True, f"fastapi {__import__('fastapi').__version__}")

    ff = ffmpeg_tools.resolve_ffmpeg()
    add("ffmpeg", "ffmpeg (audio converter)", ff.path,
        f"{ff.source}: {ff.path}" if ff.path else
        "not found — required for every engine (pip install -r requirements.txt bundles it)")

    free_gb = shutil.disk_usage(str(data_dir)).free / 1e9
    add("disk", "Disk space", free_gb > 5, f"{free_gb:.0f} GB free",
        "" if free_gb > 5 else "Less than 5 GB free — recordings may fail to save")

    for pkg, cid, label in [("faster_whisper", "faster_whisper", "faster-whisper (Whisper engine)"),
                            ("ctranslate2", "ctranslate2", "CTranslate2 (inference runtime)")]:
        try:
            mod = __import__(pkg)
            add(cid, label, True, getattr(mod, "__version__", "installed"), req="local")
        except ImportError:
            add(cid, label, False, "not installed", req="local")

    try:
        mod = __import__("sherpa_onnx")
        add("sherpa_onnx", "sherpa-onnx (speaker detection)", True,
            getattr(mod, "__version__", "installed"),
            "Also used by 'Re-detect speakers' on cloud meetings", req="speakers")
    except ImportError:
        add("sherpa_onnx", "sherpa-onnx (speaker detection)", False, "not installed", req="speakers")

    if cfg.get("device") == "cpu":
        add("cuda", "NVIDIA GPU (CUDA)", True, "CPU-only mode selected — GPU not used", req="optional")
    else:
        try:
            pipeline._setup_cuda_dlls()
            import ctranslate2
            n = ctranslate2.get_cuda_device_count()
            add("cuda", "NVIDIA GPU (CUDA)", n > 0,
                f"{n} CUDA device(s) — local transcription runs on GPU" if n
                else "no CUDA device — local engine will use CPU",
                "" if n else "Only NVIDIA GPUs accelerate; AMD/Intel run in CPU mode. "
                             "The app still works — pick a smaller Whisper model above.",
                req="optional")
        except Exception as e:
            add("cuda", "NVIDIA GPU (CUDA)", False, str(e)[:120],
                "Local engine will use CPU — pick a smaller Whisper model above", req="optional")

    wm = cfg.get("whisper_model", "large-v3")
    whisper_cache = installer_mod.whisper_cache_dir(wm)
    add("whisper_model", f"Whisper model '{wm}'", whisper_cache.exists(),
        str(whisper_cache) if whisper_cache.exists() else "not downloaded yet",
        "" if whisper_cache.exists() else "Downloads automatically on first local transcription",
        req="local")

    add("seg_model", "Speaker segmentation model", pipeline.SEG_MODEL.exists(),
        pipeline.SEG_MODEL.name if pipeline.SEG_MODEL.exists() else "missing from models/",
        req="speakers")
    add("emb_model", "Speaker embedding model", pipeline.EMB_MODEL.exists(),
        pipeline.EMB_MODEL.name if pipeline.EMB_MODEL.exists() else "missing from models/",
        req="speakers")

    q_ok = qwen_asr.native_available() or qwen_asr.package_available()
    add("qwen_asr_pkg", "Transformers + PyTorch (Qwen3-ASR engine)", q_ok,
        ("transformers " + __import__("transformers").__version__ if qwen_asr.native_available() else "qwen-asr package")
        if q_ok else "not installed",
        "" if q_ok else "Needs PyTorch and transformers 5.13 or newer", req="qwen3")
    qm = cfg.get("qwen_asr_model") or qwen_asr.DEFAULT_MODEL
    q_have = qwen_asr.model_present(qm)
    add("qwen_asr_model", f"Qwen3-ASR model '{qm.split('/')[-1]}'", q_have,
        str(qwen_asr.model_cache_dir(qm)) if q_have else "not downloaded yet", req="qwen3")

    nemo_ok = nemo_diar.is_installed()
    add("nemo_toolkit", "NeMo + PyTorch (Nemotron-3 speakers)", nemo_ok,
        "installed" if nemo_ok else "not installed",
        "Optional, experimental — only needed for Nemotron-3 speaker detection", req="optional")
    add("nemotron_model", "Nemotron-3 speaker model", nemo_diar.model_present(),
        nemo_diar.MODEL_FILENAME if nemo_diar.model_present() else "not downloaded",
        req="optional")

    yt_ok = linkfetch.available()
    add("yt_dlp", "YouTube downloader (yt-dlp)", yt_ok,
        (linkfetch.version() or "installed") if yt_ok else "not installed",
        "Optional: only needed for the YouTube links setting", req="optional")

    om = summarizer.ollama_model()
    add("ollama", "Ollama (better summaries)", om, om or "not running",
        "" if om else "Optional — without it you still get a built-in extractive summary",
        req="optional")

    add("gemini_key", "Google Gemini API key", bool(cfg.get("gemini_api_key")),
        "configured" if cfg.get("gemini_api_key") else "not set", req="gemini")

    cuda = next(c for c in checks if c["id"] == "cuda")
    return {
        "checks": checks,
        "engine": engine,
        "os": osname,
        "os_detail": f"{platform.system()} {platform.release()}",
        "compute": "gpu" if cuda["ok"] and cfg.get("device") != "cpu" else "cpu",
        "diarizer_gate": diarizer_gate(gate_override),
    }


def architecture(cfg: dict) -> dict:
    return {
        "local": [
            {"stage": "1 · Audio preparation", "tech": "ffmpeg",
             "desc": "Any format → 16 kHz mono WAV. A high-pass filter removes room rumble and speech normalization boosts quiet or far-from-mic voices."},
            {"stage": "2 · Speech-to-text", "tech": "Whisper large-v3 (faster-whisper / CTranslate2, GPU)",
             "desc": "OpenAI's multilingual speech model — strongest open model for Malay + English, handles code-switching. Voice-activity detection skips silence."},
            {"stage": "3 · Speaker detection (diarization)", "tech": "pyannote segmentation 3.0 + NeMo TitaNet-Large (sherpa-onnx)",
             "desc": "Finds who-spoke-when: segmentation splits speech turns, a voice-embedding model fingerprints each turn, clustering groups turns by voice. Setting the real speaker count beats auto-detect."},
            {"stage": "4 · Merge", "tech": "overlap matching",
             "desc": "Each transcript sentence gets the speaker whose talking time overlaps it most."},
            {"stage": "5 · Summary", "tech": "Ollama LLM (if installed) or built-in extractive",
             "desc": "Key points, decisions and action items in the meeting's own language."},
        ],
        "gemini": [
            {"stage": "1 · Audio preparation", "tech": "ffmpeg",
             "desc": "Compress to mono 48 kbps MP3, then split into ~5 minute chunks cut at natural silence points (so no word is sliced in half)."},
            {"stage": "2 · Upload", "tech": "Google Files API",
             "desc": "Each chunk is uploaded to Google's servers (audio leaves your laptop!). Google keeps uploaded files ~48 hours."},
            {"stage": "3 · Transcribe (text only)", "tech": cfg["gemini_model"],
             "desc": "Each chunk is transcribed separately. Gemini is deliberately NOT asked for timestamps: measured against ground truth its clock ran 1.66x fast on one chunk, returned all-zeros on another, and emitted invalid JSON on a third. Its text and ordering, however, are reliable."},
            {"stage": "4 · Timing", "tech": "Silero VAD + proportional layout, CPU",
             "desc": "Voice-activity detection finds exactly where speech occurs locally, and Gemini's text is laid across those regions in proportion to its length, skipping silence. Measured accuracy: median 1.8s error, max 7.4s (vs ~400s using Gemini's own timestamps)."},
            {"stage": "5 · Speaker detection", "tech": "local diarization (sherpa-onnx), CPU",
             "desc": "Gemini labels speakers per request, so labels from different chunks are not the same people. Local diarization relabels the whole file consistently. If the local models are absent, Gemini's per-chunk labels are used instead."},
            {"stage": "6 · Summary", "tech": "Ollama LLM (if installed) or built-in extractive",
             "desc": "Same as local mode."},
        ],
        "limitations": [
            "Overlapping speech: when two people talk at the SAME time, the microphone captures one mixed sound wave — the transcriber hears it as a single stream, so overlapped words are attributed to the dominant voice. No current system fully separates them from a single-mic recording.",
            "Auto speaker count tends to over-split on echoey room recordings — always set the real number of speakers if you know it.",
            "Very distant/quiet voices are boosted by speech normalization but may still be missed if inaudible to a human listener too.",
            "Cloud engine timing is reconstructed locally, not reported by Gemini (whose timestamps proved unusable). Measured median error is ~2s and worst ~7s, so a line may highlight a moment early or late. The local Whisper engine's timestamps come straight from the model and are exact.",
        ],
    }


def setup_payload(cfg: dict, base_dir: Path, installer: installer_mod.Installer, evaluate_fn) -> dict:
    """Assemble the complete GET /api/setup response."""
    out = evaluate_fn(cfg)
    out.update({
        "install": installer.snapshot(),
        "python_exe": python_exe(),
        "app_dir": str(base_dir.resolve()),
        "architecture": architecture(cfg),
    })
    return out
