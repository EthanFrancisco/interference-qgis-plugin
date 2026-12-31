"""Makes the pictures small, and puts the moving ones together: finish.py SCREENSHOTS IMAGES"""
import glob
import json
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
    small = []
    for frame in solid:
        index = np.array(frame.quantize(palette=colors, dither=Image.Dither.NONE))
        index[clear] = 255
        p = Image.fromarray(index, "P")
        p.putpalette((colors.getpalette() + [0] * 768)[:768])
        small.append(p)
    small[0].save(path, save_all=True, append_images=small[1:], loop=0, duration=waits, transparency=255, disposal=1, optimize=False)


for path in glob.glob(images + "/*.png"):
    picture = Image.open(path)
    if picture.mode != "P":
        imagequant.quantize_pil_image(picture.convert("RGBA"), .5).save(path, optimize=True)
for theme, end in (("light", ""), ("dark", "-dark")):
    with open("%s/%s/moving.json" % (shots, theme)) as f:
        for name, moments in json.load(f).items():
            moving([Image.open("%s/%s/%s" % (shots, theme, n)).convert("RGBA") for n, _ in moments], [w for _, w in moments],
                   "%s/%s%s.gif" % (images, name, end), PAGE[theme])
    route = [Image.open(p).convert("RGBA") for p in sorted(glob.glob("%s/%s/route[0-9]*.png" % (shots, theme)))]
    route = [r.resize((860, r.height * 860 // r.width), Image.Resampling.LANCZOS) for r in route]
    moving(route[-1:] + route, [1500] + [160] * (len(route) - 1) + [2500],     # begins complete, for who turned motion off
           "%s/route%s.gif" % (images, end), PAGE[theme])
for path in sorted(glob.glob(images + "/*.gif")):
    print("%s %d KB" % (os.path.basename(path), os.path.getsize(path) // 1024))
print("%d KB of pictures" % (sum(os.path.getsize(p) for p in glob.glob(images + "/*")) // 1024))
