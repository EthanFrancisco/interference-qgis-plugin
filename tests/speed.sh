#!/bin/bash
# Usage: tests/speed.sh [folder that holds interference_toolkit/]     Times every action on a made-up network of real size.
# The network is made once and kept in $T_DATA. It has about 225,000 weekly rows and 390,000 masterlist rows.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export T_PKG=$(cd "${1:-$ROOT}" && pwd) T_OUT=$(mktemp -d) T_DATA=${T_DATA:-/tmp/toolkit_speed_data_plaid}
mkdir -p "$T_DATA"
QT_QPA_PLATFORM=xcb timeout 1500 xvfb-run -a -s "-screen 0 1600x1000x24" qgis --nologo --noversioncheck --noplugins \
  --profiles-path "$T_OUT/profile" --code "$ROOT/tests/speed_check.py" >"$T_OUT/qgis.txt" 2>&1
cat "$T_OUT/speed.txt"
echo "Output: $T_OUT"
grep -q '^END' "$T_OUT/speed.txt" && ! grep -q '^FAIL' "$T_OUT/speed.txt"
