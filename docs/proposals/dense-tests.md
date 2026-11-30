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

## Level 1 measured (2026-11-30, clean code)
One after another the nine files take 30 s, but the scenario test alone is 12 s of it: 30 models in one process.
Only 3 s of that is the timed steps; the rest is spread over the `99_*` models (99_assembly_rows 1.9 s,
99_mixed_loops 1.2, 99_regions 1.0, 97_plane_fit_refit 0.8, 99_arcs 0.7, 99_cut_ties 0.7 ...).

Prototype (scratch/scenario_lane.py): the scenario models split into 3 lanes, balanced by cost and keeping
each model's `requires`; 8 processes side by side, each with its own TESTDIR; serve left out.
**Wall time 6.8-7.0 s (two runs), down from 32 s, all 770 checks passing.** Lanes planned at 3.7 s took 6.7 s:
the limit is now 4 performance cores and about 1 s of FreeCAD start per process, not the tests.

Which scenario models carry the catches (failing check names traced to the model that owns them; "sole" =
no other level-1 file or model caught that mutant):

| Model | Seconds | Catches | Sole |
|---|---|---|---|
| 99_op_registry | 0.11 | 115 | 73 |
| 99_mixed_loops | 1.15 | 263 | 72 |
| 99_cut_ties | 0.65 | 1,216 | 57 |
| 99_assembly_rows | 1.93 | 474 | 47 |
| 98_plane_fit_identity | 0.17 | 389 | 33 |
| 99_plane_fit_flush | 0.02 | 105 | 27 |
| ... | | | |
| 99_regions | 1.02 | 82 | 6 |
| 99_circle | 0.53 | 255 | 4 |
| 99_branch_ids | 0.42 | 302 | 2 |
| 93_story | 0.48 | 267 | 2 |

Seven models (regions, circle, lines, arcs, polygon, branch_ids, story) take 4.4 s and are the sole catch of
41 mutants (0.75%). Leaving them to level 2 lets the scenarios run in 2 lanes.

**Level 1 target: about 5 s.** Scenario lanes (`test_scenario.py --lane k/n`, split by recorded cost), the
level-1 models only, and serve only when the change touches the worker link (the inventory says which).
Measure it in the job; the floor is model_units and native at about 4 s each.

Trap found while measuring: 7 worker tests default TESTDIR to a fixed `/tmp/<name>` and never clear it
(test_native, test_cut_ties, test_generations, test_arrays, test_floor_copy, test_runs, scenario/context.py),
so a second bare run fails on the first run's leftovers. The runners and mutate.py set TESTDIR, so the gate
and the mutation numbers are clean. Small fix: default to a fresh temporary folder.

## The plan
1. **Level 1, the dense smoke (about 5 s):** the files above in lanes, as measured. Runs while a job is built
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

## New dense tests in the scenario's spirit (one real model, many checks)
1. **Same model, moved (metamorphic).** Build a model, then the same op list moved, turned 90 degrees about
   each axis, and mirrored. Volumes, the cut list, board sizes, hole positions (transformed), the face
   references all must agree. One model gives 4-6 full answers to compare, and it targets the errors LLMs make:
   a swapped axis, a flipped sign, a dropped transform, an x that should be y. Nothing written per check:
   the transform is the check. Cheap enough for level 1 with one model.
2. **Every step keeps the invariants.** One checker run after each step of every scenario model: every body
   is a valid solid, the volume is finite and positive, the counts match the ops, every board has a material
   and grain, ids are unchanged for untouched boards, the status list has an entry per op. 120 steps times ~8
   checks, from code written once. Level 1 does the cheap ones; level 2 adds save-reload equals live and a
   fresh build equals live at every step (now only 93_story does it, at the end).
3. **The shop deliverables.** A small bookcase built step by step, then the cut list, a drawing page, and
   the glb export, each checked against the model: every board in the cut list with its true size and
   material, drawing dimensions equal the model's, every board in the glb with its volume. Targets drawing.py
   (14.5%), export.py (49%), materials.py (25%).
4. **Old files keep opening.** A small set of saved models from earlier versions (copies in tests/, never
   04_Napkin_Drawings), opened, updated and compared with their recorded answers. This is where replay.py
   (0%) and update_old_files get exercised on real files.
5. **The viewport's predictions over a whole story (P21).** The GDScript side of 3: run the bookcase in the
   viewport's test mode and compare each draft's predicted lengths and regions with the worker's answer.
   Waits for the `--gd` mutation run to say where the viewport is weak.

1 and 2 are the densest per line written; 3 closes the biggest measured gap.

## Open
- test_outside_save.py is slow (30 s) for its 66 extra catches: level 2 or nightly.
- The GDScript side wasn't in this run (`mutate.py --gd`); the viewport's dense level comes from that run.
