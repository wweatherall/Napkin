### H382 — Guide copies: 5x and /5 after a guide offset (I105)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

Item: T308
Completes: T308

References: I105 (William, 2026-12-08: guides that "behave with the same move copy tools, where if you press times by
whatever, it will duplicate the guidelines out, or divide by whatever, it will divide it evenly"), I90 (guides are
journal-only ops), move_tool.gd's array typing (`parse_array_count`, `_amend_last_move`), G03, G04.

Today: `viewport/tools/guide_tool.gd` offsets a guide line parallel to an edge by dragging or by a typed distance
(`typed`, only while the drag is live) and commits one `guide` op (`_commit`). Typing after the commit does nothing.

Reading path: guide_tool.gd (all, 121 lines); move_tool.gd `parse_array_count`, `_amend_last_move`;
worker/guide.py `op_guide` (no change needed); viewport/tests/quick/guides.gd.

Touches: viewport/tools/guide_tool.gd, viewport/tests/quick/guides.gd

Request:
1. Remember the last offset guide (its start point on the edge, its direction, its offset vector) after `_commit`,
   as Move remembers `last_oid`.
2. Typing `5x`, `x5`, `*5` or `5*` right after (use `MoveTool.parse_array_count`) adds 4 more guides at 2, 3, 4 and 5
   times the offset; `/5` puts guides at 1/5, 2/5, 3/5 and 4/5 of the offset (the existing guide stays at 5/5).
   Typing a new distance right after still moves the last guide, as now, by replacing it. Retyping a count replaces
   the earlier copies rather than adding to them (as Move does).
3. The copies are ordinary `guide` ops appended in one step, so one Undo takes them all back. If `document` has no way
   to append several ops as one undo step, say so and append them one by one; don't add a protocol field.
4. A guide point (no direction) gets the same: copies along the measured vector.
Checks: quick steps in guides.gd: offset a guide 100 mm from an edge, type 5x: 5 guides at 100..500 mm; type /4
instead: guides at 25, 50, 75, 100; one Undo removes the copies; the hint mentions the typing.

What can fail:
- The typed text reaching Measurements first: check that `accepts()` lets `x` and `/` through, as move_tool.gd does.
