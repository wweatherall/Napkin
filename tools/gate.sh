#!/bin/bash
# The merge gate (P98): day gate runs dense + covering tests (GATE_FULL=1 runs everything); successful quick checks are reused (T90). A failure passes only
# when tests/known_failures.txt lists it (each line: the check's name as the quick test prints it, then "# T<n>"
# naming the Work list item that fixes it). The full test must pass outright.
# A failed feature test runs once more by itself (tools/featuretest.sh): it passes only if it passes alone, and the
# verdict says "passed on rerun: <test>". Each verdict and failing check is appended to
# .git/napkin-gate-verdicts.jsonl, so flaky checks show up by count (T218).
#   tools/gate.sh          exit 0 = GATE PASS
# The other test entry points source these helpers before running their own checks.
# in_lane: the machine's shared test lanes (tools/lanes.sh)
if [ -f "$(dirname "${BASH_SOURCE[0]}")/lanes.sh" ]; then . "$(dirname "${BASH_SOURCE[0]}")/lanes.sh"
else in_lane() { if [ "$1" = --started ]; then touch "$2"; shift 2; fi; [ "$1" = -- ] && shift; "$@"; }; fi   # a copy without lanes
set_test_tmpdir() {
  # All test entry points come through here. Children inherit the run's single start sample.
  if { [ -z "${TEST_SLACK:-}" ] || [ -z "${TEST_LOAD:-}" ]; } && [ -f tools/load_slack.py ]; then
    read -r TEST_LOAD TEST_SLACK < <(python3 tools/load_slack.py)
    export TEST_LOAD TEST_SLACK
  fi
  if [ -f .git ] && [ -f "$(git rev-parse --git-dir)/commondir" ]; then
    local scratch="$(pwd -P)/scratch" requested
    mkdir -p "$scratch" && touch "$scratch/.metadata_never_index" || return 1
    requested=$(cd "${TMPDIR:-/tmp}" 2>/dev/null && pwd -P)
    case "$requested/" in
      "$scratch/"*) export TMPDIR="$requested" ;;
      *) export TMPDIR="$scratch" ;;
    esac
  fi
  # In the main checkout, leave the caller's environment alone. With TMPDIR unset,
  # gate historically uses /tmp and its children use Darwin's per-user temp folder.
  TEST_TMPDIR=${TMPDIR:-${1:-$(getconf DARWIN_USER_TEMP_DIR 2>/dev/null || echo /tmp)}}
  [[ "$TEST_TMPDIR" = /* ]] || TEST_TMPDIR="$PWD/$TEST_TMPDIR"
}

make_test_output() {
  local out
  out=$(mktemp -d "${TEST_TMPDIR%/}/napkin-$1.XXXXXX") || return 1
  touch "$out/.metadata_never_index" || return 1
  printf '%s\n' "$out"
}

run_stage() {
  local label=$1 start=$SECONDS rc verdict=passed
  shift
  echo "$label started"
  "$@"
  rc=$?
  [ "$rc" -eq 0 ] || verdict=failed
  echo "$label $verdict in $((SECONDS - start)) s"
  return "$rc"
}

run_features() {
  local out=$1; shift
  tools/featuretest.sh "$@" "$out/feature" > "$out/feature.log" 2>&1
}

resolve_test_scope() {
  local force_full=0 arg
  for arg in "$@"; do
    [ "$arg" = "--full" ] && force_full=1
  done
  [ "${GATE_FULL:-0}" = "1" ] && force_full=1
  if [ "$force_full" -eq 1 ]; then
    export GATE_FULL=1
    TEST_SCOPE=full
    TEST_SCOPE_DESC="scope full (forced)"
    return 0
  fi
  local out lines=()
  out=$(python3 tools/test_scope.py 2>/dev/null)
  if [ $? -ne 0 ] || [ -z "$out" ]; then
    TEST_SCOPE=full
    TEST_SCOPE_DESC="scope full (no diff)"
    return 0
  fi
  while IFS= read -r arg; do
    [ -n "$arg" ] && lines+=("$arg")
  done <<< "$out"
  TEST_SCOPE=${lines[0]:-full}
  local files=("${lines[@]:1}") count=${#files[@]} sample=""
  if [ "$count" -gt 0 ]; then
    local show=("${files[@]:0:5}")
    sample="${show[*]}"
    [ "$count" -gt 5 ] && sample="$sample ..."
  fi
  if [ "$TEST_SCOPE" = "tools" ]; then
    TEST_SCOPE_DESC="scope tools ($count file(s); app tests skipped: $sample)"
  else
    TEST_SCOPE=full
    if [ "$count" -gt 0 ]; then
      TEST_SCOPE_DESC="scope full ($count file(s): $sample)"
    else
      TEST_SCOPE_DESC="scope full (no diff)"
    fi
  fi
}

resolve_gate_plan() {
  GATE_DEEP=0
  GATE_WHAT=""
  if [ "${GATE_FULL:-0}" = "1" ]; then
    GATE_DEEP=1
    return 0
  fi
  [ "$TEST_SCOPE" = "tools" ] && return 0
  local plan
  plan=$(PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tools python3 - <<'PY' 2>/dev/null
import json
from pathlib import Path
from test_scope import changed_files, is_tools_file, is_viewport_gd, needs_deep_scenario


def load(name):
    return json.loads(Path("tests", name + ".json").read_text())


try:
    dense = load("dense_set")
    inventory = load("test_inventory")
    coverage = load("test_coverage")
    tests = {entry["file"] for entry in inventory["files"] if entry["suite"] != "viewport-quick"}
    by_file = {path: {path} for path in tests}
    for entry in coverage["files"]:
        for function in entry["functions"]:
            source, _, _ = function.partition(":")
            by_file.setdefault(source, set()).add(entry["file"])
    by_file["tests/scenario_fixture.json"] = {"worker/test_scenario.py"}
    for model in Path("worker/scenario").glob("*.py"):   # a scenario model is run by the scenario test (William, 2026-12-10)
        by_file[model.as_posix()] = {"worker/test_scenario.py"}
    # A tools test that names a viewport or worker file in its text (a path string, load("res://x.gd")) covers it (H499:
    # test_freecad_user_cfg.py drives worker_process.gd, and main failed it unseen after H479 changed that file).
    import re
    mapped_before = set(by_file)   # the viewport fallback below still applies to a file only tools tests name
    for test in Path("tools").glob("test_*.py"):
        if test.as_posix() not in tests:
            continue
        text = test.read_text(errors="replace")
        named = set(re.findall(r"(?:viewport|worker)/[\w./-]+\.(?:gd|py)", text))
        named |= {"viewport/" + m for m in re.findall(r"res://([\w./-]+\.gd)", text)}
        for source in named:
            if Path(source).is_file():
                by_file.setdefault(source, set()).add(test.as_posix())
    changed = changed_files(".")
    if changed is None:
        raise ValueError("git diff unavailable")
    viewport_tests = {p.as_posix() for p in Path(".").glob("viewport/test_*.gd")}
    for source in changed:
        if source not in mapped_before and is_viewport_gd(source) and viewport_tests:
            by_file[source] = viewport_tests
    covering = set()
    for source in changed:
        covering.update(by_file.get(source, ()))
    deep = "1" if ("worker/test_scenario.py" in covering or needs_deep_scenario(changed)) else "0"
    unknown = sorted({path for path in set(changed).difference(mapped_before) if not is_tools_file(path)})
    if unknown:
        if len(unknown) == 1:
            what = f"full: unmapped file {unknown[0]}"
        else:
            shown = ", ".join(unknown[:3])
            more = ", ..." if len(unknown) > 3 else ""
            what = f"full: {len(unknown)} unmapped files ({shown}{more})"
    else:
        what = f"dense + {len(covering)} covering"
    print(f"{deep}\t{what}")
except (OSError, KeyError, TypeError, ValueError) as error:
    print(f"0\tfull: {error}")
PY
)
  if [ -n "$plan" ]; then
    GATE_DEEP=${plan%%$'\t'*}
    GATE_WHAT=${plan#*$'\t'}
  else
    GATE_WHAT="full: plan unavailable"
  fi
}

# finish_gate <exit status> <verdict>: name any rerun passes, log the verdict, print it last and exit.
finish_gate() {
  python3 - "$OUT" "$1" "$2" "$TEST_SCOPE" "$GATE_HEAD" "$GATE_CLEAN" "$((SECONDS - START))" <<'PY' || echo "$2"
import glob, json, os, re, subprocess, sys, time

sys.path.insert(0, "tools")
from load_slack import run_load, sample

out, status, verdict, scope, head, clean, seconds = sys.argv[1:]
suite_files = {}
for path in glob.glob("worker/test_*.py") + glob.glob("tools/test_*.py") + glob.glob("viewport/test_*.gd"):
    folder, _, rest = path.partition("/")
    stem = os.path.splitext(os.path.basename(rest))[0]
    if stem.startswith("test_"):
        stem = stem[len("test_"):]
    suite_files[f"{folder}-{stem}"] = path

def file_for_suite(suite):
    if suite in suite_files:
        return suite_files[suite]
    base = re.sub(r"-\d+$", "", suite)
    return suite_files.get(base)

def file_for_quick_section(section):
    candidate = f"viewport/tests/quick/{section}.gd"
    if os.path.isfile(candidate):
        return candidate
    if os.path.isfile("viewport/test_quick.gd"):
        return "viewport/test_quick.gd"
    return None

failed, failed_files, rerun = [], [], []
for name in ("quick.log", "full.log"):
    try:
        lines = open(os.path.join(out, name), encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        continue
    for line in lines:
        check = re.match(r"QUICK FAIL (\[[^]]*\] [^<\[{]*[^ <\[{])|(\[[\w-]+\] )(?:first run: )?(FAIL.*?(?=: |$)|exited .*)", line)
        if line.startswith("RERUN PASS: "):
            rerun.append(line[len("RERUN PASS: "):])
        elif check:
            failed.append((check[1] or check[2] + check[3])[:300])
            if check[1]:
                sec = re.match(r"\[([^]]+)\]", check[1])
                if sec:
                    fpath = file_for_quick_section(sec[1])
                    if fpath:
                        failed_files.append(fpath)
            elif check[2]:
                suite = check[2].strip()[1:-1]
                fpath = file_for_suite(suite)
                if fpath:
                    failed_files.append(fpath)
        else:
            other = re.match(r"QUICK FAIL.*|lane \d.*|\w+test exited .*|full: [\w ]+ failed(?= in )", line)
            if other:
                failed.append(other[0][:300])
            if line.startswith("features: "):
                for dnf in re.finditer(r"([\w-]+) did not finish", line):
                    fpath = file_for_suite(dnf[1])
                    if fpath:
                        failed_files.append(fpath)
rerun = list(dict.fromkeys(rerun))
failed_files = list(dict.fromkeys(failed_files))
if rerun:
    verdict += "; passed on rerun: " + ", ".join(rerun)
if status != "0" and failed_files:
    verdict += "; failed: " + ", ".join(failed_files)
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
start_load, slack = run_load()
load, slack_now = sample()
# Waits start from the run's start sample and stretch to the current load at expiry: show both when they differ.
verdict += f" (load_1m={load:.2f} test_slack={slack:.3f}" + (f", {slack_now:.3f} now)" if slack_now != slack else ")")
record = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "verdict": "pass" if status == "0" else "fail",
          "load_1m": load, "load_1m_at_start": start_load, "test_slack": slack,
          "line": verdict, "failed": list(dict.fromkeys(failed)), "failed_files": failed_files,
          "passed_on_rerun": rerun, "scope": scope,
          "head": head, "merging": git("rev-parse", "-q", "--verify", "MERGE_HEAD"), "clean": clean == "1",
          "branch": git("branch", "--show-current"), "seconds": int(seconds), "logs": out}
try:        # a sandbox may leave .git read-only: the verdict still stands
    with open(os.path.join(git("rev-parse", "--git-common-dir"), "napkin-gate-verdicts.jsonl"), "a",
              encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
except OSError as error:
    print(f"gate: verdict not logged ({error})", flush=True)
print(verdict)
PY
  exit "$1"
}

if [[ ${BASH_SOURCE[0]} != "$0" ]]; then return 0; fi

cd "$(git rev-parse --show-toplevel 2>/dev/null || echo "$(dirname "$0")/..")" || exit 2   # the checkout you run it in
# Only exit on the guard's refusal; an unavailable helper must not block tests.
python3 tools/job.py guard-checkout
[ $? -eq 1 ] && exit 1
set_test_tmpdir /tmp || exit 1
OUT=$(make_test_output gate) || exit 1
KNOWN=tests/known_failures.txt
START=$SECONDS
# Keep the complete child log and forward its progress as each line arrives.
run_logged() {
  local log=$1 line
  shift
  "$@" 2>&1 | tee "$log" | while IFS= read -r line; do
    case "$line" in "quick: "*|"full: "*) echo "$line" ;; esac
  done
  local statuses=("${PIPESTATUS[@]}")
  [ "${statuses[1]}" -eq 0 ] || return 1
  return "${statuses[0]}"
}
# H501: while the gate runs, job.py run holds back a coder's full test run (it reads this file: our pid).
GATE_MARK="$(git rev-parse --git-common-dir 2>/dev/null)/napkin-gate-running"
echo $$ > "$GATE_MARK" 2>/dev/null
trap 'rm -f "$GATE_MARK"' EXIT
export GATE_RERUN=1
resolve_test_scope "$@"
echo "$TEST_SCOPE_DESC"
GATE_HEAD=$(git rev-parse HEAD 2>/dev/null)
GATE_CLEAN=0
[ -z "$(git status --porcelain 2>/dev/null)" ] && GATE_CLEAN=1
resolve_gate_plan
QUICK_ARGS=()
[ "${GATE_FULL:-0}" = "1" ] && QUICK_ARGS=(--full-features)
NAPKIN_SCENARIO_DEEP="$GATE_DEEP" run_stage "gate: quick test" run_logged "$OUT/quick.log" tools/quicktest.sh "${QUICK_ARGS[@]}"
QRC=$?
if [ "$QRC" -eq 0 ] && [ -n "$GATE_HEAD" ]; then
  python3 tools/job.py record-test --commit "$GATE_HEAD" --clean "$GATE_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
fi
if [ "$TEST_SCOPE" = "tools" ] || [ "${GATE_FULL:-0}" != "1" ]; then
  FRC=0
else
  # A successful quick run already parsed every script and checked every feature. Reuse those checks.
  # After any quick failure, retain fulltest's independent parse and feature checks.
  FULL_ARGS=()
  if [ $QRC -eq 0 ] && grep -qE "^features:.*\| viewport: QUICK" "$OUT/quick.log" &&
     ! grep -v "first run: " "$OUT/quick.log" | grep -q "SCRIPT ERROR"; then FULL_ARGS=(--gate-ui-only); fi
  run_stage "gate: full test" run_logged "$OUT/full.log" tools/fulltest.sh "${FULL_ARGS[@]}"
  FRC=$?
fi
quick_fail_name() { sed -E 's/^QUICK FAIL (\[[^]]*\] [^<[{]*[^ <[{]).*/\1/; s/ +$//'; }
# A viewport check that failed while the machine was overloaded (one-minute load over twice the cores, past what
# the 4x test slack can absorb) runs once more: the viewport lanes again, after everything else. It passes only if
# it passes then (as T218 does for feature tests). On a calm machine nothing is rerun, so a real flake still fails.
# (2026-12-05: H299's gate failed on the save indicator at load 150 with slack sampled at 2.)
NCPU=$(sysctl -n hw.ncpu 2>/dev/null || echo 4)
OVERLOADED=$(grep -hE "^QUICK FAIL" "$OUT/quick.log" | awk -v lim=$((NCPU * 2)) \
  'match($0, /load_1m=[0-9.]+/) { if (substr($0, RSTART + 8, RLENGTH - 8) + 0 > lim) print }')
if [ -n "$OVERLOADED" ]; then
  echo "gate: $(echo "$OVERLOADED" | wc -l | tr -d ' ') viewport check(s) failed at a load over $((NCPU * 2)): running the viewport lanes once more"
  tools/quicktest.sh --viewport-only > "$OUT/quick-rerun.log" 2>&1
  while IFS= read -r line; do
    name=$(echo "$line" | quick_fail_name)
    grep -hE "^QUICK FAIL" "$OUT/quick-rerun.log" | quick_fail_name | grep -qxF "$name" ||
      echo "RERUN PASS: $name" >> "$OUT/quick.log"
  done <<< "$OVERLOADED"
fi
NEW=0; KNOWN_SEEN=0; RERUN_PASSED=0
while IFS= read -r line; do
  name=$(echo "$line" | quick_fail_name)
  grep -qxF "RERUN PASS: $name" "$OUT/quick.log" && { echo "passed on rerun: $name"; RERUN_PASSED=$((RERUN_PASSED + 1)); continue; }
  if [ -f "$KNOWN" ] && grep -vE '^\s*(#|$)' "$KNOWN" | sed -E 's/ *#.*//' | grep -qxF "$name"; then
    KNOWN_SEEN=$((KNOWN_SEEN + 1)); echo "known: $name"
  else
    NEW=$((NEW + 1)); echo "NEW FAILURE: $line"
  fi
done < <(grep -hE "^QUICK FAIL" "$OUT/quick.log")
# The feature tests (no window) must pass on their own: a known UI failure never excuses one of them.
FEAT=$(grep -E "^features:" "$OUT/quick.log" | tail -1 | sed "s/ | viewport:.*//")
if [ -z "$FEAT" ]; then NEW=$((NEW + 1)); echo "NEW FAILURE: the quick test printed no feature-test summary (see $OUT/quick.log)"
elif echo "$FEAT" | grep -qE " [1-9][0-9]* failed"; then NEW=$((NEW + 1)); echo "NEW FAILURE: feature tests: $(echo "$FEAT" | grep -oE "[A-Z ]+TESTS: [0-9]+ passed, [1-9][0-9]* failed" | tr '\n' ';')"; fi
grep -v "first run: " "$OUT/quick.log" | grep -qE "SCRIPT ERROR|did not finish" && { NEW=$((NEW + 1)); echo "NEW FAILURE: the quick test didn't finish cleanly (see $OUT/quick.log)"; }
[ $QRC -ne 0 ] && [ $NEW -eq 0 ] && [ $KNOWN_SEEN -eq 0 ] && [ $RERUN_PASSED -eq 0 ] && { NEW=1; echo "NEW FAILURE: the quick test failed without a QUICK FAIL line (see $OUT/quick.log)"; }
[ $FRC -ne 0 ] && grep -vE "^(SHOT|JOINTEST|REJECTTEST|SHELLTEST)" "$OUT/full.log" | tail -5
Q=$(grep -E "\| viewport: QUICK" "$OUT/quick.log" | sed -E 's/.*viewport: (QUICK [^(]*).*/\1/')
grep -qE "\| viewport: skipped \(no windows" "$OUT/quick.log" && Q="VIEWPORT LANES SKIPPED (no windows): run them on main later"
if [ "$TEST_SCOPE" = "tools" ]; then
  if [ $NEW -eq 0 ]; then
    finish_gate 0 "GATE PASS (scope tools): tools quick test passes; $((SECONDS - START)) s total (logs: $OUT)"
  fi
  finish_gate 1 "GATE FAIL (scope tools): $NEW new quick-test failure(s); $((SECONDS - START)) s total (logs: $OUT)"
fi
if [ $NEW -eq 0 ] && [ $FRC -eq 0 ]; then
  if [ "${GATE_FULL:-0}" = "1" ]; then
    finish_gate 0 "GATE PASS: full test passes; ${Q:-quick test}; $KNOWN_SEEN known failure(s); $((SECONDS - START)) s total (logs: $OUT)"
  fi
  finish_gate 0 "GATE PASS: day gate passes${GATE_WHAT:+ ($GATE_WHAT)}; ${Q:-quick test}; $KNOWN_SEEN known failure(s); $((SECONDS - START)) s total (logs: $OUT)"
fi
finish_gate 1 "GATE FAIL${GATE_WHAT:+ ($GATE_WHAT)}: $NEW new quick-test failure(s); full test $([ $FRC -eq 0 ] && echo passes || echo FAILS); $((SECONDS - START)) s total (logs: $OUT)"
