"""Idea: check the places where a source was found before, instead of searching the whole map.

Half of the active sources are in the register of known sources, half are new to the team. The register also
holds ten times as many places that are quiet now. Register coordinates are off by about 50 m.
The score limit is set on seeds 0 to 9 and tested on seeds 100 and up.      known_sources.py [networks]
"""
import sys

import numpy as np
from world import F, network, to_ll


def check(cells, lat, lon, area_band):
    """Score every known place on its band, best first; what one explains no longer counts for the next."""
    out = np.full(len(lat), -99.0)
    for b in np.unique(area_band):
        band = F.Band([c for c in cells if c["b"] == b])
        todo = list(np.nonzero(area_band == b)[0])
        idx = np.arange(len(band.level))
        while todo:
            s, k = band.score(lat[todo], lon[todo], idx)
            i = int(s.argmax())
            q = todo.pop(i)
            out[q] = s[i]
            if s[i] < 1:
                out[todo] = np.delete(s, i)
                break
            base, dist = band.geometry(lat[[q]], lon[[q]], idx)
            near = dist[0] < F.REACH_M
            band.explain(idx[near], F._add_db(band.floor[idx], base[0] + k[i])[near])
    return out


def trial(seed, area):
    rng = np.random.default_rng([seed, len(area)])
    n = {"city": 6, "town": 8, "rural": 8}[area]
    cells, P, src = network(rng, area, n)
    known = n // 2
    ext = np.abs(P).max() * .7
    quiet = rng.uniform(-ext, ext, (known * 10, 2))
    xy = np.r_[src["xy"][:known], quiet] + rng.normal(0, 50 / 1.41, (known * 11, 2))
    bands = np.r_[src["band"][:known], rng.integers(0, 2, known * 10)]
    lat, lon = to_ll(xy)
    score = check(cells, lat, lon, bands)
    # does the source matter: it is what lifts at least one interfered cell most
    matters = np.array([any(c["cause"] == q and c["level"] >= F.LIMIT_DBM for c in cells) for q in range(known)])
    found = [s for s in F.find_sources(cells) if s["rating"] != "Weak"]
    gx = np.array([[(s["lon"] - 120.5) * (F.DEG_M * np.cos(np.radians(16))), (s["lat"] - 16) * F.DEG_M] for s in found]).reshape(-1, 2)
    grid = np.array([len(gx) > 0 and np.hypot(*(gx - src["xy"][q]).T).min() < 1500 for q in range(known)])
    # a quiet place close to a source that is active is not a wasted visit
    close = np.array([np.hypot(*(src["xy"][src["band"] == bands[known + i]] - quiet[i]).T).min(initial=1e9) < 700 for i in range(len(quiet))])
    return score[:known], score[known:], matters, grid, close


runs = int(sys.argv[1]) if len(sys.argv) > 1 else 40
for area in ("city", "town", "rural"):
    for part, seeds in (("limit set on", range(10)), ("tested on", range(100, 100 + runs))):
        a, q, m, g, c = [np.concatenate(v) for v in zip(*(trial(s, area) for s in seeds))]
        for cut in (2.0, 4.0, 6.0) if part[0] == "l" else (4.0,):
            hit, bad = (a >= cut), (q >= cut)
            print("%-5s %s %d networks, limit %g: active and causing interference %d, flagged %.0f%% (map search finds %.0f%%); "
                  "quiet places %d, flagged %.1f%%; of all flagged %.0f%% right, %.0f%% right or within 700 m"
                  % (area, part, len(seeds), cut, m.sum(), 100 * hit[m].mean(), 100 * g[m].mean(), len(q), 100 * bad.mean(),
                     100 * hit.sum() / max(1, hit.sum() + bad.sum()), 100 * (hit.sum() + (bad & c).sum()) / max(1, hit.sum() + bad.sum())), flush=True)
