"""Revolve (T605, H845): PartDesign::Revolution inside a PartDesign::Body.

Auto-discovered `RevolveActions`:
- `op_revolve` builds a `PartDesign::Revolution` of a sketch in a new `PartDesign::Body`.
  - `kind == "sphere"` (default): a half circle closed on its axis, revolved 360 degrees (or `angle`)
    around the Z axis through `center`. The Body's local origin is the sphere's centre.
  - `kind == "profile"`: general revolution for H847 (any closed outline `profile`, an `axis` in its
    plane, and any `angle`).
Entry points: op_revolve, is_sphere_body, sphere_radius."""
import math

import FreeCAD as App
import Part
import Sketcher

from common import OpError, TOL, V, add_props, unit, vec
from naming import set_label


CONTRACTS = [{
    "type": "revolve",
    "fields": {
        "kind": {
            "required": False, "kind": "string",
            "choices": ["sphere", "profile"], "default": "sphere",
            "description": "Revolution kind: 'sphere' (half-circle closed on its axis) or 'profile' (closed outline).",
        },
        "center": {
            "required": False, "kind": "Point",
            "description": "Sphere centre in model mm (required when kind is 'sphere').",
        },
        "diameter": {
            "required": False, "kind": "number", "unit": "length", "min": 0.01,
            "description": "Sphere diameter in mm (required when kind is 'sphere').",
        },
        "profile": {
            "required": False, "kind": "any",
            "description": "Closed outline drawing for kind='profile': {rect: RectId}.",
        },
        "axis": {
            "required": False, "kind": "any",
            "description": "Revolution axis for kind='profile': {point: Point, direction: UnitDirection}.",
        },
        "angle": {
            "required": False, "kind": "number", "unit": "angle", "min": 0.01, "max": 360.0,
            "default": 360.0,
            "description": "Revolution angle in degrees.",
        },
        "body": {
            "required": True, "kind": "string",
            "description": "New BodyId for the revolved object.",
        },
    },
    "refers_to": [],
    "creates": ["id", "body"],
    "tool": "viewport/tools/sphere_tool.gd",
}]


def is_sphere_body(obj):
    """True when `obj` (a PartDesign::Body) holds a sphere revolution."""
    if obj is None or getattr(obj, "TypeId", "") != "PartDesign::Body":
        return False
    return any(
        o.TypeId == "PartDesign::Revolution" and getattr(o, "SSRevolveKind", "") == "sphere"
        for o in getattr(obj, "Group", ())
    )


def sphere_feature(obj):
    """Return the sphere PartDesign::Revolution in a Body, or None."""
    if obj is None or getattr(obj, "TypeId", "") != "PartDesign::Body":
        return None
    for o in getattr(obj, "Group", ()):
        if o.TypeId == "PartDesign::Revolution" and getattr(o, "SSRevolveKind", "") == "sphere":
            return o
    return None


def sphere_diameter(obj):
    """Return the sphere's diameter in mm from its sketch's Diameter constraint, or None."""
    feat = sphere_feature(obj)
    if feat is None or not getattr(feat, "Profile", None):
        return None
    sk = feat.Profile[0]
    for c in getattr(sk, "Constraints", ()):
        if c.Name == "Diameter":
            return float(c.Value)
    return None


class RevolveActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_revolve(self, op):
        oid = op["id"]
        kind = op.get("kind", "sphere")
        bid = op.get("body", "")
        if not bid:
            raise OpError("revolve needs a body id")
        angle = float(op.get("angle", 360.0))
        if not math.isfinite(angle) or angle <= TOL or angle > 360.0 + TOL:
            raise OpError("revolve angle must be between 0 and 360 degrees", about=[bid])
        angle = min(angle, 360.0)

        if kind == "sphere":
            if op.get("profile") is not None or op.get("axis") is not None:
                raise OpError("a sphere does not take profile or axis", about=[bid])
            return self._revolve_sphere(op, oid, bid, angle)
        if kind == "profile":
            return self._revolve_profile(op, oid, bid, angle)
        raise OpError(f"unknown revolve kind '{kind}'", about=[bid])

    def _revolve_sphere(self, op, oid, bid, angle):
        center_raw = op.get("center")
        diameter_raw = op.get("diameter")
        if center_raw is None:
            raise OpError("sphere needs a center point", about=[bid])
        if diameter_raw is None:
            raise OpError("sphere needs a diameter", about=[bid])
        diameter = float(diameter_raw)
        if not math.isfinite(diameter) or diameter < 0.001:
            raise OpError("sphere diameter must be larger than 0", about=[bid])
        r = diameter / 2.0
        center = vec(center_raw)

        body = self.new_board(bid, placement=App.Placement(center, App.Rotation()))
        sk = body.newObject("Sketcher::SketchObject", "SphereProfile")
        set_label(sk, "Sphere profile")
        sk.MapMode = "Deactivated"
        # Sketch in the Body's XZ plane so V_Axis points along +Z (poles at top and bottom).
        sk.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(1, 0, 0), 90.0))
        arc = Part.ArcOfCircle(Part.Circle(V(0, 0, 0), V(0, 0, 1), r), -math.pi / 2.0, math.pi / 2.0)
        line = Part.LineSegment(V(0, r, 0), V(0, -r, 0))
        sk.addGeometry(arc, False)
        sk.addGeometry(line, False)
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 1, 1, 2))
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))
        sk.addConstraint(Sketcher.Constraint("PointOnObject", 0, 2, -2))
        sk.addConstraint(Sketcher.Constraint("PointOnObject", 0, 1, -2))
        dc = sk.addConstraint(Sketcher.Constraint("Diameter", 0, diameter))
        sk.renameConstraint(dc, "Diameter")

        rev = body.newObject("PartDesign::Revolution", "Revolution")
        set_label(rev, "Sphere")
        add_props(rev, SSOp=oid, SSRevolveKind="sphere")
        rev.Profile = (sk, [])
        rev.ReferenceAxis = (sk, ["V_Axis"])
        rev.Angle = angle
        self.set_tip(body, rev)

        self.doc.recompute()
        if rev.Shape is None or rev.Shape.isNull() or not rev.Shape.isValid() or rev.Shape.Volume <= 0:
            raise OpError("could not build sphere", about=[bid])
        return [bid]

    def _revolve_profile(self, op, oid, bid, angle):
        profile = op.get("profile")
        axis = op.get("axis")
        if not isinstance(profile, dict) or not profile.get("rect"):
            raise OpError("revolve profile needs a closed drawing ({rect: id})", about=[bid])
        if not isinstance(axis, dict) or "point" not in axis or "direction" not in axis:
            raise OpError("revolve needs an axis with point and direction", about=[bid])
        axis_pt = vec(axis["point"])
        axis_dir = unit(vec(axis["direction"]))

        resolved = self._resolve_push_target(profile)
        wf, n = resolved[0], unit(resolved[1])
        origin = wf.CenterOfMass
        if abs(axis_dir.dot(n)) > 1e-3:
            raise OpError("revolve axis must lie in the drawing's plane", about=[bid])
        if abs((axis_pt - origin).dot(n)) > 0.1:
            raise OpError("revolve axis must lie in the drawing's plane", about=[bid])

        ex = axis_dir
        ey = unit(n.cross(ex))
        body = self.new_board(bid, placement=App.Placement(axis_pt, App.Rotation()))
        sk = body.newObject("Sketcher::SketchObject", "RevolveProfile")
        set_label(sk, "Revolve profile")
        sk.MapMode = "Deactivated"
        from common import rotation_from
        sk.Placement = App.Placement(V(0, 0, 0), rotation_from(ex, ey, n))
        # Shift profile edges into the sketch's local frame (origin = axis_pt).
        local_face = wf.copy()
        local_face.transformShape(App.Placement(axis_pt, rotation_from(ex, ey, n)).inverse().toMatrix())
        self._add_face_wires_to_sketch(sk, local_face)

        rev = body.newObject("PartDesign::Revolution", "Revolution")
        set_label(rev, "Revolve")
        add_props(rev, SSOp=oid, SSRevolveKind="profile")
        rev.Profile = (sk, [])
        rev.ReferenceAxis = (sk, ["H_Axis"])
        rev.Angle = angle
        self.set_tip(body, rev)

        self.doc.recompute()
        if rev.Shape is None or rev.Shape.isNull() or not rev.Shape.isValid() or rev.Shape.Volume <= TOL:
            raise OpError("could not build revolution — check that the outline does not cross its axis", about=[bid])
        return [bid]
