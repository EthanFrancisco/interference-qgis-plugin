"use strict";
// The front page: one film of points that follows the scroll. Chapters 0 to 8 are the sections of #home in their order, and those after them belong to #about.
{
const HERO = 0, HUNT = 1, FILE = 2, MAP = 3, SOURCE = 4, DRIVE = 5, QUIET = 6, SIX = 7, END = 8, ABOUT = 9;
const canvas = $("light"), phone = Math.min(innerWidth, innerHeight) < 600, parts = [...document.querySelectorAll("#home > section, #about > section")];
let L = null; try { L = Light(canvas, phone ? 42000 : 95000); } catch (e) { console.error(e); }
if (!L) document.documentElement.classList.add("nolight");

/* ---- The made-up town, 30 by 30 steps, with the noise in the middle of the red ---- */
const size = 54, span = 1620, town = build(span, span, size, 23, () => -1e4), to = v => (v - span / 2) / size, CORE = [3.4, -2.2], HOME2 = [-6.2, 4.6];
const rnd = dice(3), cellsHit = [];
for (const s of town.sites) { s.X = to(s.x); s.Z = to(s.y); s.cells.forEach(c => { const hit = (q, r) => { const d = Math.hypot(s.X - q[0], s.Z - q[1]), off = Math.abs(((Math.atan2(q[1] - s.Z, q[0] - s.X) - c.dir) % TAU + TAU * 1.5) % TAU - Math.PI); return d < r && off < .87; }; c.flag = hit(CORE, 5.2) ? 1 : hit(HOME2, 3.2) ? 2 : 0; if (c.flag) cellsHit.push(c.flag); }); }
const before = cellsHit.length, after = cellsHit.filter(f => f === 2).length;

/* ---- The pictures ---- */
const G = [.62, .78, .86], W1 = [.95, 1, 1], DIM = [.34, .46, .54];
const shots = {
  field: (put, n) => { const k = Math.ceil(Math.sqrt(n * 1.25)), r = Math.ceil(n / k); for (let j = 0; j < r; j++) for (let i = 0; i < k; i++) { const x = (i / k - .5) * 34, z = (j / r - .62) * 30; if (!put(x + (rnd() - .5) * .06, 0, z + (rnd() - .5) * .06, G)) return; } },
  file: (put, n) => {             // a sheet: rows of cells, each a small bar, seven days wide
    const rows = 46, cols = 15, per = Math.floor(n * .9 / rows / cols); for (let j = 0; j < rows; j++) { const bad = rnd() < .16; for (let i = 0; i < cols; i++) { const day = i > 7, w = i === 0 ? .92 : day ? .5 : .3 + rnd() * .5, hot = day && bad && rnd() < .75; for (let k = 0; k < per; k++) put((i - cols / 2) * 1.05 + rnd() * w, 9.4 - j * .42 + (rnd() - .5) * .15, (rnd() - .5) * .05, hot ? W1 : i === 0 ? G : DIM, hot ? 2 : 0); } }
    while (put((rnd() - .5) * 30, rnd() * 20 - 8, -2 - rnd() * 8, DIM)); },
  town: (put, n) => {
    const close = (x, z) => Math.hypot(x, z), blocks = [...town.blocks].map(q => ({ q, x: to((q[0][0] + q[2][0]) / 2), z: to((q[0][1] + q[2][1]) / 2) })).filter(b => { const d = Math.hypot(b.x - 1.5, b.z + .5); return d < 10.5 && rnd() < (d < 4.5 ? .62 : .3); });
    const streets = Math.floor(n * .36), walls = Math.floor(n * .4), fans = Math.floor(n * .2), list = town.roads.filter(r => close(to(r.a.x), to(r.a.y)) < 15);
    for (let i = 0; i < streets; i++) { const r = list[i % list.length], f = rnd(), o = (rnd() < .5 ? -1 : 1) * (r.big ? .1 : .06); const ax = to(r.a.x), az = to(r.a.y), dx = to(r.b.x) - ax, dz = to(r.b.y) - az, l = Math.hypot(dx, dz); put(ax + dx * f - dz / l * o, 0, az + dz * f + dx / l * o, r.big ? G : DIM); }
    const per = Math.floor(walls / blocks.length); for (const b of blocks) { const q = b.q.map(v => [to(v[0]), to(v[1])]), d = Math.hypot(b.x - 1, b.z + 3), h = .2 + rnd() * .45 + Math.max(0, 1 - d / 6) * rnd() * 2.1; for (let i = 0; i < per; i++) { const e = rnd() * 4 | 0, a = q[e], c = q[(e + 1) % 4], f = rnd(), way = rnd(); if (way < .36) put(a[0], rnd() * h, a[1], G); else if (way < .86) put(lerp(a[0], c[0], f), h, lerp(a[1], c[1], f), W1); else put(lerp(a[0], c[0], f), rnd() * h, lerp(a[1], c[1], f), DIM); } }
    const cells = town.sites.filter(s => close(s.X, s.Z) < 13).flatMap(s => s.cells.map(c => ({ s, c }))), hot = cells.filter(e => e.c.flag), weight = hot.length * 3 + cells.length - hot.length, each = fans / weight;
    for (const { s, c } of cells) for (let i = 0; i < each * (c.flag ? 3 : 1); i++) { const edge = rnd(), a = c.dir + (edge < .34 ? -.5 : edge < .68 ? .5 : (rnd() - .5)), r = edge < .68 ? rnd() * .95 : edge < .86 ? .95 : Math.sqrt(rnd()) * .95; put(s.X + Math.cos(a) * r, 2.25, s.Z + Math.sin(a) * r, c.flag ? G : DIM, c.flag); }
    for (const s of town.sites) for (let i = 0; i < 12; i++) put(s.X, rnd() * 2.25, s.Z, DIM);
    while (put((rnd() - .5) * 30, 0, (rnd() - .5) * 30, DIM)); },
  pair: (put, n) => {             // two rings through each other
    for (let i = 0; i < n * .86; i++) { const a = rnd() * TAU, b = rnd() * TAU, r = 2.3 + Math.cos(b) * .32, h = Math.sin(b) * .32, one = i % 2; if (one) put(-1.25 + Math.cos(a) * r, 3 + Math.sin(a) * r, h, [.3, .8, .35], 3); else put(1.25 + Math.cos(a) * r, 3 + h * .9 + Math.sin(a) * r * .5, Math.sin(a) * r * .87, [1, .55, .2], 3); }
    while (put((rnd() - .5) * 26, rnd() * 12 - 3, -3 - rnd() * 9, DIM)); },
};
function dotsOf(img) {            // the filled points of an icon, and which of them are on an edge
  const c = document.createElement("canvas"); c.width = c.height = 160; const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0, 160, 160); const d = g.getImageData(0, 0, 160, 160).data, on = [];
  for (let y = 0; y < 160; y++) for (let x = 0; x < 160; x++) { const i = (y * 160 + x) * 4; if (d[i + 3] > 90 && Math.min(d[i], d[i + 1], d[i + 2]) < 225) { const edge = [[3, 0], [-3, 0], [0, 3], [0, -3]].some(([a, b]) => { const j = ((y + b) * 160 + x + a) * 4; return !(d[j + 3] > 90) || Math.abs(d[j] - d[i]) + Math.abs(d[j + 1] - d[i + 1]) + Math.abs(d[j + 2] - d[i + 2]) > 90; }); on.push([x, y, d[i] / 255, d[i + 1] / 255, d[i + 2] / 255, edge]); } }
  return { on, edges: on.filter(o => o[5]) };
}
function fromImage(list, wide, places = [[0, 3]]) {   // icons as points, in their own colours and a bit thick
  const all = list.map(dotsOf);
  return L.picture((put, n) => { for (let i = 0; i < n * .86; i++) { const k = i % all.length, j = i / all.length | 0, from = j % 3 ? all[k].edges : all[k].on, o = from[rnd() * from.length | 0]; put(places[k][0] + ((o[0] + rnd()) / 160 - .5) * wide, places[k][1] - ((o[1] + rnd()) / 160 - .5) * wide, (rnd() - .5) * (j % 3 ? .7 : .15), [o[2], o[3], o[4]], 3); } while (put((rnd() - .5) * 26, rnd() * 12 - 3, -3 - rnd() * 9, DIM)); });
}
const made = {}, picture = name => made[name] || (shots[name] ? made[name] = L.picture(shots[name]) : null);

/* ---- The route of the day ---- */
function path(a, b) { const cost = new Map([[a, 0]]), from = new Map(), open = new Set([a]); while (open.size) { let n = null; for (const o of open) if (!n || cost.get(o) < cost.get(n)) n = o; if (n === b) break; open.delete(n); for (const t of n.to) { const c = cost.get(n) + far(n, t); if (!(cost.get(t) <= c)) { cost.set(t, c); from.set(t, n); open.add(t); } } } const out = [b]; while (out[0] !== a && from.has(out[0])) out.unshift(from.get(out[0])); return out; }
const near = (x, z) => town.nodes.reduce((a, b) => Math.hypot(to(a.x) - x, to(a.y) - z) < Math.hypot(to(b.x) - x, to(b.y) - z) ? a : b), stops = [[-7, 6], [-5, -1], [-.5, 3.5], [1, -5], CORE].map(p => near(...p)), way = [stops[0]];
for (let i = 1; i < stops.length; i++) way.push(...path(stops[i - 1], stops[i]).slice(1));
const road = []; for (let i = 1; i < way.length; i++) { const a = way[i - 1], b = way[i], l = far(a, b) / size, k = Math.ceil(l * 42); for (let j = 0; j < k; j++) { const f = j / k; road.push([to(a.x) + (to(b.x) - to(a.x)) * f, .06, to(a.y) + (to(b.y) - to(a.y)) * f]); } }
const smooth = road.map((_, i) => { let x = 0, z = 0, n = 0; for (let k = -60; k <= 60; k += 6) { const p = road[clamp(i + k, 0, road.length - 1)]; x += p[0]; z += p[2]; n++; } return [x / n, z / n]; });
let line = null;

/* ---- What the film shows now ---- */
const mode = { uWave: [1, 1], A: "field", B: "field", mix: 1, want: "field" }, ptr = { x: 2, z: -2, on: 0, px: innerWidth * .7, py: innerHeight * .5, last: -9 }, pulses = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
let split = 1.3, held1 = null, waiting = false, ready = false, loaded = 0, intro = 0, touch = [0, 3, 0, 1], chapter = 0, f = 0, pos = 0, time = 0, born = 0, src = [2, -3], hidden = null, found = false, noise = 1, show = 0, lit = 0, drive = 0, day = document.documentElement.dataset.theme === "dark" ? 0 : 1, pick = 0, still = !moving;
const GATE = 3.5;                 // how high the opening looks, which puts the horizon below the name
const wave = n => n === "field" || n === "hello" ? 1 : 0;
function want(name) { mode.want = name; }
function advance(dt) {
  if (mode.mix < 1) mode.mix = still ? 1 : Math.min(1, mode.mix + dt / (mode.want !== mode.B ? .55 : 1.5));
  if (mode.mix >= 1 && mode.want !== mode.B && picture(mode.want)) { mode.A = mode.B; mode.B = mode.want; mode.mix = still ? 1 : 0; }
}
const CAM = [                     // where the camera stands and looks at in each chapter: [eye, look, how far the sharp part is]
  [[0, 3.1, 9.5], [0, .6, -2]], [[0, 7.6, 9.5], [0, 0, -.6]], [[-3.5, 1.2, 11], [-.5, 1.2, 0]], [[-7, 10.5, 12], [-.5, 0, -.5]], [[CORE[0] - 3.4, 4.2, CORE[1] + 6.2], [CORE[0], 1.2, CORE[1]]], [[-7, 2.6, 10], [-5, .6, 4]], [[6, 11, 12], [.5, 0, -.6]], [[0, 3, 11], [0, 3, 0]], [[0, 3, 13], [0, 3, 0]],
  [[7, 8, 10], [.5, 0, -1]], [[0, 3, 13], [0, 3, 0]], [[0, 3, 13], [0, 3, 0]], [[0, 3, 13], [0, 3, 0]], [[0, 3, 13], [0, 3, 0]]];
function camera() {
  const i = Math.min(CAM.length - 2, Math.floor(pos)), k = ease(pos - i), a = CAM[i], b = CAM[i + 1], tall = L.W / L.H < .8, mixv = (p, q) => p.map((v, n) => lerp(v, q[n], k));
  let eye = mixv(a[0], b[0]), look = mixv(a[1], b[1]);
  const onRoad = clamp(1 - Math.abs(pos - DRIVE) * 1.6); if (onRoad > 0) { const n = Math.floor(clamp(drive, 0, .999) * smooth.length), p = smooth[n], q = smooth[Math.min(smooth.length - 1, n + 95)], o = smooth[Math.max(0, n - 95)], e = ease(onRoad), b = smooth[Math.max(0, n - 190)], dx = p[0] - b[0], dz = p[1] - b[1], l = Math.hypot(dx, dz) || 1; eye = eye.map((v, i) => lerp(v, [p[0] - dx / l * 3.4, 2.05, p[1] - dz / l * 3.4][i], e)); look = look.map((v, i) => lerp(v, [q[0], .45, q[1]][i], e)); void o; }
  const t = time * .1, far = tall ? pos > 1.4 && pos < 2.6 || pos > 6.5 ? 1.75 : 1.3 : 1;
  eye = eye.map((v, n) => look[n] + (v - look[n]) * far); if (!still) { eye[0] += Math.sin(t) * .35 + (ptr.px / L.W - .5) * .7; eye[1] += Math.cos(t * 1.3) * .14 - (ptr.py / L.H - .5) * .35; }
  if (intro) { const e = ease(intro); eye = eye.map((v, i) => lerp(v, [(ptr.px / L.W - .5) * 1.2, 2.5 - (ptr.py / L.H - .5) * .5, 13][i], e)); look = look.map((v, i) => lerp(v, [0, GATE, 0][i], e)); }
  const side = tall ? 0 : [-.0, 0, .34, .2, .22, .18, -.2, .36, .42, .3, .42, .42, .42, .42], s = tall ? [0, 0] : [-lerp(side[i], side[i + 1], k), 0]; if (tall) s[1] = -lerp([.1, .1, .28, .25, .2, .2, .25, .42, .5, .3, .5, .55, .5, .6][i], [.1, .1, .28, .25, .2, .2, .25, .42, .5, .3, .5, .55, .5, .6][i + 1], k);
  if (intro) { s[0] *= 1 - ease(intro); s[1] = lerp(s[1], 0, ease(intro)); } L.camera(eye, look, .82, s); return Math.hypot(eye[0] - look[0], eye[1] - look[1], eye[2] - look[2]);
}
const BG = [[.022, .03, .038], [.9, .925, .925]];
function frame(now) {
  running = false; if (last && now - last < 10.5) { running = true; requestAnimationFrame(frame); return; }      // 60 pictures a second are enough on a 120 or 144 Hz screen
  const dt = last ? Math.min(.05, (now - last) / 1000) : .016; last = now; if (!still) time += dt;
  const go = (v, to, k) => still ? to : v + (to - v) * (1 - Math.exp(-dt * k)), night = document.documentElement.dataset.theme === "dark" ? 0 : 1;
  pos = go(pos, chapter + clamp((f - .62) / .38) * (chapter === END || chapter === parts.length - 1 ? 0 : 1), 5); if (!waiting) born = still ? 1 : Math.min(1, born + dt / 2.6); day = go(day, night, 3);
  lit = go(lit, chapter > FILE || chapter === FILE && f > .34 ? 1 : 0, 1.2); split = go(split, chapter < QUIET ? 1.3 : chapter > QUIET ? -1.3 : held1 === null ? lerp(1.15, L.W / L.H < .8 ? 0 : -.3, ease(clamp(f * 2.6))) + (still ? 0 : Math.sin(time * .9) * .035) : held1, held1 === null ? 4 : 16); drive = go(drive, chapter === DRIVE ? clamp(f * 1.15) : chapter > DRIVE ? 1 : 0, 4); show = go(show, chapter === HUNT && !found ? 1 : 0, chapter === HUNT && !found ? 7 : 4); noise = go(noise, chapter === HUNT ? found ? 1.5 : hidden && looking ? 1.15 : 0 : chapter > HUNT && chapter < QUIET ? 1 : chapter >= QUIET ? 0 : 1, chapter === HUNT && !found ? 7 : 2);
  want(waiting ? "hello" : chapter <= HUNT ? "field" : chapter === FILE ? "file" : chapter <= QUIET ? "town" : chapter === SIX ? "icon" + pick : chapter < ABOUT ? "logo" : ["town", f > .58 ? "logo" : "three", "icon" + [3, 1, 4, 2][grown], "pair", "logo"][chapter - ABOUT]); advance(dt);
  if (waiting) {
    born = Math.min(.999, go(born, ready ? 1 : loaded * .8, ready ? 3.4 : 3.4)); const text = Math.round(Math.min(ready ? 100 : 99, born * 100 / (ready ? .97 : 1))); if (!open) { $("load").textContent = "Getting ready, " + text + "%"; gate.style.setProperty("--done", text / 100); if (ready && born > .97) opened(); }
    const idle = time - ptr.last > 2.5 || !ptr.last, w = L.wall(ptr.px, ptr.py), aim = idle ? [touch[0], touch[1]] : w; touch = [go(touch[0], aim[0], idle ? 2 : 10), go(touch[1], aim[1], idle ? 2 : 10), go(touch[2], open && !idle ? 1 : 0, 3), innerWidth / innerHeight < .8 ? 2.2 : 1];
  }
  intro = waiting ? 1 : go(intro, 0, 1.5); if (intro < .001) intro = 0; const word = ease(intro);
  const dist = camera(), g = L.ground(ptr.px, ptr.py); if (g) { const x = clamp(g[0], -14, 14), z = clamp(g[1], -16, 10); ptr.x = go(ptr.x, x, 9); ptr.z = go(ptr.z, z, 9); }
  const quiet = time - ptr.last > 3; if (chapter === HUNT) { if (!hidden && show > .985 && noise < .02 && Math.abs(pos - HUNT) < .04) { looking = false; left = [ptr.px, ptr.py]; src = hidden = hideout(); glow.style.transition = "none"; glow.style.opacity = 0; void glow.offsetWidth; } } else   // the noise moves only once the dark has covered it, so nobody sees where it goes
  if (chapter < HUNT) { const x = quiet ? Math.sin(time * .32) * 5.5 : ptr.x, z = quiet ? -3.4 + Math.cos(time * .47) * 2.6 : ptr.z; src = [go(src[0], x, 2.2), go(src[1], z, 2.2)]; } else src = CORE;
  for (const p of pulses) if (p[3] > 0) { p[3] += dt; if (p[3] > 5) p[3] = 0; }
  const bg = BG[0].map((v, i) => lerp(v, BG[1][i], day)), ink = [1, 1, 1].map((v, i) => lerp([.72, .88, 1][i], [.16, .26, .32][i], day)), two = (a, b) => a.map((v, i) => lerp(v, b[i], day));
  line = line || L.line(road);
  L.gain = lerp(L.gain, waiting ? .55 : chapter >= SIX ? .3 : .85, .06); L.draw(picture(mode.A), picture(mode.B), { uMix: mode.mix, uTime: time, uDay: day, uFocus: dist, uAper: chapter === HUNT ? .004 : .012, uSplit: split, uWord: word, uTouch: touch, uLit: lit, uNoise: noise * (1 - word), uBorn: 1 - Math.pow(1 - born, 3), uShow: show, uSway: still ? 0 : mode.mix < 1 ? 1 : mode.B === "field" ? 1 : .22, uWave: [wave(mode.A), wave(mode.B)], uSrc: [src[0], 0, src[1]], uPtr: [ptr.x, ptr.z, quiet && chapter !== HUNT ? 0 : 1], uInk: ink, uHot: two([1, .13, .16], [.84, .06, .1]), uGood: two([.3, 1, .55], [.05, .55, .25]), uPulse: pulses.flat(), uDrive: chapter >= DRIVE && chapter <= QUIET ? drive : 0 }, bg, line);
  if (!waiting) overlay(dt);
  const cost = now - (frame.was || now); frame.was = now; if (cost > 0 && cost < 400) { slow += cost; ticks++; if (ticks === 50) { const fps = 50000 / slow; slow = ticks = 0; if (fps < 40 && !window.keepall) { if (sharp > .8) { sharp = Math.max(.75, sharp - .4); resize(); } else if (L.bloom) L.bloom = false; else if (L.count > L.N * .35) L.count = Math.round(L.count * .7); } } }
  if (!still || performance.now() < until) wake();
}
let running = false, last = 0, until = 0, slow = 0, ticks = 0, sharp = 1.75, seen = true;
function wake() { if (L && !running && !document.hidden && $("tools").hidden) { running = true; requestAnimationFrame(frame); } }
function nudge() { until = performance.now() + 900; wake(); }
function resize() { if (!L) return; const b = canvas.getBoundingClientRect(); if (b.width) { L.size(b.width, b.height, Math.min(sharp, devicePixelRatio || 1)); nudge(); } }

/* ---- Light around the noise, the antenna at the pointer, the meter ---- */
const glow = $("glow"), aim = $("aim"); let level = -120, told = "", meter = ""; const meters = document.querySelectorAll("#aim, #hear, .bar");
function overlay(dt) {
  const at = chapter === SOURCE || chapter === DRIVE ? [CORE[0], .7, CORE[1]] : [src[0], .2, src[1]], p = L.spot(at), on = chapter === HERO ? .8 : chapter === HUNT ? found ? 1 : 0 : chapter === MAP ? .25 : chapter === SOURCE ? 1 : chapter === DRIVE ? .7 : 0;
  glow.style.transform = "translate(" + p[0].toFixed(1) + "px," + p[1].toFixed(1) + "px) scale(" + (clamp(9 / Math.max(1, p[3]), .4, 3) * (1 + .08 * Math.sin(time * 6.8))).toFixed(3) + ")"; glow.style.transition = chapter === HUNT && !found ? "opacity .35s" : ""; glow.style.opacity = p[2] ? on : 0;
  const car = smooth[Math.floor(clamp(drive, 0, .999) * smooth.length)], ear = chapter === DRIVE ? car : quietly() && chapter === SOURCE ? [src[0] + 5 * (1 - f), src[1] + 3 * (1 - f)] : [ptr.x, ptr.z], d = Math.hypot(ear[0] - src[0], ear[1] - src[1]), noisy = chapter === QUIET ? clamp((split + 1) / 2) : 0, to = chapter > QUIET || chapter === HUNT && !found && !(hidden && looking) ? -121 : chapter === QUIET ? -121 + 46 * noisy : -58 - 62 * (1 - Math.exp(-d * .22));
  side = clamp(chapter === QUIET ? split : (p[0] / L.W - .5) * 1.8, -1, 1); place(p, ear); level += (to + Math.sin(time * 9) * .7 - level) * Math.min(1, dt * 8);
  const text = Math.round(level) + " dBm"; if (text !== told) { told = text; for (const e of document.querySelectorAll(".dbm")) e.textContent = text; }
  const m = clamp((level + 118) / 58); const now = m.toFixed(2); if (now !== meter) { meter = now; for (const e of meters) e.style.setProperty("--m", now); }      // only on what shows it, so the page isn't styled anew for every frame
  const turn = chapter === HUNT && !found || chapter >= QUIET ? time * 1.4 : Math.atan2(p[1] - ptr.py, p[0] - ptr.px); aim.style.transform = "translate(" + ptr.px + "px," + ptr.py + "px) rotate(" + turn + "rad)";
  if (sound) tune();
  type();
}

/* ---- Letters that get wider and narrower with the noise ---- */
const heads = [...document.querySelectorAll(".film .big")]; for (const h of heads) { const text = h.textContent; h.setAttribute("aria-label", text); h.innerHTML = text.split("|").map(l => '<span class="ln" aria-hidden="true">' + [...l.trim()].map(c => c === " " ? " " : "<i>" + c + "</i>").join("") + "</span>").join(" "); h.setAttribute("aria-label", text.replace(/\s*\|\s*/g, " ")); }
const glyphs = parts.map(p => [...p.querySelectorAll(".big i")]); let typed = 0;
function type() {
  if (still || ++typed % 2) return; const loud = chapter >= QUIET ? 0 : chapter === HERO ? 1 : .55;
  glyphs[chapter].forEach((e, i) => { const v = loud * Math.pow(Math.max(0, Math.sin(time * 2.1 - i * .42)), 3); e.style.fontVariationSettings = '"wdth" ' + (100 - 30 * loud * .4 + 25 * v).toFixed(1) + ', "wght" ' + Math.round(560 + 260 * v); });
}

/* ---- Pointer, taps and the search for the hidden noise ---- */
addEventListener("pointermove", e => { ptr.px = e.clientX; ptr.py = e.clientY; ptr.last = time; if (e.pointerType === "mouse" && Math.hypot(ptr.px - left[0], ptr.py - left[1]) > 40) looking = true; document.documentElement.classList.toggle("fine", e.pointerType === "mouse"); nudge(); }, { passive: true });
addEventListener("pointerdown", e => { ptr.px = e.clientX; ptr.py = e.clientY; ptr.last = time; if (!L || $("home").hidden || e.target.closest("a,button")) return; down = [e.clientX, e.clientY]; looking = true; });
let down = null, next = 0; addEventListener("pointercancel", () => { down = null; looking = false; });      // the finger scrolled the page, it didn't look for anything
addEventListener("pointerup", e => { if (!down) return; const near = Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 9; down = null; if (!near || !L) return; const g = L.ground(e.clientX, e.clientY); if (!g) return; pulse(g, 1); if (chapter === HUNT && !found && hidden) guess(g); });
function pulse(g, k) { const p = pulses[next++ % 3]; p[0] = g[0]; p[1] = g[1]; p[2] = k; p[3] = .01; if (sound) ping(); nudge(); }
let looking = false, left = [0, 0];       // the field stays calm until someone really looks: a mouse that moves away from the button, or a tap on the field
function hide() { hidden = null; found = looking = false; left = [ptr.px, ptr.py]; for (const p of pulses) p[3] = 0; $("say").textContent = (matchMedia("(hover: none)").matches ? "Tap the field, or slide your finger sideways. Where it gets red, the noise is near. Tap right on it to mark it." : "Move over the field. Where it gets red, the noise is near. Click to mark it."); $("again").hidden = true; }
function hideout() {                // a place that is on the screen, clear of the words, and far from the last one and from the finger
  const low = Math.max(...[...parts[HUNT].querySelectorAll("h2, p")].map(e => e.getBoundingClientRect().bottom)), far = Math.min(L.W, L.H) * .28; let best = null, most = -1;
  for (let i = 0; i < 60; i++) { const x = L.W * (.14 + Math.random() * .72), y = lerp(Math.min(low + 24, L.H * .7), L.H * .9, Math.random()), g = L.ground(x, y); if (!g || Math.hypot(g[0], g[1]) > 12) continue; const old = L.spot([src[0], 0, src[1]]), d = Math.min(Math.hypot(x - left[0], y - left[1]), Math.hypot(x - old[0], y - old[1])); if (d > most) { most = d; best = g; } if (d > far) return g; }
  return best || [3, -2];
}
function guess(g) {
  const d = Math.hypot(g[0] - hidden[0], g[1] - hidden[1]);
  if (d < 1.5) { found = true; $("say").textContent = "That's it. Now imagine doing it for a whole country."; $("again").hidden = false; pulse(hidden, 2); } else $("say").textContent = d < 3.2 ? "Close. Look where the red is strongest." : "Not there. Follow the red.";
}
$("again").addEventListener("click", () => { hide(); nudge(); }); hide();
addEventListener("keydown", e => { if (chapter !== HUNT || $("home").hidden || !L) return; const d = { ArrowLeft: [-40, 0], ArrowRight: [40, 0] }[e.key]; if (d) { looking = true; ptr.px = clamp(ptr.px + d[0], 0, L.W); ptr.last = time; nudge(); } if (e.key === "Enter" && e.target === document.body) { const g = L.ground(ptr.px, ptr.py); if (g) { pulse(g, 1); looking = true; if (!found && hidden) guess(g); } } });

/* ---- Sound: the noise itself, made here, quiet where the page is quiet ---- */
let sound = null, side = 0, loudNow = 0;
// v is how loud the interference is here, 0 to 1; pan is where it comes from, -1 left to 1 right. From loud to nothing it stops at once, and then the calm comes up.
function hiss(v, pan = 0) {
  if (!sound) { loudNow = v; return; } const t = sound.at.currentTime, set = (p, x, k) => p.setTargetAtTime(x, t, k), cut = v === 0;
  set(sound.gain.gain, .55 * v * v + .05 * v, cut ? .03 : .1); set(sound.band.frequency, 300 + 2900 * v, .15); set(sound.buzz.gain, .11 * v * v, cut ? .03 : .1); set(sound.rate.frequency, 3 + 15 * v, .2); set(sound.pan.pan, clamp(pan, -.8, .8), .1); set(sound.calm.gain, v > .02 ? .001 : .005, v > .02 ? .2 : 1.6);
  if (cut && loudNow > .3 && performance.now() - bell > 3000) { bell = performance.now(); [[523, .5], [784, 1.1], [1047, 1.8]].forEach(([hz, wait]) => setTimeout(() => tone(hz, hz, 2.6, .035), wait * 1000)); } loudNow = v;
}
let bell = -9999; window.hiss = hiss;
function tune() { hiss(waiting || chapter > QUIET ? 0 : clamp((level + 118) / 60), side); }
window.tone = (hz, to, long = .5, loud = .07) => { if (!sound) return; const t = sound.at.currentTime, o = sound.at.createOscillator(), g = sound.at.createGain(); o.type = "triangle"; o.frequency.setValueAtTime(hz, t); o.frequency.exponentialRampToValueAtTime(to || hz, t + long); g.gain.setValueAtTime(loud, t); g.gain.exponentialRampToValueAtTime(.0004, t + long); o.connect(g).connect(sound.out); o.start(t); o.stop(t + long); };
function ping() { const t = sound.at.currentTime, o = sound.at.createOscillator(), g = sound.at.createGain(); o.frequency.setValueAtTime(640, t); o.frequency.exponentialRampToValueAtTime(160, t + .9); g.gain.setValueAtTime(.08, t); g.gain.exponentialRampToValueAtTime(.0004, t + 1); o.connect(g).connect(sound.out); o.start(t); o.stop(t + 1); }
// On from the start, unless the visitor turned it off before. Browsers keep a page silent until the first click, tap or key, so it fades in then.
let loud = true; try { loud = localStorage.getItem("sound") !== "off"; } catch { }
function start() {
  if (!loud) return;
  if (sound) { if (sound.at.state !== "running" && !document.hidden) sound.at.resume(); return; }
  try {
    const at = new AudioContext(), data = at.createBuffer(1, at.sampleRate * 2, at.sampleRate), d = data.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const s = at.createBufferSource(), band = at.createBiquadFilter(), gain = at.createGain(), calm = at.createGain(), out = at.createGain(), buzz = at.createGain(), chop = at.createGain(), rate = at.createOscillator(), depth = at.createGain(), pan = at.createStereoPanner ? at.createStereoPanner() : Object.assign(at.createGain(), { pan: at.createGain().gain }); s.buffer = data; s.loop = true; band.type = "bandpass"; band.Q.value = 2.2; gain.gain.value = calm.gain.value = 0; out.gain.setValueAtTime(0, at.currentTime); out.gain.linearRampToValueAtTime(.7, at.currentTime + 2.5); out.connect(at.destination);
    s.connect(band).connect(gain).connect(chop); chop.gain.value = .72; rate.frequency.value = 6; depth.gain.value = .28; rate.connect(depth).connect(chop.gain); rate.start(); chop.connect(pan).connect(out); buzz.gain.value = 0;
    const low = at.createBiquadFilter(); low.frequency.value = 900; for (const hz of [100, 150.6, 301]) { const o = at.createOscillator(); o.type = "sawtooth"; o.frequency.value = hz; o.connect(low); o.start(); } low.connect(buzz).connect(chop); for (const hz of [110, 164.8, 220.6]) { const o = at.createOscillator(); o.frequency.value = hz; o.connect(calm); o.start(); } calm.connect(out); s.start(); sound = { at, band, gain, calm, out, buzz, rate, pan }; if ($("home").hidden) hiss(0); nudge();
  } catch { }
}
function button() { const b = $("sound"), text = loud ? "Turn the sound off" : "Turn the sound on"; b.dataset.on = loud; b.title = text; b.setAttribute("aria-label", text); }
$("sound").addEventListener("click", () => { loud = !loud; try { localStorage.setItem("sound", loud ? "on" : "off"); } catch { } if (loud) start(); else if (sound) { const old = sound; sound = null; old.out.gain.cancelScheduledValues(0); old.out.gain.setTargetAtTime(0, old.at.currentTime, .05); setTimeout(() => old.at.close(), 300); } button(); nudge(); });
for (const n of ["pointerup", "click", "keydown"]) addEventListener(n, e => { if (!(e.target.closest && e.target.closest("#sound")) && !(waiting && !ready)) start(); }, { capture: true, passive: true });
button();
document.addEventListener("visibilitychange", () => { last = 0; if (sound) sound.at[document.hidden ? "suspend" : "resume"](); wake(); });

/* ---- Before and after: a line to drag over the town ---- */
const line2 = $("split"), grab = $("grab"), hear = $("hear"); let dragging = false, shown = "";
const quietly = () => time - ptr.last > 3;
function place(p, ear) {
  line2.classList.toggle("on", chapter === QUIET && f > .06); if (chapter === QUIET) { const x = (split + 1) / 2 * L.W; line2.style.transform = "translateX(" + x.toFixed(1) + "px)"; const v = Math.round((split + 1) * 50); if (+grab.getAttribute("aria-valuenow") !== v) grab.setAttribute("aria-valuenow", v); }
  const on = (chapter === MAP || chapter === SOURCE || chapter === DRIVE) && lit > .5, q = on ? L.spot([ear[0], chapter === DRIVE ? .5 : .1, ear[1]]) : null; hear.classList.toggle("on", !!(q && q[2])); if (q) hear.style.transform = "translate(" + clamp(q[0], 50, L.W - 110).toFixed(1) + "px," + clamp(q[1], 90, L.H - 30).toFixed(1) + "px)";
}
function drag(x) { held1 = clamp(x / L.W * 2 - 1, -.94, .94); nudge(); }
grab.addEventListener("pointerdown", e => { dragging = true; grab.setPointerCapture(e.pointerId); e.preventDefault(); grab.focus({ preventScroll: true }); line2.classList.add("used"); }); grab.addEventListener("pointermove", e => { if (dragging) drag(e.clientX); }); for (const n of ["pointerup", "pointercancel"]) grab.addEventListener(n, () => { dragging = false; });
grab.addEventListener("keydown", e => { const d = { ArrowLeft: -.08, ArrowRight: .08, Home: -2, End: 2 }[e.key]; if (d) { e.preventDefault(); held1 = clamp((held1 === null ? split : held1) + d, -.94, .94); line2.classList.add("used"); nudge(); } });

/* ---- The opening: a calm sea and the logo, which gather while the page loads; silence until someone enters ---- */
const gate = $("gate"); let open = false;
function hello(img) {              // the sea of the first scene, with one point in six lent to the logo. They fall back into the sea later
  const c = document.createElement("canvas"), g = c.getContext("2d", { willReadFrequently: true }), on = []; c.width = c.height = 256; g.drawImage(img, 0, 0, 256, 256);
  const d = g.getImageData(0, 0, 256, 256).data; for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const i = (y * 256 + x) * 4; if (d[i + 3] > 200 && Math.max(d[i], d[i + 1], d[i + 2]) > 90) on.push([x, y, d[i], d[i + 1], d[i + 2]]); }
  const wide = innerWidth / innerHeight < .8 ? 3.3 : 3.9; let n = 0;
  return L.picture((put, count) => { shots.field((x, y, z, col) => { if (n++ % 6) return put(x, y, z, col); const o = on[rnd() * on.length | 0]; return put((o[0] + rnd() - 128) / 256 * wide, GATE + 2.05 - (o[1] + rnd() - 128) / 256 * wide, (rnd() - .5) * .22, Math.min(o[2], o[3], o[4]) > 200 ? [.6, .72, .78] : [o[2] / 255, o[3] / 255, o[4] / 255], 3); }, count); });
}
async function shut() {            // everything the page needs is made here, so nothing stutters later; the number shows how much of it is done
  waiting = true; intro = 1; scrollTo(0, 0); L.camera([0, 3, 13], [0, 3, 0], .82, [0, 0]); const rest = () => new Promise(r => setTimeout(r, 30)), jobs = [() => new Promise((done, no) => { const i = new Image(); i.onerror = no; i.onload = () => { made.hello = hello(i); mode.A = mode.B = mode.want = "hello"; mode.mix = 1; done(); }; i.src = "icon.svg"; }), ...drawn, () => { picture("town"); }, () => { picture("file"); }, () => { picture("pair"); }, () => document.fonts.ready];
  let n = 0; for (const job of jobs) { try { await Promise.race([job instanceof Promise ? job : job(), new Promise(r => setTimeout(r, 6000))]); } catch { } loaded = ++n / jobs.length; nudge(); await rest(); } ready = true; nudge();
}
function opened() { open = true; gate.classList.add("open"); }
function enter(x, y) {
  if (!waiting || !ready) return; waiting = false; born = 1; ptr.px = x; ptr.py = y; ptr.last = time; const g = L.wall(x, y); pulse([clamp(g[0], -6, 6), -3], .9); src = [clamp(g[0], -5, 5), -3]; gate.classList.add("gone"); delete document.documentElement.dataset.gate; document.documentElement.classList.add("waking"); tone(98, 392, 2.2, .1); setTimeout(() => { gate.hidden = true; }, 700); setTimeout(() => document.documentElement.classList.remove("waking"), 2600); nudge();
}
gate.addEventListener("click", e => enter(e.clientX || innerWidth / 2, e.clientY || innerHeight / 2));
addEventListener("wheel", () => enter(innerWidth / 2, innerHeight / 2), { passive: true }); addEventListener("keydown", e => { if (waiting && !e.ctrlKey && !e.metaKey && !e.altKey && !["Tab", "Shift", "Escape"].includes(e.key)) { e.preventDefault(); enter(innerWidth / 2, innerHeight / 2); } });

/* ---- Scrolling ---- */
function scroll() {
  if (!$("tools").hidden) return; const first = $("home").hidden ? ABOUT : 0, stop = first ? parts.length : ABOUT, eye = innerHeight * .5; let n = first; const box = parts.map(p => p.getBoundingClientRect()); for (let i = first; i < stop; i++) if (box[i].top <= eye) n = i;
  f = clamp((eye - box[n].top) / box[n].height); if (n === HERO) f = clamp(scrollY / (box[0].height - eye));
  if (n !== chapter || !parts[n].classList.contains("now")) { chapter = n; parts.forEach((p, i) => p.classList.toggle("now", i === n)); [...$("steps").children].forEach((a, i) => a.toggleAttribute("aria-current", i === n)); glyphs[n].forEach(e => e.removeAttribute("style")); }
  if (n === SIX && !held) choose(Math.min(5, Math.floor(clamp((f - .04) * 1.12) * 6)));
  if (n === ABOUT + 2) { const k = Math.min(3, Math.floor(clamp((f - .1) * 1.15) * 4)); if (k !== grown) { grown = k; [...$("grew").children].forEach((e, i) => e.classList.toggle("on", i === k)); } }
  nudge();
}
let grown = -1, soon = false; addEventListener("scroll", () => { held = false; if (!soon) { soon = true; requestAnimationFrame(() => { soon = false; scroll(); }); } }, { passive: true }); addEventListener("resize", () => { resize(); scroll(); });

/* ---- The six tools ---- */
let held = false; const icons = {};
$("six").innerHTML = TOOLS.map((t, i) => '<a href="#' + t[3] + '" data-n="' + i + '"><b>' + t[0] + "</b><span>" + t[2] + "</span></a>").join("");
function choose(n) { if (n === pick && $("six").children[n].classList.contains("on")) return; pick = n; [...$("six").children].forEach((a, i) => a.classList.toggle("on", i === n)); nudge(); }
for (const n of ["pointerover", "focusin"]) $("six").addEventListener(n, e => { const a = e.target.closest("a"); if (a && (n === "focusin" || e.pointerType === "mouse")) { held = true; choose(+a.dataset.n); } });
const drawn = L ? [...TOOLS.map((t, i) => ["icon" + i, "icons/" + t[4] + ".svg", 7]), ["logo", "icon.svg", 8]].map(([name, file, wide]) => new Promise(done => { const i = new Image(); i.onerror = done; i.onload = () => setTimeout(() => { made[name] = fromImage([i], wide); icons[name] = i; if (icons.icon0 && icons.icon2 && icons.icon4 && !made.three) made.three = fromImage([icons.icon0, icons.icon2, icons.icon4], 3.6, [[0, 5.1], [-2.1, 1.4], [2.1, 1.4]]); nudge(); done(); }, 60); i.src = file; })) : [];
$("was").textContent = before; $("left").textContent = after;

/* ---- Three views in one page: #tools, #about and everything else ---- */
function view() {
  const tool = TOOLS.findIndex(t => "#" + t[3] === location.hash), goal = tool < 0 ? $(location.hash.slice(1)) || $("home") : $("tools"), main = goal.closest("main") || $("home"), change = main.hidden;
  for (const m of document.querySelectorAll("main")) m.hidden = m !== main; if (change && main.id !== "tools") pos = chapter = main.id === "about" ? ABOUT : 0; document.documentElement.dataset.view = main.id; if (window.Play) Play.open(main.id === "tools" ? tool + 1 : -1);
  if (change || goal !== main) requestAnimationFrame(() => { if (goal === main) scrollTo({ top: 0, behavior: "instant" }); else if (main.id !== "tools") scrollTo({ top: goal.offsetTop + goal.offsetHeight * (goal === parts[0] ? 0 : .22), behavior: change || still ? "instant" : "smooth" }); else goal.scrollIntoView({ behavior: change || still ? "instant" : "smooth" }); resize(); scroll(); });
  else if (goal === main && location.hash) scrollTo({ top: 0, behavior: still ? "instant" : "smooth" });
}
addEventListener("hashchange", view); document.addEventListener("click", e => { const a = e.target.closest('a[href^="#"]'); if (a && a.getAttribute("href") === location.hash) { e.preventDefault(); view(); } });
calm.addEventListener("change", () => location.reload());
new MutationObserver(nudge).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
// A phone may take the drawing away while another app is open. When it gives it back, the page starts again where it was.
for (const c of document.querySelectorAll("canvas:not(.dots)")) { c.addEventListener("webglcontextlost", e => { e.preventDefault(); document.documentElement.classList.add("nolight"); }); c.addEventListener("webglcontextrestored", () => { try { sessionStorage.setItem("again", "1"); } catch { } location.reload(); }); }
view(); resize(); if (L && "gate" in document.documentElement.dataset) shut(); else { delete document.documentElement.dataset.gate; gate.hidden = true; } scroll(); requestAnimationFrame(() => document.documentElement.classList.add("on"));
}
