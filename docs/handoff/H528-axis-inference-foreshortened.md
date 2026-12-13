### H528 — Guide: a parallel guide can leave the face it started on, along the axis you follow

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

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

Result: 140720 before: start=(400.0, 0.0, 812.8) -> point=(400.0, 0.0, 470.0), kind=grid (offset -342.8 mm along Z on front face); 140720 after: start=(400.0, 0.0, 812.8) -> point=(400.0, 280.0, 812.8), kind=on green axis (offset +280.0 mm along Y).

Response:
- Updated `viewport/tools/guide_tool.gd` `_drag` (`mode == "free"` when dragging from an edge) to check `ctx.pick.point` first, then infer along the two directions square to the edge:
  - For an axis-aligned edge (`_edge_axis(edge_direction) >= 0`), `ctx.pick.axis` infers between the two square model axes `[(ea + 1) % 3, (ea + 2) % 3]` with `RELEASE_DEG` hysteresis, placing the offset via `ctx.pick.axis_dest` and setting the marker/tooltip to `"on <color> axis"` with the matching axis guide line.
  - For a sloped edge (`_edge_axis(edge_direction) < 0`), `_infer_direction` infers between `[normal.cross(edge_direction).normalized(), normal.normalized()]` with `RELEASE_DEG` hysteresis (using `"on <color> axis"` when a direction is a model axis, else `"square to edge"` / `"normal to face"`).
  - When neither direction is inferred, falls back to the start face's plane (`state.normal`) as before; dragging along the edge still makes a guide point and arrow locks remain unchanged.
- Updated `viewport/tests/quick/guides.gd`:
  - Adjusted `guides_fillet_corner` expected X from `80.0` to `83.0` because `ctx.pick.axis_dest` snaps the travelled distance from `start.x = 13.0` to the 10 mm grid (`13.0 + 70.0 = 83.0`).
  - Added `guides_140720`, `guides_two_axes` (Y/Z inference, 10 deg `RELEASE_DEG` hysteresis, face-plane fallback), and `guides_sloped_edge` (60 mm chamfered corner on top face).
- No `infertest` reference changed.
- Verified with `tools/TEST_YOUR_CODE_FAST.sh`: parse passed (19 s), 19 feature suites passed (0 failed), and QUICK 1329 passed, 0 failed in 43.8 s.
