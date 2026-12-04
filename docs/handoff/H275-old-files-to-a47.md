### H275 — A47 step 3: the one-time updater brings old files to the new layout

Author: Claude (integrator) | Date: 2026-12-02 | Status: answered | For: medium

Covers: T183 (step 3 of 3, completes it)

References: A47 (William, 2026-12-02: question 4 of H270's report, yes); A43 (the one-time updater), A38 (the floor
copy), A36 (FreeCAD edits kept beside the journal). docs/proposals/T183-placements.md "Can the one-time updater (A43)
convert old files?" (both ways, and what can't be converted safely). probes/H270-placement-inventory/old_file.py
(rebuilds William's file from its journal and compares).

Reading path: worker/update_old_files.py and worker/test_update_old_files.py (their fixtures); worker/journal_file.py;
worker/replay.py; the A38 floor copy (`NapkinFloor.FCStd`).

Touches: worker/update_old_files.py, worker/test_update_old_files.py, tests/ (a fixture of an old-layout file with a
floor copy and one with a placement-reading expression), probes/H270-placement-inventory/.

Request:
1. A file whose journal is the whole model is rebuilt from its journal with the A47 worker (every op refers to world
   geometry, so the boards come out the same).
2. A file with a floor copy or kept FreeCAD edits is converted in place, as the report's second way says (each board's
   drawing to zero under its Placement, definitions at zero, fit corners and target points into the new frames, each
   array's start onto its position, assemblies onto their zero member).
3. Any expression that reads a placement value as a number (e.g. `Board.Placement.Base.z + 300 mm`) is listed for
   William and left as it is: never guessed.
4. Before and after, every board's world box is the same; the updater says which way it took and lists the
   expressions.

Checks: the updater's tests with new fixtures for both ways and for a listed expression; `old_file.py` on William's
`04_Napkin_Drawings/Array example.FCStd` (on a copy) gives the same boxes; full feature suite passes.

Result line: which way each fixture took; the boxes compared; what the list shows.

Brief effort: files_read=5 questions=1 revisions=0 full=false
Kind: feature

Response:
- `worker/update_old_files.py`: added A47 layout detection (`_doc_needs_a47`, `_fcstd_has_napkin_objects`), Way 1 rebuild from journal via `Session` (`update_a47_fcstd`), Way 2 in-place conversion (`_convert_doc_in_place`: moving each board's base drawing to zero under its `Placement` while preserving `Part::Extrusion.Placement` and rotating `Dir`, zeroing `ComponentDefinitions` and transferring their delta onto `App::Link`s, rewriting `PlaneFit` `SSFitCorners` / `SSTargetPoint` / `SSTargetNormal` into the new frames, moving each `Array` holder's start onto its `Placement.Base` and dropping `Origin` with updated `array_follow` expressions, placing `Assembly` holders onto their zero member via `place_assembly`, and converting embedded `NapkinFloor.FCStd` copies in place), and placement-reading expression detection (`_find_placement_exprs`) that lists expressions in warnings and leaves them untouched. When `update_paths` runs under plain `python3` (`tools/UPDATE_OLD_FILES.py`), it delegates A47 conversion to `freecadcmd` via `NAPKIN_A47_ONLY=1` + `NAPKIN_A47_FILES`.
- `tests/legacy_a47/`: added 3 pre-A47 fixtures (`journal_only.FCStd`, `with_floor.FCStd`, `with_expr.FCStd`).
- `worker/test_update_old_files.py`: added `run_a47` covering all 3 fixtures, world bounding box equality, A47 invariants, floor rebuild, expression preservation, and idempotency; updated `run_fold` where `NapkinFloor.FCStd` is now also converted to A47.

Result: `tests/legacy_a47/journal_only.FCStd` and a copy of `04_Napkin_Drawings/Array example.FCStd` took `rebuilt from journal`; `tests/legacy_a47/with_floor.FCStd` and `tests/legacy_a47/with_expr.FCStd` took `converted in place`; every board's world bounding box matched before and after across all fixtures (`UPDATE OLD FILES TESTS: 37 passed, 0 failed`), and `old_file.py` on the updated copy of `Array example.FCStd` gave `REOPEN SAME: True  REPLAY SAME: True  FRESH BUILD SAME: True`; the expression list showed `ExprBox.Placement.Base.z = Board.Placement.Base.z + 300 mm (reads placement; left as is)`; `tools/TEST_YOUR_CODE_FAST.sh` passed (parse 9 s, all 30 feature suites 79 s, `QUICK 541 passed, 0 failed` in 35.4 s).
