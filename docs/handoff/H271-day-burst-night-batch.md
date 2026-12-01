### H271 — T173: by day the GUI tests are one short burst; the full suites and mutation run at night

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

Completes: T173

References: P94 (William, 2026-11-30: "It's more the gui tests that are the issue. They take over the screen one
after another. If they were just 10-20 seconds and done and gone it would be a lot better." Mutation and full tests
run at night in batches; no test is dropped). P18 (the gate is quick then full; P94 replaces it once the night run
works: the integrator marks P18 Superseded at merge). T171/T188 (the kill matrix, the dense set). G15.

Today (2026-11-30): a merge (tools/gate.sh) runs tools/quicktest.sh --full-features (3 Godot windows side by side,
`QUICK_LANES` in viewport/tests/quick_runner.gd, ~32 s), then tools/fulltest.sh --gate-ui-only: 4 lanes, each
running 3 recorded suites one after another (`LANES` in fulltest.sh), so about 15 windows appear in a row. Every
worker's quick test after each change opens the same 3 windows. The feature tests (no window) start every test file
at once (tools/featuretest.sh, ~45 processes, many of them freecadcmd, on an 8-core Mac).

Reading path: tools/gate.sh (the whole flow); tools/quicktest.sh `viewport_tests`; tools/fulltest.sh `lane`,
`viewport_suites`; viewport/tests/quick_runner.gd `QUICK_LANES` and how a test run opens its window (search for
`--quicktest` in viewport/); tools/featuretest.sh (the launch loop); tools/mutate.py and the GDScript mutator's
command line (H219); tools/startup.py (where the brief prints board state).

Touches: tools/gate.sh, tools/quicktest.sh, tools/fulltest.sh, tools/featuretest.sh, viewport/tests/quick_runner.gd,
viewport/tests/ (the test-mode window setup, if it lives there), tools/RUN_THE_NIGHT_TESTS.sh (new),
tools/night_tests.plist (new), tools/startup.py (one line: last night's verdict), tools/README.md, CLAUDE.md
(Tests section), docs/integrator.md (the gate's description).

Request:
1. Day gate = what's most useful, with one window burst. tools/gate.sh runs the parse check, the complete feature
   suite (no window) and the quick viewport lanes; no recorded suites. The windows appear once, together, and close
   together, in 10-20 s of screen time if you can get there (say what the burst measures before and after; if
   20 s can't be reached without dropping checks, say what it would take, don't drop any).
2. The windows stop taking over the screen where Godot allows it: try, in this order, and say what worked:
   not taking focus (no activation; Godot's no-focus window flag in test mode), opening small and out of the way,
   or `--headless` for any lane whose checks read no pixels. A check that needs pixels keeps a real window. The
   point is that William can keep typing in another app while it runs.
3. Feature tests gentler: run them at macOS background priority (`taskpolicy -b` or `nice`) with at most
   `FEATURE_JOBS` at once (a tunable, start at the core count minus 2), so the Mac stays usable; say the gate's
   time before and after.
4. Night batch: tools/RUN_THE_NIGHT_TESTS.sh runs, on a fresh worktree of origin/main, the full gate as today
   (GATE_FULL=1, recorded suites included), then the worker and GDScript mutators for the rest of a time budget
   (`NIGHT_BUDGET_MINUTES`, start at 240; they resume, so each night adds mutants). It appends one JSON line per
   night to `.git/napkin-night.jsonl` (date, main's commit, verdict, failing checks, mutants added) and, on a
   failure, the commits merged since the last passing night. tools/night_tests.plist is a launchd agent that runs it
   at 01:30; William installs it himself (write the one command in tools/README.md; don't install it). The start-up
   brief prints last night's line, so the integrator turns a failure into a job.
5. Workers' quick test (tools/quicktest.sh) gets the same burst and gentleness, since it's what opens windows most
   often during the day.

Checks: no new tests (G15: these are our workflow tools), except keep tools/test_featuretest.py passing and add a
case there for the `FEATURE_JOBS` limit, since what decides which app tests run stays tested. Run the day gate once
on your branch and the night script once with `NIGHT_BUDGET_MINUTES=5`; put both outputs' last lines in the result.

Result line: the burst's screen time and the gate's total before and after; what kept the windows out of the way;
the night run's line.

Brief effort: files_read=5 questions=2 revisions=0 full=false
Kind: tooling

## Response

- **Day gate (`tools/gate.sh`)**: By default (`GATE_FULL=0`), `gate.sh` now skips `tools/fulltest.sh` and runs only `tools/quicktest.sh --full-features` (parse check + complete feature suite + quick viewport lanes), reporting `GATE PASS: day gate passes; ...`. `GATE_FULL=1` (or `--full`) runs `fulltest.sh` as before.
- **Quick burst & window handling (`viewport/tests/quick_runner.gd`, `viewport/tests/harness.gd`, `tools/quicktest.sh`, `tools/fulltest.sh`)**:
  - Tried `--headless` on `--quicktest --quick-lane=1`: failed 46/78 checks (`QUICK 32 passed, 46 failed in 17.9 s`) because headless mode does not project/pick 3D viewport coordinates.
  - Added `DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_NO_FOCUS, true)` in `viewport/tests/harness.gd` `_ready()` for non-headless runs, `--position 1000,600 --resolution 640x400` in `tools/quicktest.sh`, and `--position 1000,600` in `tools/fulltest.sh`.
  - Split `QUICK_LANES` in `viewport/tests/quick_runner.gd` (and `LANES=6` in `tools/quicktest.sh`) from 3 lanes (~29–42 s each) into 6 balanced lanes (~16–20 s estimated).
- **Feature tests (`tools/featuretest.sh`)**: Added `FEATURE_JOBS` concurrency cap (default `ncpu - 2`, 6 on this 8-core Mac) and `renice +10 $$` (instead of `taskpolicy -b`, which throttled Apple Silicon to E-cores and pushed `featuretest.sh` past 600 s). Feature-test wall time dropped from **219 s** (baseline) to **79 s**, with all 41 feature suites passing (`FEATURETEST TESTS: 57 passed, 0 failed` including `FEATURE_JOBS=2`, `FREECAD CONFIG TESTS: 12 passed, 0 failed`, `INTEGRATE TESTS: 97 passed, 0 failed`).
- **Night batch (`tools/RUN_THE_NIGHT_TESTS.sh`, `tools/night_tests.plist`, `tools/startup.py`)**:
  - `RUN_THE_NIGHT_TESTS.sh` creates a detached worktree of `origin/main`, symlinks `scratch/mutation` so `mutate.py` and `mutate.py --gd` resume across nights, runs `GATE_FULL=1 tools/gate.sh` (or `parsecheck.sh` + `featuretest.sh` with `verdict: "skipped (screen locked)"` when `CGSSessionScreenIsLocked=Yes`, since non-headless Godot windows hang at startup when locked), splits the remaining `NIGHT_BUDGET_MINUTES` (default 240) between `mutate.py` and `mutate.py --gd`, appends one JSON line to `.git/napkin-night.jsonl` (including `commits_since_pass` on failure), and cleans up the worktree.
  - Added `tools/night_tests.plist` (01:30 daily, `plutil -lint` OK, not installed) and `last_night_line()` in `tools/startup.py`.
  - Updated `tools/README.md`, `CLAUDE.md`, and `docs/integrator.md`.
- **Not run (screen locked)**: `CGSSessionScreenIsLocked=Yes` during the session (integrator confirmed William is away overnight and directed to submit without waiting). Could not run the live day gate (`tools/gate.sh`) or the windowed portion of `NIGHT_BUDGET_MINUTES=5 tools/RUN_THE_NIGHT_TESTS.sh` or measure the post-change 6-lane burst screen time; integrator will run those after unlock.
- **Changed from the brief**: Updated `tools/test_integrate.py` (`gate` helper passes `GATE_FULL=1` for full-gate tests + added day-gate skip check) and `tools/test_featuretest.py` (`GATE_FULL=1` for full-gate allocation check and `QUICK 6` for 6-lane summary) as mechanical consequences of the day gate skipping `fulltest.sh` and `LANES=6` (P73).

Result: baseline gate 247 s (49 s quick burst / 42.0 s slowest lane + 19 s full suites; 219 s feature tests); throttled feature tests 79 s (`FEATURE_JOBS=6`, `renice +10`); `--headless` failed 46/78 in quick lane 1, so kept real windows with `WINDOW_FLAG_NO_FOCUS` + `--position 1000,600 --resolution 640x400` and 6 lanes (post-change day gate / burst screen time not run: macOS screen locked); night run (`NIGHT_BUDGET_MINUTES=5`): `{"date": "2026-12-01", "commit": "8e031c67ed74506c18e829539e66bbe72e231a78", "verdict": "skipped (screen locked)", "failing_checks": ["windowed suites skipped: macOS screen locked"], "mutants_added": 29}`
