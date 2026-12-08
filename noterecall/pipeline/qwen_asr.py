"""Optional local speech-to-text with Qwen3-ASR (config engine = "qwen3").

Whisper stays the default; this is a second local engine. It runs on Transformers' own
Qwen3-ASR support (transformers >= 5.13, the "-hf" checkpoints), which shares the environment
with Nemotron's NeMo. The separate `qwen-asr` package pins transformers 4.57 and would break
NeMo, so it is only used if it happens to be installed and Transformers lacks the model.

Qwen3-ASR gives text without timestamps (its forced aligner does not cover Malay), so timing
comes from here: voice activity marks where speech is, speech is grouped into chunks of at most
MAX_CHUNK seconds (which also keeps memory bounded on a two-hour meeting), each chunk is
transcribed, and its sentences are laid across the chunk's speech in proportion to their length.
The result has the same shape as pipeline.transcribe, so speaker detection works unchanged.
"""

import gc
import re
import sys
import threading

import numpy as np

SR = 16000
MODELS = ("Qwen/Qwen3-ASR-1.7B", "Qwen/Qwen3-ASR-0.6B")
DEFAULT_MODEL = MODELS[0]
MAX_CHUNK = 20.0      # seconds of audio per request
JOIN_GAP = 1.0        # speech regions closer than this are one chunk
PAD = 0.2             # seconds kept around each chunk, so first and last sounds are whole
MAX_NEW_TOKENS = 448  # ~20 s of fast speech
LANG_NAMES = {"ms": "Malay", "en": "English"}
_NAME_TO_CODE = {"malay": "ms", "english": "en", "indonesian": "id", "chinese": "zh"}

_lock = threading.RLock()
_loaded = None        # {"key": (model, device), "device": "cuda"|"cpu", "run": fn(audios, languages, prompt)}


# ---------------------------------------------------------------- availability

def hf_repo(model: str) -> str:
    """The Transformers-native checkpoint for a model name from the config."""
    model = model if model in MODELS else DEFAULT_MODEL
    return model + "-hf"


def native_available() -> bool:
    """Transformers with Qwen3-ASR built in (5.13+) and PyTorch."""
    try:
        import importlib.util
        if importlib.util.find_spec("torch") is None:
            return False
        import transformers
        return hasattr(transformers, "Qwen3ASRForConditionalGeneration")
    except Exception:
        return False


def package_available() -> bool:
    try:
        import importlib.util
        return importlib.util.find_spec("qwen_asr") is not None
    except (ImportError, ValueError):
        return False


def is_installed() -> bool:
    return native_available() or package_available()


def model_cache_dir(model: str):
    from noterecall.system import installer
    return installer.hf_cache_dir(hf_repo(model))


def model_present(model: str) -> bool:
    """Downloaded in full: a snapshot with its weights, not just a started download."""
    snaps = model_cache_dir(model) / "snapshots"
    return snaps.is_dir() and any(snaps.glob("*/*.safetensors"))


def language_name(code: str | None) -> str | None:
    return LANG_NAMES.get(code or "") if code else None


def language_code(name: str | None) -> str | None:
    """"Malay" -> "ms"; an unknown name is kept, lower-cased; None stays None."""
    if not name:
        return None
    low = str(name).strip().lower()
    if low in ("none", ""):
        return None
    return _NAME_TO_CODE.get(low, low)


# ---------------------------------------------------------------- loading

def _pick_device(setting: str) -> str:
    if setting == "cpu":
        return "cpu"
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def _load_native(model: str, device: str):
    import torch
    from transformers import AutoProcessor, Qwen3ASRForConditionalGeneration
    repo = hf_repo(model)
    dtype = torch.bfloat16 if device == "cuda" else torch.float32
    processor = AutoProcessor.from_pretrained(repo)
    net = Qwen3ASRForConditionalGeneration.from_pretrained(repo, dtype=dtype).to(device).eval()

    def run(audios, languages, prompt):
        inputs = processor.apply_transcription_request(
            audio=list(audios), language=list(languages), prompt=[prompt] * len(audios) if prompt else None)
        inputs = inputs.to(net.device, net.dtype)
        with torch.inference_mode():
            out = net.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        new = out[:, inputs["input_ids"].shape[1]:]
        parsed = [processor.decode(row, return_format="parsed") for row in new]
        # a forced language is in the prompt, not the output
        return [(p.get("transcription") or "", p.get("language") or forced)
                for p, forced in zip(parsed, languages)]
    return run


def _load_package(model: str, device: str):
    import torch
    from noterecall.pipeline.qwen_asr import Qwen3ASRModel
    net = Qwen3ASRModel.from_pretrained(
        model, dtype=torch.bfloat16 if device == "cuda" else torch.float32,
        device_map="cuda:0" if device == "cuda" else "cpu",
        max_inference_batch_size=4, max_new_tokens=MAX_NEW_TOKENS)

    def run(audios, languages, prompt):
        kw = {"context": [prompt or ""] * len(audios)} if prompt else {}
        res = net.transcribe(audio=[(a, SR) for a in audios], language=[language_name(x) for x in languages], **kw)
        return [(r.text or "", r.language or forced) for r, forced in zip(res, languages)]
    return run


def load():
    """The model for the configured size and device, loaded once and kept."""
    global _loaded
    from noterecall.system import config
    cfg = config.load()
    model = cfg.get("qwen_asr_model") or DEFAULT_MODEL
    device = _pick_device(cfg.get("device") or "auto")
    key = (model, device)
    with _lock:
        if _loaded is not None and _loaded["key"] == key:
            return _loaded
        unload()
        if device == "cuda":     # one model on the graphics card at a time
            from noterecall.pipeline import nemo_diar
            from noterecall.pipeline import pipeline
            nemo_diar.unload(gpu_only=True)
            pipeline._release_whisper_gpu()
        if native_available():
            run = _load_native(model, device)
        elif package_available():
            run = _load_package(model, device)
        else:
            raise RuntimeError("Qwen3-ASR is not installed (Settings → Transcription → Qwen3-ASR → Install)")
        _loaded = {"key": key, "device": device, "run": run}
        return _loaded


def loaded_device() -> str | None:
    return f"{_loaded['device']} ({_loaded['key'][0].split('/')[-1]})" if _loaded else None


def unload(gpu_only: bool = False) -> bool:
    """Drop the model and give its memory back (before Nemotron, or Whisper on the GPU).
    It loads again by itself on the next transcription. True if one was loaded."""
    global _loaded
    with _lock:
        if _loaded is None or (gpu_only and _loaded["device"] != "cuda"):
            return False
        _loaded = None
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()
    return True


# ---------------------------------------------------------------- where the speech is

def speech_regions(audio: np.ndarray) -> list[tuple[float, float]]:
    """[(start, end)] seconds of speech. Silero VAD (bundled with faster-whisper) when present,
    with the same settings as the Whisper path; otherwise a loudness gate."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        opts = VadOptions(threshold=0.35, min_silence_duration_ms=700, speech_pad_ms=200)
        return [(t["start"] / SR, t["end"] / SR) for t in get_speech_timestamps(audio, opts)]
    except ImportError:
        return energy_regions(audio)


def energy_regions(audio: np.ndarray, frame: float = 0.03, min_silence: float = 0.7) -> list[tuple[float, float]]:
    n = int(frame * SR)
    if len(audio) < n:
        return []
    frames = audio[: len(audio) // n * n].reshape(-1, n)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    gate = max(0.01, float(np.percentile(rms, 30)) * 2.5)
    loud = rms > gate
    regions, start, quiet = [], None, 0
    need = int(min_silence / frame)
    for i, on in enumerate(loud):
        if on:
            start = i if start is None else start
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet >= need:
                regions.append((start * frame, (i - quiet + 1) * frame))
                start, quiet = None, 0
    if start is not None:
        regions.append((start * frame, (len(loud) - quiet) * frame))
    return regions


def plan_chunks(regions: list[tuple[float, float]], max_chunk: float = MAX_CHUNK,
                join_gap: float = JOIN_GAP) -> list[tuple[float, float, list]]:
    """Group speech regions into chunks of at most max_chunk seconds: [(start, end, regions)].
    Regions longer than a chunk are split into equal parts."""
    pieces = []
    for a, b in regions:
        if b - a <= max_chunk:
            pieces.append((a, b))
            continue
        n = int(np.ceil((b - a) / max_chunk))
        step = (b - a) / n
        pieces += [(a + k * step, a + (k + 1) * step) for k in range(n)]
    chunks = []
    for a, b in pieces:
        if chunks:
            s, e, regs = chunks[-1]
            if a - e <= join_gap and b - s <= max_chunk:
                chunks[-1] = (s, b, regs + [(a, b)])
                continue
        chunks.append((a, b, [(a, b)]))
    return chunks


# ---------------------------------------------------------------- text onto the timeline

_SENTENCE = re.compile(r"(?<=[.!?。！？])\s+")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(text.strip()) if s.strip()]


def lay_out(text: str, regions: list[tuple[float, float]]) -> list[dict]:
    """Sentences of one chunk spread over its speech regions by length: [{start, end, text}]."""
    parts = sentences(text)
    total = sum(b - a for a, b in regions)
    if not parts or total <= 0:
        return []
    weights = [max(len(p), 1) for p in parts]
    scale = total / sum(weights)

    def at(offset):       # seconds of speech into the chunk -> time on the recording
        for a, b in regions:
            if offset <= b - a:
                return a + offset
            offset -= b - a
        return regions[-1][1]

    out, done = [], 0.0
    for p, w in zip(parts, weights):
        start, done = at(done), done + w * scale
        out.append({"start": round(start, 2), "end": round(at(min(done, total)), 2), "text": p, "speaker": -1})
    return out


# ---------------------------------------------------------------- transcription

def batch_size(device: str) -> int:
    return 4 if device == "cuda" else 1


def transcribe(audio: np.ndarray, language: str | None, progress_cb=None, line_cb=None):
    """Same contract as pipeline.transcribe: 16 kHz mono float32 in;
    (segments [{start, end, text, speaker: -1}], detected language code, duration) out."""
    from noterecall.system import config
    from noterecall.pipeline import vocabulary
    duration = len(audio) / SR or 1.0
    model = load()
    prompt = vocabulary.hint(config.load().get("vocabulary", "")) or None
    forced = language if language in LANG_NAMES else None
    chunks = plan_chunks(speech_regions(audio))
    size = batch_size(model["device"])
    segments, spoken = [], {}
    for i in range(0, len(chunks), size):
        group = chunks[i:i + size]
        clips = [audio[max(0, int((s - PAD) * SR)): int((e + PAD) * SR)] for s, e, _ in group]
        with _lock:
            results = model["run"](clips, [forced] * len(clips), prompt)
        for (s, e, regs), (text, lang) in zip(group, results):
            text = (text or "").strip()
            if not text:
                continue
            code = language_code(lang)
            if code:
                spoken[code] = spoken.get(code, 0) + len(text)
            for seg in lay_out(text, regs):
                segments.append(seg)
                if line_cb:
                    line_cb(seg)
        if progress_cb:
            progress_cb(min(group[-1][1] / duration, 1.0))
    detected = language or (max(spoken, key=spoken.get) if spoken else None)
    return segments, detected, duration
