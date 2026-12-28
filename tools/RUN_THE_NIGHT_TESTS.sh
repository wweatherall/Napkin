#!/bin/bash
# Night batch (T173, P94): on a fresh worktree of origin/main, run the full gate (GATE_FULL=1 GATE_DEEP_ALL=1:
# recorded suites and every deep save check included), then the worker and GDScript mutators for the rest of NIGHT_BUDGET_MINUTES (default 240).
# Appends one JSON line per night to .git/napkin-night.jsonl.
set -u
cd "$(dirname "$0")/.." || exit 2
MAIN_ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || exit 2
COMMON_DIR=$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" && pwd -P) || exit 2
# Resolve the main checkout even if invoked from a linked worktree.
if [ -f "$MAIN_ROOT/.git" ]; then
  MAIN_ROOT=$(cd "$COMMON_DIR/.." && pwd -P)
fi

NIGHT_BUDGET_MINUTES=${NIGHT_BUDGET_MINUTES:-240}
START_EPOCH=$(date +%s)

git -C "$MAIN_ROOT" fetch -q origin main 2>/dev/null || true
if git -C "$MAIN_ROOT" rev-parse -q --verify origin/main >/dev/null 2>&1; then
  TARGET_REF="origin/main"
else
  TARGET_REF="main"
fi
TARGET_COMMIT=$(git -C "$MAIN_ROOT" rev-parse "$TARGET_REF") || exit 2

WT="$MAIN_ROOT/scratch/night-worktree"
LOG_DIR="$MAIN_ROOT/scratch/night-logs"
mkdir -p "$MAIN_ROOT/scratch/mutation" "$LOG_DIR"
touch "$MAIN_ROOT/scratch/.metadata_never_index" "$LOG_DIR/.metadata_never_index"

cleanup() {
  if [ -d "$WT" ]; then
    rm -f "$WT/scratch/mutation" 2>/dev/null || true
    git -C "$MAIN_ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || rm -rf "$WT"
  fi
  git -C "$MAIN_ROOT" worktree prune >/dev/null 2>&1 || true
}
trap cleanup EXIT

cleanup
git -C "$MAIN_ROOT" worktree add -q --detach "$WT" "$TARGET_COMMIT" || exit 2
mkdir -p "$WT/scratch"
ln -s "$MAIN_ROOT/scratch/mutation" "$WT/scratch/mutation"

GATE_LOG="$LOG_DIR/gate.log"
BUILD_LOG="$LOG_DIR/build.log"
MUT_WORKER_LOG="$LOG_DIR/mutate-worker.log"
MUT_GD_LOG="$LOG_DIR/mutate-gd.log"
: > "$BUILD_LOG"
: > "$MUT_WORKER_LOG"
: > "$MUT_GD_LOG"

SCREEN_LOCKED=0
# NIGHT_FORCE_LOCKED=1 pretends the screen is locked (for testing this script only; pass --limit 1200 under job.py run since all deep feature suites take ~11m25s).
if [ "${NIGHT_FORCE_LOCKED:-0}" = 1 ] || ioreg -n Root -d1 2>/dev/null | grep -q '"CGSSessionScreenIsLocked"=Yes'; then
  SCREEN_LOCKED=1
fi

echo "night: running full gate on $TARGET_REF (${TARGET_COMMIT:0:7})"
if [ "$SCREEN_LOCKED" -eq 1 ]; then
  echo "night: macOS screen is locked; skipping windowed Godot suites; running parse + all feature tests with NAPKIN_SCENARIO_DEEP=1"
  (
    cd "$WT" && tools/parsecheck.sh && NAPKIN_SCENARIO_DEEP=1 tools/featuretest.sh --full
  ) 2>&1 | tee "$GATE_LOG"
  GATE_RC=${PIPESTATUS[0]}
else
  (
    cd "$WT" && GATE_FULL=1 GATE_DEEP_ALL=1 NAPKIN_ANY_CHECKOUT=1 tools/gate.sh
  ) 2>&1 | tee "$GATE_LOG"
  GATE_RC=${PIPESTATUS[0]}
fi

echo "night: building the app on $TARGET_REF (${TARGET_COMMIT:0:7})"
(
  cd "$WT" && tools/BUILD_THE_APP.sh
) 2>&1 | tee "$BUILD_LOG"
BUILD_RC=${PIPESTATUS[0]}

ELAPSED_S=$(( $(date +%s) - START_EPOCH ))
ELAPSED_MIN=$(( (ELAPSED_S + 59) / 60 ))
REMAINING_MIN=$(( NIGHT_BUDGET_MINUTES - ELAPSED_MIN ))

if [ "${NIGHT_SKIP_MUTATION:-0}" = "1" ]; then
  echo "night: skipping mutation (NIGHT_SKIP_MUTATION=1)"
elif [ "$REMAINING_MIN" -ge 1 ]; then
  if [ "$REMAINING_MIN" -ge 2 ]; then
    WORKER_MIN=$(( REMAINING_MIN / 2 ))
    GD_MIN=$(( REMAINING_MIN - WORKER_MIN ))
  else
    WORKER_MIN=1
    GD_MIN=0
  fi
  echo "night: running worker mutator (${WORKER_MIN}m)"
  (
    cd "$WT" && python3 tools/mutate.py --budget-minutes "$WORKER_MIN"
  ) 2>&1 | tee "$MUT_WORKER_LOG" || true
  if [ "$GD_MIN" -ge 1 ]; then
    echo "night: running GDScript mutator (${GD_MIN}m)"
    (
      cd "$WT" && python3 tools/mutate.py --gd --budget-minutes "$GD_MIN"
    ) 2>&1 | tee "$MUT_GD_LOG" || true
  fi
else
  echo "night: no budget left for mutation (${ELAPSED_S}s elapsed of ${NIGHT_BUDGET_MINUTES}m)"
fi

python3 - "$MAIN_ROOT" "$COMMON_DIR" "$TARGET_COMMIT" "$GATE_RC" "$GATE_LOG" "$BUILD_RC" "$BUILD_LOG" "$MUT_WORKER_LOG" "$MUT_GD_LOG" "$SCREEN_LOCKED" <<'PY'
import json
import os
import re
import subprocess
import sys
import time

main_root, common_dir, commit, gate_rc, gate_log, build_rc, build_log, w_log, gd_log, screen_locked = sys.argv[1:]
if gate_rc != "0" or build_rc != "0":
    verdict = "fail"
elif screen_locked == "1":
    verdict = "pass (windowed suites skipped: screen locked)"
else:
    verdict = "pass"
night_path = os.environ.get("NIGHT_RECORD_PATH") or os.path.join(common_dir, "napkin-night.jsonl")

failing = []
if gate_rc != "0":
    if screen_locked == "1":
        failing.append("(windowed suites skipped: screen locked)")
    try:
        for line in open(gate_log, encoding="utf-8", errors="replace"):
            line = line.rstrip("\n")
            if line.startswith(("NEW FAILURE: ", "QUICK FAIL ")):
                failing.append(line[:240])
            elif re.match(r"^\[[\w-]+\] (?:FAIL|exited )|^[a-z]+test +(?:DIFFERENT|MISSING)|^  \w+\.\w+ \(\d+ run\(s\)", line):
                failing.append(line[:240])
    except OSError:
        pass
    if not failing:
        failing.append(f"gate exited {gate_rc}")
if build_rc != "0":
    build_notes = []
    try:
        for line in open(build_log, encoding="utf-8", errors="replace"):
            line = line.rstrip("\n")
            if line.startswith(("FAIL ", "ERROR: ")) or "doesn't find its" in line:
                build_notes.append(line[:240])
    except OSError:
        pass
    failing.extend(build_notes or [f"app build exited {build_rc}"])
failing = list(dict.fromkeys(failing))

mutants_added = 0
for path in (w_log, gd_log):
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        continue
    for m in re.finditer(r"Recorded (\d+);", text):
        mutants_added += int(m.group(1))

commits_since_pass = []
if verdict == "fail" and os.path.isfile(night_path):
    last_pass = None
    try:
        for raw in open(night_path, encoding="utf-8", errors="replace"):
            raw = raw.strip()
            if not raw:
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if row.get("verdict") == "pass" and row.get("commit"):
                last_pass = row["commit"]
    except OSError:
        pass
    if last_pass and last_pass != commit:
        anc = subprocess.run(
            ["git", "-C", main_root, "merge-base", "--is-ancestor", last_pass, commit],
            capture_output=True,
        )
        if anc.returncode == 0:
            log = subprocess.run(
                ["git", "-C", main_root, "log", "--oneline", f"{last_pass}..{commit}"],
                capture_output=True, text=True,
            )
            if log.returncode == 0:
                commits_since_pass = [l for l in log.stdout.splitlines() if l.strip()]

record = {
    "date": time.strftime("%Y-%m-%d"),
    "commit": commit,
    "verdict": verdict,
    "failing_checks": failing,
    "mutants_added": mutants_added,
}
if verdict == "fail":
    record["commits_since_pass"] = commits_since_pass

line = json.dumps(record)
with open(night_path, "a", encoding="utf-8") as f:
    f.write(line + "\n")
print(line)
PY

# Tell William how to install the launchd agent if it isn't what ran this.
if [ "${XPC_SERVICE_NAME:-}" != "com.napkin.night-tests" ] || [ ! -f "$HOME/Library/LaunchAgents/com.napkin.night-tests.plist" ]; then
  echo "night: launchd isn't running this; to install: cp tools/night_tests.plist ~/Library/LaunchAgents/com.napkin.night-tests.plist && launchctl load ~/Library/LaunchAgents/com.napkin.night-tests.plist"
fi

[ "$GATE_RC" -eq 0 ] && [ "$BUILD_RC" -eq 0 ]
exit $?
