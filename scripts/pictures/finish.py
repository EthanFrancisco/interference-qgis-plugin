"""Makes the pictures small, and the moving picture of the route: finish.py SCREENSHOTS IMAGES"""
import glob
import os
import sys

from PIL import Image, ImageChops

shots, images = sys.argv[1:3]
for path in glob.glob(images + "/*.png"):
    picture = Image.open(path)
    if picture.mode != "P":
        picture.convert("RGBA").quantize(200, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(path, optimize=True)
frames = []
for path in sorted(glob.glob(shots + "/route[0-9]*.png")):
    frame = Image.open(path).convert("RGB")
    frame = frame.resize((860, frame.height * 860 // frame.width), Image.Resampling.LANCZOS)
    if not frames or ImageChops.difference(frame, frames[-1]).getbbox():
        frames.append(frame)
colors = frames[-1].quantize(160, Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE)
small = [f.quantize(palette=colors, dither=Image.Dither.NONE) for f in frames]
small[0].save(images + "/route.gif", save_all=True, append_images=small[1:], loop=0, optimize=True,
              duration=[160] * (len(small) - 1) + [2500])
print("%d frames, %d KB of pictures" % (len(small), sum(os.path.getsize(p) for p in glob.glob(images + "/*")) // 1024))
