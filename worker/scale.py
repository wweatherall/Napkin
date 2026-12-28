"""Scale (T606, H846): bigger or smaller, evenly or along one axis, by changing the real sizes where it can (G02, G14).

A board's drawing and pull take the new numbers, so it stays an ordinary board; a shape without such numbers becomes an
ellipsoid, an oval or FreeCAD's own Scale of it (scale_base.py, H858). What stood on it is put back by one rule (`Stretch`), written once here for every kind of step:
- the board itself grows from the anchor: every size times its factor, the anchor (a corner or a side of its box) put;
- a later drawing (a mortise, a notch, a hole, a tenon) keeps its size and stays as far from the end it is nearest; one in
  the exact middle stays in the middle; one that runs the board's whole length grows with it;
- fillets, chamfers and edge profiles keep their size and take their edges again by where they are now (G08).
With `features` (the preference "Scale holes and roundings as well") everything scales evenly instead: positions and,
in even scaling, sizes too. A stretched hole would be an oval, so in a one-axis stretch holes and roundings keep their
size even then.

A drawing is changed by mapping its geometry and then giving every dimension the value the mapped geometry has
(`_remap_sketch`), so rectangles, circles, polygons and outlines drawn with lines or curves all take the same path; a
later circle or arc is mapped only where the map keeps it round. Scale refuses in plain words what it can't do (G10): a
skew, a value set by a formula, a tie it would break. Linked copies share one shape: scaling one scales
its family, as Push/Pull does.

All geometry is in the board's own frame (its definition's), where the scale is per axis.
Entry point: ScaleActions.op_scale."""
from itertools import product
from math import isfinite

import FreeCAD as App
import Part

from board_kinds import BoardRef
from common import OpError, TOL, V, board_label, exact_box, is_flat, is_line, unit, vec
from feature_stack import DRESSUP_TYPES, HOLE
from naming import step_name
from sitting import holder, tie_text
from scale_base import AXIS_TOL, PULLS, _drawing_stretches, aligned, built_on, first_later, is_joined, scaled_chain, sketch_of

CONTRACTS = [{
    "type": "scale",
    "fields": {
        "targets": {"required": True, "kind": "[string]", "description": "Boards and groups, scaled together."},
        "anchor": {"required": True, "kind": "Point", "description": "What stays put (world mm): the opposite corner or side."},
        "factors": {"required": True, "kind": "Displacement", "unit": "number",
                    "description": "How many times as big along each of `axes` (1 = unchanged)."},
        "axes": {"required": False, "kind": "[[number, number, number]]", "unit": "number",
                 "description": "The three directions the factors go along (world), default red, green, blue."},
        "features": {"required": False, "kind": "bool", "default": False,
                     "description": "Holes, cuts and roundings scale too (preference scale.features)."},
    },
    "refers_to": ["targets"],
    "creates": ["id"],
    "tool": "viewport/tools/scale_tool.gd",
}]

EDGE_TOL = 0.01         # mm: how far off an edge or a face a point that belongs on it may be
SAMPLES = 33            # points along a curve, to know it again
PIPES = ("PartDesign::AdditivePipe", "PartDesign::SubtractivePipe")
SIZES = ("Distance", "DistanceX", "DistanceY", "Radius", "Diameter")
SIDE_WORDS = {0: ("left end", "right end"), 1: ("front", "back"), 2: ("bottom", "top")}


def _box(bb):
    return [bb.XMin, bb.YMin, bb.ZMin], [bb.XMax, bb.YMax, bb.ZMax]


def _bounds(shape):
    return _box(exact_box(shape))


class Stretch:
    """The scale in one board's own frame: `s` per axis about `a`, asked of the board's whole box (`wlo`, `whi`, what
    sticks out of it included: a tenon); the board's first step's box (`lo`, `hi`). What sticks out past the first step
    keeps its size, so the first step takes up the rest (`k`, `c`: x -> k x + c on each axis); with `features` everything
    scales as asked."""

    def __init__(self, s, a, lo, hi, wlo, whi, features, label=""):
        self.s, self.a, self.lo, self.hi, self.features = list(s), V(a), lo, hi, features
        self.even = max(s) - min(s) <= 1e-12
        self.k, self.c = [], []
        for i in range(3):
            asked = lambda x: self.a[i] + self.s[i] * (x - self.a[i])
            if features or hi[i] - lo[i] <= TOL:
                k = self.s[i]
                self.k.append(k)
                self.c.append(self.a[i] * (1 - k))
                continue
            lo2, hi2 = asked(wlo[i]) + (lo[i] - wlo[i]), asked(whi[i]) - (whi[i] - hi[i])
            k = (hi2 - lo2) / (hi[i] - lo[i])
            if k <= 1e-6:
                raise OpError(f"{label} can't be made that small: what sticks out of it would take up all its length. "
                              "Make it bigger, or turn on Scale holes and roundings as well", about=[])
            self.k.append(k)
            self.c.append(lo2 - k * lo[i])

    def L(self, i, x):
        return self.k[i] * x + self.c[i]

    def whole(self, p):
        return V(*(self.L(i, p[i]) for i in range(3)))

    def kept(self, i, m):
        """Where a later step's middle goes along axis i: as far from the end it is nearest; the middle stays the middle."""
        if self.features or abs(self.s[i] - 1.0) <= 1e-12:
            return self.L(i, m)
        lo, hi = self.lo[i], self.hi[i]
        d0, d1 = m - lo, hi - m
        if abs(d0 - d1) <= TOL:
            return (self.L(i, lo) + self.L(i, hi)) * 0.5 + (m - (lo + hi) * 0.5)
        return self.L(i, lo) + d0 if d0 < d1 else self.L(i, hi) - d1

    def spans(self, i, lo, hi):
        return lo <= self.lo[i] + TOL and hi >= self.hi[i] - TOL

    def later(self, lo, hi, normal):
        """The map (per axis: factor, offset) for a later step's drawing whose box is lo..hi and which faces `normal`."""
        axes = []
        for i in range(3):
            if abs(self.s[i] - 1.0) <= 1e-12:
                axes.append((1.0, 0.0))
            elif i == normal:                       # its plane: on a face, with the face; else by the nearest end
                c = lo[i]
                axes.append((1.0, self.kept(i, c) - c) if not self.features else (self.k[i], self.c[i]))
            elif self.features and self.even or not self.features and self.spans(i, lo[i], hi[i]):
                axes.append((self.k[i], self.c[i]))                         # with the board
            else:
                m = (lo[i] + hi[i]) * 0.5
                axes.append((1.0, self.kept(i, m) - m))
        return PointMap(axes)

    def joint(self, sk):
        """The map for the drawing of a joint (a tenon, a mortise, a housing with another board of the selection in it): with
        the board, so both halves still meet. One the stretch would make another shape (a round tenon) keeps its size and
        goes with its middle."""
        whole = PointMap.of(self)
        if whole.round_in(sk.Placement.Rotation.multVec(V(0, 0, 1))) or _drawing_stretches(sk, self.k):
            return whole
        lo, hi = _local_box(sk, 0, len(sk.Geometry))
        return PointMap([(1.0, self.L(i, (a + b) * 0.5) - (a + b) * 0.5) for i, (a, b) in enumerate(zip(lo, hi))])


class ScaledShape:
    """A shape Scale sent through one map as a whole (not a pull, whose faces later_steps follows by its numbers): what
    stood on one of its faces asks where that face is now (later_steps.find_face, sitting.py)."""

    def __init__(self, st, shape):
        self.st, self.flat = st, [f for f in shape.Faces if is_flat(f)]

    def face_went(self, p, n):
        """(point, normal) now, for a point in the plane of one of its flat faces before (FreeCAD's seat for a piece may lie
        beside the face): moved only as far as the face itself did."""
        from later_steps import face_on_plane
        if not any(face_on_plane(f, p, n, EDGE_TOL) for f in self.flat):
            return None
        turned = unit(V(*(n[i] / self.st.k[i] for i in range(3))))
        return p + turned * (self.st.whole(p) - p).dot(turned), turned


class PointMap:
    """x -> factor * x + offset on each of the board's axes."""

    def __init__(self, axes):
        self.axes = axes

    @classmethod
    def of(cls, st):
        return cls([(st.k[i], st.c[i]) for i in range(3)])

    def __call__(self, p):
        return V(*(f * p[i] + o for i, (f, o) in enumerate(self.axes)))

    def shift_only(self):
        return all(abs(f - 1.0) <= 1e-12 for f, _ in self.axes)

    def round_in(self, normal_local):
        """Whether a circle in a plane across `normal_local` stays a circle."""
        n = aligned(normal_local)
        fs = [f for i, (f, _) in enumerate(self.axes) if i != n] if n is not None else [f for f, _ in self.axes]
        return max(fs) - min(fs) <= 1e-12

    def same(self, other):
        return all(abs(f - g) <= 1e-12 and abs(o - p) <= 1e-9 for (f, o), (g, p) in zip(self.axes, other.axes))


IDENTITY = PointMap([(1.0, 0.0)] * 3)


# ---------- a drawing ----------
def _clusters(sk):
    """Index ranges of the geometry of each drawing a sketch holds (a hole run holds several, `SSOpRanges`)."""
    n = len(sk.Geometry)
    try:
        import json
        held = json.loads(getattr(sk, "SSOpRanges", "") or "{}")
        # A copied hole's `<op>:copies` holds one range for each copy, every other key a single range.
        ranges = sorted(r for key, v in held.items() for r in (v if key.endswith(":copies") else [v]))
    except ValueError:
        ranges = []
    ranges = [r for r in ranges if 0 <= r[0] < r[1] <= n]
    if not ranges or ranges[0][0] != 0 or sum(b - a for a, b in ranges) != n:
        return [(0, n)]
    return [tuple(r) for r in ranges]


def _local_box(sk, first, last):
    """Box of geometry first..last of `sk` in its Body's frame."""
    bb = App.BoundBox()
    for geo in sk.Geometry[first:last]:
        try:
            shape = geo.toShape()
        except Exception:                       # a construction point FreeCAD can't make a shape of
            continue
        shape.Placement = sk.Placement
        bb.add(shape.BoundBox)
    return _box(bb)


def _mapped(geo, g, round_ok):
    """`geo` with its points sent through g (sketch plane -> sketch plane), or None when it can't stay what it is."""
    geo = geo.copy()
    kind = geo.TypeId
    if kind == "Part::GeomLineSegment":
        a, b = g(geo.StartPoint), g(geo.EndPoint)
        out = Part.LineSegment(a, b)
    elif kind == "Part::GeomPoint":
        p = g(V(geo.X, geo.Y, geo.Z))
        out = Part.Point(p)
    elif kind in ("Part::GeomCircle", "Part::GeomArcOfCircle"):
        if not round_ok:
            return None
        c = g(geo.Center)
        edge = g(geo.Center + V(geo.Radius, 0, 0)) - c
        geo.Center = c
        geo.Radius = edge.Length
        out = geo
    elif kind == "Part::GeomBSplineCurve":
        for k, p in enumerate(geo.getPoles(), 1):          # an affine map of a B-spline is that of its poles
            geo.setPole(k, g(p))
        out = geo
    else:
        return None
    return out


def _point(geos, geo, pos):
    """A sketch point by FreeCAD's numbering (pos 1 start, 2 end, 3 centre); the root for geo -1."""
    if geo == -1:
        return V()
    g = geos[geo]
    if g.TypeId == "Part::GeomPoint":
        return V(g.X, g.Y, g.Z)
    if pos == 3 or g.TypeId == "Part::GeomCircle":
        return V(g.Center)
    if g.TypeId == "Part::GeomLineSegment":
        return V(g.StartPoint if pos == 1 else g.EndPoint)
    return V(g.StartPoint if pos == 1 else g.EndPoint)


def _size_now(c, geos):
    """The value a dimension has on `geos`, or None for one Scale doesn't recompute."""
    if c.Type in ("Radius", "Diameter"):
        r = geos[c.First].Radius
        return r if c.Type == "Radius" else 2 * r
    if c.Type in ("DistanceX", "DistanceY", "Distance"):
        if c.First < -1 or -2000 < c.Second < -1:       # to an axis: not one of Napkin's
            return None
        if c.Second <= -2000:                           # one line's own length
            if c.FirstPos not in (0,) or geos[c.First].TypeId != "Part::GeomLineSegment":
                return None
            p, q = V(geos[c.First].StartPoint), V(geos[c.First].EndPoint)
        else:
            p, q = _point(geos, c.First, c.FirstPos), _point(geos, c.Second, c.SecondPos)
        d = q - p
        if c.Type == "DistanceX":
            return d.x
        if c.Type == "DistanceY":
            return d.y
        return d.Length
    return None


def _remap_sketch(sk, maps, label, what):
    """Send each drawing in `sk` through its map (body frame -> body frame) and give every dimension its new value.
    The sketch's own origin goes with the first drawing, which is where Napkin ties its corner or centre."""
    place = App.Placement(sk.Placement)
    rot = place.Rotation
    back = rot.inverted()
    first = maps[0][1]
    origin = first(place.Base)
    n_local = rot.multVec(V(0, 0, 1))
    geos = list(sk.Geometry)
    for (lo, hi), m in maps:
        round_ok = m.round_in(n_local)
        g = lambda q, m=m: back.multVec(m(place.multVec(q)) - origin)
        for k in range(lo, hi):
            new = _mapped(geos[k], g, round_ok)
            if new is None:
                raise OpError(f"{label} can't be stretched like that: {what} would become an oval. Scale it evenly, "
                              "or along its length", about=[])
            geos[k] = new
    tied = {p.lstrip(".") for p, _ in sk.ExpressionEngine}
    changes = []
    for i, c in enumerate(sk.Constraints):
        if c.Type not in SIZES:
            continue
        now = _size_now(c, geos)
        if now is None:
            if c.Type in ("Distance",):
                raise OpError(f"{label} can't be scaled like that: {what} has a size Scale can't follow yet", about=[])
            continue
        if abs(now - c.Value) <= 1e-9:
            continue
        if f"Constraints.{c.Name}" in tied or f"Constraints[{i}]" in tied:
            expr = next((e for p, e in sk.ExpressionEngine if p.lstrip(".") in (f"Constraints.{c.Name}", f"Constraints[{i}]")), "")
            raise OpError(f"{label} can't be scaled: {what}'s {c.Name or 'size'} comes from a formula ({expr}). "
                          "Change it there, or clear the formula first", about=[])
        changes.append((i, now))
    if any(p.lstrip(".").startswith("Placement") for p, _ in sk.ExpressionEngine) and not (origin - place.Base).Length <= 1e-9:
        raise OpError(f"{label} can't be scaled: where {what} sits comes from a formula. Clear it first", about=[])
    construction = [sk.getConstruction(k) for k in range(len(geos))]

    def draw():
        sk.Geometry = geos
        for k, flag in enumerate(construction):
            if sk.getConstruction(k) != flag:
                sk.setConstruction(k, flag)
    draw()
    for i, value in changes:
        sk.setDatum(i, App.Units.Quantity(f"{value!r} mm"))
    if changes:                         # each size solved with the next ones still old, which moves what nothing holds (an
        draw()                          # outline edited since, H864): with every size in, the lines go where they belong
    sk.Placement = App.Placement(origin, rot)


def _live_fit(model, feat):
    """The board a fitted step follows, or "": a fit let go of ("Detached · shape kept", its board gone, paused) is
    plain stock, whose sizes Scale changes like any other (William's door's rails are)."""
    if not hasattr(feat, "SSStock") or getattr(feat, "SSFitPaused", False):
        return ""
    target = getattr(feat, "SSTargetId", "") or ""
    return target if target in model.bodies() else ""


# ---------- edges and faces, found again by where they went (G08) ----------
def _spine_is_a_path(feat):
    """Whether a pipe is a Sweep along drawings, not an edge profile along the board's own edges."""
    spine = getattr(feat, "Spine", None)
    return feat.TypeId in PIPES and bool(spine) and spine[0] is not None and spine[0].TypeId == "PartDesign::SubShapeBinder"


def _touches(sk):
    """Whether a drawing lies on a curved face the way curved_face.py puts it there."""
    held = getattr(sk, "AttachmentSupport", None) or []
    return str(getattr(sk, "MapMode", "")) == "TangentPlane" and len(held) == 2 and held[1][0].TypeId == "PartDesign::Point"


def _points_on(face):
    return [v.Point for v in face.Vertexes] + [p for e in face.Edges if not e.Degenerated for p in e.discretize(Number=5)]


def _face_through(shape, points, maps):
    """(map, name) of the face of `shape` that `points` went onto."""
    for m in maps:
        there = [Part.Vertex(m(p)) for p in points]
        for i, face in enumerate(shape.Faces, 1):
            if all(face.distToShape(v)[0] <= EDGE_TOL for v in there):
                return m, f"Face{i}"
    return None, None


def _edge_through(shape, edge, maps):
    """The name in `shape` of the edge that was `edge` (its ends, its middle, whether it is straight, points along it)."""
    import later_steps
    a, b, mid, line, points = edge
    for ma, mb in product(maps, maps) if line else ((m, m) for m in maps):
        middle = ma(mid) if ma.same(mb) else (ma(a) + mb(b)) * 0.5
        hit = later_steps._edge_at(shape, ma(a), mb(b), middle, line)
        if hit:
            return hit
    # A curve FreeCAD draws from another point now (a circle that became an oval): it runs through the same points.
    for m in maps if points else ():
        there = [m(p) for p in points]
        length = sum((q - p).Length for p, q in zip(there, there[1:]))
        for i, e in enumerate(shape.Edges, 1):
            if not e.Degenerated and abs(e.Length - length) <= 0.01 * length \
                    and all(e.distToShape(Part.Vertex(p))[0] <= EDGE_TOL for p in there[::4]):
                return f"Edge{i}"
    return None


def _adds(feat):
    return (feat.TypeId in ("PartDesign::Pad", "PartDesign::Revolution") or "Additive" in feat.TypeId) \
        and not feat.AddSubShape.isNull()


def skewed(bid):
    return OpError(f"{board_label(bid)} sits at an angle to the stretch: it would be skewed. Scale it on "
                   "its own, along its own length, or evenly", about=[bid])


class Before:
    """A board's shape as it was before Scale touched anything, for putting back what stood on it."""

    def __init__(self, model, body, st, bid, derived=False, joints=()):
        self.st, self.bid, self.label, self.joints = st, bid, board_label(bid), joints
        self.derived = derived          # made from other boards that are scaled themselves: nothing of its own to change
        self.chain = scaled_chain(body)
        self.base = self.chain[0]
        self.size = self.base.Shape.Volume
        self.shapes = [f.Shape for f in self.chain]
        self.edges, self.faces = model._scale_edges_before(self.chain), model._scale_faces_before(self.chain)
        self.went = None if self.base.TypeId in PULLS else ScaledShape(st, self.base.Shape.copy())


# ---------- the action ----------
class ScaleActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_scale(self, op):
        factors = [float(f) for f in op["factors"]]
        if any(not isfinite(f) or f <= 1e-6 for f in factors):
            raise OpError("Scale needs a size above zero: type 2x, 50% or the finished size", about=op["targets"])
        axes = [unit(vec(a)) for a in op.get("axes") or ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        if len(axes) != 3 or any(abs(axes[i].dot(axes[j])) > AXIS_TOL for i in range(3) for j in range(i)):
            raise OpError("Scale's three directions must be square to each other", about=op["targets"])
        anchor, features = vec(op["anchor"]), bool(op.get("features", False))
        if all(abs(f - 1.0) <= 1e-12 for f in factors):
            raise OpError("That's the same size", about=op["targets"])
        boards = self._scale_boards(op["targets"])
        world = lambda p: anchor + sum((axes[k] * (factors[k] * (p - anchor).dot(axes[k])) for k in range(3)), V())
        lifted = self._scale_lifted_before()
        if len(boards) > 1:                     # rows, mirrored pairs, linked copies and joints: scale_together.py
            scaled, changed = self.scale_together(boards, world, anchor, axes, factors, features)
        else:
            (bid, obj), = boards.items()
            st = self._scale_alone(bid, obj, anchor, axes, factors, features)
            dfn = BoardRef(self, obj).definition_frame()[0]
            scaled = {dfn.Name: (st, bid)}
            self._check_ties(boards, scaled, world)
            drawn = self._drawings_on(scaled)
            try:
                changed = self._scale_body(dfn, st, bid)
            except OpError as e:
                if e.about:
                    raise
                raise OpError(str(e), about=[bid]) from None
            self._scale_drawings_on(drawn, scaled)
        self._scale_lifted(lifted, scaled)
        for bid, (ball, data) in self.sitting(boards).items():
            if data["on"] in boards:            # scaled with what it sits on: its seat goes along the surface too
                dfn = BoardRef(self, boards[data["on"]]).definition_frame()[0]
                own = BoardRef(self, ball).definition_frame()[0]
                self._scaled_balls[bid] = scaled[dfn.Name][0]
                holder(ball).Sunk = holder(ball).Sunk.Value * scaled[own.Name][0].s[2]
        return list(dict.fromkeys(changed))

    def _scale_alone(self, bid, obj, anchor, axes, factors, features):
        """The scale in one board's own frame, which stays where it is."""
        dfn, frame = BoardRef(self, obj).definition_frame()
        if dfn is None or getattr(dfn, "TypeId", "") != "PartDesign::Body":
            raise OpError(f"{board_label(bid)} can't be scaled yet: only boards made in Napkin can", about=[bid])
        # A board axis can lie anywhere in a plane stretched equally both ways.
        # Only mixing different factors along one axis would skew the board.
        local = [frame.dir(a) for a in axes]
        s = []
        for i in range(3):
            along = [f for f, a in zip(factors, local) if abs(a[i]) > AXIS_TOL]
            if max(along) - min(along) > 1e-12:
                raise skewed(bid)
            s.append(along[0])
        # a ball that sits on something keeps its origin, and its tie puts its foot back on its seat
        return self._stretch_of(dfn, bid, s, V() if tie_text(obj) else frame.pt(anchor), features)

    @staticmethod
    def _stretch_of(dfn, bid, s, a, features, joints=()):
        """`Stretch` for a board's shape. A joint isn't something that sticks out: it goes with the board."""
        chain = scaled_chain(dfn)
        if not chain or chain[0].Shape.isNull() or chain[-1].Shape.isNull():
            raise OpError(f"{board_label(bid)} has no shape to scale", about=[bid])
        lo, hi = _bounds(chain[0].Shape)
        wlo, whi = _bounds(chain[-1].Shape)
        if any(f.Name in joints for f in chain):
            out = [_bounds(f.AddSubShape) for f in chain[1:] if f.Name not in joints and _adds(f)] + [(lo, hi)]
            wlo, whi = [min(b[0][i] for b in out) for i in range(3)], [max(b[1][i] for b in out) for i in range(3)]
        try:
            return Stretch(s, a, lo, hi, wlo, whi, features, board_label(bid))
        except OpError as e:
            raise OpError(str(e), about=[bid]) from None

    def resize_shape(self, bid, obj, path, value):
        """A size typed in Properties for an egg, an oval or a Scale step (`sized_axis`): that axis only, by the same
        rules as Scale. The board's low side stays put; an oval, or a ball centred on where it was put, its middle."""
        from scale_base import OVAL, factors_of, oval_sizes, sized_axis, way_of
        i = sized_axis(obj, path)
        board, dfn = self.body(bid), self.definition(self.body(bid))
        chain = scaled_chain(dfn)
        base, label = chain[0], board_label(bid)
        if obj.TypeId == "Part::Scale":
            now = factors_of(obj)[i]
        elif oval_sizes(obj):
            now = obj.Constraints[oval_sizes(obj)[path.split(".")[-1]]].Value
            base = next((f for f in chain if sketch_of(f) == obj), base)
        else:
            now = getattr(obj, path).Value
        if value <= TOL:
            raise OpError("Enter a size above zero", about=[bid])
        if base != chain[0]:
            raise OpError(f"{label}'s size comes from another step", about=[bid])
        f = value / now
        if abs(f - 1.0) <= 1e-12:
            return self._scale_family(dfn)
        lo, hi = _bounds(base.Shape)
        a = V(*lo)
        if tie_text(board):
            a = V()                             # it sits there
        elif way_of(base, [2.0 if j == i else 1.0 for j in range(3)]) == OVAL or getattr(base, "SSOnSurface", None) is False:
            a = (V(*lo) + V(*hi)) * 0.5
        s = [f if j == i else 1.0 for j in range(3)]
        st = Stretch(s, a, lo, hi, lo, hi, False, label)
        _, frame = BoardRef(self, board).definition_frame()
        along = V(*(frame.dir(V(*(float(j == k) for k in range(3))))[i] for j in range(3)))
        off = frame.pt(V())[i]
        world = lambda p: p + along * ((f - 1.0) * (p.dot(along) + off - a[i]))
        self._check_ties({bid: board}, {dfn.Name: (st, bid)}, world)
        return self._scale_body(dfn, st, bid)

    def _scale_boards(self, targets):
        """{BodyId: board} for the targets: boards, and every board in a group."""
        bodies, groups, out = self.bodies(), self.assemblies(), {}

        def take(group):
            for obj in self.assembly_leaf_members(group):
                if getattr(obj, "BodyId", "") in bodies:
                    out[obj.BodyId] = bodies[obj.BodyId]
            for member in group.Group:
                if getattr(member, "SSRole", "") == "assembly":
                    take(member)
        for t in dict.fromkeys(targets):
            if t in bodies:
                out[t] = bodies[t]
            elif t in groups:
                take(groups[t])
            elif self.drawing(t) is not None:
                raise OpError("Scale works on boards: change a drawing's size in Properties", about=[t])
            else:
                raise OpError(f"{board_label(t)} isn't in the model any more", about=[t])
        if not out:
            raise OpError("Select a board or a group to scale", about=list(targets))
        return out

    def _check_ties(self, boards, scaled, world):
        """A tied board follows its tie (I125): refuse where the scale would pull one off its face, naming it (G10)."""
        import plane_fit
        moving = set(boards)
        for bid, obj in boards.items():
            dfn = BoardRef(self, obj).definition_frame()[0]
            for feat in scaled_chain(dfn):
                target = _live_fit(self, feat)
                if target and target not in moving:
                    raise OpError(f"{board_label(bid)} is fitted to {board_label(target)}: it follows that board. Type "
                                  f"its length in Properties to untie it, or scale {board_label(target)} and it follows",
                                  about=[bid])
            base = scaled_chain(dfn)[0]
            for number, feat in enumerate(built_on(base) if is_joined(base) else (), 1):
                tied = getattr(feat, "SSTiedBoard", "") or ""
                if tied and tied not in moving:                    # its end would come from two places at once: the tie and the scale
                    raise OpError(f"{board_label(bid)}'s step {number}, {step_name(feat)}, is tied to {board_label(tied)}'s face: "
                                  "scaling would pull it off. Type its length in Properties to untie it", about=[bid])
            tied = getattr(base, "SSTiedBoard", "") or ""
            if tied and tied not in moving and base.TypeId in PULLS:
                st = scaled[dfn.Name][0]
                n = aligned(base.Profile[0].Placement.Rotation.multVec(V(0, 0, 1)))
                if abs(st.k[2 if n is None else n] - 1.0) > 1e-12:
                    raise OpError(f"{board_label(bid)}'s length is tied to {board_label(tied)}: scaling would pull it off. "
                                  f"Type its length in Properties to untie it, or scale {board_label(tied)} with it",
                                  about=[bid])
            st = scaled[dfn.Name][0]
            for number, feat in enumerate(scaled_chain(dfn)[1:], first_later(dfn)):
                tied = getattr(feat, "SSTiedBoard", "") or ""
                sk = self._later_sketch(feat)
                if not tied or tied in moving or sk is None:
                    continue
                n = aligned(sk.Placement.Rotation.multVec(V(0, 0, 1)))
                c = sk.Placement.Base[n] if n is not None else 0.0
                if n is not None and abs(st.kept(n, c) - c) > TOL:     # its end would leave the face it is tied to
                    raise OpError(f"{board_label(bid)}'s step {number}, {step_name(feat)}, is tied to {board_label(tied)}'s face: "
                                  f"scaling would pull it off. Type its length in Properties to untie it, or scale "
                                  f"{board_label(tied)} with it", about=[bid])
            frame = plane_fit.tie_frame(obj)
            if frame is None:
                continue
            _, _, _, origin, axes, sizes = frame
            for tie in plane_fit._tie_data(obj)["ties"]:
                if tie.get("target") in moving:
                    continue
                ax, side = int(tie["axis"]), int(tie["side"])
                end = origin + (axes[ax] * sizes[ax] if side > 0 else V())
                if abs((world(end) - end).dot(unit(axes[ax]))) > TOL or tie.get("kind") == "follow" and (world(end) - end).Length > TOL:
                    words = SIDE_WORDS.get(ax, ("start", "end"))[1 if side > 0 else 0]
                    raise OpError(f"{board_label(bid)}'s {words} is tied to {board_label(tie['target'])}: scaling would pull "
                                  f"it off. Untie it first (right-click it), or scale {board_label(tie['target'])} with it",
                                  about=[bid])

    def _scale_body(self, body, st, bid):
        """One board's shape (its family's) at its new sizes, what stood on it put back by `Stretch`."""
        was = Before(self, body, st, bid)
        self._scale_first_step(body, was)
        return self._scale_later_steps(body, was)

    def _scale_first_step(self, body, was):
        """The shape a board is made from, at its new sizes."""
        if self._held_steps is not None:
            self._held_steps.pop(body.Name, None)       # later_steps' own settle leaves it alone: this puts back every step
        if was.went is not None:
            self._scaled[body.Name] = was.went
        if was.derived:
            return
        for pad in filter(None, [getattr(was.base, "SSStock", None)]):      # the board as it was before its fit
            for prop in ("Length", "Length2"):
                setattr(pad, prop, getattr(pad, prop).Value * self._along_pull(pad, was.st.k))
            if pad.Profile[0] != was.base.Profile[0]:
                self._remap(pad.Profile[0], PointMap.of(was.st), was.label, "its outline")
        if _live_fit(self, was.base) and str(was.base.Type) == "Length":
            was.base.setExpression("Length", None)      # plane_fit ties it to its face again after the action
        base = self.scale_shape(body, was.base, was.st.k, was.st.c, was.label)
        if base != was.base:
            was.edges.pop(was.base.Name, None)
            was.base, was.chain = base, [base] + was.chain[1:]

    @staticmethod
    def _along_pull(feat, k):
        n = aligned(sketch_of(feat).Placement.Rotation.multVec(V(0, 0, 1)))
        return k[n] if n is not None else k[0]

    def _scale_later_steps(self, body, was):
        """What stands on the board's shape, back where `Stretch` says, on the shape as it is now."""
        st, bid, label, chain, base = was.st, was.bid, was.label, was.chain, was.base
        before, edges, faces, size = was.shapes, was.edges, was.faces, was.size
        maps, whole = [], PointMap.of(st)       # [(map, the step's old shape)]: where things went, for the edges
        maps.append(whole)
        seen = set()
        for n, feat in enumerate(chain[1:], first_later(body)):
            if feat.TypeId in DRESSUP_TYPES and not _spine_is_a_path(feat):
                if st.features and st.even:
                    for prop in ("Radius", "Size", "Size2"):
                        if hasattr(feat, prop) and not self._formula(feat, prop):
                            setattr(feat, prop, getattr(feat, prop).Value * st.s[0])
                continue
            if "Loft" in feat.TypeId or feat.TypeId in PIPES and _spine_is_a_path(feat):
                shift = self._shift_drawings(feat, st, label, f"step {n}, {step_name(feat)},")
                if shift is not None:
                    maps.append(shift)
                continue
            sk = self._later_sketch(feat)
            if sk is None or sk.Name in seen:
                continue
            seen.add(sk.Name)
            if _touches(sk):
                continue                    # on a curved face: `_seat_on_face`, once that face is there
            if getattr(sk, "MapMode", "Deactivated") != "Deactivated":
                raise OpError(f"{label} can't be scaled: step {n}, {step_name(feat)}, is attached to a face in FreeCAD", about=[bid])
            if feat.Name in was.joints:
                m = st.joint(sk)
                _remap_sketch(sk, [((0, len(sk.Geometry)), m)], label, f"step {n}, {step_name(feat)},")
                maps += [m, whole]
                if str(getattr(feat, "Type", "Length")) == "Length" and not getattr(feat, "SSThrough", False):
                    if getattr(feat, "SSTiedBoard", ""):
                        feat.setExpression("Length", None)      # links.refresh_face_ties ties it again after the action
                    if not self._formula(feat, "Length"):
                        feat.Length = feat.Length.Value * self._along_pull(feat, st.k)
                continue
            normal = aligned(sk.Placement.Rotation.multVec(V(0, 0, 1)))
            spans = []
            for lo_hi in _clusters(sk):
                lo, hi = _local_box(sk, *lo_hi)
                spans.append((lo_hi, st.later(lo, hi, normal if normal is not None else -1)))
            if all(m.same(IDENTITY) for _, m in spans) and not (st.features and st.even):
                continue
            _remap_sketch(sk, spans, label, f"step {n}, {step_name(feat)},")
            maps += [m for _, m in spans]
            if st.features and st.even:
                self._scale_depths(feat, st.s[0])
        self.doc.recompute()
        self._refind_scaled_edges(body, chain, edges, faces, maps, bid)
        if not was.derived:
            self._scale_check(base, st, size, label, bid)
        # A pocket can miss the resized stock entirely and still be valid in FreeCAD.
        import later_steps
        for i, feat in enumerate(chain[1:], 1):
            if misses := later_steps.meets_no_more(before[i], before[i - 1], feat.Shape, chain[i - 1].Shape):
                raise later_steps.refusal(self, body, feat, buried=misses == "buried")
        return self._scale_family(body)

    def _formula(self, obj, prop):
        return any(p.lstrip(".") == prop for p, _ in getattr(obj, "ExpressionEngine", ()))

    def _shift_drawings(self, feat, st, label, what):
        """A later loft's or sweep's drawings keep their size and go together by the one rule (a sweep's path needn't
        move: only its shape counts). Returns their map."""
        from scale_base import loft_drawings
        found = loft_drawings(feat) if "Loft" in feat.TypeId else [sketch_of(feat)]
        found = [sk for sk in dict.fromkeys(found) if sk is not None]
        if not found:
            return None
        boxes = [_local_box(sk, 0, len(sk.Geometry)) for sk in found]
        m = st.later([min(b[0][i] for b in boxes) for i in range(3)], [max(b[1][i] for b in boxes) for i in range(3)], -1)
        m = PointMap([(f if st.features and st.even else 1.0, o if st.features and st.even else st.kept(i, mid) - mid)
                      for i, (f, o) in enumerate(m.axes)
                      for mid in [(min(b[0][i] for b in boxes) + max(b[1][i] for b in boxes)) * 0.5]])
        for sk in found:
            _remap_sketch(sk, [((0, len(sk.Geometry)), m)], label, what)
        return m

    def _later_sketch(self, feat):
        """The drawing a later pull, cut or hole is made from, when Scale places it (not one drawn across an edge: that
        goes with the edge, as later_steps does)."""
        if feat.TypeId not in PULLS + (HOLE,) or getattr(feat, "SSStopped", False) or getattr(feat, "SSChamferToPoint", False):
            return None
        return sketch_of(feat)

    def _scale_depths(self, feat, f):
        """With `features`, in even scaling: a cut's depth and a hole's sizes too."""
        if feat.TypeId in PULLS:
            if str(getattr(feat, "Type", "Length")) == "Length" and not self._formula(feat, "Length") \
                    and not getattr(feat, "SSTiedBoard", "") and not getattr(feat, "SSThrough", False):
                feat.Length = feat.Length.Value * f
            return
        for prop in ("Diameter", "Depth", "HoleCutDiameter", "HoleCutDepth"):
            if hasattr(feat, prop) and not self._formula(feat, prop):
                setattr(feat, prop, getattr(feat, prop).Value * f)

    def _scale_edges_before(self, chain):
        """Each dress-up's edges as they are, by their ends and middle (G08), before anything changes."""
        out = {}
        for feat in chain:
            if feat.TypeId not in DRESSUP_TYPES:
                continue
            link = self._edge_link(feat)
            if not link or link[1].Shape.isNull():
                continue
            prop, base, names = link
            shape = base.Shape
            held = []
            for name in names:
                try:
                    e = shape.getElement(name)
                except Exception:
                    return {}
                a, b = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter)
                straight = not e.Degenerated and is_line(e)
                held.append((a, b, e.valueAt((e.FirstParameter + e.LastParameter) * 0.5), straight,
                             [] if straight or e.Degenerated else e.discretize(Number=SAMPLES)))
            out[feat.Name] = (prop, held)
        return out

    @staticmethod
    def _scale_faces_before(chain):
        """The faces later steps start from or reach to, by points on them: {step: [(property, [points of each face])]};
        and the drawings lying on a curved face: {drawing: (touching point, its placement)}."""
        out = {}
        for feat in chain[1:]:
            for prop in ("Profile", "UpToFace", "UpToFace2"):
                link = getattr(feat, prop, None)
                if not (isinstance(link, tuple) and len(link) == 2 and link[0] is not None and any(link[1])) \
                        or not all(n.startswith("Face") for n in link[1]) or link[0].Shape.isNull():
                    continue
                out.setdefault(feat.Name, []).append((prop, [_points_on(link[0].Shape.getElement(n)) for n in link[1]]))
            sk = sketch_of(feat)
            if sk is not None and _touches(sk):
                out[sk.Name] = (V(sk.AttachmentSupport[1][0].Placement.Base), App.Placement(sk.Placement))
        return out

    def _seat_on_face(self, feat, sk, touch, was, maps):
        """A drawing on a curved face goes where the point it touches went, on the plane touching the face there."""
        (base, _), (at, _) = sk.AttachmentSupport[:2]
        here, name = _face_through(base.Shape, [touch], maps)
        if name is None:
            return False
        here = here(touch)
        at.Placement = App.Placement(here, App.Rotation())
        sk.AttachmentSupport = [(base, name), (at, "")]
        self.doc.recompute([at, sk])
        face = base.Shape.getElement(name)
        turn = App.Rotation(was.Rotation.multVec(V(0, 0, 1)), unit(face.normalAt(*face.Surface.parameter(here))))
        wanted = App.Placement(here + turn.multVec(was.Base - touch), turn.multiply(was.Rotation))
        sk.AttachmentOffset = sk.AttachmentOffset.multiply(sk.Placement.inverse()).multiply(wanted)
        return True

    def _refind_scaled_edges(self, body, chain, held, faces, maps, bid):
        """Each later step takes its edges and faces again where they went: with the board, or with the step they
        belong to."""
        import later_steps
        maps = [m for i, m in enumerate(maps) if not any(m.same(o) for o in maps[:i])] + [IDENTITY]
        for feat in chain:
            sk, redo = sketch_of(feat), False
            if sk is not None and sk.Name in faces:
                if not self._seat_on_face(feat, sk, *faces[sk.Name], maps):
                    raise later_steps.refusal(self, body, feat)
                redo = True
            for prop, wanted in faces.get(feat.Name, ()):
                base = getattr(feat, prop)[0]
                names = [_face_through(base.Shape, points, maps)[1] for points in wanted]
                if None in names:
                    raise later_steps.refusal(self, body, feat)
                setattr(feat, prop, (base, names))
                redo = True
            if feat.Name in held:
                prop, edges = held[feat.Name]
                base = getattr(feat, prop)[0]
                if base.Shape.isNull():
                    self.doc.recompute()
                found, lost = [], 0
                for edge in edges:
                    hit = _edge_through(base.Shape, edge, maps)
                    if hit is None:
                        lost += 1
                    elif hit not in found:
                        found.append(hit)
                if lost:
                    raise later_steps.refusal(self, body, feat, lost=lost)
                setattr(feat, prop, (base, found))     # even under the same names: FreeCAD's own (topological) ones are stale
                redo = True
            if redo:
                self.doc.recompute()
                if not feat.isValid() or feat.Shape.isNull():
                    raise later_steps.refusal(self, body, feat)

    def _scale_check(self, base, st, size, label, bid):
        """The board came out the size asked (P21's other half: FreeCAD's answer against the plan)."""
        wrong = OpError(f"{label} can't be made that size: FreeCAD's drawing wouldn't follow", about=[bid])
        if not base.isValid() or base.Shape.isNull() or not base.Shape.Solids:
            raise wrong
        lo, hi = _bounds(base.Shape)
        want_lo = [min(st.L(i, st.lo[i]), st.L(i, st.hi[i])) for i in range(3)]
        want_hi = [max(st.L(i, st.lo[i]), st.L(i, st.hi[i])) for i in range(3)]
        slack = max(10 * TOL, 1e-5 * max(b - a for a, b in zip(want_lo, want_hi)))
        if any(abs(p - q) > slack for p, q in zip(lo + hi, want_lo + want_hi)):
            raise wrong
        size *= st.k[0] * st.k[1] * st.k[2]
        if abs(base.Shape.Volume - size) > 0.02 * size:     # FreeCAD adds up a B-spline solid to within 1%
            raise wrong

    def _scale_family(self, body):
        return [b for b, board in self.bodies().items() if self.definition(board) == body]
