#!/bin/bash
# The merge gate (P118): by day it runs the quick test: parse, one small check for every bug we've met, and the tests the
# change itself added or changed. GATE_FULL=1 (the night) runs everything, reusing successful quick checks (T90). A failure passes only
# when tests/known_failures.txt lists it (each line: the check's name as the quick test prints it, then "# T<n>"
# naming the Work list item that fixes it). The full test must pass outright.
# A failed feature test runs once more by itself (tools/featuretest.sh): it passes only if it passes alone, and the
# verdict says "passed on rerun: <test>". Each verdict and failing check is appended to
# .git/napkin-gate-verdicts.jsonl, so flaky checks show up by count (T218).
# The fresh gate directory also gets verdict.txt (final line plus the starting HEAD and clean flag).
#   tools/gate.sh          exit 0 = GATE PASS
# The other test entry points source these helpers before running their own checks.
# in_lane: the machine's shared test lanes (tools/lanes.sh)
if [ -f "$(dirname "${BASH_SOURCE[0]}")/lanes.sh" ]; then . "$(dirname "${BASH_SOURCE[0]}")/lanes.sh"
else in_lane() { if [ "$1" = --started ]; then touch "$2"; shift 2; fi; [ "$1" = -- ] && shift; "$@"; }; fi   # a copy without lanes
# A Mac that dozes off stops a run's clocks and windows: stay awake until this script ends. One holder is enough for
# the run's children (job.py and the merge hold it the same way, comitatus's engine load_slack.py keep_awake).
keep_awake() {
  [ "$(uname)" = Darwin ] || return 0
  kill -0 "${NAPKIN_AWAKE:-x}" 2>/dev/null && return 0
  caffeinate -i -w $$ >/dev/null 2>&1 </dev/null &
  export NAPKIN_AWAKE=$!
  disown
}

# script_errors [log...]: each distinct SCRIPT ERROR once, with the place Godot prints on the line after it.
script_errors() {
  awk '
    function keep() { if (err == "") return; if (!(err in n)) order[++k] = err; n[err]++; err = "" }
    /SCRIPT ERROR/ { keep(); err = $0; next }
    err != "" { if (sub(/^[ \t]+at: /, "at: ")) err = err "  " $0; keep() }
    END { keep(); for (i = 1; i <= k; i++) print order[i] (n[order[i]] > 1 ? "  (" n[order[i]] " times)" : "") }' "$@"
}

# first_error <log>: a quick run's first error with the file it names, on one line: a script that doesn't parse, else a
# script error, else a traceback's last line (H866).
first_error() {
  awk '
    function say(s) { gsub(/[ \t]+/, " ", s); print substr(s, 1, 300); found = 1; exit }
    /first run: / { next }
    /^PARSE / { file = $0; next }
    file != "" { err = file " " $0; if ((getline place) > 0 && place ~ /at: /) err = err " " place; say(err) }
    /^HARNESS / { say($0) }
    /SCRIPT ERROR/ { err = $0; if ((getline place) > 0 && place ~ /at: /) err = err " " place; say(err) }
    /Traceback \(most recent/ { tb = 1; next }
    tb && /^(\[[^]]*\] )?[A-Za-z_.]*(Error|Exception|Exit|Interrupt)/ { say($0) }
    END { if (!found && file != "") print file }' "$1"
}

set_test_tmpdir() {
  # All test entry points come through here. Children inherit the run's single start sample.
  keep_awake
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
    # Deep save checks belong to the night run (GATE_DEEP_ALL=1, William 2026-12-17); a full gate runs them only when
    # a changed file is on the save/undo path (P116, tools/test_scope.py select).
    if [ "${GATE_DEEP_ALL:-0}" = "1" ]; then
      GATE_DEEP=1
    else
      GATE_DEEP=$(PYTHONDONTWRITEBYTECODE=1 python3 -c '
import json, subprocess, sys
out = subprocess.run([sys.executable, "tools/test_scope.py", "select"], capture_output=True, text=True).stdout
try:
    sel = json.loads(out)
except ValueError:
    sel = {}
print(0 if sel.get("deep") is False else 1)' 2>/dev/null)
      [ "$GATE_DEEP" = "0" ] || GATE_DEEP=1
    fi
    return 0
  fi
  [ "$TEST_SCOPE" = "tools" ] && return 0
  # the same plan quicktest.sh and featuretest.sh run (tools/test_scope.py day)
  local plan
  plan=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/test_scope.py day)
  GATE_WHAT="the bugs we've met + $(($(grep -cE "^(test|model|section) " <<< "$plan") - 2)) test(s) this change added or changed"
  grep -qx unsure <<< "$plan" && GATE_WHAT="the bugs we've met; git can't say what changed"
}

# A44: only migration, the compatibility reader and fixtures know the old sidecar suffix.
check_legacy_sidecars() {
  git grep --untracked --exclude-standard -nI -e '[.]napkin[.]json' -- \
    'worker/*.py' 'viewport/*.gd' 'tools/*.py' 'tools/*.sh' \
    ':!worker/journal_file.py' ':!worker/scenario/*' \
    ':!viewport/tests/*' ':!*/test_*.py' ':!viewport/test_*.gd'
  case $? in
    1) return 0 ;;
    0) echo "A44: read the journal from the model instead of a legacy sidecar" ;;
    *) echo "Could not check for legacy sidecars" ;;
  esac
  return 1
}

# slow_groups: before the verdict, each slow group the gate ran (over GATE_SLOW_S seconds, default 30), how long it
# took and which changed files brought it in (H832), so we can see what to focus next.
slow_groups() {
  PYTHONDONTWRITEBYTECODE=1 python3 - "$OUT" "${GATE_SLOW_S:-30}" <<'PY' 2>/dev/null
import json, os, re, subprocess, sys

out, slow = sys.argv[1], float(sys.argv[2])
text = ""
for name in ("quick.log", "full.log"):
    try:
        text += open(os.path.join(out, name), encoding="utf-8", errors="replace").read()
    except OSError:
        pass
try:
    sel = json.loads(subprocess.run([sys.executable, "tools/test_scope.py", "select"], capture_output=True, text=True).stdout)
except ValueError:
    sel = {}
why = sel.get("why") or {}
day = os.environ.get("GATE_FULL") != "1"
files = {}
for path in [f"{d}/{n}" for d in ("worker", "tools", "viewport") if os.path.isdir(d) for n in os.listdir(d)]:
    stem = os.path.splitext(os.path.basename(path))[0]
    if stem.startswith("test_"):
        files[f"{path.split('/')[0]}-{stem[5:]}"] = path
groups = {}
for name, secs in re.findall(r"^TIMING feature ([\w-]+): (\d+) s", text, re.M):
    path = files.get(name) or files.get(re.sub(r"-\d+$", "", name)) or name
    groups.setdefault(path, []).append(int(secs))
lanes = [float(s) for s in re.findall(r"^TIMING quick lane \d+: ([\d.]+) s", text, re.M)]
rows = []
for path, times in groups.items():
    if day:
        brought = "every merge" if path == "worker/test_bugs_we_met.py" else "this change added or changed it"
    elif path in why:
        brought = ", ".join(why[path][:4]) + (f" and {len(why[path]) - 4} more" if len(why[path]) > 4 else "")
    else:
        brought = "the full gate"
    lane_note = f" in {len(times)} lanes, {sum(times)} s in all" if len(times) > 1 else ""
    rows.append((max(times), f"{path}: {max(times)} s{lane_note} <- {brought}"))
if lanes:
    rows.append((max(lanes), f"viewport windows: {max(lanes):.0f} s ({len(lanes)} lanes) <- every app change"))
for longest, line in sorted(rows, reverse=True):
    if longest >= slow:
        print("gate: slow: " + line)
PY
}

# finish_gate <exit status> <verdict>: name any rerun passes, log the verdict, print it last and exit.
finish_gate() {
  local verdict
  slow_groups
  verdict=$(python3 - "$OUT" "$1" "$2" "$TEST_SCOPE" "$GATE_HEAD" "$GATE_CLEAN" "$((SECONDS - START))" <<'PY'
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
    for path in sorted(glob.glob("viewport/tests/quick/*.gd")):   # a check names its model (_fresh), not its file
        with open(path, encoding="utf-8", errors="replace") as handle:
            if f'"{section}"' in handle.read():
                return path
    if os.path.isfile("viewport/test_quick.gd"):
        return "viewport/test_quick.gd"
    return None

failed, failed_files, rerun, again = [], [], [], []
for name in ("quick.log", "full.log"):
    try:
        lines = open(os.path.join(out, name), encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        continue
    for line in lines:
        check = re.match(r"QUICK FAIL (\[[^]]*\] [^<\[{]*[^ <\[{])|(\[[\w-]+\] )(?:first run: )?(FAIL.*?(?=: |$)|exited .*)", line)
        if line.startswith("RERUN PASS: "):
            rerun.append(line[len("RERUN PASS: "):])
        elif line.startswith("RERUN FAIL: "):
            again.append(line[len("RERUN FAIL: "):])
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
            other = re.match(r"QUICK FAIL.*|lane \d(?!.*: QUICK section ).*|\w+test exited .*|full: [\w ]+ failed(?= in )", line)
            if other:
                failed.append(other[0][:300])
            if line.startswith("features: "):
                for dnf in re.finditer(r"([\w-]+) did not finish", line):
                    fpath = file_for_suite(dnf[1])
                    if fpath:
                        failed_files.append(fpath)
rerun = list(dict.fromkeys(rerun))
again = list(dict.fromkeys(again))
failed_files = list(dict.fromkeys(failed_files))
if rerun:
    verdict += "; passed on rerun: " + ", ".join(rerun)
if again:   # integrate.py reads these words: the gate already ran what failed a second time (H832)
    verdict += "; failed again alone: " + ", ".join(again)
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
          "passed_on_rerun": rerun, "failed_again_alone": again, "scope": scope,
          "head": head, "merging": git("rev-parse", "-q", "--verify", "MERGE_HEAD"), "clean": clean == "1",
          "branch": git("branch", "--show-current"), "seconds": int(seconds), "logs": out}
try:        # a sandbox may leave .git read-only: the verdict still stands
    with open(os.path.join(git("rev-parse", "--git-common-dir"), "napkin-gate-verdicts.jsonl"), "a",
              encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
except OSError as error:
    print(f"gate: verdict not logged ({error})", file=sys.stderr)
print(verdict)
PY
  ) || verdict=$2
  # Publish only a complete line, even when the shared JSONL log is unavailable.
  verdict=${verdict//$'\n'/ }
  printf '%s head=%s clean=%s\n' "$verdict" "${GATE_HEAD:-unknown}" "$GATE_CLEAN" > "$OUT/verdict.tmp" &&
    mv "$OUT/verdict.tmp" "$OUT/verdict.txt" || echo "gate: could not save $OUT/verdict.txt" >&2
  printf '%s\n' "$verdict"
  exit "$1"
}

if [[ ${BASH_SOURCE[0]} != "$0" ]]; then return 0; fi

cd "$(git rev-parse --show-toplevel 2>/dev/null || echo "$(dirname "$0")/..")" || exit 2   # the checkout you run it in
# Only exit on the guard's refusal; an unavailable helper must not block tests.
ORG_JOB=""   # the organization's job tool (comitatus's engine, T330), when $COMITATUS names it
[ -n "${COMITATUS:-}" ] && [ -f "$COMITATUS/09_Tools/engine/job.py" ] && ORG_JOB="$COMITATUS/09_Tools/engine/job.py"
[ -z "$ORG_JOB" ] || python3 "$ORG_JOB" guard-checkout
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
GATE_HEAD=$(git rev-parse --verify HEAD 2>/dev/null)
GATE_CLEAN=0
[ -z "$(git status --porcelain 2>/dev/null)" ] && GATE_CLEAN=1
check_legacy_sidecars > "$OUT/sidecars.log" 2>&1 || {
  cat "$OUT/sidecars.log"
  finish_gate 1 "GATE FAIL: legacy sidecar check (logs: $OUT)"
}
resolve_gate_plan
QUICK_ARGS=()
[ "${GATE_FULL:-0}" = "1" ] && QUICK_ARGS=(--full-features)
NAPKIN_SCENARIO_DEEP="$GATE_DEEP" run_stage "gate: quick test" run_logged "$OUT/quick.log" tools/quicktest.sh "${QUICK_ARGS[@]}"
QRC=$?
if [ "$QRC" -eq 0 ] && [ -n "$GATE_HEAD" ]; then
  [ -z "$ORG_JOB" ] || python3 "$ORG_JOB" record-test --commit "$GATE_HEAD" --clean "$GATE_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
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
is_known() { [ -f "$KNOWN" ] && grep -vE '^\s*(#|$)' "$KNOWN" | sed -E 's/ *#.*//' | grep -qxF "$1"; }
# section_of '<[name] check>': the quick section file a failed check ran in (its _fresh name, or the file's own name).
section_of() {
  local sec=${1#\[}; sec=${sec%%\]*}; sec=${sec%%:*}
  [ -n "$sec" ] && [ "$sec" != "$1" ] || return 1
  if [ -f "viewport/tests/quick/$sec.gd" ]; then echo "$sec"; return 0; fi
  sec=$(grep -lF "\"$sec\"" viewport/tests/quick/*.gd 2>/dev/null | head -1)
  [ -n "$sec" ] && basename "$sec" .gd
}
# H832: when only window checks failed, and few of them (GATE_RERUN_CHECKS, default 3), each one's section runs again
# alone, whatever the load. A check passes only if it passes then; one that fails again fails the gate, and the
# verdict says "failed again alone" so the merge doesn't run the whole gate again. The verdict names every rerun.
rerun_window_checks() {
  local names=() line name sec secs=() feat
  while IFS= read -r line; do
    name=$(echo "$line" | quick_fail_name)
    is_known "$name" || names+=("$name")
  done < <(grep -hE "^QUICK FAIL" "$OUT/quick.log")
  [ "${#names[@]}" -gt 0 ] && [ "${#names[@]}" -le "${GATE_RERUN_CHECKS:-3}" ] && [ "$FRC" -eq 0 ] || return 1
  feat=$(grep -E "^features:" "$OUT/quick.log" | tail -1 | sed "s/ | viewport:.*//")
  [ -n "$feat" ] && ! echo "$feat" | grep -qE " [1-9][0-9]* failed| did not finish" || return 1
  grep -v "first run: " "$OUT/quick.log" | grep -qE "SCRIPT ERROR|did not finish" && return 1
  for name in "${names[@]}"; do
    sec=$(section_of "$name") || return 1
    [[ " ${secs[*]:-} " == *" $sec "* ]] || secs+=("$sec")
  done
  echo "gate: ${#names[@]} window check(s) failed, nothing else: running their section(s) again alone: ${secs[*]}"
  for sec in "${secs[@]}"; do
    tools/quicktest.sh --viewport-only --section "$sec" > "$OUT/rerun-$sec.log" 2>&1
  done
  for name in "${names[@]}"; do
    sec=$(section_of "$name")
    if grep -qE "viewport: QUICK [0-9]+ passed" "$OUT/rerun-$sec.log" &&
       ! grep -E "^QUICK FAIL" "$OUT/rerun-$sec.log" | quick_fail_name | grep -qxF "$name" &&
       ! grep -q "SCRIPT ERROR" "$OUT/rerun-$sec.log"; then
      echo "RERUN PASS: $name" >> "$OUT/quick.log"
    else
      echo "RERUN FAIL: $name" >> "$OUT/quick.log"
      echo "gate: failed again alone: $name (log: $OUT/rerun-$sec.log)"
    fi
  done
  return 0
}
# A viewport check that failed while the machine was overloaded (one-minute load over twice the cores, past what
# the 4x test slack can absorb) runs once more: the viewport lanes again, after everything else. It passes only if
# it passes then (as T218 does for feature tests). On a calm machine nothing is rerun, so a real flake still fails.
# (2026-12-05: H299's gate failed on the save indicator at load 150 with slack sampled at 2.)
NCPU=$(sysctl -n hw.ncpu 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
OVERLOADED=$(grep -hE "^QUICK FAIL" "$OUT/quick.log" | awk -v lim=$((NCPU * 2)) \
  'match($0, /load_1m=[0-9.]+/) { if (substr($0, RSTART + 8, RLENGTH - 8) + 0 > lim) print }')
if [ "$TEST_SCOPE" != "tools" ] && rerun_window_checks; then
  :
elif [ -n "$OVERLOADED" ]; then
  echo "gate: $(echo "$OVERLOADED" | wc -l | tr -d ' ') viewport check(s) failed at a load over $((NCPU * 2)): running the viewport lanes once more"
  RERUN_ARGS=(--viewport-only)
  [ "${GATE_FULL:-0}" = "1" ] || RERUN_ARGS+=(--day)
  tools/quicktest.sh "${RERUN_ARGS[@]}" > "$OUT/quick-rerun.log" 2>&1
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
  if is_known "$name"; then
    KNOWN_SEEN=$((KNOWN_SEEN + 1)); echo "known: $name"
  else
    NEW=$((NEW + 1)); echo "NEW FAILURE: $line"
  fi
done < <(grep -hE "^QUICK FAIL" "$OUT/quick.log")
# The feature tests (no window) must pass on their own: a known UI failure never excuses one of them.
FEAT=$(grep -E "^features:" "$OUT/quick.log" | tail -1 | sed "s/ | viewport:.*//")
if [ -z "$FEAT" ]; then NEW=$((NEW + 1)); WHY=$(first_error "$OUT/quick.log")
  echo "NEW FAILURE: ${WHY:+$WHY: }the quick test printed no feature-test summary (see $OUT/quick.log)"
elif echo "$FEAT" | grep -qE " [1-9][0-9]* failed"; then NEW=$((NEW + 1)); echo "NEW FAILURE: feature tests: $(echo "$FEAT" | grep -oE "[A-Z][A-Z _-]* TESTS: [0-9]+ passed, [1-9][0-9]* failed" | tr '\n' ';')"; fi
# With no summary the same error was named just above: one cause, one failure.
[ -n "$FEAT" ] && grep -v "first run: " "$OUT/quick.log" | grep -qE "SCRIPT ERROR|did not finish" && { NEW=$((NEW + 1)); WHY=$(first_error "$OUT/quick.log")
  echo "NEW FAILURE: ${WHY:+$WHY: }the quick test didn't finish cleanly (see $OUT/quick.log)"
  grep -v "first run: " "$OUT/quick.log" | script_errors; }
[ $QRC -ne 0 ] && [ $NEW -eq 0 ] && [ $KNOWN_SEEN -eq 0 ] && [ $RERUN_PASSED -eq 0 ] && { NEW=1; echo "NEW FAILURE: the quick test failed without a QUICK FAIL line (see $OUT/quick.log)"; }
[ $NEW -gt 0 ] && grep -hE "^run only this again: " "$OUT/quick.log" | sort -u
# Which suite differs comes well before the last lines, and the night run keeps nothing else (H795).
[ $FRC -ne 0 ] && grep -E "^[a-z]+test +(DIFFERENT|MISSING)" "$OUT/full.log"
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
  finish_gate 0 "GATE PASS: day gate passes${GATE_WHAT:+ ($GATE_WHAT; full test not run)}; ${Q:-quick test}; $KNOWN_SEEN known failure(s); $((SECONDS - START)) s total (logs: $OUT)"
fi
finish_gate 1 "GATE FAIL${GATE_WHAT:+ ($GATE_WHAT)}: $NEW new quick-test failure(s); full test $([ $FRC -eq 0 ] && echo passes || echo FAILS); $((SECONDS - START)) s total (logs: $OUT)"
