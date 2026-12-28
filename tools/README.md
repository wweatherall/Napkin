# Tools

Named scripts for every action a person or coder runs directly, one line each: what it's for and its usual form.
`(--help)` marks a tool whose `python3 tools/<tool> --help` says more; that is the one full description. The guides say
when to use a tool. Each script is a thin wrapper around a library module in this folder. The organization's tools
(jobs, the decision log, the integrator, the hopper) moved to comitatus's `09_Tools/engine/` (its README lists them).

## Decisions and IDs
- `dependency_map.py` — rebuild or `--check` `docs/dependency-map.md`; `callers <f:fn>`, `touches <f:fn>...`. (`--help`)
- `protocol_map.py` — rebuild or `--check` the message table in `docs/protocol.md`.
- `check_guide_overlap.py` — report repeated guide sentences and literal values written beside a tunable’s name. Advice only. (`--help`)

## Tests
- `front_sim.py` — protocol and latency simulator for replay diagnostics (P03, P05).
- `TEST_YOUR_CODE_FAST.sh` — run the quick test (`quicktest.sh`): the bugs we've met and the tests your change added or changed; `--full` runs every section and feature test; `--viewport-only --merge-set` (or `windows.enabled` in `tests/merge_set.json`) runs the shorter windows merge set.
- `TEST_YOUR_CODE_THOROUGHLY.sh` — run the full test (`fulltest.sh`; recorded suites + feature tests, run at night or when quick fails).
- `TEST_WITHOUT_THE_APP.sh` — run the headless feature tests (`featuretest.sh`; background priority via `nice -n 10`, up to `FEATURE_JOBS` at once; runs the merge set in `tests/merge_set.json` plus H882 change-triggered tests by default, `--full` runs everything).
- `RUN_ONE_TEST.sh` — run one feature test file the way `featuretest.sh` runs it and print its summary line.
- `ALREADY_THERE_OR_YOURS.sh` — run a failing lane, section or test file on your branch's base commit and on your checkout, side by side, and say of each failing check "already there" or "yours". (`--help`)
- `quick_section.py` — the quick section a function or a failed check's `[name]` is in, for `quicktest.sh --section` / `--lane-of`. (`--help`)
- `TEST_BEFORE_MERGING.sh` — the merge gate (`gate.sh`, whose header says more): by day the quick test: parse check, the bugs we've met, the tests the change added or changed; `GATE_FULL=1` runs everything.
- `RUN_THE_NIGHT_TESTS.sh` — night batch on a fresh `origin/main`: `GATE_FULL=1 GATE_DEEP_ALL=1` gate (the only place every deep save check runs), then `mutate.py` (and `--gd`) for `NIGHT_BUDGET_MINUTES` (240); logs to `.git/napkin-night.jsonl`.
- `night_tests.plist` — `launchd` agent running the night tests at 01:30. Install: `cp tools/night_tests.plist ~/Library/LaunchAgents/com.napkin.night-tests.plist && launchctl load ~/Library/LaunchAgents/com.napkin.night-tests.plist`.
- `find_programs.py`, `find_programs.sh` — where FreeCAD and Godot are, on a Mac and on Linux.
- `CHECK_THE_SCRIPTS_PARSE.sh` — check all viewport GDScript files parse (`parsecheck.sh`).
- `COMPARE_TEST_SUITES.py` — compare viewport suite runs with `tests/reference/` (`compare_suites.py`). (`--help`)
- `lanes.py` — machine-wide test lanes: `run -- <command>` takes one, `status` shows which are busy. (`--help`)
- `test_inventory.py` — list every check, its file, suite and time in `tests/test_inventory.json`; `--coverage` writes `tests/test_coverage.json` (about 2 min); `--coverage <test file>...` re-traces only those (seconds), `--rename OLD NEW` carries a moved test over, and `--time-limit` (540 s) stops it naming the test. (`--help`)
- `line_trace.py` — run one Python test under `sys.settrace` (child `python3` and `freecadcmd` too) and write the `worker/` and `tools/` lines it ran. (`--help`)
- `mutate.py` — plant small bugs one at a time in detached worktrees and record the first test that catches each (`--every-test`: all of them); rerun resumes; `--matrix` exports `tests/kill_matrix.json`. (`--help`)
- `kill_matrix.py` — read `tests/kill_matrix.json`: scores per file, survivors (`--report`), draft dense-test tree (`--tree`). (`--help`)
- `freecad_probe.py` — run a probe script in `freecadcmd` with isolated config; `--gui <image.png>` saves a screenshot. (`--help`)
- `CHECK_TYPED_LENGTHS_AGAINST_FREECAD.py` — regenerate `tests/length_cases.json` with `freecadcmd` (`length_cases.py`).

## Measuring
- `MEASURE_THE_START.mjs` — measure start time (usable, FreeCAD) and memory (peak, settled) for `/napkin/`, `/napkin/tutorial/` and `dist/Napkin.app`, with an empty tab floor, `--phone`, machine busyness, and `--compare` before/after tables. (`--help`)
- `"$COMITATUS"/09_Tools/MEASURE_TOKEN_USE.py` — session usage and token benchmarks for every agent (`orient`, `bench`, `viz`, `report`, `holes <H0NN>` ...; outside the sandbox); job tools append to `.git/napkin-usage.jsonl`.

## The app
- `BUILD_THE_APP.sh` — build `dist/Napkin.app` (`build_app.sh`).
- `BUILD_THE_LAUNCHER.sh` — make `Napkin.app` and `Napkin Assembly.app`: click one to build both when main has moved, then open it.
- `make_sheets.py` — draw a saved model's drawing sheets as PNGs: `python3 tools/make_sheets.py <model.FCStd> <folder> [--paper letter]`.
- `front_sim.py` — simulate the wave-front controller to try W09's values without Godot.
