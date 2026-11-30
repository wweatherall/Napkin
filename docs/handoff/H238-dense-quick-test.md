### H238 — T188: the quick test runs the dense set, with the scenarios in lanes

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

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
