"""Build the installable ZIP: python3 scripts/build_zip.py  ->  releases/interference_toolkit-<version>.zip

python3 scripts/build_zip.py ROADS FOLDER  ->  FOLDER/interference_toolkit-<version>-with-roads.zip, with the road
file inside. That one is too big for the repository, the Release workflow makes it.

--trial 2 as the last words: a ZIP to try before the release, outside of releases/. It calls itself <version>-trial2, so it says
when the version itself is out.
"""
import configparser
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = "interference_toolkit"
CREDIT = """philippines.roads holds roads of OpenStreetMap contributors, published by the Overture Maps Foundation.
It is available under the Open Database License: https://opendatacommons.org/licenses/odbl/1-0/
https://www.openstreetmap.org/copyright
"""
trial = sys.argv.pop() if sys.argv[-2:-1] == ["--trial"] else ""
if trial:
    sys.argv.pop()
    if len(sys.argv) < 3:
        sys.exit("A trial needs ROADS and FOLDER too")
roads, folder = sys.argv[1:3] if len(sys.argv) > 2 else (None, os.path.join(ROOT, "releases"))

cfg = configparser.ConfigParser(interpolation=None)
cfg.read(os.path.join(ROOT, PLUGIN, "metadata.txt"), encoding="utf-8")
version = cfg.get("general", "version") + ("-trial" + trial if trial else "")
out = os.path.join(folder, "%s-%s%s.zip" % (PLUGIN, version, "-with-roads" if roads else ""))
os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for folder, dirs, files in os.walk(os.path.join(ROOT, PLUGIN)):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            path = os.path.join(folder, name)
            if trial and path == os.path.join(ROOT, PLUGIN, "metadata.txt"):
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                z.writestr(os.path.relpath(path, ROOT), re.sub(r"(?m)^version=.*$", "version=" + version, text, count=1))
            else:
                z.write(path, os.path.relpath(path, ROOT))
    if roads:
        z.write(roads, PLUGIN + "/roads/philippines.roads")
        z.writestr(PLUGIN + "/roads/LICENSE.txt", CREDIT)
print(out)
