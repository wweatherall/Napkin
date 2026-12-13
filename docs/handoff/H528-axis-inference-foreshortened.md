### H528 — Guide: a parallel guide can leave the face it started on, along the axis you follow

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's bundle `2026-12-12 140720` and his words, 2026-12-12: "why is the guide going on z when I move my
mouse inline with the y?" and "green is y right? It is near perpendicular to z. If you look at the start point vs where
the mouse is going it seems like it's wanting to go on the y". The cause (integrator, from the code): with no arrow
lock, `guide_tool.gd` `_drag`'s free branch intersects the cursor ray with the plane of the face the drag started on
(`state.normal`) and slides the offset into it. He started on the board's front face, whose normal is Y, so Y was never
available and his motion along Y landed on Z. G03 (SketchUp's Tape Measure offsets a parallel guide in any direction
square to the edge, by inference), I90, T314 (arrow locks), P107.

Touches: viewport/tools/guide_tool.gd, viewport/tools/tool.gd, viewport/inference.gd,
viewport/test_tools.gd, viewport/tests/quick/, viewport/tests/suites/infer.gd, tests/reference/infertest. Added when it went on the board: viewport/model_files.gd.

Request:
1. William, 2026-12-12: "an edge should give you a parallel guide on two axes". Dragging from an edge, the parallel
   guide's offset goes along either of the two axes square to the edge (an edge along X: Y or Z), whichever the cursor
   follows from the start point (`ctx.pick.axis` with those two axes, with `RELEASE_DEG` hysteresis so it doesn't
   flicker), whichever face the drag started on. For an edge on no model axis (a sloped edge), the two directions are
   the start face's in-plane square and its normal. Off both (neither inferred), fall back to the start face's plane
   as now. The marker and tooltip say which ("on green axis").
2. Replay 140720: from William's camera, starting on that front face and moving along Y gives a guide offset along Y.
3. A guide point (dragging along the edge) and the arrow locks keep working as now.
4. Quick-test steps for 1 and 2. If an infertest reference changes, say where and why.

Result line: 140720 before and after.
