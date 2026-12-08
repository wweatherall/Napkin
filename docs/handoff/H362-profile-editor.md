### H362 — The graph-paper profile editor

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T298

References: I98 (William's ruling and its H357 decisions), docs/proposals/T293-edge-profiles.md and .svg (the design William approved 2026-12-07: one number scales uniformly, W,D stretches; user library plus a copy embedded in each model; docked graph-paper editor drawing only the open curve with a 45 degree mirror; pick then type, drag later), probes/H357-profiles/ (README.md, results.md, probe.py, probe_limits.py: what FreeCAD 1.1.4 does), I97, H356 (Chamfer: the pattern to follow), G01, G02, G10, A03.

Today (rechecked 2026-12-07 after H361 merged): profiles are picked from the presets (sent by the worker in
`hello`, protocol 49) and the user library, `viewport/profile_library.gd`, which already has `entries`, `find`,
`user_profiles`, `save_user`, `points` (segments to a polyline, B-spline segments included), `reflect` (the 45 degree
mirror) and `symmetric`: reuse them rather than writing new ones (C06). The strip's "+ New profile" button
(`viewport/ui.gd`, the strip's `on_new`) and `viewport/tools/fillet_tool.gd` (the "editor is coming (H362)" status
line, ~line 242) are where the editor opens; replace that placeholder text. A used profile's segments already go into
the op. There's no way to draw a profile yet.

Reading path: the proposal section 3; viewport/tools/line_tool.gd and arc_tool.gd (the feel to match); profile_library.gd;
viewport/CLAUDE.md drawing rules.

Touches: viewport/profile_editor.gd (new), viewport/ui.gd, viewport/main.gd, viewport/profile_library.gd (new, from H361),
viewport/tools/fillet_tool.gd, viewport/tests/quick/profiles.gd (new, from H361), viewport/CLAUDE.md.

Request: the docked graph-paper editor as approved: the square with 1 mm and 5 mm grids (following model units), the
reference and side faces and the corner marked; Line, 2-Point Arc and Curve (H363: Sketcher's B-spline
by control points) with the 3D tools' feel; snaps to grid, the
square's edges and corner, tangent continuation and the 45 degree line; Mirror 45 degrees draws the other half live;
the Symmetric / Asymmetric badge; shading for cut and added material (I85's palette); Save, Edit, Duplicate, Delete,
Use now; the profile goes into the library and, when used, into the op (H360's segments).
Checks: quick steps drawing a symmetric and an asymmetric profile, saving, using it on an edge; screenshots.

Result line: screenshot paths and the segment data a drawn ogee saves.

Kind: feature
