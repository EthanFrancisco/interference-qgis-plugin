"use strict";
// The plugin's icons, drawn as points of light like the rest of the page. They keep the plugin's shapes and colours, read from its own files.
// <canvas class="dots" data-src="icons/week_plan.svg">: the points fly apart and come back when you point at it, and glimmer while it is the current one.
{
  const all = [];
  function setup(canvas) {
    const img = new Image(), g = canvas.getContext("2d"), host = canvas.closest("a") || canvas; let dots = [], wide = 0, near = 0, goal = 0, pull = 0, running = false, last = 0, time = Math.random() * 9, grow = moving ? 0 : 1;
    function read() {
      const n = 23, big = n * 6, c = document.createElement("canvas"); c.width = c.height = big; const q = c.getContext("2d", { willReadFrequently: true }); q.drawImage(img, 0, 0, big, big);
      const d = q.getImageData(0, 0, big, big).data, rnd = dice(5); dots = [];
      for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {             // one point where most of a little square is filled, in its middle colour
        let r = 0, gr = 0, b = 0, k = 0; for (let y = 0; y < 6; y++) for (let x = 0; x < 6; x++) { const o = ((j * 6 + y) * big + i * 6 + x) * 4; if (d[o + 3] < 128 || canvas.dataset.tile && Math.max(d[o], d[o + 1], d[o + 2]) < 60) continue; r += d[o]; gr += d[o + 1]; b += d[o + 2]; k++; }
        if (k < 15) continue; r /= k; gr /= k; b /= k; const grey = Math.max(r, gr, b) - Math.min(r, gr, b) < 60; if (grey && Math.min(r, gr, b) > 215 && !canvas.dataset.tile) continue;
        const a = rnd() * TAU, f = .25 + rnd() * .5; dots.push({ x: (i + .5) / n, y: (j + .5) / n, c: grey ? null : [r, gr, b], size: Math.sqrt(k / 36), dx: Math.cos(a) * f, dy: Math.sin(a) * f, s: rnd() });
      }
      size();
    }
    function size() { const b = canvas.getBoundingClientRect(); if (!b.width || !dots.length) return; wide = Math.round(b.width * Math.min(3, devicePixelRatio || 1) * 1.35); if (canvas.width !== wide) canvas.width = canvas.height = wide; wake(); }
    function frame(now) {
      running = false; const dt = last ? Math.min(.05, (now - last) / 1000) : .016; last = now; time += dt; const k = 1 - Math.exp(-dt * 9);
      pull = Math.max(0, pull - dt * 1.7); near += (goal - near) * k; grow = Math.min(1, grow + dt * 1.1);
      const dark = document.documentElement.dataset.theme === "dark", ink = dark ? [205, 228, 240] : [62, 84, 96], out = moving ? Math.sin(Math.min(1, pull) * Math.PI) * .55 + Math.pow(1 - grow, 2) * 1.2 : 0, lively = host.hasAttribute("aria-current") || near > .02, unit = wide / 1.35, edge = (wide - unit) / 2;
      g.globalCompositeOperation = "source-over"; g.clearRect(0, 0, wide, wide); g.globalCompositeOperation = dark ? "lighter" : "source-over";
      for (const p of dots) {
        const c = p.c || ink, glimmer = lively && moving ? .5 + .5 * Math.sin(time * 4 + p.s * TAU) : .5, x = edge + (p.x + p.dx * out) * unit, y = edge + (p.y + p.dy * out) * unit, r = unit / 23 * (dark ? .5 : .6) * p.size * (.84 + .22 * glimmer + near * .1), up = dark ? 1.25 : .8, style = "rgb(" + c.map(v => Math.min(255, v * up | 0)).join() + ")";
        g.fillStyle = style; if (dark) { g.globalAlpha = .13 + .1 * near; g.beginPath(); g.arc(x, y, r * 2.7, 0, TAU); g.fill(); } g.globalAlpha = dark ? .8 + .2 * glimmer : 1; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
      }
      if (pull > 0 || grow < 1 || Math.abs(goal - near) > .01 || lively && moving && seen) wake(); else last = 0;
    }
    let seen = false; const wake = () => { if (!running && dots.length && wide && !document.hidden) { running = true; requestAnimationFrame(frame); } };
    for (const [n, v] of [["pointerenter", 1], ["focus", 1], ["pointerleave", 0], ["blur", 0]]) host.addEventListener(n, () => { if (v && !goal) pull = 1; goal = v; wake(); });
    new IntersectionObserver(e => { seen = e[0].isIntersecting; size(); }).observe(canvas); new ResizeObserver(size).observe(canvas); new MutationObserver(wake).observe(host, { attributes: true, attributeFilter: ["aria-current"] });
    img.onload = read; img.src = canvas.dataset.src; all.push(wake);
  }
  window.dots = root => root.querySelectorAll("canvas.dots").forEach(setup); dots(document);
  new MutationObserver(() => all.forEach(w => w())).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); document.addEventListener("visibilitychange", () => all.forEach(w => w()));
}
