"""What an edge tool cuts (T552): the shape of a fillet or a chamfer, apart from the steps every edge tool shares
(fillet.py: the edges, one copy or all, a resize of the same edges, under the screw holes, the stops between boards).
A router profile is the third shape (profiles.py `Drawn`): it has a `section` too, and FreeCAD sweeps it.

Each shape answers the same questions, given the model `m` for its geometry helpers:
- `feature`, `Name`: the FreeCAD dress-up that makes it on whole edges; `what`, `verb`: its words in a refusal.
- `label`: its step's name, sizes and all.
- `fits(m, solid, names)`, `refusal(m, solid, names, label)`: whether FreeCAD can make it on these edges, and why not.
- `unmade(label)`: the refusal when the size fits but FreeCAD's own step failed all the same.
- `sides(m, solid, names)`: the edges by the FlipDirection each needs, {flip: [names]}.
- `put(feature, flip)`: set the dress-up's own sizes and label.
- `setbacks(m, solid, name)`: how far it reaches across the two faces beside an edge, as Part::Fillet and Part::Chamfer
  take them.
- `kept`: what the step remembers that its sketch doesn't say: a profile's name and sizes, as JSON.
- `section(faces, fr)`: the corner it cuts away, across an edge between two flat faces: (a, b, across). `a` and `b` reach
  from the edge along the first and the second face; `across(pa, pb)` draws the line between their ends in a sketch, the
  edge at its origin. A cut that stops along the edge pushes this section (H717). `fr` is world -> the board's frame."""
import math

import Sketcher

from common import App, OpError, Part, TOL, V, _mm
from naming import set_label


def fillet_label(radius):
    return f"Fillet {_mm(radius)} mm"


def chamfer_label(size, size2=None, angle=None):
    tail = f"{_mm(size)} mm" if size2 is None and angle is None else (
        f"{_mm(size)} x {_mm(size2)} mm" if size2 is not None else f"{_mm(size)} mm at {_mm(angle)}°")
    return f"Chamfer {tail}"


def face_turn(faces):
    """The angle between the two faces' outward normals."""
    return math.acos(max(-1.0, min(1.0, faces[0]["normal"].dot(faces[1]["normal"]))))


def straight(pa, pb):
    return [Part.LineSegment(pa, pb)]


def draw_section(sketch, along, a, b, across):
    """Draw a section (`section` above) in `sketch`, which looks back along the edge; returns the sketch's rotation. The
    two legs from the edge are its first and last lines: a mitre reads them (fillet.py `_mitre_profile`)."""
    rotation = App.Rotation(V(0, 0, 1), -along)

    def flat(v):
        v = rotation.inverted().multVec(v)
        return V(v.x, v.y, 0)

    corner, pa, pb = V(), flat(a), flat(b)
    sketch.addGeometry([Part.LineSegment(corner, pa), *across(pa, pb), Part.LineSegment(pb, corner)], False)
    lines = sketch.Geometry
    joins = []
    for i, line in enumerate(lines):
        n = (i + 1) % len(lines)
        ends = [(m, k) for m, p in ((1, line.StartPoint), (2, line.EndPoint))
                for k, q in ((1, lines[n].StartPoint), (2, lines[n].EndPoint)) if (p - q).Length < TOL]
        if ends:
            joins.append(Sketcher.Constraint("Coincident", i, ends[-1][0], n, ends[-1][1]))
    sketch.addConstraint(joins)
    return rotation


def drawn_section(sketch, kind, profile=""):
    """A section `draw_section` drew, as the window is told it for a resize: its sizes as they are in the sketch now."""
    lines = sketch.Geometry
    width, depth = lines[0].EndPoint.Length, lines[-1].StartPoint.Length
    if kind == "fillet":
        return {"kind": "fillet", "radius": round(next(g.Radius for g in lines if hasattr(g, "Radius")), 4)}
    if kind != "chamfer":
        return {"kind": "profile", "name": profile, "width": round(width, 4), "depth": round(depth, 4), "additive": False}
    even = abs(width - depth) < 1e-6
    return {"kind": "chamfer", "size": round(width, 4), "chamfer_kind": "equal" if even else "distances", "flip": False,
            **({} if even else {"size2": round(depth, 4)})}


class Round:
    what, verb, Name, feature = "fillet", "round", "Fillet", "PartDesign::Fillet"
    kept = ""

    def __init__(self, radius):
        self.radius = float(radius)

    @property
    def label(self):
        return fillet_label(self.radius)

    def fits(self, m, solid, names):
        try:
            return solid.makeFillet(self.radius, [solid.getElement(n) for n in names]).isValid()
        except Exception:       # OCC's StdFail_NotDone: no rounding at this radius
            return False

    def refusal(self, m, solid, names, label, details=None):
        return m.edge_refusal(solid, names, label, self, self.radius,
                              lambda group, r, check_time: Round(r).fits(m, solid, group), details=details)

    def unmade(self, label):
        return f"FreeCAD couldn't round {label}'s edges at {_mm(self.radius)} mm"

    def sides(self, m, solid, names):
        return {False: names}

    def put(self, feat, flip=False):
        feat.Radius = self.radius
        set_label(feat, self.label)

    def setbacks(self, m, solid, name):
        return self.radius, self.radius

    def section(self, faces, fr):
        reach = self.radius * math.tan(face_turn(faces) * 0.5)
        return faces[0]["into"] * reach, faces[1]["into"] * reach, self._arc

    @staticmethod
    def _arc(pa, pb):
        """The arc that meets both faces smoothly, drawn anticlockwise: Sketcher twists one drawn the other way."""
        c = (pa + pb) * (pa.dot(pa) / (pa.dot(pa) + pa.dot(pb)))
        if (c - pa).Length < TOL or (c - pb).Length < TOL:
            raise OpError("cannot build a stopped fillet profile on that corner")
        start, end = (math.atan2(p.y - c.y, p.x - c.x) for p in (pa, pb))
        sweep = (end - start) % (2 * math.pi)
        if sweep > math.pi:
            start, sweep = end, 2 * math.pi - sweep
        return [Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), (pa - c).Length), start, start + sweep)]


class Bevel:
    what, verb, Name, feature = "chamfer", "chamfer", "Chamfer", "PartDesign::Chamfer"
    kept = ""

    def __init__(self, size, size2=None, angle=None, flip=False, freecad_flip=None):
        """`flip`: the first distance on the other face than the reference one (the op's); `freecad_flip`: a made
        feature's own FlipDirection, the way round FreeCAD measures its edges (`shape_of_feature`)."""
        self.size, self.size2, self.angle, self.flip = float(size), size2, angle, flip
        self.freecad_flip = freecad_flip

    @property
    def even(self):
        return self.size2 is None and self.angle is None

    @property
    def label(self):
        return chamfer_label(self.size, self.size2, self.angle)

    def _other(self, m, solid, names):
        """The distance on the first edge's other face; None for an even chamfer."""
        if self.even:
            return None
        faces = m.chamfer_faces(solid, solid.getElement(names[0]))
        return self._second(faces) if faces else (self.size if self.size2 is None else self.size2)

    def _second(self, faces):
        """The distance on the face that isn't the reference one."""
        if self.size2 is not None or self.even:
            return self.size if self.even else self.size2
        inside = math.pi - face_turn(faces)             # the angle inside the board between the faces
        angle = math.radians(self.angle)
        return self.size * math.sin(angle) / math.sin(inside + angle)

    def fits(self, m, solid, names):
        flipped = [solid.getElement(n) for n in self.sides(m, solid, names).get(True, [])]
        return m.chamfer_shape(solid, [solid.getElement(n) for n in names], self.size, self._other(m, solid, names),
                               flipped) is not None

    def refusal(self, m, solid, names, label, details=None):
        flipped = {}
        other = self._other(m, solid, names)

        def fits(group, size, check_time):
            # Resolve each side once, on demand. Finding a side can itself try a chamfer.
            for name in group:
                if name not in flipped:
                    flipped[name] = True in self.sides(m, solid, [name], check_time)
            second = self._other(m, solid, group)
            if second is not None:
                second *= size / self.size
            return m.chamfer_shape(solid, [solid.getElement(n) for n in group], size, second,
                                   [solid.getElement(n) for n in group if flipped[n]], check_time) is not None

        return m.edge_refusal(solid, names, label, self, self.size, fits, other, details)

    def unmade(self, label):
        return f"FreeCAD couldn't chamfer {label}'s edges at {self.label.removeprefix('Chamfer ')}"

    def sides(self, m, solid, names, check_time=None):
        if self.even:
            return {False: names}
        if self.freecad_flip is not None:
            return {self.freecad_flip: names}
        return m.chamfer_groups(solid, names, self.flip, check_time)

    def put(self, feat, flip=False):
        feat.ChamferType = "Equal distance" if self.even else "Two distances" if self.size2 is not None else "Distance and Angle"
        feat.Size = self.size
        if self.size2 is not None:
            feat.Size2 = self.size2
        elif self.angle is not None:
            feat.Angle = self.angle
        feat.FlipDirection = flip
        set_label(feat, self.label)

    def setbacks(self, m, solid, name):
        pair = (self.size, self.size if self.even else self._other(m, solid, [name]))
        return pair[::-1] if True in self.sides(m, solid, [name]) else pair

    def section(self, faces, fr):
        first, second = self.size, self._second(faces)
        if self.flip:
            first, second = second, first
        return faces[0]["into"] * first, faces[1]["into"] * second, straight


def shape_of_op(op):
    """The shape a `fillet` or `chamfer` op asks for."""
    if op["type"] == "fillet":
        return Round(op["radius"])
    kind, second = op.get("kind", "equal"), op.get("size2")
    if "size" not in op:
        raise OpError("a chamfer needs a distance")
    if kind not in ("equal", "distances", "angle"):
        raise OpError(f"unknown chamfer kind {kind}")
    if kind != "equal" and second is None:
        raise OpError(f"a chamfer of kind {kind} needs size2")
    if kind == "angle" and not 0.0 < float(second) < 90.0:
        raise OpError("a chamfer's angle must be between 0 and 90 degrees")
    return Bevel(op["size"], float(second) if kind == "distances" else None, float(second) if kind == "angle" else None,
                 bool(op.get("flip", False)))


def shape_of_feature(feat):
    """The shape a PartDesign::Fillet or Chamfer has now."""
    if feat.TypeId == Round.feature:
        return Round(feat.Radius.Value)
    kind = str(getattr(feat, "ChamferType", "Equal distance"))
    return Bevel(feat.Size.Value, feat.Size2.Value if kind == "Two distances" else None,
                 feat.Angle.Value if kind == "Distance and Angle" else None, freecad_flip=bool(feat.FlipDirection))
