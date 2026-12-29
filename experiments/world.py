"""An invented radio network for trying ideas. All sites, sources and faults here are made up.

Its loss, antenna and shadowing differ on purpose from what the Source Finder assumes. NumPy only.
"""
import importlib.util
import os

import numpy as np

_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "interference_toolkit", "tools", "source_finder", "core.py")
_s = importlib.util.spec_from_file_location("finder", _p)
F = importlib.util.module_from_spec(_s)
_s.loader.exec_module(F)

LAT0, LON0 = 16.0, 120.5
KX = F.DEG_M * np.cos(np.radians(LAT0))
SPACE = {"city": 700, "town": 1500, "rural": 3000}


def to_ll(xy):
    xy = np.atleast_2d(xy)
    return LAT0 + xy[:, 1] / F.DEG_M, LON0 + xy[:, 0] / KX


def network(rng, area, sources, days=7, faults=0, odd=0.03, on=0.85, n=None):
    """Returns (cells, masts, src). faults = masts with a fault of their own in one sector, both bands.
    src = dict(xy, band, power). Each cell also has mast, sector, daily levels and the cause that lifts it most."""
    space = SPACE[area]
    n = n or (13 if space < 1000 else 11)
    g = (np.arange(n) - (n - 1) / 2) * space
    x, y = np.meshgrid(g, g)
    P = np.c_[x.ravel(), y.ravel()] + rng.normal(0, space * .22, (n * n, 2))
    a0 = rng.uniform(0, 120, len(P))
    ext = g[-1] * .75
    src = {"xy": rng.uniform(-ext, ext, (sources, 2)), "band": rng.integers(0, 2, sources), "power": rng.uniform(0, 20, sources)}
    active = rng.random((sources, days)) < on
    shadow = rng.normal(0, 7, (sources, len(P)))
    broken = {(int(m), int(rng.integers(3))): rng.uniform(-104, -92) for m in rng.choice(len(P), faults, replace=False)} if faults else {}
    lat, lon = to_ll(P)
    cells = []
    for s, (px, py) in enumerate(P):
        for k in range(3):
            az = (a0[s] + 120 * k) % 360
            for b in (0, 1):
                quiet = rng.normal(-114.5, 2.2)
                lin = 10 ** ((quiet + rng.normal(0, 1.2, days)) / 10)
                cause, best = "", 0.0
                for q in range(sources):
                    if src["band"][q] != b:
                        continue
                    dx, dy = src["xy"][q] - (px, py)
                    r = max(np.hypot(dx, dy), 40)
                    off = abs((np.degrees(np.arctan2(dx, dy)) - az + 180) % 360 - 180)
                    lv = src["power"][q] - 13 - 37 * np.log10(r) - min(12 * (off / 70) ** 2, 21) + shadow[q, s] + rng.normal(0, 2.5)
                    add = 10 ** ((lv + rng.normal(0, 3, days)) / 10) * active[q]
                    lin = lin + add
                    if add.mean() > best:
                        cause, best = q, add.mean()
                day = 10 * np.log10(lin)
                if (s, k) in broken:
                    day = np.maximum(day, broken[(s, k)] + rng.normal(0, 3) + rng.normal(0, 2, days))
                    cause = "fault"
                elif rng.random() < odd:
                    day = np.maximum(day, rng.uniform(-104, -92) + rng.normal(0, 2, days))
                    cause = "odd"
                cells.append(dict(cell="C%d-%d-%d" % (s, k, b), bcf="B%d" % s, lat=lat[s], lon=lon[s], azimuths=[az], band="L%d" % b,
                                  level=float(np.median(day)), mast=s, sector=k, b=b, daily=day, cause=cause))
    return cells, P, src
