#!/bin/bash
# Usage: tests/run.sh [light|dark]     Needs qgis and xvfb-run. Uses a throwaway QGIS profile.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ -n "$T_ZIP" ] || T_ZIP=$(python3 "$ROOT/scripts/build_zip.py")   # set T_ZIP to test a ZIP you already have
# the new version is installed over this one, to test updating
export T_PREV=${T_PREV-$ROOT/releases/interference_toolkit-1.1.0.zip}
export T_ZIP T_OUT=$(mktemp -d) T_DARK=0
[ "$1" = dark ] && T_DARK=1
QT_QPA_PLATFORM=xcb timeout 280 xvfb-run -a -s "-screen 0 1600x1000x24" qgis --nologo --noversioncheck \
  --profiles-path "$T_OUT/profile" --code "$ROOT/tests/qgis_smoke_test.py" >"$T_OUT/qgis.txt" 2>&1 || true
cat "$T_OUT/log.txt"
echo "Screenshots and logs: $T_OUT"
grep -q '^END' "$T_OUT/log.txt" && ! grep -q '^FAIL' "$T_OUT/log.txt"
