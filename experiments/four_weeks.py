"""The day pattern search of the plugin (patterns.py) next to the search by level, on the same invented networks.

Cells whose daily levels move together, also ones that are not bad enough to count as interfered, are taken as one
group. The strength differences inside the group and the cells that stay quiet then give a place.
SCENARIO: plain, rhythm (all cells get busier on some days of the week), event (one band is raised over the whole area
on 3 of 10 days), none (one source, all other interfered cells have a cause of their own).
Limits were set on seeds 100 to 319.
                                  four_weeks.py AREA [networks] [share of days on] [days] [SCENARIO] [first seed]
"""
import importlib
import os
import sys
import time
import types

import numpy as np
from world import F, KX, LAT0, LON0, network

_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "interference_toolkit")
for _name, _path in (("kit", _root), ("kit.tools", _root + "/tools"), ("kit.tools.source_finder", _root + "/tools/source_finder")):
    sys.modules[_name] = types.ModuleType(_name)      # the packages themselves need QGIS
    sys.modules[_name].__path__ = [_path]
D = importlib.import_module("kit.tools.source_finder.patterns")


def world(seed, area, on, days, scenario):
    rng = np.random.default_rng([seed, len(area), 28])
    n = 1 if scenario == "none" else {"city": 6, "town": 8, "rural": 8}[area]
    cells, P, src = network(rng, area, n, days=days, on=on)
    if scenario in ("rhythm", "event"):
        week = np.tile([1, 1.1, 1, .9, 1.2, .2, 0], 5)[:days]
        for c in cells:
            c["daily"] = c["daily"] + rng.uniform(0, 4) * week + rng.normal(0, .5, days)
    if scenario == "event":
        when = rng.random(days) < .3
        for c in cells:
            if c["b"] == 1:
                raised = 10 ** ((-100 + rng.normal(0, 4) + rng.normal(0, 3, days)) / 10)
                c["daily"] = np.where(when, 10 * np.log10(10 ** (c["daily"] / 10) + raised), c["daily"])
    for c in cells:
        c["level"] = float(np.median(c["daily"][-7:]))
    return cells, src


def metres(s):
    return np.array([(s["lon"] - LON0) * KX, (s["lat"] - LAT0) * F.DEG_M])


if __name__ == "__main__":
    area, runs, on, days, scenario, first = (sys.argv[1:] + ["", "20", ".85", "28", "plain", "1000"][len(sys.argv) - 1:])[:6]
    total, level, pattern, both, right, places, took = 0, 0, 0, 0, 0, 0, 0.0
    for seed in range(int(first), int(first) + int(runs)):
        cells, src = world(seed, area, float(on), int(days), scenario)
        t = time.time()
        spots = D.find(cells, np.array([c["daily"] for c in cells], "f4"))
        took += time.time() - t
        for s in spots:
            band = src["band"] == int(s["bands"][0][1:])
            places += 1
            right += bool((np.hypot(*(src["xy"][band] - metres(s)).T) < 1500).any())
        a, b = [metres(s) for s in F.find_sources(cells) if s["rating"] != "Weak"], [metres(s) for s in spots]
        for q, xy in enumerate(src["xy"]):
            if any(c["cause"] == q and c["level"] >= F.LIMIT_DBM for c in cells):
                x, y = (any(np.hypot(*(xy - v)) < 1500 for v in part) for part in (a, b))
                total, level, pattern, both = total + 1, level + x, pattern + y, both + (x or y)
    print("%-5s on %.0f%% of days, %s days, %-6s: %3d sources that matter, found by level %.0f%%, by day pattern %.0f%%, by either %.0f%%. "
          "Places of the day pattern that are right: %d of %d. %.2f s a network"
          % (area, float(on) * 100, days, scenario, total, 100 * level / max(1, total), 100 * pattern / max(1, total),
             100 * both / max(1, total), right, places, took / int(runs)))
