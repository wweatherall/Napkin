#!/bin/bash
# H836: put one fixed bug back (the app files of its fix commit, reversed) in a copy of this checkout, run the
# crossing on it (the worker's, or the window's quick section when the fix was in viewport/), and print which checks
# fail. Usage: probes/H836-bugs-back/run.sh <fix-commit> [CROSSING_ONLY]
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P)
fix=$1
only=${2:-}
work="$ROOT/scratch/bugs-back/$fix"
rm -rf "$work"; mkdir -p "$work/scratch"
for d in worker tools tests common.sh viewport; do cp -R "$ROOT/$d" "$work/"; done
files=$(git -C "$ROOT" show --format= --name-only "$fix" -- worker viewport | grep -v -e '/test_' -e '/scenario/' -e '/tests/')
git -C "$ROOT" show --format= "$fix" -- $files | (cd "$work" && patch -s -R -p1 2>&1) \
  || { echo "$fix: the fix doesn't come out cleanly on this checkout"; exit 2; }
echo "$fix: put back in" $files
if echo "$files" | grep -q '^viewport/'; then
  (cd "$work" && tools/quicktest.sh --section after_refusal > "$work/quick.log" 2>&1)
  tr '\r' '\n' < "$work/quick.log" | grep -a -e 'QUICK FAIL' -e '^PASSED' -e '^FAILED' | sed 's/ \[load.*//' | cut -c1-260
  exit 0
fi
if [ -n "$only" ]; then export CROSSING_ONLY="$only"; else export CROSSING_ALL=1; fi
out=$(cd "$work" && TESTDIR="$work/out" tools/RUN_ONE_TEST.sh worker/test_actions_on_awkward_models.py 2>&1)
log=$(echo "$out" | sed -n 's/.*(log: \(.*\.log\)).*/\1/p' | tail -1)
echo "$out" | tail -1
[ -n "$log" ] && tr '\r' '\n' < "$log" | grep -a -e '^FAIL' | cut -c1-260
