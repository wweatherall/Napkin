### H526 — A faint grid on the surface under the cursor, showing the snap points there

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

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
