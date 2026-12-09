// Light (default) and dark mode. Runs in <head> so the page paints in the chosen mode;
// the choice is kept in localStorage. The header button appears only with JavaScript.
(function () {
  var KEY = "faultwake-mode";
  var root = document.documentElement;
  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  if (saved === "dark") root.setAttribute("data-mode", "dark");

  function sync(btn) {
    var dark = root.getAttribute("data-mode") === "dark";
    btn.setAttribute("aria-pressed", dark ? "true" : "false");
    btn.querySelector(".mode-label").textContent = dark ? "Light mode" : "Dark mode";
  }
  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.querySelector(".mode-toggle");
    if (!btn) return;
    btn.hidden = false;
    sync(btn);
    btn.addEventListener("click", function () {
      var dark = root.getAttribute("data-mode") !== "dark";
      if (dark) root.setAttribute("data-mode", "dark"); else root.removeAttribute("data-mode");
      try { localStorage.setItem(KEY, dark ? "dark" : "light"); } catch (e) {}
      sync(btn);
    });
  });
})();
