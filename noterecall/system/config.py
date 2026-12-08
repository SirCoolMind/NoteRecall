"""Deep configuration module stored in config.json next to the app.

Owns schema defaults, validation/coercion, masked-key echo protection,
secret-safe public projection, and Windows-safe atomic writes.
"""

import json
import os
import time
from pathlib import Path

from noterecall import ROOT_DIR

CONFIG_PATH = ROOT_DIR / "config.json"

ENGINES = ("local", "qwen3", "gemini")
DEVICES = ("auto", "cpu")
WHISPER_MODELS = ("large-v3", "medium", "small", "base")
DIARIZERS = ("standard", "nemotron")
LANGUAGES = ("", "ms", "en")

DEFAULTS = {
    "engine": "local",          # "local" (Whisper on this PC), "qwen3" (Qwen3-ASR on this PC) or "gemini" (Google API)
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash",
    "device": "auto",           # "auto" = NVIDIA GPU if available else CPU; "cpu" = force CPU
    "whisper_model": "large-v3",  # large-v3 | medium | small | base
    "qwen_asr_model": "Qwen/Qwen3-ASR-1.7B",  # or "Qwen/Qwen3-ASR-0.6B" (engine "qwen3", see qwen_asr.py)
    "default_language": "",     # upload default: "" = Auto, "ms" or "en"
    "default_speakers": 0,      # upload default: 0 = Auto, otherwise the speaker count
    "diarizer": "standard",     # "standard" (sherpa-onnx) or "nemotron" (experimental, see nemo_diar.py)
    "youtube_links": False,     # optional: add a recording from a YouTube link (see linkfetch.py)
    # Your own AI model for summaries and questions (OpenAI-compatible API; see llm.py). Off by default.
    "ai_enabled": False,
    "ai_url": "",               # e.g. https://api.openai.com/v1 or http://localhost:11434/v1
    "ai_api_key": "",
    "ai_model": "",
    "summary_style": "standard",  # standard | minutes | brief | actions | custom (see summarizer.STYLES)
    "summary_prompt": "",       # your own instructions, used when summary_style is "custom"
    "vocabulary": "",           # names and terms to spell your way, one per line (see vocabulary.py)
    "watch_folder": "",         # recordings saved here are queued by themselves ("" = off; see watch.py)
    "remember_voices": False,   # recognise named speakers in later meetings (voices.py). Opt-in.
    # Optional password (see auth.py). Delete "password_hash" to turn it off if it is forgotten.
    "password_hash": "",
    "session_secret": "",
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save(cfg: dict):
    full = load()
    full.update({k: v for k, v in cfg.items() if k in DEFAULTS})
    data = json.dumps(full, indent=1)
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(data, encoding="utf-8")
    for _ in range(25):
        try:
            os.replace(tmp, CONFIG_PATH)
            return
        except PermissionError:
            time.sleep(0.02)
    tmp.unlink(missing_ok=True)
    CONFIG_PATH.write_text(data, encoding="utf-8")


def is_masked_key(value: str) -> bool:
    """The browser only ever sees a masked key; a value that still looks masked
    (or is the 'set' placeholder) is that echo coming back, never a real key."""
    return "…" in value or "•" in value or value.strip().lower() == "set"


def mask_secret(key: str) -> str:
    return ("…" + key[-4:]) if len(key) > 8 else ("set" if key else "")


def resolve_secret(body: dict | None, field: str, cfg: dict | None = None) -> str:
    """Return a newly typed real secret from body, else the stored secret."""
    cfg = cfg if cfg is not None else load()
    typed = (body or {}).get(field, "")
    if isinstance(typed, str) and typed.strip() and not is_masked_key(typed):
        return typed.strip()
    return cfg.get(field, "") or ""


def public_view() -> dict:
    """Config safe to return to the browser: secrets stripped and masked."""
    from noterecall.ai import llm
    cfg = load()
    key = cfg.pop("gemini_api_key", "") or ""
    cfg["has_key"] = bool(key)
    cfg["gemini_api_key_masked"] = mask_secret(key)
    ai_key = cfg.pop("ai_api_key", "") or ""
    cfg["has_ai_key"] = bool(ai_key)
    cfg["ai_api_key_masked"] = mask_secret(ai_key)
    cfg["ai_url_local"] = llm.is_local_url(cfg.get("ai_url", ""))
    cfg["has_password"] = bool(cfg.pop("password_hash", ""))
    cfg.pop("session_secret", None)
    return cfg


def update(body: dict) -> tuple[dict, bool]:
    """Validate and persist a settings patch. Returns (public_view, watch_folder_changed)."""
    from noterecall.ai import llm
    from noterecall.pipeline import qwen_asr
    from noterecall.ai import summarizer

    allowed = {}
    if body.get("engine") in ENGINES:
        allowed["engine"] = body["engine"]
    if isinstance(body.get("gemini_model"), str) and body["gemini_model"].strip():
        allowed["gemini_model"] = body["gemini_model"].strip()
    if body.get("device") in DEVICES:
        allowed["device"] = body["device"]
    if body.get("whisper_model") in WHISPER_MODELS:
        allowed["whisper_model"] = body["whisper_model"]
    if body.get("qwen_asr_model") in qwen_asr.MODELS:
        allowed["qwen_asr_model"] = body["qwen_asr_model"]
    if body.get("diarizer") in DIARIZERS:
        allowed["diarizer"] = body["diarizer"]
    if isinstance(body.get("youtube_links"), bool):
        allowed["youtube_links"] = body["youtube_links"]
    if isinstance(body.get("remember_voices"), bool):
        allowed["remember_voices"] = body["remember_voices"]
    if body.get("default_language") in LANGUAGES:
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
            if typed and not is_masked_key(typed):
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
        watch_changed = folder != load().get("watch_folder", "")
        allowed["watch_folder"] = folder
    if isinstance(body.get("vocabulary"), str):
        allowed["vocabulary"] = body["vocabulary"][:6000]
    if isinstance(body.get("summary_prompt"), str):
        allowed["summary_prompt"] = body["summary_prompt"].strip()[:4000]

    save(allowed)
    return public_view(), watch_changed
