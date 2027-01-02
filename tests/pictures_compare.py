"""Compares the pictures of pictures.sh: python3 tests/pictures_compare.py FOLDER. FOLDER/changed/ gets older and new side by side, with what
changed in red. Another look than in the last release is only told, as it is often wanted. Two takes that differ, an empty page or a page
that is gone are problems."""
import glob
import os
import sys

import numpy as np
from qgis.PyQt.QtGui import QImage

FOLDER = sys.argv[1]
bad, rows = 0, []


def load(path):
    image = QImage(path).convertToFormat(QImage.Format.Format_RGB32)
    bits = image.constBits()
    bits.setsize(image.sizeInBytes() if hasattr(image, "sizeInBytes") else image.byteCount())
    return np.frombuffer(bytes(bits), np.uint8).reshape(image.height(), image.width(), 4)[:, :, :3].astype(np.int16)


def differ(a, b):
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    other = np.abs(a[:h, :w] - b[:h, :w]).max(axis=2) > 24
    return other, 100.0 * other.mean()


names = sorted({os.path.basename(p)[:-4] for p in glob.glob(FOLDER + "/*/*.png") if "changed" not in p})
os.makedirs(FOLDER + "/changed", exist_ok=True)
for name in names:
    takes = {t: load("%s/%s/%s.png" % (FOLDER, t, name)) if os.path.exists("%s/%s/%s.png" % (FOLDER, t, name)) else None for t in ("older", "new", "again")}
    old, new, again = takes["older"], takes["new"], takes["again"]
    if new is None or again is None:
        print("FAIL the page %s has no picture" % name)
        bad += 1
        continue
    _, same = differ(new, again)
    if same > .3 or new.shape != again.shape:
        print("FAIL two takes of %s differ: %.2f%% %s %s" % (name, same, new.shape, again.shape))
        bad += 1
    flat = new.reshape(-1, 3)
    values, counts = np.unique(flat[:, 0].astype(np.int32) * 65536 + flat[:, 1] * 256 + flat[:, 2], return_counts=True)
    if counts.max() > .995 * len(flat):
        print("FAIL the page %s is empty" % name)
        bad += 1
    if old is None:
        rows.append((100.0, name, "new"))
        continue
    other, much = differ(old, new)
    rows.append((much, name, "%.1f%%" % much))
    if much > .3:
        h = max(old.shape[0], new.shape[0])
        side = np.full((h, old.shape[1] + 2 * new.shape[1] + 20, 3), 128, np.uint8)
        side[:old.shape[0], :old.shape[1]] = old
        side[:new.shape[0], old.shape[1] + 10:old.shape[1] + 10 + new.shape[1]] = new
        mark = new // 2 + 127
        mark[:other.shape[0], :other.shape[1]][other] = (40, 40, 220)           # blue, green, red
        side[:new.shape[0], -new.shape[1]:] = mark
        full = np.dstack([side, np.full(side.shape[:2], 255, np.uint8)]).copy()
        QImage(full.tobytes(), side.shape[1], h, side.shape[1] * 4, QImage.Format.Format_RGB32).save("%s/changed/%s.png" % (FOLDER, name))
with open(FOLDER + "/pictures.md", "w", encoding="utf-8") as f:
    f.write("| Page | Changed since the last release |\n|---|---:|\n" + "".join("| %s | %s |\n" % (n, t) for _, n, t in sorted(rows, reverse=True)))
print("PASS %d pages have a picture" % len(names) if names and not bad else "FAIL %d problems in %d pages" % (bad, len(names)))
print("changed: " + ", ".join("%s %s" % (n, t) for m, n, t in sorted(rows, reverse=True) if m > .3))
sys.exit(bool(bad) or not names)
