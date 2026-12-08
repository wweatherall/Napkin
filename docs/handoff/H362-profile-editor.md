### H362 — The graph-paper profile editor

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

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

Response: Built the docked editor (viewport/profile_editor.gd): 20 mm / 1 in square with 1 mm and 5 mm (1/16, 1/4 in) grids, reference face, side face and edge marked, Line (L), 2-Point Arc (A: start, end, then a point it bulges through) and Curve (C, Return ends, 4+ poles), snaps (ends, grid, tangent, 45 degree line, square edges and corners, each named at the cursor), Mirror 45 (M) live, Symmetric / Asymmetric badge, violet (cut) or amber (add) shading, Undo / Clear / Save / Use now. The strip's "+ New profile" opens it; Edit, Duplicate and Delete sit beside the pressed profile (Edit and Delete for your own only). Refusals say why in red and save nothing. Quick 843 pass.
Findings: arcs must be saved unrounded: 1e-8 mm gaps make FreeCAD's pipe "not one sound solid" (probes/H362-drawn-ogee). Vector2 is single precision, so arc maths is in plain floats. The smooth ogee is not symmetric across the 45 degree line (it is rotated 180 degrees about the centre), so it is drawn with Mirror off; Mirror suits chamfers, coves and anything crossing the diagonal square-on.
Changed from the brief: new ctx.ui.profile_editor and profile_strip's on_manage (tool_context.gd, test_tool_context.gd, main.gd: the ui parts); library gained remove / copy_of. Add shows the same curve and corner as Cut (the strip's glyph shows the add curve turned half way round): the editor edits the stored segments.
Not done: light-theme shots; Profile add draw-and-use in the window; typed lengths in the editor.
Result: screenshots scratch/napkin-quick.88qLQY/vp1/shots/profiles_7_editor_empty.png, profiles_8_editor_symmetric.png, profiles_8_editor_ogee.png, profiles_9_editor_cut.png. A drawn ogee saves [{"arc":{"a0":1.39717749443983,"a1":88.6028225055602,"c":[0.487500032410024,-0.0124999675899758],"r":0.512652383169606}},{"arc":{"a0":-178.602810729372,"a1":-91.3971892706283,"c":[0.512500075623406,1.01250007562341],"r":0.512652493805099}}] (the preset's two arcs, to the grid's 0.05).
