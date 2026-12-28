"""What Scale does to the shape a board is made from (T611, H858), by the first of these that works (G02, G14):

- `numbers`: its drawing and its pull take the new sizes. Even scaling only multiplies lengths, so every kind of board
  takes it; a stretched outline does as well, and a stretched polygon becomes an ordinary outline. So does a loft between
  straight-sided drawings, where that makes the same shape (`loft_stretches`).
- `egg`, `oval`: a FreeCAD shape that has the sizes: a stretched ball is a PartDesign::AdditiveEllipsoid (three radii), a
  round pad stretched across is an ellipse pulled (two widths).
- `step`: FreeCAD's own Part::Scale for the rest (a loft with a round or a curve in it, a sweep, a turned shape or a rounded outline stretched one
  way), one step in the board's history whose three factors can be typed. The board's first step and its drawings move
  into a Body of their own ("Board 1 before scaling"), the Scale reads that, and the board's Body starts from the Scale
  (`BaseFeature`): a Scale of a step in its own Body loses its place and is "out of the allowed scope"
  (probes/H858-scale-step). Scaling again changes the factors.

A Part::Scale rewrites every face and edge as a B-spline unless its three factors are equal, so ask `common.is_flat` and
`is_line`, never the type of a Surface or a Curve.
Entry points: way_of (which way, also told to the window beforehand), scale_step, oval_sizes, ScaleBaseActions.scale_shape."""
import FreeCAD as App
import Part
import Sketcher

from feature_stack import board_shape_chain
from common import OpError, TOL, V, add_props, rotation_from
from naming import set_label, step_name

NUMBERS, EGG, OVAL, STEP = "numbers", "egg", "oval", "step"
PULLS = ("PartDesign::Pad", "PartDesign::Pocket")
ELLIPSOID = "PartDesign::AdditiveEllipsoid"
RADII = ("Radius2", "Radius3", "Radius1")           # the ellipsoid's along x, y and z
FACTORS = ("XScale", "YScale", "ZScale")
SPINS = ("PartDesign::Revolution", "PartDesign::Groove")
ACROSS = ("AcrossX", "AcrossY")                     # an oval drawing's two widths
ROUND = ("Part::GeomCircle", "Part::GeomArcOfCircle")
AXIS_TOL = 1e-6


def aligned(d):
    """The axis `d` lies along (0, 1, 2), or None."""
    return next((i for i in range(3) if abs(abs(d[i]) - 1.0) <= AXIS_TOL), None)


def alike(k):
    return max(k) - min(k) <= 1e-12


def sketch_of(feat, prop="Profile"):
    """The drawing a step is made from, or None when it is a face or there is none."""
    prof = getattr(feat, prop, None)
    sk = prof[0] if isinstance(prof, (tuple, list)) and prof else prof
    return sk if getattr(sk, "TypeId", "") == "Sketcher::SketchObject" else None


def scale_step(base):
    """The Part::Scale a board's shape comes out of, or None."""
    under = getattr(base, "BaseFeature", None) if getattr(base, "TypeId", "") == "PartDesign::FeatureBase" else None
    return under if getattr(under, "TypeId", "") == "Part::Scale" else None


def factors_of(step):
    return [step.UniformScale] * 3 if step.Uniform else [getattr(step, p) for p in FACTORS]


def oval_sizes(sk):
    """{name: constraint index} of an oval drawing's two widths, or None."""
    if getattr(sk, "TypeId", "") != "Sketcher::SketchObject":
        return None
    named = {c.Name: i for i, c in enumerate(sk.Constraints) if c.Name in ACROSS}
    return named if len(named) == 2 else None


def _is_rectangle(sk):
    """Whether a rectangle's drawing still is one: its outline can be edited into anything (edit_drawing.py)."""
    drawn = [g for i, g in enumerate(sk.Geometry) if not sk.getConstruction(i) and g.TypeId != "Part::GeomPoint"]
    return len(drawn) == 4 and all(g.TypeId == "Part::GeomLineSegment" and min(
        abs(g.EndPoint.x - g.StartPoint.x), abs(g.EndPoint.y - g.StartPoint.y)) <= TOL for g in drawn)


def is_ball(base):
    return (getattr(base, "TypeId", "") == "PartDesign::Revolution" and getattr(base, "SSRevolveKind", "") == "sphere"
            and abs(float(base.Angle) - 360.0) <= 1e-6)


def scaled_chain(dfn):
    """The board's shape steps as Scale takes them: the shape itself first, then what keeps its size on it. A board joined
    with others (Union, Subtract, Intersect used them up) is one shape up to there: they have no size of their own any
    more that could stay. So is one with a shape spun onto it or a cove spun out of it (revolve.py): they go round the
    same middle as the piece, so they grow with it. A Trim's cutter is a board still standing, so a trim is a later step like any other."""
    chain = board_shape_chain(dfn)
    return chain[max([i for i, f in enumerate(chain) if is_joined(f)], default=0):]


def first_later(dfn):
    """The number the step after the shape has in the board's history."""
    return len(board_shape_chain(dfn)) - len(scaled_chain(dfn)) + 2


def is_joined(feat):
    return feat.TypeId in SPINS and feat.BaseFeature is not None or feat.TypeId == "PartDesign::Boolean" and not any(getattr(o, "SSTrimBy", "") for o in feat.Group) \
        and not getattr(feat, "SSMitre", None)


def way_of(base, k):
    """How the first step `base` takes the factors `k` along its Body's axes."""
    kind, sk = base.TypeId, sketch_of(base)
    if kind == "PartDesign::FeatureBase":
        return STEP
    if is_joined(base):                               # several steps: bigger evenly, every one of their drawings is
        return NUMBERS if alike(k) and all(f.TypeId in SPINS + PULLS and sketch_of(f) is not None for f in built_on(base)) else STEP
    if kind == ELLIPSOID:
        return NUMBERS
    if kind in PULLS and sk is not None:
        if oval_sizes(sk):
            return OVAL
        n = aligned(sk.Placement.Rotation.multVec(V(0, 0, 1)))
        across = k if n is None else [f for i, f in enumerate(k) if i != n]
        if alike(k) or n is not None and alike(across):
            return NUMBERS
        if n is None:
            return STEP                             # a drawing at an angle in its own board
        drawn = [g.TypeId for i, g in enumerate(sk.Geometry) if not sk.getConstruction(i)]
        if drawn == ["Part::GeomCircle"]:
            return OVAL
        return STEP if any(t in ROUND for t in drawn) else NUMBERS
    if kind == "PartDesign::Revolution" and sk is not None:
        if alike(k):
            return NUMBERS
        if is_ball(base):
            return EGG
        spin = aligned(sk.Placement.Rotation.multVec(V(1, 0, 0)))
        if getattr(base, "SSRevolveKind", "") == "profile" and spin is not None \
                and alike([f for i, f in enumerate(k) if i != spin]) and not any(g.TypeId in ROUND for g in sk.Geometry):
            return NUMBERS                          # longer along its own axis: still turned
        return STEP
    if kind == "PartDesign::AdditiveLoft":
        return NUMBERS if all(loft_drawings(base)) and (alike(k) or loft_stretches(base, k)) else STEP
    return NUMBERS if alike(k) and kind == "PartDesign::AdditivePipe" and sk is not None else STEP


def built_on(feat):
    """`feat` and the steps under it, the first one first."""
    out = []
    while feat is not None:
        out.insert(0, feat)
        feat = getattr(feat, "BaseFeature", None)
    return out


def loft_drawings(loft):
    """A loft's drawings, first to last (its point included); None where a section is a face."""
    first = [sketch_of(loft)]
    return first + [s if getattr(s, "TypeId", "") == "Sketcher::SketchObject" else None
                    for s in (x[0] if isinstance(x, (tuple, list)) else x for x in loft.Sections)]


def loft_stretches(loft, k):
    """Whether the loft through its stretched drawings is the stretched loft (probes/H868-small-leftovers): straight-sided
    drawings that can each be stretched; not a smooth one through three or more, which bends otherwise once they are
    further apart; and the corners paired up as before, so as many on each (a point aside), or none moved across."""
    drawings = loft_drawings(loft)
    if len(drawings) > 2 and not loft.Ruled or not all(_drawing_stretches(sk, k) for sk in drawings):
        return False
    corners = {len([g for i, g in enumerate(sk.Geometry) if g.TypeId == "Part::GeomLineSegment" and not sk.getConstruction(i)])
               for sk in drawings} - {0}
    facing = {aligned(sk.Placement.Rotation.multVec(V(0, 0, 1))) for sk in drawings}
    return len(corners) == 1 or len(facing) == 1 and None not in facing and alike([f for i, f in enumerate(k) if i not in facing])


def _drawing_stretches(sk, k):
    """Whether a drawing of straight lines, stretched by `k`, keeps its plane's direction and, unless its lines are only
    joined end to end, its own two axes: a rectangle standing askew would lean."""
    stays = lambda d: alike([f for f, c in zip(k, sk.Placement.Rotation.multVec(d)) if abs(c) > AXIS_TOL])
    if sk.ExpressionEngine or not stays(V(0, 0, 1)) or any(
            g.TypeId not in ("Part::GeomLineSegment", "Part::GeomPoint") and not sk.getConstruction(i) for i, g in enumerate(sk.Geometry)):
        return False
    free = getattr(sk, "SSRole", "") == "polygon-profile" or all(c.Type == "Coincident" for c in sk.Constraints)
    return free or stays(V(1, 0, 0)) and stays(V(0, 1, 0))


def step_axes(base):
    """The stretches that take FreeCAD's Scale, for the tip to say so beforehand: "x", "xy", "xyz"... in the board's
    own frame."""
    sets = ("x", "y", "z", "xy", "xz", "yz", "xyz")
    return [s for s in sets if way_of(base, [2.0 if a in s else 1.0 for a in "xyz"]) == STEP]


def others_shown(base, live):
    """The boards in the model that a board made from another shape shows: its trims' cutters, the board it is a copy of."""
    if base.TypeId != "PartDesign::FeatureBase" or base.BaseFeature is None:
        return []
    ids = [getattr(o, p, "") for o in (base.BaseFeature, *base.BaseFeature.OutListRecursive)
           for p in ("SSStationBody", "SSTrimBy", *(("BodyId",) if getattr(o, "SSRole", "") == "body" else ()))]
    return [i for i in dict.fromkeys(ids) if i in live]


def _cut_by(model, obj, chain):
    """The boards that shape this one: `others_shown`, and those that trim it, in its own steps or on this copy alone."""
    from board_kinds import outside_dependents
    live, scope = model.bodies(), model.outside_scope(obj)
    trims = [f for f in chain if f.TypeId == "PartDesign::Boolean"]
    trims += [f for f in (outside_dependents(scope) if scope is not None else ()) if f.TypeId == "Part::Cut"]
    ids = [getattr(link, "SSTrimBy", "") for step in trims for used in step.OutList for link in (used, *used.OutList)]
    return sorted({*others_shown(chain[0], live), *(i for i in ids if i in live)})     # FreeCAD lists them in another order once reopened


def window_facts(model, obj):
    """What the window needs to draw a board while it is scaled, and to say beforehand that FreeCAD's Scale will do it;
    None for plain axis-aligned stock, whose corners say it all. World mm along the board's own `axes` (world
    directions): `box` the shape it is made from, `steps` the stretches that take the Scale (`step_axes`), `keeps` the
    drawings of its later steps, which keep their size: the part of the board each reaches (`lo`, `hi`), the axis it
    faces (`n`, -1 for none), where its plane is on that axis (`at`), and `touch` for one lying on a curved face. `foot`: where a ball or an egg
    touches what it stands on (world). For several boards at once (scale_together.py): `joint` on a pull ("tenon") or a cut ("housing"), which grows with the
    boards when another of them is in it, `round` on one that can't take an uneven stretch; `origin`, the point (world) the
    board grows about when only its copies are scaled; `cut_by`, the boards that shape it, which are scaled themselves."""
    from scale import _adds, _bounds, _clusters, _local_box, _touches
    from feature_stack import HOLE
    from sitting import ball_size, foot_below
    dfn, frame = model.board(obj).definition_frame()
    if getattr(dfn, "TypeId", "") != "PartDesign::Body":
        return None
    chain = scaled_chain(dfn)
    if not chain or chain[0].Shape.isNull():
        return None
    base, sk = chain[0], sketch_of(chain[0])
    rectangular = base.TypeId in PULLS and getattr(sk, "SSRole", "") == "rect-profile" and _is_rectangle(sk) \
            and aligned(sk.Placement.Rotation.multVec(V(1, 0, 0))) is not None and aligned(sk.Placement.Rotation.multVec(V(0, 0, 1))) is not None
    turned = [frame.dir(V(*(float(i == j) for j in range(3)))) for i in range(3)]
    cut_by = _cut_by(model, obj, chain)
    if rectangular and len(chain) == 1 and not cut_by and all(aligned(a) is not None for a in turned):
        return None
    zero = frame.pt(V())
    to = lambda p: [round(p[i] - zero[i], 6) + 0.0 for i in range(3)]
    keeps = []
    for feat in chain[1:]:
        drawn = sketch_of(feat)
        if feat.TypeId not in PULLS + (HOLE,) or drawn is None or feat.Shape.isNull():
            continue
        n = aligned(drawn.Placement.Rotation.multVec(V(0, 0, 1)))
        reach = _bounds(feat.AddSubShape) if not feat.AddSubShape.isNull() else None
        for first, last in _clusters(drawn):
            lo, hi = _local_box(drawn, first, last)
            at = lo[n] if n is not None else 0.0
            if reach is not None and feat.TypeId == HOLE:
                lo, hi = ([min(a, b) for a, b in zip(lo, reach[0])], [max(a, b) for a, b in zip(hi, reach[1])])
            elif reach is not None and n is not None:
                lo[n], hi[n] = reach[0][n], reach[1][n]
            keep = dict(lo=to(lo), hi=to(hi), n=-1 if n is None else n, at=round(at - (zero[n] if n is not None else 0.0), 6))
            if feat.TypeId in PULLS:
                keep["joint"] = "tenon" if _adds(feat) else "housing"
                if not _drawing_stretches(drawn, (1.0, 2.0, 3.0)):
                    keep["round"] = True
            if _touches(drawn):
                keep["touch"] = to(drawn.AttachmentSupport[1][0].Placement.Base)
            keeps.append(keep)
    lo, hi = _bounds(base.Shape)
    return dict(axes=[[round(turned[j][i], 9) + 0.0 for j in range(3)] for i in range(3)], box=[to(lo), to(hi)],
                steps=[] if rectangular or scale_step(base) else step_axes(base), keeps=keeps,
                origin=[round(v, 6) + 0.0 for v in frame.back().pt(V())],
                **({"rectangular": True} if rectangular else {}),
                **({"cut_by": cut_by} if cut_by else {}),
                **({"foot": [round(v, 6) + 0.0 for v in frame.back().pt(V(0, 0, -foot_below(obj)))]} if ball_size(obj) else {}))


def sized_axis(obj, path):
    """The axis a typed value sizes when `path` is one of an egg's radii, an oval's widths (in its drawing) or a Scale
    step's factors, else None."""
    kind = getattr(obj, "TypeId", "")
    if kind == "Part::Scale" and path in FACTORS:
        return FACTORS.index(path)
    if kind == ELLIPSOID and path in RADII:
        return RADII.index(path)
    if path.split(".")[-1] in ACROSS and oval_sizes(obj):
        side = V(1, 0, 0) if path.endswith("X") else V(0, 1, 0)
        return aligned(obj.Placement.Rotation.multVec(side))
    return None


class ScaleBaseActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def scale_shape(self, body, base, k, c, label):
        """Send the shape `base` makes through x -> k x + c on each of its Body's axes. Returns the step that makes it
        now: `base`, or the one that took its place."""
        from scale import PointMap
        whole = PointMap(list(zip(k, c)))
        way = way_of(base, k)
        if way == EGG:
            return self._ball_to_egg(body, base, k, whole, label)
        if way == OVAL:
            self._oval(sketch_of(base), k, whole, label)
            self._scale_pull(base, k, whole, label)
            return base
        if way == STEP:
            return self._scale_by_step(body, base, k, c, label)
        if is_joined(base):
            for i, feat in enumerate(built_on(base), 1):
                self._remap(sketch_of(feat), whole, label, f"step {i}, {step_name(feat)},")
                if feat.TypeId in PULLS and str(feat.Type) != "ThroughAll":
                    self._scale_pull(feat, k, whole, label)
        elif base.TypeId == ELLIPSOID:
            self._size_egg(base, [getattr(base, p).Value * f for p, f in zip(RADII, k)], whole(base.Placement.Base), label)
        elif base.TypeId in PULLS:
            self._stretch_drawing_of(sketch_of(base), whole, label, "its outline")
            self._scale_pull(base, k, whole, label)
        elif base.TypeId == "PartDesign::AdditiveLoft":
            for i, sk in enumerate(dict.fromkeys(loft_drawings(base)), 1):
                self._stretch_drawing_of(sk, whole, label, f"its section {i}")
        elif base.TypeId == "PartDesign::AdditivePipe":
            self._remap(sketch_of(base), whole, label, "its outline")
            self._own_path(body, base, lambda sk: self._remap(sk, whole, label, "its path"))
        else:
            self._remap(sketch_of(base), whole, label, "its outline")
        return base

    def _stretch_drawing_of(self, sk, whole, label, what):
        if getattr(sk, "SSRole", "") == "polygon-profile" and not whole.round_in(sk.Placement.Rotation.multVec(V(0, 0, 1))):
            self._polygon_to_outline(sk, label)
        self._remap(sk, whole, label, what)

    @staticmethod
    def _remap(sk, whole, label, what):
        from scale import _remap_sketch
        _remap_sketch(sk, [((0, len(sk.Geometry)), whole)], label, what)

    def _scale_pull(self, base, k, whole, label):
        if len(getattr(base, "SSFitCorners", ()) or ()) == 8:      # a fit let go of keeps where its ends are
            base.SSFitCorners = [whole(V(p)) for p in base.SSFitCorners]
        n = aligned(sketch_of(base).Placement.Rotation.multVec(V(0, 0, 1)))
        f = k[n] if n is not None else k[0]
        if abs(f - 1.0) <= 1e-12:
            return
        kind = str(getattr(base, "Type", "Length"))
        if kind not in ("Length", "TwoLengths"):
            raise OpError(f"{label}'s thickness comes from another face: untie it first", about=[])
        for prop in ("Length",) + (("Length2",) if kind == "TwoLengths" else ()):
            expr = next((e for p, e in base.ExpressionEngine if p.lstrip(".") == prop), None)
            if expr is not None:
                raise OpError(f"{label} can't be scaled: its thickness comes from a formula ({expr}). Change it there, "
                              "or clear the formula first", about=[])
            setattr(base, prop, getattr(base, prop).Value * f)

    # ---------- shapes that become another kind ----------
    def _polygon_to_outline(self, sk, label):
        """A polygon that stops being regular: its sides stay as lines joined end to end, without its circle."""
        if sk.ExpressionEngine:
            raise OpError(f"{label} can't be stretched across: its polygon's size comes from a formula. Clear it first", about=[])
        sides = [g for i, g in enumerate(sk.Geometry) if not sk.getConstruction(i)]
        ends = [(i, pos, p) for i, g in enumerate(sides) if hasattr(g, "StartPoint") for pos, p in ((1, g.StartPoint), (2, g.EndPoint))]
        self._redraw(sk, sides, [Sketcher.Constraint("Coincident", i, a, j, b) for n, (i, a, p) in enumerate(ends)     # (an edited
                                 for j, b, q in ends[n + 1:] if i != j and (p - q).Length <= TOL])       # outline's come in any order)
        sk.SSRole = ""

    @staticmethod
    def _redraw(sk, geos, constraints):
        sk.deleteAllGeometry()
        for g in geos:
            sk.addGeometry(g, False)
        for c in constraints:
            sk.addConstraint(c)

    def _oval(self, sk, k, whole, label):
        """A circle, or an oval already, at its new two widths; a circle again when they are equal."""
        if sk.ExpressionEngine:
            raise OpError(f"{label} can't be stretched across: its width comes from a formula. Clear it first", about=[])
        rot, named = sk.Placement.Rotation, oval_sizes(sk)
        n = rot.multVec(V(0, 0, 1))
        if named:
            x, sizes = rot.multVec(V(1, 0, 0)), [sk.Constraints[named[a]].Value for a in ACROSS]
            centre = sk.Placement.Base
        else:
            i = next(i for i in range(3) if i != aligned(n))
            x, sizes = V(*(float(i == j) for j in range(3))), [2 * sk.Geometry[0].Radius] * 2
            centre = sk.Placement.multVec(sk.Geometry[0].Center)
        y = n.cross(x)
        sizes = [size * k[aligned(d)] for size, d in zip(sizes, (x, y))]
        sk.Placement = App.Placement(whole(centre), rotation_from(x, y, n))
        if abs(sizes[0] - sizes[1]) <= TOL:
            self._redraw(sk, [Part.Circle(V(), V(0, 0, 1), sizes[0] / 2)],
                         [Sketcher.Constraint("Coincident", 0, 3, -1, 1), Sketcher.Constraint("Radius", 0, sizes[0] / 2)])
            return
        wide = sizes[0] > sizes[1]
        rx, ry = V(sizes[0] / 2, 0, 0), V(0, sizes[1] / 2, 0)
        self._redraw(sk, [Part.Ellipse(rx, ry, V()) if wide else Part.Ellipse(ry, rx * -1, V())], [])
        sk.exposeInternalGeometry(0)                # its long and short axes, as lines 1 and 2
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))
        sk.addConstraint(Sketcher.Constraint("Horizontal" if wide else "Vertical", 1))
        for name, size, line in zip(ACROSS, sizes, (1, 2) if wide else (2, 1)):
            sk.renameConstraint(sk.addConstraint(Sketcher.Constraint("Distance", line, size)), name)

    def _ball_to_egg(self, body, ball, k, whole, label):
        sk = sketch_of(ball)
        if sk.ExpressionEngine or ball.ExpressionEngine:
            raise OpError(f"{label} can't be stretched: its diameter comes from a formula. Clear it first", about=[])
        arc = sk.Geometry[0]
        egg = body.newObject(ELLIPSOID, "Egg")
        set_label(egg, "Egg")
        add_props(egg, SSOp=getattr(ball, "SSOp", ""), SSOnSurface=arc.Center.y > TOL)       # its lowest point stays put
        self._size_egg(egg, [arc.Radius * f for f in k], whole(sk.Placement.multVec(arc.Center)), label)
        self._take_place(body, ball, egg, label)
        for obj in (ball, sk):
            body.removeObject(obj)
            self.doc.removeObject(obj.Name)
        return egg

    def _size_egg(self, egg, radii, centre, label):
        for prop, r in zip(RADII, radii):
            if any(p.lstrip(".") == prop for p, _ in egg.ExpressionEngine):
                raise OpError(f"{label} can't be scaled: its size comes from a formula. Clear it first", about=[])
            if getattr(egg, prop).Value != r:
                setattr(egg, prop, r)
        egg.Placement = App.Placement(centre, App.Rotation())
        if getattr(egg, "SSOnSurface", False):           # typed in FreeCAD, a new height grows it up from where it sits
            egg.setExpression(".Placement.Base.z", f"Radius1 + {centre.z - radii[2]!r} mm")

    # ---------- FreeCAD's Scale ----------
    def _scale_by_step(self, body, base, k, c, label):
        step = scale_step(base)
        if step is not None:
            if step.ExpressionEngine:
                raise OpError(f"{label} can't be scaled: its Scale step's factors come from a formula. Clear it first", about=[])
            self._set_factors(step, [f * g for f, g in zip(factors_of(step), k)])
            at = base.Placement.Base
            base.Placement = App.Placement(V(*(k[i] * at[i] + c[i] for i in range(3))), App.Rotation())
            return base
        under = getattr(base, "BaseFeature", None) if base.TypeId == "PartDesign::FeatureBase" else None
        step = self.doc.addObject("Part::Scale", "Scale")
        set_label(step, "Scale")
        self._set_factors(step, k)
        if under is not None:                       # a board made from others (Union): the Scale goes between
            step.Base = under
            body.BaseFeature = step
            made = base
        else:
            inner = self.doc.addObject("PartDesign::Body", "BeforeScale")
            set_label(inner, f"{label} before scaling")
            inner.AllowCompound = False
            own = self._drawings_of(body, base)
            tip = body.Tip
            made = next((o for o in own if o.TypeId == "PartDesign::FeatureBase"), None)
            if made is not None:                    # a Body has one of these: the inner one gets its own in its place
                own.remove(made)
                inner.BaseFeature = made.BaseFeature
                first = inner.Group[0]
                set_label(first, made.Label)
                first.Placement = made.Placement
                add_props(first, SSOp=getattr(made, "SSOp", ""), SSOps=getattr(made, "SSOps", ""))
                self._take_place(body, made, first, label, skip=[inner])
            before = set(body.Group)
            step.Base = inner
            body.BaseFeature = step
            made = made or next(o for o in body.Group if o not in before)
            set_label(made, "Scale")
            for prop, value in dict(SSOp=getattr(base, "SSOp", ""), SSOps=getattr(base, "SSOps", "") or getattr(base, "SSOp", "")).items():
                if hasattr(made, prop):
                    setattr(made, prop, value)
                else:
                    add_props(made, **{prop: value})
            self._take_place(body, base, made, label, skip=[*own, inner])
            for obj in (*own, base):
                body.removeObject(obj)
                inner.addObject(obj)
            inner.Tip = base
            body.Tip = made if tip == base else tip
            inner.Visibility = False
        step.Visibility = False
        made.Placement = App.Placement(V(*c), App.Rotation())
        return made

    @staticmethod
    def _set_factors(step, k):
        step.Uniform = alike(k)                     # equal factors keep a flat face flat and a round one round
        step.UniformScale = k[0]
        for prop, f in zip(FACTORS, k):
            setattr(step, prop, f)

    def _drawings_of(self, body, base):
        """What in the Body only `base` is made from: its drawings, and a sweep's path."""
        if base.TypeId == "PartDesign::AdditivePipe":
            self._own_path(body, base)
        found, queue = [], [base]
        while queue:
            for obj in queue.pop().OutList:
                if obj in body.Group and obj not in found and obj != base:
                    found.append(obj)
                    queue.append(obj)
        return found[::-1]

    def _own_path(self, body, pipe, change=lambda sk: None):
        """The drawings a sweep runs along, in its own Body. They start as loose drawings on the ground (loft.py), which
        others may use and which don't turn with the board: a scaled sweep takes copies, and those stay as they were.
        `change` is done to each before the sweep reads them."""
        binder = pipe.Spine[0]
        parts = [obj for obj, _ in binder.Support]
        if all(obj in body.Group for obj in parts):
            for sk in parts:
                change(sk)
            return
        # Older sweeps used a relative binder. New ones remember the frame at creation.
        here = body.getGlobalPlacement().inverse() if binder.Relative else binder.Placement
        copies = []
        for i, obj in enumerate(parts, 1):
            if obj.TypeId != "Sketcher::SketchObject":
                raise OpError("its path isn't a drawing Scale can change", about=[])
            sk = body.newObject("Sketcher::SketchObject", "SweepPath")
            set_label(sk, f"Path {i}")
            sk.Geometry = obj.Geometry
            sk.Constraints = obj.Constraints
            for j in range(len(obj.Geometry)):
                if obj.getConstruction(j) != sk.getConstruction(j):
                    sk.setConstruction(j, obj.getConstruction(j))
            sk.Placement = here.multiply(obj.getGlobalPlacement())
            sk.Visibility = False
            change(sk)
            copies.append(sk)
        names, subs = list(pipe.Spine[1]), [s for _, s in binder.Support]
        own = body.newObject("PartDesign::SubShapeBinder", "SweepSpine")       # a new one: undo loses a changed Support
        own.Support = list(zip(copies, subs))
        own.Visibility = False
        self.doc.recompute()
        pipe.Spine = (own, names)
        body.removeObject(binder)
        self.doc.removeObject(binder.Name)

    def _take_place(self, body, old, new, label, skip=()):
        """Every step made from `old` is made from `new` instead, under the same edge and face names (Scale finds them
        again afterwards)."""
        swap = lambda v: new if v == old else v
        for user in dict.fromkeys(old.InList):
            if user == body or user in skip or user == new:
                continue
            for prop in user.PropertiesList:
                kind = user.getTypeIdOfProperty(prop)
                if not kind.startswith(("App::PropertyLink", "App::PropertyXLink")) or prop.startswith("_"):
                    continue
                was = getattr(user, prop)
                if isinstance(was, list):
                    now = [(swap(v[0]), *v[1:]) if isinstance(v, tuple) else swap(v) for v in was]
                elif isinstance(was, tuple):
                    now = (swap(was[0]), *was[1:])
                else:
                    now = swap(was)
                if now != was:
                    setattr(user, prop, now)
        if body.Tip == old:
            body.Tip = new
        left = [u for u in dict.fromkeys(old.InList) if u != body and u not in skip and u != new]
        if left:
            raise OpError(f"{label} can't be stretched like that: {step_name(left[0])} takes a size from it by a formula. "
                          "Clear that first", about=[])
