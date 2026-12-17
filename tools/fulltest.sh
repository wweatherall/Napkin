#!/bin/bash
# Full check (~20 s): when tools/quicktest.sh fails, or before a merge. The six recorded viewport suites, each in
# its own session, compared with tests/reference (python3 tools/compare_suites.py); the
# feature tests (tools/featuretest.sh) beside them. The suites run in three lanes side by side (T49), each lane with
# its own worker on a port it picked itself, its suites one after another; Godot windows open and close as they go:
# don't use the mouse over them. Suites run at the quick test's pace (--fast, T48: same results); --full-pace runs
# them as recorded. After an intended change in behaviour, refresh the references:
#   tools/fulltest.sh --update-reference
#   --gate-ui-only is internal to gate.sh: quick already passed parsing and features.
cd "$(dirname "$0")/.."
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
START=$SECONDS
. tools/gate.sh || exit 1
set_test_tmpdir || exit 1
GD=/Applications/Godot.app/Contents/MacOS/Godot
# After --, Cocoa reads -ApplePersistenceIgnoreState for this launch only.
# Skip the hidden restore-windows prompt after a killed test (T277).
# Only the gate uses this mode, after quicktest has parsed scripts and run feature tests.
GATE_UI_ONLY=0
for a in "$@"; do [ "$a" = "--gate-ui-only" ] && GATE_UI_ONLY=1; done
if [ $GATE_UI_ONLY -eq 0 ]; then
  run_stage "full: parse" tools/parsecheck.sh || { echo "full test not run: a viewport script doesn't parse"; exit 1; }
fi
if [ $GATE_UI_ONLY -eq 0 ]; then echo "TIMING parse: $((SECONDS - START)) s";
else echo "TIMING parse/features: reused successful quick checks"; fi
OUT=$(make_test_output full) || exit 1
FAST=--fast
for a in "$@"; do [ "$a" = "--full-pace" ] && FAST=""; done
RECORDED="facetest movetest mirrortest infertest holetest zfighttest"
# The six targeted suites (undo, snap, rect, shell, join, reject) were deleted on 2026-12-17: they asserted nothing
# (their "want" lines were only printed) and quick sections check the same gestures (rect 1, snap 4, undo 6,
# reject 7, models 9, push 2). docs/probes/2026-12-17-test-gate-probe.md.
# lanes balanced by time (seconds at --fast pace, 2026-11-21: face/move/mirror/zfight 5, infer/hole 4)
LANES=("facetest infertest" "movetest holetest" "mirrortest zfighttest")
FEATURES=""
if [ $GATE_UI_ONLY -eq 0 ]; then
  run_stage "full: feature tests" run_features "$OUT" &
  FEATURES=$!
fi
WORKERS=()
trap 'kill "${WORKERS[@]}" 2>/dev/null' EXIT
lane() {   # lane <n> <suites...>: its own worker, then each suite in turn
  local n=$1; shift
  local lane_start=$SECONDS
  SERVE_PORT=0 SERVE_PORT_FILE="$OUT/worker$n.port" SERVE_STATUS_FILE=1 SERVE_BOARDS_FILE=1 SERVE_MESSAGE_TEST=1 \
    SERVE_FIELD_AUDIT="$OUT/field_audit_$n.jsonl" \
    "$FC" -u "$OUT/worker$n.user.cfg" -s "$OUT/worker$n.system.cfg" worker/replay.py > "$OUT/worker$n.log" 2>&1 &   # T47
  local w=$!
  for i in $(seq 1 300); do [ -s "$OUT/worker$n.port" ] && break; sleep 0.1; done
  local port; port=$(cat "$OUT/worker$n.port" 2>/dev/null) || { echo "lane $n: the worker didn't start" > "$OUT/lane$n.fail"; kill $w; return; }
  for suite in "$@"; do
    mkdir -p "$OUT/$suite/out" "$OUT/$suite/shots"
    local suite_start=$SECONDS
    for try in 1 2; do
      in_lane -- timeout 300 "$GD" --path viewport --audio-driver Dummy --position 1000,600 --log-file "$OUT/$suite/engine-$try.log" \
        -- --$suite $FAST --out="$OUT/$suite/out" --shots="$OUT/$suite/shots" --port=$port -ApplePersistenceIgnoreState YES \
        > "$OUT/$suite/godot.log" 2>&1
      local rc=$?
      # T80: Godot sometimes crashes at startup (signal 11 in macOS open-file handling) before any of our scripts
      # print. That says nothing about Napkin: run the suite once more, and say so.
      if [ $rc -ge 128 ] && [ $rc -ne 143 ] && [ $try = 1 ] && \
         ! grep -qE "^(SHOT|TEST|NAPKIN|SCRIPT ERROR|QUICK)|GDScript backtrace" "$OUT/$suite/godot.log"; then
        mv "$OUT/$suite/godot.log" "$OUT/$suite/godot-crash.log"
        echo "$suite: Godot crashed at startup (exit $rc) before our scripts ran; ran it again (log: $OUT/$suite/godot-crash.log)" >> "$OUT/retries"
        continue
      fi
      [ $rc = 0 ] || echo "$suite exited $rc" >> "$OUT/lane$n.fail"
      break
    done
    echo "TIMING suite $suite: $((SECONDS - suite_start)) s" >> "$OUT/timing$n.log"
  done
  echo "TIMING full lane $n: $((SECONDS - lane_start)) s" >> "$OUT/timing$n.log"
  kill $w 2>/dev/null
}
viewport_suites() {
  PIDS=()
  for i in "${!LANES[@]}"; do lane $((i + 1)) ${LANES[$i]} & PIDS+=($!); done
  wait "${PIDS[@]}"
  cat "$OUT"/timing*.log
  local failed=0
  [ -f "$OUT/retries" ] && cat "$OUT/retries"
  for f in "$OUT"/lane*.fail; do [ -f "$f" ] && { cat "$f"; failed=1; }; done
  return "$failed"
}
run_stage "full: viewport suites" viewport_suites
FAIL=$?
update_references() {
  local s
  for s in $RECORDED; do
    cp "$OUT/$s/out/bodies.json" "$OUT/$s/out/status.json" "tests/reference/$s/" || return 1
  done
  echo "references updated from $OUT"
}
if [[ " $* " == *" --update-reference "* ]]; then
  run_stage "full: update references" update_references || FAIL=1
fi
run_stage "full: compare suites" python3 tools/compare_suites.py "$OUT" || FAIL=1
if [ -f worker/field_audit.py ]; then
  AUDIT_FILES=("$OUT"/field_audit_*.jsonl)
  if [ -f "${AUDIT_FILES[0]}" ]; then
    run_stage "full: field audit" python3 worker/field_audit.py "${AUDIT_FILES[@]}" || FAIL=1
  else
    echo "full: field audit failed (no audit files produced)"
    FAIL=1
  fi
fi
if [ -n "$FEATURES" ]; then
  wait $FEATURES || FAIL=1
  cat "$OUT/feature.log"
fi
echo "full check logs: $OUT"
exit $FAIL
