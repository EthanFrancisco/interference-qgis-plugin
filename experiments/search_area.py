"""Idea: fit the drive-test circle of a Locate spot to how sure the place is, instead of 1500 m every time.

Around each Strong or Fair spot, every place within 2.5 km is scored and turned into a share of belief. The circle
is the smallest one around the spot that holds 80% of it, times a factor. The factor is picked on seeds 0 to 19
so that 85% of the sources are inside, and tested on seeds 100 and up.      search_area.py [networks]
"""
import sys

import numpy as np
from world import F, KX, LAT0, LON0, network

G = np.arange(-2500, 2501, 125.0)
GX, GY = [v.ravel() for v in np.meshgrid(G, G)]
GR = np.hypot(GX, GY)
ORDER = np.argsort(GR)


def spots(seed, area):
    rng = np.random.default_rng([seed, len(area), 9])
    cells, P, src = network(rng, area, {"city": 6, "town": 8}[area])
    out = []
    for s in F.find_sources(cells):
        if s["rating"] == "Weak":
            continue
        b = int(s["bands"][0][1])
        band = F.Band([c for c in cells if c["b"] == b])
        near = np.nonzero(np.hypot(band.lat - s["lat"], band.lon - s["lon"]) * F.DEG_M < 8000)[0]
        score, _ = band.score(s["lat"] + GY / F.DEG_M, s["lon"] + GX / KX, near)
        p = np.exp(score - score.max())
        p = p * (GR <= 2500)
        r80 = GR[ORDER][np.searchsorted(np.cumsum(p[ORDER]) / p.sum(), 0.8)]
        at = np.array([(s["lon"] - LON0) * KX, (s["lat"] - LAT0) * F.DEG_M])
        miss = np.hypot(*(src["xy"][src["band"] == b] - at).T).min(initial=1e9)
        out.append((r80, miss, s["rating"] == "Strong"))
    return out


runs = int(sys.argv[1]) if len(sys.argv) > 1 else 60
sets = [np.array([r for a in ("city", "town") for s in seeds for r in spots(s, a)]) for seeds in (range(20), range(100, 100 + runs))]
train = sets[0]
factor = float(np.quantile(train[:, 1] / np.maximum(train[:, 0], 100), 0.85))
r = np.clip(factor * np.maximum(sets[1][:, 0], 100), 200, 1500)
miss, strong = sets[1][:, 1], sets[1][:, 2] > 0
print("factor %.2f from %d spots" % (factor, len(train)))
for name, m in (("all", miss >= 0), ("Strong", strong), ("Fair", ~strong)):
    for label, rad in (("1500 m", np.full(len(r), 1500.0)), ("one fixed 600 m", np.full(len(r), 600.0)), ("one fixed 800 m", np.full(len(r), 800.0)), ("fitted", r)):
        print("%-6s %3d spots, %-15s: source inside %3.0f%%, middle radius %4.0f m, area to drive %4.0f%% of today"
              % (name, m.sum(), label, 100 * (miss[m] <= rad[m]).mean(), np.median(rad[m]), 100 * (rad[m] ** 2).mean() / 1500 ** 2))
