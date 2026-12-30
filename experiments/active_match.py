"""Match interfered cells to known places. Used by active_sources.py and verify_order.py."""
import numpy as np
from world import F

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
