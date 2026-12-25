"""Revolve (T605, H845, H848): a closed outline spun round an axis in its plane, as FreeCAD's own
PartDesign::Revolution (or PartDesign::Groove when it cuts).

Auto-discovered `RevolveActions`:
- `op_revolve` with `kind == "sphere"` (default): a half circle closed on its axis, spun 360 degrees (or `angle`)
  in a new `PartDesign::Body`. With `normal` (the surface it was put on), the Body's origin is the point where it
  touches that surface and its Z axis is that normal, so a new diameter keeps it sitting there; without, the origin
  is its centre (spheres made before H848, and the `view.sphere_on_surface` preference off).
- `kind == "profile"` (Revolve, H847): any closed outline (`profile`: a drawing `{rect}`, drawn lines `{region}`
  or a board's flat face `{face}`, as Push/Pull's target), spun round `axis` (a line in the outline's plane) by
  `angle`: a new board `body`, or with `cut` a Groove in the board the outline is on. The sketch's own horizontal
  axis is the spin axis, so FreeCAD needs no datum.
Entry points: op_revolve, sphere_feature."""
import math

import FreeCAD as App
import Part
import Sketcher

from common import Frame, OpError, TOL, V, add_props, board_label, rotation_from, unit, vec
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
        "normal": {
            "required": False, "kind": "UnitDirection",
            "description": "Sphere only: the outward normal of the surface it sits on. It touches that surface at "
                           "center - normal * diameter / 2 and keeps touching it when its diameter changes (H848). "
                           "Left out: it is centred on `center` and grows round it.",
        },
        "profile": {
            "required": False, "kind": "any",
            "description": "kind='profile': the closed outline, as Push/Pull's target: {rect: RectId}, "
                           "{region: {...}} or {face: FaceRef}.",
        },
        "axis": {
            "required": False, "kind": "any",
            "description": "kind='profile': the spin axis {point: Point, direction: UnitDirection}, a line in the "
                           "outline's plane that doesn't cross it.",
        },
        "angle": {
            "required": False, "kind": "number", "unit": "angle", "min": 0.01, "max": 360.0,
            "default": 360.0,
            "description": "Revolution angle in degrees, counter-clockwise looking down the axis.",
        },
        "cut": {
            "required": False, "kind": "bool", "default": False,
            "description": "kind='profile': cut the spun shape out of the board the outline is on (a Groove) "
                           "instead of making a new board.",
        },
        "body": {
            "required": False, "kind": "string",
            "description": "New BodyId for the revolved object (every revolve but a cut).",
        },
    },
    "refers_to": ["profile.rect", "profile.face.body"],
    "creates": ["id", "body"],
    "tool": "viewport/tools/sphere_tool.gd",
}]


def sphere_feature(obj):
    """The sphere PartDesign::Revolution in a Body, or None."""
    for o in getattr(obj, "Group", ()) if getattr(obj, "TypeId", "") == "PartDesign::Body" else ():
        if o.TypeId == "PartDesign::Revolution" and getattr(o, "SSRevolveKind", "") == "sphere":
            return o
    return None


def _sphere_sketch(body, r, diameter, at_pole):
    """The half circle on the Body's Z axis, in its XZ plane, fully constrained: centred on the Body's origin, or
    (`at_pole`) with its bottom pole there, so changing the Diameter keeps that pole in place."""
    sk = body.newObject("Sketcher::SketchObject", "SphereProfile")
    set_label(sk, "Sphere profile")
    sk.MapMode = "Deactivated"
    # The sketch's vertical axis is the Body's +Z, so the poles are at the top and bottom.
    sk.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(1, 0, 0), 90.0))
    c = V(0, r if at_pole else 0, 0)
    sk.addGeometry(Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), r), -math.pi / 2.0, math.pi / 2.0), False)
    sk.addGeometry(Part.LineSegment(c + V(0, r, 0), c - V(0, r, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 1, 1, 2))
    if at_pole:
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))     # the bottom pole on the origin
        sk.addConstraint(Sketcher.Constraint("PointOnObject", 0, 3, -2))    # the centre above it
    else:
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))     # the centre on the origin
        sk.addConstraint(Sketcher.Constraint("PointOnObject", 0, 1, -2))
    sk.addConstraint(Sketcher.Constraint("PointOnObject", 0, 2, -2))
    sk.renameConstraint(sk.addConstraint(Sketcher.Constraint("Diameter", 0, diameter)), "Diameter")
    return sk


class RevolveActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_revolve(self, op):
        kind = op.get("kind", "sphere")
        angle = float(op.get("angle", 360.0))
        if not math.isfinite(angle) or angle <= TOL or angle > 360.0 + TOL:
            raise OpError("a revolve turns between 0 and 360 degrees", about=[op.get("body", "")])
        angle = min(angle, 360.0)
        if kind == "sphere":
            if op.get("profile") is not None or op.get("axis") is not None or op.get("cut"):
                raise OpError("a sphere takes a centre and a diameter, not an outline or an axis")
            return self._revolve_sphere(op, angle)
        if kind == "profile":
            return self._revolve_profile(op, angle)
        raise OpError(f"unknown revolve kind '{kind}'")

    def _revolve_sphere(self, op, angle):
        bid = op.get("body", "")
        if not bid:
            raise OpError("a sphere needs a body id")
        if op.get("center") is None or op.get("diameter") is None:
            raise OpError("a sphere needs a centre and a diameter", about=[bid])
        diameter = float(op["diameter"])
        if not math.isfinite(diameter) or diameter < TOL:
            raise OpError("a sphere's diameter must be more than 0", about=[bid])
        r = diameter / 2.0
        center = vec(op["center"])
        if op.get("normal") is not None:
            n = unit(vec(op["normal"]))
            pose = App.Placement(center - n * r, App.Rotation(V(0, 0, 1), n))
        else:
            pose = App.Placement(center, App.Rotation())
        body = self.new_board(bid, placement=pose)
        sk = _sphere_sketch(body, r, diameter, op.get("normal") is not None)
        rev = body.newObject("PartDesign::Revolution", "Revolution")
        set_label(rev, "Sphere")
        add_props(rev, SSOp=op["id"], SSRevolveKind="sphere")
        rev.Profile = (sk, [])
        rev.ReferenceAxis = (sk, ["V_Axis"])
        rev.Angle = angle
        self.set_tip(body, rev)
        self.doc.recompute()
        if rev.Shape.isNull() or not rev.Shape.isValid() or rev.Shape.Volume <= 0:
            raise OpError("FreeCAD couldn't make that sphere", about=[bid])
        return [bid]

    def _revolve_profile(self, op, angle):
        profile, axis, cut = op.get("profile"), op.get("axis"), bool(op.get("cut", False))
        if not isinstance(profile, dict) or not ({"rect", "region", "face"} & set(profile)):
            raise OpError("a revolve needs a closed outline: a drawing, drawn lines or a flat face")
        if not isinstance(axis, dict) or "point" not in axis or "direction" not in axis:
            raise OpError("a revolve needs an axis: a point and a direction")
        resolved = self._resolve_push_target(profile)
        world_face, n = resolved[0], unit(resolved[1])
        on = resolved[2] or (profile.get("face") or {}).get("body", "")
        axis_pt, axis_dir = vec(axis["point"]), unit(vec(axis["direction"]))
        if abs(axis_dir.dot(n)) > 1e-6 or abs((axis_pt - world_face.CenterOfMass).dot(n)) > 0.01:
            raise OpError("the axis must lie in the outline's plane", about=[on] if on else [])
        # The outline must stay on one side of the axis: crossing it would make the solid pass through itself.
        side = unit(n.cross(axis_dir))
        reach = [(v.Point - axis_pt).dot(side) for v in world_face.Vertexes] + \
                [(e.valueAt(e.FirstParameter + (e.LastParameter - e.FirstParameter) * t) - axis_pt).dot(side)
                 for e in world_face.Edges for t in (0.25, 0.5, 0.75)]
        if min(reach) < -TOL and max(reach) > TOL:
            raise OpError("the axis crosses the outline: put it along one side of the outline or beyond it",
                          about=[on] if on else [])

        if cut:
            if not on:
                raise OpError("a revolve cuts the board its outline is on: draw it on a board's face, "
                              "or turn off cutting to make a new piece")
            c, fr, changed = self._on_board("revolve", on)
        else:
            bid = op.get("body", "")
            if not bid:
                raise OpError("a revolve needs a body id")
            if bid in self.bodies():
                raise OpError(f"body '{bid}' already exists", about=[bid])
            c = self.new_board(bid, placement=App.Placement(axis_pt, App.Rotation()))
            fr = Frame()
            fr.into(c.Placement)
            changed = [bid]
        ex, ez = unit(fr.dir(axis_dir)), unit(fr.dir(n))
        pose = App.Placement(fr.pt(axis_pt), rotation_from(ex, ez.cross(ex), ez))
        sk = self.pd_profile_sketch(c, fr.shape(world_face), "Revolve profile", pose=pose)
        feat = c.newObject("PartDesign::Groove" if cut else "PartDesign::Revolution", "Groove" if cut else "Revolution")
        set_label(feat, "Revolve cut" if cut else "Revolve")
        add_props(feat, SSOp=op["id"], SSRevolveKind="profile")
        feat.Profile = (sk, [])
        feat.ReferenceAxis = (sk, ["H_Axis"])      # the sketch's x axis is the spin axis
        feat.Angle = angle
        self.set_tip(c, feat)
        self.doc.recompute()
        if feat.Shape.isNull() or not feat.Shape.isValid() or feat.Shape.Volume <= TOL:
            raise OpError(f"FreeCAD couldn't spin that outline{' into ' + board_label(on) if cut else ''}",
                          about=changed)
        return changed
