### H469 — Rotate: the turn FreeCAD makes is the turn the draft showed (axis sent unrounded)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H467 (the mismatch it found), H456 (Rotate drafts from the action), H449 (turned boards); P21; G01.

Today: a turn about a face of a board that's already turned (an axis that isn't X, Y or Z) lands up to 0.017 mm away
from its draft (mismatch record f4a24398; tolerance 0.01 in `viewport/mismatch_log.gd`). H467's likely cause:
`RotateTool.commit_turn` sends `"axis": Geo.arr3(n)`, which rounds each component of the unit axis to 0.001, while
the draft turns about the unrounded axis: up to ~7e-4 rad of tilt, 0.02 mm at 400 mm. Not reproduced yet.

Reading path: `python3 tools/job.py mismatches` (the rotate record) → `viewport/tools/rotate_tool.gd` (`commit_turn`,
the prediction) → `Geo.arr3` → the worker's `op_rotate` (does it round or renormalise?).

Touches: viewport/tools/rotate_tool.gd, viewport/tests/quick/rotate.gd, viewport/test_tools.gd

Request:
1. Reproduce first: a quick check that turns a board about a face of an already-turned board and compares the
   draft's bounds with FreeCAD's (P21). It should fail on main.
2. Send the axis at full precision (or make the draft turn about exactly the axis it sends: whichever keeps the
   journal readable, G14; say which). Check whether any other tool sends a unit direction through `Geo.arr3` the
   same way; name them under Follow-up rather than changing them.

What can fail:
- The turned-board case above: draft and FreeCAD agree within 0.01 mm (`Check: viewport/tests/quick/rotate.gd`).
- An X/Y/Z turn's journal entry still reads as before (no 0.9999999 noise).

Result line: the check before and after, and which way you fixed it.

## Response (claude)

Branch claude/h469-rotate-axis-precision. Fixed the second way: the draft turns about exactly the axis it sends. `state.axis` is `Geo.clean_normal(...)` (1e-6, X/Y/Z exact) and `commit_turn` sends `[n.x, n.y, n.z]` instead of `Geo.arr3(n)` (0.001 rounding). Journal still reads `[0,0,1]` for axis turns.

Result: new check `_check_turned_board_axis` in viewport/tests/quick/rotate.gd (board pre-turned about a tilted axis, 77° turn about its top face): before, FreeCAD bbox z min -62.87 vs draft -62.888 (0.018 mm, fails); after, passes. Quick suite green (1264 + features).

Follow-up (not changed): other tools send unit normals through `Geo.arr3`: polygon_tool.gd:196, rect_tool.gd:331/336, push_tool.gd:523/835, move_tool.gd:316 (mirror plane normal).
