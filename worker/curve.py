"""Saved curved drawings by control points (H363, T299).

Auto-discovered `CurveActions`: `op_curve` creates one Block-constrained native `Part.BSplineCurve` (cubic, or a single bend from three points; clamped,
uniform knots, FreeCAD Sketcher's B-spline by control points, with its poles exposed) in `Lines` (`SSLineId`,
`OnBody`; `closed`: one periodic B-spline, smooth all the way round, H807), refusing non-finite, off-plane, repeated or too few points.
Entry points: op_curve."""
import math

import FreeCAD as App
import Part
import Sketcher

from common import OpError, TOL, V, add_props, rotation_from, vec


CONTRACT = {
    "type": "curve",
    "fields": {
        "plane": {"required": True, "kind": "Plane"},
        "poles": {"required": True, "kind": "[[number, number, number]]", "unit": "length", "movement": "[Point]"},
        "closed": {"required": False, "kind": "bool", "default": False},
        "snap_start": {"required": False, "kind": "bool", "default": False, "viewport_only": True},
        "snap_end": {"required": False, "kind": "bool", "default": False, "viewport_only": True},
    },
    "refers_to": ["plane.on.body"],
    "creates": ["id"],
    "tool": "viewport/tools/line_tool.gd",
}


def bspline(poles):
    """The clamped B-spline through the first and last of `poles`, uniform knots: cubic, or quadratic from three."""
    degree = min(3, len(poles) - 1)
    spans = len(poles) - degree
    knots = [i / spans for i in range(spans + 1)]
    curve = Part.BSplineCurve()
    curve.buildFromPolesMultsKnots(poles, [degree + 1] + [1] * (spans - 1) + [degree + 1], knots, False, degree)
    return curve


def periodic_bspline(poles):
    """The closed cubic B-spline pulled by `poles` (uniform knots, one more knot than poles, periodic): smooth all the
    way round, with no corner. It doesn't pass through the poles (H807)."""
    n = len(poles)
    curve = Part.BSplineCurve()
    curve.buildFromPolesMultsKnots(poles, [1] * (n + 1), [i / n for i in range(n + 1)], True, 3)
    return curve


class CurveActions:
    def op_curve(self, op):
        spec = op["plane"]
        raw = op["poles"]
        closed = bool(op.get("closed", False))
        if len(raw) < 3 or any(len(p) != 3 for p in raw):
            raise OpError("a curve needs at least three control points")
        pts = [vec(p) for p in raw]
        if any(not math.isfinite(c) for p in pts for c in p):
            raise OpError("curve needs finite control points")
        origin, x, y, n, on, pts = self.project_to_plane(
            spec, pts, "curve points must lie on the drawing plane"
        )
        local = [V((p - origin).dot(x), (p - origin).dot(y), 0) for p in pts]
        if any((a - b).Length < TOL for a, b in zip(local, local[1:] + (local[:1] if closed else []))):
            raise OpError("curve control points must not repeat")
        if not closed and (local[0] - local[-1]).Length < TOL and len(local) < 5:
            raise OpError("a closed curve needs at least three distinct control points")
        sketch = self.doc.addObject("Sketcher::SketchObject", "Curve")
        sketch.Label = op["id"]
        sketch.Placement = App.Placement(origin, rotation_from(x, y, n))
        sketch.addGeometry(periodic_bspline(local) if closed else bspline(local), False)
        sketch.exposeInternalGeometry(0)
        # On clamped open curves with interior knots (6+ poles), FreeCAD 1.1.4's PlaneGCS solver fails randomly on the
        # exposed BSplineKnotPoint constraints (17% unblocked, 15% batch-blocked, ~1/450 blocked one-by-one, H843).
        # Deleting the exposed knot points keeps the exact B-spline and every exposed pole circle intact at DoF 0.
        if not closed:
            for g in range(sketch.GeometryCount - 1, 0, -1):
                if sketch.Geometry[g].TypeId == "Part::GeomPoint":
                    sketch.delGeometry(g)
        # With the spline itself blocked, a periodic one never solves beside its exposed poles (-3, probes/H807): block
        # the exposed pole geometry in one batch, which holds the spline in place the same way.
        sketch.addConstraint([Sketcher.Constraint("Block", g) for g in range(1, sketch.GeometryCount)])
        add_props(sketch, SSLineId=op["id"], OnBody=on)
        self.group("Lines", "Lines").addObject(sketch)
        self.doc.recompute()
        return []
