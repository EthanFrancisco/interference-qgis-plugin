#!/bin/bash
# Usage: tests/killed.sh     Needs qgis and xvfb-run. Kills or closes QGIS in the middle of work, and looks what is left.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ "$(uname)" = Darwin ] && . "$ROOT/tests/mac.sh"
[ -n "$T_ZIP" ] || T_ZIP=$(python3 "$ROOT/scripts/build_zip.py")   # set T_ZIP to test a ZIP you already have
export T_ZIP T_TEST=$ROOT/tests/qgis_smoke_test.py T_DARK=0 T_WORK T_AFTER T_HOW T_STEP T_OUT
BAD=0; OLD=0; QT_QPA_PLATFORM=offscreen qgis --version 2>/dev/null | grep -q "3\.22\.4" && OLD=1
one() {
  T_OUT=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXX"); T_WORK=$1; T_AFTER=$2; T_HOW=$3
  for T_STEP in 1 2; do
    QT_QPA_PLATFORM=xcb timeout 200 xvfb-run -a -s "-screen 0 1600x1000x24" qgis --nologo --noversioncheck \
      --profiles-path "$T_OUT/profile" --code "$ROOT/tests/killed.py" >"$T_OUT/qgis$T_STEP.txt" 2>&1
    CODE=$?
    mv "$T_OUT/log.txt" "$T_OUT/log$T_STEP.txt"
    # QGIS 3.22.4 (Ubuntu 22.04) can end with a crash in QgsMapCanvas::cancelJobs() when it is closed while it draws, after everything
    # is saved. 3.22.16 (Debian 12) has that corrected
    if [ $T_STEP = 1 ] && [ "$T_HOW" = close ] && [ $CODE = 134 ] && [ "$OLD" = 1 ] && grep -q "^END" "$T_OUT/log1.txt"; then echo "KNOWN $1 close after $2 s: the fault of QGIS 3.22.4 at its end"; continue; fi
    [ $T_STEP = 1 ] && [ "$T_HOW" = close ] && [ $CODE != 0 ] && { echo "FAIL closing gave $CODE"; grep -v "^PASS" "$T_OUT/log1.txt" | tail -8 | cut -c1-200 | sed 's/^/ log: /'; tail -12 "$T_OUT/qgis1.txt" | cut -c1-300 | sed "s/^/ qgis: /"; head -${T_LINES_SHOWN:-90} "$T_OUT/crash.txt" 2>/dev/null | sed 's/^/ stack: /'; } >"$T_OUT/log3.txt"
  done
  if grep -h -q '^FAIL' "$T_OUT"/log?.txt || ! grep -q '^END' "$T_OUT/log2.txt"; then BAD=1; echo "FAIL $1 $3 after $2 s: $T_OUT"; grep -h -A12 '^FAIL' "$T_OUT"/log?.txt | cut -c1-600; [ -f "$T_OUT/log3.txt" ] && cat "$T_OUT/log3.txt"
  else echo "PASS $1 $3 after $2 s"; fi
}
for WORK in ${T_WORKS:-weeks run circles plan}; do
  for AFTER in ${T_AFTERS:-0.1 0.5 1.7}; do
    for HOW in ${T_HOWS:-kill close}; do one $WORK $AFTER $HOW; done
  done
done
exit $BAD
