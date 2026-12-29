"""Build the installable ZIP: python3 scripts/build_zip.py  ->  releases/interference_toolkit-<version>.zip"""
import configparser
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = "interference_toolkit"

cfg = configparser.ConfigParser(interpolation=None)
cfg.read(os.path.join(ROOT, PLUGIN, "metadata.txt"), encoding="utf-8")
out = os.path.join(ROOT, "releases", "%s-%s.zip" % (PLUGIN, cfg.get("general", "version")))
os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for folder, dirs, files in os.walk(os.path.join(ROOT, PLUGIN)):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            path = os.path.join(folder, name)
            z.write(path, os.path.relpath(path, ROOT))
print(out)
