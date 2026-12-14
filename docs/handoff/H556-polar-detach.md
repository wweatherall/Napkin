### H556 — PolarPattern detach: the detached board links to a live single-board definition (T355)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: large

Item: T355
Completes: T355
Kind: bug
Brief effort: files_read=5 questions=0 revisions=0 full=false

References: H516's follow-up (handoff archive, H516 "Follow-up:"): "make PolarPattern detach link to a live
single-board definition. Reducing Occurrences alone still leaves the detached link pointing at a multi-solid Body.
Preserve the copy's angle, outside edits and live stock relationship when handing a slot over to that link (G04)."
Today detaching a copy from a native PolarPattern row drops Occurrences, but the new link points at the multi-solid
Body, an extra `b_4` appears and two later boards move. G04 (relationships stay live, detach on purpose), G02, G14.
William, 2026-12-13, chose this as a hard job for Hydrogen: write down what was hard in your response.

Touches: worker/rows.py (`detach_draft_member`, `convert_linear_to_point`), worker/board_kinds.py (`DETACH_PLANS`), worker/move.py (`op_detach`), worker/scenario/99_polar_rows.py, worker/test_board_kinds.py

Request:
1. **FreeCAD first** (`tools/freecad_probe.py`): a board, a native polar row of 4 (`_make_polar_pattern_row`), one
   copy given an outside cut (H516 item 7). Show today's tree after detaching copy 3, then the tree you'll build.
2. A `polar_station` detach gets its own plan in `DETACH_PLANS`, the way `linear_station` has
   `_detach_linear_station` (which restores a single-solid definition with `convert_linear_to_point` before linking).
   The detached board is a link to a live single-board definition of the source, so later edits to the source still
   reach it; it keeps its world angle and position, and keeps any outside edit it had. The row keeps its other copies
   where they were, with no new board ID appearing.
3. A scenario in `worker/scenario/99_polar_rows.py`: detach each slot (first copy, a middle one, the last) of a row of
   4, with and without an outside edit; after each, every other board's placement is unchanged, the detached board's
   volume and placement are unchanged, a later edit to the source reaches the detached board, and the same holds
   after save, close and reopen. Undo of the detach gives back the row exactly.

What can fail:
- A board moves or appears on detach (today's bug). Check: the scenario's placement and ID checks.
- The detached board stops following the source (relationship lost, G04). Check: the source-edit step.
- Reopening rebuilds it differently (G09). Check: the reopen step.
- Undo leaves the row changed. Check: the undo step.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the new scenario.

Response —

Resolution:
