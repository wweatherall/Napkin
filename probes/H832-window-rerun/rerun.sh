#!/bin/bash
# H832: the gate's rerun of failed window checks (tools/gate.sh rerun_window_checks), with a planted check.
#   probes/H832-window-rerun/rerun.sh once|always
# once:   a check in the feedback section that fails the first time and passes after (a marker file).
# always: a check that always fails.
# Runs the section with the plant (the "first run"), makes a quick.log of it as the gate would have, then calls the
# gate's own rerun step and its failure count. It edits viewport/tests/quick/feedback.gd for the run and puts it back.
# (no set -u: gate.sh runs without it)
cd "$(git rev-parse --show-toplevel)"
F=viewport/tests/quick/feedback.gd
MARK=$(mktemp -u "${TMPDIR:-/tmp}/h832-mark.XXXXXX")
cp "$F" "$F.keep"
trap 'mv "$F.keep" "$F"; rm -f "$MARK"' EXIT
case "${1:-once}" in
  once)   COND="FileAccess.file_exists(\"$MARK\")" ;;
  always) COND="false" ;;
  *) echo "once or always"; exit 2 ;;
esac
python3 - "$F" "$COND" "$MARK" <<'PY'
import sys
path, cond, mark = sys.argv[1:]
s = open(path).read()
anchor = "\tawait _pull_fit_mode(fb)\n"
plant = (f"\tvar planted := {cond}\n"
         f"\tFileAccess.open(\"{mark}\", FileAccess.WRITE).store_string(\"seen\")\n"
         "\tharness._ok(\"H832 plant: a window check\", planted)  # PLANT\n")
assert anchor in s
open(path, "w").write(s.replace(anchor, plant + anchor))
PY
. tools/gate.sh
set_test_tmpdir /tmp
OUT=$(make_test_output h832-rerun)
KNOWN=tests/known_failures.txt
FRC=0
tools/quicktest.sh --viewport-only --section feedback > "$OUT/first.log" 2>&1
{ grep -E "^QUICK FAIL" "$OUT/first.log"
  echo "features: WORKER TESTS: 1 passed, 0 failed | viewport: $(grep -oE 'QUICK [0-9]+ passed, [0-9]+ failed' "$OUT/first.log" | tail -1)"
} > "$OUT/quick.log"
echo "first run:"; sed 's/^/  /' "$OUT/quick.log"
quick_fail_name() { sed -E 's/^QUICK FAIL (\[[^]]*\] [^<[{]*[^ <[{]).*/\1/; s/ +$//'; }
eval "$(sed -n '/^is_known() {/p; /^section_of() {/,/^}$/p; /^rerun_window_checks() {/,/^}$/p' tools/gate.sh)"
rerun_window_checks; echo "rerun step: exit $?"
grep -E "^RERUN (PASS|FAIL)" "$OUT/quick.log" | sed 's/^/  /'
NEW=0
while IFS= read -r line; do
  name=$(echo "$line" | quick_fail_name)
  grep -qxF "RERUN PASS: $name" "$OUT/quick.log" && { echo "passed on rerun: $name"; continue; }
  is_known "$name" || { NEW=$((NEW + 1)); echo "NEW FAILURE: $name"; }
done < <(grep -hE "^QUICK FAIL" "$OUT/quick.log")
echo "gate would say: $([ $NEW -eq 0 ] && echo PASS || echo "FAIL, $NEW new failure(s)$(grep -q '^RERUN FAIL' "$OUT/quick.log" && echo '; failed again alone: integrate.py runs nothing more')")"
