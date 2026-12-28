"""Edit the outline again (T615, H864): the drawing a step of a board was made from, opened and changed in place.

`drawing_at` answers the window's `drawing_at` request: the step that made a face (or one named), and its sketch as lines,
arcs, circles and curves in a frame of the board's own (`plane`, u and v in it), with where that frame is on this copy.
A face with no drawing answers its step instead (a rounding, a hole, another board's trim).

Auto-discovered `EditDrawingActions`: `op_edit_drawing` puts a whole outline back into that step's own sketch. Lines keep
their identity (`was`: their number in the sketch), so the constraints that still hold stay, sizes take their new value,
and those the new outline breaks go. A spun outline's u is its centre line, and `axis` is the v the line has moved to.
`Redrawn` maps every point of the old solid's sides to the new one: `later_steps.py` moves later cuts, holes and
roundings by it.
Entry points: drawing_at, op_edit_drawing, Redrawn."""
import math

import FreeCAD as App
import Part
import Sketcher

from board_kinds import BoardRef
from common import Frame, NORMAL_TOL, OpError, PICK_TOL, TOL, V, board_label, exact_box, is_flat, mesh_sag, rotation_from, unit, vec
from feature_stack import DRESSUP_TYPES, HOLE, board_shape_chain, walk
from later_steps import _family, ride_ahead
from naming import step_name
from scale_base import ELLIPSOID, oval_sizes, scale_step

CONTRACT = {
    "type": "edit_drawing",
    "fields": {
        "body": {"required": True, "kind": "string", "description": "The board whose drawing changes (its linked copies too)."},
        "object": {"required": True, "kind": "string",
                   "description": "The step's FreeCAD name, as the `drawing_at` reply gives it."},
        "plane": {"required": True, "kind": "any",
                  "description": "The frame u and v are in, {origin, x, y} in the board's own frame, as the `drawing_at` reply gives it."},
        "geometry": {"required": True, "kind": "any",
                     "description": "The whole outline: [{kind: line, a, b} | {kind: arc, a, mid, b} | {kind: circle, "
                                    "centre, radius} | {kind: curve, poles} | {kind: kept}], points [u, v] in mm; `was`: "
                                    "its number in the sketch (left out: a new line)."},
        "axis": {"required": False, "kind": "number", "unit": "length", "default": 0.0,
                 "description": "A spun outline: the v its centre line is at now."},
    },
    "refers_to": ["body"],
    "creates": ["id"],
    "tool": "viewport/tools/edit_drawing_tool.gd",
}

SKETCH = "Sketcher::SketchObject"
PULLS = ("PartDesign::Pad", "PartDesign::Pocket")
SPINS = ("PartDesign::Revolution", "PartDesign::Groove")
JOIN = 1e-6                 # mm: two ends of an outline at one point
CROSSES = "the outline would cross itself"
OPEN = "the outline isn't closed"
OVER_AXIS = "the centre line would run through the outline: keep the outline on one side of it"


# ---------- which step, which drawing ----------
def sketch_of(feat):
    """The sketch a pull, cut or spin is made from, or None."""
    if feat.TypeId not in PULLS + SPINS:
        return None
    prof = getattr(feat, "Profile", None)
    sk = prof[0] if isinstance(prof, (tuple, list)) and prof else prof
    return sk if getattr(sk, "TypeId", "") == SKETCH else None


def _centre_line(feat, sk):
    """Whether a spin turns about its sketch's own x axis, as Napkin makes it."""
    axis = getattr(feat, "ReferenceAxis", None)
    return bool(axis) and axis[0] == sk and list(axis[1]) == ["H_Axis"]


def _on_face(shape, p, n, picked=False):
    """The face of `shape` that p lies on, facing n: the nearest one. `picked`: p is on the window's mesh, which lies
    inside a curved face by up to its sag, and n is its triangle's."""
    spot, near = Part.Vertex(p), []
    for f in shape.Faces:
        sag = 0.0 if is_flat(f) else mesh_sag(f)
        reach = PICK_TOL + sag if picked else TOL
        box, slack = f.BoundBox, reach + sag            # FreeCAD measures the box by the face's mesh, inside a curve (H325)
        if any(c < lo - slack or c > hi + slack for c, lo, hi in ((p.x, box.XMin, box.XMax), (p.y, box.YMin, box.YMax),
                                                                   (p.z, box.ZMin, box.ZMax))):
            continue
        gap = f.distToShape(spot)[0]
        if gap <= reach and f.normalAt(*f.Surface.parameter(p)).dot(n) >= (0.9 if picked else NORMAL_TOL):
            if not picked:
                return f
            near.append((gap, f))
    return min(near, key=lambda one: one[0])[1] if near else None


def _maker(steps, p, n):
    """The step that made the face at p: the first of the run, back from the last, that has it."""
    if not steps or steps[-1].Shape.isNull():
        return None
    face = _on_face(steps[-1].Shape, p, n, picked=True)
    if face is None:
        return None
    p = face.distToShape(Part.Vertex(p))[1][0][0]       # the window's point is on its mesh, not on the true surface
    n = face.normalAt(*face.Surface.parameter(p))
    made = steps[-1]
    for feat in reversed(steps[:-1]):
        if feat.Shape.isNull() or _on_face(feat.Shape, p, n) is None:
            break
        made = feat
    return made


def _shown_steps(body):
    chain = board_shape_chain(body)
    names = [f.Name for f in chain]
    tip = body.Tip.Name if body.Tip is not None else ""
    return chain[:names.index(tip) + 1] if tip in names else chain


def _find(model, bid, ref=None, name=""):
    """(step, the world -> its own frame) for a face of a board, or a step by its FreeCAD name."""
    board = model.body(bid)
    board_ref = BoardRef(model, board)
    body, frame = board_ref.definition_frame()
    if getattr(body, "TypeId", "") != "PartDesign::Body":
        return None, frame
    steps = _shown_steps(body)
    whole = list(walk(body.Tip))[::-1] if body.Tip is not None else []
    own = None
    if len(whole) > len(steps) and board_ref.is_pattern_station:  # made on one copy, after the row: in the row's own coordinates
        own = Frame()
        own.into(BoardRef(model, body).parent_placement.multiply(body.Placement))
    if name:
        feat = next((f for f in steps if f.Name == name), None)
        if feat is not None:
            return feat, frame
        if own is not None:
            feat = next((f for f in whole if f not in steps and f.Name == name), None)
            if feat is not None:
                return feat, own
        return None, frame
    if ref is None:
        return (steps[0] if steps else None), frame
    if own is not None and whole[-1].TypeId not in ("PartDesign::LinearPattern", "PartDesign::PolarPattern"):
        feat = _maker(whole, own.pt(vec(ref["point"])), unit(own.dir(vec(ref["normal"]))))
        if feat is not None and feat not in steps and feat.TypeId not in ("PartDesign::LinearPattern", "PartDesign::PolarPattern"):
            return feat, own
    return _maker(steps, frame.pt(vec(ref["point"])), unit(frame.dir(vec(ref["normal"])))), frame


def _r(p):
    return [p.x, p.y]


def _read(sk, flat):
    """The sketch's drawn lines (not its construction lines) as the window edits them."""
    out = []
    for i, g in enumerate(sk.Geometry):
        if sk.getConstruction(i) or g.TypeId == "Part::GeomPoint":
            continue
        if g.TypeId == "Part::GeomLineSegment":
            one = dict(kind="line", a=_r(flat(g.StartPoint)), b=_r(flat(g.EndPoint)))
        elif g.TypeId == "Part::GeomArcOfCircle":
            mid = g.value((g.FirstParameter + g.LastParameter) / 2)
            one = dict(kind="arc", a=_r(flat(g.StartPoint)), mid=_r(flat(mid)), b=_r(flat(g.EndPoint)))
        elif g.TypeId == "Part::GeomCircle":
            one = dict(kind="circle", centre=_r(flat(g.Center)), radius=g.Radius)
        elif g.TypeId == "Part::GeomBSplineCurve" and not g.isRational():
            parts = [c.First for c in sk.Constraints if c.Type == "InternalAlignment" and c.Second == i]
            one = dict(kind="curve", parts=parts, poles=[_r(flat(p)) for p in g.getPoles()], degree=g.Degree,
                       knots=[float(k) for k in g.getKnots()], mults=[int(m) for m in g.getMultiplicities()],
                       closed=bool(g.isPeriodic()))
        else:
            edge = g.toShape()
            one = dict(kind="kept", points=[_r(flat(p)) for p in edge.discretize(33)])
        out.append(dict(one, was=i))
    return out


def _frame_at(frame, place, x, y, n):
    back = frame.back()
    world = lambda d: list(unit(back.dir(d)))
    return dict(origin=list(back.pt(place.Base)), x=world(x), y=world(y), n=world(n))


def drawing_at(model, bid, ref=None, name=""):
    """{drawing, step, reason}: the drawing that made a face (or a named step), or the step that has none."""
    if bid not in model.bodies():
        return dict(drawing=None, step=None, reason=f"{board_label(bid)} isn't in the model any more")
    feat, frame = _find(model, bid, ref, name)
    if feat is None:
        return dict(drawing=None, step=None,
                    reason=f"That was made on this copy of {board_label(bid)} alone: its drawing can't be opened yet")
    body = feat.getParentGeoFeatureGroup()
    chain = board_shape_chain(body) if body is not None else []
    step = dict(object=feat.Name, label=step_name(feat, size=False), number=chain.index(feat) + 1 if feat in chain else 0, kind="step")
    sk = sketch_of(feat)
    step["sketch"] = sk.Name if sk is not None else ""
    if feat.TypeId in DRESSUP_TYPES or feat.TypeId in (HOLE, ELLIPSOID) or getattr(feat, "SSRevolveKind", "") == "sphere":
        step["kind"] = "sized"
        return dict(drawing=None, step=step, reason="")
    if oval_sizes(sk):                                  # its two widths are typed, and they are the drawing's
        step.update(kind="sized", object=sk.Name)
        return dict(drawing=None, step=step, reason="")
    if feat.TypeId == "PartDesign::Boolean":
        by = [o.SSTrimBy for o in feat.OutListRecursive if getattr(o, "SSTrimBy", "")]
        step["kind"] = "cut by"
        whose = f"{board_label(by[0])}'s cut" if by else step_name(feat)
        return dict(drawing=None, step=step, reason=f"That face is {whose}: change it on that board" if by else
                    f"That face was made by {whose}: it has no drawing of its own")
    if scale_step(feat) is not None:
        return dict(drawing=None, step=step, reason=f"{board_label(bid)} was stretched by Scale, so the drawing under it can't be "
                    "opened: undo the Scale to change it, or type how many times as big it is in Properties")
    if sk is None:
        shared = getattr((feat.Profile or [None])[0], "TypeId", "") if hasattr(feat, "Profile") else ""
        why = "one cut across several boards" if shared == "PartDesign::SubShapeBinder" else \
            "a loft or a sweep" if "Loft" in feat.TypeId or "Pipe" in feat.TypeId else ""
        return dict(drawing=None, step=step, reason=f"{step_name(feat)} is {why}: its drawing can't be opened yet" if why else
                    f"{step_name(feat)} has no drawing of its own")
    place = App.Placement(sk.Placement)
    turn = place.Rotation
    x, y, n = (turn.multVec(V(*a)) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    back = frame.back()
    copies = [dict(body=other, **_frame_at(BoardRef(model, model.body(other)).definition_frame()[1], place, x, y, n))
              for other in (_family(model, body) if feat in chain else ()) if other != bid]
    drawing = dict(
        object=feat.Name, label=step_name(feat, size=False), geometry=_read(sk, lambda p: p), count=len(sk.Geometry),
        plane=dict(origin=list(place.Base), x=list(x), y=list(y)),
        **_frame_at(frame, place, x, y, n), copies=copies,
        cut=feat.TypeId in ("PartDesign::Pocket", "PartDesign::Groove"), whole=len(chain) == 1, base=bool(chain) and chain[0] == feat)
    if feat.TypeId in SPINS:
        if not _centre_line(feat, sk):
            return dict(drawing=None, step=step, reason=f"{step_name(feat)} turns about an axis set in FreeCAD: change its drawing there")
        way = (-1 if feat.Reversed else 1) * (-1 if back.mirrored else 1)
        drawing["spin"] = dict(angle=feat.Angle.Value, way=way)
    else:
        tool = feat.AddSubShape
        span = [(v.Point - place.Base).dot(n) for v in tool.Vertexes] or [0.0, 0.0]
        if feat.TypeId == "PartDesign::Pocket":         # a cut through the board reaches far past it
            box = exact_box(feat.BaseFeature.Shape)
            across = [(box.getPoint(i) - place.Base).dot(n) for i in range(8)]
            span = [min(max(s, min(across)), max(across)) for s in span]
        drawing["pull"] = [min(span), max(span)]
    return dict(drawing=drawing, step=step, reason="")


# ---------- the outline, made and checked ----------
def _arc(a, mid, b):
    """A counter-clockwise arc (FreeCAD's solver twists a clockwise one, H725), and whether its ends are swapped."""
    turn = (mid - a).cross(b - mid).z
    if abs(turn) <= 1e-9 * max(1.0, (b - a).Length ** 2):
        raise OpError("an arc's middle can't be in line with its ends")
    circle = Part.Arc(a, mid, b).toShape().Curve
    c, r = V(circle.Center), circle.Radius
    start, end = (a, b) if turn > 0 else (b, a)
    first, last = (math.atan2(p.y - c.y, p.x - c.x) for p in (start, end))
    while last <= first:
        last += 2 * math.pi
    return Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), r), first, last)


def _ends(g):
    return (g.StartPoint, g.EndPoint) if hasattr(g, "StartPoint") and not (hasattr(g, "isPeriodic") and g.isPeriodic()) else ()


def check_outline(edges, spun):
    """Refuse an outline that is open, crosses itself, or (spun) has the centre line running through it."""
    ends = [(e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter)) if not e.isClosed() else () for e in edges]
    every = [p for pair in ends for p in pair]
    if any(sum((p - q).Length <= TOL for q in every) != 2 for p in every):
        raise OpError(OPEN)
    for i, e in enumerate(edges):
        if e.Length <= TOL:
            raise OpError("a side of the outline would be too short to make")
        if isinstance(e.Curve, Part.BSplineCurve) and len(e.Curve.getPoles()) > 3 and _crosses_itself(e):
            raise OpError(CROSSES)
        for j in range(i + 1, len(edges)):
            f = edges[j]
            if not e.BoundBox.intersect(f.BoundBox) and e.distToShape(f)[0] > TOL:
                continue
            gap, touching, _ = e.distToShape(f)
            if gap > TOL:
                continue
            shared = [p for p in ends[i] for q in ends[j] if (p - q).Length <= TOL]
            if any(all((a - s).Length > 10 * TOL for s in shared) for a, _ in touching) or _lie_together(e, f, shared):
                raise OpError(CROSSES)
    if spun:
        across = [p.y for e in edges for p in e.discretize(33)]
        if min(across) < -TOL and max(across) > TOL:
            raise OpError(OVER_AXIS)
        if max(map(abs, across)) <= TOL:
            raise OpError("the outline would lie along its centre line")


def _crosses_itself(edge):
    pts = edge.discretize(65)
    segs = [(a, b) for a, b in zip(pts, pts[1:])]
    side = lambda a, b, p: (b - a).cross(p - a).z
    closed = edge.isClosed()
    for i, (a, b) in enumerate(segs):
        for j in range(i + 2, len(segs) - (1 if closed and i == 0 else 0)):
            c, d = segs[j]
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return True
    return False


def _lie_together(e, f, shared):
    """Whether two sides that meet at an end also run back along each other, or cross again further on."""
    for one, other in ((e, f), (f, e)):
        for k in (0.02, 0.25, 0.5, 0.75, 0.98):
            p = one.valueAt(one.FirstParameter + k * (one.LastParameter - one.FirstParameter))
            if all((p - s).Length > 10 * TOL for s in shared) and other.distToShape(Part.Vertex(p))[0] <= TOL:
                return True
    ends = {id(s): s for s in shared}
    if len(ends) == 1 and not (isinstance(e.Curve, Part.Line) and isinstance(f.Curve, Part.Line)):
        hits = [v.Point for v in e.common(f).Vertexes] + [v.Point for v in e.section(f).Vertexes]
        return any((p - shared[0]).Length > 10 * TOL for p in hits)
    return False


# ---------- where the old solid's points went ----------
class Redrawn:
    """An outline as it was and as it is, to take what stood on the old pull's or spin's sides to the new ones.
    `pairs`: [(old edge, new edge or None)], both in their own sketch's u and v; `was`, `now`: the sketch's Placement."""

    def __init__(self, was, now, pairs, spun):
        self.was, self.now, self.pairs, self.spun = App.Placement(was), App.Placement(now), pairs, spun
        self.rode = set()                               # the later spins' sketches already carried along
        self.corners = [(p, q) for old, new in pairs if new is not None for p, q in zip(self._ends(old), self._ends(new))]

    @staticmethod
    def _ends(e):
        return (e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter))

    def axis_moved(self):
        """How far the centre line went, in the board's frame."""
        return self.now.Base - self.was.Base if self.spun else V()

    def _flat(self, p):
        """A point as (its place in the old outline, how it stands off it): a height, or a way round the centre line."""
        q = self.was.inverse().multVec(p)
        if not self.spun:
            return V(q.x, q.y, 0), q.z
        r = math.hypot(q.y, q.z)
        side = -1 if self._below() else 1
        return V(q.x, r * side, 0), (math.atan2(q.z * side, q.y * side) if r > 1e-9 else 0.0)

    def _below(self):
        return min(p.y for old, _ in self.pairs for p in old.discretize(5)) < -TOL

    def _lift(self, q, rest):
        if not self.spun:
            return self.now.multVec(V(q.x, q.y, rest))
        return self.now.multVec(V(q.x, q.y * math.cos(rest), q.y * math.sin(rest)))

    def _turned(self, d, rest):
        """A direction of the outline's plane, where the point stands."""
        if self.spun:
            d = V(d.x, d.y * math.cos(rest), d.y * math.sin(rest))
        return self.now.Rotation.multVec(d)

    def _across(self, old, new, q):
        """Where a point of a side went, on the side as it is now: (point, the old side's way there, the new one's), the
        point None when the new side doesn't reach there. Along the side it stays; across it, it goes with the side."""
        way = unit(old.tangentAt(old.Curve.parameter(q)))
        if new is None:
            return None, way, None
        q = self.now.inverse().multVec(self.was.multVec(q))     # the same place, from the centre line where it is now
        across = V(-way.y, way.x, 0)
        reach = 2 * (old.BoundBox.DiagonalLength + new.BoundBox.DiagonalLength
                     + (new.BoundBox.Center - old.BoundBox.Center).Length + 1.0)
        hits = [a for a, b in new.distToShape(Part.makeLine(q - across * reach, q + across * reach))[1]
                if (a - b).Length <= PICK_TOL]
        if not hits:
            return None, way, None
        spot = min(hits, key=lambda h: (h - q).Length)
        now = unit(new.tangentAt(new.Curve.parameter(spot)))
        return spot, way, now if now.dot(way) > 0 else now * -1

    def _sides_at(self, q):
        """`_across` for each old side q is on; a side split in two answers with the half that has it."""
        found = [self._across(old, new, q) for old, new in self.pairs if old.distToShape(Part.Vertex(q))[0] <= PICK_TOL]
        return sorted(found, key=lambda f: f[0] is None)

    def step(self, q):
        """Where a point on the old outline is on the new one: a corner on its corner. None when it isn't on the outline or
        its side is gone."""
        near = min(self.corners, key=lambda c: (c[0] - q).Length, default=None)
        if near is not None and (near[0] - q).Length <= PICK_TOL:
            return near[1]
        return next((spot for spot, _, _ in self._sides_at(q)), None)

    def shift(self, p):
        """How far a point of the old solid went, or None when it isn't on a side, or its side is gone."""
        q, rest = self._flat(p)
        spot = self.step(q)
        return None if spot is None else self._lift(spot, rest) - p

    def ride(self, p, n):
        """The Placement that takes what stood at p on an old side, facing n, to the new one. None: it stood on no side;
        False: that side is gone."""
        q, rest = self._flat(p)
        for spot, way, now in self._sides_at(q):
            if abs(unit(self._turned(V(-way.y, way.x, 0), rest)).dot(n)) < NORMAL_TOL:
                continue
            if spot is None:
                return False
            turn = App.Rotation()
            if (now - way).Length > 1e-9:
                turn = App.Rotation(self._turned(way, rest), self._turned(now, rest))
            return App.Placement(self._lift(spot, rest) - turn.multVec(p), turn)
        return None

    def carry_spin(self, model, sketch, place, label, bid):
        """A later spin about the same centre line (a cove round a leg) goes with the side it stands on, and its own centre
        line with this one. Returns its own `Redrawn`, or None when it isn't such a spin; refuses when its side is gone."""
        along = self.was.Rotation.multVec(V(1, 0, 0))
        way = unit(place.Rotation.multVec(V(1, 0, 0))).dot(along)
        off = place.Base - self.was.Base
        if not self.spun or abs(way) < 1 - 1e-9 or (off - along * off.dot(along)).Length > PICK_TOL:
            return None
        way = 1 if way > 0 else -1
        old = list(sketch.Geometry)
        drawn = [i for i, g in enumerate(old) if not sketch.getConstruction(i) and g.TypeId != "Part::GeomPoint"]
        edges = [old[i].toShape() for i in drawn]
        own = -1 if min(p.y for e in edges for p in e.discretize(5)) < -TOL else 1
        side = -1 if self._below() else 1

        def here(e):                                    # as the outline it stands on has it: u along, v on the same side
            e = e.mirror(V(), V(1, 0, 0)) if way < 0 else e.copy()
            e = e.mirror(V(), V(0, 1, 0)) if own != side else e
            e.translate(V(off.dot(along), 0, 0))
            return e
        moved = self.now.Rotation.inverted().multVec(self.axis_moved()).y
        go = V(0, -moved, 0)                            # touching nothing, it stays put while the centre line moves
        for mine in map(here, edges):
            on = [side_was.distToShape(mine) for side_was, _ in self.pairs]
            touch = next((hits[0][0] for gap, hits, _ in on if gap <= PICK_TOL), None)
            if touch is None:
                continue
            spot = self.step(touch)
            if spot is None:
                raise OpError(f"{label} would lose its side: that change would leave it nothing to stand on", about=[bid])
            go = spot - touch
            break
        rise = V(0, go.y * side * own, 0)
        wanted = [old[i] for i in drawn]
        if abs(rise.y) > 1e-7:
            wanted = []
            for i in drawn:
                new = old[i].copy()
                new.translate(rise)
                for ext in old[i].getExtensions():
                    new.setExtension(ext)
                wanted.append(new)
            check_outline([g.toShape() for g in wanted], True)
            model._put_outline(sketch, old, wanted, drawn, label, bid)
        now = App.Placement(place.Base + along * go.x + self.axis_moved(), place.Rotation)
        if go.Length > 1e-7 or abs(moved) > 1e-7:
            sketch.Placement = now
        return Redrawn(place, now, [(e, g.toShape()) for e, g in zip(edges, wanted)], True)


# ---------- a sketch's constraints ----------
def _at(geos, geo, pos):
    """A sketch point by FreeCAD's numbering (pos 1 start, 2 end, 3 centre); None for one this doesn't read."""
    if geo == -1:
        return V() if pos == 1 else None
    if geo < 0 or geo >= len(geos):
        return None
    g = geos[geo]
    if g.TypeId == "Part::GeomPoint":
        return V(g.X, g.Y, 0)
    if pos == 3:
        return V(g.Center) if hasattr(g, "Center") else None
    return V(g.StartPoint if pos == 1 else g.EndPoint) if pos in (1, 2) and hasattr(g, "StartPoint") else None


SIZES = ("Distance", "DistanceX", "DistanceY", "Radius", "Diameter")


def _now(c, geos):
    """A constraint on the new lines: True (it still holds), False (it doesn't, or can't be told), or a size's new value."""
    two = c.Second > -2000
    if c.Type in ("Radius", "Diameter"):
        r = getattr(geos[c.First], "Radius", None)
        return False if r is None else r * (2 if c.Type == "Diameter" else 1)
    if c.Type == "Block" or c.Type == "InternalAlignment":
        return True
    if c.Type == "PointOnObject":
        p = _at(geos, c.First, c.FirstPos)
        if p is None:
            return False
        if c.Second in (-1, -2):
            return abs(p.y if c.Second == -1 else p.x) <= JOIN
        return c.Second >= 0 and geos[c.Second].toShape().distToShape(Part.Vertex(p))[0] <= JOIN
    a = _at(geos, c.First, c.FirstPos)
    b = _at(geos, c.Second, c.SecondPos) if two else None
    if not two and c.FirstPos == 0:                     # a line's own
        a, b = _at(geos, c.First, 1), _at(geos, c.First, 2)
    if a is None or b is None:
        return False
    d = b - a
    if c.Type == "Coincident":
        return d.Length <= JOIN
    if c.Type == "Horizontal":
        return abs(d.y) <= JOIN
    if c.Type == "Vertical":
        return abs(d.x) <= JOIN
    if c.Type in SIZES:
        return {"DistanceX": d.x, "DistanceY": d.y, "Distance": d.Length}[c.Type]
    return False


def _uses(c):
    return [g for g in (c.First, c.Second, getattr(c, "Third", -2000)) if g >= 0]


def _again(c, value):
    """The same size with a new value; a size that turned round reads from its other end."""
    ends = [c.First, c.FirstPos, c.Second, c.SecondPos]
    if c.Type in ("Radius", "Diameter"):
        new = Sketcher.Constraint(c.Type, c.First, value)
    elif c.Second <= -2000:
        new = Sketcher.Constraint(c.Type, c.First, value)
    else:
        if value < 0:
            ends, value = ends[2:] + ends[:2], -value
        new = Sketcher.Constraint(c.Type, *ends, value)
    new.Name = c.Name
    if not c.Driving:
        new.Driving = False
    return new


def _is_rectangle(geos):
    return len(geos) == 4 and all(g.TypeId == "Part::GeomLineSegment" and min(
        abs(g.EndPoint.x - g.StartPoint.x), abs(g.EndPoint.y - g.StartPoint.y)) <= JOIN for g in geos)


class EditDrawingActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_edit_drawing(self, op):
        bid = op["body"]
        label = board_label(bid)
        if bid not in self.bodies():
            raise OpError(f"{label} isn't in the model any more", about=[bid])
        feat, _ = _find(self, bid, name=op["object"])
        sk = sketch_of(feat) if feat is not None else None
        if sk is None or getattr(feat, "SSRevolveKind", "") == "sphere":
            raise OpError("The step this drawing belongs to is gone", about=[bid])
        spun = feat.TypeId in SPINS
        if spun and not _centre_line(feat, sk):
            raise OpError(f"{step_name(feat)} turns about an axis set in FreeCAD: change its drawing there", about=[bid])
        try:
            plane = op["plane"]
            origin, x, y = vec(plane["origin"]), unit(vec(plane["x"])), unit(vec(plane["y"]))
            was, place = App.Placement(sk.Placement), App.Placement(sk.Placement)
            axis = float(op.get("axis", 0.0))
            axis = axis if spun else 0.0
            old = list(sk.Geometry)
            back = was.inverse()
            flat = lambda uv: self._flat_point(back.multVec(origin + x * float(uv[0]) + y * float(uv[1])))
            moved = flat((0.0, axis)).y if spun else 0.0
            if abs(moved) > TOL * 0.1:
                place.Base = place.Base + place.Rotation.multVec(V(0, moved, 0))
            else:
                moved = 0.0
            wanted, sources, twins = self._outline(op["geometry"], old, sk, flat, moved)
            check_outline([g.toShape() for g in wanted], spun)
        except (KeyError, TypeError, ValueError, IndexError) as e:
            raise OpError(f"that outline can't be read ({type(e).__name__})", about=[bid]) from None
        except OpError as e:
            raise OpError(f"{label} can't take that shape: {e}", about=[bid]) from None
        except Part.OCCError:
            raise OpError(f"{label} can't take that shape", about=[bid]) from None
        if self.board(self.body(bid)).shown.steps_back:
            from object_properties import step_back_to_edit
            step_back_to_edit(self, bid, sk)
        pairs = [(g.toShape(), wanted[sources.index(i)].toShape() if i in sources else None) for i, g in enumerate(old)
                 if not sk.getConstruction(i) and g.TypeId != "Part::GeomPoint"]
        for i, new in twins.items():                    # a side split in two: what stood on it stays on the half it is on
            pairs += [(old[i].toShape(), new.toShape())]
        if moved and any(p.lstrip(".").startswith("Placement") for p, _ in sk.ExpressionEngine):
            raise OpError(f"{label}: where that centre line is comes from a formula. Clear it in FreeCAD first", about=[bid])
        self._put_outline(sk, old, wanted, sources, label, bid)
        if moved:
            sk.Placement = place
        self._redrawn[feat.Name] = self._redrawn_now[feat.Name] = Redrawn(was, place, pairs, spun)
        self.doc.recompute([sk])
        ride_ahead(self, feat.getParentGeoFeatureGroup())       # what stands on it goes with it, then FreeCAD builds once
        if (feat.TypeId in SPINS and feat.BaseFeature is not None and not self.settle_spin(feat)) or not self._made_whole(feat):
            raise OpError(f"{label} can't take that shape: FreeCAD couldn't make {step_name(feat)} from it", about=[bid])
        family = _family(self, feat.getParentGeoFeatureGroup())
        return list(dict.fromkeys([bid] + family + list(self.bodies())))      # what follows it may change too

    def _made_whole(self, feat):
        self.doc.recompute()
        return feat.isValid() and not feat.Shape.isNull() and feat.Shape.isValid() and len(feat.Shape.Solids) == 1

    @staticmethod
    def _flat_point(p):
        return V(p.x, p.y, 0)

    def _outline(self, geometry, old, sk, flat, moved):
        """The wanted lines in the sketch's own (new) frame, the number each had (None: new), and {number: a second line
        it became}. Points the window moved are single precision: they go onto the others' x and y, and onto the axis."""
        raw, sources, taken = [], [], set()
        for one in geometry:
            was = one.get("was")
            was = int(was) if was is not None and 0 <= int(was) < len(old) and int(was) not in taken else None
            if was is not None:
                taken.add(was)
            raw.append((one, was))
            sources.append(was)
        xs, ys = [0.0], sorted({0.0, moved})
        for g in old:
            for p in _ends(g) or ((g.Center,) if hasattr(g, "Center") else ()):
                xs.append(p.x)
                ys.append(p.y)

        def tidy(v, pool):
            near = min(pool, key=lambda q: abs(q - v))
            if abs(near - v) <= TOL:
                return near
            pool.append(v)
            return v

        def pt(uv):
            p = flat(uv)
            if not all(map(math.isfinite, (p.x, p.y))):
                raise ValueError(uv)
            return V(tidy(p.x, xs), tidy(p.y, ys) - moved, 0)
        wanted, twins = [], {}
        for one, was in raw:
            kind, had = one["kind"], old[was] if was is not None else None
            if kind == "line":
                a, b = pt(one["a"]), pt(one["b"])
                if (b - a).Length <= TOL:
                    raise OpError("a side of the outline would be too short to make")
                new = Part.LineSegment(a, b)
            elif kind == "arc":
                a, b = pt(one["a"]), pt(one["b"])
                new = _arc(a, flat(one["mid"]) - V(0, moved, 0), b)
            elif kind == "circle":
                if float(one["radius"]) <= TOL:
                    raise OpError("a circle needs a size above zero")
                new = Part.Circle(pt(one["centre"]), V(0, 0, 1), float(one["radius"]))
            elif kind in ("curve", "kept"):
                if had is None:
                    raise OpError("that curve isn't in the drawing any more")
                new = had.copy()
                if kind == "curve":
                    if len(one["poles"]) != new.NbPoles:
                        raise ValueError("poles")
                    for i, uv in enumerate(one["poles"], 1):
                        new.setPole(i, pt(uv))
                elif moved:
                    new.translate(V(0, -moved, 0))
            else:
                raise ValueError(kind)
            if had is not None and had.TypeId == new.TypeId:
                if kind == "arc" and self._same_ends(had, new) and abs(had.Radius - new.Radius) <= TOL and not moved:
                    new = had.copy()                    # an arc nobody touched stays exactly itself
                for ext in had.getExtensions():         # its number in FreeCAD, which later steps' names come from
                    new.setExtension(ext)
            wanted.append(new)
        for one, was in zip(geometry, sources):
            half = one.get("of")                        # the other half of a side a point was put on
            if was is None and isinstance(half, int) and half in taken:
                twins[half] = wanted[geometry.index(one)]
        return wanted, sources, twins

    @staticmethod
    def _same_ends(a, b):
        return (a.StartPoint - b.StartPoint).Length <= TOL and (a.EndPoint - b.EndPoint).Length <= TOL and \
            (a.Center - b.Center).Length <= TOL

    def _put_outline(self, sk, old, wanted, sources, label, bid):
        """The new lines in the sketch: the ones that stay in their places, the dropped ones out, new ones at the end."""
        drawn = [i for i, g in enumerate(old) if not sk.getConstruction(i) and g.TypeId != "Part::GeomPoint"]
        gone = [i for i in drawn if i not in sources]
        poles = {c.First for c in sk.Constraints if c.Type == "InternalAlignment" and c.Second in gone}
        now = {was: new for was, new in zip(sources, wanted) if was is not None}
        geos = list(old)
        for i, new in now.items():
            geos[i] = new
        inner = {}
        for c in sk.Constraints:                        # a curve's control points stand on its poles
            if c.Type == "InternalAlignment" and c.Second in now and geos[c.First].TypeId == "Part::GeomCircle":
                at = getattr(c, "InternalAlignmentIndex", -1)
                if 0 <= at < geos[c.Second].NbPoles:
                    ring = Part.Circle(geos[c.Second].getPole(at + 1), V(0, 0, 1), geos[c.First].Radius)
                    for ext in geos[c.First].getExtensions():
                        ring.setExtension(ext)
                    inner[c.First] = ring
        for i, ring in inner.items():
            geos[i] = ring
        touched = set(gone) | set(inner) | {i for i, new in now.items() if not self._same_line(old[i], new)}
        tied = {p.lstrip("."): e for p, e in sk.ExpressionEngine}
        was_rectangle = _is_rectangle([g for i, g in enumerate(old) if i in drawn])
        rectangle = _is_rectangle(wanted)
        keep, drop = [], []
        for i, c in enumerate(sk.Constraints):
            answer = True
            if any(g in gone or g in poles for g in _uses(c)):
                answer = False
            elif touched & set(_uses(c)):
                answer = _now(c, geos)
            size = c.Type in SIZES
            if size and answer is not True:
                same = answer is not False and abs(answer - c.Value) <= 1e-9
                formula = tied.get(f"Constraints.{c.Name}") or tied.get(f"Constraints[{i}]")
                if formula and not same:
                    raise OpError(f"{label}: that side's length comes from a formula ({formula}). Change it there, or clear "
                                  "the formula first", about=[bid])
                if answer is not False and not same:
                    c = _again(c, answer) if abs(answer) > TOL else None
                elif answer is False:
                    c = None
            elif answer is False:
                c = None
            if c is not None and was_rectangle and not rectangle and c.Name in ("Length", "Width"):
                c.Name = ""                             # Properties calls a sketch with both a rectangle
            keep.append(c) if c is not None else drop.append(i)
        if drop:
            for i in reversed(drop):
                sk.delConstraint(i)
        sk.Geometry = geos
        sk.Constraints = keep
        if gone:
            for i in sorted(set(gone) | poles, reverse=True):     # a curve's control points go with it
                sk.delGeometry(i)
        for new, was in zip(wanted, sources):
            if was is None:
                sk.addGeometry(new, False)
        self._hold_still(sk, wanted, label, bid)

    @staticmethod
    def _same_line(a, b):
        if a.TypeId != b.TypeId:
            return False
        ea, eb = a.toShape(), b.toShape()
        return all((ea.valueAt(ea.FirstParameter + k * (ea.LastParameter - ea.FirstParameter)) - eb.valueAt(
            eb.FirstParameter + k * (eb.LastParameter - eb.FirstParameter))).Length <= 1e-9 for k in (0.0, 0.3, 0.5, 1.0))

    def _hold_still(self, sk, wanted, label, bid):
        """The solver must leave the outline where it was put: constraints that move it go."""
        def off():
            self.doc.recompute([sk])
            left = sk.Shape.Edges
            ends = [sk.Placement.multVec(p) for g in wanted for p in (_ends(g) or (g.toShape().valueAt(0.0),))]
            return sk.Shape.isNull() or len(left) != len(wanted) or any(
                min(e.distToShape(Part.Vertex(p))[0] for e in left) > TOL * 0.1 for p in ends)
        if not off():
            return
        drawn = [i for i in range(len(sk.Geometry)) if not sk.getConstruction(i) and sk.Geometry[i].TypeId != "Part::GeomPoint"]
        sk.Constraints = [c for c in sk.Constraints if c.Type in ("Block", "InternalAlignment")]
        geos = list(sk.Geometry)
        order = sorted(range(len(wanted)), key=lambda k: self._place_of(geos, drawn, wanted[k]))
        for i, k in zip(drawn, order):
            geos[i] = wanted[k]
        sk.Geometry = geos
        if off():
            raise OpError(f"{label} can't take that shape: the sketch's own rules in FreeCAD hold it", about=[bid])

    @staticmethod
    def _place_of(geos, drawn, line):
        ids = [e.Id for e in line.getExtensions() if hasattr(e, "Id")]
        for i in drawn:
            if ids and any(getattr(e, "Id", None) in ids for e in geos[i].getExtensions()):
                return i
        return len(geos)
