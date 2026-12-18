### H627 — A screw grid on curved faces (T400)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: large | Builds on: H626
Kind: feature
Item: T400
Completes: T400
References: T400, T392, T401, docs/proposals/T392-curved-face-grid.md, probes/H624-curved-grid/

Today (2026-12-18): H624's proposal (docs/proposals/T392-curved-face-grid.md) and probe: a grid measured on the wood
(s = arc length across the curve, t = distance along the straight direction), exact for cylinders and extruded
curves; the probe builds the bundle's board (R 1212 mm, arc 1648 mm) and its 429 points lie on the face. Hole today
snaps on a curved face through the flat-plane grid, so neighbouring points come out unevenly spaced.
Touches: worker/serve.py, docs/protocol.md, tools/protocol_map.py, worker/test_link_composite.py, viewport/inference.gd, viewport/tools/hole_tool.gd,
viewport/presenter.gd, viewport/tests/quick/hole.gd, viewport/tests/quick/hole_tool.gd, viewport/test_tool_context.gd
(not viewport/test_tools.gd: cases go in tests/quick/hole_tool.gd)

Request:
- Build the proposal's "Suggested build" steps 1–3: the worker's `face_grid(body, face)` frame for cylinders and
  extruded curves (a protocol row); `Inference.on_curved_grid` used by Hole when the hovered face isn't flat; the
  grid drawn on hover, following the curve.
- Count s from the board's edge, as the probe does, behind one tunable: William hasn't chosen yet between the edge
  and the middle of the curve (T401).
- Cones and spheres: not this job (the proposal's fallback stays as today).
- Tests: grid points lie on the face; spacing even along the arc; the first point at the edge; a hole placed on the
  grid lands where the viewport showed it (P21).
- Try it by hand in the built app if computer use is already allowed; otherwise write exact steps in the response.

Response — claude-spruce-1218-025318 (sonnet-coder), 2026-12-18: branch claude/h627-curved-face-grid-build. Built steps 1-3.
- Worker: `worker/face_grid.py` (`ruled_frame`, `face_grid`), `on_face_grid` in serve.py, protocol 83 (`face_grid` ask: FaceRef in, `frame` {kind "ruled", t_dir, length_s, length_t, profile polyline within 0.01 mm of the curve, cum arc lengths} or null with a `reason`). One path for cylinders and any extruded curve: the face's two profile edges must be the same curve moved by a straight line; s starts at the profile end lower in (x, y, z), t at the lower profile edge. Cones, spheres, whole cylinders and flat faces answer null (today's flat grid stays).
- Window: `Inference.on_curved_grid` (+ `curved_st`, `curved_point`, `curved_normal`, `curved_origin`), tunable `CURVED_GRID_FROM` ("edge" | "middle", T401), the same third-of-a-step catch and J hold as the flat grid. Presenter keeps the frames per document state, asks once on first hover (never while edits are in flight) and re-snaps when the answer lands; `show_curved_grid` draws the grid lines on the face (slate, SURFACE_GRID) and hides the flat one. Hole's `_target` goes through `ctx.pick.curved_grid`.
- Tests: worker/test_face_grid.py (11: profile on the true face to 1e-6, arc length, t, order, flat and closed faces null); quick `hole_tool_grid` in tests/quick/hole_tool.gd (frame, snapped hover on the face at whole steps, grid drawn and flat grid hidden, points on face and one arc step apart, first point at the edge, op sits on the shown point, FreeCAD's hole wall stands round the axis through it); face_grid request refused with its request_id on another window's model (test_link_composite).
Changed from the brief: Touches lacked worker/face_grid.py (new), worker/protocol_spec.py, viewport/requests.gd, viewport/main.gd, viewport/tool_context.gd, docs/dependency-map.md (regenerated); added them; the request, its spec and its reply route can't exist without them (P73).
Changed from the brief: the quick case sits in hole_tool.gd only; viewport/tests/quick/hole.gd and test_tool_context.gd needed no case beyond the capability list (`curved_grid`).
Behaviour choices: a face without a frame (answer pending, cone, sphere) keeps today's flat grid (G10: no surprise); grid lines show within six steps of the cursor; s counts from the edge pending T401 (G03: SketchUp has no curved grid, so nothing to follow).
Follow-up: a BLIND hole into a curved side (fillet face of a board) removes nothing yet FreeCAD reports ok (a through hole there works; found while testing, probe: blind depth 10 at 40 degrees on a 60 mm fillet, volume change 0.0). The tests use through. Needs its own job (a "removes nothing" refusal exists but didn't fire).
Follow-up: grid on cones/spheres (proposal options 3-4) waits for William.
Not tried by hand in the built app (no computer use). Steps: BUILD_THE_APP.sh; draw a rectangle, pull 80, Fillet (F) the top front edge at 60; Hole tool (`H`?) hover the rounded face: faint slate grid following the curve appears, the marker jumps to whole 10 mm steps from the board's lower edge and along it; click: the hole sits on the marker; hover a cylinder's side: no change from today.
For the integrator: protocol bumped to 83 (hello example regenerated); H626's branch is the base (merge it first).
Result: green; quick test 1601 passed (viewport) plus feature lanes, worker test_face_grid 11 passed, link composite 149 passed; Hole on a curved face now snaps to an arc-length grid drawn on hover (new `face_grid` ask, protocol 83).
