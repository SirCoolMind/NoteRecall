// Tags on a meeting: add with Enter or a comma, remove with ×. Spread into the meeting component;
// it supplies `id`, `meta` and `t()`. Saves through PATCH /api/meetings/{id} and tells the list.
const MAX_TAGS = 12;
const MAX_CHARS = 30;

export function cleanTag(raw) {
  return String(raw || "").replace(/\s+/g, " ").trim().slice(0, MAX_CHARS).trim();
}

// Add one tag to a list, ignoring case for repeats; returns a new list (or the same one if nothing changed).
export function withTag(tags, raw) {
  const tag = cleanTag(raw);
  if (!tag || tags.length >= MAX_TAGS || tags.some((t) => t.toLowerCase() === tag.toLowerCase())) return tags;
  return [...tags, tag];
}

export function tagEditing() {
  return {
    tagDraft: "",
    tagError: "",

    meetingTags() { return (this.meta && this.meta.tags) || []; },

    async saveTags(next) {
      const mid = this.id;
      const before = this.meetingTags();
      this.meta.tags = next;
      this.tagError = "";
      try {
        const res = await fetch(`/api/meetings/${mid}`, {
          method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tags: next }),
        });
        if (!res.ok) throw new Error(String(res.status));
        const meta = await res.json();
        if (this.id === mid && this.meta) this.meta.tags = meta.tags || [];
        window.dispatchEvent(new CustomEvent("tags-changed", { detail: { id: mid, tags: meta.tags || [] } }));
      } catch (e) {
        if (this.id === mid && this.meta) { this.meta.tags = before; this.tagError = this.t("tags.failed"); }
      }
    },
    addTag() {
      const parts = this.tagDraft.split(",");
      const before = this.meetingTags();
      let next = before;
      for (const p of parts) next = withTag(next, p);
      this.tagDraft = "";
      if (next.length !== before.length) this.saveTags(next);
    },
    removeTag(tag) {
      this.saveTags(this.meetingTags().filter((t) => t !== tag));
      this.$nextTick(() => this.$refs.tagInput?.focus());
    },
    onTagKey(e) {
      if (e.key === "Enter" || e.key === ",") { e.preventDefault(); this.addTag(); }
      else if (e.key === "Backspace" && !this.tagDraft && this.meetingTags().length) {
        this.removeTag(this.meetingTags()[this.meetingTags().length - 1]);
      }
    },
  };
}
