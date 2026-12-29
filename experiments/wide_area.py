"""Idea: notice when a whole area goes bad on one band on the same days, before anyone drives there.

Far-away base stations (ducting) or a timing fault can lift one TDD band across a whole area. There is no local
source to find then. Invented: on some days every cell of one band is lifted by 6 to 20 dB, uneven over the area.
Shows what the Source Finder makes of it, and a simple check: on one band at least 40% of the masts are bad on a
day, on the other band less than half as many.
The 40% was chosen beforehand, not tuned.      wide_area.py [networks]
"""
import sys

import numpy as np
from world import F, network

runs = int(sys.argv[1]) if len(sys.argv) > 1 else 15
for area, n in (("city", 6), ("town", 8)):
    for name, days in (("no wide event", 0), ("wide event on 2 days", 2), ("wide event on 5 days", 5)):
        spots = warned = told = bad = 0
        for seed in range(runs):
            rng = np.random.default_rng([seed, days, n])
            cells, P, src = network(rng, area, n)
            when = rng.permutation(7)[:days]
            lift = rng.uniform(6, 20)
            a = rng.uniform(0, 6.3, 3)
            size = np.abs(P).max()
            wave = 4 * np.sin(P[:, 0] / size * 3 + a[0]) + 4 * np.cos(P[:, 1] / size * 3 + a[1])
            for c in cells:
                if c["b"] == 1 and days:
                    d = c["daily"].copy()
                    d[when] = 10 * np.log10(10 ** (d[when] / 10) + 10 ** ((-114 + lift + wave[c["mast"]] + rng.normal(0, 3, days)) / 10))
                    c["daily"], c["level"] = d, float(np.median(d))
            mast_bad = np.zeros((2, len(P), 7), bool)
            for c in cells:
                mast_bad[c["b"], c["mast"]] |= c["daily"] > -105
            share = mast_bad.mean(1)
            warned += bool(((share[1] >= .4) & (share[0] < share[1] / 2)).any() or ((share[0] >= .4) & (share[1] < share[0] / 2)).any())
            bad += sum(c["level"] >= F.LIMIT_DBM and c["b"] == 1 for c in cells)
            areas = []
            for s in F.find_sources(cells, raised=areas):
                if s["rating"] != "Weak" and "L1" in s["bands"]:
                    x, y = (s["lon"] - 120.5) * F.DEG_M * np.cos(np.radians(16)), (s["lat"] - 16) * F.DEG_M
                    spots += np.hypot(*(src["xy"][src["band"] == 1] - (x, y)).T).min(initial=1e9) > 1500
            told += bool(areas)
        print("%-4s %-21s: %d networks, %.0f interfered cells each on that band, %d false Strong or Fair spots in all, warning by day in %d, Locate warns in %d"
              % (area, name, runs, bad / runs, spots, warned, told), flush=True)
