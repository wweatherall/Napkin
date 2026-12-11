#!/bin/bash
# Feature tests (~34 s): everything that checks Napkin's answers with no window, all side by side. The script
# finds them itself (T95): every worker/test_*.py, tools/test_*.py and viewport/test_*.gd, run the way its folder
# says (worker: freecadcmd; tools: python3; viewport: Godot headless) unless one of the file's first five lines says
# `runner: freecadcmd|python3|godot|none` (none: a helper, or a test run elsewhere). Each prints one summary line,
# "<NAME> TESTS: N passed, M failed"; a file that prints none fails, by name. Run them while building a feature,
# before its tool exists. The quick test asks for the dense set and affected tests.
#   tools/featuretest.sh [--tools-only] [outdir]  exit status 0 = all passed; prints one summary line
#   tools/featuretest.sh [--tools-only] --list    what it found and how it runs each, without running them
#   tools/featuretest.sh --dense [--list] [outdir]    dense set plus tests covering changed files
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
GD=/Applications/Godot.app/Contents/MacOS/Godot
TAG='^[A-Z][A-Z -]* TESTS: [0-9]+ passed, [0-9]+ failed'
if [ -f "$(dirname "${BASH_SOURCE[0]}")/lanes.sh" ]; then . "$(dirname "${BASH_SOURCE[0]}")/lanes.sh"
else in_lane() { if [ "$1" = --started ]; then touch "$2"; shift 2; fi; [ "$1" = -- ] && shift; "$@"; }; fi   # a copy without lanes

test_runner_for() {
  local f=$1 runner dir base
  runner=$(head -5 "$f" | grep -oE 'runner: *[a-z0-9]+' | head -1 | sed 's/runner: *//')
  if [ -z "$runner" ]; then
    case "$f" in worker/*) runner=freecadcmd;; tools/*) runner=python3;; viewport/*) runner=godot;; *) runner=python3;; esac
  fi
  dir=${f%%/*}; base=$(basename "$f"); base=${base#test_}
  TEST_NAME="$dir-${base%.*}"
  TEST_RUNNER=$runner
  case "$runner" in
    none) TEST_CMD="";;
    freecadcmd) TEST_CMD="$FC $f";;
    python3) TEST_CMD="python3 $f";;
    godot) TEST_CMD="$GD --headless --path viewport --script res://${f#viewport/}";;
    *) TEST_CMD="false unknown-runner-$runner";;
  esac
}

# A test with no new output for FEATURE_IDLE_LIMIT s (once it has its lane) is stopped and named (H474). 300 s: the
# slowest test goes ~60 s between lines, and H468's hang printed nothing for 3 hours; times the load slack like Godot's.
# lanes.py reads the two variables, so no fallback in_lane has to know about them.
idle_env() {
  export NAPKIN_IDLE_LOG="$OUT/$NAME_NOW.log"
  NAPKIN_IDLE_LIMIT=${FEATURE_IDLE_LIMIT:-$(awk -v s="${TEST_SLACK:-1}" 'BEGIN { printf "%d", 300 * (s < 1 ? 1 : s) }')}
  export NAPKIN_IDLE_LIMIT
}

run_test_command() {
  idle_env
  if [ "$1" = "$FC" ]; then
    shift
    in_lane -- "$FC" -u "$TESTDIR/user.cfg" -s "$TESTDIR/system.cfg" "$@"
  elif [ "$1" = "$GD" ]; then
    shift
    # Godot resolves relative log paths after changing directory for --path.
    local log_dir
    log_dir=$(cd "$TESTDIR" && pwd -P) || return 1
    # Headless Godot never exits after a runtime script error, so a test that hangs is stopped: 120 s (the slowest
    # takes ~16 s) times the load slack, which gate.sh sets from the machine's load (H294).
    local limit pid watch rc
    limit=${GODOT_TEST_LIMIT:-$(awk -v s="${TEST_SLACK:-1}" 'BEGIN { printf "%d", 120 * (s < 1 ? 1 : s) }')}
    rm -f "$log_dir/lane.started"
    in_lane --started "$log_dir/lane.started" -- "$GD" --log-file "$log_dir/engine.log" "$@" &
    pid=$!
    # polls each second, so it ends with Godot and leaves no sleep holding the output open; the limit counts from
    # when the test has its lane (tools/lanes.sh)
    ( until [ -e "$log_dir/lane.started" ]; do kill -0 "$pid" 2>/dev/null || exit 0; sleep 1; done
      for ((n = 0; n < limit; n++)); do sleep 1; kill -0 "$pid" 2>/dev/null || exit 0; done
      echo "FAIL stopped after $limit s (load slack ${TEST_SLACK:-1}): Godot never finished; look for SCRIPT ERROR above"
      kill "$pid" 2>/dev/null; sleep 2; kill -9 "$pid" 2>/dev/null ) &
    watch=$!
    wait "$pid"; rc=$?
    wait "$watch" 2>/dev/null
    return "$rc"
  else
    in_lane -- "$@"
  fi
}

dense_plan() {
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tools python3 - <<'PY'
import json
from pathlib import Path
from test_scope import changed_files, is_tools_file, is_viewport_gd


def load(name):
    return json.loads(Path("tests", name + ".json").read_text())


try:
    dense = load("dense_set")
    files = set(dense["files"])
    lanes = dense["lanes"]
    if type(lanes) is not int or lanes < 1:
        raise ValueError("invalid scenario lane count")
    if not all(Path("worker/scenario", model).is_file() for model in dense["models"]):
        raise ValueError("a dense scenario model is missing")
    inventory = load("test_inventory")
    coverage = load("test_coverage")
    tests = {entry["file"] for entry in inventory["files"] if entry["suite"] != "viewport-quick"}
    by_file = {path: {path} for path in tests}
    for entry in coverage["files"]:
        for function in entry["functions"]:
            source, _, _ = function.partition(":")
            by_file.setdefault(source, set()).add(entry["file"])
    by_file["tests/scenario_fixture.json"] = {"worker/test_scenario.py"}
    changed = changed_files(".")
    if changed is None:
        raise ValueError("changed files could not be determined")
    # Workflow files need no app test (G15): only the mapped ones bring their tests along.
    # A new worker/<stem>.py with no coverage mapping yet brings worker/test_<stem>.py
    # and any worker/scenario/*<stem>*.py instead of falling back to the full suite.
    for source in changed:
        if source in by_file:
            continue
        p = Path(source)
        if p.parent == Path("worker") and p.suffix == ".py":
            if p.name.startswith("test_") and p.is_file():
                by_file[source] = {source}
            elif not p.name.startswith("test_"):
                matched = set()
                test_file = Path("worker") / f"test_{p.stem}.py"
                if test_file.is_file():
                    matched.add(test_file.as_posix())
                if any(Path("worker/scenario").glob(f"*{p.stem}*.py")):
                    matched.add("worker/test_scenario.py")
                if matched:
                    by_file[source] = matched
        elif p.parent == Path("worker/scenario") and p.suffix == ".py" and p.is_file():
            by_file[source] = {"worker/test_scenario.py"}
    viewport_tests = {p.as_posix() for p in Path(".").glob("viewport/test_*.gd")}
    for source in changed:
        if source not in by_file and is_viewport_gd(source) and viewport_tests:
            by_file[source] = viewport_tests
    unknown = {path for path in set(changed).difference(by_file) if not is_tools_file(path)}
    if unknown:
        raise ValueError("no coverage mapping for " + ", ".join(sorted(unknown)))
    for source in changed:
        files.update(by_file.get(source, ()))
    if any(not Path(path).is_file() for path in files):
        raise ValueError("a selected feature test is missing")
    print(f"dense {lanes}")
    print("\n".join(sorted(files)))
except (OSError, KeyError, TypeError, ValueError) as error:
    print(f"full ({error})")
PY
}

# run_feature_test <name> <testdir> <command...>: one test, its log, exit status and time under $OUT
run_feature_test() {
  local name=$1 dir=$2 start=$SECONDS rc
  shift 2
  NAME_NOW=$name TESTDIR="$dir" run_test_command "$@" > "$OUT/$name.log" 2>&1; rc=$?
  echo "TIMING feature $name: $((SECONDS - start)) s" > "$OUT/$name.time"
  echo "$rc" > "$OUT/$name.rc"
  return "$rc"
}

feature_passed() {   # a summary of 0 failed, exit status 0 and no Godot script error (H467, from H436/H437)
  grep -E "$TAG" "$OUT/$1.log" | head -1 | grep -q " 0 failed" && [ "$(cat "$OUT/$1.rc" 2>/dev/null)" = 0 ] &&
    ! grep -q "SCRIPT ERROR" "$OUT/$1.log"
}

if [[ ${BASH_SOURCE[0]} != "$0" ]]; then return 0; fi

cd "$(dirname "$0")/.."
# Set by the gate; not passed on, so a test that runs this script on fixtures sees none of it.
RERUN=${GATE_RERUN:-0}; unset GATE_RERUN

TOOLS_ONLY=0
DENSE=0
LIST=0
OUT=""
for arg in "$@"; do
  case "$arg" in
    --tools-only) TOOLS_ONLY=1 ;;
    --dense) DENSE=1 ;;
    --list) LIST=1 ;;
    *) [ -z "$OUT" ] && OUT=$arg ;;
  esac
done

SCENARIO_LANES=0
if [ "$DENSE" -eq 1 ] && [ "$TOOLS_ONLY" -eq 0 ]; then
  PLAN=$(dense_plan) || PLAN="full (could not read the dense test plan)"
  PLAN_MODE=${PLAN%%$'\n'*}
  if [[ "$PLAN_MODE" == dense\ * ]]; then
    SCENARIO_LANES=${PLAN_MODE#dense }
    SELECTED=$'\n'$PLAN$'\n'
    echo "features mode: dense ($SCENARIO_LANES scenario lanes plus affected tests)"
  else
    echo "features mode: $PLAN_MODE"
  fi
fi

# name | command, one per selected test file or scenario lane
TESTS=()
for f in worker/test_*.py tools/test_*.py viewport/test_*.gd; do
  [ -f "$f" ] || continue
  [ "$TOOLS_ONLY" -eq 1 ] && [[ "$f" != tools/* ]] && continue
  if [ "$SCENARIO_LANES" -gt 0 ] && [ "$f" != worker/test_scenario.py ] &&
     [[ "$SELECTED" != *$'\n'"$f"$'\n'* ]]; then continue; fi
  test_runner_for "$f"
  [ -z "$TEST_CMD" ] && continue
  if [ "$SCENARIO_LANES" -gt 0 ] && [ "$f" = worker/test_scenario.py ]; then
    SCENARIO_ARGS=--dense
    if [[ "$SELECTED" == *$'\n'"$f"$'\n'* ]]; then
      SCENARIO_ARGS=
      echo "features mode: running all scenario models (affected)"
    fi
    for ((lane=1; lane<=SCENARIO_LANES; lane++)); do
      TESTS+=("$TEST_NAME-$lane|$TEST_CMD -- --lane $lane/$SCENARIO_LANES $SCENARIO_ARGS")
    done
    continue
  fi
  TESTS+=("$TEST_NAME|$TEST_CMD")
done

if [ "$LIST" -eq 1 ]; then
  for t in "${TESTS[@]}"; do
    IFS='|' read -r name cmd <<< "$t"
    if [[ "$cmd" == "$FC "* ]]; then
      printf '%-26s %s -u "$TESTDIR/user.cfg" -s "$TESTDIR/system.cfg" %s\n' "$name" "$FC" "${cmd#"$FC "}"
    elif [[ "$cmd" == "$GD "* ]]; then
      printf '%-26s %s --log-file "$TESTDIR/engine.log" %s\n' "$name" "$GD" "${cmd#"$GD "}"
    else
      printf '%-26s %s\n' "$name" "$cmd"
    fi
  done
  exit 0
fi

. tools/gate.sh || exit 1
set_test_tmpdir || exit 1
if [ -z "$OUT" ]; then OUT=$(make_test_output feature) || exit 1; fi
mkdir -p "$OUT" && touch "$OUT/.metadata_never_index" || exit 1
OUT_PARENT=$(cd "$(dirname "$OUT")" && pwd -P)
TMP_REAL=$(cd "$TEST_TMPDIR" && pwd -P)
if [ "$OUT_PARENT" = "$TMP_REAL" ]; then
  export GIT_CEILING_DIRECTORIES="$OUT_PARENT"
else
  export GIT_CEILING_DIRECTORIES="$OUT_PARENT:$TMP_REAL"
fi
if [ -z "${FEATURE_JOBS:-}" ]; then
  NCPUS=$(sysctl -n hw.ncpu 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
  FEATURE_JOBS=$((NCPUS > 2 ? NCPUS - 2 : 1))
fi
[ "$FEATURE_JOBS" -ge 1 ] 2>/dev/null || FEATURE_JOBS=1
renice +10 $$ >/dev/null 2>&1 || true

PIDS=()
ACTIVE=()
wait_for_slot() {
  while [ "${#ACTIVE[@]}" -ge "$FEATURE_JOBS" ]; do
    local next=() p
    for p in "${ACTIVE[@]}"; do
      if kill -0 "$p" 2>/dev/null; then
        next+=("$p")
      else
        wait "$p" 2>/dev/null
      fi
    done
    ACTIVE=("${next[@]}")
    [ "${#ACTIVE[@]}" -ge "$FEATURE_JOBS" ] && sleep 0.05
  done
}
for t in "${TESTS[@]}"; do
  IFS='|' read -r name cmd <<< "$t"
  mkdir -p "$OUT/$name" || exit 1
  wait_for_slot
  run_feature_test "$name" "$OUT/$name" $cmd &
  PIDS+=($!)
  ACTIVE+=($!)
done
wait "${PIDS[@]}"
# Under the gate, a failed test runs once more by itself, after the others: it passes only if it passes alone (T218).
# The first run's FAIL lines stay in the output, marked, for the gate's log of failing checks.
if [ "$RERUN" = 1 ]; then
  for t in "${TESTS[@]}"; do
    IFS='|' read -r name cmd <<< "$t"
    feature_passed "$name" && continue
    if grep -qE "^FAIL" "$OUT/$name.log"; then
      grep -E "^FAIL" "$OUT/$name.log" | sed "s/^/[$name] first run: /"
    else
      echo "[$name] first run: FAIL (no FAIL line; exit $(cat "$OUT/$name.rc" 2>/dev/null || echo "?"))"
    fi
    cp "$OUT/$name.log" "$OUT/$name.first.log"
    mkdir -p "$OUT/$name.rerun" || exit 1
    run_feature_test "$name" "$OUT/$name.rerun" $cmd
    feature_passed "$name" && echo "RERUN PASS: $name"
  done
fi
OK=1; LINE=""
for t in "${TESTS[@]}"; do
  IFS='|' read -r name _ <<< "$t"
  cat "$OUT/$name.time"
  grep -E "^FAIL" "$OUT/$name.log" | sed "s/^/[$name] /"
  s=$(grep -E "$TAG" "$OUT/$name.log" | head -1)
  LINE="$LINE${s:-$name did not finish} | "
  echo "$s" | grep -q " 0 failed" || OK=0
  rc=$(cat "$OUT/$name.rc" 2>/dev/null || echo "?")   # a summary of 0 failed still fails on a non-zero exit
  [ "$rc" = 0 ] || { OK=0; echo "[$name] exited $rc"; }
  # Godot exits 0 after a runtime script error that skipped checks, so its summary can read 0 failed (H436, H437)
  if grep -q "SCRIPT ERROR" "$OUT/$name.log"; then
    OK=0; echo "[$name] $(grep -c "SCRIPT ERROR" "$OUT/$name.log") script error(s):"; grep -m3 -A1 "SCRIPT ERROR" "$OUT/$name.log" | sed "s/^/[$name]   /"
  fi
done
echo "features: ${LINE% | }  (logs: $OUT)"
[ $OK = 1 ]
