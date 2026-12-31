#!/bin/bash
# Makes the pictures of the documentation again: scripts/pictures/make.sh ROADS [ZIP]
#   ROADS  the file philippines.roads, unpacked, from the QGIS profile of a computer with the plugin
#   ZIP    the plugin with roads. Without it, one is built from this folder
# Needs qgis, xvfb-run, node with playwright, and python3 with Pillow, NumPy and imagequant. Takes about four minutes.
# Every picture is made twice, for the light and the dark theme of GitHub: week.png and week-dark.png.
# ONLY=draw draws the numbers, texts and moving pictures again on the screenshots of the last time.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
export G_HERE=$HERE G_BASE=${G_OUT:-/tmp/toolkit-pictures} QT_SCALE_FACTOR=2
mkdir -p "$G_BASE"

screenshots() {                               # light or dark, each with its own QGIS
  export G_THEME=$1 G_OUT=$SHOTS/$1
  mkdir -p "$G_OUT/project"
  QT_QPA_PLATFORM=xcb timeout 240 xvfb-run -a -s "-screen 0 3200x2000x24" qgis --nologo --noversioncheck \
    --profiles-path "$G_OUT/profile" --code "$HERE/scene.py" >"$G_OUT/qgis.txt" 2>&1 || true
  sed "s/^/$1: /" "$G_OUT/log.txt"
  grep -q '^END' "$G_OUT/log.txt" && ! grep -q '^FAIL' "$G_OUT/log.txt"
}

if [ "$ONLY" != draw ]; then
  [ -f "$G_BASE/background.json" ] || python3 "$HERE/background.py" "$1" "$G_BASE/background.json"
  export G_ZIP=${2:-$(python3 "$ROOT/scripts/build_zip.py" "$1" "$G_BASE")}
  SHOTS=$(mktemp -d "$G_BASE/shots-XXXXXX")   # a new folder each time
  screenshots light & LIGHT=$!
  screenshots dark & DARK=$!
  wait $LIGHT; wait $DARK
  echo "$SHOTS" >"$G_BASE/last"
fi
SHOTS=$(cat "$G_BASE/last")
node "$HERE/draw.js" "$HERE/pictures.html" "$SHOTS" "$ROOT/docs/images"
python3 "$HERE/finish.py" "$SHOTS" "$ROOT/docs/images"
