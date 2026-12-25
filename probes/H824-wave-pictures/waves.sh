#!/bin/bash
# waves.sh <checkout> <folder for the pictures>: both board waves, stopped at four moments (H824)
set -e
here="$(cd "$(dirname "$0")" && pwd)"; root="$(cd "$1" && pwd)"; mkdir -p "$2"; out="$(cd "$2" && pwd)"
work="$(mktemp -d)"
suite="$root/viewport/tests/suites/waves.gd"; cp "$here/waves.gd" "$suite"; trap 'rm -f "$suite" "$suite.uid"' EXIT
"${NAPKIN_GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}" --path "$root/viewport" --audio-driver Dummy --resolution 2560x1600 --position 0,0 -- \
  --wavestest --out="$work" --shots="$out" --worker-log="$work/worker.log" \
  --appearance=light > "$out/run.log" 2>&1 &
window=$!
for i in $(seq 180); do      # a window that errors or hangs is stopped, not waited for
  kill -0 $window 2>/dev/null || break
  if grep -q "SCRIPT ERROR" "$out/run.log" || [ "$i" = 180 ]; then echo "stopped after $i s"; kill $window; break; fi
  sleep 1
done
grep -E "^WAVES|SCRIPT ERROR|SHADER ERROR|FAIL" "$out/run.log" | head -20 || true
