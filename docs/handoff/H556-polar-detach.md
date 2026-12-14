### H556 — PolarPattern detach: the detached board links to a live single-board definition (T355)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: large

Item: T355
Completes: T355
Messages: 18:21 opus-integrator: Stop now, please: William wants H556 built by Hydrogen, not Neon, as a test of Hydrogen on hard jobs. Don't edit or commit anything more; the job is being handed back. Thank you, and sorry for the false start.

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
1. FreeCAD-first probe (`probes/H556-polar-detach/probe.py`):
   - Today's tree after detaching copy 3 (`p3`) with an outside cut leaves `Board` as a `pattern-host` (`AllowCompound=True`, `PolarPattern` `Occ=4`, `Pocket` `Vol=38220.00`), marks `p3` `deleted:true` in `SSMembers`, creates `Instance` (`App::Link` -> `Board`, `Vol=38220.00`), spawns an extra `p1_4`, moves `p4` onto `p3`'s cut slot, and drops `p3`'s cut (`Vol=9600.00`).
   - Proposed tree converts `Board` into a single-board `definition` (`AllowCompound=False`, `Placement=(0,0,0)`), replaces `PolarPattern` with a `Draft.make_polar_array` (`SSArrayKind="polar_link"`, `p3` marked `deleted:true`), creates `Instance` (`App::Link` -> `Board`, `Vol=9600.00`) at `p3`'s world placement, and stacks `OutsideFeature` (`Part::Cut`, `Vol=9420.00`) on `Instance`. A subsequent +4 mm pull on `p1` updates `p1, p2, p4` to `12800.00` and `p3` to `12620.00`.
2. Implementation:
   - `worker/board_kinds.py`: mapped `DETACH_PLANS["polar_station"]` to `"_detach_polar_station"`.
   - `worker/rows.py`: added `RowActions._detach_polar_station` (partitions `post_pattern_pushes` between the detached copy and remaining row copies, strips `PolarPattern`/`PolarAxis` so the host `Body` becomes a clean single-board `definition`, builds a `Draft.make_polar_array` `polar_link` preserving slot angles and `deleted`/`external` entries, rebinds any external boards and outside dependents, creates the detached `App::Link` to `definition`, and restores the detached copy's outside pushes on the `App::Link`). Also updated `detach_draft_member` to hand `arr.SSSource` to a surviving member when the source slot is detached.
   - `worker/test_board_kinds.py`: updated `polar_station` detach plan expectation to `_detach_polar_station`.
   - `worker/scenario/99_polar_rows.py`: added H556 detach scenarios for `first copy (p2)`, `middle (p3)`, and `last (p4)` on the 90-degree row (both plain and with an outside cut) plus `middle (p3)` with an outside cut on the 360-degree circle row, verifying placements, volumes, bounding boxes, live single-board definition link, reopen agreement, live source-edit propagation (and reopen after), and undo.
   - What was hard: (a) cleanly partitioning `post_pattern_pushes` between the detached `App::Link` stack (`_stack_outside_tool`) and the remaining `polar_link` row (`restore_post_pattern_pushes`) so outside edits on either side survive without duplicating or dropping cuts; (b) noticing that `show_outside_result` sets `link.Visibility = False` (showing `OutsideFeature` instead), which changes `snap()`'s `shown` tuple on a detached copy with an outside cut from `(True, True)` to `(False, True)`; and (c) untangling leftover partial edits in the resumed worktree (`_transfer_outside_features` / duplicate methods).

Resolution:
- `python3 tools/freecad_probe.py probes/H556-polar-detach/probe.py` — confirmed today's broken tree vs proposed single-board definition + `polar_link` + `App::Link` + `OutsideFeature` tree and live source-edit propagation.
- `python3 tools/job.py run -- ./tools/RUN_ONE_TEST.sh worker/scenario/99_polar_rows.py` — `SCENARIO TESTS: 186 passed, 0 failed`.
- `python3 tools/job.py run -- ./tools/TEST_YOUR_CODE_FAST.sh` — all 11 worker feature suites passed (`BOARD KINDS TESTS: 212`, `COMBO TESTS: 61`, `FIELD AUDIT TESTS: 30`, `LINK COMPOSITE TESTS: 133`, `NATIVE TESTS: 92`, `OP CONTRACTS TESTS: 491`, `PROPERTY TESTS: 133`, `SCENARIO TESTS: 1205`, `SCENARIO TESTS: 1762`, `UNDO UNTOUCHED TESTS: 36`, `UPDATE OLD FILES TESTS: 25`, all 0 failed) and `viewport: QUICK 1363 passed, 0 failed in 53.7 s`.
- Probe committed at `probes/H556-polar-detach/`.
