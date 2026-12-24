#!/bin/bash
# motion.sh <checkout> <folder for the pictures> [light|dark] [--sweep-only]
set -e
here="$(cd "$(dirname "$0")" && pwd)"; root="$(cd "$1" && pwd)"; mkdir -p "$2"; out="$(cd "$2" && pwd)"
work="$(mktemp -d)"; cp "$here/../builds/raised-panel-door/raised-panel-door.FCStd" "$work/door.FCStd"
suite="$root/viewport/tests/suites/motion.gd"; cp "$here/motion.gd" "$suite"; trap 'rm -f "$suite" "$suite.uid"' EXIT
"${NAPKIN_GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}" --path "$root/viewport" --audio-driver Dummy --resolution 1440x900 --position 0,0 -- \
  --motiontest --out="$work" --shots="$out" --worker-log="$work/worker.log" --door="$work/door.FCStd" \
  --appearance="${3:-light}" $4 > "$out/run.log" 2>&1 &
window=$!
for i in $(seq 180); do      # a window that errors or hangs is stopped, not waited for
  kill -0 $window 2>/dev/null || break
  if grep -q "SCRIPT ERROR" "$out/run.log" || [ "$i" = 180 ]; then echo "stopped after $i s"; kill $window; break; fi
  sleep 1
done
grep -E "^MOTION|SCRIPT ERROR|SHADER ERROR|FAIL" -A4 "$out/run.log" | head -40 || true
