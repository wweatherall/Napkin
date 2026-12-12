### H503 — Polar rows: Delete and Make Unique work on every board of the row

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: bug
Bake-off (William, 2026-12-12: "let's compare some models on that job"): run at once as `job.py bakeoff H503 claude:opus codex:gpt-6.2-astra`, ahead of H507 (William). No longer waits for H497: both touch board_kinds.py (different tables); whichever merges second takes the other's rows.
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: T343; H494 and H495 follow-ups (both found it, before and after their jobs); `docs/proposals/worker-kinds.md`
(`DELETE_PLANS`, `UNIQUE_PLANS`); probes/H495-compare-commits/delete_cases.py; G04, G09, G10.

Reading path: `worker/board_kinds.py` (`ROW_ANSWERS` polar and polar_link, `DELETE_PLANS`, `UNIQUE_PLANS`) →
`worker/rows.py` `delete_draft_member` → `worker/deletion.py` `_delete_station` and `worker/move.py` `_unique_draft_station` /
`_unique_linear_station` → probes/H495-compare-commits/delete_cases.py (how to build the failing cases).

Touches: worker/rows.py, worker/board_kinds.py, worker/deletion.py, worker/move.py, worker/test_board_kinds.py, worker/scenario

Request:
1. Deleting, or making unique, the first board of either polar kind (PartDesign::PolarPattern and Draft Polar Link
   Array) while copies remain works, instead of raising a raw AttributeError (no attribute 'PointObject').
   `delete_draft_member` treats every row that isn't linear or ortho as a point row; let it ask the row's kind
   (`ROW_ANSWERS`), so a kind added later can't fall into the wrong branch silently.
2. In a PartDesign::PolarPattern row (Rotate, copy, count 3 or 4, divide, 90 degrees), deleting a later copy leaves
   the other boards where they were and no extra board; Make Unique on a later copy leaves the new board exactly
   where the copy was, the rest in their slots, and no board added. Give `polar_station` its own plans in
   `DELETE_PLANS` and `UNIQUE_PLANS` if it needs them, like the linear one (G04: what stays a copy keeps following).
3. Add scenario steps for both kinds: delete and make unique on the first, a middle and the last copy. No scenario
   covers a polar copy today, which is how this went unseen.

FreeCAD first: a PolarPattern's Occurrences and Angle, and Draft's own polar array properties, say where the copies go;
reduce the count and move the rest the way FreeCAD would, rather than rebuilding the row.

What can fail:
- Undo after each delete and make-unique gives back the row as it was (the history test that checks undo against a
  freshly built model, for these new steps).
- Save, reopen: the boards are where they were before reopening (scenario's reopen check).
- The other kinds are unchanged: run probes/H495-compare-commits against the claiming commit for linear, ortho,
  point and linked rows; only the polar cases may differ.

Result line: the polar cases in delete_cases.py, failing before and passing after; scenario steps added.

## Response (claude, claude/h503-polar-rows-delete-unique, 896c588c), 2026-12-11
1. `delete_draft_member` asks the row's kind: `RowAnswers` has two new required answers, `drop` (the method that deletes one of its copies) and `vacate` (the method that takes one slot out of the pattern). No kind falls into the point row's branch any more, and a new kind can't leave the answer out.
2. A PolarPattern loses a slot through FreeCAD's own properties: `Occurrences` drops by one and, for a middle copy, `Mode` becomes `Spacing` with the two angles merged in `Spacings` (`Extent` ignores `Spacings`; probes/H503-polar-rows/spacings.py). `_unique_linear_station` became `_unique_pattern_station` and serves both pattern rows.
3. When the first board goes, either polar row turns to stand at the next copy (`_hand_on_polar_row`); the row is kept, not rebuilt. Boards made unique, mirrors' sources and outside features placed from the row are placed again from its new position.
4. Number and Angle keep working on a PolarPattern with a slot missing.

Verified:
- `delete_cases.py`, polar rows: 22 of 40 cases refused at f162fd81, none now. The same cases with Make Unique: 26 of 40 refused, none now. That script only shows refusals, so `row_positions.py` (new) checks where each board stands after the edit, after undo and after reopening: the eight single-board polar rows are right in 38 of 38 cases each (before: 2 of 38 for each PolarPattern row, 18 of 38 for each Draft one), the two-board one in 23 of 23 (before: 11).
- Other kinds: linear, ortho, point and linked rows, 584 delete and make-unique calls, every object property the same as f162fd81.
- `scenario/99_polar_rows.py` (new): delete and make unique on the first, a middle and the last copy of both kinds, and round a circle, each with undo and reopen. It fails on f162fd81. Full scenario `--deep`: 2,770 passed, 0 failed.
- Quick test passed on 896c588c. The first run, on b760b0ea, failed 5 checks in the viewport's `line` section at load average 123, with my comparison running beside it. The section passed alone, then in the full rerun; I did not look for the cause, and load is my guess.

Changed from the brief: Touches; also worker/model.py (where a polar slot stands now reads `Spacings`), worker/object_properties.py (Angle stays editable in `Spacing` mode, where FreeCAD locks it), worker/paint.py (see the grain line below), worker/CLAUDE.md (a polar line in the kinds table), probes/README.md; the fix needs each.
Changed from the brief: the default grain of a PolarPattern board came from the whole row's box, so deleting a copy turned the others' grain; it now comes from one board. A polar row made earlier with no grain set may show its grain turned.
Behaviour choices: a board made unique from a slot before the new first board stops following the row and stays where it is, since its slot is gone; G04.
Behaviour choices: deleting one board of a two-board component's first station leaves the other board there; G09.
Behaviour choices: Number on a PolarPattern with a slot missing adds after the last copy, or in an empty slot if that would come round to the first board; with no room it is refused with a reason; G10.
Behaviour choices: polar rows leave no dashed ghost for a deleted copy; the ghost's offset is linear, so it was drawn over the first board.
Follow-up: a cut or pull on one copy of a PolarPattern lands on the first board, inside or outside the row, and the board's reported shape doesn't show it (before this job too). push.py treats only the LinearPattern as a pattern.
Follow-up: deleting a middle copy of a linear /N row moves the others: FreeCAD ignores `Spacings` in `Extent`, so the row spreads out evenly. The fix is the one used here.
Follow-up: deleting the first board of a linear or ortho row moves an outside cut that was on another copy.
Follow-up: Make Unique on every board of a linear or ortho row at once is refused ("unknown body 'b2'").
Follow-up: deleting one board of the first station of a two-board ortho row also removes the other board of that station.
Follow-up: detaching a PolarPattern copy uses the Draft rows' method, which doesn't reduce `Occurrences`; from reading the code I expect the extra board here too. Not run.
Follow-up: `follow_assembly` tests `hasattr` on an App::Link, which answers for its source, so links to one part share one `SSAssemblyOffset`. It shows only where copies turn; I gave polar pieces their own rather than change the other kinds.
For the integrator: H497 takes `drop` and `vacate` into its `board_kinds.py` rows. The first four cases above can be rerun with `ROWS=linear,ortho,two-board` row_positions.py and after_edits.py in probes/H503-polar-rows.
Result: 896c588c; quick test passed, 2,770 deep checks, other kinds same as f162fd81 over 584 calls; polar cases in delete_cases.py refused 22 of 40 before, 0 after, and every board stays in place (probes/H503-polar-rows); scenario/99_polar_rows.py added
