"""Build the installable ZIP: python3 scripts/build_zip.py  ->  releases/interference_toolkit-<version>.zip

python3 scripts/build_zip.py ROADS FOLDER  ->  FOLDER/interference_toolkit-<version>-with-roads.zip, with the road
file inside. That one is too big for the repository, the Release workflow makes it.
"""
import configparser
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = "interference_toolkit"
CREDIT = """philippines.roads holds roads of OpenStreetMap contributors, published by the Overture Maps Foundation.
It is available under the Open Database License: https://opendatacommons.org/licenses/odbl/1-0/
https://www.openstreetmap.org/copyright
"""
roads, folder = sys.argv[1:3] if len(sys.argv) > 2 else (None, os.path.join(ROOT, "releases"))

cfg = configparser.ConfigParser(interpolation=None)
cfg.read(os.path.join(ROOT, PLUGIN, "metadata.txt"), encoding="utf-8")
out = os.path.join(folder, "%s-%s%s.zip" % (PLUGIN, cfg.get("general", "version"), "-with-roads" if roads else ""))
os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for folder, dirs, files in os.walk(os.path.join(ROOT, PLUGIN)):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            path = os.path.join(folder, name)
            z.write(path, os.path.relpath(path, ROOT))
    if roads:
        z.write(roads, PLUGIN + "/roads/philippines.roads")
        z.writestr(PLUGIN + "/roads/LICENSE.txt", CREDIT)
print(out)
