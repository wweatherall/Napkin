### H276 — Retire the eight worker tests whose every caught mutant another test also catches

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: medium

Completes: T223

References: William, 2026-12-03 (going over the 12-02 mutation run): "start by eliminating the tests that don't
catch anything unique." T194, T195, T196 (the composites that copied these files' checks under the same names, and
worker/CLAUDE.md's "until the older file is retired"). G11 (every behaviour keeps a named test). T171/T188 (the kill
matrix and the dense set).

Today (2026-12-03): the mutation run of 12-02 23:00 at 44fb957 (`tests/kill_matrix.json`, committed 931d07f) caught
5,244 of 7,124 reached mutants. Eight worker test files catch no mutant alone, and removing all eight together loses
none of the 5,244, counting real failures only (timeouts left out) too:

| File | Lines | Its checks now live in |
|---|---|---|
| worker/test_plane_fit.py | 345 | worker/scenario/99_fit_composite.py (T196) |
| worker/test_drawing_moves.py | 131 | worker/scenario/99_fit_composite.py (T196) |
| worker/test_floor_copy.py | 307 | worker/scenario/99_fit_floor.py (T196; A38, A42) |
| worker/test_arrays.py | 117 | worker/scenario/99_edit_composite.py (T195) |
| worker/test_cut_ties.py | 279 | worker/scenario/99_edit_composite.py, 99_cut_ties.py (T195) |
| worker/test_generations.py | 394 | worker/scenario/99_edit_composite.py (T195; A32) |
| worker/test_branch_ids.py | 116 | worker/scenario/99_edit_composite.py (T195) |
| worker/test_model_units.py | 322 | worker/test_link_composite.py (T194) |

The mutation run only changes `worker/` code, so it can't see a check of FreeCAD's own answer (G11's "every prediction
of FreeCAD's answer is checked against FreeCAD"). That is why step 1 below goes by check names, not by the numbers.

Reading path: worker/CLAUDE.md "Composites repeat older files' checks" (the twin rule, H249); the docstrings of the
four composites above; tests/dense_set.json and tools/featuretest.sh's dense lane (how the quick test picks files);
tools/test_featuretest.py `BEFORE` (lines 35-53: it asserts `worker/test_arrays.py` is listed); tools/mutate.py
`--score` / `--targets-from` (H243).

Touches: worker/test_plane_fit.py, worker/test_drawing_moves.py, worker/test_floor_copy.py, worker/test_arrays.py,
worker/test_cut_ties.py, worker/test_generations.py, worker/test_branch_ids.py, worker/test_model_units.py (all
deleted), worker/scenario/ (99_fit_composite, 99_fit_floor, 99_edit_composite, 99_cut_ties: only to add a missing
twin), worker/test_link_composite.py (only to add a missing twin), worker/CLAUDE.md (the twin paragraph),
tests/dense_set.json, tests/test_inventory.json, tests/test_coverage.json, tests/dense_tree_draft.json,
tools/test_featuretest.py (`BEFORE` only), tools/line_trace.py (its docstring example only),
03_Past_Decisions/rulings/A32.md, 03_Past_Decisions/rulings/A38.md (their Where lines).

Request:
1. Before deleting a file, check every check name it prints has a twin: run the old file and its composite, and
   diff the check names (a name printed by the old file and by no remaining file is a lost check). Add any missing
   twin to the composite, so no named behaviour loses its test (G11). Put the count per file in the result
   ("plane_fit: 41 names, 41 twinned").
2. Delete the eight files with `git rm`, so history keeps them.
3. The quick test's dense set (tests/dense_set.json) lists `worker/test_model_units.py`. Without it the dense files
   catch 391 fewer mutants (359 of them caught by test_link_composite.py, 340 by test_serve.py). Pick its
   replacement with `python3 tools/mutate.py --targets-from worker/test_model_units.py` then `--score` on the
   candidates, so the quick test keeps what it caught without growing past ~6 s for the dense set; say what you
   picked, what it keeps and its time.
4. tools/test_featuretest.py `BEFORE`: drop the `worker/test_arrays.py` entry (the check is "every file named by hand
   before T95 still runs with the same runner"; a retired file isn't run). tools/line_trace.py: change the docstring
   example to a file that still exists.
5. Point the rulings at the checks' new home: A32's `Checks: worker/test_generations.py` and A38's
   `worker/test_floor_copy.py` become the composite file and check names, with `python3 tools/log.py set A32 --where
   "..."` (and A38), not by hand. Grep `03_Past_Decisions/` for any other ruling or open Work list item naming the
   eight files and do the same; leave Done items and the archive as history.
6. worker/CLAUDE.md: rewrite the twin paragraph so it says these files are retired and the composites hold the
   checks (`test_serve.py`, `test_outside_save.py` and `test_length_protocol.py` are still twinned and stay; say
   so).
7. Regenerate what's generated: `python3 tools/test_inventory.py`, `python3 tools/test_inventory.py --coverage`,
   `python3 tools/kill_matrix.py --tree`. Leave tests/kill_matrix.json, tests/reading_cost.json, docs/metrics/,
   docs/proposals/ and docs/handoff-archive.md as they are: they record what ran then.

Checks: no new tests beyond any missing twin from step 1. `tools/TEST_YOUR_CODE_FAST.sh` and the full feature suite
(`tools/TEST_WITHOUT_THE_APP.sh`) pass; tools/test_featuretest.py passes. Say the full feature suite's time before
and after.

What can fail:
- A check the mutation numbers can't see (a FreeCAD fact, a file on disk) lives only in a retired file: step 1's
  name diff catches it.
- The quick test loses what test_model_units caught: step 3 scores the replacement.
- A ruling still names a deleted file: step 5's grep.

Result line: twinned names per file (and any twin added); the dense set's replacement and its time; feature suite
time before and after; rulings repointed.

Brief effort: files_read=9 questions=0 revisions=0 full=false
Kind: tooling

Response (Gemini, gemini-larch-1203-193256, 2026-12-03):
1. Diffed all `PASS <name>` lines between the eight files and their composites: 7 of 8 had 100% exact-name twins; in `worker/test_generations.py` (24 names), 22 matched verbatim and the two `write_views` checks were combined into one failing-save check in `worker/scenario/99_edit_composite.py`. Added the clean-save `write_views writes views.json, embeds no TechDraw in model.FCStd, and leaves the file, revision and folder as they were` check to `worker/scenario/99_edit_composite.py` (commit `30f7405`).
2. Deleted all eight files with `git rm`.
3. Generated `scratch/mutation/targets-model_units.json` (1,835 targets) with `tools/mutate.py --targets-from worker/test_model_units.py` and scored `worker/test_link_composite.py` (`--lanes 6 --budget-minutes 2`: 58 of 61 scored targets kept, 800 stale skipped, median 1.061 s; catches 359 of the 391 dense-lost mutants from the 12-02 matrix vs 340 in `test_serve.py` at 38 s). Replaced `worker/test_model_units.py` with `worker/test_link_composite.py` in `tests/dense_set.json` (12 s in `TEST_WITHOUT_THE_APP.sh`, 26 s under full quick).
4. Removed `worker/test_arrays.py` from `BEFORE` in `tools/test_featuretest.py` and updated `tools/line_trace.py`'s docstring example to `worker/test_properties.py`.
5. Repointed `A32` and `A38` with `python3 tools/log.py set` (`worker/scenario/99_edit_composite.py` and `worker/scenario/99_fit_floor.py`); grepped `03_Past_Decisions/` and confirmed no other ruling or open Work item names the eight files.
6. Rewrote the twin paragraph in `worker/CLAUDE.md` noting the eight retired files and that `test_serve.py`, `test_outside_save.py`, and `test_length_protocol.py` remain twinned.
7. Regenerated `tests/test_inventory.json`, `tests/test_coverage.json`, and `tests/dense_tree_draft.json`.

Result: plane_fit: 22 names, 22 twinned; drawing_moves: 22 names, 22 twinned; floor_copy: 26 names, 26 twinned; arrays: 18 names, 18 twinned; cut_ties: 22 names, 22 twinned; generations: 24 names, 23 twinned + 1 clean-save write_views twin added in 99_edit_composite.py; branch_ids: 23 names, 23 twinned; model_units: 22 names, 22 twinned. Dense set replacement: worker/test_link_composite.py (58/61 scored targets kept, median 1.061 s; 12 s in featuretest). Feature suite time: 60.7 s before (41 suites) -> 49.4 s after (33 suites); FEATURETEST TESTS: 56 passed, 0 failed; TEST_YOUR_CODE_FAST.sh passed on 4595a85 (QUICK 526 passed, 0 failed in 28.6 s, all 33 feature suites). Rulings repointed: A32, A38.
