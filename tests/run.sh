#!/bin/bash
# Usage: tests/run.sh [light|dark] [every_button|odd_files|random_use|long_session|circle_storm|circles_drawn|day_storm|many_weeks]     Needs qgis and xvfb-run. Uses a throwaway QGIS profile.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
if [ "$(uname)" = Darwin ]; then . "$ROOT/tests/mac.sh"; fi
[ -n "$T_ZIP" ] || T_ZIP=$(python3 "$ROOT/scripts/build_zip.py")   # set T_ZIP to test a ZIP you already have
# the new version is installed over this one, to test updating
PREV=$ROOT/releases/interference_toolkit-1.1.0.zip
QT_QPA_PLATFORM=offscreen qgis --version 2>/dev/null | grep -q "^QGIS 4" && PREV=       # versions before QGIS 4 support do not start there
export T_PREV=${T_PREV-$PREV}
export T_TEST=$ROOT/tests/qgis_smoke_test.py T_ZIP T_OUT=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXX") T_DARK=0
TEST=$ROOT/tests/${2:-qgis_smoke_test}.py
[ "$1" = dark ] && T_DARK=1
# QGIS before 3.20 asks a question at its first start, and a ZIP for tests of these versions says that it may be used there
mkdir -p "$T_OUT/profile/profiles/default/QGIS"; printf '[migration]\nfirstRunVersionFlag=99999\nfileVersion=2\n' >"$T_OUT/profile/profiles/default/QGIS/QGIS3.ini"
QT_QPA_PLATFORM=xcb timeout ${T_MAX:-600} xvfb-run -a -s "-screen 0 1600x1000x24" qgis --nologo --noversioncheck \
  --profiles-path "$T_OUT/profile" --code "$TEST" >"$T_OUT/qgis.txt" 2>&1 || true
cat "$T_OUT/log.txt"
echo "Screenshots and logs: $T_OUT"
grep -q '^END' "$T_OUT/log.txt" && ! grep -q '^FAIL' "$T_OUT/log.txt"
