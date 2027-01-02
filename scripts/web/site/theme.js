// Light or dark like the browser, also when that changes. The sun and moon button changes it for this visit only.
(function () {
  var root = document.documentElement, dark = matchMedia("(prefers-color-scheme: dark)"), chosen = null;
  try { chosen = sessionStorage.getItem("theme"); } catch (e) { }
  function painted() {            // Chrome's way to find out that it darkens the page: its white is then not white
    var probe = document.createElement("div");
    probe.style.cssText = "display:none;background-color:canvas;color-scheme:light";
    root.appendChild(probe);
    var color = getComputedStyle(probe).backgroundColor;
    probe.remove();
    return /^rgb/.test(color) && color !== "rgb(255, 255, 255)";
  }
  function keep(v) { chosen = v; try { if (v) sessionStorage.setItem("theme", v); else sessionStorage.removeItem("theme"); } catch (e) { } show(); }
  function show() {
    var button = document.getElementById("theme"), now = chosen || (dark.matches || painted() ? "dark" : "light");
    if (root.dataset.theme !== now) root.dataset.theme = now;
    if (button) { button.setAttribute("aria-label", now === "dark" ? "Switch to light" : "Switch to dark"); button.title = button.getAttribute("aria-label"); }
  }
  show();
  // The opening comes first, except for a link to a part of the page. If the page can't start, it goes away by itself.
  var again = null; try { again = sessionStorage.getItem("again"); sessionStorage.removeItem("again"); } catch (e) { }
  if (!again && !location.hash && ((performance.getEntriesByType("navigation")[0] || {}).type !== "back_forward")) { root.dataset.gate = ""; setTimeout(function () { if (!window.Play) delete root.dataset.gate; }, 9000); }
  dark.addEventListener("change", function () { keep(null); });
  document.addEventListener("DOMContentLoaded", function () {
    show();
    document.getElementById("theme").addEventListener("click", function () { keep(root.dataset.theme === "dark" ? "light" : "dark"); });
  });
})();
