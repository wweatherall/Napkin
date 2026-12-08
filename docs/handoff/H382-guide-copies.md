### H382 — Guide copies: 5x and /5 after a guide offset (I105)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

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

Response: Guide remembers its last placement (`last`: ids, start, vector, direction, count, divide). After a commit, typing `5x`/`x5`/`*5`/`5*` places guides at 1..5 x the offset and `/5` at 1/5..5/5 (the guide itself is the last); a new count replaces earlier copies, a new distance replaces the guide and keeps the count/divide. Guide points work the same along the measured vector. The hint offers copies. Changed from the brief: (1) `busy()` is true while `last` is set (as Move) and a private `_drawing()` is the old busy; (2) viewport/measure_box.gd: `count` now covers `guide` as well as `move`, so `5x` skips length evaluation (mechanical consequence). The document has no grouped undo, so copies are appended one by one: one Undo removes one guide, not all (brief's own fallback; no protocol field added). The first guide stays the "5/5" op for /N, so for 5x it is at 1x (the brief's "2..5 times" copies plus the original).

Result: parse check clean; quick feature tests pass (2172 scenario etc., 0 failed). Viewport lanes skipped (no windows until 18:30), so the new quick step `_guide_copies` in guides.gd (5x, retype 3x, /4, new distance, Undo) has not run in a window.
