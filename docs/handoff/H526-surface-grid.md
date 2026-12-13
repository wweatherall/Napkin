### H526 — A faint grid on the surface under the cursor, showing the snap points there

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's bundle `2026-12-12 140602` ("it would be nice if there was a faint grid at the current zoom level
on whatever surface you are on so that you can get an idea of what snap points you are on"); I63/H439 (the grid snap
step follows the zoom), H505 (grid fade), G20 (colours), P107.

Draft (C13): hovering a face (a board's top, a wall, the ground) with a drawing tool or Guide shows, on that face only,
a faint grid of the current snap step, fading out from the cursor over about a hand's width of screen; the snapped
point is where its lines cross. It follows the face's own plane and edges, not the world axes, when the face is turned.

Touches: viewport/grid.gd, viewport/presenter.gd, viewport/inference.gd, viewport/overlay.gdshader, viewport/palette.gd,
viewport/tests/quick/

Request:
1. Build the draft above: the same step as the snap uses at this zoom (`Inference.grid`), on the face under the cursor,
   faint and fading with distance from the cursor; gone when nothing is hovered or the tool doesn't snap to grid.
2. Lines lie on the face with the overlay shader's bias (no z-fighting) and cost nothing noticeable per frame (say the
   frame time before and after).
3. A quick-test step: on a turned board's face, the grid's crossings are the points the snap gives.

Result line: the surface grid, and the frame time.

Response (claude-cherry-1212-224702), branch claude/h526-surface-grid:
- grid.gd: `show_surface(point, normal, step)` / `hide_surface()`: one 2x2 quad on the hit face, a spatial shader with the overlay's depth bias; lines at multiples of the step on the axes the normal doesn't point along (as `Inference.on_grid` snaps them), faded from the cursor over 130 screen px (`SURFACE_GRID_PX`).
- presenter.gd `show_marker` drives it for any marker with a body and normal (rect, circle, polygon, line, arc, guide); `_process` hides it with the marker. palette.gd: `SURFACE_GRID` (slate, the grid's meaning).
- Changed from the brief: main.gd gets one line (`pres.grid.snaps_to_grid`, the window's grid toggle handed to the grid, no reach-through). overlay.gdshader and inference.gd untouched: the shader is a const in grid.gd beside the ground grid's.
- Test: quick section `surface_grid` (8 checks): flat top and a turned board's face, the snapped point is a crossing; off with grid snap off and off every face. Quick green (1321 passed).
- Frame time: no per-frame work beyond one quad draw; a cursor-move update measured 1.7 us. Not tried by hand in the real app.

Result: the surface grid is built and tested; updating it costs 1.7 us per cursor move, drawing is one 4-vertex quad.
