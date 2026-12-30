#!/bin/bash
# Feature tests (~34 s): everything that checks Napkin's answers with no window, all side by side. The script
# finds them itself (T95): every worker/test_*.py, tools/test_*.py and viewport/test_*.gd, run the way its folder
# says (worker: freecadcmd; tools: python3; viewport: Godot headless) unless one of the file's first five lines says
# `runner: freecadcmd|python3|godot|none` (none: a helper, or a test run elsewhere). Each prints one summary line,
# "<NAME> TESTS: N passed, M failed"; a file that prints none fails, by name. Run them while building a feature,
# before its tool exists. The quick test and the day merge ask for the day's tests (--day).
#   tools/featuretest.sh [--tools-only] [outdir]         merge set + change-selected tests (tests/merge_set.json, H901)
#   tools/featuretest.sh --full [outdir]                 every suite and every scenario model (also GATE_FULL=1)
#   tools/featuretest.sh [--tools-only] [--full] --list  what it found and how it runs each, without running them
#   tools/featuretest.sh --day [--list] [outdir]         the bugs we've met, and the tests selected for this change
#                                                        (tools/test_scope.py day, P118)
# When every scenario model runs, the scenario is split into
# SCENARIO_FULL_LANES processes (default twice FEATURE_JOBS) and they start first, the longest work (T-gate probe,
# 2026-12-17: one deep scenario process was 707 s of a 736 s feature run; in lanes the run is about 290 s on 4 cores).
if [ -f "$(dirname "${BASH_SOURCE[0]}")/find_programs.sh" ]; then . "$(dirname "${BASH_SOURCE[0]}")/find_programs.sh"
else FC=${NAPKIN_FREECAD:-/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd}; GD=${NAPKIN_GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}; fi   # a copy without it
TAG='^[A-Z][A-Z _-]* TESTS: [0-9]+ passed, [0-9]+ failed'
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

# On Linux FreeCAD's progress meter ("(4 %)" with no line end) lands in the log between a test's own lines, so a line
# no longer starts with FAIL or its summary. A big C output buffer holds the meter back until FreeCAD exits; Python's
# lines go straight out. Set in the environment, so a FreeCAD that a test starts has it too.
hold_progress_meter() {
  [ "$(uname)" = Linux ] && command -v stdbuf >/dev/null || return 0
  local setting
  while IFS= read -r setting; do export "${setting?}"; done < <(stdbuf -o64M env | grep -E '^(LD_PRELOAD|_STDBUF_O)=')
}

run_test_command() {
  idle_env
  [ "$1" = "$GD" ] || hold_progress_meter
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
    if [ -f "${NAPKIN_LANES_PY:-}" ] && [ "${TEST_LANES:-6}" != 0 ]; then
      python3 "$NAPKIN_LANES_PY" run --started "$log_dir/lane.started" -- "$GD" --log-file "$log_dir/engine.log" "$@" &
    else
      touch "$log_dir/lane.started"
      "$GD" --log-file "$log_dir/engine.log" "$@" &
    fi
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

# run_feature_test <name> <testdir> <command...>: one test, its log, exit status and time under $OUT
run_feature_test() {
  local name=$1 dir=$2 start=$SECONDS rc
  shift 2
  # Added coverage gets a wall-clock budget even if it keeps printing. The lane
  # starts the clock when it has a slot and applies the usual load allowance.
  local limit=""
  if [ "$DAY" = 1 ]; then
    if [[ "$name" = worker-scenario* ]]; then
      limit=300
    elif [[ "$SELECTED" = *$'\n'"extra ${name%%-*}/test_${name#*-}."* ]]; then
      limit=120
    fi
  fi
  NAPKIN_DAY_LIMIT=$limit NAME_NOW=$name TESTDIR="$dir" run_test_command "$@" > "$OUT/$name.log" 2>&1; rc=$?
  echo "TIMING feature $name: $((SECONDS - start)) s" > "$OUT/$name.time"
  echo "$rc" > "$OUT/$name.rc"
  return "$rc"
}

feature_passed() {   # a summary of 0 failed, exit status 0 and no Godot script error (H467, from H436/H437)
  grep -E "$TAG" "$OUT/$1.log" | head -1 | grep -q " 0 failed" && [ "$(cat "$OUT/$1.rc" 2>/dev/null)" = 0 ] &&
    ! grep -q "SCRIPT ERROR" "$OUT/$1.log"
}

# The gate ignores first-run script errors only when every line carries the first-run prefix.
report_feature_failure() {
  local name=$1 phase=$2 log="$OUT/$1.log" rc
  rc=$(cat "$OUT/$name.rc" 2>/dev/null || echo "?")
  {
    local has_fail=0 script_error=0
    grep -E "^FAIL" "$log" && has_fail=1
    grep -q "SCRIPT ERROR" "$log" && script_error=1
    if [ "$has_fail" = 0 ]; then
      if [ ! -s "$log" ]; then echo "FAIL (no output)"
      elif [ "$script_error" = 1 ]; then echo "FAIL (script error)"
      elif ! grep -qE "$TAG" "$log"; then echo "FAIL (missing test summary)"
      else echo "FAIL (no FAIL line; exit $rc)"; fi
    fi
    if [ "$script_error" = 1 ]; then
      script_errors "$log" | cut -c1-400
    elif [ "$has_fail" = 0 ] || grep -q "^FAIL stopped" "$log"; then
      # Skip the duplicate tail lanes.py appends after the idle timeout.
      sed '/^FAIL stopped: no output/q' "$log" | grep -vE "^FAIL|$TAG|^[[:space:]]*$|\([0-9]+ %\)" | tail -3 | cut -c1-240
    fi
    [ "$rc" = 0 ] || echo "exited $rc"
  } | sed "s/^/[$name] $phase/"
}

# rerun_command <name> <command>: the command that runs only what failed again: the test's own word for it (it knows
# the check), else its whole file (H866).
rerun_command() {
  grep -E "^run only this again: " "$OUT/$1.log" | sort -u | grep . && return
  local f args=""
  f=$(grep -oE '(worker|tools)/test_[a-zA-Z0-9_]+\.py|res://test_[a-zA-Z0-9_]+\.gd' <<< "$2" | head -1)
  [ -n "$f" ] || return
  [[ "$2" == *" -- "* ]] && args=" ${2#* -- }"
  echo "run only this again: tools/RUN_ONE_TEST.sh ${f/#res:\/\//viewport/}$args"
}

if [[ ${BASH_SOURCE[0]} != "$0" ]]; then return 0; fi

cd "$(dirname "$0")/.."
# Set by the gate; not passed on, so a test that runs this script on fixtures sees none of it.
RERUN=${GATE_RERUN:-0}; unset GATE_RERUN

TOOLS_ONLY=0
DAY=0
FULL=0
LIST=0
OUT=""
for arg in "$@"; do
  case "$arg" in
    --tools-only) TOOLS_ONLY=1 ;;
    --day) DAY=1 ;;
    --full) FULL=1 ;;
    --list) LIST=1 ;;
    -*) echo "featuretest.sh: unknown option: $arg" >&2; exit 2 ;;
    *) [ -z "$OUT" ] && OUT=$arg ;;
  esac
done
[ "${GATE_FULL:-0}" = 1 ] || [ "${NAPKIN_FULL_TESTS:-0}" = 1 ] && FULL=1

# The feature tests run FEATURE_JOBS at a time (default cores - 2); the whole scenario runs in twice that many lanes
# so its lanes pack around the other tests.
if [ -z "${FEATURE_JOBS:-}" ]; then
  NCPUS=$(sysctl -n hw.ncpu 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
  FEATURE_JOBS=$((NCPUS > 2 ? NCPUS - 2 : 1))
fi
[ "$FEATURE_JOBS" -ge 1 ] 2>/dev/null || FEATURE_JOBS=1
FULL_LANES=${SCENARIO_FULL_LANES:-$((FEATURE_JOBS * 2))}
[ "$FULL_LANES" -ge 1 ] 2>/dev/null || FULL_LANES=1

MODELS=""
MERGE=0
if [ "$DAY" -eq 1 ] && [ "$TOOLS_ONLY" -eq 0 ]; then
  SELECTED=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/test_scope.py day) || exit 1
  SELECTED=$'\n'$SELECTED$'\n'
  MODELS=$(sed -n 's/^model //p' <<< "$SELECTED" | paste -sd' ' -)   # words, not one long one (test_scenario.py LONGEST_ARGUMENT)
  echo "features mode: day (the bugs we've met, and the tests selected for this change)"
  LEFT=$(sed -n 's/^left //p' <<< "$SELECTED")
  if [ -n "$LEFT" ]; then
    count=$(wc -l <<< "$LEFT" | tr -d ' ')
    echo "left for the night (over the day's time for what this change touches): $(head -8 <<< "$LEFT" | paste -sd' ' -)$([ "$count" -le 8 ] || echo " and $((count - 8)) more (tools/test_scope.py day lists them)")"
  fi
elif [ "$FULL" -eq 0 ] && [ "$TOOLS_ONLY" -eq 0 ] && [ -f tests/merge_set.json ]; then
  MERGE=1
  SELECTED=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/test_scope.py merge) || exit 1
  SELECTED=$'\n'$SELECTED$'\n'
  MODELS=$(sed -n 's/^model //p' <<< "$SELECTED" | paste -sd' ' -)
  # In merge mode the kept models are already lean, so FEATURE_JOBS lanes avoid paying 2x FreeCAD boot overhead.
  FULL_LANES=${SCENARIO_MERGE_LANES:-${SCENARIO_FULL_LANES:-$FEATURE_JOBS}}
  [ "$FULL_LANES" -ge 1 ] 2>/dev/null || FULL_LANES=1
  if [ "$LIST" -eq 0 ]; then
    n_suites=$(grep -c '^test ' <<< "$SELECTED" || true)
    n_models=$(grep -c '^model ' <<< "$SELECTED" || true)
    n_night_s=$(grep -c '^night_suite ' <<< "$SELECTED" || true)
    n_night_m=$(grep -c '^night_model ' <<< "$SELECTED" || true)
    echo "features mode: merge ($n_suites suites, $n_models scenario models; $n_night_s suites and $n_night_m models night-only; --full runs everything)"
    ADDED=$(sed -n 's/^added_test //p; s/^added_model //p' <<< "$SELECTED")
    if grep -qx unsure <<< "$SELECTED"; then
      echo "features mode: can't tell what changed (a detached checkout: set GATE_BASE to the commit it started from), so everything runs"
    elif [ -n "$ADDED" ]; then
      echo "added from night-only for this change: $(paste -sd' ' - <<< "$ADDED")"
    fi
  fi
else
  DAY=0
fi

# name | command, one per selected test file or scenario lane; the scenario's lanes go first (SCENARIO_TESTS)
TESTS=()
SCENARIO_TESTS=()
for f in worker/test_*.py tools/test_*.py viewport/test_*.gd; do
  [ -f "$f" ] || continue
  [ "$TOOLS_ONLY" -eq 1 ] && [[ "$f" != tools/* ]] && continue
  if { [ "$DAY" -eq 1 ] || [ "$MERGE" -eq 1 ]; } && [ "$f" != worker/test_scenario.py ] &&
     [[ "$SELECTED" != *$'\n'"test $f"$'\n'* ]]; then continue; fi
  test_runner_for "$f"
  [ -z "$TEST_CMD" ] && continue
  if [ "$f" = worker/test_scenario.py ]; then
    args=""
    if [ "$DAY" -eq 1 ] || [ "$MERGE" -eq 1 ]; then
      [ -n "$MODELS" ] || continue
      args=" --models $MODELS"
      count=$(grep -c '^model ' <<< "$SELECTED")
      [ "$FULL_LANES" -le "$count" ] || FULL_LANES=$count
    fi
    if [ "$FULL_LANES" -eq 1 ]; then
      SCENARIO_TESTS+=("$TEST_NAME|$TEST_CMD${args:+ --$args}")
      continue
    fi
    for ((lane=1; lane<=FULL_LANES; lane++)); do
      SCENARIO_TESTS+=("$TEST_NAME-$lane|$TEST_CMD -- --lane $lane/$FULL_LANES$args")
    done
    continue
  fi
  TESTS+=("$TEST_NAME|$TEST_CMD")
done
TESTS=("${SCENARIO_TESTS[@]}" "${TESTS[@]}")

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
OUT=$(cd "$OUT" && pwd -P)
OUT_PARENT=$(cd "$(dirname "$OUT")" && pwd -P)
TMP_REAL=$(cd "$TEST_TMPDIR" && pwd -P)
if [ "$OUT_PARENT" = "$TMP_REAL" ]; then
  export GIT_CEILING_DIRECTORIES="$OUT_PARENT"
else
  export GIT_CEILING_DIRECTORIES="$OUT_PARENT:$TMP_REAL"
fi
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
    report_feature_failure "$name" "first run: "
    cp "$OUT/$name.log" "$OUT/$name.first.log"
    mkdir -p "$OUT/$name.rerun" || exit 1
    run_feature_test "$name" "$OUT/$name.rerun" $cmd
    feature_passed "$name" && echo "RERUN PASS: $name"
  done
fi
OK=1; LINE=""
for t in "${TESTS[@]}"; do
  IFS='|' read -r name cmd <<< "$t"
  cat "$OUT/$name.time"
  s=$(grep -E "$TAG" "$OUT/$name.log" | head -1)
  LINE="$LINE${s:-$name did not finish} | "
  if ! feature_passed "$name"; then
    OK=0
    report_feature_failure "$name" ""
    rerun_command "$name" "$cmd"
  fi
done
echo "features: ${LINE% | }  (logs: $OUT)"
[ $OK = 1 ]
