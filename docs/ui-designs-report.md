# Three designs for NoteRecall: report

Branch `ui-designs` (local only: nothing pushed, merged or tagged; `VERSION`, `config.json`, `models/` and `data/` untouched). Written 16 November 2026.

NoteRecall now has three complete designs. You choose one in **Settings → General → Design**, next to Theme. The change applies at once with no reload and is remembered in the browser the same way the theme is. The current design, Jadual Siaran, stays the default, so nothing changes for you until you switch.

| Design | The idea | Best for |
| --- | --- | --- |
| **Jadual Siaran** (default) | The broadcast schedule you already have | Familiarity |
| **Meja** (workbench) | Dense, graphite and pine. The meeting list stays beside the open meeting. | Working through many recordings, jumping between meetings |
| **Minit** (minutes) | One sheet of paper on a desk, set in a reading serif, speaker names in the margin | Reading and correcting one meeting at length |

Wording, icons, features and keyboard shortcuts are the same in all three. There is one copy of the markup; each design is two stylesheets under `static/css/designs/`.

## How to try it

On this branch, start NoteRecall as usual, open Settings (the gear), and pick a design under **General → Design**. To go back, pick Jadual Siaran.

To look at the designs without touching your real meetings, I used a scratch copy of the app with 42 invented meetings on port 8791. It keeps its data in a temporary folder and never reads `data/`. Every screenshot here comes from it.

## Screenshots

All at 1280×800, English. Phone-width and Malay examples follow.

### Home

| | Light | Dark |
| --- | --- | --- |
| Jadual | ![](img/ui-designs/jadual-light-en-1280-home.png) | ![](img/ui-designs/jadual-dark-en-1280-home.png) |
| Meja | ![](img/ui-designs/meja-light-en-1280-home.png) | ![](img/ui-designs/meja-dark-en-1280-home.png) |
| Minit | ![](img/ui-designs/minit-light-en-1280-home.png) | ![](img/ui-designs/minit-dark-en-1280-home.png) |

### Meeting

| | Light | Dark |
| --- | --- | --- |
| Jadual | ![](img/ui-designs/jadual-light-en-1280-meeting.png) | ![](img/ui-designs/jadual-dark-en-1280-meeting.png) |
| Meja | ![](img/ui-designs/meja-light-en-1280-meeting.png) | ![](img/ui-designs/meja-dark-en-1280-meeting.png) |
| Minit | ![](img/ui-designs/minit-light-en-1280-meeting.png) | ![](img/ui-designs/minit-dark-en-1280-meeting.png) |

### Settings

| | Light | Dark |
| --- | --- | --- |
| Jadual | ![](img/ui-designs/jadual-light-en-1280-settings.png) | ![](img/ui-designs/jadual-dark-en-1280-settings.png) |
| Meja | ![](img/ui-designs/meja-light-en-1280-settings.png) | ![](img/ui-designs/meja-dark-en-1280-settings.png) |
| Minit | ![](img/ui-designs/minit-light-en-1280-settings.png) | ![](img/ui-designs/minit-dark-en-1280-settings.png) |

### Phone width (390px), Malay

| | Home | Meeting |
| --- | --- | --- |
| Jadual | ![](img/ui-designs/jadual-light-ms-390-home.png) | ![](img/ui-designs/jadual-light-ms-390-meeting.png) |
| Meja | ![](img/ui-designs/meja-light-ms-390-home.png) | ![](img/ui-designs/meja-light-ms-390-meeting.png) |
| Minit | ![](img/ui-designs/minit-light-ms-390-home.png) | ![](img/ui-designs/minit-light-ms-390-meeting.png) |

## Click counts, before and after

Counted at 1280×800 with meetings already in the list. "Before" is `main`. The "after" column holds for all three designs unless a design is named. No task got longer.

| Task | Before | After |
| --- | --- | --- |
| Upload a recording from Home | 1 (choose) or a drop aimed at the slot | 1, or a drop **anywhere** in the window |
| Upload while a meeting is open | 2 (back, then choose) or back and drop | Drop anywhere: 0 clicks. In Meja the Choose button is also in the list beside the meeting: 1 |
| Open a meeting | 1, after scrolling: the first row started 620px down | 1, no scroll: 3 rows on the first screen (Jadual, Minit), 10 in Meja |
| Open another meeting from inside one | 2 (back, row) | 2. In Meja: 1 (the list is beside the meeting) |
| Rename a speaker | 1 click on the name, type, Enter | Same |
| Correct a line | 2 (hover the ⋯ menu, Edit) | 1 (a pencil on the line) |
| Find a moment across meetings | 1 click into search, type | 0 clicks: `/` focuses search on Home, as it already did inside a meeting. In Meja the search is also beside the open meeting |
| Export, usual format | 1 | 1 |
| Export, another format | 3 (open menu, pick format, Download) | 2 (open menu, pick format: it downloads) |
| Change the engine | 3 (gear, Transcription tab, engine) | 2 (click the engine indicator in the top bar, engine) |
| Switch design | not possible | 2 (gear, design) |

## What the audit found, and what was fixed

The audit ran on the current design first. All of these were fixed in the shared structure, so they hold in every design. Measurements are from a real browser at 1280×800.

| Found | Fixed |
| --- | --- |
| The Settings box changed size on every tab: 346 to 680px tall, its top edge moving between 60 and 227px | One fixed size on all seven tabs (680px tall at this window, top edge at 60px); the body scrolls. Full screen on a phone. A test checks every tab in every design at desktop and phone width |
| Home jumped while loading (layout shift score 0.096): text, the setup line and the list arrived one after another | The page appears once, when language, setup state and the list are all ready (2 second safety limit). Measured shift: 0 in all three designs, at both widths |
| The "uploaded" note pushed the whole list down 56px when it appeared | The note has reserved room. Shift: 0 |
| Opening a meeting jumped (0.05): the header changed height when its content arrived | The header and tab row keep their room. Shift: 0 |
| The first meeting row started 620px down the screen (955px on a phone) behind a tall drop slot | Once you have meetings, the drop slot is compact. First row at about 455px (749px on a phone) |
| Tabs and transcript search scrolled away | They stick under the player |
| The tab row was 9px shorter on Summary than on Transcript, so the page twitched when switching | Same height on both |
| Dropping a file anywhere except the slot did nothing | The whole window accepts a drop, with a clear veil |
| Correcting a line was hidden behind a hover-only ⋯ menu | A pencil sits on each line (always visible on touch) |
| Picking a format only selected it; you then had to press Download | Picking it downloads it |
| The engine name on Home was plain text | It links to Settings → Transcription |
| `/` focused search inside a meeting but not on Home | It works on Home too |

Found by the independent review of the finished work, and fixed:

- In Meja, after renaming a meeting from its header, keyboard focus jumped to the list on the left. Focus now returns to where you were.
- In Meja, the list and the open meeting could show different titles after a rename, since both are on screen. They now update together.
- Dropping a file while a line was being corrected sent you to Home and lost the correction. A drop no longer navigates when an edit is open, or when the list is already visible (Meja).
- On a touch screen wide enough for Meja's two panes, several buttons in the list were 28 to 32px. They are 44px on touch.
- Scrolling Meja's list paused "follow playback" in the transcript. It no longer does.
- If the language files failed to load, the page stayed hidden for the full 2 seconds. It is released at once.

## Changed after the first review

At your request the "Ready · local engine on …" line and the "Audio stays on this machine…" line were removed from Home. In their place the top bar shows which engine is in use: a chip icon with "Local · GPU" or "Local · CPU", or a cloud icon with "Cloud" (outlined, since that is the state where audio leaves the computer). Clicking it opens Settings → Transcription. On a phone it is the icon alone, and inside a meeting on a phone it is hidden because the back link needs the room. The Home screenshots above were taken before this change and still show the two lines. The two YouTube descriptions in Settings were also shortened to one line each.

## Tests

`.venv\Scripts\python.exe -m pytest`: **300 passed, 2 failed** on the last full run (302 tests: each browser test now runs once per design). Both failures are one existing test, `test_search_finds_what_was_said_and_opens_the_moment`, which is unreliable: it also fails about one run in six on untouched `main`. Its test recording is 2 seconds long but the test opens it at 12:34, so when the audio's true length arrives the player snaps back to the start, and whether the test notices is a matter of timing. Real recordings are as long as their transcripts, so this does not happen in use. I left the test as it is; it passes in each design on some runs and fails on others.

- Every existing browser test now runs three times, once per design. A new test proves each run really is in the design it claims.
- New tests (`tests/test_designs_e2e.py`): the default is Jadual; switching applies at once without a reload; it is remembered; a bad stored value is ignored; it survives theme and language changes; the Settings box keeps its size on every tab (each design, desktop and phone); Meja keeps the list beside the meeting and returns to one pane when narrow; a title edit in Meja keeps focus and keeps both titles in step.
- Two existing tests were adjusted, neither weakened: one now names the search box it means (Meja shows two at once), and one updates test now looks at the visible "You're up to date" text instead of matching it together with its screen-reader copy. That second one was failing intermittently on the default design too, before any of this work.

## Honest assessment of the three

- **Jadual Siaran** is unchanged in character and better to use: the fixes above all landed here.
- **Meja** is the strongest of the two new designs for actual work. The list beside the meeting removes a round trip for the two things done most (opening another meeting, searching across meetings). Its trade-offs are deliberate and you should know them: the transcript is 16px (the other two use 18 and 19px), and mouse targets are 36px, with some list controls 32px (all 44px on touch). If you read long transcripts, Meja is the least comfortable of the three.
- **Minit is the weakest for getting around, and the best for reading.** It shows 3 rows on the first screen, the same as the default, against Meja's 10, and on a phone the first row only begins at the bottom of the first screen. At 1280px the transcript column is about 600px wide, so longer lines wrap sooner than in the default. I would not call it unfinished, but it gains nothing in clicks over the default; what it offers is a calmer page.
- At phone width, Meja's transcript text column is narrower than it needs to be (room is kept on the right for the line buttons). It works, with no sideways scrolling, but it is the least polished screen of the set.

## Added size

- Minit: Literata, two font files, 42 KB in total, plus its licence (`static/fonts/OFL-Literata.txt`, 4.5 KB). SIL Open Font Licence.
- Meja: no font files; it uses the system face.
- Stylesheets: Meja 66 KB + 5 KB of tokens, Minit 35 KB + 5 KB, uncompressed. All three designs' stylesheets load on every start, which is what makes the switch instant.
- No build step, no npm, no CDN. Everything loads from the app itself and works offline.

## Not verified

- **States the scratch app cannot produce** were styled from the markup but never seen on screen in the new designs: the YouTube link field on Home, the Gemini key and warning, the Nemotron install, an update being applied or failing, the offline notice, and the "discard corrections" dialog. The first-run setup panel was checked in Meja only, with a simulated response.
- **Real drag and drop from the desktop.** Tests cannot drag a real file from Explorer. The code path was reviewed and the picker path is tested, but please drop one real file yourself.
- **Browsers other than Chromium.** Not tried in Firefox or Safari. The new stylesheets use CSS nesting, which needs a browser from about late 2023 onwards.
- **Screen readers.** Roles and labels are unchanged and focus order was checked by keyboard, but no screen reader was run. In Meja's two-pane layout the list comes before the meeting in keyboard order, so reaching the meeting by Tab alone takes many presses (the shortcuts are unaffected).
- **Load time on your real machine.** The page waits for the setup check before appearing, up to 2 seconds. On the scratch app that took about half a second. If your real setup check is slow (GPU detection), the first paint may wait the full 2 seconds.
- **Your real meetings.** By design I never opened `data/`. Very long titles or very long meetings from your own library were only approximated with invented ones.

## Unfinished or left alone

- "Re-detect speakers" still opens a small dialog. Making it inline was on my list and I did not do it.
- Choosing an export format now always downloads, including when you pick the format already selected. If you only wanted to change the default, you get a file anyway.
- `tab-summary` and `panel-summary` are each used as an id twice in the page (meeting tabs and Settings tabs). This was already so on `main`; it causes no visible fault and I left it.
- Nothing tests drop-anywhere or the `/` key on Home directly.
- `DESIGN.md` now documents all three designs. Its older `.impeccable/design.json` companion still carries a few stale entries from before this work in its untouched sections.

## How the work was divided

I set the brief, ran the audit, chose the two directions, wrote each design's tokens, made every change to the shared markup and shared CSS, and judged the results. One Opus agent built each design's stylesheet, in parallel, each owning a single file; a separate Opus agent reviewed the finished diff. A Sonnet agent built the design switch and its tests, and wrote the DESIGN.md sections. I checked each agent's report against the code and the browser before accepting it, and overruled one decision (the Meja builder had removed search from the list to get a test passing; I restored the search and fixed the test's ambiguous selector instead). Two things I did myself that were planned for cheaper models, because usage limits interrupted them: running the test suite and screenshot set, and writing this report.

## Commits on `ui-designs`

Newest first; the last commit (review fixes, docs and this report) is the one that contains this file.

```
252b4f5 Meja design: a dense workbench with the list beside the meeting
e090e2d Minit design: the meeting as a set of minutes
2fef956 Meja and Minit: tokens, and Literata vendored for Minit
de2fe30 Design switch, and shared fixes so nothing jumps
```

