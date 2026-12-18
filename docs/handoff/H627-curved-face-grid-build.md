### H627 — A screw grid on curved faces (T400)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: large | Builds on: H626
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
