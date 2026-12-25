"""Scale (T606, H846): bigger or smaller, evenly or along one axis, by changing the real sizes (G02, G14).

No scale step goes in: a board's drawing and pull take the new numbers, so it stays an ordinary board. What stood on it
is put back by one rule (`Stretch`), written once here for every kind of step:
- the board itself grows from the anchor: every size times its factor, the anchor (a corner or a side of its box) put;
- a later drawing (a mortise, a notch, a hole, a tenon) keeps its size and stays as far from the end it is nearest; one in
  the exact middle stays in the middle; one that runs the board's whole length grows with it;
- fillets, chamfers and edge profiles keep their size and take their edges again by where they are now (G08).
With `features` (the preference "Scale holes and roundings as well") everything scales evenly instead: positions and,
in even scaling, sizes too. A stretched hole would be an oval, so in a one-axis stretch holes and roundings keep their
size even then.

A drawing is changed by mapping its geometry and then giving every dimension the value the mapped geometry has
(`_remap_sketch`), so rectangles, circles, polygons and outlines drawn with lines or curves all take the same path; a
circle or an arc is mapped only where the map keeps it round. Scale refuses in plain words what it can't do (G10): an
oval, a skew, a loft, a value set by a formula, a tie it would break. Linked copies share one shape: scaling one scales
its family, as Push/Pull does.

All geometry is in the board's own frame (its definition's), where the scale is per axis.
Entry point: ScaleActions.op_scale."""
from itertools import product

import FreeCAD as App
import Part

from board_kinds import BoardRef
from common import OpError, TOL, V, board_label, unit, vec
from feature_stack import DRESSUP_TYPES, HOLE, board_shape_chain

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

AXIS_TOL = 1e-6
PULLS = ("PartDesign::Pad", "PartDesign::Pocket")
SIZES = ("Distance", "DistanceX", "DistanceY", "Radius", "Diameter")
SIDE_WORDS = {0: ("left end", "right end"), 1: ("front", "back"), 2: ("bottom", "top")}


def aligned(d):
    """The axis `d` lies along (0, 1, 2), or None."""
    return next((i for i in range(3) if abs(abs(d[i]) - 1.0) <= AXIS_TOL), None)


def _box(bb):
    return [bb.XMin, bb.YMin, bb.ZMin], [bb.XMax, bb.YMax, bb.ZMax]


def _bounds(shape):
    """A solid's exact box: `BoundBox` is loose round a curve (a B-spline's control polygon)."""
    try:
        return _box(shape.optimalBoundingBox(False, False))
    except Exception:
        return _box(shape.BoundBox)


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
        ranges = sorted(json.loads(getattr(sk, "SSOpRanges", "") or "{}").values())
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
    sk.Geometry = geos
    for k, flag in enumerate(construction):
        if sk.getConstruction(k) != flag:
            sk.setConstruction(k, flag)
    for i, value in changes:
        sk.setDatum(i, App.Units.Quantity(f"{value!r} mm"))
    sk.Placement = App.Placement(origin, rot)


def _live_fit(model, feat):
    """The board a fitted step follows, or "": a fit let go of ("Detached · shape kept", its board gone, paused) is
    plain stock, whose sizes Scale changes like any other (William's door's rails are)."""
    if not hasattr(feat, "SSStock") or getattr(feat, "SSFitPaused", False):
        return ""
    target = getattr(feat, "SSTargetId", "") or ""
    return target if target in model.bodies() else ""


# ---------- the action ----------
class ScaleActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_scale(self, op):
        factors = [float(f) for f in op["factors"]]
        if any(f <= 1e-6 for f in factors):
            raise OpError("Scale needs a size above zero: type 2x, 50% or the finished size", about=op["targets"])
        axes = [unit(vec(a)) for a in op.get("axes") or ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        if len(axes) != 3 or any(abs(axes[i].dot(axes[j])) > AXIS_TOL for i in range(3) for j in range(i)):
            raise OpError("Scale's three directions must be square to each other", about=op["targets"])
        anchor, features = vec(op["anchor"]), bool(op.get("features", False))
        if all(abs(f - 1.0) <= 1e-12 for f in factors):
            raise OpError("That's the same size", about=op["targets"])
        boards = self._scale_boards(op["targets"])
        world = lambda p: anchor + sum((axes[k] * (factors[k] * (p - anchor).dot(axes[k])) for k in range(3)), V())
        scaled = {}
        for bid, obj in boards.items():
            dfn, frame = BoardRef(self, obj).definition_frame()
            if dfn is None or getattr(dfn, "TypeId", "") != "PartDesign::Body":
                raise OpError(f"{board_label(bid)} can't be scaled yet: only boards made in Napkin can", about=[bid])
            s = [1.0, 1.0, 1.0]
            if max(factors) - min(factors) <= 1e-12:
                s = [factors[0]] * 3
            else:
                for k in range(3):
                    i = aligned(frame.dir(axes[k]))
                    if i is None:
                        raise OpError(f"{board_label(bid)} sits at an angle to the stretch: it would be skewed. Scale it on "
                                      "its own, along its own length, or evenly", about=[bid])
                    s[i] = factors[k]
            a = frame.pt(anchor)
            chain = board_shape_chain(dfn)
            if not chain or chain[0].Shape.isNull() or chain[-1].Shape.isNull():
                raise OpError(f"{board_label(bid)} has no shape to scale", about=[bid])
            try:
                st = Stretch(s, a, *_bounds(chain[0].Shape), *_bounds(chain[-1].Shape), features, board_label(bid))
            except OpError as e:
                raise OpError(str(e), about=[bid]) from None
            if dfn.Name in scaled:
                st_was, bid_was = scaled[dfn.Name]
                if PointMap.of(st_was).same(PointMap.of(st)):
                    continue
                raise OpError(f"{board_label(bid_was)} and {board_label(bid)} are linked copies placed apart: scale one and "
                              "the other follows, or make one unique (U) first", about=[bid_was, bid])
            scaled[dfn.Name] = (st, bid)
        self._check_ties(boards, scaled, world)
        changed = []
        for name, (st, bid) in scaled.items():
            try:
                changed += self._scale_body(self.doc.getObject(name), st, bid)
            except OpError as e:
                if e.about:
                    raise
                raise OpError(str(e), about=[bid]) from None
        return list(dict.fromkeys(changed))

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
            for feat in board_shape_chain(dfn):
                target = _live_fit(self, feat)
                if target:
                    raise OpError(f"{board_label(bid)} is fitted to {board_label(target)}: it follows that board. Type "
                                  f"its length in Properties to untie it, or scale {board_label(target)} and it follows",
                                  about=[bid])
            base = board_shape_chain(dfn)[0]
            tied = getattr(base, "SSTiedBoard", "") or ""
            if tied and tied not in moving:
                st = scaled[dfn.Name][0]
                n = aligned(base.Profile[0].Placement.Rotation.multVec(V(0, 0, 1)))
                if abs(st.k[2 if n is None else n] - 1.0) > 1e-12:
                    raise OpError(f"{board_label(bid)}'s length is tied to {board_label(tied)}: scaling would pull it off. "
                                  f"Type its length in Properties to untie it, or scale {board_label(tied)} with it",
                                  about=[bid])
            st = scaled[dfn.Name][0]
            for number, feat in enumerate(board_shape_chain(dfn)[1:], 2):
                tied = getattr(feat, "SSTiedBoard", "") or ""
                sk = self._later_sketch(feat)
                if not tied or tied in moving or sk is None:
                    continue
                n = aligned(sk.Placement.Rotation.multVec(V(0, 0, 1)))
                c = sk.Placement.Base[n] if n is not None else 0.0
                if n is not None and abs(st.kept(n, c) - c) > TOL:     # its end would leave the face it is tied to
                    raise OpError(f"{board_label(bid)}'s step {number}, {feat.Label}, is tied to {board_label(tied)}'s face: "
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
        label = board_label(bid)
        chain = board_shape_chain(body)
        base = chain[0]
        held = self._held_steps
        if held is not None:
            held.pop(body.Name, None)       # later_steps' own settle leaves it alone: this puts back every step
        edges = self._scale_edges_before(chain)
        maps = []                           # [(map, the step's old shape)]: where things went, for the edges
        whole = PointMap.of(st)
        self._scale_base(base, st, whole, label)
        maps.append(whole)
        seen = set()
        for n, feat in enumerate(chain[1:], 2):
            if feat.TypeId in DRESSUP_TYPES:
                if st.features and st.even:
                    for prop in ("Radius", "Size", "Size2"):
                        if hasattr(feat, prop) and not self._formula(feat, prop):
                            setattr(feat, prop, getattr(feat, prop).Value * st.s[0])
                continue
            sk = self._later_sketch(feat)
            if sk is None or sk.Name in seen:
                continue
            seen.add(sk.Name)
            if getattr(sk, "MapMode", "Deactivated") != "Deactivated":
                raise OpError(f"{label} can't be scaled: step {n}, {feat.Label}, is attached to a face in FreeCAD", about=[bid])
            normal = aligned(sk.Placement.Rotation.multVec(V(0, 0, 1)))
            spans = []
            for lo_hi in _clusters(sk):
                lo, hi = _local_box(sk, *lo_hi)
                spans.append((lo_hi, st.later(lo, hi, normal if normal is not None else -1)))
            if all(m.same(IDENTITY) for _, m in spans) and not (st.features and st.even):
                continue
            _remap_sketch(sk, spans, label, f"step {n}, {feat.Label},")
            maps += [m for _, m in spans]
            if st.features and st.even:
                self._scale_depths(feat, st.s[0])
        self.doc.recompute()
        self._refind_scaled_edges(body, chain, edges, maps, label, bid)
        self._scale_check(base, st, label, bid)
        return self._scale_family(body)

    def _formula(self, obj, prop):
        return any(p.lstrip(".") == prop for p, _ in getattr(obj, "ExpressionEngine", ()))

    def _later_sketch(self, feat):
        """The drawing a later pull, cut or hole is made from, when Scale places it (not one drawn across an edge: that
        goes with the edge, as later_steps does)."""
        if feat.TypeId not in PULLS + (HOLE,) or getattr(feat, "SSStopped", False) or getattr(feat, "SSChamferToPoint", False):
            return None
        prof = getattr(feat, "Profile", None)
        sk = prof[0] if isinstance(prof, (tuple, list)) and prof else prof
        return sk if getattr(sk, "TypeId", "") == "Sketcher::SketchObject" else None

    def _scale_base(self, base, st, whole, label):
        """The board's own drawing and pull, every size times its factor about the anchor."""
        prof = getattr(base, "Profile", None)
        sk = prof[0] if isinstance(prof, (tuple, list)) and prof else prof
        if base.TypeId not in PULLS + ("PartDesign::Revolution",) or getattr(sk, "TypeId", "") != "Sketcher::SketchObject":
            kind = "a loft" if "Loft" in base.TypeId else "a sweep" if "Pipe" in base.TypeId else base.Label
            raise OpError(f"{label} can't be scaled yet: it is made as {kind}. Boards drawn as a rectangle, circle, "
                          "polygon or outline and pulled, and spheres, can", about=[])
        rot = sk.Placement.Rotation
        if base.TypeId == "PartDesign::Revolution":
            if not st.even:
                raise OpError(f"{label} can't be stretched across yet: it would become an egg or an oval. Scale it "
                              "evenly (a corner)", about=[])
            _remap_sketch(sk, [((0, len(sk.Geometry)), whole)], label, "its outline")
            return
        n = aligned(rot.multVec(V(0, 0, 1)))
        if n is None and not st.even:
            raise OpError(f"{label}'s drawing sits at an angle in it: it would be skewed. Scale it evenly", about=[])
        if any(g.TypeId in ("Part::GeomCircle", "Part::GeomArcOfCircle") and not sk.getConstruction(k)
               for k, g in enumerate(sk.Geometry)) \
                and not whole.round_in(rot.multVec(V(0, 0, 1))):
            raise OpError(f"{label} can't be stretched across yet: its round side would become an oval. Stretch it "
                          "along its length, or scale it evenly", about=[])
        if getattr(sk, "SSRole", "") == "polygon-profile" and not whole.round_in(rot.multVec(V(0, 0, 1))):
            raise OpError(f"{label} can't be stretched across: a polygon stretched wouldn't be regular any more. Scale "
                          "it evenly, or along its thickness", about=[])
        _remap_sketch(sk, [((0, len(sk.Geometry)), whole)], label, "its outline")
        if len(getattr(base, "SSFitCorners", ()) or ()) == 8:      # a fit let go of keeps where its ends are
            base.SSFitCorners = [whole(V(p)) for p in base.SSFitCorners]
        sn = st.k[n] if n is not None else st.k[0]
        if abs(sn - 1.0) > 1e-12:
            if str(getattr(base, "Type", "Length")) not in ("Length", "TwoLengths"):
                raise OpError(f"{label}'s thickness comes from another face: untie it first", about=[])
            for prop in ("Length",) + (("Length2",) if str(base.Type) == "TwoLengths" else ()):
                if self._formula(base, prop):
                    expr = next(e for p, e in base.ExpressionEngine if p.lstrip(".") == prop)
                    raise OpError(f"{label} can't be scaled: its thickness comes from a formula ({expr}). Change it "
                                  "there, or clear the formula first", about=[])
                setattr(base, prop, getattr(base, prop).Value * sn)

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
                held.append((a, b, e.valueAt((e.FirstParameter + e.LastParameter) * 0.5),
                             isinstance(e.Curve, Part.Line) and not e.Degenerated))
            out[feat.Name] = (prop, held)
        return out

    def _refind_scaled_edges(self, body, chain, held, maps, label, bid):
        """Each dress-up takes its edges again where they went: with the board, or with the step they belong to."""
        import later_steps
        maps = [m for i, m in enumerate(maps) if not any(m.same(o) for o in maps[:i])] + [IDENTITY]
        for feat in chain:
            if feat.Name not in held:
                continue
            prop, edges = held[feat.Name]
            base = getattr(feat, prop)[0]
            if base.Shape.isNull():
                self.doc.recompute()
            shape = base.Shape
            found, lost = [], 0
            for a, b, mid, line in edges:
                hit = None
                pairs = product(maps, maps) if line else ((m, m) for m in maps)
                for ma, mb in pairs:
                    mm = ma if ma.same(mb) else None
                    middle = mm(mid) if mm is not None else (ma(a) + mb(b)) * 0.5
                    hit = later_steps._edge_at(shape, ma(a), mb(b), middle, line)
                    if hit:
                        break
                if hit is None:
                    lost += 1
                elif hit not in found:
                    found.append(hit)
            if lost:
                raise later_steps.refusal(self, body, feat, lost=lost)
            setattr(feat, prop, (base, found))     # even under the same names: FreeCAD's own (topological) ones are stale
            self.doc.recompute()
            if not feat.isValid() or feat.Shape.isNull():
                raise later_steps.refusal(self, body, feat)

    def _scale_check(self, base, st, label, bid):
        """The board came out the size asked (P21's other half: FreeCAD's answer against the plan)."""
        lo, hi = _bounds(base.Shape)
        want_lo = [min(st.L(i, st.lo[i]), st.L(i, st.hi[i])) for i in range(3)]
        want_hi = [max(st.L(i, st.lo[i]), st.L(i, st.hi[i])) for i in range(3)]
        if any(abs(p - q) > 10 * TOL for p, q in zip(lo + hi, want_lo + want_hi)):
            raise OpError(f"{label} can't be made that size: FreeCAD's drawing wouldn't follow", about=[bid])

    def _scale_family(self, body):
        return [b for b, board in self.bodies().items() if self.definition(board) == body]
