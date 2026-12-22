#!/bin/bash
# Run one test file the way tools/featuretest.sh runs it and print its summary line.
#   tools/RUN_ONE_TEST.sh <test-file> [args...]   exit status 0 = passed (0 failed and summary printed)
if [ $# -lt 1 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  echo "usage: tools/RUN_ONE_TEST.sh <test-file> [args...]   (e.g. worker/test_scenario.py --models 99_rotate.py: --models takes the .py suffix)"
  [ $# -lt 1 ] && exit 2 || exit 0
fi
ROOT=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$ROOT" || exit 1
f=$1; shift
case "$f" in
  "$ROOT"/*) f=${f#"$ROOT"/} ;;
  ./*) f=${f#./} ;;
esac
if [ ! -f "$f" ]; then
  echo "not found: $f" >&2
  exit 2
fi
# A scenario model isn't a test of its own: run it through the scenario test (H410, from H394's feedback).
# A quick-test section isn't standalone either (H726).
case "$f" in
  worker/scenario/*.py) set -- --models "$(basename "$f")" "$@"; f=worker/test_scenario.py ;;
  viewport/tests/quick/*.gd)
    sec=$(basename "$f" .gd)
    echo "$f is a quick-test section, not a standalone test; run: tools/quicktest.sh --section $sec" >&2
    exit 2
    ;;
esac
. tools/featuretest.sh || exit 1
. tools/gate.sh || exit 1
set_test_tmpdir || exit 1
test_runner_for "$f"
if [ "$TEST_RUNNER" = "none" ]; then
  echo "$f has runner: none (not a standalone test)" >&2
  exit 1
fi
OUT=$(make_test_output one) || exit 1
export GIT_CEILING_DIRECTORIES=$(cd "$(dirname "$OUT")" && pwd -P)
mkdir -p "$OUT/$TEST_NAME" || exit 1
EXTRA=()
if [ $# -gt 0 ]; then
  if { [ "$TEST_RUNNER" = "freecadcmd" ] || [ "$TEST_RUNNER" = "godot" ]; } && [ "$1" != "--" ]; then
    EXTRA=(-- "$@")
  else
    EXTRA=("$@")
  fi
fi
NAME_NOW="$TEST_NAME" TESTDIR="$OUT/$TEST_NAME" run_test_command $TEST_CMD "${EXTRA[@]}" > "$OUT/$TEST_NAME.log" 2>&1; RC=$?
grep -E "^FAIL" "$OUT/$TEST_NAME.log" | sed "s/^/[$TEST_NAME] /"
s=$(grep -E "$TAG" "$OUT/$TEST_NAME.log" | head -1)
if [ -n "$s" ]; then
  echo "$s (log: $OUT/$TEST_NAME.log)"
else
  echo "[$TEST_NAME] did not finish (log: $OUT/$TEST_NAME.log)"
fi
echo "$s" | grep -q " 0 failed" && [ "$RC" -eq 0 ]
