#!/bin/bash
# Makes the pictures of the documentation again: scripts/pictures/make.sh ROADS [ZIP]
#   ROADS  the file philippines.roads, unpacked, from the QGIS profile of a computer with the plugin
#   ZIP    the plugin with roads. Without it, one is built from this folder
# Needs qgis, xvfb-run, node with playwright, and python3 with Pillow and NumPy. Takes about two minutes.
# ONLY=draw draws the numbers and texts again on the screenshots of the last time.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
export G_HERE=$HERE G_OUT=${G_OUT:-/tmp/toolkit-pictures} QT_SCALE_FACTOR=2
mkdir -p "$G_OUT"
if [ "$ONLY" != draw ]; then
  rm -rf "$G_OUT/profile" "$G_OUT/project"; mkdir -p "$G_OUT/project"
  [ -f "$G_OUT/background.json" ] || python3 "$HERE/background.py" "$1" "$G_OUT/background.json"
  export G_ZIP=${2:-$(python3 "$ROOT/scripts/build_zip.py" "$1" "$G_OUT")}
  QT_QPA_PLATFORM=xcb timeout 170 xvfb-run -a -s "-screen 0 3200x2000x24" qgis --nologo --noversioncheck \
    --profiles-path "$G_OUT/profile" --code "$HERE/scene.py" >"$G_OUT/qgis.txt" 2>&1 || true
  cat "$G_OUT/log.txt"
  grep -q '^END' "$G_OUT/log.txt" && ! grep -q '^FAIL' "$G_OUT/log.txt"
fi
node "$HERE/draw.js" "$HERE/pictures.html" "$G_OUT" "$ROOT/docs/images"
python3 "$HERE/finish.py" "$G_OUT" "$ROOT/docs/images"
