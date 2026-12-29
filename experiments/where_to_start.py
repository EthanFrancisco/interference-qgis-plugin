"""Idea: say for each interfered mast whether to start at the site itself or to hunt for an outside source.

A cell that is bad while the cells around it, which look at the same ground, stay clean, is probably bad for a
reason at its own site: a fault there, or a source right beside it. Every spot in front of the cell is tried as
an outside source, and weighed against a fault of its own. The answer is the share for "at the site".
'At the site' is right when the true cause is a fault, a one-off, or a source less than 500 m away.
Limits were set on seeds 0 to 9 and are tested on seeds 100 and up.      where_to_start.py [networks]
"""
import sys

import numpy as np
from world import F, network

NEAR_M = 500.0
R = np.array([100, 200, 350, 500, 750, 1100, 1600, 2200, 3000.0])
A = np.radians(np.arange(-75, 76, 15.0))
DENSITY = 0.15 / 1e6          # outside sources for each square metre and band, a guess
FAULT = 0.04                  # share of sectors with a fault of their own, a guess


def at_site(band, i):
    """Share of the belief that the reason for sector i is at the site or within NEAR_M of it."""
    cos = np.cos(np.radians(band.lat[i]))
    r, a = [g.ravel() for g in np.meshgrid(R, A)]
    b = np.radians(band.az[i, 0]) + a
    lat, lon = band.lat[i] + r * np.cos(b) / F.DEG_M, band.lon[i] + r * np.sin(b) / (F.DEG_M * cos)
    x, y = np.searchsorted(band.lat, (band.lat[i] - 0.075, band.lat[i] + 0.075))
    idx = x + np.nonzero(np.abs(band.lon[x:y] - band.lon[i]) * cos < 0.075)[0]
    s, _ = band.score(lat, lon, idx)
    area = r * np.gradient(R)[np.searchsorted(R, r)] * np.radians(15)
    outside = np.exp(np.clip(s, -50, 50)) * area * DENSITY
    quiet = band.floor[i]
    fault = FAULT * np.exp(np.log(1 / F.ODD_DB) - F._log_fit(band.level[i] - quiet, 4.0, band.odd))
    return (fault + outside[r <= NEAR_M].sum()) / (fault + outside.sum())


def trial(seed, area):
    rng = np.random.default_rng([seed, len(area), 7])
    cells, P, src = network(rng, area, {"city": 6, "town": 8, "rural": 8}[area], faults=6)
    out = []
    for b in (0, 1):
        mine = [c for c in cells if c["b"] == b]
        band = F.Band(mine)
        by = {c["cell"]: c for c in mine}
        for i in np.nonzero(band.level >= F.LIMIT_DBM)[0]:
            c = by[band.sectors[i]["cells"][0]]
            true = c["cause"] in ("fault", "odd", "") or np.hypot(*(src["xy"][c["cause"]] - P[c["mast"]])) < NEAR_M
            out.append((at_site(band, i), true))
    return out


runs = int(sys.argv[1]) if len(sys.argv) > 1 else 30
for area in ("city", "town", "rural"):
    for part, seeds in (("limits set on", range(10)), ("tested on", range(100, 100 + runs))):
        p, t = np.array([r for s in seeds for r in trial(s, area)]).T
        t = t > 0
        line = "%-5s %s %d networks: %d interfered cells, %.0f%% truly at the site." % (area, part, len(seeds), len(p), 100 * t.mean())
        for lo, hi in ((0.8, None), (None, 0.2)):
            m = p >= lo if lo else p <= hi
            right = 0.0 if not m.any() else t[m].mean() if lo else 1 - t[m].mean()
            line += " %s: %.0f%% of cells, right %.0f%%." % ("Start at the site" if lo else "Hunt outside", 100 * m.mean(), 100 * right)
        print(line, flush=True)
