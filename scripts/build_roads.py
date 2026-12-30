"""Makes the road file of the plugin (philippines.roads) from open map data.

    pip install pyarrow numpy scipy shapely
    python3 scripts/build_roads.py RELEASE OUTPUT        for example 2026-12-16.0 philippines.roads

The roads are OpenStreetMap, as published by the Overture Maps Foundation. RELEASE is one of the
folders in https://overturemaps-us-west-2.s3.amazonaws.com/?prefix=release/&delimiter=/ (they keep the
last two). It downloads about 700 MB and takes a few minutes. The layout of the file is read by
interference_toolkit/tools/site_circles/roads.py, so change VERSION in both when it changes.
"""
import hashlib
import os
import sqlite3
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.fs as pafs
import pyarrow.parquet as pq
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

VERSION = 1
CELL = 0.05                     # degrees, the size of one tile
GRID = 1e5                      # coordinates are whole numbers of 0.00001 degree, about a metre
SMOOTH = 0.00004                # leave out bends smaller than this, in degrees
WEST, EAST, SOUTH, NORTH = 116.5, 127.0, 4.4, 21.3
LEAST_KM = 10                   # a piece of road network that is not joined to the rest must be this long
# the order is the order of size: classes up to roads.py LOCAL are used only near the start and the end
CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "unknown",
           "residential", "living_street", "service", "track"]
BUCKET = "overturemaps-us-west-2/release/%s/theme=transportation/type=segment"


def store():
    ca = os.environ.get("AWS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE") or ""
    return pafs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                             tls_ca_file_path=ca or None)


def parts_with_data(path):
    meta, hits = pq.ParquetFile(store().open_input_file(path)).metadata, []
    for i in range(meta.num_row_groups):
        group, box = meta.row_group(i), {}
        for k in range(group.num_columns):
            col = group.column(k)
            if col.path_in_schema.startswith("bbox."):
                box[col.path_in_schema[5:]] = (col.statistics.min, col.statistics.max)
        if box["xmin"][0] <= EAST and box["xmax"][1] >= WEST and box["ymin"][0] <= NORTH and box["ymax"][1] >= SOUTH:
            hits.append(i)
    return [(path, hits[i:i + 6]) for i in range(0, len(hits), 6)]


def download(job):
    path, groups = job
    file, out = pq.ParquetFile(store().open_input_file(path)), []
    for g in groups:
        t = file.read_row_group(g, columns=["id", "class", "connectors", "access_restrictions", "road_flags",
                                            "geometry", "bbox"])
        box = t["bbox"].combine_chunks()
        keep = pc.is_in(t["class"], value_set=pa.array(CLASSES))
        for name, test, limit in (("xmin", pc.less, EAST), ("xmax", pc.greater, WEST),
                                  ("ymin", pc.less, NORTH), ("ymax", pc.greater, SOUTH)):
            keep = pc.and_(keep, test(box.field(name), limit))
        x, y = box.field("xmin"), box.field("ymin")         # the north of Borneo
        borneo = pc.or_(pc.and_(pc.less(x, 117.8), pc.less(y, 7.5)), pc.and_(pc.less(x, 119.3), pc.less(y, 6.7)))
        out.append(t.filter(pc.and_(keep, pc.invert(borneo))).drop(["bbox"]))
    return pa.concat_tables(out)


def number(text):
    return int.from_bytes(hashlib.blake2b(text.encode(), digest_size=8).digest(), "little", signed=True)


CARS = {"vehicle", "motor_vehicle", "car"}


def ways(rules):
    """(a car may go forward, a car may go backward) from the access rules of a road."""
    ahead = back = True
    allowed = False
    for r in rules or []:
        when = r["when"] or {}
        if when.get("during") or when.get("vehicle") or when.get("recognized") or when.get("using"):
            continue
        if when.get("mode") and not CARS & set(when["mode"]):
            continue
        if r["access_type"] == "denied":
            if when.get("heading") != "backward":
                ahead = False
            if when.get("heading") != "forward":
                back = False
        elif when.get("mode") and not when.get("heading"):
            allowed = True                  # closed, but not for cars
    return (True, True) if allowed and not (ahead or back) else (ahead, back)


def cut(job):
    """Roads as pieces between junctions: (from, to, class, ways, metres, coordinates)."""
    table, junctions = job
    out = []
    lines = shapely.from_wkb(table["geometry"].to_numpy(zero_copy_only=False))
    ids, classes = table["id"].to_pylist(), table["class"].to_pylist()
    joins, rules = table["connectors"].to_pylist(), table["access_restrictions"].to_pylist()
    flags = table["road_flags"].to_pylist()
    for i, line in enumerate(lines):
        if any(set(f["values"] or []) & {"is_under_construction", "is_abandoned"} for f in flags[i] or []):
            continue
        ahead, back = ways(rules[i])
        if not (ahead or back):
            continue
        xy = shapely.get_coordinates(line)
        mid = np.radians(xy[:, 1].mean())
        step = np.hypot(np.diff(xy[:, 0]) * np.cos(mid), np.diff(xy[:, 1])) * 111195
        along = np.concatenate(([0], np.cumsum(step)))
        total = along[-1]
        if total <= 0:
            continue
        cuts = {}                           # number of the point -> junction
        for c in joins[i] or []:
            n, at = number(c["connector_id"]), c["at"]
            if at <= 0 or at >= 1 or n in junctions:
                cuts[0 if at <= 0 else len(xy) - 1 if at >= 1 else int(np.abs(along - at * total).argmin())] = n
        cuts.setdefault(0, number(ids[i] + "a"))
        cuts.setdefault(len(xy) - 1, number(ids[i] + "z"))
        tile = np.floor(xy / CELL).astype(int)
        for k in np.nonzero((np.diff(tile, axis=0) != 0).any(axis=1))[0] + 1:
            cuts.setdefault(int(k), number("%s %d" % (ids[i], k)))      # a long road is cut where it enters a tile
        order = sorted(cuts)
        for a, b in zip(order, order[1:]):
            piece = shapely.get_coordinates(shapely.simplify(shapely.linestrings(xy[a:b + 1]), SMOOTH))
            out.append((cuts[a], cuts[b], CLASSES.index(classes[i]), ahead + 2 * back, along[b] - along[a],
                        np.rint(piece * GRID).astype(np.int32)))
    return out


def pack(*arrays):
    return zlib.compress(b"".join(a.tobytes() for a in arrays), 9)


def build(table, target, release):
    # a junction is where more than two ends of road meet; anything else is only a point along one road
    seen = {}
    ends = pc.list_flatten(table["connectors"]).combine_chunks()
    names, at = ends.field("connector_id"), ends.field("at").to_numpy(zero_copy_only=False)
    codes = names.dictionary_encode()
    weight = np.where((at <= 0) | (at >= 1), 1, 2)
    count = np.bincount(codes.indices.to_numpy(), weights=weight)
    many = codes.dictionary.filter(pa.array(count > 2)).to_pylist()
    junctions = frozenset(number(n) for n in many)
    del seen, codes, names, ends
    size = len(table) // 16 + 1
    with ProcessPoolExecutor(4) as pool:
        pieces = [p for part in pool.map(cut, [(table.slice(i, size), junctions) for i in range(0, len(table), size)])
                  for p in part]
    print("pieces of road:", len(pieces), flush=True)
    a, b = np.array([p[0] for p in pieces]), np.array([p[1] for p in pieces])
    kind, way = np.array([p[2] for p in pieces], np.uint8), np.array([p[3] for p in pieces], np.uint8)
    metres = np.array([p[4] for p in pieces])
    nodes, idx = np.unique(np.concatenate((a, b)), return_inverse=True)
    a, b = idx[:len(a)], idx[len(a):]
    # keep only places from which every other place of the same network can be reached and left again
    ahead, back = (way & 1) > 0, (way & 2) > 0
    f, t = np.concatenate((a[ahead], b[back])), np.concatenate((b[ahead], a[back]))
    n, net = connected_components(coo_matrix((np.ones(len(f), np.int8), (f, t)), shape=(len(nodes),) * 2), True, "strong")
    same = net[a] == net[b]
    km = np.bincount(net[a[same]], weights=metres[same], minlength=n) / 1000
    order = [i for i in np.argsort(-km)[:65000] if km[i] >= LEAST_KM]
    rank = np.zeros(n, int)
    rank[order] = np.arange(1, len(order) + 1)
    net = rank[net]
    keep = np.nonzero(same & (net[a] > 0))[0]
    print("networks:", len(order), " longest, km:", np.round(km[order[:6]]), " left out: %.1f%%" % (100 * (1 - metres[keep].sum() / metres.sum())), flush=True)
    # places in the order of their tiles, so a number tells the tile
    spot = np.zeros((len(nodes), 2), np.int32)
    for i in keep:
        spot[a[i]], spot[b[i]] = pieces[i][5][0], pieces[i][5][-1]
    used = np.unique(np.concatenate((a[keep], b[keep])))
    per = int(CELL * GRID)
    tile = (spot[:, 1] // per) * 10000 + spot[:, 0] // per
    used = used[np.lexsort((spot[used, 0], tile[used]))]
    new = np.full(len(nodes), -1)
    new[used] = np.arange(len(used))
    keep = keep[np.argsort(tile[a[keep]], kind="stable")]
    own, other = tile[a[keep]], tile[b[keep]]
    ea, eb = new[a[keep]], new[b[keep]]
    if os.path.exists(target):
        os.remove(target)
    db = sqlite3.connect(target)
    db.execute("PRAGMA page_size=4096")
    db.execute("CREATE TABLE info (name TEXT PRIMARY KEY, value TEXT)")
    db.executemany("INSERT INTO info VALUES (?,?)", [
        ("version", str(VERSION)), ("release", release), ("cell", str(per)),
        ("source", "OpenStreetMap contributors (ODbL), by Overture Maps Foundation")])
    db.execute("CREATE TABLE tile (id INTEGER PRIMARY KEY, node INTEGER, nodes INTEGER, road INTEGER, roads INTEGER, more INTEGER, links BLOB, lines BLOB)")
    tiles = np.unique(tile[used])
    by_node = tile[used]
    crossing = np.nonzero(own != other)[0]
    crossing = crossing[np.argsort(other[crossing], kind="stable")]
    for t in tiles:
        n0, n1 = np.searchsorted(by_node, t), np.searchsorted(by_node, t, "right")
        r0, r1 = np.searchsorted(own, t), np.searchsorted(own, t, "right")
        c0, c1 = np.searchsorted(other[crossing], t), np.searchsorted(other[crossing], t, "right")
        rows = np.concatenate((np.arange(r0, r1), crossing[c0:c1]))         # its own roads, then those that come in
        src = keep[rows]
        links = pack(spot[used[n0:n1]].T.astype("<i4"), rows[r1 - r0:].astype("<i4"), ea[rows].astype("<i4"),
                     eb[rows].astype("<i4"), np.minimum(metres[src] * 10, 4e9).astype("<u4"), net[a[src]].astype("<u2"),
                     kind[src], way[src])
        shapes = [pieces[i][5] for i in keep[r0:r1]]
        if shapes:
            size = np.array([len(s) for s in shapes], "<u4")
            first = np.array([s[0] for s in shapes], "<i4")
            steps = np.concatenate([np.diff(s, axis=0) for s in shapes]).astype("<i4")
            small = np.clip(steps, -32767, 32767)
            assert (small == steps).all(), "a straight piece of road of more than 0.3 degrees"
            lines = pack(size, first.T, small.T.astype("<i2"))
        else:
            lines = b""
        db.execute("INSERT INTO tile VALUES (?,?,?,?,?,?,?,?)", (int(t), int(n0), int(n1 - n0), int(r0), int(r1 - r0), int(c1 - c0), links, lines))
    db.commit()
    db.execute("VACUUM")
    db.close()
    print("tiles:", len(tiles), " places:", len(used), " roads:", len(keep), " size: %.1f MB" % (os.path.getsize(target) / 1e6))


if __name__ == "__main__":
    release, target = sys.argv[1:3]
    start = time.time()
    raw = target + ".download"
    if not os.path.exists(raw):
        files = [f.path for f in store().get_file_info(pafs.FileSelector(BUCKET % release))]
        with ProcessPoolExecutor(4) as pool:
            jobs = [j for part in pool.map(parts_with_data, files) for j in part]
            pq.write_table(pa.concat_tables(pool.map(download, jobs)), raw)
        print("downloaded in %.0f s" % (time.time() - start), flush=True)
    build(pq.read_table(raw).combine_chunks(), target, release)
    os.remove(raw) if "--keep" not in sys.argv else None
    print("%.0f s" % (time.time() - start))
