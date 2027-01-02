# For run.sh, upgrade.sh and killed.sh on a Mac: the same words as on Linux (timeout, xvfb-run, qgis), done with the QGIS in Applications.
# A Mac on GitHub has a real screen, so nothing else is needed. What tells why QGIS stopped goes to crash.txt.
MAC_APP=$(ls -d /Applications/QGIS*.app 2>/dev/null | head -1)
for f in "$MAC_APP"/Contents/MacOS/QGIS*; do [ -f "$f" ] && [ -x "$f" ] && MAC_QGIS=$f && break; done
[ -n "$MAC_QGIS" ] || { echo "QGIS is not installed"; exit 1; }

qgis() { echo "QGIS $(defaults read "$MAC_APP/Contents/Info" CFBundleShortVersionString)"; }

timeout() {       # timeout SECONDS xvfb-run -a -s "..." qgis ...
  local most=$1 pid code n=0; shift 6
  touch "$T_OUT/began"
  QT_QPA_PLATFORM=cocoa "$MAC_QGIS" "$@" & pid=$!
  while kill -0 $pid 2>/dev/null && [ $n -lt "$most" ]; do sleep 1; n=$((n + 1)); done
  if kill -0 $pid 2>/dev/null; then
    screencapture -x "$T_OUT/screen.png"
    sample $pid 2 -mayDie -file "$T_OUT/crash.txt" >/dev/null 2>&1
    kill -9 $pid
  fi
  wait $pid; code=$?
  if [ $code -gt 128 ] && [ $code != 137 ]; then
    for n in 1 2 3 4 5 6 7 8 9 10; do
      n=$(find ~/Library/Logs/DiagnosticReports -name '*.ips' -newer "$T_OUT/began" 2>/dev/null | tail -1)
      [ -n "$n" ] && { sleep 2; python3 "$ROOT/tests/mac_crash.py" "$n" >"$T_OUT/crash.txt"; break; }
      sleep 2
    done
  fi
  return $code
}
