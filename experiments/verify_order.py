"""Idea: say for each source in the register if it still seems to be on, so the team knows which ones to verify first.

Two weeks of an invented network. About half of the sources go off after the first week. Every source is in the
register, with coordinates off by about 50 m. A source is heard in a week when its place scores 2 or more there.
                                                        verify_order.py AREA [networks]
"""
import sys

import numpy as np
from active_match import CUT, match
from world import F, network, to_ll


def trial(seed, area):
    rng = np.random.default_rng([seed, len(area), 5])
    n = {"city": 6, "town": 8, "rural": 8}[area]
    off = rng.random(n) < .5
    on = np.full((n, 14), .85)
    on[off, 7:] = 0
    cells, P, src = network(rng, area, n, days=14, on=on)
    lat, lon = to_ll(src["xy"] + rng.normal(0, 35, (n, 2)))
    heard = np.zeros((2, n), bool)
    for w in (0, 1):
        for b in (0, 1):
            ids = np.nonzero(src["band"] == b)[0]
            band = F.Band([dict(c, level=float(np.median(c["daily"][7 * w:7 * w + 7]))) for c in cells if c["b"] == b])
            if len(ids):
                heard[w, ids[list(match(band, lat[ids], lon[ids]))]] = True
    return off, heard[0], heard[1]


if __name__ == "__main__":
    area = sys.argv[1]
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    off, a, b = (np.concatenate(v) for v in zip(*(trial(s, area) for s in range(200, 200 + runs))))
    say = {"heard this week": b, "heard last week, not this week": a & ~b, "never heard": ~a & ~b}
    print("%s, %d sources, %d went off" % (area, len(off), off.sum()))
    for k, v in say.items():
        print("  %-32s %4d, off: %d (%.0f%%)" % (k, v.sum(), (v & off).sum(), 100 * off[v].mean() if v.any() else 0))
