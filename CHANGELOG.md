# Changelog

What changed in each version of NoteRecall, newest first. To update, open
**Settings (gear icon) → Updates**.

## Unreleased

Not in a numbered version yet.

- **Qwen3-ASR engine (optional).** A third choice in **Settings →
  Transcription**: Alibaba's Qwen3-ASR (1.7B, or the smaller 0.6B) on this
  computer instead of Whisper. **Install now** adds PyTorch if needed and the
  model. Speakers, summaries, your vocabulary and the live transcript while
  recording work as with Whisper. Whisper stays the default.
- **Long meetings fit your AI model.** When a transcript is longer than your
  model's context (for example a local model with 16k tokens), NoteRecall now
  learns the model's limit from its reply, summarises the meeting in parts and
  joins them. It remembers the limit until NoteRecall restarts.
- **Rewrite says what happened.** After **Rewrite** in the Summary tab, a note
  says which model wrote the summary, or why it failed. If the model fails,
  the summary you had stays instead of being replaced by the basic one.
- **Your own AI model.** In **Settings → Summary → Your AI model**, give a
  base URL, a model name and (if needed) an API key for any service that
  speaks the OpenAI chat API: OpenAI, OpenRouter, Groq, DeepSeek, LM Studio,
  vLLM, or Ollama's `/v1`. It is off until you turn it on. When it is on, it
  writes summaries and answers questions, before Ollama. If the address is not
  on your computer or local network, Settings says plainly that the meeting's
  text is sent there. The audio never is.
- **Summary styles.** Standard, formal minutes (minit mesyuarat), brief,
  action items only, or your own instructions. Pick the default in Settings,
  or rewrite one meeting in another style from its Summary tab.
- **Ask the meeting.** A new Ask tab answers questions about a transcript,
  like "What was decided about the budget?". Each answer shows the times it
  comes from, and clicking one plays that moment. It needs an AI model (your
  own, or Ollama).
- **Your vocabulary.** In **Settings → Transcription**, list names, acronyms
  and terms (one per line), such as "Encik Hafizul" or "JKR". Whisper and
  Gemini are both told how to spell them. It is a hint, so keep the list to
  words that really come up.
- **More downloads.** A Word document (.docx) with the summary and the
  transcript, a printable page to print or save as PDF, and web subtitles
  (.vtt) with speaker names. Headings follow the interface language.
- **Record while transcribing.** A Record button next to **Choose a
  recording** uses your microphone, and a live transcript appears under it a
  few seconds behind you. When you stop, the whole recording is transcribed
  again, with speakers, and the meeting's new **Compare** tab shows the live
  transcript beside the full one: how many words are the same, with the ones
  that differ marked. Discard throws the recording away. The browser asks
  before it uses the microphone. The live transcript needs Whisper on this
  computer; the full transcript uses the engine you chose.
- **Notifications.** Turn on **Settings → General → Tell me when a recording
  is ready** to get a system notification when a recording finishes or fails
  while the tab is in the background.
- **Tags.** Tag a meeting under its title (Enter or a comma adds one; tags you
  have used are suggested). Tags show on the schedule rows: click one, or use
  the tag menu beside the status filter, to show only those meetings. The
  search box finds tags too.
- **Watch folder.** Choose a folder in **Settings → General**, and recordings
  saved into it are added to the queue by themselves, once they have finished
  copying. Files are copied, never moved or changed. Recordings already there
  when you choose the folder are left alone.
- **Backup and restore.** Download one meeting as a .zip from its menu, or
  everything from **Settings → General → Backup**. Restoring adds the meetings
  in a backup as new ones and never overwrites anything.
- **Optional password.** For when NoteRecall runs where others can reach it,
  such as behind nginx. Set it in **Settings → General → Password**; every
  browser then signs in once on a small sign-in page. Changing or removing it
  signs other browsers out. Off by default. If you forget it, delete the
  `password_hash` line from `config.json` and restart.
- **Recognise speakers.** Turn on **Settings → Speakers → Remember the voices
  I name**, then name the speakers in a meeting. Later meetings fill those
  names in by themselves when a voice clearly matches, and the meeting shows
  which names were recognised so you can check them. A voiceprint is a list of
  numbers, not a recording, and stays on this computer. Off by default. Each
  voice can be forgotten in Settings.
- **Correct a transcript.** Fix a line's text in place, give a line or a whole
  turn to another speaker, delete a line, and merge two speakers into one.
  The transcript as it was first written is kept, so you can put one line back
  or discard all your corrections. Corrections show up in the downloads, and
  the built-in summary is refreshed.
- **Search everything said.** The search box on the schedule now also looks
  inside every transcript. Each result opens the meeting at that moment.
- **Listen faster.** Playback speed from 0.75× to 2× (remembered), a button to
  go back 5 seconds, and keys that work anywhere on a meeting page: Space
  plays or pauses, the arrow keys move 5 seconds, `[` and `]` change the
  speed, `/` goes to search, `?` shows the list.
- **Read while it works.** With the local engine, the transcript appears line
  by line while the recording is still being processed. The browser tab shows
  the percentage.
- **YouTube links (optional, off by default).** Turn it on in **Settings →
  General → YouTube links** and the first page gets one extra field: paste a
  link to a YouTube video and NoteRecall downloads its audio and transcribes
  it like any recording. Turning it on offers a small one-click install of
  the downloader (about 3 MB); the same button updates it when YouTube
  changes. This needs internet. With the setting off, nothing looks or works
  differently.
- Names you have already given to speakers are suggested when you rename a
  speaker in another meeting.
- Fixed: a few words could be shown as lasting several minutes, which painted
  the speaker ribbon wrongly and inflated that speaker's talk time.
- Fixed: after an update, a browser could keep running old scripts for a
  while. Pages now always check for the current ones.
- Fixed: a stray scrollbar on the Transcript / Summary tabs, and the Back
  button overlapping the language switch on a phone.

## 0.1.0

The first numbered version.

- Turn a meeting recording into a transcript that says who spoke, in Bahasa
  Melayu, English or both mixed together, plus a short summary.
- Runs on your own computer. Recordings stay private unless you choose the
  optional Google Gemini engine.
- Rename speakers, jump the audio to any line, and re-detect speakers with a
  fixed number of people.
- Download as `.txt`, `.md` (with summary) or `.srt` subtitles.
- Set up everything from inside the app, with progress for each item.
- Malay and English screens, light and dark themes.
- Update NoteRecall from inside the app (Settings → Updates). Your meetings,
  settings and downloaded models are kept.
