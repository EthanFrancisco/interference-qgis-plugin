"""Idea: match interfered cells to the sources that are known to be active, then search only for what is left.

Half of the sources are in the register, half are not found yet. One in five register entries is out of date:
nothing transmits there any more. Register coordinates are off by about 50 m.
Limits: a register entry counts from a score of 2, picked on seeds 0 to 9. Tested on seeds 100 and up.
                                                        active_sources.py AREA [networks]
"""
import sys

import numpy as np
from world import F, KX, LAT0, LON0, network, to_ll

CUT = 2.0


def match(band, lat, lon):
    """Takes the known places out of the band, best first. Returns {place: (sectors it explains)}."""
    idx, todo, out = np.arange(len(band.level)), list(range(len(lat))), {}
    while todo:
        s, k = band.score(lat[todo], lon[todo], idx)
        i = int(s.argmax())
        if s[i] < CUT:
            break
        q = todo.pop(i)
        base, dist = band.geometry(lat[[q]], lon[[q]], idx)
        want = F._add_db(band.floor[idx], base[0] + k[i])
        out[q] = [j for j in idx if band.level[j] >= F.LIMIT_DBM and want[j] - band.floor[j] >= 4
                  and want[j] >= F.LIMIT_DBM - 8 and dist[0][j] < F.REACH_M]
        near = dist[0] < F.REACH_M
        band.explain(idx[near], want[near])
    return out


def trial(seed, area):
    rng = np.random.default_rng([seed, len(area), 3])
    n = {"city": 6, "town": 8, "rural": 8}[area]
    cells, P, src = network(rng, area, n)
    known, ext = n // 2, np.abs(P).max() * .7
    xy = np.r_[src["xy"][:known], rng.uniform(-ext, ext, (1, 2))] + rng.normal(0, 35, (known + 1, 2))
    lat, lon = to_ll(xy)
    where = np.r_[src["band"][:known], rng.integers(0, 2)]
    cause = {c["cell"]: c["cause"] for c in cells}
    right = given = 0
    plain, rest, matched = [], [], set()
    for b in (0, 1):
        mine = [c for c in cells if c["b"] == b]
        tick = (F.STEP_M / F.DEG_M, F.STEP_M / KX, lambda x: None, 150)
        plain += [(b, s) for s in F._search(F.Band(mine), "x", *tick)]
        band, ids = F.Band(mine), np.nonzero(where == b)[0]
        for q, js in match(band, lat[ids], lon[ids]).items():
            matched.add(int(ids[q]))
            for j in js:
                for c in band.sectors[j]["cells"]:
                    given += 1
                    right += cause[c] == ids[q]
        rest += [(b, s) for s in F._search(band, "x", *tick)]
    matters = [q for q in range(n) if any(v == q for c, v in cause.items() for d in [next(x for x in cells if x["cell"] == c)] if d["level"] >= F.LIMIT_DBM)]

    def spots(found):
        return [(b, ((s["lon"] - LON0) * KX, (s["lat"] - LAT0) * F.DEG_M)) for b, s in found
                if len(s["cells"]) >= 2 and F.rating(s["score"], len(s["sites"])) != "Weak"]

    def near(v, b, which):
        return any(src["band"][q] == b and np.hypot(*(src["xy"][q] - v)) < 1500 for q in which)
    out = []
    new, old = [q for q in matters if q >= known], range(known)
    for f in (spots(plain), spots(rest)):
        out += [sum(any(b == src["band"][q] and np.hypot(*(src["xy"][q] - v)) < 1500 for b, v in f) for q in new),
                len(f), sum(near(v, b, range(known, n)) for b, v in f),
                sum(near(v, b, old) and not near(v, b, range(known, n)) for b, v in f)]
    known_bad = sum(c["cause"] in old for c in cells if c["level"] >= F.LIMIT_DBM and isinstance(c["cause"], int))
    return out + [len(new), given, right, known_bad, len([q for q in matters if q < known]),
                  sum(q in matched for q in matters if q < known), int(known in matched)]


area = sys.argv[1]
runs = int(sys.argv[2]) if len(sys.argv) > 2 else 30
r = np.array([trial(s, area) for s in range(100, 100 + runs)]).sum(0)
print("%s, %d networks\n  register: %d of %d active sources that matter matched, %d of %d out-of-date entries matched by mistake\n"
      "  cells: %d matched to a register source, %d of them truly from it; %d interfered cells are truly from register sources\n"
      "  new sources (not in the register), %d that matter: Locate today finds %d, after taking out the known ones %d\n"
      "  Strong and Fair spots today: %d, %d on new sources, %d only on known ones. After: %d, %d on new, %d only on known"
      % (area, runs, r[13], r[12], r[14], runs, r[9], r[10], r[11], r[8], r[0], r[4], r[1], r[2], r[3], r[5], r[6], r[7]))
