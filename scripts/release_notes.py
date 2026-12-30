"""Print the CHANGELOG.md section of the version in metadata.txt. Fails when that version has no section."""
import configparser
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

cfg = configparser.ConfigParser(interpolation=None)
cfg.read(os.path.join(ROOT, "interference_toolkit", "metadata.txt"), encoding="utf-8")
version = cfg.get("general", "version")
with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as f:
    found = re.search(r"^## %s\b[^\n]*\n(.*?)(?=^## |\Z)" % re.escape(version), f.read(), re.M | re.S)
if not found or not found.group(1).strip():
    sys.exit("CHANGELOG.md has no section for version %s" % version)
print(found.group(1).strip())
print("\nIn QGIS: Plugins > Manage and Install Plugins > Install from ZIP, then choose the ZIP below. New here: take the one with roads (about 10 MB). Updating: the small one is enough, your roads stay.")
