"""Idea: use the day pattern of four weeks to find sources that the Source Finder misses.

Cells whose daily levels move together, also ones that are not bad enough to count as interfered, are taken as
one group. The strength differences inside the group and the cells that stay quiet then give a place, and how
sure that place is. Compared with the Source Finder on the same invented networks.
Limits were set on seeds 0 to 9 and are tested on seeds 100 and up.      four_weeks.py AREA [networks] [on]
"""
import sys

import numpy as np
from world import F, KX, LAT0, LON0, network

SPREAD_M = 1000.0             # a place is reported when it is this sure


def groups(cells, P):
    """[(cells that move together)], found from each interfered cell."""
    X = np.array([np.clip(c["daily"], -118, -90) for c in cells])
    Z = X - X.mean(1, keepdims=True)
    sd = Z.std(1)
    Z = Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-9)
    xy = np.array([P[c["mast"]] for c in cells])
    b = np.array([c["b"] for c in cells])
    level = np.array([c["level"] for c in cells])
    for i in np.nonzero(level >= F.LIMIT_DBM)[0]:
        near = (b == b[i]) & (np.hypot(*(xy - xy[i]).T) < 6000)
        g = np.nonzero(near & (Z @ Z[i] > 0.7) & (sd > 1.8))[0]
        if len({cells[j]["mast"] for j in g}) >= 2:
            yield i, g, np.nonzero(near & (sd < 1.6) & (level < -109))[0]


def place(cells, P, g, clean):
    """Middle of the likely places of one group and their spread in metres."""
    mid = np.mean([P[cells[j]["mast"]] for j in g], axis=0)
    s = np.arange(-5000, 5001, 200.0)
    gx, gy = [v.ravel() + m for v, m in zip(np.meshgrid(s, s), mid)]

    def path(idx):
        q = np.array([P[cells[j]["mast"]] for j in idx])
        az = np.array([cells[j]["azimuths"][0] for j in idx])
        dx, dy = gx[:, None] - q[:, 0], gy[:, None] - q[:, 1]
        off = np.abs((np.degrees(np.arctan2(dx, dy)) - az + 180) % 360 - 180)
        return -35 * np.log10(np.maximum(np.hypot(dx, dy), 80) / 1000) - np.minimum(12 * (off / 65) ** 2, 23)

    up = np.array([np.percentile(cells[j]["daily"], 70) for j in g])
    k = np.arange(-125, -79, 3.0)
    base, other = path(g), path(clean) if len(clean) else np.zeros((len(gx), 0))
    total = []
    for v in k:
        fit = np.log(0.92 * np.exp(-0.5 * ((up - base - v) / 8) ** 2) / 20 + 0.08 / 60).sum(1)
        # a quiet cell should not get more than its own noise from here
        miss = np.log(0.05 + 0.95 / (1 + np.exp((other + v + 113) / 4.5))).sum(1)
        total.append(fit + miss)
    t = np.array(total)
    p = np.exp(t - t.max()).sum(0)
    p /= p.sum()
    x, y = (p * gx).sum(), (p * gy).sum()
    return (x, y), float(np.sqrt((p * ((gx - x) ** 2 + (gy - y) ** 2)).sum()))


def trial(seed, area, on):
    rng = np.random.default_rng([seed, len(area), 28])
    n = {"city": 6, "town": 8, "rural": 8}[area]
    cells, P, src = network(rng, area, n, days=28, on=on)
    spots = []
    for i, g, clean in groups(cells, P):
        xy, spread = place(cells, P, g, clean)
        if spread < SPREAD_M:
            spots.append((spread, cells[i]["b"], xy))
    kept = []
    for s in sorted(spots, key=lambda s: s[0]):
        if all(s[1] != t[1] or np.hypot(s[2][0] - t[2][0], s[2][1] - t[2][1]) > 1500 for t in kept):
            kept.append(s)
    new = np.array([s[2] for s in kept]).reshape(-1, 2)
    newb = np.array([s[1] for s in kept])

    def finder(cs):
        f = [s for s in F.find_sources(cs) if s["rating"] != "Weak"]
        return np.array([((s["lon"] - LON0) * KX, (s["lat"] - LAT0) * F.DEG_M) for s in f]).reshape(-1, 2)

    week = finder([dict(c, level=float(np.median(c["daily"][-7:]))) for c in cells])
    month = finder(cells)
    matters = np.array([any(c["cause"] == q and c["level"] >= F.LIMIT_DBM for c in cells) for q in range(n)])

    def near(a, b):
        return np.array([len(b) > 0 and np.hypot(*(b - v).T).min() < 1500 for v in a], bool)
    hit = [near(src["xy"], v)[matters] for v in (week, month, new)]
    both = hit[0] | hit[2]
    good = [near(v, src["xy"]) for v in (week, month, new)]
    # a place is only right when the source there is on the same band
    good[2] = np.array([(np.hypot(*(src["xy"][src["band"] == b] - v).T) < 1500).any() for v, b in zip(new, newb)], bool)
    return hit + [both] + good


area = sys.argv[1]
runs = int(sys.argv[2]) if len(sys.argv) > 2 else 20
on = float(sys.argv[3]) if len(sys.argv) > 3 else 0.85
for part, seeds in (("limits set on", range(10)), ("tested on", range(100, 100 + runs))):
    r = [np.concatenate(v) for v in zip(*(trial(s, area, on) for s in seeds))]
    print("%-5s on %.0f%% of days, %s %d networks: %d sources that matter. Found within 1.5 km: finder with 1 week %.0f%%, finder with 4 weeks %.0f%%, "
          "day pattern %.0f%%, finder or day pattern %.0f%%. Places that are right: %d of %d, %d of %d, %d of %d"
          % ((area, on * 100, part, len(seeds), len(r[0])) + tuple(100 * v.mean() for v in r[:4])
             + tuple(x for v in r[4:] for x in (v.sum(), len(v)))), flush=True)
