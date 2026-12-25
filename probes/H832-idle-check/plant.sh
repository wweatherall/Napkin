#!/bin/bash
# H832: plant faults in the idle-window check and show what it says. Run from the checkout:
#   probes/H832-idle-check/plant.sh steady|once|none
# steady: something redraws every iteration (a window that keeps itself awake): the check must fail.
# once:   three redraws in the first 1.6 s, then quiet (a busy Mac's passing redraw): the check must pass.
# none:   the check as committed.
# It edits viewport/tests/quick/feedback.gd for the run and puts it back.
set -u
cd "$(git rev-parse --show-toplevel)"
F=viewport/tests/quick/feedback.gd
cp "$F" "$F.keep"
trap 'mv "$F.keep" "$F"' EXIT
case "${1:-none}" in
  steady) PLANT='	harness.get_tree().process_frame.connect(m.ui_hint.queue_redraw)  # PLANT' ;;
  once)   PLANT='	for t in [0.2, 0.5, 0.9]: harness.get_tree().create_timer(t, true, false, true).timeout.connect(m.ui_hint.queue_redraw)  # PLANT' ;;
  none)   PLANT='' ;;
  *) echo "steady, once or none"; exit 2 ;;
esac
if [ -n "$PLANT" ]; then
  python3 - "$F" "$PLANT" <<'PY'
import sys
path, plant = sys.argv[1:]
s = open(path).read()
anchor = "\tvar drawn := await _idle_draws(4)\n"
assert anchor in s
open(path, "w").write(s.replace(anchor, plant + "\n" + anchor))
PY
fi
tools/quicktest.sh --section feedback > "${TMPDIR:-/tmp}/h832-plant.log" 2>&1
LOGS=$(grep -o "logs: [^)]*" "${TMPDIR:-/tmp}/h832-plant.log" | tail -1 | cut -c7-)
echo "plant: ${1:-none}"
grep -h "idle window\|^QUICK [0-9]" "$LOGS"/vp*.log
grep -q "QUICK FAIL.*idle window" "$LOGS"/vp*.log && echo "idle check: FAILED" || echo "idle check: passed"
