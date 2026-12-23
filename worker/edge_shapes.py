"""What an edge tool cuts (T552): the shape of a fillet or a chamfer, apart from the steps every edge tool shares
(fillet.py: the edges, one copy or all, a resize of the same edges, under the screw holes, the stops between boards).

Each shape answers the same questions, given the model `m` for its geometry helpers:
- `feature`, `Name`: the FreeCAD dress-up that makes it on whole edges; `what`, `verb`: its words in a refusal.
- `label`: its step's name, sizes and all.
- `fits(m, solid, names)`, `refusal(m, solid, names, label)`: whether FreeCAD can make it on these edges, and why not.
- `unmade(label)`: the refusal when the size fits but FreeCAD's own step failed all the same.
- `sides(m, solid, names)`: the edges by the FlipDirection each needs, {flip: [names]}.
- `put(feature, flip)`: set the dress-up's own sizes and label.
- `setbacks(m, solid, name)`: how far it reaches across the two faces beside an edge, as Part::Fillet and Part::Chamfer
  take them.
- `section(faces)`: the corner it cuts away, across an edge between two flat faces: (reach on the first face, reach on
  the second, the centre of the arc between their ends or None for a straight line), from the edge. A cut that stops
  along the edge pushes this section (H717)."""
import math

from common import OpError


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def fillet_label(radius):
    return f"Fillet {_mm(radius)} mm"


def chamfer_label(size, size2=None, angle=None):
    tail = f"{_mm(size)} mm" if size2 is None and angle is None else (
        f"{_mm(size)} x {_mm(size2)} mm" if size2 is not None else f"{_mm(size)} mm at {_mm(angle)}°")
    return f"Chamfer {tail}"


def face_turn(faces):
    """The angle between the two faces' outward normals."""
    return math.acos(max(-1.0, min(1.0, faces[0]["normal"].dot(faces[1]["normal"]))))


class Round:
    what, verb, Name, feature = "fillet", "round", "Fillet", "PartDesign::Fillet"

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

    def refusal(self, m, solid, names, label):
        return m.fillet_refusal(solid, names, self.radius, label)

    def unmade(self, label):
        return f"FreeCAD couldn't round {label}'s edges at {_mm(self.radius)} mm"

    def sides(self, m, solid, names):
        return {False: names}

    def put(self, feat, flip=False):
        feat.Radius = self.radius
        feat.Label = self.label

    def setbacks(self, m, solid, name):
        return self.radius, self.radius

    def section(self, faces):
        reach = self.radius * math.tan(face_turn(faces) * 0.5)
        a = faces[0]["into"] * reach
        return a, faces[1]["into"] * reach, a - faces[0]["normal"] * self.radius


class Bevel:
    what, verb, Name, feature = "chamfer", "chamfer", "Chamfer", "PartDesign::Chamfer"

    def __init__(self, size, size2=None, angle=None, flip=False):
        self.size, self.size2, self.angle, self.flip = float(size), size2, angle, flip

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
        return m.chamfer_shape(solid, [solid.getElement(n) for n in names], self.size, self._other(m, solid, names)) is not None

    def refusal(self, m, solid, names, label):
        return m.chamfer_refusal(solid, names, self.size, self._other(m, solid, names), label)

    def unmade(self, label):
        return f"FreeCAD couldn't chamfer {label}'s edges at {self.label.removeprefix('Chamfer ')}"

    def sides(self, m, solid, names):
        return {False: names} if self.even else m.chamfer_groups(solid, names, self.flip)

    def put(self, feat, flip=False):
        feat.ChamferType = "Equal distance" if self.even else "Two distances" if self.size2 is not None else "Distance and Angle"
        feat.Size = self.size
        if self.size2 is not None:
            feat.Size2 = self.size2
        elif self.angle is not None:
            feat.Angle = self.angle
        feat.FlipDirection = flip
        feat.Label = self.label

    def setbacks(self, m, solid, name):
        pair = (self.size, self.size if self.even else self._other(m, solid, [name]))
        return pair[::-1] if True in self.sides(m, solid, [name]) else pair

    def section(self, faces):
        first, second = self.size, self._second(faces)
        if self.flip:
            first, second = second, first
        return faces[0]["into"] * first, faces[1]["into"] * second, None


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
                 feat.Angle.Value if kind == "Distance and Angle" else None)
