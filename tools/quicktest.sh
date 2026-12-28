#!/bin/bash
# Quick check, after every change (~30 s on a quiet Mac): every script parses, one small check for every bug we've met
# (worker/test_bugs_we_met.py and the quick section bugs_we_met), and the tests selected for this change
# (P118, tools/test_scope.py day). A merge by day runs the same; the night runs everything. It ends with the slowest
# five of the bug checks. Each window has its own worker, so it never touches a running Napkin.
# The whole UI test checks every viewport feature once, in LANES windows side by side (T49), each with a share of the
# sections (viewport/tests/quick_runner.gd QUICK_LANES).
#   tools/quicktest.sh            the day's tests
#   tools/quicktest.sh --one      every section in one window, one after another (as before T49)
#   tools/quicktest.sh --lane N   run only viewport lane N (1..6)
#   tools/quicktest.sh --lane-of=<name>  run the lane containing a named section
#                                (here and below, a function's or a failed check's [name] finds its section)
#   tools/quicktest.sh --section <name>  parse, then that one quick section in one window: no feature tests and no
#                                        recorded quick pass (the plant-the-fault loop, H448)
#                                        --section <name>:<func> runs just that argument-free function of the section
#                                        (it must set up its own state); an unknown one lists the section's functions (H470)
#   tools/quicktest.sh --appearance=light|dark  force light or dark appearance
#   tools/quicktest.sh --shots=<dir>     write viewport screenshots here
#   tools/quicktest.sh --full     all feature tests and the viewport lanes
#   tools/quicktest.sh --viewport-only  run the viewport lanes after the caller has checked parsing
#                                       (with --day: the day's sections; with --merge-set or windows.enabled in
#                                       tests/merge_set.json: the shorter windows merge set; --full forces all)
# If anything fails, run tools/fulltest.sh. The last line is PASSED or FAILED, whichever way the run ends; exit status
# 0 = all passed.
trap '[ $? -eq 0 ] && echo PASSED || echo FAILED' EXIT
trap 'exit 130' INT TERM HUP
cd "$(dirname "$0")/.."
# The job queue is the organization's (comitatus's engine, T330): with $COMITATUS set and the engine there, guard
# the checkout and record the result; otherwise skip both silently.
ORG_JOB=""
[ -n "${COMITATUS:-}" ] && [ -f "$COMITATUS/09_Tools/engine/job.py" ] && ORG_JOB="$COMITATUS/09_Tools/engine/job.py"
# Only exit on the guard's refusal; an unavailable helper must not block tests.
if [ -n "$ORG_JOB" ]; then
  python3 "$ORG_JOB" guard-checkout
  [ $? -eq 1 ] && exit 1
fi
START=$SECONDS
. tools/gate.sh || exit 1
set_test_tmpdir || exit 1
usage() { sed -n '/^#   tools\/quicktest.sh/,/^# If anything/p' tools/quicktest.sh | sed '$d; s/^#  \{0,1\}//'; }
if [ -f tools/find_programs.sh ]; then . tools/find_programs.sh
else FC=${NAPKIN_FREECAD:-/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd}; GD=${NAPKIN_GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}; fi   # a copy without it
# After --, Cocoa reads -ApplePersistenceIgnoreState for this launch only.
# Skip the hidden restore-windows prompt after a killed test (T277).
LANES=${QUICKTEST_LANES:-6}
LANE=0
SECTION=""
APPEARANCE=""
SHOTS_DIR=""
VIEWPORT_ONLY=0
MERGE_SET=0
FORCE_FULL=0
DAY=1                      # the day's tests (P118); a choice of lanes, or --full, turns it off
FEATURE_ARGS=(--day)
while [ $# -gt 0 ]; do
  case "$1" in
    --one) LANES=0; DAY=0 ;;
    --lane=*) LANE="${1#--lane=}"; DAY=0 ;;
    --lane) shift; LANE="${1:-0}"; DAY=0 ;;
    --lane-of=?*) SECTION="@lane/${1#--lane-of=}" ;;
    --lane-of*) echo "quicktest: use --lane-of=<section>"; exit 1 ;;
    --section|--section=*)     # a second one would silently replace the first (H870)
      [ -z "$SECTION" ] || { echo "quicktest: one --section at a time"; trap - EXIT; exit 2; }
      case "$1" in --section) shift; SECTION="${1:-}" ;; *) SECTION="${1#--section=}" ;; esac ;;
    --appearance=*) APPEARANCE="${1#--appearance=}" ;;
    --appearance) shift; APPEARANCE="${1:-}" ;;
    --shots=*) SHOTS_DIR="${1#--shots=}" ;;
    --shots) shift; SHOTS_DIR="${1:-}" ;;
    --viewport-only) VIEWPORT_ONLY=1; DAY=0 ;;
    --merge-set) MERGE_SET=1; DAY=0 ;;
    --day) DAY=1 ;;
    --full|--full-features) FEATURE_ARGS=(--full); DAY=0; FORCE_FULL=1 ;;
    -h|--help) usage; trap - EXIT; exit 0 ;;
    *) echo "quicktest: unknown option $1"; usage; exit 2 ;;
  esac
  shift
done
if [ -n "$APPEARANCE" ] && [ "$APPEARANCE" != "light" ] && [ "$APPEARANCE" != "dark" ]; then
  echo "quicktest: --appearance must be light or dark (got $APPEARANCE)"; exit 1
fi
if [ -n "$SECTION" ]; then
  # a check's or function's name works too: it becomes the section it is in (tools/quick_section.py)
  case "$SECTION" in
    @lane/*) NAMED=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/quick_section.py --lane "${SECTION#@lane/}") && SECTION="@lane/$NAMED" ;;
    *) NAMED=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/quick_section.py "$SECTION") && SECTION="$NAMED" ;;
  esac || exit 1
  LANES=0; LANE=0
fi
if [ "$LANE" -gt 0 ] 2>/dev/null; then
  [ "$LANE" -le "$LANES" ] || { echo "quicktest: --lane must be 1..$LANES (got $LANE)"; exit 1; }
elif [ "$LANE" != "0" ]; then
  echo "quicktest: --lane must be 1..$LANES (got $LANE)"; exit 1
fi
[ "${GATE_FULL:-0}" = 1 ] && { FEATURE_ARGS=(--full); DAY=0; FORCE_FULL=1; }
DAY_SECTIONS=()
MERGE_LANES=()
if [ "$DAY" -eq 1 ] && [ -z "$SECTION" ]; then
  while IFS= read -r name; do DAY_SECTIONS+=("$name"); done \
    < <(PYTHONDONTWRITEBYTECODE=1 python3 tools/test_scope.py day | sed -n 's/^section //p')
  [ "${#DAY_SECTIONS[@]}" -gt 0 ] || { echo "quicktest: tools/test_scope.py named no section to run"; exit 1; }
elif [ "$VIEWPORT_ONLY" -eq 1 ] && [ "$FORCE_FULL" -eq 0 ] && [ -z "$SECTION" ] && [ "$LANE" -eq 0 ] && [ "$LANES" -gt 0 ] && [ -f tests/merge_set.json ]; then
  MERGE_ENV=()
  [ "$MERGE_SET" -eq 1 ] && MERGE_ENV=(NAPKIN_WINDOWS_MERGE_SET=1)
  WIN_PLAN=$(env "${MERGE_ENV[@]}" PYTHONDONTWRITEBYTECODE=1 python3 tools/test_scope.py merge) || exit 1
  if grep -qx "windows_enabled 1" <<< "$WIN_PLAN"; then
    while IFS= read -r csv; do
      [ -n "$csv" ] && MERGE_LANES+=("$csv")
    done < <(env "${MERGE_ENV[@]}" PYTHONDONTWRITEBYTECODE=1 python3 tools/test_scope.py merge-lanes "$LANES")
    n_sec=$(grep -c '^section ' <<< "$WIN_PLAN" || true)
    n_night=$(grep -c '^night_section ' <<< "$WIN_PLAN" || true)
    echo "viewport mode: merge ($n_sec sections in ${#MERGE_LANES[@]} lanes; $n_night sections night-only; --full runs all)"
    WIN_ADDED=$(sed -n 's/^added_section //p' <<< "$WIN_PLAN")
    if grep -qx unsure <<< "$WIN_PLAN"; then
      echo "viewport mode: can't tell what changed (a detached checkout: set GATE_BASE to the commit it started from), so everything runs"
    elif [ -n "$WIN_ADDED" ]; then echo "added window sections from night-only for this change: $(paste -sd' ' <<< "$WIN_ADDED")"
    fi
  fi
fi
if [ "$VIEWPORT_ONLY" -eq 1 ] || [ -n "$SECTION" ]; then
  resolve_test_scope --full
else
  resolve_test_scope "$@"
fi
echo "quick: $TEST_SCOPE_DESC"
echo "quick: load_1m=$TEST_LOAD test_slack=$TEST_SLACK"
QUICK_HEAD=$(git rev-parse HEAD 2>/dev/null)
QUICK_CLEAN=0
[ -z "$(git status --porcelain 2>/dev/null)" ] && QUICK_CLEAN=1
OUT=$(make_test_output quick) || exit 1
worker_snapshot() {
  cksum worker/*.py 2>/dev/null | sort
}
note_worker_edits() {
  local after changed
  after=$(worker_snapshot)
  [ "$after" = "$WORKER_BEFORE" ] && return 0
  changed=$(comm -3 <(printf '%s\n' "$WORKER_BEFORE") <(printf '%s\n' "$after") \
    | sed 's/^\t//' | awk '{print $NF}' | sort -u | tr '\n' ' ' | sed 's/ $//')
  [ -n "$changed" ] && echo "quick: WARNING: worker files edited during the run: $changed"
}
WORKER_BEFORE=$(worker_snapshot)
if [ "$TEST_SCOPE" = "tools" ]; then
  run_stage "quick: feature tests" run_features "$OUT" --tools-only
  FT=$?
  grep -vE "^features:" "$OUT/feature.log"
  echo "$(grep -E "^features:" "$OUT/feature.log" | sed 's/  (logs:.*//') | viewport: skipped (tools-only)  (logs: $OUT)"
  if [ $FT -eq 0 ] && [ -n "$QUICK_HEAD" ]; then
    [ -z "$ORG_JOB" ] || python3 "$ORG_JOB" record-test --commit "$QUICK_HEAD" --clean "$QUICK_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
  fi
  [ $FT -eq 0 ]
  exit $?
fi
# No windows while .git/napkin-no-windows holds a later time (seconds since 1970): William's screen can't be trusted
# (locked, or someone else at the Mac, 2026-12-08). Parse and every feature test still run; the viewport lanes don't,
# and the summary says so. Run them on main once the time has passed.
clock_time() { date -r "$1" +%H:%M 2>/dev/null || date -d "@$1" +%H:%M; }   # the Mac's date, or GNU's
NO_WIN_FILE="$(git rev-parse --git-common-dir 2>/dev/null)/napkin-no-windows"
NO_WIN_UNTIL=$(cat "$NO_WIN_FILE" 2>/dev/null | tr -dc 0-9)
if [ -n "$SECTION" ] && [ -n "$NO_WIN_UNTIL" ] && [ "$(date +%s)" -lt "$NO_WIN_UNTIL" ]; then
  echo "quick: --section $SECTION not run: no windows until $(clock_time "$NO_WIN_UNTIL")"; exit 1
fi
if [ "$VIEWPORT_ONLY" -eq 0 ] && [ -n "$NO_WIN_UNTIL" ] && [ "$(date +%s)" -lt "$NO_WIN_UNTIL" ]; then
  run_stage "quick: parse" tools/parsecheck.sh || { echo "quick test not run: a viewport script doesn't parse"; exit 1; }
  run_stage "quick: feature tests" run_features "$OUT" "${FEATURE_ARGS[@]}"
  FT=$?
  grep -vE "^features:" "$OUT/feature.log"
  echo "$(grep -E "^features:" "$OUT/feature.log" | sed 's/  (logs:.*//') | viewport: skipped (no windows until $(clock_time "$NO_WIN_UNTIL"))  (logs: $OUT)"
  if [ $FT -eq 0 ] && [ -n "$QUICK_HEAD" ]; then
    [ -z "$ORG_JOB" ] || python3 "$ORG_JOB" record-test --commit "$QUICK_HEAD" --clean "$QUICK_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
  fi
  [ $FT -eq 0 ]
  exit $?
fi
if [ -n "$SECTION" ] && [ "$VIEWPORT_ONLY" -eq 0 ]; then
  # one section, for the plant-the-fault loop: parse, then the section; feature tests and the recorded pass need the full quick run
  run_stage "quick: parse" tools/parsecheck.sh || { echo "quick test not run: a viewport script doesn't parse"; exit 1; }
  echo "TIMING parse: $((SECONDS - START)) s"
  VIEWPORT_ONLY=1
elif [ "$VIEWPORT_ONLY" -eq 0 ]; then
  run_stage "quick: parse" tools/parsecheck.sh || { echo "quick test not run: a viewport script doesn't parse"; exit 1; }
  echo "TIMING parse: $((SECONDS - START)) s"
  run_stage "quick: feature tests" run_features "$OUT" "${FEATURE_ARGS[@]}" &
  FEATURES=$!
fi
start_viewport_lane() {
  # Launch lanes.py (or Godot directly when lanes are off) without an extra bash subshell,
  # so the watchdog's SIGTERM reaches lanes.py instead of killing only a wrapper shell (H678).
  local d=$1 run_arg=$2 s_dir=$3 log=$4
  mkdir -p "$d/out" "$s_dir"
  rm -f "$d/lane.started" "$d/lane.stopped"
  local run_args=()
  [ -n "$run_arg" ] && run_args=("$run_arg")
  local cmd=("$GD" --path viewport --audio-driver Dummy --position 1000,600 --log-file "$d/engine.log" -- \
    --quicktest "${run_args[@]}" --out="$d/out" --shots="$s_dir" --worker-log="$d/worker.log" \
    "${EXTRA_GD_ARGS[@]}" -ApplePersistenceIgnoreState YES)
  if [ -f "${NAPKIN_LANES_PY:-}" ] && [ "${TEST_LANES:-6}" != 0 ]; then
    python3 "$NAPKIN_LANES_PY" run --started "$d/lane.started" -- "${cmd[@]}" > "$log" 2>&1 &
  else
    touch "$d/lane.started"
    "${cmd[@]}" > "$log" 2>&1 &
  fi
  LAST_LANE_PID=$!
}

viewport_tests() {
  python3 tools/load_slack.py wait-for-calm || return 1
  PIDS=(); WATCHED=(); RCS=(); DIRS=(); SHOTS_DIRS=()
  if [ -n "$SECTION" ]; then RUNS=("--section=$SECTION")
  elif [ "${#DAY_SECTIONS[@]}" -gt 0 ]; then RUNS=("${DAY_SECTIONS[@]/#/--section=}")
  elif [ "${#MERGE_LANES[@]}" -gt 0 ]; then RUNS=("${MERGE_LANES[@]/#/--sections=}")
  elif [ "$LANE" -gt 0 ]; then RUNS=("--quick-lane=$LANE"); elif [ $LANES -eq 0 ]; then RUNS=(""); else RUNS=(); for i in $(seq 1 $LANES); do RUNS+=("--quick-lane=$i"); done; fi
  EXTRA_GD_ARGS=()
  [ -n "$APPEARANCE" ] && EXTRA_GD_ARGS+=("--appearance=$APPEARANCE")
  for i in "${!RUNS[@]}"; do
    D="$OUT/vp$((i + 1))"
    if [ -n "$SHOTS_DIR" ]; then
      if [ "${#RUNS[@]}" -eq 1 ]; then S_DIR="$SHOTS_DIR"; else S_DIR="$SHOTS_DIR/vp$((i + 1))"; fi
    else
      S_DIR="$D/shots"
    fi
    DIRS+=("$D"); SHOTS_DIRS+=("$S_DIR")
    start_viewport_lane "$D" "${RUNS[$i]}" "$S_DIR" "$D.log"
    PIDS+=("$LAST_LANE_PID"); WATCHED+=("$LAST_LANE_PID=$D/lane.started")
  done
  # A single watchdog process, with no output pipes to keep a captured quick run open (T86).
  python3 tools/load_slack.py watch-viewport "$OUT/stopped.log" "${WATCHED[@]}" > "$OUT/watchdog.log" 2>&1 &
  WATCH=$!
  for i in "${!PIDS[@]}"; do
    wait "${PIDS[$i]}"
    RCS[$i]=$?
  done
  wait "$WATCH" 2>/dev/null
  # A stopped lane has only its own processes killed, then runs once more (H678): after the others, and all that stopped
  # side by side, so a busy Mac that stopped several doesn't add their times up (H854).
  STOPPED_LINES=()
  local stopped=() again=() watched=()
  for i in "${!PIDS[@]}"; do
    D="${DIRS[$i]}"
    [ -f "$D/lane.stopped" ] || continue
    python3 tools/load_slack.py kill-lane "$D" >> "$OUT/watchdog.log" 2>&1
    stopped+=("$i")
  done
  if [ "${#stopped[@]}" -gt 0 ]; then
    python3 tools/load_slack.py wait-for-calm || return 1
  fi
  for i in "${stopped[@]}"; do
    D="${DIRS[$i]}"
    echo "quick: lane $((LANE > 0 ? LANE : i + 1)) timed out; running it once more (first run log: $D/first.log)"
    mv "$D.log" "$D/first.log" 2>/dev/null || true
    start_viewport_lane "$D/rerun" "${RUNS[$i]}" "${SHOTS_DIRS[$i]}" "$D.log"
    again+=("$LAST_LANE_PID"); watched+=("$LAST_LANE_PID=$D/rerun/lane.started")
  done
  if [ "${#stopped[@]}" -gt 0 ]; then
    python3 tools/load_slack.py watch-viewport "$OUT/rerun-stopped.log" "${watched[@]}" >> "$OUT/watchdog.log" 2>&1 &
    WATCH=$!
    for n in "${!stopped[@]}"; do
      wait "${again[$n]}"
      RCS[${stopped[$n]}]=$?
    done
    wait "$WATCH" 2>/dev/null
  fi
  for i in "${stopped[@]}"; do
    D="${DIRS[$i]}"
    if [ -f "$D/rerun/lane.stopped" ]; then
      python3 tools/load_slack.py kill-lane "$D/rerun" >> "$OUT/watchdog.log" 2>&1
      STOPPED_LINES+=("$(cat "$D/rerun/lane.stopped")")
    elif [ "${RCS[$i]}" -eq 0 ] && grep -qE "^QUICK [0-9]+ passed, 0 failed" "$D.log" && ! grep -qE "QUICK FAIL|SCRIPT ERROR" "$D.log"; then
      echo "RERUN PASS: quick lane $((LANE > 0 ? LANE : i + 1))"
    fi
  done
  VP=0
  for rc in "${RCS[@]}"; do [ "$rc" -eq 0 ] || VP=1; done
  for i in "${!PIDS[@]}"; do
    local lane_num=$((LANE > 0 ? LANE : i + 1))
    local log="$OUT/vp$((i + 1)).log"
    sed -n "s/^QUICK .* in \(.*\)$/TIMING quick lane $lane_num: \1/p" "$log"
    if [ -n "$SECTION" ]; then
      grep "^QUICK section " "$log" 2>/dev/null || true   # one line per section with its check count (H451)
    else
      sed -n "s/^QUICK section /lane $lane_num: QUICK section /p" "$log" 2>/dev/null || true
    fi
  done
  for line in "${STOPPED_LINES[@]}"; do printf '%s\n' "$line"; done
  grep -hE "QUICK FAIL|^run only this again: " "$OUT"/vp*.log | awk '!/^run only/ || !seen[$0]++' | grep . && VP=1
  script_errors "$OUT"/vp*.log | grep . && VP=1
  grep -hm1 "handle_crash" "$OUT"/vp*.log     # a window that crashed as it quit printed only "0 failed" above (H870)
  # one summary: checks added up over the lanes, the slowest lane's time
  Q=$(cat "$OUT"/vp*.log | awk '/SCRIPT ERROR/ {se++}
    /^QUICK [0-9]+ passed/ {p+=$2; f+=$4; n++; if ($7+0 > t) t=$7+0}
    END {if (n) printf "QUICK %d passed, %d failed%s in %.1f s (%d window%s)", p, f, (se ? sprintf(", %d script error%s", se, (se>1 ? "s" : "")) : ""), t, n, (n>1 ? "s side by side" : "")}')
  N=$(grep -lE "^QUICK [0-9]+ passed" "$OUT"/vp*.log 2>/dev/null | wc -l | tr -d ' ')
  [ "$N" -eq "${#PIDS[@]}" ] || { Q="${Q:+$Q; }$(( ${#PIDS[@]} - N )) window(s) did not finish"; VP=1; }
  return "$VP"
}
run_stage "quick: viewport tests" viewport_tests
VP=$?
if [ -n "$SECTION" ]; then
  note_worker_edits
  echo "features: skipped (--section $SECTION; not recorded as a quick pass) | viewport: $Q in $((SECONDS - START)) s total  (logs: $OUT)"
  exit "$VP"
fi
if [ "$VIEWPORT_ONLY" -eq 1 ]; then
  note_worker_edits
  echo "features: skipped (--viewport-only) | viewport: $Q  (logs: $OUT)"
  exit "$VP"
fi
wait "$FEATURES"; FT=$?
note_worker_edits
grep -vE "^features:" "$OUT/feature.log"
cat "$OUT"/feature/*.log "$OUT"/vp*.log 2>/dev/null | grep "^SLOWEST " | sort -t: -k2 -nr | head -5 | sed 's/^SLOWEST/quick: slowest check:/'
echo "$(grep -E "^features:" "$OUT/feature.log" | sed 's/  (logs:.*//') | viewport: $Q  (logs: $OUT)"
if [ $VP -eq 0 ] && [ $FT -eq 0 ] && [ "$LANE" -eq 0 ] && [ -n "$QUICK_HEAD" ]; then
  [ -z "$ORG_JOB" ] || python3 "$ORG_JOB" record-test --commit "$QUICK_HEAD" --clean "$QUICK_CLEAN" --scope "$TEST_SCOPE" >/dev/null 2>&1 || true
fi
[ $VP -eq 0 ] && [ $FT -eq 0 ]
