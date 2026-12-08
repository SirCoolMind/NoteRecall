// Audio player, speaker ribbon, follow-scroll, and keyboard shortcuts for the Meeting view.
import { createPlayer } from "./player.js";
import {
  buildSlots, buildLanes, buildTicks, laneSizing, nextTurnOf, segmentAt, slotAt, stepSlot, formatTime, clamp,
  OTHERS, NEUTRAL,
} from "./ribbon.js";
import { loadSpeed, saveSpeed, stepSpeed, cycleSpeed, speedLabel, shortcutFor, elementContext } from "./keys.js";

const FOLLOW_PAUSE_MS = 4000;   // after the user scrolls, playback stops pulling the transcript for this long
const SEEK_STEP = 5;
const SEEK_JUMP = 30;
const LANE_ROOM = 36;   // px of the track given to the speaker lanes; the time marks sit below
const SCROLL_KEYS = ["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "];

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function meetingPlayer(ctx) {
  return {
    slots: [],       // speaker turns (runs), for Alt+arrow jumps and the slider text
    lanes: [],       // EPG lanes: one per speaker, same-speaker blocks merged to the track width
    ticks: [],
    laneSize: { height: 10, gap: 2, used: 0 },
    total: 0,        // seconds, the ribbon's full width
    now: 0,          // whole seconds played, for the clock and slider value
    activeIdx: -1,   // transcript line being spoken
    playing: false,
    audioError: false,
    speed: loadSpeed(),   // playback rate, remembered across meetings

    mountPlayer() {
      const audio = this.$refs.audio;
      const playhead = this.$refs.playhead;
      if (!audio || !playhead) return;
      audio.addEventListener("loadedmetadata", () => {
        if (Number.isFinite(audio.duration) && audio.duration > 0) {
          this.total = Math.max(audio.duration, this.recordingLength(0));
          this.slots = buildSlots(this.segments, this.total);
          this._plotW = 0;   // the length changed, so the lanes must be rebuilt at the same width
          this.layoutRibbon();
          ctx.player?.place();
        }
      });
      audio.addEventListener("error", () => { this.audioError = true; });
      ctx.player = createPlayer({
        audio, playhead,
        total: () => this.total,
        onTick: (t) => this.tick(t),
        onState: (playing) => { this.playing = playing; },
      });
      audio.src = `/api/meetings/${this.id}/audio`;
      // Loading a source resets playbackRate to defaultPlaybackRate, so the remembered speed goes on both.
      audio.defaultPlaybackRate = this.speed;
      audio.playbackRate = this.speed;
      ctx.player.place();
      this.layoutRibbon();
      const plot = this.$refs.plot;
      if (plot && typeof ResizeObserver === "function") {
        // The tabs and search stick directly under the ribbon, whatever height the ribbon wraps to.
        const ribbon = this.$refs.ribbon;
        const syncRibbon = () => { if (ribbon) ctx.rootEl.style.setProperty("--ribbon-h", ribbon.offsetHeight + "px"); };
        ctx.plotObserver = new ResizeObserver(() => { this.layoutRibbon(); syncRibbon(); });
        ctx.plotObserver.observe(plot);
        if (ribbon) ctx.plotObserver.observe(ribbon);
        syncRibbon();
      }
      this.applyMoment();
    },

    // Lanes merge blocks closer than ~2 track pixels, so they depend on the rendered width.
    layoutRibbon() {
      const width = this.$refs.plot?.getBoundingClientRect().width || 0;
      if (!width || width === this._plotW && this.lanes.length) return;
      this._plotW = width;
      this.lanes = buildLanes(this.segments, this.total, width, this.ranking);
      this.ticks = buildTicks(this.total, width);
      this.laneSize = laneSizing(this.lanes.length, LANE_ROOM);
    },

    tick(t) {
      const whole = Math.floor(t);
      if (whole !== this.now) this.now = whole;
      const idx = segmentAt(this.segments, t);
      if (idx === this.activeIdx) return;
      this.activeIdx = idx;
      if (this.playing && performance.now() >= ctx.followUntil) this.bringIntoView(idx);
    },

    toggle() { ctx.player?.toggle(); },

    // Relative seek: the back-5 button and the arrow keys.
    skip(seconds) { if (ctx.player) this.seekTo(ctx.player.time + seconds, true); },

    get speedText() { return speedLabel(this.speed); },
    setSpeed(speed) {
      if (speed === this.speed) return;
      this.speed = speed;
      saveSpeed(speed);
      const audio = this.$refs.audio;
      if (audio) { audio.defaultPlaybackRate = speed; audio.playbackRate = speed; }
    },
    nextSpeed() { this.setSpeed(cycleSpeed(this.speed)); },

    openKeys() { this.closeActions(false); this.$refs.keysDialog?.showModal(); },

    // Seek from anywhere (ribbon, slot, line, key). `reveal` scrolls the transcript to that moment.
    seekTo(t, reveal) {
      if (!ctx.player) return;
      ctx.followUntil = 0;
      ctx.player.seek(t);
      this.tick(t);
      if (reveal) this.bringIntoView(this.activeIdx);
    },

    // ------------------------------------------------------------ ribbon input
    onTrackClick(e) {
      const rect = this.$refs.plot.getBoundingClientRect();
      if (!rect.width) return;
      this.seekTo(clamp((e.clientX - rect.left) / rect.width, 0, 1) * this.total, true);
      this.$refs.track.focus({ preventScroll: true });
    },

    onTrackKey(e) {
      const key = e.key;
      const now = ctx.player ? ctx.player.time : 0;
      let target = null;
      if (e.altKey && (key === "ArrowLeft" || key === "ArrowRight")) {
        target = stepSlot(this.slots, now, key === "ArrowRight" ? 1 : -1);
        if (target === null) { e.preventDefault(); return; }
      } else if (key === "ArrowLeft" || key === "ArrowDown") target = now - SEEK_STEP;
      else if (key === "ArrowRight" || key === "ArrowUp") target = now + SEEK_STEP;
      else if (key === "PageDown") target = now - SEEK_JUMP;
      else if (key === "PageUp") target = now + SEEK_JUMP;
      else if (key === "Home") target = 0;
      else if (key === "End") target = this.total;
      else if (key === " " || key === "Enter") { e.preventDefault(); this.toggle(); return; }
      else return;
      e.preventDefault();
      this.seekTo(target, true);
    },

    get valueText() {
      const slot = slotAt(this.slots, this.now);
      return this.t("ribbon.valuetext", {
        now: formatTime(this.now), total: formatTime(this.total),
        speaker: slot ? this.speakerName(slot.speaker) : this.t("meeting.speaker_unknown"),
      });
    },

    laneStyle(n) {
      const { height, gap, used } = this.laneSize;
      return { top: Math.round((LANE_ROOM - used) / 2) + n * (height + gap) + "px", height: height + "px" };
    },
    blockStyle(l, b) {
      return { left: b.left + "%", width: b.width + "%", background: this.laneColor(l) };
    },
    // Colour of a speaker by talk-time rank; the same lookup feeds ribbon, transcript, list and summary.
    speakerColor(spk) { return this.colors.get(spk) || NEUTRAL; },
    laneColor(l) {
      return l.speaker === OTHERS ? "color-mix(in srgb, var(--ink-2) 55%, transparent)" : this.speakerColor(l.speaker);
    },
    laneTitle(l) {
      return l.speaker === OTHERS ? this.t("ribbon.others", { n: l.others }) : this.speakerName(l.speaker);
    },
    // Jump to that speaker's next turn after the current time, or their first when they do not speak again.
    jumpToSpeaker(spk) {
      const now = ctx.player ? ctx.player.time : 0;
      const t = nextTurnOf(this.slots, spk, now) ?? nextTurnOf(this.slots, spk, -1);
      if (t !== null) this.seekTo(t, true);
    },
    slotTitle(s) {
      return this.t("ribbon.slot_title", { speaker: this.speakerName(s.speaker), from: formatTime(s.start), to: formatTime(s.end) });
    },

    // Scroll the transcript so line `idx` is comfortably visible under the sticky bars.
    bringIntoView(idx) {
      const el = ctx.rootEl.querySelector(`[data-line="${idx}"]`);
      const ribbon = this.$refs.ribbon;
      if (!el || !ribbon || this.tab !== "transcript") return;
      const rect = el.getBoundingClientRect();
      // Whatever sticks lowest (the ribbon, or the tabs and search under it) is the top edge of the reading area.
      const tools = ctx.rootEl.querySelector(".tools");
      const stuck = tools && getComputedStyle(tools).position === "sticky" ? tools.getBoundingClientRect().bottom : 0;
      const top = Math.max(ribbon.getBoundingClientRect().bottom, Math.min(stuck, window.innerHeight / 2)) + 24;
      const bottom = window.innerHeight - 24;
      if (rect.top >= top && rect.bottom <= bottom) return;
      const y = window.scrollY + rect.top - (top + (bottom - top) * 0.3);
      // Short hops glide; a long jump (clicking far along the ribbon) lands at once.
      const far = Math.abs(y - window.scrollY) > window.innerHeight * 1.5;
      window.scrollTo({ top: Math.max(0, y), behavior: reducedMotion() || far ? "auto" : "smooth" });
    },

    pauseFollow() {
      ctx.followUntil = performance.now() + FOLLOW_PAUSE_MS;
    },

    // The user is scrolling by hand: stop following playback for a moment.
    userScrolled(e) {
      if (e?.target?.closest?.(".view > .page")) return;   // scrolling a list beside the meeting is not scrolling the transcript
      if (this.state === "ready") this.pauseFollow();
    },
    onWindowKey(e) {
      if (this.state !== "ready" || e.defaultPrevented || !SCROLL_KEYS.includes(e.key)) return;
      if (e.target.closest?.("input, select, textarea, dialog, [role=slider], [role=menu], [role=tab]")) return;
      this.userScrolled();
    },
    // Player keys that work wherever focus is, unless the user is typing or a control owns the key.
    onShortcut(e) {
      if (this.state !== "ready" || e.defaultPrevented || !ctx.player) return;
      if (document.querySelector("dialog[open]")) return;
      const action = shortcutFor(e, elementContext(e.target));
      if (!action) return;
      e.preventDefault();
      if (action === "toggle") this.toggle();
      else if (action === "back") this.skip(-SEEK_STEP);
      else if (action === "forward") this.skip(SEEK_STEP);
      else if (action === "slower") this.setSpeed(stepSpeed(this.speed, -1));
      else if (action === "faster") this.setSpeed(stepSpeed(this.speed, 1));
      else if (action === "help") this.openKeys();
      else if (action === "find") {
        this.selectTab("transcript");
        this.$nextTick(() => { this.$refs.find?.focus(); this.$refs.find?.select(); });
      }
    },
    onWindowPointer(e) {
      // A press on the page's own scrollbar (drag to scroll) lands outside the client area.
      if (e.clientX >= document.documentElement.clientWidth) this.userScrolled();
    },
  };
}
