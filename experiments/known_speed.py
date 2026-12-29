"""How long the known-source check takes at the size of a real run (invented cells)."""
import time

import numpy as np
from world import F

rng = np.random.default_rng(1)
masts = 11500                 # x 3 sectors x 6 bands = 207,000 cells
la, lo = 14 + rng.random(masts) * 4, 120 + rng.random(masts) * 2
cells = [dict(cell="C%d-%d-%d" % (m, k, b), bcf="B%d" % m, lat=la[m], lon=lo[m], azimuths=[120.0 * k], band="L%d" % b,
              level=-101.0 if rng.random() < .05 else -114.0 + rng.normal()) for m in range(masts) for k in range(3) for b in range(6)]
places = 3000
t = time.time()
bands = [F.Band([c for c in cells if c["band"] == "L%d" % b]) for b in range(6)]
print("%d cells, prepare %.1f s" % (len(cells), time.time() - t))
t = time.time()
for p in rng.integers(0, masts, places):
    for band in bands:
        a, b = np.searchsorted(band.lat, (la[p] - .046, la[p] + .046))
        idx = a + np.nonzero(np.abs(band.lon[a:b] - lo[p]) < .046)[0]
        band.score(la[[p]], lo[[p]], idx)
print("%d known places on 6 bands: %.1f s" % (places, time.time() - t))
