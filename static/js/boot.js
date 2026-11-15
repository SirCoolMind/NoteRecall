// Runs before first paint: apply the remembered theme override so there is no flash.
// With no override, tokens.css follows the OS via prefers-color-scheme.
(function () {
  try {
    var theme = localStorage.getItem("noterecall.theme");
    if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
  } catch (e) { /* storage blocked: follow the OS */ }
  // The default design ("jadual") is the absence of the attribute.
  try {
    var design = localStorage.getItem("noterecall.design");
    if (design === "meja" || design === "minit") document.documentElement.dataset.design = design;
  } catch (e) { /* storage blocked: default design */ }
  // Hold the first paint until the page knows its final layout (app.js lifts this; never longer than 2 s).
  document.documentElement.classList.add("is-booting");
  setTimeout(function () { document.documentElement.classList.remove("is-booting"); }, 2000);
})();
