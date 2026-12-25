#!/bin/bash
# board_looks.sh <checkout> <folder for the pictures and LOOK lines>   (opens a window: run outside the sandbox)
set -e
here="$(cd "$(dirname "$0")" && pwd)"; root="$(cd "$1" && pwd)"; mkdir -p "$2"; out="$(cd "$2" && pwd)"
work="$(mktemp -d)"
suite="$root/viewport/tests/suites/boardlooks.gd"; cp "$here/board_looks.gd" "$suite"; trap 'rm -f "$suite" "$suite.uid"' EXIT
"${NAPKIN_GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}" --path "$root/viewport" --audio-driver Dummy --resolution 1600x1000 --position 0,0 -- \
  --boardlookstest --out="$work" --shots="$out" --worker-log="$work/worker.log" > "$out/run.log" 2>&1 &
window=$!
for i in $(seq 240); do
  kill -0 $window 2>/dev/null || break
  if grep -q "SCRIPT ERROR" "$out/run.log" || [ "$i" = 240 ]; then echo "stopped after $i s"; kill $window; break; fi
  sleep 1
done
grep -E "^LOOK" "$out/run.log" > "$out/looks.txt" || true
grep -E "SCRIPT ERROR|FAIL|ERROR" "$out/run.log" | head -10 || true
wc -l < "$out/looks.txt"
