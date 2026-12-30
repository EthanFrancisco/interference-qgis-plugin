"""The road file as it travels, about a fifth of the size it has in use. Needs NumPy, not QGIS.

A packed file is only the lines of the roads, in the order in which one can drive them without lifting the pen, so
a road mostly begins where the one before it ends. unpack() makes the tiles that roads.py reads, once on each
computer. The junctions, distances and tiles follow from the lines, so they are not in the packed file.
scripts/build_roads.py makes it with pack().
"""
import json
import os
import sqlite3
import zlib

import numpy as np

MAGIC = b"INTERFERENCE-ROADS-2\n"
CELL = 5000                      # size of a tile, in 0.00001 degree
MOVE = 255                       # the class of a road that is none: only a step to another piece of network
FIELDS = "steps", "large", "counts", "kinds", "nets", "back"


class NotPacked(Exception):
    pass


def damage():
    """The errors of a file that is damaged inside."""
    try:
        import lzma
        return (lzma.LZMAError,)
    except ImportError:
        return ()


def filters():
    import lzma
    return {"format": lzma.FORMAT_XZ, "filters": [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME,
                                                   "dict_size": 1 << 25, "lc": 4, "lp": 0, "pb": 0}]}


def pack(target, x, y, counts, kind, way, net, back, step, info):
    """x, y = whole numbers of step x 0.00001 degree, for all roads after each other. counts = points of each road.
    back = how many roads ago the one ended where this one begins, 0 for the one before it."""
    import lzma
    first = np.zeros(len(x), bool)
    first[np.concatenate(([0], np.cumsum(counts)[:-1]))] = True
    d = np.column_stack((np.diff(x, prepend=0), np.diff(y, prepend=0)))[~first]
    d = np.where(d < 0, -2 * d - 1, 2 * d)          # small numbers for small steps to both sides
    assert d.max() < 1 << 24 and counts.max() < 1 << 16
    parts = {"steps": (d & 255).astype("u1"), "large": (d >> 8).astype("<u2"), "counts": counts.astype("<u2"),
             "kinds": np.where(kind == MOVE, 255, kind * 4 + way).astype("u1"), "nets": net.astype("<u2"),
             "back": np.column_stack([(back >> s & 255) for s in (0, 8, 16)]).T.astype("u1")}
    blobs = [lzma.compress(parts[f].tobytes(), **filters()) for f in FIELDS]
    head = json.dumps(dict(info, step=step, sizes=[len(b) for b in blobs])).encode() + b"\n"
    with open(target, "wb") as f:
        f.write(MAGIC + head)
        for b in blobs:
            f.write(b)
    return dict(zip(FIELDS, map(len, blobs)))


def head(path):
    """What a packed file says about itself. NotPacked when it is something else, or not complete."""
    with open(path, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise NotPacked("other")
        try:
            info = json.loads(f.readline(100000).decode())
            whole = f.tell() + sum(info["sizes"])
        except (ValueError, KeyError, TypeError):
            raise NotPacked("cut")
    if os.path.getsize(path) != whole:
        raise NotPacked("cut")
    return info


def read(path):
    """The roads of a packed file: x, y in 0.00001 degree, the first point of each road, class, ways, network."""
    import lzma
    info = head(path)
    with open(path, "rb") as f:
        f.seek(len(MAGIC))
        f.readline()
        raw = {}
        for name, size in zip(FIELDS, info["sizes"]):
            raw[name] = lzma.decompress(f.read(size))
    d = np.frombuffer(raw.pop("steps"), "u1").astype(np.int32)
    d += np.frombuffer(raw.pop("large"), "<u2").astype(np.int32) << 8
    d = np.where(d & 1, -(d + 1) // 2, d // 2).reshape(-1, 2)
    counts = np.frombuffer(raw.pop("counts"), "<u2").astype(np.int64)
    kinds, net = np.frombuffer(raw.pop("kinds"), "u1"), np.frombuffer(raw.pop("nets"), "<u2")
    back = np.frombuffer(raw.pop("back"), "u1").reshape(3, -1).astype(np.int64)
    back = back[0] + (back[1] << 8) + (back[2] << 16)
    n = len(counts)
    start = np.concatenate(([0], np.cumsum(counts)))
    inner = np.ones(start[-1], bool)
    inner[start[:-1]] = False
    out = []
    for k in range(2):
        run = np.zeros(start[-1], np.int64)
        run[inner] = d[:, k]
        run = np.cumsum(run)
        # where a road ends = where its parent ends + its own way. Each round doubles how far back it looks
        at, own = np.arange(n) - 1 - back, run[start[1:] - 1] - run[start[:-1]]
        end = own.copy()
        while (at >= 0).any():
            has = np.nonzero(at >= 0)[0]
            end[has] += end[at[has]]
            at[has] = at[at[has]]
        run += np.repeat(end - own - run[start[:-1]], counts)
        out.append((run * info["step"]).astype(np.int32))
    real = kinds != MOVE
    keep = np.repeat(real, counts)
    counts = counts[real]
    return (info, out[0][keep], out[1][keep], np.concatenate(([0], np.cumsum(counts))), kinds[real] >> 2,
            kinds[real] & 3, net[real])


def unpack(source, target, stopped=lambda: False):
    """Write the file with tiles. False when it was stopped."""
    return write_tiles(target, *read(source), stopped=stopped)


def write_tiles(target, info, x, y, start, kind, way, net, stopped=lambda: False):
    n = len(kind)
    first, last = start[:-1], start[1:] - 1
    cos = np.cos(np.radians(y / 1e5))
    step = np.hypot(np.diff(x) * cos[1:], np.diff(y)) * 1.11195
    along = np.concatenate(([0.0], np.cumsum(step)))
    metres = along[last] - along[first]
    del step, along, cos
    # a junction is a place where roads begin or end. They are numbered in the order of their tiles
    ends = np.concatenate((first, last))
    tile = (y[ends] // CELL).astype(np.int64) * 10000 + x[ends] // CELL
    code = (tile << 26) + ((x[ends] % CELL).astype(np.int64) << 13) + y[ends] % CELL
    places, number = np.unique(code, return_inverse=True)
    a, b = number[:n].astype("<i4"), number[n:].astype("<i4")
    px, py = np.zeros(len(places), "<i4"), np.zeros(len(places), "<i4")
    px[number], py[number] = x[ends], y[ends]
    of_place = places >> 26
    order = np.argsort(tile[:n], kind="stable")
    own, other = tile[:n][order], tile[n:][order]
    del ends, code, number, tile
    crossing = np.nonzero(own != other)[0]
    crossing = crossing[np.argsort(other[crossing], kind="stable")]
    tiles = np.unique(of_place)
    n0, n1 = np.searchsorted(of_place, tiles), np.searchsorted(of_place, tiles, "right")
    r0, r1 = np.searchsorted(own, tiles), np.searchsorted(own, tiles, "right")
    c0, c1 = np.searchsorted(other[crossing], tiles), np.searchsorted(other[crossing], tiles, "right")
    if os.path.exists(target):
        os.remove(target)
    db = sqlite3.connect(target)
    try:
        db.execute("PRAGMA journal_mode=OFF")         # it is a new file: when this fails it is thrown away
        db.execute("PRAGMA synchronous=OFF")
        db.execute("CREATE TABLE info (name TEXT PRIMARY KEY, value TEXT)")
        db.executemany("INSERT INTO info VALUES (?,?)", [
            ("version", "1"), ("cell", str(CELL)), ("release", info.get("release", "")), ("source", info.get("source", ""))])
        db.execute("CREATE TABLE tile (id INTEGER PRIMARY KEY, node INTEGER, nodes INTEGER, road INTEGER, roads INTEGER, "
                   "more INTEGER, links BLOB, lines BLOB)")
        for i, t in enumerate(tiles.tolist()):
            if i % 50 == 0 and stopped():
                return False
            more = crossing[c0[i]:c1[i]]
            rows = np.concatenate((order[r0[i]:r1[i]], order[more]))      # its own roads, then those that come in
            links = [px[n0[i]:n1[i]], py[n0[i]:n1[i]], more.astype("<i4"), a[rows], b[rows],
                     np.rint(metres[rows] * 10).astype("<u4"), net[rows].astype("<u2"), kind[rows].astype("u1"),
                     way[rows].astype("u1")]
            mine, lines = order[r0[i]:r1[i]], b""
            if len(mine):
                size = start[mine + 1] - start[mine]
                point = np.repeat(start[mine] - np.concatenate(([0], np.cumsum(size)[:-1])), size) + np.arange(size.sum())
                inner = np.ones(len(point), bool)
                inner[np.concatenate(([0], np.cumsum(size)[:-1]))] = False
                lines = [size.astype("<u4"), x[start[mine]].astype("<i4"), y[start[mine]].astype("<i4")]
                for v in (x, y):
                    lines.append((v[point] - v[point - 1])[inner].astype("<i2"))
                lines = zlib.compress(b"".join(q.tobytes() for q in lines), 5)
            db.execute("INSERT INTO tile VALUES (?,?,?,?,?,?,?,?)", (
                t, int(n0[i]), int(n1[i] - n0[i]), int(r0[i]), int(r1[i] - r0[i]), len(more),
                zlib.compress(b"".join(q.tobytes() for q in links), 5), lines))
        db.commit()
        return True
    finally:
        db.close()
