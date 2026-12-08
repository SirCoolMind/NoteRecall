---
name: NoteRecall
description: "Local-first Malay/English meeting transcription, shipped in three switchable designs on one markup: Jadual Siaran (broadcast schedule, the default), Meja (dense workbench) and Minit (typed minutes)."
colors:
  paper: "#f4f5f7"
  sheet: "#ffffff"
  rule: "#d3d8e2"
  rule-strong: "#aeb7c8"
  ink: "#111a2e"
  ink-2: "#4a5670"
  masthead: "#12306b"
  on-masthead: "#ffffff"
  on-masthead-2: "#c3cfeb"
  action: "#12306b"
  on-action: "#ffffff"
  action-hover: "#1b3f86"
  on-air: "#c81e24"
  on-air-soft: "#fbe6e6"
  next: "#8a5a00"
  next-fill: "#f2b632"
  processing: "#12306b"
  processing-soft: "#dfe6f5"
  focus: "#f2b632"
  selection: "#c9d6f2"
  hit: "#fff1c2"
  spk-0: "#1f5fd1"
  spk-1: "#0b7a5c"
  spk-2: "#a34a06"
  spk-3: "#a8238f"
  spk-4: "#0b6f86"
  spk-5: "#6a3bd0"
  spk-6: "#b93a0a"
  spk-7: "#4b7a0c"
  paper-dark: "#0b1730"
  sheet-dark: "#11203f"
  rule-dark: "#2a3d68"
  rule-strong-dark: "#3d5590"
  ink-dark: "#eef2fb"
  ink-2-dark: "#a9b6d3"
  masthead-dark: "#060f24"
  action-dark: "#c9d6f2"
  on-action-dark: "#0b1730"
  action-hover-dark: "#dbe4f7"
  on-air-dark: "#ff5a5c"
  on-air-soft-dark: "#3a1426"
  next-dark: "#f2b632"
  processing-dark: "#79a7ff"
  processing-soft-dark: "#18305e"
  selection-dark: "#2a4a8a"
  hit-dark: "#4a3c0e"
  spk-0-dark: "#79a7ff"
  spk-1-dark: "#3fd0a4"
  spk-2-dark: "#f0a840"
  spk-3-dark: "#f080dc"
  spk-4-dark: "#5ccfe0"
  spk-5-dark: "#b79bff"
  spk-6-dark: "#ff8f66"
  spk-7-dark: "#a8d860"
typography:
  display:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "clamp(1.875rem, 4.5vw, 2.75rem)"
    fontWeight: 700
    lineHeight: 1.15
    fontFeature: "tnum"
  time:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 700
    lineHeight: 1
    fontFeature: "tnum"
  headline:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.15
  title:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.15
  row-title:
    fontFamily: "Barlow, Segoe UI, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.15
  transcript:
    fontFamily: "Barlow, Segoe UI, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.65
  body:
    fontFamily: "Barlow, Segoe UI, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.55
  small:
    fontFamily: "Barlow, Segoe UI, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.02em"
  label-small:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.02em"
  status:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.03em"
  meta:
    fontFamily: "Barlow Semi Condensed, Arial Narrow, Segoe UI, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 600
    lineHeight: 1
    fontFeature: "tnum"
  code:
    fontFamily: "Cascadia Code, Consolas, DejaVu Sans Mono, monospace"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  slot: "3px"
  control: "6px"
  panel: "8px"
spacing:
  sp-1: "4px"
  sp-2: "8px"
  sp-3: "12px"
  sp-4: "16px"
  sp-5: "24px"
  sp-6: "32px"
  sp-7: "48px"
  sp-8: "64px"
  target: "44px"
  masthead-h: "64px"
  page-max: "1200px"
  measure: "72ch"
components:
  masthead:
    backgroundColor: "{colors.masthead}"
    textColor: "{colors.on-masthead}"
    height: "{spacing.masthead-h}"
    padding: "0 24px"
  masthead-icon-button:
    backgroundColor: "transparent"
    textColor: "{colors.on-masthead}"
    rounded: "{rounded.control}"
    size: "{spacing.target}"
  drop-slot-plate:
    backgroundColor: "{colors.action}"
    textColor: "{colors.on-action}"
    typography: "{typography.display}"
    rounded: "{rounded.slot}"
    padding: "32px 48px"
  plate-inverse-button:
    backgroundColor: "{colors.on-action}"
    textColor: "{colors.action}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    padding: "0 24px"
  button-plate:
    backgroundColor: "{colors.action}"
    textColor: "{colors.on-action}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    padding: "0 16px"
  button-plate-hover:
    backgroundColor: "{colors.action-hover}"
  button-outline:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.label-small}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    padding: "0 16px"
  button-outline-hover:
    backgroundColor: "{colors.paper}"
  button-danger:
    backgroundColor: "{colors.on-air-soft}"
    textColor: "{colors.on-air}"
    typography: "{typography.label-small}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    padding: "0 16px"
  button-danger-hover:
    backgroundColor: "{colors.on-air}"
    textColor: "{colors.sheet}"
  input:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    padding: "0 12px"
  search-box:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    width: "20rem"
  tab:
    backgroundColor: "transparent"
    textColor: "{colors.ink-2}"
    typography: "{typography.label}"
    height: "{spacing.target}"
    padding: "0 16px"
  tab-selected:
    textColor: "{colors.ink}"
  status-queued:
    backgroundColor: "transparent"
    textColor: "{colors.next}"
    typography: "{typography.status}"
    rounded: "{rounded.slot}"
    height: "32px"
    padding: "0 12px"
  status-processing:
    backgroundColor: "{colors.processing}"
    textColor: "{colors.paper}"
    typography: "{typography.status}"
    rounded: "{rounded.slot}"
    height: "32px"
    padding: "0 12px"
  status-ready:
    backgroundColor: "{colors.processing-soft}"
    textColor: "{colors.ink}"
    typography: "{typography.status}"
    rounded: "{rounded.slot}"
    height: "32px"
    padding: "0 12px"
  status-failed:
    backgroundColor: "{colors.on-air-soft}"
    textColor: "{colors.on-air}"
    typography: "{typography.status}"
    rounded: "{rounded.slot}"
    height: "32px"
    padding: "0 12px"
  schedule-row:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    height: "80px"
    padding: "12px 16px"
  schedule-row-hover:
    backgroundColor: "{colors.paper}"
  speakers-button:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    height: "{spacing.target}"
    padding: "0 12px"
  segmented-option:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    height: "{spacing.target}"
    padding: "0 12px"
  segmented-option-selected:
    backgroundColor: "{colors.selection}"
  ribbon-track:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.slot}"
    height: "56px"
    padding: "0 12px"
  transcript-line:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    typography: "{typography.transcript}"
    padding: "0 16px"
  settings-modal:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    width: "880px"
    height: "min(720px, 85dvh)"
    padding: "24px"
designs:
  meja:
    note: "Workbench. Active when <html data-design=meja>. Same token names as the default; values from static/css/designs/meja.tokens.css."
    colors:
      paper: "#e8ecea"
      sheet: "#fbfcfb"
      rule: "#d2d9d6"
      rule-strong: "#9aa7a3"
      ink: "#141d1b"
      ink-2: "#4a5955"
      masthead: "#1b2624"
      on-masthead: "#f2f6f4"
      on-masthead-2: "#8fa39d"
      action: "#0e5a4a"
      on-action: "#ffffff"
      action-hover: "#137060"
      mark: "#e4f060"
      mark-ink: "#141d1b"
      on-air: "#bf2a1c"
      on-air-soft: "#f9e4e0"
      next: "#7d5600"
      next-fill: "#dba313"
      processing: "#0e5a4a"
      processing-soft: "#d6e8e2"
      focus: "#1f63e0"
      selection: "#cbe6dd"
      hit: "#e4f060"
      paper-dark: "#111716"
      sheet-dark: "#19211f"
      rule-dark: "#2b3835"
      rule-strong-dark: "#465752"
      ink-dark: "#e7efec"
      ink-2-dark: "#9db0aa"
      masthead-dark: "#0b100f"
      on-masthead-dark: "#e7efec"
      on-masthead-2-dark: "#6f837d"
      action-dark: "#7fd8c0"
      on-action-dark: "#0b1512"
      action-hover-dark: "#9ee6d2"
      mark-dark: "#d3e04a"
      mark-ink-dark: "#10160f"
      on-air-dark: "#ff6f61"
      on-air-soft-dark: "#3a1b17"
      next-dark: "#f0b93a"
      processing-dark: "#7fd8c0"
      processing-soft-dark: "#1c3a33"
      focus-dark: "#8ab4ff"
      selection-dark: "#24463e"
      hit-dark: "#d3e04a"
    typography:
      body:
        fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, Helvetica Neue, sans-serif"
        fontSize: "0.9375rem"
        lineHeight: 1.45
      transcript:
        fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, Helvetica Neue, sans-serif"
        fontSize: "1rem"
        lineHeight: 1.5
      small:
        fontSize: "0.875rem"
      heading:
        fontSize: "1.0625rem"
        lineHeight: 1.2
      title:
        fontSize: "1.375rem"
        lineHeight: 1.2
      meta:
        fontSize: "0.875rem"
      code:
        fontFamily: "Cascadia Code, Consolas, DejaVu Sans Mono, monospace"
    rounded:
      slot: "4px"
      control: "4px"
      panel: "6px"
    spacing:
      target: "36px"
      target-coarse: "44px"
      masthead-h: "48px"
      row-h: "40px"
      row-h-coarse: "48px"
      rail-w: "22.5rem"
      page-max: "1680px"
      measure: "78ch"
    components:
      masthead:
        backgroundColor: "{designs.meja.colors.masthead}"
        textColor: "{designs.meja.colors.on-masthead}"
        height: "48px"
      button-primary:
        backgroundColor: "{designs.meja.colors.action}"
        textColor: "{designs.meja.colors.on-action}"
        rounded: "4px"
        height: "36px"
      list-row:
        backgroundColor: "{designs.meja.colors.sheet}"
        height: "40px"
      list-row-open:
        backgroundColor: "{designs.meja.colors.mark}"
        textColor: "{designs.meja.colors.mark-ink}"
  minit:
    note: "Minutes. Active when <html data-design=minit>. Same token names as the default (plus stamp, wash, margin-col); values from static/css/designs/minit.tokens.css."
    colors:
      paper: "#e6e5ee"
      sheet: "#ffffff"
      rule: "#dcdae6"
      rule-strong: "#a5a1ba"
      ink: "#1b1929"
      ink-2: "#555069"
      masthead: "#e6e5ee"
      on-masthead: "#1b1929"
      on-masthead-2: "#a5a1ba"
      action: "#482da3"
      on-action: "#ffffff"
      action-hover: "#5a3dbd"
      stamp: "#482da3"
      wash: "#f1eefb"
      on-air: "#b3261e"
      on-air-soft: "#fbe7e5"
      next: "#7d5600"
      next-fill: "#d99a00"
      processing: "#482da3"
      processing-soft: "#e5e0f6"
      focus: "#d99a00"
      selection: "#dcd4f6"
      hit: "#ffe7a1"
      paper-dark: "#14121d"
      sheet-dark: "#1d1a2a"
      rule-dark: "#302c45"
      rule-strong-dark: "#524c72"
      ink-dark: "#ece9f6"
      ink-2-dark: "#aaa5c3"
      masthead-dark: "#14121d"
      on-masthead-dark: "#ece9f6"
      on-masthead-2-dark: "#524c72"
      action-dark: "#b7a4ff"
      on-action-dark: "#17132b"
      action-hover-dark: "#cabcff"
      stamp-dark: "#b7a4ff"
      wash-dark: "#262142"
      on-air-dark: "#ff6f64"
      on-air-soft-dark: "#3b1820"
      next-dark: "#f0b93a"
      processing-dark: "#b7a4ff"
      processing-soft-dark: "#2a2450"
      focus-dark: "#f0b93a"
      selection-dark: "#3a3170"
      hit-dark: "#5a4a12"
    typography:
      read:
        fontFamily: "Literata, Georgia, Cambria, Times New Roman, serif"
        fontSize: "1.1875rem"
        fontWeight: 400
        lineHeight: 1.7
      body:
        fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, sans-serif"
        fontSize: "1rem"
        lineHeight: 1.55
      small:
        fontSize: "0.9375rem"
      heading:
        fontSize: "1.3125rem"
        lineHeight: 1.2
      title:
        fontFamily: "Literata, Georgia, Cambria, Times New Roman, serif"
        fontSize: "2rem"
        fontWeight: 600
        lineHeight: 1.2
      meta:
        fontSize: "0.875rem"
      code:
        fontFamily: "Cascadia Code, Consolas, DejaVu Sans Mono, monospace"
    rounded:
      slot: "2px"
      control: "8px"
      panel: "10px"
      stamp: "5px"
    spacing:
      target: "44px"
      masthead-h: "56px"
      page-max: "60rem"
      margin-col: "9.5rem"
      measure: "66ch"
    components:
      sheet:
        backgroundColor: "{designs.minit.colors.sheet}"
        rounded: "2px"
      button-primary:
        backgroundColor: "{designs.minit.colors.action}"
        textColor: "{designs.minit.colors.on-action}"
        rounded: "8px"
        height: "44px"
      stamp:
        textColor: "{designs.minit.colors.stamp}"
        rounded: "5px"
        height: "28px"
      current-line:
        backgroundColor: "{designs.minit.colors.wash}"
---

# Design System: NoteRecall

## Three designs, one markup

NoteRecall ships three visual designs. They share one copy of the markup (`static/index.html`), the same wording (`static/i18n`), the same Lucide icons, the same features and the same keyboard shortcuts. Only the look and the arrangement differ. The three are Jadual Siaran (broadcast schedule, the default), Meja (a dense workbench) and Minit (typed minutes).

**How the switch works.** Settings, General has a design choice. It applies at once, with no reload, and is remembered in `localStorage` under `noterecall.design`. The choice is written to the root element as `<html data-design="meja">` or `<html data-design="minit">`. With the attribute absent, the design is Jadual Siaran. Light and dark follow `[data-theme]` on the same element, or `prefers-color-scheme` when no theme is set, in every design.

**File layout.**
- `static/css/{tokens,app,meeting,setup,updates}.css`: unscoped. This is Jadual Siaran and also the behavioural baseline (sticky bars, grids, dialogs, states) that the other two build on.
- `static/css/designs/<name>.tokens.css`: redefines the same custom-property names for that design, for both themes, under `:root[data-design="<name>"]`.
- `static/css/designs/<name>.css`: every rule scoped under `:root[data-design="<name>"]`. A design restyles the shared classes. It does not add markup.

**The token rule.** A design redefines the existing token names (`--paper`, `--sheet`, `--ink`, `--action`, `--font-body`, `--fs-transcript`, `--r-control` and the rest). It does not rename them. A design may add a few tokens of its own (Meja adds `--mark`, `--mark-ink`, `--rail-w` and `--row-h`; Minit adds `--stamp`, `--wash`, `--margin-col`, `--r-stamp`, `--font-read` and `--shadow-sheet`), and only its own stylesheet reads them. Both themes must be defined for every colour.

**To add a fourth design.**
1. Write `static/css/designs/<name>.tokens.css` with every colour for light, `prefers-color-scheme: dark` (guarded by `:not([data-theme="light"])`) and `[data-theme="dark"]`.
2. Write `static/css/designs/<name>.css`, scoped under `:root[data-design="<name>"]`. Keep the scope at zero specificity (`:where()`, as Meja does) or load order will not be enough to win.
3. Link both files in `static/index.html` after the default stylesheets, add the name to `DESIGNS` in `static/js/design.js`, and add it to the design list in Settings, General, with its strings in both `en.json` and `ms.json`.
4. Check every rule under "Shared rules for every design" below, at 1280px, 900px, 720px and 375px wide, in both themes.
5. Add a section here with the same subsections as the others, and say what must not be copied from the other designs.

### Shared rules for every design

These came with the shared fixes and apply to Jadual Siaran too. A design may restyle them. It may not remove the behaviour.

- The Settings modal is one fixed size on every tab: `min(720px, 85dvh)` tall, full screen on phones. Its body scrolls and reserves its scrollbar gutter.
- Settings stays short. Every tab except About fits the modal without scrolling at desktop width, in both languages. A single control sits on one row with its label on the left (`.field--inline`, `.choices--inline`, a 9rem label column); a two-option group sits side by side (`.choices--pair`); below 560px both stack. A section has no intro paragraph: the heading names it. An option gets at most one short line of description, and a description that only repeats the option's name is left out.
- Nothing shifts on load. The boot gate `html.is-booting` hides the view and the masthead tools until the language, the setup state and the list are ready, with a 2 second fallback.
- The upload note has reserved room: the status band keeps its height whether or not it has anything to say.
- Once meetings exist, the drop slot goes compact so rows show on the first screen.
- A recording can be dropped anywhere in the window. A drop veil covers the window while one is dragged over it.
- `/` focuses search on Home.
- Every transcript line has a direct edit (pencil) button beside its menu button.
- Choosing an export format downloads it at once.
- The tabs and the transcript search stick under the ribbon (from 721px wide), and the tab row keeps its height on Summary, where the search box keeps its room unseen.
- The masthead carries an engine chip once setup is ready: a chip icon with "Local · GPU" or "Local · CPU", or a cloud icon with "Cloud". It links to Settings, Transcription. The Cloud state is the outlined one, because it means audio leaves the computer. Below 720px it is the icon alone, and it is hidden inside a meeting, where the back link needs the room. Home has no ready line and no privacy line; the chip replaces both.
- Theme and design both follow `[data-theme]` and `prefers-color-scheme`.

## Jadual Siaran (default)

### Overview

**Creative North Star: "Jadual Siaran"**

Every meeting is a programme on the user's own broadcast schedule: who is on, when, and what comes next. The model is an RTM-era printed programme listing. A broadcast-navy masthead sits over a cool listing-paper ground. Programmes sit in square-cut slots divided by hairline rules, and big condensed times are set in tabular figures. One hot colour, the On Air red, marks what is live and what has failed. Eight speaker hues act as programme colours, in the speaker ribbon, on speaker names, and in the speaking-time split.

The system is in Operate mode. The task is to drop a recording, wait, and download the transcript, so the world comes through in precise details rather than decoration: the slot grid, the times, the EPG lane ribbon with its gliding playhead, and status shown by form as well as colour. Density is that of a listing. Rows are at least 80px tall and every control is at least 44px. Reading surfaces hold a 72ch measure. Light and dark themes follow the OS, and the masthead lets the user override the choice. Dark mode is a night broadcast: navy ground, a near-black masthead and a pale-blue action plate.

Provenance: the UI ships no rasters. Everything is drawn in CSS and inline SVG. The icons are Lucide (lucide-static, ISC licence), vendored as SVG in `static/icons/` with `LICENSE.txt`. Barlow and Barlow Semi Condensed are self-hosted woff2 files in `static/fonts/` under the SIL OFL (`OFL.txt`). Alpine.js is vendored in `static/vendor/`. Nothing loads from a CDN.

**Key Characteristics:**
- A broadcast-navy masthead over a cool paper ground, with white sheets for work surfaces.
- Square-cut listing slots separated by 1px hairlines rather than cards with shadows.
- Barlow Semi Condensed in tabular figures for every time, label, heading and number.
- One reversed plate per screen for the single next action.
- On Air red only for the live moment and for failure.
- Status shown by form as well as colour: outlined, striped, solid, struck.
- Eight speaker programme colours, tuned separately for each theme.

### Colors

The palette is a cool listing paper with navy structure, one red signal lamp, an amber for waiting, and eight programme colours for speakers. The light values are the defaults. The `-dark` keys hold the dark-theme overrides of the same roles, and `static/css/tokens.css` is the source of truth.

#### Primary
- **Broadcast Navy** (`masthead`, `action`, `processing`): the shell, and the same navy for the reversed action plate and for processing stripes. In dark mode they separate: the masthead becomes Night Navy (`masthead-dark`), the plate becomes Pale Plate Blue (`action-dark`) with navy text, and processing becomes Signal Blue (`processing-dark`).
- **Plate Hover Navy** (`action-hover`): the hover state of the plate, and only that.

#### Secondary
- **On Air Red** (`on-air`): the playhead and its lamp, the On Now lamp, the current transcript line, failure text and failed status, and destructive actions. Its pale tint (`on-air-soft`) fills failed pills, error bands and the danger button at rest.

#### Tertiary
- **Queue Amber** (`next-fill`): the outline of queued pills, the plain cloud-upload warning (an amber 2px outline over a 22% amber fill), and the focus ring (`focus`). **Queue Amber Text** (`next`) is the darker amber for the queued label in light mode, where `next-fill` does not reach text contrast.
- **Speaker programme colours** (`spk-0` to `spk-7`): blue, green, burnt orange, magenta, teal, violet, rust and olive. In light mode each is text-safe (at least 4.5:1) on both sheet and paper, and the dark set is lifted to stay legible on navy. They colour the ribbon lane blocks, the Speakers list, speaker names in the transcript, and the speaking-time bars. Hues go to speakers by talk-time rank, so the top eight keep `spk-0` to `spk-7` in every place they appear. Everyone beyond the eighth, and the unknown speaker, take `ink-2`.

#### Neutral
- **Listing Paper** (`paper`): the page ground, and the hover fill for rows, tabs and quiet buttons.
- **Sheet White** (`sheet`): work surfaces such as the schedule, transcript, summary, settings modal, menus and dialogs.
- **Hairline** (`rule`) and **Strong Hairline** (`rule-strong`): slot dividers and outlines. Use `rule-strong` for control strokes, the ribbon frame and the edge under the tabs.
- **Ink** (`ink`) and **Ink Two** (`ink-2`): primary and secondary text. Secondary covers meta lines, durations, tick labels and placeholders.
- **Search Hit** (`hit`) and **Selection** (`selection`): the search-match highlight and text selection.

#### Named Rules
**The One Plate Rule.** Each screen has exactly one reversed plate (`action` fill with `on-action` text), and it carries the single next action. That is the drop slot on Home, the Download split button on a meeting, and "Set up everything" while the readiness panel is open, in which case the drop slot is switched off into a dashed paper outline. Everything else is an outline, plain text, or a low-value status chip.

**The On Air Rule.** Red means live or failed, and nothing else. The live uses are the playhead, the lamps and the current transcript line. Failure is always also struck through and carries an icon, so the colour never carries the meaning alone.

**The Status-By-Form Rule.** Each status has its own form as well as its colour. Queued is an amber outline, processing is drifting navy stripes, ready is a solid low-value fill, and failed is a red outline with a warning icon plus struck-through red time and title. A new status needs a new form, not just a new hue.

### Typography

**Display Font:** Barlow Semi Condensed 600/700 (falling back to Arial Narrow and Segoe UI)
**Body Font:** Barlow 400/500/600 (falling back to Segoe UI and system-ui)
**Label/Mono Font:** Cascadia Code, then Consolas and DejaVu Sans Mono, for shell commands, paths and inline code only

**Character:** a condensed grotesque used as the slot face, the way a printed listing sets its times, next to its own wider sibling for reading. They come from one family, so the pair reads as a single voice at two widths.

#### Hierarchy
- **Display** (700, clamp 30px to 44px, line-height 1.15): only the drop-slot headline, "Next recording".
- **Time** (700, 36px, line-height 1, tabular figures): the recording length in each schedule row's slot (`1:52:07`, `42:10`; a muted `--:--` until known), the biggest numbers on screen.
- **Headline** (700, 30px, line-height 1.15): the meeting title and the readiness panel title.
- **Title** (700, 22px, line-height 1.15): the wordmark, the schedule group titles (On now, Next, month headings such as September 2026), and the titles of settings sections, dialogs and summary blocks.
- **Row Title** (Barlow 600, 20px, line-height 1.15): meeting titles on schedule rows, cut with an ellipsis on one line.
- **Transcript** (Barlow 400, 18px, line-height 1.65, max 72ch): the text of transcript lines.
- **Body** (Barlow 400, 17px, line-height 1.55): UI body copy and inputs.
- **Small** (Barlow 400, 15px): secondary lines, hints and meta.
- **Label** (700, 17px, 0.02em): text on plates, tabs, the ribbon clock and speaker names. **Label Small** (600, 15px) is for outline buttons, the language toggle and the back link.
- **Status** (700, 15px, 0.03em, uppercase): status pills only, plus check states at 14px.
- **Meta** (600, 14px, tabular figures): ribbon tick labels and speaker chips.

#### Named Rules
**The Slot Face Rule.** Times, durations, counts, labels and headings use Barlow Semi Condensed, and any number uses tabular figures. Durations and percentages are right-aligned so their digits line up down the listing. Running text never uses the slot face.

**The 14px Floor Rule.** Nothing is smaller than 14px (`0.875rem`), anywhere, including tick labels and chips.

**The Real-Code Rule.** Monospace appears only where the user would copy or recognise literal code: install steps, file paths, and inline code in summaries.

### Layout

The layout is a single centred column up to 1200px wide, with 24px side padding (16px below 720px) under a sticky 64px masthead. Spacing sits on a 4px base: 4, 8, 12, 16, 24, 32, 48 and 64px. Home stacks the readiness panel (only while setup is unfinished), then the full-width drop slot and the schedule groups. Which engine is in use is shown by the chip in the masthead.

A schedule row is a three-column grid: the length slot (8.75rem), title with a date-and-time meta line and the quick-summary area, and the status cell (pill, plus the eye button on ready rows). The row in focus expands beneath, indented to the title column, to show the stage, the time left and the striped progress bar. Below 900px the slot face sits above the title and the status cell drops beside the body. Above the schedule sits a toolbar (search, All / Ready / In progress / Failed segmented filter, result count); finished rows load 30 at a time under month headings with a "Show more (N left)" button.

On the meeting view, the ribbon is sticky directly under the masthead, and from 721px the tab row with its search box sticks directly under the ribbon. It holds play/pause, the clock, the EPG track (which takes the remaining width), and the Download split button at the right end. The transcript is a three-column listing: time (5.5rem), speaker (11rem) and text (72ch max). Below 900px the ribbon wraps the track onto its own full-width row. Below 720px the transcript text drops under the time and speaker. Each line also carries the pencil edit button before its menu button. Once meetings exist, the drop slot shrinks to one line of action and one line of options (from 901px wide) so the first rows are on the first screen.

The design target is desktop down to 1024px. Narrower widths stay usable and never scroll sideways.

**The 44 Rule.** Anything clickable is at least 44px in its smaller dimension (`--target`). Inline edit, search and stepping controls, chips that act as links, and select-as-text options all meet this.

### Elevation & Depth

The system is flat. Resting surfaces get their depth from tone (sheet on paper) and 1px hairlines, never from shadow. Shadows exist only on layers that float above the page, and they are tight and neutral (ink-tinted in light, black in dark), tokenised as `--shadow-pop` and `--shadow-modal`. Inset 1px strokes, done with `box-shadow: inset`, are used as borders for selected choices, the search box and the current transcript line. They are strokes, not elevation.

#### Shadow Vocabulary
- **Menu lift** (`--shadow-pop`: `0 2px 6px`, ink at 16% / black at 45% in dark): the download format menu and the overflow menu.
- **Dialog lift** (`--shadow-modal`: `0 4px 10px`, ink at 22% / black at 55% in dark): confirmation dialogs, over a backdrop of 62% navy.


#### Named Rules
**The Hairline Rule.** Use a 1px rule in `rule` or `rule-strong` to separate listings, rows, sections and the tab header. If a resting surface seems to need a shadow, it needs a hairline.

### Shapes

Listings are square-cut, and only things you operate soften. Slots, rows, the transcript sheet, pills, chips, progress bars and the ribbon track use a 3px radius (`rounded.slot`). Buttons, inputs, choice tiles and the search box use 6px (`rounded.control`). Floating panels (menus and dialogs) use 8px (`rounded.panel`). The only circles are the signal lamps: the On Now lamp (12px) and the playhead lamp (13px).

Borders carry state. A 1px `rule-strong` stroke marks a quiet control at rest. A 2px ink stroke marks a field being edited in place, such as a title or speaker name. A 2px amber stroke marks queued status and the cloud warning. A 2px red stroke marks failure and danger. A 2px dashed stroke marks a switched-off drop slot. Editable text (the drop-slot options and speaker names) is marked with a dashed underline that turns solid on hover.

### Components

#### Buttons
Buttons are plain, firm and labelled in the slot face.
- **Shape:** gently softened corners (6px), at least 44px tall.
- **Plate:** `action` fill with `on-action` text in Label type, 16px to 24px side padding, hover to `action-hover`. Use it for one action per screen only (see The One Plate Rule).
- **Link field (optional):** only when Settings turns YouTube links on. One line under the plate-inverse button: a transparent field and an "Add link" button, both outlined in `on-action` like the segmented groups, so the reversed button stays the single filled control. On a phone the button wraps under the field.
- **Plate inverse:** the button on the drop slot. It reverses the plate, with an `on-action` fill and `action` text, fades to 0.88 opacity on hover, and gets a double focus ring (2px plate colour, then 5px `on-action`).
- **Outline:** transparent with a 1px `rule-strong` stroke and ink text in Label Small. It fills with paper on hover. Icons sit to the left at 20px.
- **Danger:** a red-tint fill with a 2px red stroke and red text. On hover it inverts to a solid red fill with sheet-coloured text.
- **Icon buttons:** 44px squares. On the masthead they use a 1px `on-masthead-2` stroke and a 16% white wash on hover. On the page they use the plain variant with a `rule-strong` stroke and paper on hover.
- **Download split:** a plate split into the action ("Download .txt") and a 44px chevron, divided by a 38% `on-action` hairline. The chevron opens the format menu, and the last format used becomes the default.

#### Chips
- **Status pills:** 32px tall, 3px radius, uppercase Status type, with an optional 18px icon. Queued, processing, ready and failed each take their own form (see The Status-By-Form Rule). In setup rows an idle pill uses a 2px `rule-strong` outline.
- **Speakers button and list:** one 44px outlined button, "Speakers · N", sits left of the ribbon track and opens a popover (dialog, Esc closes) listing every speaker by talk time with colour swatch, name, time and share, a rename action and a jump to their next turn. A filter field appears above 10 speakers. The ribbon draws at most six lanes: the top five speakers and one neutral "Others (N)" lane.
- **Segmented radio groups:** language and speaker count are `role=radiogroup` bars of 44px segments with arrow-key selection. On sheets the chosen segment is filled with `selection`, set bold and ringed in `ink`; on the drop plate it reverses to `on-action` fill with `action` text and the rest outlined.
- **Diarization note:** when the speaker count is implausible for the recording length, a plain note under the meeting header (alert-triangle icon in `next`, never a plate) offers to re-detect with a fixed number.

#### Cards / Containers
- **Corner Style:** 3px for listings, 8px for floating panels.
- **Background:** sheet on paper. The readiness head is a plain sheet, not a plate.
- **Shadow Strategy:** none at rest (see Elevation & Depth).
- **Border:** a 1px `rule` frame, with `rule` hairlines between rows.
- **Internal Padding:** schedule rows 12px by 16px. The summary and setup rows use 24px. The readiness head uses 32px by 48px.

#### Inputs / Fields
- **Style:** a sheet fill, 1px `rule-strong` stroke, 6px radius, 44px tall, in Body type. Selects hide the native arrow and draw a Lucide chevron.
- **Focus:** a 3px amber outline at 2px offset, plus a 2px ink ring so it holds on white, paper and navy. The search box applies this to the whole box through `:focus-within`.
- **In-place edit:** title and speaker inputs switch to a 2px ink stroke in the slot face. Enter or blur saves, and Esc cancels.
- **Choice tiles:** a native radio inside a full-tile label. When selected, the tile gets an ink stroke plus a 1px ink inset.
- **Error / Disabled:** errors are red text with a warning icon. Disabled controls drop to 0.45 to 0.6 opacity, and the locked drop slot goes to paper with a dashed outline.

#### Navigation
- **Masthead:** a sticky 64px navy bar. The NoteRecall wordmark (Title type) is on the left, with a "Back to schedule" outline link once a meeting is open. On the right are the BM/EN segmented toggle (pressed state inverts to white with navy text), the theme toggle and the Settings gear.
- **Update indicator:** when a newer version exists, a quiet 44px outlined chip (download icon in amber, "Update available") sits left of the language toggle and links to `#settings/updates`; its accessible name carries the version ("Update available: version 0.2.0"). Below 720px it is icon-only. It is never a modal or a badge that nags, and it disappears once the app is current.
- **Tabs:** Transcript and Summary share one hairline header with the search box. A tab is 44px tall in Label type with `ink-2` text, and the selected tab gets ink text and a 3px ink bottom bar.
- **Settings modal:** a centred native dialog, 880px wide and one fixed height (`min(720px, 85dvh)`) on every tab, full-screen below 720px, over a 62% navy backdrop. A tab bar (General, Transcription, Speakers, Summary, Setup, Updates, About) is a `tablist` with roving tabindex and Left/Right/Home/End keys; it never wraps, scrolls sideways with scroll-snap when tabs overflow, scrolls the active tab into view and fades the edge that hides more. Only the panel scrolls. Sections inside a panel are divided by hairlines; every field autosaves and shows a saved/saving/not-saved state beside its section title. Hashes `#settings` and `#settings/<tab>` deep-link; closing restores the earlier route and returns focus to the gear. Speaker detection and Summary are lists of providers (name, description, Active / Not found / Standby pill) so a new model or key slots in as another row.

#### Updates tab
The Updates tab is a settings section like the others, with no new components. It lists the current version and how the app was installed in a facts list, then one line of reassurance ("Your meetings, settings and downloaded models are kept."). A 44px outline "Check for updates" button reports "You're up to date" on a paper note, or, when a release exists, a sheet panel with a 2px `action` stroke: the heading "Version X is available", the single Plate button "Update now" (disabled and paper-toned with the reason beside it when an update cannot run), and the release notes as plain pre-wrapped text, never HTML. Applying swaps the panel for the same setup rows used by Setup (pending, processing, ready and failed pills) (get the new version, update packages, restart), then a spinner line "Restarting NoteRecall…" until the new version answers and the page reloads itself. Spinners stop under `prefers-reduced-motion`.

#### Speaker Ribbon (signature)
The sticky ribbon is the audio player, drawn as an EPG lane grid. A 56px paper track with a `rule-strong` frame holds one lane per speaker. Lanes are 3 to 10px tall, a 70% hairline fill carrying blocks in the speaker colour. Faint vertical ticks with tabular Meta labels sit at round steps (1 to 120 min), at least 60px apart. A 3px On Air playhead with a 13px lamp crosses every lane and glides 220ms on the exponential ease-out. Clicking anywhere on the track seeks the audio and scrolls the transcript there. The current transcript line takes an 8% red wash with a 45% red inset stroke, and its time turns red.

#### Schedule Row (signature)
The recording length in Time type, a Row Title with an inline 44px pencil edit, a meta line with date and time (`17 Sep 2026 · 17:31`), a quick-summary area (small slot-face label "Quick summary", then the gist clamped to two lines, or a muted "Not available yet" so every row has the same shape), and a status pill with, on ready rows, a 44px eye button that opens the meeting. The title of a ready row is its link, stretched over the whole row, and focus draws a 3px amber outline inset around the row. The processing row expands to show its stage, "about N min left" and a 10px striped bar. The stripes drift at 900ms, and the On Now group title carries a pulsing red lamp (1600ms). A failed row is struck through in red and shows its error message and a Retry outline button.

#### Listening controls
Two 44px outline buttons sit between Play and the clock: back 5 seconds (rotate-ccw icon) and playback speed, a tabular Label Small figure ("1.25×") that steps upward on each press and wraps. When the speed is not 1× its stroke goes to 2px ink, so the state is carried by form, not colour. Player keys work anywhere on a meeting page unless the user is typing or a menu, the tabs, the slider or a dialog owns the key; `?` opens a plain dialog that lists them as `kbd` chips (3px radius, paper fill, `rule-strong` stroke, slot face).

#### Correcting a transcript
- **Edit button:** each line has a 44px pencil button beside its menu button, shown on hover, focus, the current line and the open line (always visible where hover does not exist). It opens the in-place editor directly.
- **Line menu:** each line ends in a 44px "more" button that appears on hover, focus or while open (always visible on touch widths). It opens a floating menu (8px radius, the popover shadow): Edit text, Restore the original (edited lines only), Delete this line (danger text; a second press on the same item confirms), then "Who said this" as menu radios with speaker swatches, a whole-turn checkbox and "A new speaker".
- **In-place editor:** the line's text becomes a textarea with a 2px ink stroke in transcript type, on the same measure. Enter saves, Esc cancels, Ctrl+Space plays or pauses. Under it sit Save (the *key* button: a 2px ink outline, never a plate, so The One Plate Rule holds), Cancel and "Play this line".
- **Edited mark:** a small outlined "edited" chip in Meta type after the text. It is a fact, not a warning, so it never uses On Air red.
- **Merging speakers:** the Speakers popover's rows gain a merge button. Pressing it turns the list into a chooser ("Merge Speaker 3 into which speaker?"); picking a target shows a one-line confirmation with the number of lines that will move.
- **Discard and warnings:** discarding corrections and re-transcribing a corrected meeting ask first in the standard dialog, with a danger button.

#### Search results on the schedule
When the search words were spoken in a meeting, its row grows a block under the quick summary: a slot-face label ("Said here 12 times"), up to three moments (time, speaker, the line with the words marked in the same highlight as the in-meeting search) and a link to the rest. Each moment is a 44px link that opens the meeting at that second.

#### Reading while it works
A processing row carries a text link with the eye icon, "Read it as it is transcribed". The waiting page shows the status pill, stage and bar as before, then a heading with a line count and the lines so far in the transcript's own list style (time in the slot face, text in transcript type), without speakers. The page follows the newest line only when the reader has scrolled to the end.

#### Motion
Motion is quiet and functional. Hover and press changes take 140ms and UI movement 220ms, all on `cubic-bezier(0.16, 1, 0.3, 1)`. The only authored moment is the gliding playhead. Under `prefers-reduced-motion`, the stripes, lamps, spinners and transitions stop.

### Do's and Don'ts

#### Do:
- **Do** take every colour, size, space and duration from the custom properties in `static/css/tokens.css`, and define each new colour for both themes.
- **Do** give each screen exactly one reversed plate, and switch competing plates off (as the locked drop slot does) rather than letting two coexist.
- **Do** set times, durations and counts in Barlow Semi Condensed with tabular figures, right-aligned in columns.
- **Do** show status by form as well as colour, and give failure a struck-through form plus a warning icon.
- **Do** separate listings with 1px hairlines and keep slots at a 3px radius.
- **Do** use vendored Lucide SVGs from `static/icons/` for every icon, at 18px to 24px.
- **Do** keep every clickable target at least 44px and every text size at least 14px.
- **Do** put every string in both `static/i18n/en.json` and `ms.json`.

#### Don't:
- **Don't** use On Air red for decoration, emphasis or brand. It means live or failed.
- **Don't** add a sidebar meeting list beside a white canvas, or SaaS stat cards. In this design the schedule is the only meeting list (the side rail belongs to Meja).
- **Don't** use monospace for UI text, numbers or labels. It is for commands, paths and code only.
- **Don't** put eyebrow labels above headings, gradient text, or thick coloured side borders on callouts. The warning is an amber fill with a full outline.
- **Don't** use emoji or Unicode glyphs as icons.
- **Don't** shadow resting surfaces. Shadows belong only to menus and dialogs.
- **Don't** load fonts, icons or scripts from a CDN.

## Meja (workbench)

Active with `<html data-design="meja">`. Tokens: `static/css/designs/meja.tokens.css`. Rules: `static/css/designs/meja.css`, scoped through `:where()` so each rule weighs the same as the base rule it replaces and wins by load order.

### Overview

**Creative North Star: "Meja"**

The meeting list is a bench you work down. A graphite bar, flat sheets on a grey-green ground, hairlines instead of cards, one small radius, and the system UI face. The list is a table of 40px rows, so many recordings are visible at once, and with a meeting open on a wide window the list stays beside it as a sticky left rail. One highlighter colour, a bright yellow-green, marks the three things you are looking for: the current transcript line, search hits and the open row. Pine green is the colour of the primary button. Red is only the playhead and failure.

Meja is in Operate mode with the density turned up. Density comes from rows and from removing decoration, never from tiny text, so the 14px floor still holds. There are no font files; the face is whatever the system provides. Light and dark follow the OS or `[data-theme]`. Dark is a near-black graphite with a pale mint action.

**Signature:** the highlighter (`--mark` with `--mark-ink`) on the current line, search hits and the open row, plus the two-pane layout from 1100px.

**Do not copy from the other designs:** Jadual's reversed navy plate, condensed slot face and 80px rows; Minit's serif, centred sheet, numbered register and stamps.

**Key Characteristics:**
- A 48px graphite masthead, and no other coloured chrome.
- The list as a table: title, date, length, quick summary and status in columns, 40px rows (48px on touch).
- From 1100px wide, an open meeting sits beside the list (a 22.5rem sticky rail) instead of replacing it.
- One highlighter for the current line, search hits and the open row.
- Pine for the primary button. Red only for the playhead and failure.
- Hairlines and flat sheets; shadows only on menus and dialogs.
- Honest deviations from the default design: the transcript is 16px (Jadual's rule is 18px), and mouse targets are 36px (44px under `pointer: coarse`). Some controls are smaller still (see Layout).

### Colors

Graphite and pine with one highlighter. The light values are the defaults; the dark set applies under `prefers-color-scheme: dark` and `[data-theme="dark"]`. `meja.tokens.css` is the source of truth. The eight speaker colours are the same as Jadual's in both themes.

#### Primary
- **Pine** (`action`, `processing`): light `#0e5a4a`, hover `#137060`, text `#ffffff`. Dark: Mint `#7fd8c0`, hover `#9ee6d2`, text `#0b1512`. The primary button, links in rows and the summary, the selected tab bar, saved ticks and processing.
- **Graphite** (`masthead`): `#1b2624` with text `#f2f6f4` and secondary text `#8fa39d`. Dark `#0b100f`, `#e7efec`, `#6f837d`. The masthead, the Settings title bar, and the chosen segment of a segmented group.

#### Secondary
- **Highlighter** (`mark`, `hit`): `#e4f060` with ink `#141d1b` (`mark-ink`). Dark `#d3e04a` with `#10160f`.
- **Red** (`on-air`): `#bf2a1c`, tint `#f9e4e0`. Dark `#ff6f61`, tint `#3a1b17`. The playhead, failed pills, struck failed rows, error text and destructive actions.

#### Tertiary
- **Queue Amber** (`next-fill` `#dba313`, `next` `#7d5600`): queued pills and the cloud warning. Dark: both `#f0b93a`.
- **Focus Blue** (`focus`): `#1f63e0`, dark `#8ab4ff`. The 2px focus ring, and nothing else.
- **Processing tint** (`processing-soft`): `#d6e8e2`, dark `#1c3a33`. Progress tracks and the processing pill.
- **Selection** (`selection`): `#cbe6dd`, dark `#24463e`.

#### Neutral
- **Bench** (`paper`) `#e8ecea` / dark `#111716`: the page ground, quiet hover fills, the ribbon track.
- **Sheet** (`sheet`) `#fbfcfb` / dark `#19211f`: the list, the transcript, menus, dialogs.
- **Rule** (`rule`) `#d2d9d6` / dark `#2b3835`, **Strong Rule** (`rule-strong`) `#9aa7a3` / dark `#465752`: row dividers and control strokes.
- **Ink** (`ink`) `#141d1b` / dark `#e7efec`, **Ink Two** (`ink-2`) `#4a5955` / dark `#9db0aa`.

#### Named Rules
**The One Highlighter Rule.** The highlighter means "this is what you are looking at": the current transcript line (its words, over a 12% wash on the row), search hits, and the open row in the list. It is never a button fill or decoration.

**The Pine Rule.** Primary buttons are pine: the drop strip, the setup panel, dialogs, the Download split button and the update button. There is no reversed plate. Each must still be the one next action in its region.

**The Red Rule.** Red is the playhead and failure, and nothing else. Failure also carries an icon and a struck-through title and length.

**The Status-By-Form Rule** holds: queued is an amber outline, processing is pale drifting stripes, ready is a pine check with plain text, failed is a red outline with a warning icon.

### Typography

**Face:** the system UI face for everything (`--font-body` and `--font-slot` are one stack: Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, Helvetica Neue). **Code:** Cascadia Code, then Consolas and DejaVu Sans Mono, for commands, paths and inline code only. No font files are loaded.

**Character:** plain and neutral, so the content and the rows carry the page. Weight (500 to 700) does the work that the condensed face does in Jadual.

#### Hierarchy
- **Title** (700, 22px, line-height 1.2): the meeting title, the first-run drop headline and the readiness title.
- **Heading** (600, 17px): section headings in Settings and the summary; dialog titles at 700.
- **Body** (400, 15px, line-height 1.45): UI copy and inputs; buttons and row titles at 600.
- **Transcript** (400, 16px, line-height 1.5, max 78ch): the text of transcript lines. Smaller than Jadual's 18px.
- **Small** (14px): dates, hints, pills, speaker names (600) and times in the transcript.
- **Meta** (14px): ribbon tick labels, `kbd` chips and the edited mark. This is also the floor.
- **Length** (500, 15px, tabular, right-aligned): the recording length in the list, with the unit in 14px.

#### Named Rules
**The 14px Floor Rule** holds. **The Tabular Rule:** lengths, times, counts and the ribbon clock use tabular figures. **The Real-Code Rule** holds.

### Layout

A full-width page up to 1680px (`--page-max`), 24px side padding (16px below 720px), under a sticky 48px masthead (`--masthead-h`). Spacing is the same 4px scale. Controls are 36px tall (`--target`), 44px under `pointer: coarse`, where list rows also grow from 40px to 48px (`--row-h`).

**Home.** A drop strip, a toolbar (search up to 28rem, the filter, the count), then the list. On first run the strip is a roomy dashed bench slot. Once meetings exist it is one compact strip (icon, title, button, hint or upload status) and, from 1240px wide, the options join the same line.

**The list.** Each row is a five-column grid: title (flexible, at least 12rem), date (10.5rem), length (5.5rem, right-aligned), quick summary (one truncated line) and status (9.5rem). Rows are at least 40px and separated by hairlines; the pencil appears on hover or focus (always on touch). Below 900px a row becomes two lines (title and status, then date and length) and the quick summary is hidden. Group titles are 14px/600 in `ink-2`.

**The meeting.** The ribbon is a flat bar with hairlines above and below, directly under the masthead: play (an ink-filled square button), back 5 seconds, speed (highlighter fill when not 1x), the clock, the Speakers button, the 56px track and the Download split button. From 721px the tab row (tabs left, search right) sticks under it. A transcript line is a four-column grid: speaker (7rem), time (3.25rem, right-aligned), text (up to 78ch) and the tools. The speaker name shows on the first line of a run only. Below 900px the speaker column is 6rem; below 720px the speaker sits above the time and text.

**Two panes, from 1100px wide.** With a meeting open, the view becomes two columns: the list as a sticky left rail (`--rail-w`, 22.5rem, full height under the masthead, its own scroll, a hairline on its right) and the meeting in the right pane, which scrolls with the window. The rail keeps only what helps you move between meetings: a compact "Choose a recording" button, the search box, the filter at full width, and the list. Its rows are two lines (title, then date and length) with the status pill and eye button hidden; the open row is highlighted. Below 1100px a meeting is a single pane and the list is its own screen.

**Honest deviations from the baseline.**
- Mouse targets are 36px, not 44px, and 44px under `pointer: coarse`.
- Some controls are smaller than the target on purpose: the masthead's Back link, language segments and update chip are 32px; in the rail the button is 32px, the filter options 30px and the pencil 28px; list pills are 26px. The list's eye button keeps a 44px hit area through negative margins so the row stays 40px.
- The transcript is 16px, not 18px.

### Elevation & Depth

Flat, as in the default design. Only menus and dialogs float, with larger, softer shadows than Jadual's.

- **Menu lift** (`--shadow-pop`): `0 6px 18px -4px` at 28% plus `0 1px 3px` at 18%, graphite-tinted (`rgb(14 24 22)`). Dark: black at 60% and 50%. Menus and the Speakers popover.
- **Dialog lift** (`--shadow-modal`): `0 18px 44px -10px` at 42% plus `0 2px 6px` at 20%. Dark: black at 70% and 50%. Dialogs and the Settings modal, over a backdrop of the masthead colour at 55%.
- The drop veil is the masthead colour at 82%, with a sheet box and a 2px dashed pine outline.

**The Hairline Rule** holds.

### Shapes

One small radius. Slots and controls are 4px (`--r-slot`, `--r-control`). Panels (the list, the transcript, dialogs, the Settings modal) are 6px (`--r-panel`). Menu items, `kbd` and the edited mark are 3px. The playhead lamp is a 9px square with a 1px radius, not a circle.

Borders carry state. A 1px `rule-strong` stroke is a control at rest (`ink-2` on hover). A 1px ink stroke is a field edited in place. The focus ring is 2px in `focus` at 2px offset. A 1px dashed `rule-strong` stroke is the drop strip (pine on hover or while a file is over it).

### Components

#### Buttons
- **Primary** (`plate-btn`, `btn--solid`, `btn--key`, the Download split): pine fill, `on-action` text, 600, 36px, 4px radius; hover to `action-hover`. In the split the chevron is a 36px square divided by a 30% `on-action` hairline.
- **Default** (`btn`): a sheet fill, 1px `rule-strong` stroke, ink text in 14px/600; paper fill and an `ink-2` stroke on hover.
- **Danger:** a sheet fill, 1px red stroke, red text; red tint on hover.
- **Text button:** transparent, `ink-2`, a faint ink wash on hover.
- **Icon buttons:** 36px squares. On the masthead they have no stroke and a 12% wash on hover; on the page a `rule` stroke.

#### Chips
- **Status pills:** 26px tall, 4px radius, 14px/600 in sentence case. Queued: 1px amber outline. Processing: a 1px outline over pale stripes drifting at 1200ms. Ready: no fill, `ink-2` text and a pine check. Failed: red tint, 1px red outline, warning icon. Idle: 1px `rule-strong` outline.
- **Speakers button and popover:** a 36px outlined button opening a popover with 12px square swatches, names, time and share, rename and merge. The merge target row takes the highlighter.
- **Segmented groups:** one hairline box of 36px options; the chosen option is graphite with light text.
- **Edited mark:** a small paper chip with a `rule` stroke after the text.

#### Cards / Containers
There are no cards. The list, the transcript, the setup panel and the summary are flat sheets with a 1px `rule` frame and 6px radius, divided inside by hairlines. The summary has 16px by 24px padding.

#### Inputs / Fields
A sheet fill, 1px `rule-strong` stroke, 4px radius, 36px tall, in Body type; the stroke goes to `ink-2` on hover and ink on focus, with the 2px ring. The search box is 18rem in a meeting and up to 28rem on Home, with the ring on the whole box. In-place edits (title, speaker, line text) use a 1px ink stroke.

#### Navigation
- **Masthead:** 48px graphite. The wordmark (15px/700) on the left, the Back link (outlined, 32px) once a meeting is open, and on the right the BM/EN toggle (pressed inverts to a light fill with graphite text), theme and Settings. The update chip has a highlighter-coloured outline and icon.
- **Tabs:** 36px, 15px/600, `ink-2`, with a 2px bottom border that is pine when selected, over a hairline under the row.
- **Settings modal:** a 48px graphite title bar over a sheet, 860px wide at most, at the shared fixed height (`min(720px, 85dvh)`), full screen below 720px. Sections are divided by hairlines; the chosen choice tile has a pine stroke and an 8% pine wash.

#### The list row (signature)
Described under Layout. The open row is filled with the highlighter and its text turns `mark-ink`; the row you came back from has a 2px focus outline and a faint wash. A processing row opens one line of stage, striped bar and the read link. A failed row shows its error and Retry on one line.

#### Speaker ribbon
A 56px paper track with a `rule` frame and 4px radius, lanes in the speaker colours, ticks with 14px tabular labels, and a 2px red playhead with a 9px square lamp.

#### The transcript line
Speaker (600, 14px, dotted underline when it can be renamed), time (14px, tabular), text, then the pencil and "more" buttons (36px, 18px glyph, shown on hover, focus or while open). The current line is the signature: the highlighter runs over the words themselves (cloned across wrapped lines, with a 2px halo so nothing moves), over a 12% highlighter wash on the row. Search hits use the same colour, and the current hit gets a 2px ink outline.

### Do's and Don'ts

#### Do:
- **Do** take every colour, size and space from `meja.tokens.css`, both themes.
- **Do** use the highlighter only for the current line, search hits and the open row.
- **Do** keep rows at `--row-h` and let density come from removing decoration, not from text below 14px.
- **Do** keep the list in the rail from 1100px wide when a meeting is open, with its search and filter.
- **Do** keep the hit area of anything a finger may press at 44px under `pointer: coarse`.
- **Do** show failure with an icon and a struck-through title as well as red.

#### Don't:
- **Don't** use the highlighter as a button or banner fill, or red for anything but the playhead and failure.
- **Don't** add card shadows, thick coloured side borders, gradient text or eyebrow labels.
- **Don't** import Jadual's navy plate, condensed face or 80px rows, or Minit's serif, centred sheet or stamps.
- **Don't** ship a font file for this design; it is system UI only.
- **Don't** show the rail below 1100px wide; the single pane is correct there.

## Minit (minutes)

Active with `<html data-design="minit">`. Tokens: `static/css/designs/minit.tokens.css`. Rules: `static/css/designs/minit.css`, scoped under `:root[data-design="minit"]`.

### Overview

**Creative North Star: "Minit"**

A meeting is a set of minutes: one centred sheet of white bond on a lilac-grey desk, set in a book face. Home is a numbered register of meetings. Inside a meeting, who spoke and when hangs in the left margin and the words run in a column beside it, the way minutes are typed. Status is drawn as rubber stamps in stamp-pad violet, each state with its own form. There is no coloured masthead: the letterhead sits on the desk in the desk's own colour, with the wordmark in serif.

Minit is the most generous of the three: 44px targets, 16px UI text, 19px reading text at a 1.7 line height, and wide margins. Light and dark follow the OS or `[data-theme]`. Dark is a violet-black desk with a slightly lighter page and pale lavender ink.

**Signature:** the left margin (`--margin-col`, 9.5rem) with the speaker name over the time beside the transcript, and the stamps.

**Do not copy from the other designs:** Jadual's navy masthead and condensed times; Meja's highlighter, dense rows and rail. Do not put the serif on controls, and do not use red for anything but failure.

**Key Characteristics:**
- One centred sheet (`--page-max`, 60rem) on the desk, lifted by `--shadow-sheet`; edge to edge on a phone.
- Literata (vendored, OFL) for titles, the transcript and the summary; the system sans for everything you press.
- Home as a numbered register (CSS counters, two digits).
- Speaker and time in the left margin; above the text on phones.
- The current line gets a faint violet wash (`--wash`).
- Stamp violet is the single action colour. Red is failure only.
- Status pills are rubber stamps: outlined, spaced capitals, `--r-stamp`, rotated about -2deg, each state with its own form.

**Provenance.** Literata is two woff2 files in `static/fonts/` (`literata-400.woff2` and `literata-600.woff2`, about 42 KB together) with `OFL-Literata.txt`. Everything else is as in the default design.

### Colors

A white page on a lilac-grey desk with violet ink. The light values are the defaults; dark applies under `prefers-color-scheme: dark` and `[data-theme="dark"]`. `minit.tokens.css` is the source of truth. The eight speaker colours are Jadual's in both themes.

#### Primary
- **Stamp Violet** (`action`, `stamp`, `processing`): light `#482da3`, hover `#5a3dbd`, text `#ffffff`. Dark: Lavender `#b7a4ff`, hover `#cabcff`, text `#17132b`. Primary buttons, links, the selected tab bar, the playhead, the ready stamp, the current line's time, and processing.
- **Wash** (`wash`): `#f1eefb`, dark `#262142`. The current transcript line, the open register entry, the chosen segment and choice tile, and menu hover.

#### Secondary
- **Failure Red** (`on-air`): `#b3261e`, tint `#fbe7e5`. Dark `#ff6f64`, tint `#3b1820`. Failed stamps, struck failed titles, errors and destructive actions. Not the playhead.

#### Tertiary
- **Amber** (`next-fill` `#d99a00`, `next` `#7d5600`): the dashed queued stamp and the cloud warning. Dark: both `#f0b93a`. `focus` is the same amber (`#d99a00`, dark `#f0b93a`).
- **Processing tint** (`processing-soft`): `#e5e0f6`, dark `#2a2450`.
- **Search Hit** (`hit`): `#ffe7a1`, dark `#5a4a12`. **Selection** (`selection`): `#dcd4f6`, dark `#3a3170`.

#### Neutral
- **Desk** (`paper`) `#e6e5ee` / dark `#14121d`: the ground and, as `masthead`, the letterhead, with `on-masthead` `#1b1929` / dark `#ece9f6`.
- **Page** (`sheet`) `#ffffff` / dark `#1d1a2a`.
- **Rule** (`rule`) `#dcdae6` / dark `#302c45`, **Strong Rule** (`rule-strong`) `#a5a1ba` / dark `#524c72`.
- **Ink** (`ink`) `#1b1929` / dark `#ece9f6`, **Ink Two** (`ink-2`) `#555069` / dark `#aaa5c3`.

#### Named Rules
**The Single Ink Rule.** Violet is the only action colour: the button, the link, the selected state and the stamp. Nothing else on the sheet is saturated.

**The Stamp Rule.** Each status has its own form as well as its colour (see Chips). A new status needs a new form.

**The Failure-Only Red Rule.** Red appears only for failure, with the warning icon and a struck-through title. The playhead is violet.

### Typography

**Reading face:** Literata 400, and 600 to 700 (`--font-read`, falling back to Georgia, Cambria, Times New Roman, serif), for the wordmark, titles, the transcript, the summary, register titles and Settings headings. **Interface face:** the system UI face (Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto) for controls, labels, speaker names, times and dates. **Code:** Cascadia Code, Consolas, DejaVu Sans Mono, for commands, paths and inline code only.

**Character:** a book face for what was said, a plain sans for what you press.

#### Hierarchy
- **Title** (Literata 600, 32px, line-height 1.2; 26px under 720px): the meeting title and the first-run drop headline.
- **Heading** (Literata 600, 21px): dialog titles, summary block headings, the Settings title and the update name. The drop headline uses it once meetings exist. Register group titles are 18px.
- **Row title** (Literata 600, 19px, line-height 1.3): register entries.
- **Transcript** (Literata 400, 19px, line-height 1.7, max 66ch): the transcript, live lines and the line editor.
- **Summary body** (Literata 400, 17px, line-height 1.7).
- **Body** (system sans 400, 16px, line-height 1.55): UI copy, inputs, primary buttons (600).
- **Small** (15px): dates, lengths, hints, speaker names (600) and buttons.
- **Meta** (14px): times in the margin (500, tabular), tick labels, `kbd`, and stamps (700, 0.09em spacing, capitals). This is also the floor.

#### Named Rules
**The Book-Face Rule.** The serif is for reading and naming. Controls, times, dates and speaker names stay in the sans.
**The 14px Floor Rule** holds. **The Real-Code Rule** holds.

### Layout

A single sheet: `.page` and `.meeting` are `--page-max` (60rem) wide, centred on the desk, with a 32px inner margin (16px under 720px). The masthead is 56px (`--masthead-h`), in the desk colour, with a hairline beneath. The sheet starts 16px (Home) or 24px (meeting) below it and ends 64px above the bottom. Under 720px the sheet goes edge to edge, with no margin, radius or shadow.

**Home.** A quiet dashed tray (the drop slot: roomy on first run, compact once meetings exist), the toolbar and the register. Group titles are Literata with a strong hairline beneath.

**The register.** One numbered list across every group (a CSS counter on the schedule mount, advanced by each row). Each entry is a grid: a 2.75rem number column (two digits, right-aligned, `ink-2`), the title in Literata, a line of date, a middle dot and length, one line of quick summary, and the status stamp and eye button on the right. Under 720px the number column is 2rem and the stamp drops below the summary. The open entry has the wash.

**The meeting.** The ribbon is a hairline band across the sheet. From 721px the tabs and search stick under it and span the sheet's width on an opaque background. The transcript is a three-column grid: the left margin (`--margin-col`, 9.5rem), the text (66ch) and the tools. In the margin the speaker name sits right-aligned over the time. A run of lines by one speaker shows the name once, and a new run starts 16px lower. Under 720px the speaker and time share one row above the text. The summary has no box: reading text on the sheet at the same measure.

**The 44 Rule** holds: the time and speaker buttons are 44px tall on phones, and the pencil and menu buttons are 44px everywhere.

### Elevation & Depth

The sheet is the one resting object that casts a shadow, because it is a page on a desk. Nothing on the sheet does.

- **Sheet lift** (`--shadow-sheet`): `0 1px 2px` at 8% plus `0 12px 32px -12px` at 22%, violet-black (`rgb(28 26 43)`). Dark: black at 40% and 60%.
- **Menu lift** (`--shadow-pop`): `0 8px 22px -6px` at 28% plus `0 1px 3px` at 16%. Dark: black at 65% and 50%.
- **Dialog lift** (`--shadow-modal`): `0 22px 50px -12px` at 40% plus `0 2px 6px` at 18%. Dark: black at 75% and 50%. Dialogs and Settings sit over a scrim of the desk colour at 80%.
- The drop veil is the desk colour at 88%, with a sheet box and a 2px dashed violet outline.

### Shapes

The sheet is nearly square (`--r-slot`, 2px). Controls are soft (`--r-control`, 8px). Panels (menus, dialogs, the Settings modal, setup lists) are 10px (`--r-panel`). Stamps, `kbd` and code chips are 5px (`--r-stamp`). The play button and speaker swatches are circles. Progress bars are 8px tall with 4px ends.

Borders carry state. A 1px `rule-strong` stroke is a control at rest. A 1.5px violet stroke is a field edited in place, and the chosen segment (over a wash). The key button and the danger button have a doubled outline (1px stroke plus a 1px inset). A 1.5px dashed `rule-strong` stroke is the drop tray.

### Components

#### Buttons
- **Primary** (`plate-btn`, `btn--solid`, the Download split): violet fill, `on-action` text, Body 600, 44px, 8px radius; hover to `action-hover`. Its focus ring is a 2px page-colour gap then a 3px ink ring.
- **Default** (`btn`): transparent, 1px `rule-strong` stroke, ink text in Small 600; a 5% ink tint on hover.
- **Key button** (save in the line editor): transparent with a doubled violet outline and violet text, 700.
- **Danger:** transparent with a doubled red outline; solid red on hover.
- **Text button:** violet text, no stroke.
- **Icon buttons:** 44px with a `rule-strong` stroke on the desk and a 7% ink wash on hover.

#### Chips (stamps)
Status pills are rubber stamps: 28px tall, 5px radius, a 1.5px outline in the current colour, 14px/700 capitals with 0.09em spacing, rotated -2deg. Each state has its own form:
- **Queued:** a dashed amber outline.
- **Processing:** a solid violet outline over the processing tint (no motion on the stamp; the bar is striped).
- **Ready:** a solid violet outline with a check.
- **Failed:** a doubled red outline with a warning icon.
- **Idle:** a solid `ink-2` outline.

The edited mark on a transcript line is a stamp too, in violet capitals. Segmented groups are one hairline box where the chosen option has the wash, violet text and a 1.5px violet inset outline. The Speakers popover has circular swatches and the wash for the merge target.

#### Cards / Containers
The sheet is the container. Boxed things inside it are few: setup lists and the update panel (hairline frame, 10px radius), the drop tray and empty state (dashed, on a tray tint that is 45% desk over page), and notes and code (tray tint, hairline). Dialogs and menus are 10px panels.

#### Inputs / Fields
A sheet fill, 1px `rule-strong` stroke, 8px radius, Body type, 44px tall; the stroke turns violet on focus beside the ring. In-place edits are 1.5px violet and use the serif for titles and line text.

#### Navigation
- **Masthead:** desk-coloured, 56px, a hairline beneath. The wordmark (Literata 600, 22px) on the left, a quiet Back link, then the BM/EN toggle (pressed: page fill, violet text, inset hairline), the theme and Settings icon buttons, and the update chip.
- **Tabs:** Body 600 in `ink-2`, 44px, with a 2px violet bottom border when selected, in a hairline header with the search box.
- **Settings modal:** a page-coloured panel at the shared width and fixed height (`min(720px, 85dvh)`, full screen below 720px), with a Literata title, hairline-divided sections and Literata section headings (19px). The chosen choice tile has the wash and a violet outline.

#### The register entry (signature)
Number, title in Literata, `date · length` in the sans, one line of quick summary with its label inline in bold, and the status stamp. A failed entry has a struck-through red title; its length is not struck. A processing entry's stage, bar and "Read it as it is transcribed" link sit under the title, aligned with it.

#### The transcript as minutes (signature)
Speaker name (600, 15px, right-aligned, underlined when it can be renamed) over the time (500, 14px, tabular) in the left margin; the words in Literata beside them; the pencil and menu buttons at the right edge. The current line takes `--wash` with its time in violet bold. The line editor is a 1.5px violet box in the same serif.

#### Speaker ribbon
A track with a hairline frame on a faint ink tint, the play button as a violet circle, a 2px violet playhead with an 11px lamp, and 14px tick labels.

### Do's and Don'ts

#### Do:
- **Do** take every colour and size from `minit.tokens.css`, both themes.
- **Do** keep the serif to reading and naming, and the sans to controls and numbers.
- **Do** give each status its own stamp form, and failure a warning icon and a struck-through title.
- **Do** keep the left margin for speaker and time, and move them above the text under 720px.
- **Do** keep targets at 44px and text at 14px or more.

#### Don't:
- **Don't** colour the masthead; the letterhead sits on the desk.
- **Don't** use red for the playhead or for anything but failure, and don't add a second saturated colour.
- **Don't** put shadows on anything on the sheet, or card borders around its content.
- **Don't** set controls, dates or times in Literata, or copy Meja's highlighter, density or rail, or Jadual's plate and condensed face.
- **Don't** load Literata from a CDN; it is vendored in `static/fonts/`.
