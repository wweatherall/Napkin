### H238 — T188: the quick test runs the dense set, with the scenarios in lanes

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T188 (draft: docs/proposals/T188-dense-quick-test.md, read it first), docs/proposals/dense-tests.md
(the measurements and per-model catch table), P07, P18, P25, T49, T95. William, 2026-11-30: "3 levels is fine. I
want to bring that quick number down from 30 seconds."

Reading path: the draft; tools/quicktest.sh, tools/gate.sh (`run_features`, the tools-only scoping),
tools/featuretest.sh (`test_runner_for`, the TESTS loop); worker/test_scenario.py and worker/scenario/context.py;
tests/test_inventory.json and tools/test_inventory.py; the prototype scratch/scenario_lane.py in the main checkout
(not committed; copy what helps).

Touches: tools/quicktest.sh, tools/gate.sh, tools/featuretest.sh, tools/test_featuretest.py, tools/test_test_scope.py,
worker/test_scenario.py, worker/scenario/context.py, tests/dense_set.json (new), tests/scenario_cost.json (new),
worker/test_native.py, worker/test_cut_ties.py, worker/test_generations.py, worker/test_arrays.py,
worker/test_floor_copy.py, worker/test_runs.py, CLAUDE.md, worker/CLAUDE.md.

Request: the six changes in the draft. Each rule says what it's for (P44): the dense set is there so the quick
test is fast and still catches about nine in ten breaks; the pre-merge test still runs everything, so nothing
is dropped, only moved later. If a level-1 choice in the draft (which models, how many lanes) measures worse
than another, change it and say why (`Changed from the brief:`).

FreeCAD first: not a FreeCAD feature; skip.

Checks: the draft's, each named; the existing featuretest, test-scope and inventory tests pass (update them
where the quick test's selection deliberately changed).

What can fail: a lane crashes before printing its summary (the runner counts it failed, as a missing summary
does today); a changed file the inventory doesn't know (run the full feature set, and say so in the quick test's
output, rather than skip); the cost file missing or stale (lanes still run, split evenly by count).

Response (2026-11-30, Codex, `codex/h238-dense-quick-test`, `8261a58`)

Level 1 runs the seven dense worker tests and two scenario lanes beside the three viewport lanes. The inventory and
line-coverage records add tests for changed files. An unmapped app-scope change names the missing mappings and runs
the complete feature suite. The merge gate's app scope runs every feature file before the full viewport suites.
The tools-only scope still follows T151.

Two full scenario lanes ran all 30 models once and matched all 722 named checks from the single run (288 + 434).
Dense mode passed 396 checks in 24 models. It pulls in `99_arcs.py` with `99_mixed_loops.py`. A lane that exits
without a summary fails by name. The planning checks covered missing and stale timings, the drawing test selection,
an unrelated dense-test edit, and an unmapped untracked worker file. Two bare native runs passed all 87 checks
each in fresh scratch folders. The feature runner, test scope and inventory checks passed 62, 58 and 16 checks.

With the hopper idle, the passing baseline took about 81 s and a clean scratch copy using dense mode took 31.84 s.
The dense worker set took 6.04 s on its own and about 11 s with the viewport lanes. The latter run passed all
525 viewport checks. Spotlight markers are present in runner output roots. Samples from the timing copies
were mixed: peak Spotlight CPU went from 219.7% to 191.8% while the mean went from 83.5% to 104.0%. The baseline
copy failed two decision-log test files because it had no adjacent organization checkout. The 81 s passing
baseline came from the job worktree.

Changed from the brief: use `tests/test_coverage.json` for file-to-test relationships alongside
`tests/test_inventory.json`, which supplies the test entries.

Changed from the brief: `tools/test_scope.py` now includes untracked files and both sides of renames so dense
selection can recognize unmapped files pending staging.

Changed from the brief: `tools/fulltest.sh` uses the shared output allocation to mark its output for Spotlight.

Changed from the brief: `tools/parsecheck.sh` uses the shared output allocation to mark its output for Spotlight.

Changed from the brief: `tools/RUN_ONE_TEST.sh` uses the shared output allocation to mark its output for Spotlight.

Changed from the brief: `tools/test_job.py` now stops its checkout-guard fixture at the shared output
allocation call. The first full gate caught the fixture still looking for the old call.

Changed from the brief: the quick runner completes the existing parse stage before launching feature and
viewport tests. In the dense comparison the concurrent worker stage went from 18 s to 11 s and the full quick
run went from 33.08 s to 31.84 s.

Changed from the brief: the commit hook refreshed the generated `ARCHITECTURE.md` entry for the quick runner.

Result: 8261a58; full merge gate passed in 99 s with 525 quick viewport checks and 722 full scenario checks; quick test runs the dense worker set in two scenario lanes plus affected tests.
