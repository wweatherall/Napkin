### H363 — Curve: FreeCAD Sketcher's B-spline by control points, a variant of the Line tool

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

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

Response (Claude worker): done as briefed, branch claude/h363-curve-line-variant. Line tool VARIANTS Line/Curve (L again or the arrow, icons light and dark), `curve` op in new worker/curve.py (protocol 48), live window draft from `profiles.gd bspline_points`, scenario 99_curves, quick section curve; the fast test passes (quick 764, scenario 2004).
Changed from the brief: also touched worker/model.py (`_add_face_wires_to_sketch` discretized a B-spline edge into lines, so a pushed curve face came out faceted; it now keeps the exact B-spline), worker/object_properties.py (a curve drawing's kind), viewport/measure_box.gd (Return with nothing typed calls the tool's `enter_pressed`), viewport/document.gd (`r` IDs), viewport/history.gd, worker/test_op_contracts.py (sample poles), viewport/tests/quick/variants.gd, arc.gd, guides.gd, line.gd (L on an active Line tool now flips the variant, so those tests start from `m.set_tool("select")`), quick_runner.gd (curve in lane 6), viewport/tests/curve_cases.json (FreeCAD's points, from probes/H363-curve/make_cases.py), docs/dependency-map.md regenerated. Minimum is four control points.
Result: op `curve`: `plane`, `poles: [[x,y,z],...]` (at least four, world mm; first = plane origin), `snap_start?`, `snap_end?`. One degree-3 clamped uniform-knot BSplineCurve with its poles exposed, Block-constrained, in Lines. Largest difference between the window's points and FreeCAD's: 1.5e-5 mm (single precision), scenario checks FreeCAD still gives the fixture to 1e-9. A line + curve loop pushes to an exact 61,200 mm3 board (area 3,060 x 20); a single curve closed by clicking its start pushes too. Not done: Curve with fewer than four points (quadratic) and the control-point edit handles.
