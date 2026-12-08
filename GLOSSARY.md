# Domain Glossary & Package Layout

Canonical names for NoteRecall concepts and the deepened modules that own them.

## Package Layout (`noterecall/`)

- `server.py` (repo root) — thin launcher (`from noterecall.server import app, main`) for `start.bat`, `start.sh`, and `uvicorn`.
- `noterecall/server.py` + `noterecall/job_runner.py` — HTTP routes and background job/live-session runner.
- `noterecall/storage/` — `meeting_store`, `exports`, `search`, `backup`, `corrections`, `voices`, `watch`.
- `noterecall/pipeline/` — `pipeline`, `engines`, `qwen_asr`, `nemo_diar`, `ffmpeg_tools`, `timing`, `vocabulary`, `live`, `compare`, `linkfetch`.
- `noterecall/ai/` — `llm`, `summarizer`, `ask`.
- `noterecall/system/` — `config`, `auth`, `setup_env`, `installer`, `updater`, `port`, `version`.

## Domain Modules

- **Meeting**: One recorded or imported audio item stored under `data/<meeting_id>/` (`meta.json`, `transcript.json`, `summary.md`, audio file, optional `live.json`, optional `transcript.original.json`).
- **MeetingStore** (`noterecall/storage/meeting_store.py`): Deep module owning on-disk meeting persistence, per-meeting locking, Windows-safe atomic writes, user-field merge invariants, tags, known speaker names, corrections, and voice-learning hooks.
- **JobRunner** (`noterecall/job_runner.py`): Deep module owning the background transcription/diarization queue, worker loop, in-memory live progress and streaming lines, active live browser recording sessions, post-live Opus compression, and restart recovery.
- **Exports** (`noterecall/storage/exports.py`): Single module owning all six download formats (`txt`, `md`, `srt`, `vtt`, `docx`, `html`/printable PDF) and filename sanitization.
- **SetupEnv** (`noterecall/system/setup_env.py` + `installer.py`): Deep module owning environment checks, computed check states, per-OS manual fix instructions (sharing canonical URLs with `installer.py`), diarizer soft-gate verdict, and architecture metadata.
- **TranscriptionPipeline** (`noterecall/pipeline/pipeline.py`): Orchestrates audio prep, the central GPU-slot coordinator (`release_gpu`), transcriber adapters (`whisper`, `qwen_asr.py`, `engines.py`), diarizer adapters (`sherpa-onnx`, `nemo_diar.py`), and voiceprints with one-way dependencies.
- **Config** (`noterecall/system/config.py`): Deep module owning schema defaults, setting validation/coercion, masked-key echo protection, secret-safe `public_view()`, and Windows-safe atomic JSON writes.
- **App Store** (`Alpine.store("app")` in `static/js/app.js`): Explicit cross-screen reactive state coordinating boot readiness, settings modal/tabs, setup checks, and meeting title/tag/list updates (replaces untyped `window` `CustomEvent` strings).
- **HTML Partials** (`static/partials/`): Build-free screen templates (`shell.html`, `home.html`, `meeting.html`, `settings.html`, `setup-blocked.html`, shared `setup-row.html`) assembled server-side in `noterecall/server.py` per ADR-0001.
- **Meeting View Modules**:
  - `static/js/meeting.js` — coordinator (lifecycle, polling, tabs, metadata).
  - `static/js/meeting-player.js` — audio playback, EPG speaker ribbon, follow-scroll, shortcuts.
  - `static/js/meeting-transcript.js` — speaker popover, inline corrections, speaker rename/merge, search.
  - `static/js/meeting-summary.js` — summary blocks, rewrite, overflow actions, download menu.
