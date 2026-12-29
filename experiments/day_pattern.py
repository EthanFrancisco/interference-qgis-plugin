"""Idea: cells that go bad and recover on the same days probably share a source.

Looks at pairs of interfered cells on one band, on different masts less than 3 km apart. The score is how alike
their daily levels move. 50% = no better than a coin, 100% = always tells a shared source from two separate causes.
Sources are on for a share of the days, all invented.      day_pattern.py [networks]
"""
import sys

import numpy as np
from world import F, network

runs = int(sys.argv[1]) if len(sys.argv) > 1 else 12
for area in ("city", "town"):
    for on in (0.95, 0.85, 0.6):
        for days in (7, 28):
            same, other = [], []
            for seed in range(runs):
                rng = np.random.default_rng([seed, days, int(on * 100), len(area)])
                cells, P, src = network(rng, area, 12, days=days, on=on)
                bad = [c for c in cells if (c["daily"] > -105).mean() >= 4 / 7]
                z = np.array([np.clip(c["daily"], -112, -95) for c in bad])
                z = z - z.mean(1, keepdims=True)
                z /= np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-9)
                for i, a in enumerate(bad):
                    for j in range(i):
                        b = bad[j]
                        if a["b"] == b["b"] and a["mast"] != b["mast"] and np.hypot(*(P[a["mast"]] - P[b["mast"]])) < 3000:
                            shared = a["cause"] == b["cause"] and a["cause"] != "odd"
                            (same if shared else other).append(float(z[i] @ z[j]))
            s, o = np.array(same), np.sort(other)
            auc = (np.searchsorted(o, s, "left") + np.searchsorted(o, s, "right")).mean() / 2 / len(o) if len(s) and len(o) else np.nan
            print("%-5s source on %.0f%% of days, %2d days: %.0f%%  (%d shared pairs, %d other)" % (area, on * 100, days, auc * 100, len(s), len(o)), flush=True)
