"""Is FreeCAD's boolean right? (H871, G10). Now and then it answers wrongly and says the result is valid.

The case we know: a ball's surface has two poles, the ends of the line its half circle was spun round, where its faces'
own coordinates run together. Where the cut line passes within about a millimetre of one (a pole beside a curved face),
FreeCAD finds no cut at all, or a wild solid (probes/H871-ball-poles). A ball is the same all round, so its half circle
is drawn leaning (`tilt_ball`: one angle in its sketch) until its poles are out of the way; its size and place stay.

A result is checked with points on its inputs' surfaces: from which side of the others each is on, it must be inside the
result, outside it or on its surface. Volumes can't tell: a big ball's own is off by more than a small cut.
Entry points: overlaps, took, settle_boolean, balls_cut and mend_booleans (after every action, model.py)."""
import math

import Part
import Sketcher

from common import OpError, TOL, V
from naming import step_name

ON = 0.05               # mm: how near the result's skin a point on it must be
NEAR = 0.2              # mm: a point this near another input's skin is left out: it can't tell enough
ENOUGH = 6              # points of each solid asked for within the others' boxes; half as many beyond them
TILTS = (90, 45, 135, 20, 65, 110, 155)     # degrees the ball's half circle leans, in the order tried
BOOLEANS = {"PartDesign::Boolean": None, "Part::Cut": "cut", "Part::Fuse": "fuse", "Part::MultiFuse": "fuse",
            "Part::MultiCommon": "common", "Part::Common": "common"}


def _holds(box, p, room=0.0):
    return (box.XMin - room <= p.x <= box.XMax + room and box.YMin - room <= p.y <= box.YMax + room
            and box.ZMin - room <= p.z <= box.ZMax + room)


class _Solid:
    """A solid with its box and its faces' boxes, read once."""

    def __init__(self, solid):
        self.solid, self.box, self._faces = solid, solid.BoundBox, None

    def near(self, p, room):
        """Whether `p` is within `room` of its skin. (`isInside`'s own tolerance isn't a distance, and on a big ball's cut
        it takes 0.1 s.)"""
        if not _holds(self.box, p, room):
            return False
        if self._faces is None:
            self._faces = [(face, face.BoundBox) for face in self.solid.Faces]
        at = Part.Vertex(p)
        return any(_holds(box, p, room) and face.distToShape(at)[0] <= room for face, box in self._faces)

    def holds(self, p):
        return _holds(self.box, p) and self.solid.isInside(p, 1e-6, True)


def _spread(points):
    """The points of `_points` without repeats, in an order that takes them from all over: a few of them must do."""
    kept = list({(round(p.x, 1), round(p.y, 1), round(p.z, 1)): (p, real) for p, real in points}.values())
    step = next(n for n in (7, 11, 13, 17, 1) if n == 1 or len(kept) % n) if kept else 1
    for i in range(len(kept)):
        p, real = kept[i * step % len(kept)]
        if real():
            yield p


def _points(solids, others):
    """Points on the surface of `solids`: its corners, some on every face, and on a ball those that face the others. Each
    comes with what says whether it is really there, not in a hole in the face: that is asked of the few used."""
    for solid in solids:
        yield from ((v.Point, lambda: True) for v in solid.Vertexes)
        for face in solid.Faces:
            surface = face.Surface
            if type(surface).__name__ == "Sphere":
                c, r = surface.Center, surface.Radius
                toward = [v.Point - c for o in others for v in o.Vertexes]
                toward += [f.Surface.Axis * way for o in others for f in o.Faces if type(f.Surface).__name__ == "Plane" for way in (1, -1)]
                for p in (c + d * (r / d.Length) for d in toward if d.Length > TOL):
                    yield p, lambda f=face, p=p: f.distToShape(Part.Vertex(p))[0] <= TOL
            u0, u1, v0, v1 = face.ParameterRange
            for a in (0.23, 0.52, 0.81):
                for b in (0.27, 0.48, 0.77):
                    u, v = u0 + (u1 - u0) * a, v0 + (v1 - v0) * b
                    yield face.valueAt(u, v), lambda f=face, u=u, v=v: f.isPartOfDomain(u, v)


def overlaps(a, b):
    """Whether two shapes share room, seen from points of each: a boolean can miss it."""
    for one, other in ((a, b), (b, a)):
        others = [_Solid(s) for s in other.Solids]
        if any(any(o.holds(p) for o in others) and not any(o.near(p, NEAR) for o in others)
               for p in _spread(_points(one.Solids, other.Solids))):
            return True
    return False


def took(kind, inputs, made):
    """Whether `made` is FreeCAD's `kind` ("cut": the first less the rest, "fuse", "common") of the shapes `inputs`: a point
    on an input's skin is on the result's too exactly when what is just behind it and what is just before it differ."""
    groups = [[_Solid(s) for s in shape.Solids] for shape in inputs]
    result = [_Solid(s) for s in made.Solids]
    keeps = {"cut": lambda at: at[0] and not any(at[1:]), "fuse": any, "common": all}[kind]
    for i, group in enumerate(groups):
        others = [s for j, g in enumerate(groups) if j != i for s in g]
        for own in group:
            beside = [s for s in group if s is not own]
            asked = {True: 0, False: 0}
            for p in _spread(_points([own.solid], [s.solid for s in others if s.box.intersect(own.box)])):
                close = any(_holds(s.box, p, NEAR) for s in others)
                if asked[close] >= (ENOUGH if close else ENOUGH // 2):
                    continue
                if any(s.near(p, NEAR) for s in others + beside) or any(s.holds(p) for s in beside):
                    continue
                asked[close] += 1
                at = [j != i and any(s.holds(p) for s in g) for j, g in enumerate(groups)]
                shows = bool(keeps(at)) != bool(keeps([*at[:i], True, *at[i + 1:]]))
                if any(s.near(p, ON) for s in result) != shows:
                    return False
    return True


def is_ball_step(o):
    return (o.TypeId == "PartDesign::Revolution" and getattr(o, "SSRevolveKind", "") == "sphere"
            and abs(float(o.Angle) - 360.0) <= 1e-6 and bool(o.Profile))


def ball_tilt(ball):
    """How far a ball's half circle leans from upright, degrees."""
    line = ball.Profile[0].Geometry[1]
    d = line.StartPoint - line.EndPoint
    return round(math.degrees(math.atan2(d.x, d.y)) % 360.0, 6)


def tilt_ball(ball, tilt):
    """Draw a ball's half circle leaning by `tilt` degrees about its centre, so its poles are elsewhere on it. Its Diameter
    (and a formula on it), its centre and where it touches what it sits on stay as they are."""
    sk = ball.Profile[0]
    arc = sk.Geometry[0]
    c, r = V(arc.Center), arc.Radius
    at_pole = c.Length > TOL                            # it stands on its Body's origin (revolve._sphere_sketch)
    lean = math.radians(tilt)
    end = c + V(math.sin(lean), math.cos(lean), 0) * r
    ball.ReferenceAxis = None
    for i in reversed([i for i, k in enumerate(sk.Constraints) if k.Name != "Diameter"]):
        sk.delConstraint(i)
    sk.Geometry = [Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), r), -math.pi / 2 - lean, math.pi / 2 - lean),
                   Part.LineSegment(end, c * 2 - end)]
    rules = [("Coincident", 0, 2, 1, 1), ("Coincident", 0, 1, 1, 2), ("PointOnObject", 0, 3, 1)]
    rules += [("PointOnObject", -1, 1, 0), ("PointOnObject", 0, 3, -2)] if at_pole else [("Coincident", 0, 3, -1, 1)]
    sk.addConstraint([Sketcher.Constraint(*rule) for rule in rules])
    way = c * 2 - end - end
    sk.renameConstraint(sk.addConstraint(Sketcher.Constraint("Angle", 1, math.atan2(way.y, way.x))), "Poles")
    # A construction line of its own to spin round: FreeCAD names that by its number, and forgets a drawn line's name when
    # the sketch is written again, as Scale does.
    sk.addGeometry(Part.LineSegment(end, c * 2 - end), True)
    sk.addConstraint([Sketcher.Constraint("Coincident", 2, 1, 1, 1), Sketcher.Constraint("Coincident", 2, 2, 1, 2)])
    ball.ReferenceAxis = (sk, ["Axis0"])


class BooleanActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    @staticmethod
    def _boolean_parts(feat):
        """(the kind of boolean, its input shapes in its own frame), or None for any other feature."""
        if feat.TypeId not in BOOLEANS:
            return None
        if feat.TypeId == "PartDesign::Boolean":
            if feat.BaseFeature is None:
                return None
            kind = {"Fuse": "fuse", "Cut": "cut", "Common": "common"}.get(str(feat.Type))
            return kind and (kind, [feat.BaseFeature.Shape, *(Part.getShape(o) for o in feat.Group)])
        inputs = feat.Shapes if hasattr(feat, "Shapes") else [feat.Base, feat.Tool]
        return BOOLEANS[feat.TypeId], [Part.getShape(o) for o in inputs]

    def _boolean_right(self, feat):
        parts = self._boolean_parts(feat)
        if parts is None:
            return True
        kind, inputs = parts
        if feat.isValid() and not feat.Shape.isNull():
            made = feat.Shape
        else:           # a step that would leave two pieces, or nothing, is refused whole: that is the caller's to say
            made = inputs[0]
            for other in inputs[1:]:
                made = getattr(made, kind)(other)
            if len(made.Solids) == 1:
                return False                            # it needn't have been refused
        return (not made.Solids or made.isValid()) and took(kind, inputs, made)

    def settle_boolean(self, feat):
        """Whether a boolean is right, once the balls in it have been leant out of its way if it wasn't."""
        if self._boolean_right(feat):
            return True
        for ball in [o for o in feat.OutListRecursive if is_ball_step(o)]:
            was = ball_tilt(ball)
            for tilt in TILTS:
                if abs(tilt - was) < 1e-3:
                    continue
                tilt_ball(ball, tilt)
                self.doc.recompute()
                if self._boolean_right(feat):
                    return True
            tilt_ball(ball, was)
            self.doc.recompute()
        return False

    def refuse_wrong(self, kind, ids):
        names = " and ".join(self.body(bid).Label for bid in ids[:2]) if len(ids) == 2 else f"these {len(ids)} boards"
        # FreeCAD's common of one with several that overlap each other comes out empty (probes/H796-touching-pieces)
        advice = "Do it two at a time" if kind == "intersect" and len(ids) > 2 else "Move one of them a little and try again"
        raise OpError(f"FreeCAD can't work out this {kind.title()} of {names}: it gives a wrong shape. {advice}", about=ids)

    def balls_cut(self):
        """{name: what it was made from and what came out} of every boolean with a ball in it."""
        if not any(is_ball_step(o) for o in self.doc.Objects):
            return {}
        out = {}
        for feat in self.doc.Objects:
            if feat.TypeId in BOOLEANS and any(is_ball_step(o) for o in feat.OutListRecursive):
                parts = self._boolean_parts(feat)
                if parts is not None:
                    places = [tuple(s.Placement.toMatrix().A) for s in parts[1]]
                    out[feat.Name] = (feat.Shape.hashCode(), *(s.hashCode() for s in parts[1]), *places)
        return out

    def mend_booleans(self, before, op):
        """An edit can bring a ball's pole to the cut line. Lean it away, or refuse: never a wrong shape that looks right."""
        after, later = self.balls_cut(), self.past_tip()
        for name, now in after.items():
            if name in later or before.get(name) == now:
                continue
            feat = self.doc.getObject(name)
            if feat is not None and not self.settle_boolean(feat):
                raise OpError(f"FreeCAD can't work out {step_name(feat)} there: move or size it a little differently",
                              about=[op["body"]] if op.get("body") else op.get("targets", []))
