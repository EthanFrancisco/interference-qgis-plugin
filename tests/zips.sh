#!/bin/bash
# The ZIPs that the jobs of stress.yml and full.yml test, in zips/. Runs on GitHub, where roads-file/ has the roads. Needs GH_TOKEN.
set -eo pipefail
mkdir -p zips older any
cp "$(python3 scripts/build_zip.py roads-file/philippines.roads zips)" zips/with-roads.zip
cp "$(python3 scripts/build_zip.py)" zips/plain.zip
# for QGIS versions before the oldest supported one
(cd any && unzip -qo ../zips/plain.zip && sed -i 's/^qgisMinimumVersion=.*/qgisMinimumVersion=3.0/' interference_toolkit/metadata.txt && zip -qr ../zips/any.zip interference_toolkit)
gh release download v1.16.1 --pattern '*1.16.1.zip' --dir zips
# the newest published version, as colleagues download it, and the newest trial when it is newer
latest=$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)
gh release download "$latest" --pattern "*toolkit-${latest#v}.zip" --output zips/published.zip
want=$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq '.assets[] | select(.name | endswith("toolkit-'"${latest#v}"'.zip")) | .digest')
[ "$want" = "sha256:$(sha256sum zips/published.zip | cut -d' ' -f1)" ] || { echo "FAIL the published ZIP is not the one that was uploaded"; exit 1; }
trial=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=10" --jq '[.[] | select(.prerelease)][0].tag_name // ""')
python3 - "$latest" "$trial" <<'END'
import json, re, sys
key = lambda v: ([int(x) for x in re.findall(r"\d+", v.split("-")[0])], "-" not in v, int((re.findall(r"trial(\d+)", v) or [0])[0]))
latest, trial = (x.lstrip("v") for x in sys.argv[1:])
json.dump({"T_LATEST": latest, "T_TRIAL": trial if trial and key(trial) > key(latest) else ""}, open("zips/published.json", "w"))
print("published:", latest, "trial:", trial)
END
