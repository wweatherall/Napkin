# Dense tests for fast triage (draft, 2026-11-30)

From the complete mutation run (8,464 worker mutants; 5,462 caught, 2,121 survived, 881 never run).

## What the run says
Greedy pick of worker test files by mutants caught (timeouts left out; seconds = median per mutant):

| # | Test file | Adds | Total caught | Seconds | Total seconds |
|---|---|---|---|---|---|
| 1 | worker/test_scenario.py | 3,241 | 59.9% | 13.2 | 13.2 |
| 2 | worker/test_properties.py | 608 | 71.1% | 1.0 | 14.2 |
| 3 | worker/test_model_units.py | 283 | 76.3% | 3.9 | 18.1 |
| 4 | worker/test_op_contracts.py | 276 | 81.4% | 1.2 | 19.3 |
| 5 | worker/test_update_old_files.py | 186 | 84.9% | 0.2 | 19.5 |
| 6 | worker/test_native.py | 179 | 88.2% | 4.4 | 23.9 |
| 7 | worker/test_serve.py | 116 | 90.3% | 6.6 | 30.5 |
| 8 | worker/test_field_audit.py | 90 | 92.0% | 0.4 | 30.9 |
| 9 | worker/test_generations.py | 81 | 93.5% | 1.3 | 32.2 |
| 10 | worker/test_outside_save.py | 66 | 94.7% | 29.8 | 62.0 |

Nine files, about 32 s, catch 93.5% of what all the worker tests catch. The scenarios (worker/scenario/) are
already the dense test: one run of real models, many checks. ChatGPT's "best four catch 84%" holds roughly
(here: four files, 81%).

## The plan
1. **Level 1, the dense smoke (target under 30 s):** files 1–9 above, side by side. Runs while a job is built
   and at the merge gate (with the tests covering the changed files, from tests/test_inventory.json).
2. **Level 2, by area, only when level 1 fails:** the inventory already maps each worker file to its covering
   tests; a level-1 failure names the scenario or check, which names the area, which picks the level-2 tests.
   That's the "which branch failed" step of William's tree, with two levels instead of six (our tests already
   name each check, so a failing dense test usually says where).
3. **Level 3, nightly:** everything else, recorded suites, mutation run, random action sequences (the evening
   batch idea), with a failure narrowed to the merge that caused it.
4. **New dense scenarios where the run shows gaps** rather than more small tests: a furniture piece that
   goes through drawing export and the cut list (drawing.py 14%, export.py 49%), and one that sets and checks
   each wood's properties (materials.py 25%).

## Open
- Seconds are per-mutant medians (a mutant can make a test fail early); measure the nine files clean before
  setting the 30 s budget.
- test_outside_save.py is slow (30 s) for its 66 extra catches: level 2 or nightly.
- The GDScript side wasn't in this run (`mutate.py --gd`); the viewport's dense level comes from that run.
