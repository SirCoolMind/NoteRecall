// Design: the app's look. "jadual" is the default (no attribute); "meja" and "minit" are
// remembered choices that set data-design on <html>. Switching needs no reload.
const STORAGE_KEY = "noterecall.design";
export const DESIGNS = ["jadual", "meja", "minit"];

export function createDesignStore() {
  let value = "jadual";
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "meja" || saved === "minit") value = saved;
  } catch (e) { /* storage blocked */ }

  return {
    value,
    set(name) {
      if (name === "meja" || name === "minit") {
        this.value = name;
        document.documentElement.dataset.design = name;
        try { localStorage.setItem(STORAGE_KEY, name); } catch (e) { /* storage blocked */ }
      } else {
        this.value = "jadual";
        delete document.documentElement.dataset.design;
        try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* storage blocked */ }
      }
    },
  };
}
