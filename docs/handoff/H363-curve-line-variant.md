### H363 — Curve: FreeCAD Sketcher's B-spline by control points, a variant of the Line tool

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T299

References: William, 2026-12-07: "a Bezier curve tool ... we're going to probably need that to make custom profiles.
It can go underneath the line tool"; asked which is native to FreeCAD's sketch: "It's best not to go too over our skis
on this one." So: Sketcher's own cubic B-spline by control points, nothing beyond it (no pen handles, no
interpolation through points). I97 (variants behind the toolbar arrow), I58 (Line), G01, G02, A03, I98/T298 (the
profile editor, H362, will use it).

Today: Line (viewport/tools/line_tool.gd, no VARIANTS) sends one `line` op per segment (worker/line.py, docs/protocol.md
~282 `line`: plane, end, outline? on the closing segment; `polygon_face`, `region_face`, `native_region` make the
faces). worker/naming.py ~29/45 names line and arc geometry. Probe 2026-12-07 (FreeCAD 1.1.4): a Sketcher sketch
rejects Part.BezierCurve ("Unsupported geometry type"), takes Part.BSplineCurve (degree 3; a Bezier's toBSpline is
exact: 4 poles, knots [0, 1]); a B-spline closed with a line is a valid closed wire and Pads to one valid solid (4 ms).

Reading path: line_tool.gd and arc_tool.gd whole (arc is the curved-segment pattern); worker/line.py; how an arc
joins a line loop today (the arc op and region faces); docs/protocol.md `line` and `arc` rows; viewport/tools/CLAUDE.md.

Touches: viewport/tools/line_tool.gd, worker/line.py, worker/naming.py, worker/protocol_spec.py, docs/protocol.md,
viewport/main.gd and worker/serve.py (PROTOCOL_VERSION), viewport/regions.gd, viewport/profiles.gd,
viewport/icons/ (curve icons), viewport/icons/build_icons.py, worker/test_op_contracts.py,
worker/scenario/99_op_registry.py, worker/scenario/99_curves.py (new), viewport/tests/quick/ (a curve step),
viewport/tools/CLAUDE.md, worker/CLAUDE.md.

Request:
1. Line tool `VARIANTS`: Line (default) and Curve, with icons (light and dark; tools/check_icon_contrast.py).
2. Curve, as FreeCAD's Sketcher does it: click control points on the drawing plane (snapping as Line does); the
   curve is a cubic B-spline through the first and last points, pulled by the ones between; the control polygon shows
   dashed; Return or a double-click finishes, Esc cancels, clicking the start closes it. Its ends snap and join lines
   and arcs like any segment, so a loop of lines, arcs and curves becomes a face you can Push/Pull.
3. Worker: a `curve` op (plane, poles in world mm) adding one Part.BSplineCurve (degree 3, clamped) to the drawing's
   sketch, exactly as a Sketcher B-spline by control points, editable in FreeCAD with its poles; naming as "Curve".
4. Draft at once (G01): the window draws the same curve (evaluate the clamped cubic B-spline itself; a test compares
   its points with FreeCAD's, P21).
Checks: scenario: an open curve, a closed loop of line + curve that Push/Pulls to a valid solid, undo and reopen;
quick step drawing a curve and pushing the face; the P21 comparison; full feature tests.

Result line: the op shape and the comparison's largest difference.

Kind: feature
