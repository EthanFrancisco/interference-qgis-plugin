// Light or dark for the page and its pictures: what the person chose with the button, or else what the device asks for.
// Some phone browsers paint a light page dark by themselves and never say so to the page. The button is for those too.
(function () {
  var root = document.documentElement, dark = matchMedia("(prefers-color-scheme: dark)"), chosen = null;
  try { chosen = localStorage.getItem("theme"); } catch (e) { }

  function painted() {            // Chrome's way to find out that it darkens the page: its white is then not white
    var probe = document.createElement("div");
    probe.style.cssText = "display:none;background-color:canvas;color-scheme:light";
    root.appendChild(probe);
    var color = getComputedStyle(probe).backgroundColor;
    probe.remove();
    return /^rgb/.test(color) && color !== "rgb(255, 255, 255)";
  }

  function show() {
    var button = document.getElementById("theme");
    root.dataset.theme = chosen || (dark.matches || painted() ? "dark" : "light");
    if (button) {
      button.textContent = root.dataset.theme === "dark" ? "Light mode" : "Dark mode";
      button.hidden = false;
    }
  }

  show();
  dark.addEventListener("change", show);
  document.addEventListener("DOMContentLoaded", function () {
    show();
    document.getElementById("theme").addEventListener("click", function () {
      chosen = root.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem("theme", chosen); } catch (e) { }
      show();
    });
  });
})();
