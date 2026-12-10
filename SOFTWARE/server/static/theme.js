// Loaded before the page renders so a dark-theme visitor doesn't see a white flash.
(function () {
  var saved = null;
  try { saved = localStorage.getItem("wahhecg.theme"); } catch (e) { /* private mode */ }
  var dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
})();
