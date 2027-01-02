#!/bin/bash
# Usage: tests/upgrade.sh 1.13.1 1.16.1     Needs qgis and xvfb-run. Work of these releases, opened and continued with this version.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ "$(uname)" = Darwin ] && . "$ROOT/tests/mac.sh"
[ -n "$T_ZIP" ] || T_ZIP=$(python3 "$ROOT/scripts/build_zip.py")   # set T_ZIP to test a ZIP you already have
export T_ZIP T_TEST=$ROOT/tests/qgis_smoke_test.py T_DARK=0 T_FROM T_STEP T_OUT
BAD=0
for V in "$@"; do
  T_FROM=$ROOT/releases/interference_toolkit-$V.zip; T_OUT=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXX")
  mkdir -p "$T_OUT/profile/profiles/default/QGIS"; printf '[migration]\nfirstRunVersionFlag=99999\nfileVersion=2\n' >"$T_OUT/profile/profiles/default/QGIS/QGIS3.ini"
  for T_STEP in 1 2; do
    QT_QPA_PLATFORM=xcb timeout 500 xvfb-run -a -s "-screen 0 1600x1000x24" qgis --nologo --noversioncheck \
      --profiles-path "$T_OUT/profile" --code "$ROOT/tests/upgrade.py" >"$T_OUT/qgis$T_STEP.txt" 2>&1
    mv "$T_OUT/log.txt" "$T_OUT/log$T_STEP.txt"
  done
  echo "== from $V"; cat "$T_OUT/log1.txt" "$T_OUT/log2.txt"
  [ "$(grep -h -c '^END' "$T_OUT"/log?.txt | tr -d '\n')" = 11 ] && ! grep -q '^FAIL' "$T_OUT"/log?.txt || { BAD=1; echo "FAIL from $V, see $T_OUT"; }
done
exit $BAD
