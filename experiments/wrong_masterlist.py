"""How much a wrong masterlist hurts the Source Finder: some masts have their azimuths swapped (120 degrees off)."""
import numpy as np
from world import F, KX, LAT0, LON0, network

for share in (0, 0.1, 0.3):
    hit, spots = [], []
    for seed in range(25):
        rng = np.random.default_rng([seed, 5])
        cells, P, src = network(rng, "city", 6)
        bad = np.random.default_rng([seed, 6]).random(len(P)) < share
        f = [s for s in F.find_sources([dict(c, azimuths=[(c["azimuths"][0] + 120 * bad[c["mast"]]) % 360]) for c in cells]) if s["rating"] != "Weak"]
        at = np.array([((s["lon"] - LON0) * KX, (s["lat"] - LAT0) * F.DEG_M) for s in f]).reshape(-1, 2)
        for q in range(6):
            if any(c["cause"] == q and c["level"] >= F.LIMIT_DBM for c in cells):
                hit.append(len(at) > 0 and np.hypot(*(at - src["xy"][q]).T).min() < 1500)
        spots += [np.hypot(*(src["xy"] - v).T).min() < 1500 for v in at]
    print("%.0f%% of masts with swapped azimuths: finds %.0f%% of %d sources, %d of %d spots right" % (share * 100, 100 * np.mean(hit), len(hit), sum(spots), len(spots)), flush=True)
