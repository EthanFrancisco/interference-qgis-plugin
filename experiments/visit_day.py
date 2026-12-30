"""Which day to visit: how often is the source on when the team arrives?

A source can follow the days of the week (a shop that closes, a machine that runs on some days) or not. The daily levels
of the saved weeks say on which weekdays the interfered cells of a site were over -105 dBm. This compares a visit on any
day from Monday to Friday with a visit on the day that was bad most often. All invented.
                                  visit_day.py [networks]
"""
import sys

import numpy as np
from world import network

LIMIT = -105
KINDS = {"always on": lambda r: np.ones(7),
         "some days, no pattern (85%)": lambda r: np.full(7, .85),
         "some days, no pattern (65%)": lambda r: np.full(7, .65),
         "closed on Sunday": lambda r: np.array([1, 1, 1, 1, 1, 1, 0]) * .97,
         "one or two weekdays off": lambda r: off(r, int(r.integers(1, 3))),
         "on for four days a week": lambda r: off(r, 3)}


def off(rng, n):
    p = np.full(7, .97)
    p[rng.choice(7, n, replace=False)] = .03
    return p


def score(levels):
    """Chance per weekday that a site is bad: share of its bad cells over the limit. One day more on each side of 50%."""
    bad = levels.reshape(len(levels), -1, 7) > LIMIT
    per_day = np.nanmean(bad, axis=0)                       # weeks x 7
    return (per_day.sum(0) + .5) / (per_day.shape[0] + 1)


if __name__ == "__main__":
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    print("%-30s %10s %s" % ("", "any day", "  ".join("%d week%s" % (w, "s"[:w > 1]) for w in (1, 2, 4))))
    for name, kind in KINDS.items():
        any_day, best = [], {1: [], 2: [], 4: []}
        for seed in range(runs):
            rng = np.random.default_rng([seed, 77])
            cells, P, src = network(rng, "city", 5, days=35, on=1.0, odd=0, n=9)
            days = [np.tile(kind(rng), 5) for _ in range(5)]
            on = np.array([rng.random(35) < d for d in days])
            sites = {}
            for c in cells:
                if c["cause"] == "":
                    continue
                q = c["cause"]
                quiet = rng.normal(-114.5, 2, 35)
                c["daily"] = np.where(on[q], c["daily"], quiet)
                if (c["daily"][21:28] > LIMIT).sum() >= 4:          # the newest file, the visit is in the week after it
                    sites.setdefault((c["mast"], q), []).append(c["daily"])
            for (_m, q), rows in sites.items():
                rows = np.array(rows)
                truth = on[q][28:33]
                any_day.append(truth.mean())
                for w in best:
                    s = score(rows[:, 28 - 7 * w:28])[:5]
                    best[w].append(truth[s == s.max()].mean())
        print("%-30s %9.0f%% %s   %d sites" % (name, 100 * np.mean(any_day),
              "  ".join("%5.0f%%" % (100 * np.mean(best[w])) for w in best), len(any_day)))
