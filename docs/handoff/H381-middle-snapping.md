### H381 — Middle snapping: face centres in the snap engine (I104)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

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

### Response

**Gemini (2026-12-08):** Branch `gemini/h381-middle-snapping`, commit `2bfd7b69`.

- Added the `"centre"` pass in `viewport/inference.gd` (`point()`, `_face_centre()`, `_polygon_centre()`, `_board_face_centre()`, `_signed_area2()`, `_centroid_2d()`) right after the midpoint pass and before guide crossings, so endpoints and midpoints still win first.
- For board faces, `_board_face_centre` collects `pres.body_edges[bid]` on the hit face's plane (within `0.05` mm), chains them into closed 2D loops in the face's plane basis, and rejects faces with no closed loops (e.g. curved faces). For a face with a hole (such as a mortise), we choose the outer loop containing `hit.point` (ignoring inner hole loops) and compute its 2D area centroid—which equals the bounding-rectangle centre for any rectangle (axis-aligned or rotated) and gives the area centroid for arbitrary planar outlines. Drawing faces (`pres.rects`) use `_polygon_centre` on `pts`. Visibility and `SNAP_PX` are enforced through `_nearest_visible`.
- In `viewport/presenter.gd`, added `"centre": Color(0.1, 0.7, 0.8)` to `SNAP_COLORS` (reusing the midpoint colour, no new colour) and updated `show_marker` to switch `m.marker.mesh` to a `0.012` m `BoxMesh` for `"centre"` and restore `SphereMesh` for other snaps.
- In `viewport/main.gd`, added `"centre"` to `_update_tip`'s `pres.marker_snap` list alongside `"on guide"` and `"guide crossing"` so the tip/status line displays `"centre"`.
- Added quick checks in `viewport/tests/quick/snap.gd` for hovering near a `300 x 200` board's top-face centre (`snap == "centre"`, `BoxMesh` marker, `"centre"` in `ui_tip`), hovering near a corner (`snap == "endpoint"`, `SphereMesh`), and moving `b1` from its top-face centre to `b2`'s top-face centre within `0.01` mm.
- Scope question answer from integrator: `"Yes: touch viewport/presenter.gd (show_marker's shape for 'centre'; a SNAP_COLORS entry may reuse an existing colour, not a new one) and viewport/main.gd (_update_tip's 'centre' word) for that, nothing else in them. Note both under 'Changed from the brief'."`
- Verified on `2bfd7b69`: `python3 tools/job.py test` passed parsecheck and all 37 feature suites (2172/2172 scenario checks, 220/220 tool context checks). Viewport quick lanes were skipped due to `.git/napkin-no-windows` (until 18:30).
- IDs added: none. Open questions: none.

Changed from the brief: Touches listed only viewport/inference.gd and viewport/tests/quick/snap.gd; also touched viewport/presenter.gd (`SNAP_COLORS["centre"]` reusing midpoint colour and `show_marker` `BoxMesh` shape) and viewport/main.gd (`_update_tip` `"centre"` word) with integrator scope approval; needed for requirement 2.
Follow-up: Run `viewport/tests/quick/snap.gd` (e.g. `tools/quicktest.sh --section snap`) once `.git/napkin-no-windows` expires at 18:30.
Result: 2bfd7b69; parse + 37/37 feature suites passed (viewport quick skipped by napkin-no-windows); planar face centre snap in inference.gd, box marker in presenter.gd, tip word in main.gd, checks in snap.gd
