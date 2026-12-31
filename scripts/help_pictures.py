"""Cut the pictures of the Help page from screenshots of an invented network, taken at twice the size.

python3 scripts/help_pictures.py FOLDER_WITH_SCREENSHOTS      (needs Pillow)
"""
import os
import sys

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "interference_toolkit", "ui", "help_pictures")
WIDTH = 640            # shown at half of this
# page -> (screenshot, the part to show, the button to put a ring around)
PARTS = {
    "cells_interfered_wedge": ("run", (955, 20, 2083, 215), (1545, 115, 1740, 195)),
    "source_finder": ("m_locate", (1060, 720, 1720, 1090), None),
    "site_circles": ("m_route10", (430, 40, 1850, 840), None),
    "week_plan": ("board", (340, 40, 1390, 610), (562, 47, 798, 124)),
    "week_memory": ("p_proof", (12, 538, 778, 870), None),
    "search_group": ("p_search", (4, 475, 778, 1035), None),
}
os.makedirs(OUT, exist_ok=True)
for name, (shot, part, ring) in PARTS.items():
    picture = Image.open(os.path.join(sys.argv[1], shot + ".png")).convert("RGB")
    if ring:
        ImageDraw.Draw(picture).rounded_rectangle(ring, 18, outline="#fb8c00", width=8)
    picture = picture.crop(part)
    picture = picture.resize((WIDTH, round(picture.height * WIDTH / picture.width)), Image.LANCZOS)
    ImageDraw.Draw(picture).rectangle((0, 0, WIDTH - 1, picture.height - 1), outline="#c3cfdd", width=2)
    picture.quantize(96, dither=0).save(os.path.join(OUT, name + ".png"), optimize=True)
