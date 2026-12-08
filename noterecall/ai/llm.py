"""One way to ask a language model for text, whoever serves it.

Order of choice:
  1. Your own model (Settings -> Summary -> Your AI model): any server that speaks
     the OpenAI-compatible chat API — OpenAI, OpenRouter, Groq, DeepSeek, LM Studio,
     vLLM, or Ollama's own /v1. Off until you turn it on.
  2. A local Ollama model, if one is running.
  3. None: callers fall back to something that needs no model (the extractive summary).

The custom endpoint can send the transcript off this machine; `is_local_url` lets the
interface say so plainly when it does.
"""

import re
from urllib.parse import urlparse

import requests

from noterecall.system import config

OLLAMA_URL = "http://localhost:11434"
# tried in order; first one that exists locally is used
PREFERRED_OLLAMA = ["qwen2.5:7b", "qwen2.5:3b", "llama3.2", "llama3.1", "gemma2", "mistral"]

# How much transcript text fits in one request. Hosted models take far more than a
# small local one with an 8k context.
CUSTOM_CHARS = 120_000
OLLAMA_CHARS = 24_000

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def normalize_url(url: str) -> str:
    """Base URL of an OpenAI-compatible server: no trailing slash, and no
    /chat/completions if it was pasted with the whole path."""
    url = (url or "").strip().rstrip("/")
    for tail in ("/chat/completions", "/completions"):
        if url.endswith(tail):
            url = url[: -len(tail)]
    return url.rstrip("/")


def is_local_url(url: str) -> bool:
    """True when the endpoint is on this machine or the local network, so nothing
    leaves it. Anything we cannot parse counts as remote."""
    try:
        host = (urlparse(normalize_url(url)).hostname or "").lower()
    except ValueError:
        return False
    if not host:
        return False
    if host in LOCAL_HOSTS or host.endswith(".localhost") or host.endswith(".local"):
        return True
    parts = host.split(".")
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        a, b = int(parts[0]), int(parts[1])
        return a == 10 or a == 127 or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)
    return False


def custom_ready(cfg: dict) -> bool:
    return bool(cfg.get("ai_enabled") and normalize_url(cfg.get("ai_url", "")) and (cfg.get("ai_model") or "").strip())


def ollama_model() -> str | None:
    """Name of a usable local Ollama model, or None."""
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
        names = [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return None
    if not names:
        return None
    for pref in PREFERRED_OLLAMA:
        for n in names:
            if n.startswith(pref):
                return n
    return names[0]


class ContextTooLong(RuntimeError):
    """The model's context window is smaller than the request. n_ctx / n_prompt are tokens
    (None when the server did not say); sent is the characters of text that were sent."""

    def __init__(self, message: str, n_ctx: int | None, n_prompt: int | None, sent: int):
        super().__init__(message)
        self.n_ctx, self.n_prompt, self.sent = n_ctx, n_prompt, sent


_CTX_NUMBERS = (
    re.compile(r'\\?"n_ctx\\?"\s*:\s*(\d+)'),                                   # llama.cpp, LM Studio
    re.compile(r"context (?:size|length|window)[^0-9]{0,40}?(\d{3,7})", re.I),  # "... (16384 tokens)"
    re.compile(r"maximum context length is (\d+)", re.I),                     # OpenAI, vLLM
)
_PROMPT_NUMBERS = (
    re.compile(r'\\?"n_prompt_tokens\\?"\s*:\s*(\d+)'),
    re.compile(r"request \((\d+) tokens\)", re.I),
    re.compile(r"resulted in (\d+) tokens", re.I),
    re.compile(r"you requested (\d+) tokens", re.I),
)


def context_error(text: str) -> tuple[int | None, int | None] | None:
    """(n_ctx, n_prompt) when an error says the request did not fit the context window, else None."""
    low = (text or "").lower()
    if not ("context" in low and any(w in low for w in ("exceed", "too long", "maximum context", "context size",
                                                        "context length", "context window"))):
        return None

    def first(patterns):
        for pat in patterns:
            m = pat.search(text)
            if m:
                return int(m.group(1))
        return None
    return first(_CTX_NUMBERS), first(_PROMPT_NUMBERS)


# What each model's window turned out to fit, learned from its own "too long" errors, so the next
# summary or question is cut to size straight away. {(url, model): characters}
_learned: dict = {}
REPLY_TOKENS = 2048     # kept free in the window for the model's answer


def learn_limit(p: dict, e: ContextTooLong) -> int:
    """Characters of transcript that fit this model, worked out from its error, and remembered."""
    per_token = (e.sent / e.n_prompt) if e.n_prompt else 3.0
    per_token = min(max(per_token, 1.5), 6.0)
    if e.n_ctx:
        room = e.n_ctx - min(REPLY_TOKENS, e.n_ctx // 4) - 600     # 600: the instructions around the text
        chars = int(max(room, 500) * per_token * 0.9)
    else:
        chars = int(e.sent * 0.6)                                   # no numbers: try much smaller
    chars = max(2000, min(chars, p.get("chars", CUSTOM_CHARS) - 1))
    _learned[(p.get("url"), p.get("model"))] = chars
    return chars


def provider(cfg: dict | None = None) -> dict | None:
    """Which model would answer now: {"kind": "custom"|"ollama", "model", "chars", "local"},
    or None when there is none."""
    cfg = cfg if cfg is not None else config.load()
    if custom_ready(cfg):
        url = normalize_url(cfg["ai_url"])
        model = cfg["ai_model"].strip()
        return {"kind": "custom", "model": model, "url": url,
                "chars": _learned.get((url, model), CUSTOM_CHARS), "local": is_local_url(url)}
    om = ollama_model()
    if om:
        return {"kind": "ollama", "model": om, "chars": OLLAMA_CHARS, "local": True}
    return None


def engine_name(p: dict) -> str:
    """The label stored with what a model wrote, e.g. "custom:gpt-4o-mini"."""
    return f"{p['kind']}:{p['model']}"


def _custom_chat(url: str, key: str, model: str, messages: list[dict],
                 temperature: float, timeout: float) -> str:
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    r = requests.post(f"{normalize_url(url)}/chat/completions", headers=headers, timeout=timeout,
                      json={"model": model, "messages": messages, "temperature": temperature})
    if r.status_code != 200:
        limit = context_error(r.text)
        if limit:
            raise ContextTooLong(f"HTTP {r.status_code}: {r.text[:300]}", *limit,
                                 sent=sum(len(str(m.get("content", ""))) for m in messages))
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    try:
        return r.json()["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError, ValueError):
        raise RuntimeError(f"Unexpected response: {r.text[:300]}")


def _ollama_chat(model: str, messages: list[dict], temperature: float, timeout: float) -> str:
    r = requests.post(f"{OLLAMA_URL}/api/chat", timeout=timeout,
                      json={"model": model, "messages": messages, "stream": False,
                            "options": {"temperature": temperature, "num_ctx": 8192}})
    r.raise_for_status()
    return r.json()["message"]["content"]


def chat(messages: list[dict], p: dict | None = None, temperature: float = 0.3,
         timeout: float = 600) -> str:
    """Send chat messages to the chosen model (provider() if p is None) and return its text.
    Raises RuntimeError when there is no model or the call fails."""
    cfg = config.load()
    p = p or provider(cfg)
    if not p:
        raise RuntimeError("no language model available")
    if p["kind"] == "custom":
        return _custom_chat(p["url"], cfg.get("ai_api_key", ""), p["model"], messages, temperature, timeout)
    return _ollama_chat(p["model"], messages, temperature, timeout)


def test(url: str, key: str, model: str) -> dict:
    """Try the endpoint with a one-word request. {"ok", "message"}."""
    url = normalize_url(url)
    if not url:
        return {"ok": False, "message": "No URL entered"}
    if not url.startswith(("http://", "https://")):
        return {"ok": False, "message": "The URL must start with http:// or https://"}
    if not (model or "").strip():
        return {"ok": False, "message": "No model name entered"}
    try:
        _custom_chat(url, key, model.strip(), [{"role": "user", "content": "Reply with the word OK."}],
                     0, 60)
        return {"ok": True, "message": ""}
    except requests.RequestException as e:
        return {"ok": False, "message": f"Could not reach {url}: {type(e).__name__}"}
    except RuntimeError as e:
        return {"ok": False, "message": str(e)}
