### H633 — test_inventory.py --coverage: faster, and never silently endless (T288)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: small
Kind: fix
Item: T288
Completes: T288
References: T288

Today (2026-12-18): `tools/test_inventory.py --coverage` (run_coverage_tests, line_trace.py) ran past 10 minutes in
H337, so that job renamed a moved test's coverage in tests/test_coverage.json by hand.
Touches: tools/test_inventory.py, tools/line_trace.py, tools/test_test_inventory.py

Request:
- Measure where the time goes (say in the response) and make the common case fast: refreshing coverage for only the
  tests a job added, moved or renamed (e.g. `--coverage <test file>...`) instead of every test.
- A run that goes past a time limit stops with a clear message naming the test it was on, rather than running on.
- Renaming or moving a test file keeps its recorded coverage under the new name without re-tracing.
- Tests in tools/test_test_inventory.py for the partial run, the time limit and the rename.

Response (Claude, claude-juniper-1218-050535, branch `claude/h633-coverage-speed`, code at fe9daab6): Where the time went (probes/H633-coverage-time, per-test start/end): on main, 43 tests all started at once (load 56 on 8 cores); every test but one ended by 104 s, then `worker/test_scenario.py` ran alone in one freecadcmd for 220 s (72 s untraced): 221 s wall. Under H337's load the same shape ran past 10 min. Now `run_coverage_tests` traces the scenario in lanes (one per core, `--lane K/N` as featuretest.sh does) and joins them into one entry and one `worker-scenario.json` trace; runs at most a core's worth of tests at once (`--workers`), longest first by each test's last recorded seconds. Full run 125 s (twice, load 27 and 40; CPU 640 s user, was 554 s: the lanes' fixtures); the long pole is now `tools/test_integrate.py` (122 s traced). `--coverage <test file>...` traces only those (5 s for test_face_grid) and folds them into the saved file: with the other tests' traces in scratch/coverage it writes exactly what a full run would (tested); without them (a fresh worktree) the named tests' entries and the function lists are exact, their unique counts are by function against the others' recorded functions, the line totals stay from the last full run, and the report says so (`partial_since_full`). `--time-limit` (default 540 s, inside job.py run's 10 min) stops every test still running (each runs in its own session, so its children go too; TERM first so line_trace writes what it has) and prints `coverage: stopped at the 540 s time limit while running <tests>; not started: <tests>`, exit 2, nothing written. `--rename OLD NEW` carries a moved test's coverage entry, inventory entry and saved trace (with its own lines) to the new name, untraced. Tests in tools/test_test_inventory.py (23 pass): partial run equals full, partial without traces keeps the rest, unknown file, time limit (names the running and not-started tests, kills a child `sleep`), lanes joined, rename; three planted faults each fail one. Quick green.
Origin: H215 brief — its brief asked `--coverage` to run "every worker and tools test file" with no partial path or limit, and the all-at-once pool (`max_workers=len(py_tests)`, 16259771) ran the scenario as one process; at 22 tests that was fine, at 43 the scenario alone outran everything.
Changed from the brief: tests/test_coverage.json regenerated with the new full run (43 tests, was 22; 21 were missing, which made partial runs' estimates poor); tools/README.md's test_inventory line names the new options. line_trace.py unchanged. Pre-existing, not fixed: `worker/test_link_composite.py` fails one check under tracing only ("one-off replay builds model.FCStd ... (H249)", the replay through the FREECAD wrapper), before and after this job.
Result: fe9daab6; TEST INVENTORY 23/0, quick green; `--coverage` 221 s -> 125 s, `--coverage <test>` 5 s, `--time-limit` names the test it stopped on, `--rename` moves recorded coverage without tracing; probes/H633-coverage-time.
