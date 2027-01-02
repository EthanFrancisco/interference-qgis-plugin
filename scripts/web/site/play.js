"use strict";
// Try the tools: one town of light, one hidden noise, and six acts that each hand you one tool of the plugin. Act 0 opens it, act 7 closes it.
const Play = (() => {
  const main = $("tools"), canvas = $("town"), phone = Math.min(innerWidth, innerHeight) < 600, still = !moving, V = 2.25;
  let L = null; try { L = Light(canvas, phone ? 36000 : 85000); } catch (e) { console.error(e); }
  if (!L) { main.classList.add("nolight"); return { open() { } }; }
  const loose = L.loose(36000), cellData = new Float32Array(512 * 8);

  /* ---- The town and its week ---- */
  const size = 54, span = 1620, town = build(span, span, size, 23, () => -1e4), to = v => (v - span / 2) / size, rnd = dice(Date.now() % 99991), UNIT = 500;      // one step of the town is 500 m
  const sites = town.sites.map(s => ({ x: to(s.x), z: to(s.y), cells: s.cells.map(c => ({ dir: c.dir })) })).filter(s => Math.hypot(s.x, s.z) < 9.2).sort((a, b) => Math.hypot(a.x, a.z) - Math.hypot(b.x, b.z)).slice(0, 52);
  const cells = sites.flatMap(s => s.cells.map(c => (c.s = s, c)));
  const wanted = ["North Lake", "Old Mill", "New Lake", "Rice Mill"], rest = NAMES.filter(n => !wanted.includes(n)); sites.forEach((s, i) => { s.name = i % 3 === 1 && i < 12 ? wanted[(i - 1) / 3] : rest[i * 7 % rest.length]; });       // the ones to search for are near the middle, in view on a phone too
  const near = (x, z, list) => list.reduce((a, b) => Math.hypot(a.x - x, a.z - z) < Math.hypot(b.x - x, b.z - z) ? a : b), nodes = town.nodes.map(n => ({ x: to(n.x), z: to(n.y), n })), noise = { x: 0, z: 0 };
  let marks = [], targets = [], way = [], run = {};
  function hide() {                // a new noise, and a week that fits it
    for (let k = 0; k < 400; k++) {
      const a = rnd() * TAU, r = 1 + rnd() * 3.4, p = near(Math.cos(a) * r, Math.sin(a) * r, nodes); noise.x = p.x; noise.z = p.z; noise.n = p.n;
      for (const c of cells) { const d = Math.hypot(c.s.x - p.x, c.s.z - p.z), off = Math.abs(((Math.atan2(p.z - c.s.z, p.x - c.s.x) - c.dir) % TAU + TAU * 1.5) % TAU - Math.PI); c.hit = d < 4.4 && d > .5 && off < .46; c.days = c.hit ? clamp(Math.round(7.6 - d * .8), 4, 7) : rnd() < .5 ? 0 : 1 + Math.floor(rnd() * 3); }
      const hit = sites.filter(s => s.cells.some(c => c.hit)), turns = new Set(cells.filter(c => c.hit).map(c => Math.floor(((c.dir % TAU) + TAU) % TAU / TAU * 4)));
      if (hit.length < 7 || hit.length > 12 || turns.size < 4) continue;
      for (const s of sites) { s.weeks = [0, 0, 0, 0]; s.state = ""; s.near = Math.hypot(s.x - p.x, s.z - p.z); }
      hit.sort(() => rnd() - .5).forEach((s, i) => { [s.weeks, s.state] = i === 0 ? [[1, 1, 0, 1], "Came back"] : i < 3 ? [[0, 0, 0, 1], "New"] : [i % 2 ? [1, 1, 1, 1] : [0, 1, 1, 1], "Still"]; });
      sites.filter(s => !s.weeks[3] && s.near < 7).sort(() => rnd() - .5).slice(0, 3).forEach((s, i) => { s.weeks = i ? [1, 1, 1, 0] : [0, 1, 1, 0]; s.state = "Cleared"; s.old = s.cells[0]; });
      break;
    }
    targets = sites.filter(s => /Lake|Mill/.test(s.name));
    marks = [{ x: noise.x, z: noise.z, strong: true }]; for (let i = 0; i < 5; i++) { const a = i * 1.3 + rnd(), r = .9 + rnd() * .75; marks.push({ x: noise.x + Math.cos(a) * r, z: noise.z + Math.sin(a) * r }); }
    for (let i = 0; i < 300 && marks.length < 24; i++) { const x = (rnd() - .5) * 16, z = (rnd() - .5) * 14; if (Math.hypot(x - noise.x, z - noise.z) > 3.6 && marks.every(m => Math.hypot(m.x - x, m.z - z) > .8)) marks.push({ x, z }); }
    const from = nodes.filter(n => Math.hypot(n.x - noise.x, n.z - noise.z) > 9 && Math.hypot(n.x, n.z) < 12)[0] || nodes[0], path = [noise.n], back = new Map([[from.n, null]]), line = [from.n];
    for (const n of line) for (const t of n.to) if (!back.has(t)) { back.set(t, n); line.push(t); }
    while (back.get(path[0])) path.unshift(back.get(path[0]));
    way = []; for (let i = 1; i < path.length; i++) { const a = path[i - 1], b = path[i], k = Math.ceil(far(a, b) / size * 14); for (let j = 0; j < k; j++) way.push([to(a.x + (b.x - a.x) * j / k), to(a.y + (b.y - a.y) * j / k)]); }
    way.push([noise.x, noise.z]); way = way.map((_, i) => { let x = 0, z = 0; for (let k = -5; k <= 5; k++) { const p = way[clamp(i + k, 0, way.length - 1)]; x += p[0] / 11; z += p[1] / 11; } return [x, z]; });
    const queue = [..."TVTVVTTVTVT"]; run = { fallen: 0, limit: 7, week: 0, seen: new Set(), words: "", beams: [], guess: null, circle: { x: noise.x + (noise.x > 0 ? -1.9 : 1.9), z: noise.z + 1.1, r: 1 }, queue, days: [[], [], []], fly: [], drive: 0, hold: false, silent: 0, done: new Set(), glad: 0, shakes: [0, 0, 0] };
  }

  /* ---- The picture that stays: streets, houses, masts and wedges ---- */
  const G = [.55, .72, .8], W = [.95, 1, 1], DIM = [.3, .42, .5];
  const still1 = L.picture((put, n) => {
    const r = L.rnd, roads = town.roads.filter(e => Math.hypot(to(e.a.x), to(e.a.y)) < 15), blocks = town.blocks.map(q => q.map(v => [to(v[0]), to(v[1])])).filter(q => Math.hypot(q[0][0], q[0][1]) < 12);
    for (let i = 0; i < n * .24; i++) { const e = roads[i % roads.length], f = r(), o = (r() < .5 ? -1 : 1) * (e.big ? .11 : .06), ax = to(e.a.x), az = to(e.a.y), dx = to(e.b.x) - ax, dz = to(e.b.y) - az, l = Math.hypot(dx, dz); put(ax + dx * f - dz / l * o, 0, az + dz * f + dx / l * o, e.big ? G : DIM); }
    const per = Math.floor(n * .36 / blocks.length); for (const q of blocks) { const mid = Math.max(0, 1 - Math.hypot(q[0][0], q[0][1]) / 6), h = .14 + r() * r() * (.7 + mid * 1.6); for (let i = 0; i < per; i++) { const e = r() * 4 | 0, a = q[e], b = q[(e + 1) % 4], f = r(); if (r() < .3) put(a[0], r() * h, a[1], DIM); else put(lerp(a[0], b[0], f), h, lerp(a[1], b[1], f), r() < .55 ? W : G); } }
    const each = Math.floor(n * .36 / cells.length); cells.forEach((c, id) => { for (let i = 0; i < each; i++) { const e = r(), a = c.dir + (e < .3 ? -.5 : e < .6 ? .5 : r() - .5), d = e < .6 ? r() * .98 : e < .8 ? .98 : Math.sqrt(r()) * .98; put(c.s.x + Math.cos(a) * d, V, c.s.z + Math.sin(a) * d, G, 10 + id); } for (let i = 0; i < 9; i++) put(c.s.x, r() * V, c.s.z, G, 522 + id); });
    while (put((r() - .5) * 34, r() < .7 ? 0 : r() * 9, (r() - .5) * 34, DIM)); });

  /* ---- Colours of the night and of the day ---- */
  let day = document.documentElement.dataset.theme === "dark" ? 0 : 1;
  const two = (a, b) => a.map((v, i) => lerp(v, b[i], day)), C = {
    red: () => two([1, .12, .15], [.84, .05, .1]), amber: () => two([1, .55, .12], [.8, .38, 0]), blue: () => two([.25, .62, 1], [.06, .36, .8]), green: () => two([.25, 1, .5], [.04, .52, .24]), pink: () => two([.95, .3, 1], [.6, .05, .72]), white: () => two([.85, .95, 1], [.1, .2, .26]), dim: () => two([.3, .42, .5], [.45, .55, .6]) };
  const STATE = { New: "amber", Still: "red", "Came back": "blue", Cleared: "green" };

  /* ---- Things made of loose points ---- */
  const put = loose.put, R = Array.from({ length: 4096 }, () => L.rnd()); let time = 0;
  function ring(x, y, z, r, c, a, n, s) { for (let i = 0; i < n; i++) { const t = i / n * TAU; put(x + Math.cos(t) * r, y, z + Math.sin(t) * r, c, a, s); } }
  function column(x, z, y0, y1, c, a, n) { for (let i = 0; i < n; i++) { const f = (R[i] + time * (.1 + R[i + 900] * .25)) % 1; put(x + (R[i + 400] - .5) * .16, lerp(y0, y1, f), z + (R[i + 1700] - .5) * .16, c, a * (1 - f) + .04, i % 9 ? 0 : 1); } }
  function plus(x, y, z, r, c, a) { for (let i = 0; i < 150; i++) { const t = (R[i] - .5) * 2 * r, w = (R[i + 200] - .5) * r * .34, turn = time * .8; const q = i % 3; put(x + (q ? (i % 2 ? t : w) * Math.cos(turn) : w), y + (q ? (i % 2 ? w : t) : t), z + (q ? (i % 2 ? t : w) * Math.sin(turn) : w), c, a, i % 6 ? 0 : 1); } }
  function box(x, y, z, w, h, c, a, n) { for (let i = 0; i < n; i++) { const e = i % 12, f = R[i], s = e & 1 ? .5 : -.5, t = e & 2 ? .5 : -.5; const p = e < 4 ? [f - .5, s, t] : e < 8 ? [s, f - .5, t] : [s, t, f - .5]; put(x + p[0] * w, y + h / 2 + p[1] * h, z + p[2] * w, c, a, i % 15 ? 0 : 1); } }
  function burst(x, z, c) { run.sparks = { x, z, c, t: 0 }; }

  /* ---- Words on the screen ---- */
  const head = $("head"), tell = $("tell"), hands = $("hands"), next = $("next"), where = $("where"), kit = $("kit"), tags = $("tags"), cursor = $("cursor");
  function title(text) { head.setAttribute("aria-label", text.replace("|", " ")); head.innerHTML = text.split("|").map(l => '<span class="ln" aria-hidden="true">' + [...l].map((c, i) => c === " " ? " " : '<i style="--i:' + i + '">' + c + "</i>").join("") + "</span>").join(" "); }
  function words(t, text) { title(t); tell.textContent = text; }
  const say = text => { if (tell.textContent !== text) tell.textContent = text; };
  let used = 0; function tag(x, y, z, text, name) { const p = L.spot([x, y, z]); if (!p[2] || p[0] < 0 || p[0] > L.W) return null; let e = tags.children[used]; if (!e) { e = document.createElement("span"); tags.append(e); } used++; if (e.textContent !== text) e.textContent = text; e.className = name || ""; e.hidden = false; e.style.transform = "translate(" + p[0].toFixed(1) + "px," + p[1].toFixed(1) + "px)"; return e; }
  function solved(text) { if (run.done.has(act)) return; run.done.add(act); say(text); run.glad = time; next.hidden = false; next.classList.add("ready"); next.textContent = act === 6 ? "Now drive" : "Next tool"; kit.children[act - 1].classList.add("ok"); tone(523, 523, .25); setTimeout(() => tone(784, 784, .6), 130); }
  const miss = text => { say(text); tone(190, 120, .35); };
  const tone = (...a) => window.tone && window.tone(...a), count = (n, one) => n + " " + one + (n === 1 ? "" : "s");

  /* ---- The acts ---- */
  const wedge = (c, color, on, lift, alpha) => { c.want = [...color, on, lift, alpha]; };
  const calmTown = () => { for (const c of cells) wedge(c, C.red(), 0, 0, .4); };
  const redNow = (f = 1) => { for (const c of cells) wedge(c, C.red(), c.hit ? f : 0, 0, c.hit ? 1 : .6); };
  const center = () => [noise.x * .35, .6, noise.z * .35];
  const acts = [
    { cam: () => [[0, 1, 0], 17, time * .05, .34], open() { words("One noise.|Six tools.", "Somewhere in this town something makes noise, and the red cells hear it. Find it with the six tools of the plugin."); next.textContent = "Start"; },
      frame() { redNow(.6 + .4 * Math.sin(time * 2)); } },

    { cam: () => run.fallen < 1 ? [[0, 3, 0], 16.5, .1, .25] : [[0, 2.2, 0], 15.5, .45, .2], open() { if (run.fallen < 1) { run.fallen = 0; run.fall = false; words("Drop the|file.", "This sheet is the weekly file: a line for each cell, a dot for each day of the week. Pull it down onto the town."); controls('<button class="button" id="runit" type="button">Run</button>'); $("runit").onclick = () => { run.fall = true; tone(700, 140, 1.2); }; } else level(); },
      drag(dx, dy) { if (run.fallen >= 1 || run.fall) return false; run.fallen = clamp(run.fallen + dy / L.H * .9, 0, .5); if (run.fallen > .28) { run.fall = true; tone(700, 140, 1.2); } return true; }, drop() { if (!run.fall && run.fallen < 1) run.fallen = 0; },
      frame(dt) {
        if (run.fall && run.fallen < 1) { run.fallen = still ? 1 : Math.min(1, run.fallen + dt * .42); if (run.fallen >= 1) { run.fall = false; level(); } }
        cells.forEach((c, i) => {
          const row = i % 52, block = Math.floor(i / 52), f = clamp(run.fallen * 2 - .25 - (i * 37 % 100) / 100 * .75), e = ease(f), top = .75 + c.days * .5 - .25, over = run.fallen >= 1 && c.days >= run.limit;
          wedge(c, over ? C.red() : C.white(), f >= 1 ? over ? 1 : .25 : 0, f >= 1 ? top - V : 0, f >= 1 ? c.days ? 1 : .25 : .2);
          if (f < 1) for (let d = 0; d < 7; d++) { const on = d < c.days, x = (block - 1.03) * 4.1 + d * .42 - 1.3, y = 7.2 - row * .125 - run.fallen * 2, z = Math.sin(row * .14 + time * .9 + x * .3) * .25; for (let k = 0; k < (phone ? 3 : 6); k++) { const q = (i * 7 + d * 3 + k) % 4000; put(lerp(x + R[q] * .3, c.s.x + Math.cos(c.dir) * .5, e), lerp(y, top, e) + Math.sin(e * Math.PI) * (1 + R[q + 9]), lerp(z + R[q + 50] * .03, c.s.z + Math.sin(c.dir) * .5, e), on ? C.red() : C.white(), on ? 1 : .5, on ? 1 : 0); } }
        });
        if (run.fallen >= 1) { run.level = run.level === undefined ? run.limit : lerp(run.level, run.limit, 1 - Math.exp(-dt * 9)); const y = .25 + run.level * .5; for (let i = 0; i < 2600; i++) { const a = R[i] * TAU, r = Math.sqrt(R[i + 1200]) * 9.6; put(Math.cos(a) * r, y + Math.sin(r * 1.4 - time * 2) * .03, Math.sin(a) * r, C.red(), .3, 0); } ring(0, y, 0, 9.7, C.red(), .9, 620); tag(4.6, y, 8.3, count(Math.round(run.level), "day"), "strong"); }
      } },

    { cam: () => [center(), 16, -.3, .72], open() { run.week = run.done.has(2) ? 3 : 0; words("Who came|back?", "Slide through four weeks. One site was red, got quiet, and is red again in the last week. Tap that site."); controls('<label for="wk">Week <b id="wkn"></b></label><input id="wk" type="range" min="0" max="3" step="1" value="' + run.week + '"><p class="key" id="keys"></p>'); const show = () => { run.week = +$("wk").value; $("wkn").textContent = "WK" + (49 + run.week); tone(300 + run.week * 90, 300 + run.week * 90, .12, .04); }; $("wk").oninput = show; show(); keys(); },
      frame() { const all = run.done.has(2); for (const c of cells) { const s = c.s, on = s.weeks[run.week] && (c.hit || s.old === c), told = all || run.seen.has(s), color = told && run.week === 3 && s.state ? C[STATE[s.state]]() : C.red(), green = told && run.week === 3 && s.state === "Cleared" && s.old === c; wedge(c, color, on || green ? 1 : 0, on ? .5 : 0, on || green ? 1 : .4); }
        for (const s of sites) if (s.state && (all || run.seen.has(s))) { const o = L.spot([s.x, 3.5, s.z]); if (o[2]) tag(s.x, 3.5, s.z, s.state, STATE[s.state]); s.weeks.forEach((w, i) => { for (let k = 0; k < 14; k++) put(s.x + (i - 1.5) * .3 + (R[k] - .5) * .16, 3.05 + (R[k + 30] - .5) * .16, s.z + (R[k + 60] - .5) * .16, w ? C.red() : C.dim(), i === run.week ? 1 : .55, i === run.week ? 1 : 0); }); } },
      tap(p) { const s = site(p); if (!s) return; if (!s.state) return miss(s.name + " was quiet all four weeks."); run.seen.add(s); burst(s.x, s.z, C[STATE[s.state]]()); if (s.state === "Came back") { $("wk").value = 3; $("wk").oninput(); solved(s.name + " came back. Week Memory gives every site one of these four names, each week."); keys(); } else miss(s.name + " is not the one. It's called " + s.state + ": " + { New: "red for the first time in the last week.", Still: "red last week and this week.", Cleared: "red last week, quiet now." }[s.state]); } },

    { cam: () => [[0, .8, 0], 15.5, .2, .55], open() { words("Find them|by name.", "Your to-do list says: check the lakes and the mills. Type both words with a comma between them."); controls('<label for="name">Search the whole group</label><input id="name" type="text" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="lake" value="' + run.words + '"><p class="picks"><button type="button">lake</button><button type="button">mill</button><button type="button">bridge</button><button type="button">clear</button></p>'); const e = $("name"); e.oninput = () => { run.words = e.value; find(); }; hands.querySelectorAll(".picks button").forEach(b => b.onclick = () => { const w = b.textContent, list = e.value.split(/[,;\n]/).map(v => v.trim()).filter(Boolean); e.value = w === "clear" ? "" : list.includes(w) ? list.join(", ") : [...list, w].join(", "); e.oninput(); }); find(true); },
      frame() { for (const c of cells) wedge(c, C.amber(), c.s.found ? 1 : 0, c.s.found ? .35 : 0, c.s.found ? 1 : .8); for (const s of sites) if (s.found) { column(s.x, s.z, V, 7.5, C.amber(), .9, 110); tag(s.x, 3.1, s.z, s.name, "amber"); } } },

    { cam: () => [center(), 13, .1 + Math.sin(time * .12) * .12, .85], open() { words("Follow the|red.", "Tap red wedges to see where they look, then tap the spot where the beams cross. Move over the town and listen: it gets louder near the noise."); controls('<p class="picks"><button type="button" id="all">Show every beam</button><button type="button" id="none">Hide them</button></p>'); $("all").onclick = () => { run.beams = cells.filter(c => c.hit); tone(300, 900, .5); say("Now tap the spot where most beams cross."); }; $("none").onclick = () => { run.beams = []; }; },
      frame() { redNow(); for (const c of run.beams) for (let i = 0; i < 380; i++) { const a = c.dir + (R[i] - .5) * .5, r = .6 + R[i + 500] * 5.4; put(c.s.x + Math.cos(a) * r, lerp(V, .15, clamp((r - .6) / 2.6)), c.s.z + Math.sin(a) * r, C.pink(), .3 + .5 * Math.pow(Math.max(0, Math.sin(r * 2 - time * 5)), 4), 0); }
        const g = run.guess; if (g) { ring(g.x, .1, g.z, .35, C.white(), .9, 90); if (run.done.has(4)) { strong(); for (let i = 0; i < 120; i++) { const f = i / 120; put(lerp(g.x, noise.x, f), .1, lerp(g.z, noise.z, f), C.white(), .6, 0); } } } },
      tap(p, g) { const c = wedgeAt(p); if (c && !run.done.has(4)) { const at = run.beams.indexOf(c); if (at < 0) run.beams.push(c); else run.beams.splice(at, 1); tone(420 + run.beams.length * 60, 420 + run.beams.length * 60, .2); return say(run.beams.length < 3 ? "Good. Tap a few more, from other sides." : "See the brightest part? Tap the ground there."); }
        if (!g || run.done.has(4)) return; if (run.beams.length < 2) return miss("First let some red wedges show you the way. Tap them."); run.guess = { x: g[0], z: g[1] }; const d = Math.hypot(g[0] - noise.x, g[1] - noise.z), m = Math.round(d * UNIT / 10) * 10; if (d < 1.3) { burst(noise.x, noise.z, C.pink()); solved("Only " + m + " m away. Source Finder does this for every cell at once and rates the spots from Strong to Weak."); } else miss("Not quite. Look for the brightest crossing and tap the ground there."); } },

    { cam: () => [center(), 13, -.15, .85], open() { words("Draw the|circle.", "This is where you will drive. Drag the circle over the strong spot and make it just big enough for six sources."); controls('<label for="rad">Radius <b id="radn"></b></label><input id="rad" type="range" min="500" max="1500" step="50" value="' + run.circle.r * UNIT + '"><p class="tally" id="tally"></p>'); const e = $("rad"); e.oninput = () => { run.circle.r = e.value / UNIT; inside(); }; e.onchange = check; inside(); },
      grab(g) { return g && Math.hypot(g[0] - run.circle.x, g[1] - run.circle.z) < Math.max(1.4, run.circle.r + .3); }, drag(dx, dy, g, was) { if (!g || !was) return true; run.circle.x = clamp(run.circle.x + g[0] - was[0], -8, 8); run.circle.z = clamp(run.circle.z + g[1] - was[1], -8, 8); inside(); return true; }, drop: () => check(),
      tap(p, g) { if (g) { run.circle.x = clamp(g[0], -8, 8); run.circle.z = clamp(g[1], -8, 8); inside(); check(); } },
      frame() { redNow(); const c = run.circle; strong(); for (const m of marks) if (!m.strong) { const a = m.in ? 1 : .5; for (let i = 0; i < 26; i++) put(m.x + (R[i] - .5) * .2, .15 + R[i + 40] * .22, m.z + (R[i + 80] - .5) * .2, C.amber(), a, 0); if (m.in) column(m.x, m.z, .2, 2.2, C.amber(), .8, 36); }
        ring(c.x, .08, c.z, c.r, C.green(), 1, Math.round(300 * c.r), 0); ring(c.x, .5 + .3 * Math.sin(time * 2), c.z, c.r, C.green(), .35, Math.round(160 * c.r)); for (let i = 0; i < 420 * c.r; i++) { const a = R[i] * TAU, r = Math.sqrt(R[i + 800]) * c.r; put(c.x + Math.cos(a) * r, .05, c.z + Math.sin(a) * r, C.green(), .3, 0); } if (!run.done.has(5)) tag(c.x, .1, c.z + c.r + .25, "Drag me", "green"); } },

    { cam: () => phone || L.W / L.H < .8 ? [[0, 4.9, 0], L.H < 720 ? 15.5 : 13.5, 0, .12] : [[0, 4.9, 0], 15, .06, .14], open() { words("Fill the|days.", "A day is full at 5 trackings, or 7 verifications, or a mix. Tap a day to put the next stop in it."); controls('<p class="picks" id="puts"></p><p class="tally" id="tally"></p>'); $("puts").innerHTML = [1, 2, 3].map(n => '<button type="button">Day ' + n + "</button>").join("") + '<button type="button">Empty</button>'; [...$("puts").children].forEach((b, i) => b.onclick = () => i < 3 ? stop(i) : (run.queue = [..."TVTVVTTVTVT"], run.days = [[], [], []], run.fly = [], tally())); tally(); },
      tap(p) { const at = [0, 1, 2].map(i => Math.abs(L.spot([(i - 1) * 3.1, 4.4, 0])[0] - p[0])); stop(at.indexOf(Math.min(...at))); },
      frame(dt) { calmTown(); const H = 3.6;
        run.days.forEach((d, i) => { const shake = run.shakes[i] = Math.max(0, run.shakes[i] - dt * 2), x = (i - 1) * 3.1 + Math.sin(shake * 30) * shake * .18, full = load(d), y0 = 3; box(x, y0, 0, 1.75, H, full > .99 ? C.green() : shake ? C.red() : C.white(), .8, 900); tag(x, y0 - .35, 0, full > .99 ? "Day " + (i + 1) + ": full" : "Day " + (i + 1), full > .99 ? "green" : ""); let y = y0; for (const k of d) { const h = k.t === "T" ? H / 5 : H / 7; k.at = k.at === undefined || still ? 1 : Math.min(1, k.at + dt * 2.2); const e = 1 - Math.pow(1 - k.at, 3); stone(lerp(0, x, e), lerp(7.6, y, e), lerp(2.5, 0, e), h, k.t); y += h; } });
        run.queue.slice(0, 6).forEach((t, i) => stone(i ? 1.3 + i * .95 - .4 : 0, 7.45 + Math.sin(time * 2 + i) * .07, i ? -.4 : .2, t === "T" ? .72 : .51, t, i ? .35 : 1, i ? .62 : 1)); if (run.queue.length) tag(0, 8.65, 0, run.queue[0] === "T" ? "Next: a tracking" : "Next: a verification", run.queue[0] === "T" ? "green" : "pink"); } },

    { cam: () => { if (run.silent) return [[noise.x * .5, .4, noise.z * .5], 15, time * .06, .6]; const n = Math.floor(run.drive * (way.length - 1)), p = way[n], q = way[Math.min(way.length - 1, n + 16)], o = way[Math.max(0, n - 12)], dx = q[0] - o[0], dz = q[1] - o[1]; return [[p[0] + dx * .2, .5, p[1] + dz * .2], 5.2, Math.atan2(-dx, -dz), .5]; },
      open() { if (run.silent) return end(); words("Now|drive.", "Press and hold anywhere, or hold the space bar. The red gets louder as you get near."); controls('<button class="button" id="gas" type="button">Hold to drive</button>'); const b = $("gas"); b.onkeydown = e => { if (e.key === "Enter") run.hold = true; }; b.onkeyup = b.onblur = () => { run.hold = false; }; },
      grab: () => !run.silent && (run.hold = true), drag: () => !run.silent, drop() { run.hold = false; },
      frame(dt) {
        if (!run.silent) { if (run.hold) run.drive = Math.min(1, run.drive + dt / 9); if (run.drive >= 1) { run.silent = .01; run.hold = false; burst(noise.x, noise.z, C.green()); tone(900, 90, 1.6, .1); end(); } } else run.silent = still ? 40 : run.silent + dt * 7;
        const n = run.drive * (way.length - 1), p = way[Math.floor(n)], d = Math.hypot(p[0] - noise.x, p[1] - noise.z), loud = run.silent ? 0 : Math.exp(-d * .3); for (const c of cells) { const well = run.silent > c.s.near; wedge(c, well ? C.green() : C.red(), c.hit ? 1 : 0, 0, c.hit ? 1 : .4); }
        if (!run.silent) { way.forEach((w, i) => { if (i < n + 40) put(w[0], .06, w[1], i < n ? C.green() : C.white(), i < n ? 1 : .6 * (1 - (i - n) / 40), i < n ? 0 : 0); }); for (let i = 0; i < 90; i++) put(p[0] + (R[i] - .5) * .26, .1 + R[i + 99] * .2, p[1] + (R[i + 200] - .5) * .26, C.white(), 1, i % 4 ? 0 : 1); for (let k = 0; k < 5; k++) { const r = (time * .5 + k / 5) % 1; ring(noise.x, .1, noise.z, r * 5, C.red(), (1 - r) * .9, 260); } column(noise.x, noise.z, 0, 6, C.red(), .9, 160); tag(p[0], .75, p[1], Math.round(-118 + 60 * loud) + " dBm", loud > .45 ? "red" : ""); } else if (run.silent < 24) ring(noise.x, .15, noise.z, run.silent, C.green(), clamp(1 - run.silent / 24), 900, 1);
        window.hiss && window.hiss(loud < .05 && !run.silent ? .05 : loud);
      } },
  ];
  const LAST = acts.length - 1;
  function level() { words("How many|is too many?", "The higher a wedge floats, the more days it was interfered. The plugin colors them red from 4 days. Set the level to 4."); controls('<label for="lim">At least <b id="limn"></b></label><input id="lim" type="range" min="1" max="7" value="' + run.limit + '">'); const e = $("lim"), show = () => { run.limit = +e.value; $("limn").textContent = count(run.limit, "day"); tone(240 + run.limit * 50, 240 + run.limit * 50, .12, .04); }; e.oninput = show; e.onchange = () => { if (run.limit === 4) { run.glad = time; solved(count(cells.filter(c => c.days >= 4).length, "cell") + " stay red. That is the wedge layer the plugin draws on your map."); } }; show(); }
  function keys() { $("keys").innerHTML = Object.entries(STATE).map(([n, c]) => '<span class="' + c + '">' + n + (run.done.has(2) ? " " + sites.filter(s => s.state === n).length : "") + "</span>").join(""); }
  function find(quiet) { const list = run.words.toLowerCase().split(/[,;\n]/).map(w => w.trim().replace(/^(lake|mill|bridge)s$/, "$1")).filter(w => w.length > 1); let n = 0; for (const s of sites) { const was = s.found; s.found = list.some(w => s.name.toLowerCase().includes(w)); n += s.found; if (s.found && !was && !quiet) tone(500 + n * 70, 500 + n * 70, .18, .04); } if (quiet && run.done.has(3)) return; if (targets.every(s => s.found)) solved(count(n, "site") + " with one line. In the plugin you can paste a whole list."); else if (list.length) say(n ? count(n, "site") + (n === 1 ? " lights up." : " light up.") + " Add the other word after a comma." : "No site has that in its name."); }
  function strong() { plus(noise.x, 1 + .1 * Math.sin(time * 2), noise.z, .42, C.pink(), 1); column(noise.x, noise.z, 0, 1, C.pink(), .8, 30); tag(noise.x, 1.85, noise.z, "Strong 1", "pink"); }
  function inside() { const c = run.circle; let n = 0; for (const m of marks) { m.in = Math.hypot(m.x - c.x, m.z - c.z) <= c.r; n += m.in; } const red = cells.filter(e => e.hit && Math.hypot(e.s.x - c.x, e.s.z - c.z) <= c.r).length; $("radn").textContent = Math.round(c.r * UNIT) + " m"; $("tally").innerHTML = "<b>" + n + "</b> " + (n === 1 ? "source" : "sources") + " <b>" + red + "</b> red " + (red === 1 ? "cell" : "cells"); if (run.inside !== n) { tone(300 + n * 60, 300 + n * 60, .12, .04); run.inside = n; } }
  function check() { if (run.done.has(5)) return; const n = marks.filter(m => m.in).length; if (marks[0].in && n >= 6) { burst(run.circle.x, run.circle.z, C.green()); solved("All six are in. Select inside gives you this list on the Visits page."); } else say(marks[0].in ? n + " of 6. Move the circle a little, or make it bigger." : "The strong spot is the purple plus. Put the circle over it."); }
  const load = d => d.reduce((a, k) => a + (k.t === "T" ? 1 / 5 : 1 / 7), 0);
  function stone(x, y, z, h, t, a = 1, k = 1) { const c = t === "T" ? C.green() : C.pink(); box(x, y, z, 1.5 * k, h * .86 * k, c, a, 260); for (let i = 0; i < 420; i++) put(x + (R[i] - .5) * 1.5 * k, y + R[i + 300] * h * .86 * k, z + (R[i + 600] - .5) * 1.5 * k, c, .35 * a, 0); }
  function stop(i) { if (!run.queue.length) return; const t = run.queue[0], d = run.days[i]; if (load(d) + (t === "T" ? 1 / 5 : 1 / 7) > 1.001) { run.shakes[i] = 1; return miss("Day " + (i + 1) + " is full. Use another day."); } run.queue.shift(); d.push({ t }); tone(t === "T" ? 392 : 523, t === "T" ? 196 : 330, .25); tally(); if (!run.queue.length) solved("All stops have a day. Plan My Week fills the week by itself, and you drag what you want to change."); }
  function tally() { $("tally").innerHTML = "<b>" + run.queue.length + "</b> to go"; }
  function end() { words("Silence.", "That was the whole week, from the file to the fix. The town is made up and the work is simpler here. In the plugin it's your files and your map."); controls('<p class="go"><a class="button" href="https://github.com/EthanFrancisco/interference-qgis-plugin/releases/latest">Download</a> <button class="button line" id="more" type="button">Start again</button></p>'); $("more").onclick = () => { hide(); for (const b of kit.children) b.classList.remove("ok"); go(1); }; next.hidden = true; main.classList.add("end"); }
  function controls(html) { hands.innerHTML = html; }

  /* ---- Hear it: the nearer the pointer is to the noise, the louder ---- */
  let over = null;
  function listen() {
    if (act === LAST) return; if (act !== 0 && act !== 4 || !over) return window.hiss && window.hiss(act === 0 || act === 4 ? .12 : 0);
    const g = L.ground(...over); if (!g) return; const x = clamp(g[0], -11, 11), z = clamp(g[1], -11, 11), d = Math.hypot(x - noise.x, z - noise.z), v = clamp(1.05 * Math.exp(-d * .24)); tag(x, .15, z, Math.round(-118 + 60 * v) + " dBm", v > .5 ? "red" : ""); window.hiss && window.hiss(Math.max(.03, v), (L.spot([noise.x, 0, noise.z])[0] - over[0]) / L.W * 2);
  }

  /* ---- What is under the pointer ---- */
  function site(p) { let best = null, far = Math.max(34, L.W * .03); for (const s of sites) { const q = L.spot([s.x, V, s.z]), d = Math.hypot(q[0] - p[0], q[1] - p[1]); if (q[2] && d < far) { far = d; best = s; } } return best; }
  function wedgeAt(p) { let best = null, far = 30; for (const c of cells) if (c.hit) { const q = L.spot([c.s.x + Math.cos(c.dir) * .55, V, c.s.z + Math.sin(c.dir) * .55]), d = Math.hypot(q[0] - p[0], q[1] - p[1]); if (d < far) { far = d; best = c; } } return best; }

  /* ---- Camera and picture ---- */
  let act = -1, eye = null, turn = [0, 0], turned = [0, 0], running = false, last = 0, sharp = 1.75, slow = 0, ticks = 0, until = 0;
  const go3 = (a, b, k) => a.map((v, i) => still ? b[i] : lerp(v, b[i], k));
  function frame(now) {
    running = false; if (act < 0) return; if (last && now - last < 10.5) { running = true; requestAnimationFrame(frame); return; } const dt = last ? Math.min(.05, (now - last) / 1000) : .016; last = now; if (!still) time += dt;
    const want = document.documentElement.dataset.theme === "dark" ? 0 : 1; day = still ? want : lerp(day, want, 1 - Math.exp(-dt * 4));
    const tall = L.W / L.H < .8, [look, dist, yaw, pitch] = acts[act].cam(), k = tall ? 1.55 : L.W / L.H < 1.3 ? 1.2 : 1; turned = go3(turned, turn, 1 - Math.exp(-dt * 7));
    const a = yaw + turned[0], b = clamp(pitch + turned[1], .08, 1.35), target = [look[0] + Math.sin(a) * Math.cos(b) * dist * k, look[1] + Math.sin(b) * dist * k, look[2] + Math.cos(a) * Math.cos(b) * dist * k, ...look], f = 1 - Math.exp(-dt * (act === LAST && !run.silent ? 3.2 : 2)); eye = eye ? go3(eye, target, f) : target;
    const shift = tall ? [0, act === 6 ? -.1 : act === 5 ? -.2 : -.06] : [L.W / L.H < 1.1 ? 0 : act === 6 ? -.34 : -.27, 0]; L.camera(eye.slice(0, 3), eye.slice(3), .82, shift);
    loose.clear(); used = 0; acts[act].frame(dt); listen(); if (run.sparks) { const s = run.sparks; s.t += dt; if (s.t > 1.6) run.sparks = null; else for (let i = 0; i < 420; i++) { const t = R[i] * TAU, r = s.t * (1 + R[i + 500] * 3.4), y = s.t * (1 + R[i + 900] * 5) - s.t * s.t * 2.6; put(s.x + Math.cos(t) * r, Math.max(.05, y + .4), s.z + Math.sin(t) * r, s.c, 1 - s.t / 1.6, i % 7 ? 0 : 1); } }
    for (let i = used; i < tags.children.length; i++) tags.children[i].hidden = true;
    let fast = 1 - Math.exp(-dt * 7); if (still) fast = 1; cells.forEach((c, i) => { c.now = c.now ? c.now.map((v, n) => lerp(v, c.want[n], fast)) : [...c.want]; cellData.set(c.now.slice(0, 4), i * 4); cellData.set([c.now[4], c.now[5], 0, 0], 2048 + i * 4); }); L.cells(cellData); loose.send();
    const bg = two([.018, .024, .032], [.9, .925, .925]), d3 = Math.hypot(eye[0] - eye[3], eye[1] - eye[4], eye[2] - eye[5]);
    L.draw(still1, still1, { uMix: 0, uTime: time, uDay: day, uFocus: d3, uAper: act === LAST ? .006 : .0035, uSplit: 2, uLit: 0, uNoise: 0, uBorn: born = still ? 1 : Math.min(1, born + dt / 1.8), uShow: 0, uSway: 0, uBold: day * .5, uWave: [0, 0], uSrc: [0, 0, 0], uPtr: [0, 0, 0], uInk: two([.85, 1, 1.12], [.3, .42, .48]), uHot: C.red(), uGood: C.green(), uPulse: new Array(12).fill(0), uDrive: 0 }, bg, null, loose);
    const cost = now - (frame.was || now); frame.was = now; if (cost > 0 && cost < 400) { slow += cost; if (++ticks === 45) { const fps = 45000 / slow; slow = ticks = 0; if (fps < 38 && !window.keepall) { if (sharp > 1.2) { sharp = 1.1; resize(); } else if (L.bloom) L.bloom = false; else if (L.count > L.N * .5) L.count = Math.round(L.count * .8); else if (sharp > .8) { sharp = .8; resize(); } } } }
    if (!still || performance.now() < until) wake();
  }
  let born = 0;
  function wake() { if (!running && act >= 0 && !document.hidden) { running = true; requestAnimationFrame(frame); } }
  const nudge = () => { until = performance.now() + 600; wake(); };
  function resize() { const b = canvas.getBoundingClientRect(); if (b.width) { L.size(b.width, b.height, Math.min(sharp, devicePixelRatio || 1)); nudge(); } }

  /* ---- Pointer and keys. An arrow key moves a cursor, for who has no mouse ---- */
  const stage = $("stage"); let down = null, spot = null;
  const place = e => { const b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
  stage.addEventListener("pointerdown", e => { if (e.button) return; const p = place(e), g = L.ground(...p), a = acts[act]; down = { p, was: p, g, id: e.pointerId, far: 0, mine: a.grab ? a.grab(g) : !!a.drag && act === 1 }; stage.setPointerCapture(e.pointerId); cursor.hidden = true; spot = null; nudge(); });
  stage.addEventListener("pointermove", e => { over = place(e); nudge(); }); for (const n of ["pointerleave", "pointercancel"]) stage.addEventListener(n, () => { over = null; });
  stage.addEventListener("pointermove", e => { if (!down || down.id !== e.pointerId) return; const p = place(e), dx = p[0] - down.was[0], dy = p[1] - down.was[1], g = L.ground(...p), a = acts[act]; down.far += Math.hypot(dx, dy); if (!(down.mine && a.drag && a.drag(dx, dy, g, down.g)) && down.far > 8) turn = [clamp(turn[0] - dx * .005, -1.5, 1.5), clamp(turn[1] + dy * .004, -.4, .7)]; down.was = p; down.g = g; nudge(); });
  for (const n of ["pointerup", "pointercancel"]) stage.addEventListener(n, e => { if (!down) return; const d = down, a = acts[act]; down = null; if (d.mine && a.drop) a.drop(); if (n === "pointerup" && d.far < 9 && a.tap && !(d.mine && act === 5)) a.tap(d.p, L.ground(...d.p)); nudge(); });
  stage.addEventListener("keydown", e => { const m = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], a = acts[act]; if (m) { e.preventDefault(); if (!spot) spot = [L.W * .6, L.H * .5]; else spot = [clamp(spot[0] + m[0] * 18, 0, L.W), clamp(spot[1] + m[1] * 18, 0, L.H)]; cursor.hidden = false; cursor.style.transform = "translate(" + spot[0] + "px," + spot[1] + "px)"; if (act === 5) a.tap(spot, L.ground(...spot)); } else if (e.key === "Enter" && a.tap && spot) a.tap(spot, L.ground(...spot)); nudge(); });
  addEventListener("keydown", e => { if (e.key === " " && act === LAST && !run.silent && !/^(A|INPUT)$/.test(e.target.tagName) && e.target !== $("theme") && e.target !== $("sound")) { e.preventDefault(); run.hold = true; nudge(); } }); addEventListener("keyup", e => { if (e.key === " ") run.hold = false; });
  addEventListener("resize", () => { if (act >= 0) resize(); }); document.addEventListener("visibilitychange", () => { last = 0; run.hold = false; wake(); }); new MutationObserver(nudge).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); hands.addEventListener("input", nudge); hands.addEventListener("click", nudge);

  /* ---- From one act to the next ---- */
  kit.innerHTML = TOOLS.map(t => '<a aria-label="' + t[0] + '" href="#' + t[3] + '"><canvas class="dots" data-src="icons/' + t[4] + '.svg" aria-hidden="true"></canvas><span>' + t[0] + "</span></a>").join(""); dots(kit);
  next.addEventListener("click", () => go(act + 1));
  function go(n) { if (n > 0 && n <= 6) location.hash = TOOLS[n - 1][3]; else show(n); }
  function show(n) {
    act = n; turn = [0, 0]; over = null; if (still) turned = [0, 0]; main.dataset.act = n; main.classList.remove("end"); next.classList.remove("ready"); next.hidden = n === 7; next.textContent = n === 6 ? "Now drive" : "Next tool"; controls(""); run.hold = false; cursor.hidden = true; spot = null; run.sparks = null;
    const t = TOOLS[n - 1]; where.innerHTML = t ? "In QGIS: <b>" + t[0] + "</b>" + (t[5] ? ", on the tab <b>" + t[5] + "</b>" : "") + ", " + t[1] + '. <a href="' + WIKI + t[3] + '">All details</a>' : ""; [...kit.children].forEach((a, i) => { if (i === n - 1) a.setAttribute("aria-current", "step"); else a.removeAttribute("aria-current"); });
    stage.setAttribute("aria-label", t ? "The town. Move with the arrow keys, choose with Enter." : "The town"); acts[n].open(); last = 0; resize(); nudge();
  }
  hide();
  return { open(n) { if (n < 0) { act = -1; return; } show(n); }, get at() { return act; }, run: () => run, light: L, noise, sites, cells };
})();
window.Play = Play; if (!$("tools").hidden) Play.open(TOOLS.findIndex(t => "#" + t[3] === location.hash) + 1);
