// Shared by both views: the made-up town, its roads and the six tools.
"use strict";
const $ = id => document.getElementById(id), TAU = Math.PI * 2, ease = f => f * f * (3 - 2 * f), lerp = (a, b, f) => a + (b - a) * f;
const calm = matchMedia("(prefers-reduced-motion: reduce)"), moving = !calm.matches;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const NAMES = ["North Lake", "Blue Market", "Green River", "South River", "East River", "Sunny Harbor", "New Lake", "Old Mill", "West Gate", "High Field", "Stone Bridge", "Palm Corner",
  "Long Beach Road", "River Bend", "Quiet Hill", "Red Barn", "Lower Town", "Upper Town", "Mango Street", "Bamboo Lane", "Fish Port", "Rice Mill", "Coconut Row", "Two Wells", "Clear Spring", "Bell Tower",
  "Lower Bridge", "Stone Chapel", "Long Field", "Corn Row", "Three Palms", "Wind Point", "Sand Street", "Cedar Hill", "Old Station", "White Gate", "East Port", "School Road", "Little Forest", "Round Hill", "Lime Street", "Banana Row", "South Gate", "Market Square", "Star Lane", "Heron Creek", "Shell Road", "Pine Court", "High Street", "Goat Hill", "Kite Field", "Rose Lane"];

function dice(seed) {             // always the same town
  return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
const far = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

/* A town: streets on a bent grid, blocks, parks, a river and sites with three cells each. wet(x, y) says how far into the water a place is. */
function build(w, h, size, seed, wet, river) {
  const rnd = dice(seed), cols = Math.ceil(w / size) + 3, rows = Math.ceil(h / size) + 3, grid = [], nodes = [], roads = [];
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
    const x = (i - 1 + (rnd() - .5) * .36 + Math.sin(j * .7) * .45) * size, y = (j - 1 + (rnd() - .5) * .36 + Math.sin(i * .55 + 1) * .5) * size;
    grid.push({ x, y, i, j, dry: wet(x, y) < -size * .3, to: [] });
  }
  const at = (i, j) => i < cols && j < rows ? grid[j * cols + i] : null, blocks = [], parks = [];
  for (const a of grid) for (const [b, big] of [[at(a.i + 1, a.j), a.j % 4 === 2], [at(a.i, a.j + 1), a.i % 5 === 3]]) {
    if (!b || !a.dry || !b.dry || (!big && rnd() < .13)) continue;
    roads.push({ a, b, big }); a.to.push(b); b.to.push(a);
  }
  let best = [];                  // only places that a car can reach
  const seen = new Set();
  for (const n of grid) if (n.dry && !seen.has(n)) {
    const group = [n]; seen.add(n);
    for (const g of group) for (const t of g.to) if (!seen.has(t)) { seen.add(t); group.push(t); }
    if (group.length > best.length) best = group;
  }
  nodes.push(...best);
  for (const a of grid) {
    const c = [a, at(a.i + 1, a.j), at(a.i + 1, a.j + 1), at(a.i, a.j + 1)];
    if (c.some(p => !p || !p.dry)) continue;
    const put = (u, v) => { const t = { x: c[0].x + (c[1].x - c[0].x) * u, y: c[0].y + (c[1].y - c[0].y) * u }, b = { x: c[3].x + (c[2].x - c[3].x) * u, y: c[3].y + (c[2].y - c[3].y) * u }; return [t.x + (b.x - t.x) * v, t.y + (b.y - t.y) * v]; };
    const r = rnd();
    if (r < .13) { parks.push([put(.1, .1), put(.9, .1), put(.9, .9), put(.1, .9)]); continue; }
    for (const [u, v] of [[.16, .16], [.56, .16], [.16, .56], [.56, .56]]) if (rnd() < .78) {
      const d = .2 + rnd() * .1, e = .2 + rnd() * .1;
      blocks.push([put(u, v), put(u + d, v), put(u + d, v + e), put(u, v + e)]);
    }
  }
  const sites = [], order = nodes.map(n => [rnd(), n]).sort((a, b) => a[0] - b[0]);
  for (const [, n] of order) {
    if (n.x < size * .6 || n.y < size * .6 || n.x > w - size * .6 || n.y > h - size * .6 || sites.some(s => far(s, n) < size * 1.75)) continue;
    const turn = rnd() * TAU;
    sites.push({ x: n.x, y: n.y, node: n, name: NAMES[sites.length % NAMES.length], cells: [0, 1, 2].map(k => ({ dir: turn + k * TAU / 3, on: 0, want: 0 })) });
  }
  return { w, h, size, roads, blocks, parks, nodes, sites, river, wet, cells: sites.flatMap(s => s.cells) };
}

function hears(site, cell, noise, reach) {
  const d = far(site, noise);
  if (d > reach) return false;
  const off = Math.abs(((Math.atan2(noise.y - site.y, noise.x - site.x) - cell.dir) % TAU + TAU * 1.5) % TAU - Math.PI);
  return off < .87 || d < reach * .12;
}

/* ---- The six tools, with the plugin's own icons ---- */
const TOOLS = [               // name in the menu, shortcut, what it does, its heading in the wiki, its icon, its tab
  ["Cells Interfered Wedge", "Ctrl+Alt+W", "Turns the weekly file, Excel or CSV, into wedges on the map.", "cells-interfered-wedge-ctrlaltw", "cells_interfered_wedge", "Wedges"],
  ["Week Memory", "Ctrl+Alt+K", "Shows what is new, still there, cleared or back since last week.", "week-memory-ctrlaltk", "week_memory", "Weeks"],
  ["Search Group", "Ctrl+Alt+F", "Searches all layers of a group at once, for one name or a whole list.", "search-group-ctrlaltf", "search_group", "Search"],
  ["Source Finder", "Ctrl+Alt+L", "Rates where the noise probably comes from.", "source-finder-ctrlaltl", "source_finder", "Locate"],
  ["Site Circles", "Ctrl+Alt+D", "Draws the circles, picks the sources inside and plays the route along the roads.", "site-circles-ctrlaltd", "site_circles", "Visits"],
  ["Plan My Week", "Ctrl+Alt+B", "Fills the days with the best circles. Drag to change them.", "plan-my-week-ctrlaltb", "week_plan", ""],
];
const WIKI = "https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#";
