#!/bin/bash
# Usage: tests/pictures.sh OLDER.zip FOLDER     Pictures of every page with an older release and with this version, and what differs.
# This version is taken twice: two takes that differ mean that something depends on luck. T_DATE should be set, so the days are the same.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
MINE=${T_ZIP:?}; BAD=0
for take in older new again; do
  mkdir -p "$2/$take"
  [ $take = older ] && ZIP=$1 || ZIP=$MINE
  T_ZIP=$ZIP T_PREV= T_PICTURES="$2/$take" bash "$ROOT/tests/run.sh" "${T_THEME:-light}" pictures >"$2/$take.txt" 2>&1 || { [ $take = older ] || BAD=1; }
  sed "s/^/$take: /; s/^$take: FAIL/FAIL with $take:/" "$2/$take.txt" | grep -v " LOG "
done
env -u LD_PRELOAD QT_QPA_PLATFORM=offscreen python3 "$ROOT/tests/pictures_compare.py" "$2" || BAD=1
exit $BAD
