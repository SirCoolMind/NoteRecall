"""Local meeting transcription app — FastAPI server.

Run:  .venv\\Scripts\\python.exe server.py   then open http://localhost:8756
"""

import asyncio
import os
import re
import shutil
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

import config
import corrections
import engines
import ffmpeg_tools
import installer as installer_mod
import job_runner
import linkfetch
import meeting_store
import nemo_diar
import qwen_asr
import pipeline
import search as search_mod
import summarizer
import llm
import ask as ask_mod
import exports as exports_mod
import watch as watch_mod
import backup as backup_mod
import auth as auth_mod
import voices as voices_mod
import live as live_mod
import compare as compare_mod
import updater as updater_mod
from version import __version__

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

app = FastAPI(title="NoteRecall")
store = meeting_store.MeetingStore(lambda: DATA_DIR)
runner = job_runner.JobRunner(store)

# Compatibility aliases for tests that inspect queue/live state or helpers on server.
jobs = runner.jobs
live_status = runner.live_status
live_lines = runner.live_lines
live_sessions = runner.live_sessions
clean_tags = meeting_store.clean_tags
MAX_TAGS = meeting_store.MAX_TAGS
DOWNLOAD_SHARE = job_runner.DOWNLOAD_SHARE
worker = runner.worker
requeue_unfinished = runner.requeue_unfinished
new_meeting_id = meeting_store.new_meeting_id
speaker_label = meeting_store.speaker_label


@app.exception_handler(meeting_store.MeetingNotFoundError)
async def _not_found_handler(_request: Request, exc: meeting_store.MeetingNotFoundError):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(meeting_store.MeetingBusyError)
async def _busy_handler(_request: Request, exc: meeting_store.MeetingBusyError):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def start_background():
    """Start the worker thread (once) and re-queue interrupted jobs.
    Runs at app startup, not at import, so tests can point DATA_DIR elsewhere."""
    if runner.start_worker():
        runner.requeue_unfinished()
        threading.Thread(target=watcher.run_forever, daemon=True).start()


def _quiet_connection_resets(loop, context):
    """Windows: a browser tab closing or reloading mid-request makes asyncio print
    a ConnectionResetError traceback (WinError 10054). It is harmless; drop it."""
    if isinstance(context.get("exception"), ConnectionResetError):
        return
    loop.default_exception_handler(context)


@asynccontextmanager
async def lifespan(_app):
    pipeline._preload_sherpa_ort()   # before anything loads the pip onnxruntime
    asyncio.get_running_loop().set_exception_handler(_quiet_connection_resets)
    start_background()
    yield


app.router.lifespan_context = lifespan


# ---------------------------------------------------------------- optional password (auth.py)

throttle = auth_mod.Throttle()


@app.middleware("http")
async def require_sign_in(request: Request, call_next):
    """With a password set, everything but the sign-in page needs the session cookie."""
    cfg = config.load()
    if not cfg.get("password_hash") or auth_mod.is_open(request.url.path):
        return await call_next(request)
    if auth_mod.valid_session(request.cookies.get(auth_mod.COOKIE), cfg.get("session_secret", "")):
        return await call_next(request)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "sign_in"}, status_code=401)
    return RedirectResponse("/login", status_code=303)


def _set_session(response: Response, request: Request, secret: str):
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(auth_mod.COOKIE, auth_mod.session_token(secret), max_age=auth_mod.COOKIE_DAYS * 86400,
                        httponly=True, samesite="lax", secure=https, path="/")


@app.get("/login", response_class=HTMLResponse)
def login_page():
    if not config.load().get("password_hash"):
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(auth_mod.LOGIN_PAGE, headers={"Cache-Control": "no-store"})


@app.post("/api/login")
def login(request: Request, body: dict):
    cfg = config.load()
    if not cfg.get("password_hash"):
        return {"ok": True}
    who = request.client.host if request.client else "?"
    if throttle.locked_for(who):
        raise HTTPException(429, "locked")
    if not auth_mod.check_password(str((body or {}).get("password", "")), cfg["password_hash"]):
        time.sleep(auth_mod.FAIL_DELAY)
        throttle.failed(who)
        raise HTTPException(401, "wrong_password")
    throttle.succeeded(who)
    response = JSONResponse({"ok": True})
    _set_session(response, request, cfg["session_secret"])
    return response


@app.post("/api/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(auth_mod.COOKIE, path="/")
    return response


@app.post("/api/config/password")
def set_password(request: Request, body: dict):
    """{current, new}: set, change or (new empty) remove the password. The current one is needed
    whenever one is set. Every other browser is signed out; this one stays signed in."""
    body, cfg = body or {}, config.load()
    current, new = str(body.get("current", "")), str(body.get("new", ""))
    if cfg.get("password_hash") and not auth_mod.check_password(current, cfg["password_hash"]):
        time.sleep(auth_mod.FAIL_DELAY)
        raise HTTPException(403, "wrong_password")
    if new and len(new) < auth_mod.MIN_LENGTH:
        raise HTTPException(400, "too_short")
    import secrets
    secret = secrets.token_hex(32)
    config.save({"password_hash": auth_mod.hash_password(new) if new else "", "session_secret": secret if new else ""})
    response = JSONResponse({"has_password": bool(new)})
    if new:
        _set_session(response, request, secret)
    else:
        response.delete_cookie(auth_mod.COOKIE, path="/")
    return response


# ---------------------------------------------------------------- api

# Vendored CSS, JS, fonts, icons and i18n dictionaries (no CDN, works offline).
class FreshStatic(StaticFiles):
    """Static files the browser must re-check every time (a cheap 304 when unchanged).
    Without this a browser keeps old scripts for a while after an update and runs
    them against the new page."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", FreshStatic(directory=BASE_DIR / "static"), name="static")


_HTML_INCLUDE = re.compile(r"<!-- @include ([\w.-]+)((?:\s+\w+=[^\s>]+)*) -->\r?\n?")


def _render_partial(name: str) -> str:
    """Assemble build-free HTML partials from static/partials/ (ADR-0001)."""
    pdir = BASE_DIR / "static" / "partials"
    text = (pdir / name).read_text(encoding="utf-8")

    def repl(m):
        part = _render_partial(m.group(1))
        for kv in m.group(2).split():
            k, v = kv.split("=", 1)
            part = part.replace("{{" + k + "}}", v)
        return part

    return _HTML_INCLUDE.sub(repl, text)


@app.get("/", response_class=HTMLResponse)
def index():
    return _render_partial("shell.html")


# The old standalone pages now live inside the Settings drawer of the app shell.
@app.get("/about")
def about():
    return RedirectResponse("/#settings/about")


@app.get("/setup")
def setup_page():
    return RedirectResponse("/#settings")


@app.get("/api/status")
def api_status():
    cfg = config.load()
    return {
        "version": __version__,
        "device": (qwen_asr.loaded_device() if cfg.get("engine") == "qwen3" else pipeline._whisper_device)
                  or "not loaded yet",
        "ollama_model": summarizer.ollama_model(),
        "ai_provider": _ai_provider_public(cfg),
        "queue_size": jobs.qsize(),
        "engine": cfg["engine"],
        "gemini_model": cfg["gemini_model"],
    }


def _ai_provider_public(cfg: dict) -> dict | None:
    """Which model writes summaries and answers questions now (no keys)."""
    p = llm.provider(cfg)
    return {k: p[k] for k in ("kind", "model", "local")} if p else None


def _is_masked_key(value: str) -> bool:
    """The browser only ever sees a masked key; a value that still looks masked
    (or is the "set" placeholder) is that echo coming back, never a real key."""
    return "…" in value or "•" in value or value.strip().lower() == "set"


def _mask(key: str) -> str:
    return ("…" + key[-4:]) if len(key) > 8 else ("set" if key else "")


@app.get("/api/config")
def get_config():
    cfg = config.load()
    key = cfg.pop("gemini_api_key", "") or ""
    # Never send a key itself back: only whether one exists and its last 4 characters.
    cfg["has_key"] = bool(key)
    cfg["gemini_api_key_masked"] = _mask(key)
    ai_key = cfg.pop("ai_api_key", "") or ""
    cfg["has_ai_key"] = bool(ai_key)
    cfg["ai_api_key_masked"] = _mask(ai_key)
    cfg["ai_url_local"] = llm.is_local_url(cfg.get("ai_url", ""))
    cfg["has_password"] = bool(cfg.pop("password_hash", ""))
    cfg.pop("session_secret", None)
    return cfg


@app.post("/api/config")
def set_config(body: dict):
    allowed = {}
    if body.get("engine") in ("local", "qwen3", "gemini"):
        allowed["engine"] = body["engine"]
    if isinstance(body.get("gemini_model"), str) and body["gemini_model"].strip():
        allowed["gemini_model"] = body["gemini_model"].strip()
    if body.get("device") in ("auto", "cpu"):
        allowed["device"] = body["device"]
    if body.get("whisper_model") in ("large-v3", "medium", "small", "base"):
        allowed["whisper_model"] = body["whisper_model"]
    if body.get("qwen_asr_model") in qwen_asr.MODELS:
        allowed["qwen_asr_model"] = body["qwen_asr_model"]
    if body.get("diarizer") in ("standard", "nemotron"):
        allowed["diarizer"] = body["diarizer"]
    if isinstance(body.get("youtube_links"), bool):
        allowed["youtube_links"] = body["youtube_links"]
    if isinstance(body.get("remember_voices"), bool):
        allowed["remember_voices"] = body["remember_voices"]
    if body.get("default_language") in ("", "ms", "en"):
        allowed["default_language"] = body["default_language"]
    n = body.get("default_speakers")
    if isinstance(n, str) and n.strip().isdigit():
        n = int(n.strip())
    if isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 8:
        allowed["default_speakers"] = n
    # only overwrite a stored key if a new one was actually typed (not the masked echo)
    for field in ("gemini_api_key", "ai_api_key"):
        if isinstance(body.get(field), str):
            typed = body[field].strip()
            if typed and not _is_masked_key(typed):
                allowed[field] = typed
    if body.get("ai_api_key_clear") is True:
        allowed["ai_api_key"] = ""
    if isinstance(body.get("ai_enabled"), bool):
        allowed["ai_enabled"] = body["ai_enabled"]
    if isinstance(body.get("ai_url"), str):
        allowed["ai_url"] = llm.normalize_url(body["ai_url"])[:500]
    if isinstance(body.get("ai_model"), str):
        allowed["ai_model"] = body["ai_model"].strip()[:200]
    if body.get("summary_style") in (*summarizer.STYLES, "custom"):
        allowed["summary_style"] = body["summary_style"]
    watch_changed = False
    if isinstance(body.get("watch_folder"), str):
        folder = body["watch_folder"].strip()[:1000]
        watch_changed = folder != config.load().get("watch_folder", "")
        allowed["watch_folder"] = folder
    if isinstance(body.get("vocabulary"), str):
        allowed["vocabulary"] = body["vocabulary"][:6000]
    if isinstance(body.get("summary_prompt"), str):
        allowed["summary_prompt"] = body["summary_prompt"].strip()[:4000]
    config.save(allowed)
    if watch_changed:
        # a newly chosen folder: what is already in it stays put; only recordings saved from now on are taken
        watcher.mark_existing()
    return get_config()


@app.post("/api/config/test-gemini")
def test_gemini(body: dict = None):
    cfg = config.load()
    key = (body or {}).get("gemini_api_key", "").strip() or cfg.get("gemini_api_key", "")
    if not key:
        return {"ok": False, "message": "No API key entered"}
    return engines.test_key(key, cfg.get("gemini_model", "gemini-2.5-flash"))


@app.post("/api/config/test-ai")
def test_ai(body: dict = None):
    """Try your own AI endpoint. Uses what was typed, else what is saved."""
    body, cfg = body or {}, config.load()
    url = body.get("ai_url") if isinstance(body.get("ai_url"), str) and body["ai_url"].strip() else cfg.get("ai_url", "")
    model = body.get("ai_model") if isinstance(body.get("ai_model"), str) and body["ai_model"].strip() else cfg.get("ai_model", "")
    typed = body.get("ai_api_key", "")
    key = typed.strip() if isinstance(typed, str) and typed.strip() and not _is_masked_key(typed) else cfg.get("ai_api_key", "")
    return llm.test(url, key, model)


# venv paths differ per platform. These must follow the OS the instruction is
# FOR (the page lets you view either), not the OS the server happens to run on.
WIN_PY, WIN_PIP = r".venv\Scripts\python.exe", r".venv\Scripts\pip.exe"
LNX_PY, LNX_PIP = "./.venv/bin/python", "./.venv/bin/pip"


def _py(name: str = "") -> str:
    """The interpreter path for THIS machine (used in the AI prompt)."""
    return WIN_PY if os.name == "nt" else LNX_PY


# Per-check installation steps. Keyed by check id; each OS gets ordered steps.
# A step is {"do": human instruction, "cmd": command to run (optional)}.
def _fixes(cfg: dict) -> dict:
    wm = cfg.get("whisper_model", "large-v3")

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
                         "cmd": "curl.exe -L -o models\\seg.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"},
                        {"do": "Unpack it", "cmd": "tar -xjf models\\seg.tar.bz2 -C models"}],
            "linux": [{"do": "Download the speaker segmentation model into models/",
                       "cmd": "mkdir -p models && curl -L -o models/seg.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"},
                      {"do": "Unpack it", "cmd": "tar -xjf models/seg.tar.bz2 -C models && rm models/seg.tar.bz2"}],
        },
        "emb_model": {
            "windows": [{"do": "Download the voice-fingerprint model into models\\",
                         "cmd": "curl.exe -L -o models\\nemo_en_titanet_large.onnx https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_large.onnx"}],
            "linux": [{"do": "Download the voice-fingerprint model into models/",
                       "cmd": "mkdir -p models && curl -L -o models/nemo_en_titanet_large.onnx https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_large.onnx"}],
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
                                f"snapshot_download('{qwen_asr.hf_repo(cfg.get('qwen_asr_model') or qwen_asr.DEFAULT_MODEL)}')\""}],
            "linux": [{"do": "Download the Qwen3-ASR model",
                       "cmd": f'{LNX_PY} -c "from huggingface_hub import snapshot_download; '
                              f"snapshot_download('{qwen_asr.hf_repo(cfg.get('qwen_asr_model') or qwen_asr.DEFAULT_MODEL)}')\""}],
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


def _evaluate(cfg: dict) -> dict:
    """Run every setup check. Also what the installer re-runs after each step."""
    import platform
    import shutil as sh
    checks = []
    fixes = _fixes(cfg)
    osname = "windows" if os.name == "nt" else "linux"

    def add(cid, name, ok, detail, hint="", req="always"):
        # req: "always" = needed for any engine; "local" = only for the local
        # engine (+ the Re-detect speakers button); "optional" = nice to have
        # fix: BOTH OSes — the page lets you switch tabs to see either
        # auto: the installer can fix it unattended (see installer.py); otherwise manual steps only
        checks.append({"id": cid, "name": name, "ok": bool(ok), "detail": detail,
                       "hint": hint, "req": req, "auto": cid in installer_mod.STEP_IDS,
                       "fix": fixes.get(cid, {"windows": [], "linux": []})})

    pv = platform.python_version()
    add("python", "Python 3.10+", tuple(map(int, pv.split(".")[:2])) >= (3, 10), pv)
    add("core", "Web server packages", True,
        f"fastapi {__import__('fastapi').__version__}")

    ff = ffmpeg_tools.resolve_ffmpeg()
    add("ffmpeg", "ffmpeg (audio converter)", ff.path,
        f"{ff.source}: {ff.path}" if ff.path else
        "not found — required for every engine (pip install -r requirements.txt bundles it)")

    free_gb = sh.disk_usage(str(DATA_DIR)).free / 1e9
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
        add("cuda", "NVIDIA GPU (CUDA)", True, "CPU-only mode selected — GPU not used",
            req="optional")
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

    # Optional Qwen3-ASR engine: needed only while it is the chosen engine.
    q_ok = qwen_asr.native_available() or qwen_asr.package_available()
    add("qwen_asr_pkg", "Transformers + PyTorch (Qwen3-ASR engine)", q_ok,
        ("transformers " + __import__("transformers").__version__ if qwen_asr.native_available() else "qwen-asr package")
        if q_ok else "not installed",
        "" if q_ok else "Needs PyTorch and transformers 5.13 or newer", req="qwen3")
    qm = cfg.get("qwen_asr_model") or qwen_asr.DEFAULT_MODEL
    q_have = qwen_asr.model_present(qm)
    add("qwen_asr_model", f"Qwen3-ASR model '{qm.split('/')[-1]}'", q_have,
        str(qwen_asr.model_cache_dir(qm)) if q_have else "not downloaded yet", req="qwen3")

    # Optional Nemotron-3 speaker detection. Never "required", even while chosen:
    # a missing install just falls back to the standard diarizer, so it must not
    # lock Home. Settings -> Speakers offers the install.
    nemo_ok = nemo_diar.is_installed()
    add("nemo_toolkit", "NeMo + PyTorch (Nemotron-3 speakers)", nemo_ok,
        "installed" if nemo_ok else "not installed",
        "Optional, experimental — only needed for Nemotron-3 speaker detection", req="optional")
    add("nemotron_model", "Nemotron-3 speaker model", nemo_diar.model_present(),
        nemo_diar.MODEL_FILENAME if nemo_diar.model_present() else "not downloaded",
        req="optional")

    # Optional YouTube links. Same rule as Nemotron: never "required".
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
        "engine": cfg["engine"],
        "os": osname,
        "os_detail": f"{platform.system()} {platform.release()}",
        "compute": "gpu" if cuda["ok"] and cfg.get("device") != "cpu" else "cpu",
        "diarizer_gate": _diarizer_gate(),
    }


_gate_cache = None


def _diarizer_gate() -> dict:
    """Soft-gate verdict for Nemotron-3 on this PC (cached: the GPU does not change)."""
    global _gate_cache
    if _gate_cache is None:
        import sys
        gpu = nemo_diar.gpu_info()
        osname = "mac" if sys.platform == "darwin" else ("windows" if os.name == "nt" else "linux")
        _gate_cache = nemo_diar.gate(gpu["count"], gpu["vram_mb"], osname, gpu["driver"])
    return _gate_cache


# ---------------------------------------------------------------- updates

def _meeting_busy() -> bool:
    return runner.is_busy()


app_updater = updater_mod.Updater(BASE_DIR, busy=_meeting_busy)


@app.get("/api/version")
def api_version():
    """{version, install_type: git | zip-git | zip, can_update, reason}; reason says why not, in plain words."""
    return {**app_updater.version_info(), "version": __version__}


@app.get("/api/update/check")
def update_check(force: int = 0):
    """{current, latest, available, notes, url, checked_at, error?}. Cached for 6 hours; ?force=1 asks GitHub again.
    A network failure is an answer (error: "network"), never an HTTP error."""
    return app_updater.check(force=bool(force))


@app.post("/api/update/apply")
def update_apply():
    """Start the update in the background (409 with a reason when refused or already running)."""
    try:
        return app_updater.apply()
    except updater_mod.Refused as e:
        raise HTTPException(409, str(e))


@app.get("/api/update/status")
def update_status():
    return app_updater.status()


# One-click setup. The installer re-runs the checks after each step, so it is
# built around _evaluate; tests swap this for an Installer with fake steps.
setup_installer = installer_mod.Installer(
    steps=installer_mod.default_steps(),
    evaluate=lambda: _evaluate(config.load()),
)


@app.get("/api/setup/install")
def setup_install_state():
    """Cheap per-item install state, for polling: {running, order, items:{id:{state,message,progress}}}.
    state is pending | running | done | failed. The same object is embedded in GET /api/setup."""
    return setup_installer.snapshot()


@app.post("/api/setup/install")
def setup_install(body: dict = None):
    """Start the unattended install steps in ONE background thread.
    Body: {"ids": [...]} to pick items; omitted = every missing item the current engine needs.
    A request while a run is active is merged into it (started=false, merged=true)."""
    ids = (body or {}).get("ids")
    if ids is not None and not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
        raise HTTPException(400, "ids must be a list of check ids")
    try:
        return setup_installer.start(ids)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/setup")
def setup_check():
    cfg = config.load()
    out = _evaluate(cfg)
    out.update({
        "install": setup_installer.snapshot(),
        "python_exe": _py(""),
        "app_dir": str(BASE_DIR.resolve()),
        "architecture": {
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
                {"stage": "3 · Transcribe (text only)", "tech": config.load()["gemini_model"],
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
        },
    })
    return out


def create_meeting(src, filename: str, title: str = "", language: str = "", num_speakers: int = 0,
                   extra: dict | None = None) -> str:
    """Queue a new meeting from a recording. src is a readable binary file object."""
    mid = store.create_from_file(src, filename, title, language, num_speakers, extra)
    runner.enqueue("full", mid, None)
    return mid


def _add_watched(path: Path) -> str:
    """The watch folder found a finished recording: queue a copy with the default options."""
    cfg = config.load()
    with open(path, "rb") as src:
        return create_meeting(src, path.name, "", cfg.get("default_language", ""),
                              int(cfg.get("default_speakers") or 0), extra={"source": "watch"})


watcher = watch_mod.Watcher(lambda: config.load().get("watch_folder", ""), lambda: store.data_dir, _add_watched)


def _zip_response(dirs: list[Path], name: str, tasks: BackgroundTasks):
    path = backup_mod.temp_zip(dirs)
    tasks.add_task(path.unlink, missing_ok=True)   # gone once it has been sent
    return FileResponse(path, media_type="application/zip", filename=name)


@app.get("/api/meetings/{mid}/backup")
def backup_meeting(mid: str, tasks: BackgroundTasks):
    """One meeting as a zip: audio, transcript, summary and details."""
    meta = store.read_meta(mid)
    return _zip_response([store.meeting_dir(mid)], f"{exports_mod.safe_filename(meta['title'])}.noterecall.zip", tasks)


@app.get("/api/backup")
def backup_all(tasks: BackgroundTasks):
    """Every meeting in one zip (it can be large: the audio is included)."""
    stamp = datetime.now().strftime("%Y-%m-%d")
    return _zip_response(store.all_meeting_dirs(), f"NoteRecall backup {stamp}.zip", tasks)


@app.post("/api/restore")
async def restore_backup(file: UploadFile = File(...)):
    """Add the meetings in a backup zip. Existing meetings are never overwritten."""
    fd, name = backup_mod.tempfile.mkstemp(prefix="noterecall-restore-", suffix=".zip")
    os.close(fd)
    tmp = Path(name)
    try:
        with open(tmp, "wb") as out:
            shutil.copyfileobj(file.file, out)

        def queued(mid, meta):
            if meta.get("status") == "queued":
                runner.enqueue("full", mid, None)
        try:
            ids = backup_mod.restore(tmp, store.data_dir, new_meeting_id, queued)
        except backup_mod.RestoreError as e:
            raise HTTPException(400, e.code)
        return {"restored": ids}
    finally:
        tmp.unlink(missing_ok=True)


@app.get("/api/watch")
def watch_status():
    st = watch_mod.folder_status(config.load().get("watch_folder", ""))
    return {**st, "last_scan": watcher.last_scan, "last_added": watcher.last_added,
            "error": watcher.last_error, "every": watch_mod.SCAN_SECONDS}


@app.post("/api/meetings")
async def upload(file: UploadFile = File(...), title: str = Form(""),
                 language: str = Form(""), num_speakers: int = Form(0)):
    return {"id": create_meeting(file.file, file.filename, title, language, num_speakers)}


@app.post("/api/meetings/link")
def add_link(body: dict):
    """A meeting from a YouTube link: {url, title?, language?, num_speakers?}.
    Refusals carry a code in `detail`: link_off (403), link_bad_link (400), link_not_installed (409)."""
    if not config.load().get("youtube_links"):
        raise HTTPException(403, "link_off")
    url = linkfetch.video_url(body.get("url"))
    if not url:
        raise HTTPException(400, "link_bad_link")
    if not linkfetch.available():
        raise HTTPException(409, "link_not_installed")
    title = body.get("title") if isinstance(body.get("title"), str) else ""
    language = body.get("language") or ""
    n = body.get("num_speakers")
    n = n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0
    mid = store.create_from_link(url, title, language, n)
    runner.enqueue("full", mid, None)
    return {"id": mid}


@app.get("/api/meetings")
def list_meetings():
    return store.list_meetings(runner.live_status)


@app.get("/api/voices")
def list_voices():
    """The named voices remembered for recognition (names and counts only)."""
    return [{"name": p["name"], "count": p.get("count", 1), "updated": p.get("updated", "")}
            for p in sorted(voices_mod.load_library(store.data_dir), key=lambda p: p["name"].lower())]


@app.delete("/api/voices")
def forget_all_voices():
    return {"forgotten": voices_mod.forget(store.data_dir)}


@app.delete("/api/voices/{name}")
def forget_voice(name: str):
    return {"forgotten": voices_mod.forget(store.data_dir, name)}


@app.get("/api/tags")
def list_tags():
    """Every tag in use, most used first, with how many meetings carry it."""
    return store.list_tags()


@app.get("/api/search")
def search_meetings(q: str = ""):
    """Everything said in every finished meeting that contains `q` (ignoring case)."""
    return search_mod.find(store.data_dir, q)


@app.get("/api/meetings/{mid}/live")
def get_live_lines(mid: str, after: int = 0):
    """Lines produced so far while a recording is being transcribed, from `after` on."""
    return runner.get_live_lines(mid, after)


@app.get("/api/meetings/{mid}")
def get_meeting(mid: str):
    return store.get_meeting(mid, runner.live_status)


# ---------------------------------------------------------------- record while transcribing

def _live_session(mid: str):
    session = runner.get_live_session(mid)
    if session is None:
        raise HTTPException(404, "This recording is not in progress.")
    return session


@app.post("/api/live")
def live_start(body: dict = None):
    """Start a recording that is transcribed as it arrives."""
    return runner.live_start(body)


@app.post("/api/live/{mid}/audio")
async def live_audio(mid: str, request: Request, offset: int = 0):
    session = _live_session(mid)
    data = await request.body()
    if len(data) > job_runner.MAX_LIVE_BODY:
        raise HTTPException(413, "Too much audio in one request.")
    try:
        received = session.add(max(0, offset), data)
    except RuntimeError:
        raise HTTPException(409, "This recording has stopped.")
    return {"received": received}


@app.get("/api/live/{mid}")
def live_view(mid: str, after: int = 0):
    """The draft so far, or from live.json after the recording ends."""
    view = runner.live_view(mid, after)
    if view is None:
        raise HTTPException(404, "No live transcript for this meeting.")
    return view


@app.post("/api/live/{mid}/finish")
def live_finish(mid: str):
    _live_session(mid).finish()
    return {"ok": True}


@app.post("/api/live/{mid}/cancel")
def live_cancel(mid: str):
    runner.live_cancel(mid)
    return {"ok": True}


@app.get("/api/meetings/{mid}/compare")
def compare_meeting(mid: str):
    """The live draft beside the transcript made from the whole recording (compare.py)."""
    d = store.meeting_dir(mid)
    draft = live_mod.read_draft(d)
    if draft is None:
        raise HTTPException(404, "No live transcript for this meeting.")
    corrected = corrections.has_backup(d)
    segments = corrections.read_backup(d)["segments"] if corrected else store.read_transcript(mid)
    out = compare_mod.compare(draft["lines"], segments)
    out.update(complete=draft.get("complete", True), error=draft.get("error", ""), corrected=corrected)
    return out


@app.get("/api/meetings/{mid}/audio")
def get_audio(mid: str):
    return FileResponse(store.audio_path(mid))


@app.patch("/api/meetings/{mid}")
def patch_meeting(mid: str, body: dict):
    return store.patch_meeting(mid, body)


# ---------------------------------------------------------------- corrections

def _correct(mid: str, change):
    try:
        return store.apply_correction(mid, change, runner.is_busy)
    except corrections.CorrectionError as e:
        raise HTTPException(400, str(e))


@app.patch("/api/meetings/{mid}/segments/{index}")
def correct_segment(mid: str, index: int, body: dict):
    """Correct one line: text, restore, or speaker assignment."""
    def change(segments, meta):
        seg = corrections.locate(segments, index, body.get("start"))
        changed = []
        if body.get("restore"):
            if corrections.restore_text(seg):
                changed.append(index)
        elif "text" in body:
            if corrections.set_text(seg, body["text"]):
                changed.append(index)
        if "speaker" in body:
            changed += corrections.set_speaker(segments, index, body["speaker"], bool(body.get("turn")))
        return sorted(set(changed)), None
    return _correct(mid, change)


@app.delete("/api/meetings/{mid}/segments/{index}")
def delete_segment(mid: str, index: int, start: float | None = None):
    """Remove one line."""
    def change(segments, meta):
        corrections.locate(segments, index, start)
        del segments[index]
        return [], index
    return _correct(mid, change)


@app.post("/api/meetings/{mid}/speakers/merge")
def merge_speakers(mid: str, body: dict):
    """Body: {"from": N, "into": M}. Everything N said becomes M's."""
    def change(segments, meta):
        return corrections.merge_speakers(
            segments, meta["speaker_names"], body.get("from"), body.get("into")), None
    return _correct(mid, change)


@app.post("/api/meetings/{mid}/corrections/discard")
def discard_corrections(mid: str):
    """Put the transcript back as the pipeline wrote it and forget every correction."""
    try:
        return store.discard_corrections(mid, runner.is_busy, runner.live_status)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except OSError as e:
        raise HTTPException(500, f"the saved original cannot be read: {e}")


@app.post("/api/meetings/{mid}/retranscribe")
def retranscribe(mid: str):
    """Re-run the whole pipeline on the stored audio, using the configured engine."""
    return runner.retranscribe(mid)


@app.post("/api/meetings/{mid}/rediarize")
def rediarize(mid: str, num_speakers: int = 0):
    """Re-run speaker detection only (keeps the transcript text)."""
    try:
        return runner.rediarize(mid, num_speakers)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/meetings/{mid}/resummarize")
def resummarize(mid: str, body: dict = None):
    """Write the summary again."""
    try:
        return store.resummarize(mid, style=(body or {}).get("style"))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/meetings/{mid}/ask")
def ask_meeting(mid: str, body: dict):
    """Answer a question from this meeting's transcript. 409 when no AI model is set up."""
    meta = store.read_meta(mid)
    segments = store.read_transcript(mid)
    if not segments:
        raise HTTPException(400, "no transcript yet")
    try:
        return ask_mod.ask(str((body or {}).get("question", "")), segments,
                           meta.get("speaker_names", {}), (body or {}).get("history") or [])
    except ValueError:
        raise HTTPException(400, "empty question")
    except LookupError:
        raise HTTPException(409, "no_model")
    except Exception as e:
        raise HTTPException(502, f"model_failed: {str(e)[:300]}")


@app.delete("/api/meetings/{mid}")
def delete_meeting(mid: str):
    runner.delete_or_cancel(mid)
    return {"ok": True}


@app.get("/api/meetings/{mid}/export")
def export(mid: str, format: str = "txt", lang: str = "en", print: int = 0):
    meta = store.read_meta(mid)
    body, media_type, headers = exports_mod.render(
        format, meta, store.read_transcript(mid), store.read_summary(mid),
        lambda spk: speaker_label(meta, spk), lang=lang, auto_print=bool(print),
    )
    return Response(content=body, media_type=media_type, headers=headers)


if __name__ == "__main__":
    # HOST=0.0.0.0 to expose it on a LAN / Linux server
    import port as port_mod
    host = os.environ.get("HOST", "127.0.0.1")
    wanted = int(os.environ.get("PORT") or port_mod.DEFAULT_PORT)
    port = port_mod.pick(host, wanted)   # taken (another program, or NoteRecall already running)? next one up
    if port != wanted:
        print(f"Port {wanted} is in use; using {port} instead.")
    print(f"NoteRecall -> http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="warning")
