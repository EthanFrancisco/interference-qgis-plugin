"""Which circles should Plan my week suggest: around the worst sites, or those that hold the most interfered cells?

Runs the planner of the plugin on made-up weeks. Usage: python3 experiments/most_cells.py [networks]
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "interference_toolkit", "tools", "week_plan"))
from planner import Ground, km  # noqa: E402
from world_weeks import World  # noqa: E402

CIRCLES = 25


def worst_sites(sites, radius):
    """Versions up to 1.11: the 60 worst sites, each scored by its own cells only."""
    out = []
    for s in sorted(sites, key=lambda s: -s["score"])[:60]:
        if len(out) < CIRCLES and all(km(s["at"], o["at"]) >= radius / 1000 for o in out):
            out.append(s)
    return out


def main(networks):
    for area in ("city", "town"):
        for radius in (1500, 500):
            found = []
            for seed in range(networks):
                w = World(seed + 900, area, weeks=1)
                cells = w.site_bad(0)
                sites = [{"at": (w.P[n][1] / 111320, w.P[n][0] / 111320), "score": int(cells[n]), "radius": radius, "n": n}
                         for n in np.nonzero(cells)[0]]
                active = w.matter(0)
                row = []
                for chosen in (worst_sites(sites, radius), Ground(sites).shortlist((), CIRCLES)):
                    at = w.P[[c["n"] for c in chosen]]
                    near = np.hypot(w.xy[active][:, None, 0] - at[None, :, 0], w.xy[active][:, None, 1] - at[None, :, 1]) <= radius
                    row += [near.any(1).sum(), 100 * (1 - near.any(0).mean())]
                found.append(row)
            f = np.array(found, float)
            gain = f[:, 2] - f[:, 0]
            print("%s, %d m: sources inside %d circles %.1f before, %+.1f (+/- %.1f) now, better in %d and worse in %d of %d. "
                  "Circles without a source %.0f%% before, %.0f%% now" % (
                      area, radius, CIRCLES, f[:, 0].mean(), gain.mean(), 1.96 * gain.std(ddof=1) / networks ** .5,
                      (gain > 0).sum(), (gain < 0).sum(), networks, f[:, 1].mean(), f[:, 3].mean()))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
