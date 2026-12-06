### H304 — Guides pulled off an axis or a drawn line are parallel guide lines

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: small

Completes: T245 | Builds on: H302

References: I90 (the Guide tool: drag from an edge for a parallel guide, from a point for a guide point); William,
2026-12-06, in his notes: "Guide lines should make lines that are parallel to the line it was pulled off of (it makes a dot
if you pull along it)". His model 04_Napkin_Drawings/morror array holes.FCStd shows it: its first five ops are
guides drawn before any board existed, pulled off the red and green axes, and all five are points (no
`direction`). Read that file's journal, don't edit it.

Today: guide_tool.gd `click` takes its direction from the snap's `edge_direction`. A board's outline edge gives
one; the model axes and drawn lines (line and arc ops, ctx.model's saved lines) don't, so the guide falls back to a
point. A drag along the edge it started on projects to zero offset (`_drag` removes the along-edge part).

Reading path: viewport/tools/guide_tool.gd; viewport/inference.gd where `edge_direction` is set (around lines 107
and 293) and how the axes and saved lines are snapped to; viewport/tests/quick/ (the guide section H302 added).

Touches: viewport/tools/guide_tool.gd, viewport/inference.gd, viewport/tests/quick/ (the guide section),
viewport/tools/CLAUDE.md.

Request:
1. Starting on a model axis (away from the origin) or on a saved straight line, the guide is a parallel guide line,
   offset in the plane the cursor moves in (the ground for the red and green axes), as from a board edge. The
   axes and saved straight lines give `edge_direction` through inference, so every tool's snapping stays one engine
   (I03b).
2. Starting on an edge's end or midpoint, or on the origin, stays a guide point, as I90 says.
3. A drag mostly along the edge it started on makes a guide point at that distance along the edge (SketchUp's
   tape measure), instead of nothing: decide "along" by the angle between the drag and the edge (say within 15°,
   a named constant), and say what you chose.

Checks: quick guide step: a guide pulled off the red axis at (500, 0, 0) to (500, 300, 0) is a guide with a
`direction` of ±(1, 0, 0) through y = 300; one pulled off a saved line likewise; a drag along a board edge from its
middle makes a guide point on that edge. Quick test and gate pass.

Result line: how axes and saved lines now give a direction; the along-edge angle chosen.

Kind: fix

---

Response (Gemini, 2026-12-06):
Branch: `gemini/h304-guides-off-axes-and-lines` | Commit: `43a6366b`

Result: Model axes (`Vector3.ZERO` to `Geo.axis_vector(ax) * AXIS_LENGTH` with `AXIS_LENGTH = 2000.0`) are checked in `viewport/inference.gd:point()` as `"on edge"` candidates after board/profile/saved-line edges (so saved straight lines in `pres.loose_lines` and model axes both return `edge_direction`, while `Vector3.ZERO` is added as an `"endpoint"` candidate when not already present so starting on the origin stays a guide point); along-edge drags in `viewport/tools/guide_tool.gd` use `ALONG_EDGE_DEG = 15.0` (`_is_along_edge`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`: passed (`QUICK 623 passed, 0 failed in 48.5 s`, all 33 feature suites passed).
- `tools/TEST_BEFORE_MERGING.sh`: `GATE PASS` (`QUICK 623 passed, 0 failed in 67.8 s`, 0 known failures, 504 s total).
