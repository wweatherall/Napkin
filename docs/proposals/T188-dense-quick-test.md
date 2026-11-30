# T188: the quick test runs the dense set (draft)

William, 2026-11-30: "3 levels is fine. I want to bring that quick number down from 30 seconds." Measurements
and catch data: docs/proposals/dense-tests.md.

## Why
The quick test runs every feature test file side by side (tools/featuretest.sh) beside the UI lanes. Measured
2026-11-30 with the hopper idle: **61 s wall**, about 65 processes on 8 cores (load 27), the scenario test 35 s
and outside_save 45 s under that load (12 s and 30 s alone). The guides say ~10-12 s. With everything at once
the limit is total CPU, not the slowest file, so the quick test gets fast by running less.

## What changes
1. **Level 1 = the dense set + the affected tests.** A file `tests/dense_set.json` names the level-1 worker test
   files (properties, model_units, op_contracts, update_old_files, native, field_audit, generations), the
   level-1 scenario models, and the lane count. The quick test runs: the dense set, plus the tests covering the
   changed files (tests/test_inventory.json, as the gate's scoping already does for tools-only changes), plus the
   viewport UI lanes as now. Every other file runs in the pre-merge test (TEST_BEFORE_MERGING.sh runs everything,
   unchanged) and with `--full`.
2. **Scenario lanes.** `test_scenario.py --lane k/n` runs a share of the models in its own process, balanced by
   recorded cost and keeping each model's `requires` in its lane (prototype: scratch/scenario_lane.py on main's
   integrator checkout; 3 lanes of the full set took 6.8-7.0 s beside the other level-1 files). Costs come from a
   timing the runner writes (e.g. tests/scenario_cost.json, refreshed by `--update-cost`); a model with no
   recorded cost counts as the average. featuretest.sh lists each lane as its own test (`worker-scenario-1` ...)
   so lanes run side by side; with no `--lane` the runner runs every model as today.
3. **Level-1 models.** Seven models are left to level 2: 99_regions, 99_circle, 99_lines, 99_arcs, 99_polygon,
   99_branch_ids, 93_story (4.4 s; the only catch of 41 of 5,462 mutants). They still run in the pre-merge
   test. Mind `requires`: 99_mixed_loops needs 99_arcs, so either arcs stays in level 1 or the dense set
   records that a level-1 model pulls its requirements in.
4. **A fresh test folder by default.** Seven worker tests default TESTDIR to a fixed `/tmp/<name>` and never
   clear it (test_native, test_cut_ties, test_generations, test_arrays, test_floor_copy, test_runs,
   scenario/context.py): a second bare run fails on the first run's leftovers (seen: native "a mesh file per
   board"). Default to `tempfile.mkdtemp()` under the scratch folder (P25) when TESTDIR is unset.
5. **Spotlight off the test output.** During the run Spotlight (mds_stores) used 170% CPU, plausibly indexing
   the thousands of logs the runners write. Put a `.metadata_never_index` file in each scratch/test output
   folder the runners create, and measure before and after.
6. **Guides say the real numbers:** CLAUDE.md, worker/CLAUDE.md and quicktest.sh's header give the measured
   quick-test time and what level 1 runs.

## Checks
- `dense set: every named file and model exists`, and `dense set: a model's requires are in level 1 or pulled in`.
- `scenario lanes: every model runs in exactly one lane, requires kept`, and `scenario lanes: the lanes' checks
  add up to the single run's` (no check lost by splitting).
- `quick test: a change to worker/drawing.py runs test_drawing_* too` (inventory scoping), and `quick test: an
  unrelated change runs the dense set only`.
- `test folder: two bare runs of test_native in a row both pass`.
- The measured quick-test wall time before and after, with the hopper idle, in the response (target: the
  worker half about 5-8 s).
