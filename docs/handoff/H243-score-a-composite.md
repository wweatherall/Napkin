### H243 — T193: mutate.py scores a candidate test against what a group of tests caught

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T193 (draft: docs/proposals/T193-score-a-composite.md, read it first; its "Rules for the composite
jobs" bind T194-T196), docs/proposals/dense-tests.md, T188. William, 2026-11-30: "reduces it down to one
composite test. Then tests it for bug coverage."

Reading path: the draft; tools/mutate.py (`run_mutant`, `ensure_clean`, how lanes and TESTDIR are set, the
results row shape); tools/test_mutate.py (its temp-repo fixtures); scratch/mutation/results.jsonl in the main
checkout (8,464 rows, read-only: copy it, never write it).

Touches: tools/mutate.py, tools/test_mutate.py.

Request: the draft's three changes, plus a module filter: `--modules worker/serve.py,worker/session.py`
limits the targets (and so the scoring) to mutants in those files. William, 2026-11-30, asked for targeted runs
where the dense set and the full test differ most. First use, reported in the response: the dense quick set
(tests/dense_set.json files plus `worker/test_scenario.py -- --dense`) scored against the full test's catches in
worker/serve.py, worker/session.py, worker/drawing.py and worker/length_input.py (about 1,100 target mutants,
roughly 45 minutes on 4 lanes): kept N of M per module, and the lost list grouped by function. The scoring reruns only the target mutants (P44: that's what makes a
composite measurable in minutes; a full run defeats it).

FreeCAD first: not a FreeCAD feature; skip.

Checks: the draft's, each named; the existing mutate tests pass.

What can fail: results.jsonl missing or from an older mutate version (refuse with the reason); a target
mutant's source line changed since the run (its digest no longer matches: report it as stale, don't score it);
a candidate that leaves a lane changed (ensure_clean already resets and records it).

Changed from the brief: added `--models` to `worker/test_scenario.py` (using its existing `select_models`), per integrator scope answer: "Yes: add --models to worker/test_scenario.py using its existing select_models (a comma list of model file names; each model's requires pulled in, as --dense does). Name it in a Changed from the brief line. Keep it small: H240 also changed test_scenario.py and merges first, so expect a small conflict there at merge; that's mine to settle."

Response: Added `--targets-from`, `--score`, `--targets`, `--modules`, and `--name` to `tools/mutate.py`, `--models` to `worker/test_scenario.py`, and 9 new checks to `tools/test_mutate.py`. First use on the dense quick set (`tests/dense_set.json` files + `worker/test_scenario.py -- --dense`) against `targets-full-four.json` (`worker/serve.py`, `worker/session.py`, `worker/drawing.py`, `worker/length_input.py`): `kept 883 of 1094 (25 stale skipped); median 4.469 s, total 14373.42 s` (`worker/length_input.py`: 38/50, `worker/serve.py`: 204/311, `worker/session.py`: 641/733; `worker/drawing.py`: 25 stale skipped after H241).

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `df9738f` (all 61 feature suites including `MUTATE TESTS: 97 passed, 0 failed`, `SCENARIO TESTS: 809 passed, 0 failed`, and `viewport: QUICK 525 passed, 0 failed in 53.3 s`).
