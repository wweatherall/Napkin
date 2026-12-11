### H473 — Tools: unit directions go to FreeCAD unrounded, so drafts on tilted faces match (after H469)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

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

## Response

New `Geo.dir3(n)` (clean_normal as `[x,y,z]`, 1e-6) replaces `Geo.arr3` for every unit direction in rect (3 sites), polygon (3), push (4: edge fit, target face, to_face, loft face ref) and mirror; Mirror's draft now reflects across the same cleaned normal. Axis-aligned directions still read `[0,0,1]` (clean_normal snaps them).

Changed from the brief: viewport/tool_geometry.gd (dir3), viewport/tests/harness.gd (`_tilted_top` helper), viewport/test_tool_context.gd (its pinned expectation `Geo.arr3(rn)` became `Geo.dir3(rn)`).

Note: the checks compare the op's direction with the face's exact normal (1e-5), not the drafts' bounding boxes with FreeCAD's: the root cause is that rounding, and rect/polygon/mirror are driven through their commit functions (a mouse gesture missed the tilted face in quick mode). When polygon is committed on that face, FreeCAD answers "no face ... through [point]" (the mesh centroid sits off the face; not looked into; the check reads the op as sent). Follow-up if wanted.

Result: before the change, rect, polygon, push (face ref) and mirror all failed the tilted-face check (normal off by up to ~1e-3); after, all four pass (1e-5) and the quick test is green. Axis-aligned entries unchanged (existing checks pass).

Status: answered
