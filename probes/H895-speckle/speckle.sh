#!/bin/bash
# speckle.sh <checkout> <folder for the pictures> [software]   (software: Mesa draws on the CPU, so no chip's speckle)
set -e
here="$(cd "$(dirname "$0")" && pwd)"; root="$(cd "$1" && pwd)"; mkdir -p "$2"; out="$(cd "$2" && pwd)"
. "$root/tools/find_programs.sh"
[ "${3:-}" = software ] && export LIBGL_ALWAYS_SOFTWARE=1
work="$(mktemp -d)"
suite="$root/viewport/tests/suites/speckle.gd"; cp "$here/speckle.gd" "$suite"; trap 'rm -f "$suite" "$suite.uid"' EXIT
"$GD" --path "$root/viewport" --audio-driver Dummy --resolution 1600x1000 --position 0,0 -- \
  --speckletest --out="$work" --shots="$out" --worker-log="$work/worker.log" --appearance=light > "$out/run.log" 2>&1 &
window=$!
for i in $(seq 240); do      # a window that errors or hangs is stopped, not waited for
  kill -0 $window 2>/dev/null || break
  if grep -q "SCRIPT ERROR" "$out/run.log" || [ "$i" = 240 ]; then echo "stopped after $i s"; kill $window; break; fi
  sleep 1
done
grep -E "^OpenGL|^SPECKLE|SCRIPT ERROR|SHADER ERROR|FAIL" -A1 "$out/run.log" | grep -v "^--" | head -60 || true
