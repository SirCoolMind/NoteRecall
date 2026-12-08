"""App configuration stored in config.json next to the app."""

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.json"

DEFAULTS = {
    "engine": "local",          # "local" (Whisper on this PC) or "gemini" (Google API)
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash",
    "device": "auto",           # "auto" = NVIDIA GPU if available else CPU; "cpu" = force CPU
    "whisper_model": "large-v3",  # large-v3 | medium | small | base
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
    CONFIG_PATH.write_text(json.dumps(full, indent=1), encoding="utf-8")
