// The Download plate remembers the last export format. Storage may be blocked, so every access is guarded.
// "pdf" opens a printable page in a new tab (print it, or save it as PDF); the rest download a file.
export const FORMATS = ["txt", "md", "docx", "pdf", "srt", "vtt"];
const KEY = "noterecall.format";

export function loadFormat() {
  try {
    const saved = localStorage.getItem(KEY);
    if (FORMATS.includes(saved)) return saved;
  } catch (e) { /* storage blocked */ }
  return "txt";
}

export function saveFormat(format) {
  try { localStorage.setItem(KEY, format); } catch (e) { /* storage blocked */ }
}
