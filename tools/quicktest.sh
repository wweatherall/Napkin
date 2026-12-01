#!/bin/bash
# Quick check, after every change (~32 s for a clean app run): the dense worker set (two scenario lanes),
# plus tests covering changed files, beside the UI test. The UI test checks every viewport feature once and runs in
# LANES windows side by side (T49), each with its own worker and a share of the sections (viewport/tests/quick_runner.gd QUICK_LANES),
# so it never touches a running Napkin. Each step checks its own answer.
#   tools/quicktest.sh            the lanes side by side
#   tools/quicktest.sh --one      every section in one window, one after another (as before T49)
#   tools/quicktest.sh --full     all feature tests and the viewport lanes
#   tools/quicktest.sh --viewport-only  run the viewport lanes after the caller has checked parsing
# If anything fails, run tools/fulltest.sh. Exit status 0 = all passed.
cd "$(dirname "$0")/.."
# Only exit on the guard's refusal; an unavailable helper must not block tests.
python3 tools/job.py guard-checkout
[ $? -eq 1 ] && exit 1
START=$SECONDS
. tools/gate.sh || exit 1
set_test_tmpdir || exit 1
GD=/Applications/Godot.app/Contents/MacOS/Godot
LANES=6
VIEWPORT_ONLY=0
FEATURE_ARGS=(--dense)
for arg in "$@"; do
  case "$arg" in
    --one) LANES=0 ;;
    --viewport-only) VIEWPORT_ONLY=1 ;;
    --full|--full-features) FEATURE_ARGS=() ;;
  esac
done
[ "${GATE_FULL:-0}" = 1 ] && FEATURE_ARGS=()
if [ "$VIEWPORT_ONLY" -eq 1 ]; then
  resolve_test_scope --full
else
  resolve_test_scope "$@"
fi
echo "quick: $TEST_SCOPE_DESC"
QUICK_HEAD=$(git rev-parse HEAD 2>/dev/null)
QUICK_CLEAN=0
[ -z "$(git status --porcelain 2>/dev/null)" ] && QUICK_CLEAN=1
OUT=$(make_test_output quick) || exit 1
if [ "$TEST_SCOPE" = "tools" ]; then
  run_stage "quick: feature tests" run_features "$OUT" --tools-only
  FT=$?
  grep -vE "^features:" "$OUT/feature.log"
  echo "$(grep -E "^features:" "$OUT/feature.log" | sed 's/  (logs:.*//') | viewport: skipped (tools-only)  (logs: $OUT)"
  if [ $FT -eq 0 ] && [ -n "$QUICK_HEAD" ]; then
    python3 tools/job.py record-test --commit "$QUICK_HEAD" --clean "$QUICK_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
  fi
  [ $FT -eq 0 ]
  exit $?
fi
if [ "$VIEWPORT_ONLY" -eq 0 ]; then
  run_stage "quick: parse" tools/parsecheck.sh || { echo "quick test not run: a viewport script doesn't parse"; exit 1; }
  echo "TIMING parse: $((SECONDS - START)) s"
  run_stage "quick: feature tests" run_features "$OUT" "${FEATURE_ARGS[@]}" &
  FEATURES=$!
fi
viewport_tests() {
  PIDS=()
  if [ $LANES -eq 0 ]; then RUNS=(""); else RUNS=(); for i in $(seq 1 $LANES); do RUNS+=("--quick-lane=$i"); done; fi
  for i in "${!RUNS[@]}"; do
    D="$OUT/vp$((i + 1))"; mkdir -p "$D/out" "$D/shots"
    "$GD" --path viewport --position 1000,600 --resolution 640x400 --log-file "$D/engine.log" -- --quicktest ${RUNS[$i]} --out="$D/out" --shots="$D/shots" --worker-log="$D/worker.log" \
      > "$D.log" 2>&1 &
    PIDS+=($!)
  done
  # The watchdog's sleep is its own process: stop it with the watchdog, and give neither our stdout, or a captured
  # run ($(tools/quicktest.sh), the gate) would wait out the 120 s after the result (T86).
  ( sleep 120 & SLEEP=$!; trap 'kill $SLEEP 2>/dev/null; exit 0' TERM; wait $SLEEP
    for p in "${PIDS[@]}"; do kill $p 2>/dev/null && echo "QUICK FAIL the viewport run took over 120 s: stopped it" >> "$OUT/stopped.log"; done
  ) > /dev/null 2>&1 &
  WATCH=$!
  VP=0
  for p in "${PIDS[@]}"; do wait $p || VP=1; done
  kill $WATCH 2>/dev/null; wait $WATCH 2>/dev/null
  for i in "${!PIDS[@]}"; do
    sed -n "s/^QUICK .* in \(.*\)$/TIMING quick lane $((i + 1)): \1/p" "$OUT/vp$((i + 1)).log"
  done
  cat "$OUT"/stopped.log 2>/dev/null
  grep -hE "QUICK FAIL|SCRIPT ERROR" "$OUT"/vp*.log && VP=1
  # one summary: checks added up over the lanes, the slowest lane's time
  Q=$(cat "$OUT"/vp*.log | awk '/^QUICK [0-9]+ passed/ {p+=$2; f+=$4; n++; if ($7+0 > t) t=$7+0}
    END {if (n) printf "QUICK %d passed, %d failed in %.1f s (%d window%s)", p, f, t, n, (n>1 ? "s side by side" : "")}')
  N=$(grep -lE "^QUICK [0-9]+ passed" "$OUT"/vp*.log 2>/dev/null | wc -l | tr -d ' ')
  [ "$N" -eq "${#PIDS[@]}" ] || { Q="${Q:+$Q; }$(( ${#PIDS[@]} - N )) window(s) did not finish"; VP=1; }
  return "$VP"
}
run_stage "quick: viewport tests" viewport_tests
VP=$?
if [ "$VIEWPORT_ONLY" -eq 1 ]; then
  echo "features: skipped (--viewport-only) | viewport: $Q  (logs: $OUT)"
  exit "$VP"
fi
wait "$FEATURES"; FT=$?
grep -vE "^features:" "$OUT/feature.log"
echo "$(grep -E "^features:" "$OUT/feature.log" | sed 's/  (logs:.*//') | viewport: $Q  (logs: $OUT)"
if [ $VP -eq 0 ] && [ $FT -eq 0 ] && [ -n "$QUICK_HEAD" ]; then
  python3 tools/job.py record-test --commit "$QUICK_HEAD" --clean "$QUICK_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
fi
[ $VP -eq 0 ] && [ $FT -eq 0 ]
