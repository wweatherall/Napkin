### H473 — Tools: unit directions go to FreeCAD unrounded, so drafts on tilted faces match (after H469)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H469 (Rotate fixed the same way: `Geo.clean_normal`, sent as `[n.x, n.y, n.z]`), H467; P21; G01.

Today: H469 found Rotate's axis was rounded to 0.001 a component by `Geo.arr3`, tilting a turn about a tilted face by
up to 0.018 mm from its draft. Other tools send unit normals the same way (H469's list): polygon_tool.gd:196,
rect_tool.gd:331/336, push_tool.gd:523/835, move_tool.gd:316 (Mirror's plane normal).

Touches: viewport/tools/polygon_tool.gd, viewport/tools/rect_tool.gd, viewport/tools/push_tool.gd,
viewport/tools/move_tool.gd, viewport/tests/quick/polygon.gd, viewport/tests/quick/rect.gd,
viewport/tests/quick/push.gd, viewport/tests/quick/move.gd. Added when it went on the board: viewport/model_files.gd.

Request:
1. For each, first a check on a face of a board turned about a tilted axis (H469's `_check_turned_board_axis` is the
   pattern) comparing draft and FreeCAD; say which ones failed before.
2. Send those directions the way H469 does. X/Y/Z directions still read `[0,0,1]` in the journal (G14).

What can fail:
- Each tool's tilted-face case agrees within 0.01 mm.
- Axis-aligned journal entries unchanged.

Result line: which tools mismatched before, and the checks after.
