"""Revolve (T605, H845, H848): a closed outline spun round an axis in its plane, as FreeCAD's own
PartDesign::Revolution (or PartDesign::Groove when it cuts).

Auto-discovered `RevolveActions`:
- `op_revolve` with `kind == "sphere"` (default): a half circle closed on its axis, spun 360 degrees (or `angle`)
  in a new `PartDesign::Body`. With `normal` (the surface it was put on), the Body's origin is the point where it
  touches that surface and its Z axis is that normal, so a new diameter keeps it sitting there; without, the origin
  is its centre (spheres made before H848, and the `view.sphere_on_surface` preference off). With `support` (the board
  it was put on) it is tied there (sitting.py).
- `kind == "profile"` (Revolve, H847): closed areas spun round `axis` (a line in their plane) by `angle`. `profile` is
  Push/Pull's target (`{rect}`, `{region}`, `{face}`), or `{drawing, normal, areas, close}`: whole drawings split by the
  axis itself, `close` closing their open ends, `areas` a point in each closed area to spin (`_areas_of_drawing`).
  It makes new boards (`body`, then `new_ids` where areas don't share an edge), or goes `into` a board: joined on, or
  with `cut` a Groove. Into a board it goes as a drilled hole does (`edit_site`, `goes_outside`), under the board's
  roundings and screw holes (I110). The sketch's own horizontal axis is the spin axis, so FreeCAD needs no datum.
  The drawing is used up, as Push/Pull's is: its outline lives on in the board's sketch.
Entry points: op_revolve, sphere_feature, read_spin and spin_in_world (a one-copy spin lifted and put back, outside.py)."""
import math

import FreeCAD as App
import Part
import Sketcher

from common import PICK_TOL, Frame, OpError, TOL, V, add_props, board_label, rotation_from, unit, vec
from feature_stack import active_pattern, insertion
from flip import reflection
from naming import set_label
from plane_fit import tie_switches
from sitting import add_place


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
        "support": {
            "required": False, "kind": "string",
            "description": "Sphere with `normal` only: the board it was put on. It is tied to it there (sitting.py, H861): "
                           "it goes along when that board moves or grows, unless `ties.drawn_on_face` is off.",
        },
        "ties": {
            "required": False, "kind": "TieSwitches",
            "description": "The preferences' ties switches it was made under (H699, I125).",
        },
        "profile": {
            "required": False, "kind": "any",
            "description": "kind='profile': what is spun. Push/Pull's target ({rect: RectId}, {region: {...}} or {face: "
                           "FaceRef}), or drawings split along the axis: {drawing: [RectId or LineId], normal: "
                           "UnitDirection, areas: [Point inside each closed area to spin], close?: [[Point, Point]]} "
                           "(`close`: straight lines that close the drawing's open ends).",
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
            "description": "kind='profile': cut the spun shape out of a board (a Groove): `into`, or else the board the "
                           "outline is on.",
        },
        "into": {
            "required": False, "kind": "string",
            "description": "kind='profile': the board the spun shape is joined to, or with `cut` taken out of. Left "
                           "out (and no `cut`): a new board.",
        },
        "outside": {
            "required": False, "kind": "bool", "default": False,
            "description": "With `into`: change this copy of a row or group only, not every copy.",
        },
        "new_ids": {
            "required": False, "kind": "[string]",
            "description": "kind='profile': more new boards, one for each further area that shares no edge with those "
                           "before it, in the order of `areas`.",
        },
        "assembly": {"required": False, "kind": "string"},
        "body": {
            "required": False, "kind": "string",
            "description": "New BodyId for the revolved object (every revolve that isn't into a board).",
        },
    },
    "refers_to": ["assembly", "profile.rect", "profile.face.body", "profile.drawing[]", "profile.region.lines[]", "into", "support"],
    "creates": ["id", "body", "new_ids[]"],
    "tool": "viewport/tools/revolve_tool.gd",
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
            if any([op.get(k) for k in ("profile", "axis", "cut", "into", "outside", "new_ids")]):
                raise OpError("a sphere takes a centre and a diameter, not an outline, an axis or a board to go into")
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
        add_place(body)                             # where its tie to what it sits on lives (made now, for undo)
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
        switches = tie_switches(op)
        support = op.get("support") if op.get("normal") is not None and switches.get("drawn_on_face") else None
        support = self.join_assembly(body, op.get("assembly"), support)
        if support:
            self.seat(bid, support, n, switches)
        return [bid]

    def _revolve_profile(self, op, angle):
        profile, axis, cut = op.get("profile"), op.get("axis"), bool(op.get("cut", False))
        if not isinstance(profile, dict) or not ({"rect", "region", "face", "drawing", "held"} & set(profile)):
            raise OpError("a revolve needs a closed outline: a drawing, drawn lines or a flat face")
        if not isinstance(axis, dict) or "point" not in axis or "direction" not in axis:
            raise OpError("a revolve needs an axis: a point and a direction")
        axis_pt, axis_dir = vec(axis["point"]), unit(vec(axis["direction"]))
        used, resolved = [], None
        if "held" in profile:                       # a one-copy spin put back on its copy (`spin_in_world`)
            faces, n, on = profile["held"]
        elif "drawing" in profile:
            faces, n, on, used, axis_pt, axis_dir = self._areas_of_drawing(profile, axis_pt, axis_dir)
        else:
            resolved = self._resolve_push_target(profile)
            faces, n = [resolved[0]], unit(resolved[1])
            on = resolved[2] or (profile.get("face") or {}).get("body", "")
        about = [on] if on else []
        if abs(axis_dir.dot(n)) > 1e-6 or abs((axis_pt - faces[0].CenterOfMass).dot(n)) > PICK_TOL:
            raise OpError("the axis must lie in the outline's plane", about=about)
        side = unit(n.cross(axis_dir))
        for face in faces:      # crossing the axis would make the solid pass through itself
            reach = [(p - axis_pt).dot(side) for e in face.Edges for p in e.discretize(9)]
            if min(reach) < -TOL and max(reach) > TOL:
                raise OpError("the axis crosses the outline: put it along one side of the outline or beyond it",
                              about=about)
        faces = [self._put_on_axis(face, App.Placement(axis_pt, rotation_from(axis_dir, side, axis_dir.cross(side))))
                 for face in faces]

        into = op.get("into", "") or (on if cut else "")
        if cut and not into:
            raise OpError("a revolve cuts the board its outline is on: draw it on a board's face, "
                          "or turn off cutting to make a new piece")
        spin = (faces, axis_pt, axis_dir, side, angle)
        changed = self._spin_into(op, into, spin, cut) if into else self._spin_new(op, spin)
        if resolved is not None:                    # the drawing is used up, as Push/Pull's is
            face, n, on, pl, loose, geom = resolved
            if pl is not None and loose:
                self._remove_loose_drawing(pl)
            if "region" in profile and "rect" not in profile or (loose and pl is not None and geom and geom[0] == "poly"):
                self.retire_pulled_lines(face, n, on, profile, is_cut=cut)
        for obj in used:
            if self._free(obj, {o.Name for o in used}):
                self._remove_loose_drawing(obj)
        return changed

    # ---------------- the drawing, split along the axis ----------------

    def _areas_of_drawing(self, profile, axis_pt, axis_dir):
        """The areas to spin: (faces, normal, board the drawing is on, its objects, axis point, axis direction). The
        drawings' own edges (arcs and curves stay exact), the axis and the closing lines cut a sheet of their plane;
        `areas` says which pieces. Pieces that share an edge are one face, in the order they were named."""
        from BOPTools.SplitAPI import slice
        ids, n = set(profile["drawing"]), unit(vec(profile["normal"]))
        objs = [o for o in self.doc.Objects if getattr(o, "SSLineId", "") in ids or getattr(o, "RectId", "") in ids]
        missing = ids - {getattr(o, "SSLineId", "") for o in objs} - {getattr(o, "RectId", "") for o in objs}
        if missing or not ids:
            raise OpError("the drawing to spin is gone", about=sorted(missing))
        lines = {getattr(o, "SSLineId", "") for o in objs} - {""}
        edges = [e for o in objs if getattr(o, "SSLineId", "") or o.RectId not in lines
                 for e in self.world_shape(o).Edges]       # a closed chain's filled outline repeats its lines
        on = next((o.OnBody for o in objs if getattr(o, "OnBody", "")), "")
        anchor = edges[0].valueAt(edges[0].FirstParameter)
        if any(abs((p - anchor).dot(n)) > PICK_TOL for e in edges for p in e.discretize(5)):
            raise OpError("the drawing to spin isn't flat: every line of it must lie in one plane", about=sorted(ids))
        flat = lambda p: p - n * (p - anchor).dot(n)
        axis_pt, axis_dir = self._axis_on_drawing(flat(axis_pt), axis_dir, edges)
        foot = lambda p: axis_pt + axis_dir * (p - axis_pt).dot(axis_dir)
        ends = [p for e in edges if not e.isClosed() for p in (e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter))]

        def exact(p):
            """A closing line's end from the window (single precision), on the drawing's own end or on the axis."""
            near = min(ends, key=lambda q: (q - p).Length, default=None)
            return near if near is not None and (near - p).Length <= PICK_TOL else p
        closers = []
        for a, b in profile.get("close") or []:
            a, b = exact(flat(vec(a))), exact(flat(vec(b)))
            a, b = (foot(p) if (foot(p) - p).Length <= PICK_TOL else p for p in (a, b))
            if (b - a).Length > TOL:
                closers.append(Part.makeLine(a, b))
        drawn = Part.Compound(edges + closers)
        sheet = self.ground_region_sheet(drawn, n, edges)
        span = sheet.BoundBox.DiagonalLength
        middle = foot(drawn.BoundBox.Center)
        cuts = edges + closers + [Part.makeLine(middle - axis_dir * span, middle + axis_dir * span)]
        pieces = [f for f in slice(sheet, cuts, "Split", TOL).Faces
                  if all(sheet.OuterWire.distToShape(e)[0] > TOL for e in f.OuterWire.Edges)]
        chosen = []
        for at in profile.get("areas") or []:
            point = flat(vec(at))
            piece = next((f for f in pieces if f.isInside(point, TOL, True)), None)
            if piece is None:
                raise OpError("an area of the drawing to spin isn't closed any more", about=sorted(ids))
            if not any(piece.isSame(f) for f in chosen):
                chosen.append(piece)
        if not chosen:
            raise OpError("nothing to spin: choose a closed area of the drawing", about=sorted(ids))
        side = n.cross(axis_dir)
        height = lambda f: (f.CenterOfMass - axis_pt).dot(side)
        if min(map(height, chosen)) < 0 < max(map(height, chosen)):
            raise OpError("only one side of the centre line can be spun", about=sorted(ids))
        return [self._outline_of(g, n) for g in self._joined(chosen)], n, on, objs, axis_pt, axis_dir

    @staticmethod
    def _axis_on_drawing(point, direction, edges):
        """The axis put exactly on the corners and centres it runs through: the window sends single precision, and an
        outline a hair across its own axis can't be spun."""
        near = []
        marks = [p for e in edges for p in (e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter))]
        marks += [e.Curve.Center for e in edges if isinstance(e.Curve, Part.Circle)]
        for p in marks:
            along = (p - point).dot(direction)
            if (p - point - direction * along).Length <= PICK_TOL:
                near.append((along, p))
        if not near:
            return point, direction
        (low, a), (high, b) = min(near, key=lambda x: x[0]), max(near, key=lambda x: x[0])
        if high - low > 1.0 and (unit(b - a) - direction).Length < 1e-4:
            return a, unit(b - a)
        return a, direction

    @staticmethod
    def _joined(faces):
        """Groups of faces that share an edge, in the order of their first."""
        groups = []
        for face in faces:
            keys = {e.hashCode() for e in face.Edges}
            touching = [g for g in groups if g[1] & keys]
            merged = ([f for g in touching for f in g[0]] + [face], set().union(keys, *(g[1] for g in touching)))
            at = min((groups.index(g) for g in touching), default=len(groups))
            groups = [g for g in groups if g not in touching]
            groups.insert(at, merged)
        return [g[0] for g in groups]

    @staticmethod
    def _outline_of(faces, n):
        """One face bounded by what surrounds `faces`: an edge between two of them, or a loose end inside one, isn't."""
        count = {}
        for f in faces:
            for e in f.Edges:
                if e.Orientation in ("Forward", "Reversed"):
                    count.setdefault(e.hashCode(), []).append(e)
        rim = [es[0] for es in count.values() if len(es) == 1]
        wires = RevolveActions._rings(rim)
        if not wires or not all(w.isClosed() for w in wires):
            raise OpError("the area to spin isn't closed")
        face = Part.makeFace(wires, "Part::FaceMakerBullseye")
        faces = face.Faces
        if len(faces) != 1:
            raise OpError("the area to spin touches itself at a point")
        if faces[0].normalAt(0, 0).dot(n) < 0:
            faces[0].reverse()
        return faces[0]

    @staticmethod
    def _rings(edges):
        """A sliced area's edges as wires, joined by the corners they share. Lines and arcs meet a hair apart (single
        precision), inside the corner's own tolerance; Part.sortEdges remakes an edge drawn the other way round without
        that corner, and the wire then stops at the hair (H874)."""
        ends = lambda e: (e.Vertexes[0].hashCode(), e.Vertexes[-1].hashCode())
        left, wires = list(edges), []
        while left:
            ring = [left.pop(0)]
            start, at = ends(ring[0])
            while at != start:
                i = next((i for i, e in enumerate(left) if at in ends(e)), None)
                if i is None:
                    break
                ring.append(left.pop(i))
                a, b = ends(ring[-1])
                at = b if at == a else a
            wires.append(Part.Wire(ring))
        return wires

    # ---------------- made, joined or cut ----------------

    @staticmethod
    def _points_within(faces, axis_pt, axis_dir, angle):
        """Points inside the solid `faces` make, spread over each outline and round the turn."""
        flat = []
        for face in faces:
            points, triangles = face.tessellate(0.5)
            corners = sorted(([points[i] for i in t] for t in triangles),
                             key=lambda t: -(t[1] - t[0]).cross(t[2] - t[0]).Length)
            for i, t in enumerate(corners[:6]):        # each point costs milliseconds; a boolean goes wrong as a whole
                mid = (t[0] + t[1] + t[2]) * (1 / 3)
                flat += [mid] + [mid + (p - mid) * 0.8 for p in t] * (i == 0)
        turns = 2
        return [axis_pt + App.Rotation(axis_dir, angle * (k + 0.4) / turns).multVec(p - axis_pt)
                for k in range(turns) for p in flat]

    @staticmethod
    def spin_took(base, made, within, spun, cut):
        """Whether FreeCAD's `made` is `base` with the spun solid (its size `spun`, `within` points inside it) cut out of
        it or joined on. Its boolean between two solids turned about one axis, a cove round a leg, now and then does
        nothing and says it's valid (probes/H847-turned-seams)."""
        if made.isNull() or not made.isValid():
            return False
        change = (base.Volume - made.Volume) * (1 if cut else -1)
        if change < -1e-3 or change > spun * 1.001 + 1e-3:
            return False
        if cut:
            return change > 1e-3 and not any(made.isInside(p, 1e-4, False) for p in within)
        return all(made.isInside(p, 1e-4, True) for p in within)

    @staticmethod
    def _other_start(faces, axis_pt, axis_dir, angle):
        """A whole turn again, begun on the far side of the axis: where the first misses something, this doesn't."""
        if angle < 360.0 - TOL:
            return []
        half = App.Placement(V(0, 0, 0), App.Rotation(axis_dir, 180), axis_pt)
        return [f.transformed(half.toMatrix(), True).revolve(axis_pt, axis_dir, angle) for f in faces]

    @staticmethod
    def _spun_size(faces, axis_pt, axis_dir, angle):
        """By Pappus: each outline's area times the way its middle goes."""
        return sum(f.Area * math.radians(angle) * (f.CenterOfMass - axis_pt).cross(axis_dir).Length for f in faces)

    @staticmethod
    def _reaches(shape, within, solids):
        """Whether the spun solids go into `shape` (the points first: a boolean can miss it, as in spin_took)."""
        return any(shape.isInside(p, 1e-4, False) for p in within) or any(
            shape.BoundBox.intersect(s.BoundBox) and shape.common(s).Volume > 1e-3 for s in solids)

    def _put_on_axis(self, face, pose):
        """`face` as its sketch will have it, what comes within TOL of the axis (`pose`'s x) on it (H900)."""
        wires = [Part.Wire(Part.sortEdges([c.toShape() for c in wire])[0]) for wire in self.outline_in_plane(face, pose, on_x=True)]
        out = Part.makeFace(wires, "Part::FaceMakerBullseye").Faces[0]
        out.transformShape(pose.toMatrix(), True)
        if out.normalAt(0, 0).dot(face.normalAt(0, 0)) < 0:
            out.reverse()
        return out

    def _spin_feature(self, c, fr, spin, cut, oid, faces=None):
        """The outline sketched in Body `c` with the axis as its x, and the Revolution or Groove made from it."""
        every, axis_pt, axis_dir, side, angle = spin
        ex, ey = unit(fr.dir(axis_dir)), unit(fr.dir(side))
        pose = App.Placement(fr.pt(axis_pt), rotation_from(ex, ey, ex.cross(ey)))
        faces = faces or every
        sk = self.pd_profile_sketch(c, fr.shape(faces[0]), "Revolve profile", pose=pose, on_x=True)
        for face in faces[1:]:
            self._add_face_wires_to_sketch(sk, fr.shape(face), on_x=True)
        self._keep_sizes(sk)
        feat = c.newObject("PartDesign::Groove" if cut else "PartDesign::Revolution", "Groove" if cut else "Revolution")
        set_label(feat, "Revolve cut" if cut else "Revolve")
        add_props(feat, SSOp=oid, SSOps=oid, SSRevolveKind="profile")
        feat.Profile = (sk, [])
        feat.ReferenceAxis = (sk, ["H_Axis"])      # the sketch's x axis is the spin axis
        feat.Angle = angle
        feat.Reversed = fr.mirrored                 # a mirrored copy's board turns the other way
        feat.Refine = True
        self.set_tip(c, feat)
        return feat

    @staticmethod
    def _keep_sizes(sk):
        """A whole circle or a rectangle square to the axis keeps its sizes as named constraints, for Properties: a circle
        about its centre, a rectangle from its start along the axis and its side nearer the axis."""
        lines, origin = sk.Geometry, (-1, 1)
        if len(lines) == 1 and isinstance(lines[0], Part.Circle):
            at, corner = lines[0].Center, (0, 3)
            sizes = [("Radius", ("Radius", 0, lines[0].Radius))]
        elif len(lines) == 4 and all(isinstance(g, Part.LineSegment) and min(
                abs(g.EndPoint.x - g.StartPoint.x), abs(g.EndPoint.y - g.StartPoint.y)) < TOL for g in lines):
            xs, ys = ([f(getattr(g.StartPoint, c) for g in lines) for f in (min, max)] for c in "xy")
            if min(xs[1] - xs[0], ys[1] - ys[0]) < TOL:
                return
            at, corner = V(xs[0], ys[0], 0), (0, 1)
            corners = [V(x, y, 0) for x, y in ((xs[0], ys[0]), (xs[1], ys[0]), (xs[1], ys[1]), (xs[0], ys[1]))]
            sk.deleteAllGeometry()
            sk.addGeometry([Part.LineSegment(a, b) for a, b in zip(corners, corners[1:] + corners[:1])], False)
            for i in range(4):
                sk.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
                sk.addConstraint(Sketcher.Constraint("Vertical" if i % 2 else "Horizontal", i))
            sizes = [("Length", ("DistanceX", 0, 1, 0, 2, xs[1] - xs[0])), ("Width", ("DistanceY", 1, 1, 1, 2, ys[1] - ys[0]))]
        else:
            return
        for kind, value, axis in (("DistanceX", at.x, -2), ("DistanceY", at.y, -1)):
            if abs(value) < TOL:
                sk.addConstraint(Sketcher.Constraint("PointOnObject", *corner, axis))
            else:
                ends = (*origin, *corner) if value > 0 else (*corner, *origin)
                sk.addConstraint(Sketcher.Constraint(kind, *ends, abs(value)))
        for name, args in sizes:
            sk.renameConstraint(sk.addConstraint(Sketcher.Constraint(*args)), name)

    @staticmethod
    def _spin_failed(feat):
        return not feat.isValid() or feat.Shape.isNull() or not feat.Shape.isValid() or feat.Shape.Volume <= TOL

    def _spin_new(self, op, spin):
        faces, axis_pt, axis_dir, _, _ = spin
        bids = [op.get("body", ""), *(op.get("new_ids") or [])]
        if not bids[0]:
            raise OpError("a revolve needs a body id")
        if len(bids) != len(faces):
            raise OpError(f"the drawing makes {len(faces)} separate piece{'s' if len(faces) > 1 else ''}, "
                          f"not {len(bids)}")
        for bid, face in zip(bids, faces):
            if bid in self.bodies():
                raise OpError(f"body '{bid}' already exists", about=[bid])
            low = min((v.Point - axis_pt).dot(axis_dir) for v in face.Vertexes)
            c = self.new_board(bid, placement=App.Placement(axis_pt + axis_dir * low, App.Rotation()))
            fr = Frame()
            fr.into(c.Placement)
            feat = self._spin_feature(c, fr, spin, False, op["id"], [face])
            self.doc.recompute()
            if self._spin_failed(feat):
                raise OpError("FreeCAD couldn't spin that outline", about=bids)
            self.join_assembly(c, op.get("assembly"))
        return bids

    def _spin_into(self, op, bid, spin, cut):
        faces, axis_pt, axis_dir, _, angle = spin
        board = self.body(bid)
        label = board_label(bid)
        whole = self.world_shape(board)
        solids = [f.revolve(axis_pt, axis_dir, angle) for f in faces]
        within = self._points_within(faces, axis_pt, axis_dir, angle)
        if cut and not self._reaches(whole, within, solids + self._other_start(faces, axis_pt, axis_dir, angle)):
            raise OpError(f"the revolve misses {label}: it would remove nothing", about=[bid])
        if not cut and any(whole.distToShape(s)[0] > TOL for s in solids):
            raise OpError(f"the spun piece doesn't touch {label}: make it a new board instead", about=[bid])
        outside = self.goes_outside(op, board)
        if outside == "stack":
            return self._stack_spin(op, board, spin, cut)
        if outside:
            self._refuse_beside(board, within, solids, label, cut)
        c, _ = self.edit_solid(board, label)
        before = c.Tip.Shape.Volume
        with self.edit_site(op, board, label) as (c, fr):
            under, dress = insertion(c, pattern=active_pattern(c), outside=True) if outside else insertion(c)
            captured = None
            if dress and under is not None:
                captured = self.capture_dressup_stack(dress)
                c.Tip = under
                self.doc.recompute()
            feat = self._spin_feature(c, fr, spin, cut, op["id"])
            took = self.settle_spin(feat)
            if not took and cut and not self._spin_failed(feat) and \
                    abs(feat.Shape.Volume - feat.BaseFeature.Shape.Volume) < 1e-3:
                raise OpError(f"the revolve would remove nothing: it is already outside {label}", about=[bid])
            if not took:
                pieces = len(whole.cut(solids).Solids) if cut else 1
                raise OpError(f"the revolve would cut {label} into {pieces} pieces" if pieces > 1 else
                              f"the revolve would remove all of {label}" if not pieces else
                              f"FreeCAD couldn't spin that outline into {label}", about=[bid])
            if captured:
                self.replay_dressup_stack(c, bid, captured)
        self.doc.recompute()
        change = c.Tip.Shape.Volume - before
        if (change if not cut else -change) < 1e-3:
            raise OpError(f"the revolve would {'remove' if cut else 'add'} nothing: "
                          f"it is already {'outside' if cut else 'inside'} {label}", about=[bid])
        changed = []
        self.note_edited(changed, op, bid, c, board)
        return changed

    def _spin_start(self, feat):
        """The turn and the switch that starts a full turn on the other side of its axis."""
        if feat.TypeId in ("Part::Cut", "Part::Fuse"):
            return self.plain_tool(feat.Tool), "Symmetric"
        return feat, "Midplane"

    def settle_spin(self, feat):
        """Try a whole turn from either side of its axis, leaving the sketch where it was drawn."""
        tool, prop = self._spin_start(feat)
        whole = abs(getattr(tool.Angle, "Value", tool.Angle)) >= 360.0 - TOL
        for opposite in (False, True) if whole else (False,):
            if getattr(tool, prop) != opposite:
                setattr(tool, prop, opposite)
            self.doc.recompute()
            if self._spin_right(feat):
                return True
        return False

    def spins_made(self):
        """Spin results and their inputs. A failed cut can leave the previous result in place."""
        out = {}
        for f in self.doc.Objects:
            if (f.TypeId in ("PartDesign::Revolution", "PartDesign::Groove") and f.BaseFeature is not None
                    and getattr(f, "SSRevolveKind", "") == "profile" and f.Profile):
                out[f.Name] = (f.Shape.hashCode(), f.BaseFeature.Shape.hashCode(), f.Profile[0].Shape.hashCode())
            elif f.TypeId in ("Part::Cut", "Part::Fuse") and getattr(f, "SSOutsideTarget", "") and \
                    self.plain_tool(f.Tool).TypeId == "Part::Revolution":
                out[f.Name] = (f.Shape.hashCode(), f.Tool.Shape.hashCode())
        return out

    def mend_spins(self, before, op):
        """An edit can bring the seams together or move a cove clear of its leg. Retry before refusing the size."""
        for name, now in self.spins_made().items():
            if name not in before or before[name] == now:
                continue
            feat = self.doc.getObject(name)
            if name in self.past_tip() or self._spin_right(feat):
                continue
            tool, prop = self._spin_start(feat)
            opposite = getattr(tool, prop)
            if self.settle_spin(feat):
                continue
            if op["type"] == "property_edit":
                raise OpError("That size makes the revolve miss its board or leaves an invalid turn", about=[op["body"]])
            setattr(tool, prop, opposite)
            self.doc.recompute()

    def _spin_right(self, feat):
        if self._spin_failed(feat):
            return False
        stack = feat.TypeId in ("Part::Cut", "Part::Fuse")
        if not stack and feat.BaseFeature is None:
            return True
        tool = self.plain_tool(feat.Tool) if stack else feat
        sk = tool.Source if stack else feat.Profile[0]
        faces = Part.makeFace([Part.Wire(es) for es in Part.sortEdges(sk.Shape.Edges)], "Part::FaceMakerBullseye").Faces
        backwards = tool.Angle < 0 if stack else feat.Reversed
        axis_dir = sk.Placement.Rotation.multVec(V(-1 if backwards else 1, 0, 0))
        turn = (faces, sk.Placement.Base, axis_dir, abs(tool.Angle) if stack else feat.Angle.Value)
        within = self._points_within(*turn)
        if stack:
            mirrors = []
            image = feat.Tool
            while image != tool:
                mirrors.append(reflection(image.Base, image.Normal))
                image = image.Source
            for plane in reversed(mirrors):
                within = [plane.multVec(p) for p in within]
        base = Part.getShape(feat.Base) if stack else feat.BaseFeature.Shape
        return self.spin_took(base, feat.Shape, within, self._spun_size(*turn),
                              feat.TypeId in ("PartDesign::Groove", "Part::Cut"))

    def _refuse_beside(self, board, within, solids, label, cut):
        """A one-copy spin in a row's own Body goes on after its pattern, so it mustn't reach the copies beside it."""
        for other in self.bodies().values():
            if other is board or self.outside_scope(other) != self.outside_scope(board) or other.BodyId == board.BodyId:
                continue
            shape = self.world_shape(other)
            if self._reaches(shape, within, solids):
                raise OpError(f"the revolve in {label} would {'cut' if cut else 'join'} the board beside it too: "
                              f"double-click into the group to change {label} on every copy", about=[board.BodyId])

    def _stack_spin(self, op, board, spin, cut):
        """A spin on one copy in a group or Draft row: a Part::Revolution of its sketch, taken out of the group in one
        Part::Cut (or added to it)."""
        faces, axis_pt, axis_dir, side, angle = spin
        stack = self._stack_top(board)
        frame = stack[1]
        fr = self.mirror_frame(board)
        site = self.mirror_site(board) or frame
        ex, ey = unit(fr.dir(axis_dir)), unit(fr.dir(side))
        pose = App.Placement(fr.pt(axis_pt), rotation_from(ex, ey, ex.cross(ey)))
        title = "Revolve cut" if cut else "Revolve"
        sk = self.pd_profile_sketch(None, fr.shape(faces[0]), "Revolve profile", pose=pose, on_x=True)
        for face in faces[1:]:
            self._add_face_wires_to_sketch(sk, fr.shape(face), on_x=True)
        self._keep_sizes(sk)
        self.follow_frame(sk, site, pose)
        tool = self.doc.addObject("Part::Revolution", "RevolveCutter")
        set_label(tool, f"{title} cutter")
        tool.Source = sk
        tool.Solid = True
        tool.Angle = -angle if fr.mirrored else angle
        tool.Symmetric = self._starts_opposite(self.world_shape(board), spin, cut)
        for prop, at in (("Base", "Placement.Base"), ("Axis", "Placement.Rotation * vector(1; 0; 0)")):
            tool.setExpression(prop, f"{sk.Name}.{at}")
        if (owner := frame.getParentGeoFeatureGroup()) is not None:
            owner.addObject(sk)
            owner.addObject(tool)
        sk.Visibility = tool.Visibility = False
        return self._stack_boolean(op, board, stack, [tool], "Revolve", title, "cut" if cut else "join", not cut)

    def _starts_opposite(self, base, spin, cut):
        """Whether a whole turn has to start on the far side of the axis for FreeCAD to cut or join it right."""
        faces, axis_pt, axis_dir, _, angle = spin
        if angle < 360.0 - TOL:
            return False
        within = self._points_within(faces, axis_pt, axis_dir, angle)
        solids = [f.revolve(axis_pt, axis_dir, angle) for f in faces]
        return not self.spin_took(base, base.cut(solids) if cut else base.fuse(solids), within,
                                  self._spun_size(faces, axis_pt, axis_dir, angle), cut)

    # ---------------- one copy's own, lifted and put back (outside.py) ----------------

    def read_spin(self, feat, rec, local):
        """A one-copy spin as it stands, in its copy's own frame (`local`: from the feature's coordinates)."""
        tool = None if feat.TypeId.startswith("PartDesign::") else self.plain_tool(feat.Tool)
        sk = feat.Profile[0] if tool is None else tool.Source
        shape = Part.makeFace(Part.makeCompound([Part.Wire(es) for es in Part.sortEdges(sk.Shape.Edges)]),
                              "Part::FaceMakerBullseye")
        shape.transformShape(local.toMatrix(), True)
        turn = local.multiply(sk.Placement)
        angle = feat.Angle.Value if tool is None else tool.Angle
        backwards = feat.Reversed if tool is None else angle < 0
        rec.update(spun=list(shape.Faces), axis_at=turn.Base, axis_along=turn.Rotation.multVec(V(1, 0, 0)),
                   normal=turn.Rotation.multVec(V(0, 0, 1)), angle=abs(angle),
                   backwards=bool(backwards))
        return rec

    def spin_in_world(self, op, rec, place):
        """The op that makes a lifted spin again where its copy is now (`place`: its frame to the world)."""
        way = -1 if rec["backwards"] != place.mirrored else 1
        for key in ("spun", "axis_at", "axis_along", "backwards"):
            op.pop(key, None)
        op.update(into=rec["body"], cut=bool(rec.get("cut")),
                  profile={"held": ([place.shape(f) for f in rec["spun"]], unit(place.dir(rec["normal"])), rec["body"])},
                  axis={"point": list(place.pt(rec["axis_at"])), "direction": list(unit(place.dir(rec["axis_along"])) * way)})
        return op
