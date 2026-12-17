"""Saved curved drawings by control points (H363, T299).

Auto-discovered `CurveActions`: `op_curve` creates one Block-constrained native cubic `Part.BSplineCurve` (clamped,
uniform knots, FreeCAD Sketcher's B-spline by control points, with its poles exposed) in `Lines` (`SSLineId`,
`OnBody`), refusing non-finite, off-plane, repeated or too few points.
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
        "snap_start": {"required": False, "kind": "bool", "default": False, "viewport_only": True},
        "snap_end": {"required": False, "kind": "bool", "default": False, "viewport_only": True},
    },
    "refers_to": ["plane.on.body"],
    "creates": ["id"],
    "tool": "viewport/tools/line_tool.gd",
}


def bspline(poles):
    """The clamped cubic B-spline through the first and last of `poles`, uniform knots."""
    n = len(poles)
    knots = [i / (n - 3) for i in range(n - 2)]
    curve = Part.BSplineCurve()
    curve.buildFromPolesMultsKnots(poles, [4] + [1] * (len(knots) - 2) + [4], knots, False, 3)
    return curve


class CurveActions:
    def op_curve(self, op):
        spec = op["plane"]
        raw = op["poles"]
        if len(raw) < 4 or any(len(p) != 3 for p in raw):
            raise OpError("a curve needs at least four control points")
        pts = [vec(p) for p in raw]
        if any(not math.isfinite(c) for p in pts for c in p):
            raise OpError("curve needs finite control points")
        origin, x, y, n, on = self.plane_from(spec)
        if any(abs((p - origin).dot(n)) > TOL for p in pts):
            raise OpError("curve points must lie on the drawing plane")
        if on:
            _, source, _ = self.resolve_face(spec["on"])
            origin -= n * (origin - source.Vertexes[0].Point).dot(n)
        local = [V((p - origin).dot(x), (p - origin).dot(y), 0) for p in pts]
        if any((a - b).Length < TOL for a, b in zip(local, local[1:])):
            raise OpError("curve control points must not repeat")
        if (local[0] - local[-1]).Length < TOL and len(local) < 5:
            raise OpError("a closed curve needs at least three distinct control points")
        sketch = self.doc.addObject("Sketcher::SketchObject", "Curve")
        sketch.Label = op["id"]
        sketch.Placement = App.Placement(origin, rotation_from(x, y, n))
        sketch.addGeometry(bspline(local), False)
        sketch.exposeInternalGeometry(0)
        sketch.addConstraint(Sketcher.Constraint("Block", 0))
        add_props(sketch, SSLineId=op["id"], OnBody=on)
        self.group("Lines", "Lines").addObject(sketch)
        self.doc.recompute()
        return []
