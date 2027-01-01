"""Makes the pictures small, and puts the moving ones together: finish.py SCREENSHOTS IMAGES"""
import glob
import json
import multiprocessing
import os
import sys

import imagequant
import numpy as np
from PIL import Image

shots, images = sys.argv[1:3]
PAGE = {"light": (255, 255, 255), "dark": (13, 17, 23)}          # the page of GitHub, for the soft edges of corners


def moving(frames, waits, path, page):
    """frames: RGBA pictures of one size. What is clear in the first one must be clear in all."""
    solid, clear = [], None
    for frame in frames:
        alpha = np.asarray(frame)[:, :, 3] < 128
        clear = alpha if clear is None else clear
        if (alpha != clear).mean() > .0002:                       # a few points in the round corners may differ
            raise SystemExit("%s: something moves outside its tile" % path)
        under = Image.new("RGBA", frame.size, page + (255,))
        solid.append(Image.alpha_composite(under, frame).convert("RGB"))
    some = solid[::max(1, len(solid) // 8)]
    sheet = Image.new("RGB", (some[0].width, some[0].height * len(some)))
    for i, frame in enumerate(some):
        sheet.paste(frame, (0, i * frame.height))
    colors = Image.new("P", (1, 1))
    colors.putpalette((imagequant.quantize_pil_image(sheet.convert("RGBA"), 0, 250).getpalette("RGB") + [0] * 768)[:750])
    small, before = [], None
    for frame in solid:
        index = np.array(frame.quantize(palette=colors, dither=Image.Dither.NONE))
        index[clear] = 255
        p = Image.fromarray(index if before is None else np.where(index == before, 255, index).astype("uint8"), "P")     # only what changed
        before = index
        p.putpalette((colors.getpalette() + [0] * 768)[:768])
        small.append(p)
    small[0].save(path, save_all=True, append_images=small[1:], loop=0, duration=waits, transparency=255, disposal=1, optimize=False)


for path in glob.glob(images + "/*.png"):
    picture = Image.open(path)
    if picture.mode != "P" and not path.endswith("social.png"):
        imagequant.quantize_pil_image(picture.convert("RGBA"), .5).save(path, optimize=True)


def one(job):
    """One moving picture from its screenshots."""
    theme, name, end, moments = job
    frames = [Image.open("%s/%s/%s" % (shots, theme, n)).convert("RGBA") for n, _ in moments]
    if name == "route":
        frames = [f.resize((860, f.height * 860 // f.width), Image.Resampling.LANCZOS) for f in frames]
    moving(frames, [w for _, w in moments], "%s/%s%s.gif" % (images, name, end), PAGE[theme])


jobs = []
for theme, end in (("light", ""), ("dark", "-dark")):
    with open("%s/%s/moving.json" % (shots, theme)) as f:
        jobs += [(theme, name, end, moments) for name, moments in json.load(f).items()]
    route = [os.path.basename(p) for p in sorted(glob.glob("%s/%s/route[0-9]*.png" % (shots, theme)))]
    jobs.append((theme, "route", end, [(route[-1], 1500)] + [(r, 160) for r in route[:-1]] + [(route[-1], 2500)]))     # begins complete, for who turned motion off
with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
    pool.map(one, jobs, chunksize=1)
for path in sorted(glob.glob(images + "/*.gif")):
    print("%s %d KB" % (os.path.basename(path), os.path.getsize(path) // 1024))
print("%d KB of pictures" % (sum(os.path.getsize(p) for p in glob.glob(images + "/*")) // 1024))
