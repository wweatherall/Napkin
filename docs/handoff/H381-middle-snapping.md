### H381 — Middle snapping: face centres in the snap engine (I104)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

Item: T307
Completes: T307

References: I104 (William, 2026-12-08: "snapping to the middles of pieces, middle to middle snapping"), I03b (one
snap engine for every tool), I19 (point snaps beat the grid), G03, G05.

Today: `viewport/inference.gd` `point()` offers, in order, endpoints, then edge and arc midpoints, then guide
crossings, points on edges and guides, then the grid (I19). There is no snap to the middle of a face or a board, so
lining up two boards centre to centre takes a guide or arithmetic.

Reading path: inference.gd `point`, `_nearest_visible`, `_visible`, `pick`; viewport/tools/move_tool.gd `_begin_move`
(the start point) and `_move_move` (the end point); viewport/tests/quick/snap.gd.

Touches: viewport/inference.gd, viewport/tests/quick/snap.gd

Request:
1. After the midpoint pass, add a "centre" pass: the centre of the planar face under the cursor (the face `pick`
   hits), offered when the cursor is within `SNAP_PX` of it on screen. Use the face's outline (the board's display
   edges on that face's plane) to find it: the middle of its bounding rectangle in the face's own plane is enough
   for rectangles; for any other outline use the area centroid. Faces of drawings count; curved faces don't.
2. The kind is `"centre"`: the snap marker shows it differently from an endpoint or midpoint (reuse the marker code;
   pick a shape, not a new colour), and the status line says "centre".
3. Every tool that uses `point()` gets it with no change of its own. Check Move: grab a board by its top face's
   centre and drop it on another board's top-face centre, and the two centres line up.
4. Endpoints and midpoints still win when they are within reach (they come first).
Checks: a feature-free quick step in snap.gd: hovering near a 300 x 200 board's top-face centre snaps to it with kind
"centre"; hovering near a corner still snaps to the endpoint; a Move from one board's face centre to another's leaves
the centres equal within 0.01 mm.

What can fail:
- Faces hidden behind a board: only visible centres count (`_visible`).
- A face with a hole (a mortise): the bounding-rectangle centre is still right for rectangles; say what you chose.
