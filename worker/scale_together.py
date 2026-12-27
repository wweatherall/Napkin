"""Scaling several boards at once (T610, H856): rows, mirrored pairs, linked copies, trims and fits keep fitting together.

One rule does it. Everything the boards are made from grows in its own frame, about that frame's own origin, and every
place in the file (a board's, a copy's, a row's, a cutter's, a mirror's plane) goes where the scale sends it. A shape two
copies share then takes one new size wherever they stand, a row's spacing is one more place, and a trim cuts where its
cutter is, so nothing is worked out per kind of joint.

- `Everything` reads that, from the boards down: which Bodies take new numbers and which places go where. It refuses what
  can't grow so (G10): a skew, copies turned different ways, half a row, a cut or a mirror image of a board left out.
- `scale_together` writes it: the numbers (scale.py's `_scale_first_step`), the places, then each board's later steps.
- A joint is a cut or a pull with another board of the selection in it or round it (a tenon, its mortise, a housing). It
  grows with the boards, so both halves still meet; any other later step keeps its size (scale.py).

Also here, for one board as well: the drawings not yet pulled that lie on it, and what was done to one copy alone."""
import json

import FreeCAD as App
from board_kinds import is_row, linear_row_of, outside_dependents, parent_placement, row_answers, row_host
from common import OpError, TOL, V, board_label, unit
from feature_stack import walk
from naming import step_name
from scale_base import AXIS_TOL, PULLS, aligned, others_shown, scaled_chain
from sitting import tie_text

READERS = {"Part::Cut": ("Base", "Tool"), "Part::Fuse": ("Base", "Tool"), "Part::Common": ("Base", "Tool"),
           "Part::MultiFuse": ("Shapes",), "Part::MultiCommon": ("Shapes",), "Part::Compound": ("Links",),
           "Part::Compound2": ("Links",)}
SKEW = 1e-9


class Grow:
    """A stretch of a space about a point: the images of its x, y and z, the point that stays put, and the factors it was
    asked with (so a factor comes back exactly)."""

    def __init__(self, columns, about, asked):
        self.columns, self.about, self.asked = columns, V(about), asked

    @classmethod
    def of(cls, anchor, axes, factors):
        columns = [sum((a * (f * a[i]) for f, a in zip(factors, axes)), V()) for i in range(3)]
        return cls(columns, anchor, tuple(factors))

    def dir(self, d):
        return sum((c * d[i] for i, c in enumerate(self.columns)), V())

    def pt(self, p):
        return self.about + self.dir(V(p) - self.about)

    def inside(self, rotation):
        """The same stretch as something turned by `rotation` sees it, about its own origin."""
        back = rotation.inverted()
        axes = [rotation.multVec(V(*(float(i == j) for j in range(3)))) for i in range(3)]
        return Grow([back.multVec(self.dir(a)) for a in axes], V(), self.asked)

    def factors(self):
        """The factor along each axis, or None where it would skew."""
        if any(abs(self.columns[i][j]) > max(AXIS_TOL * (max(self.asked) - min(self.asked)), SKEW)
               for i in range(3) for j in range(3) if i != j):
            return None
        return [min(self.asked, key=lambda f: abs(f - self.columns[i][i])) for i in range(3)]

    def keeps_way(self, d):
        """Whether a direction stays the same one."""
        d = unit(d)
        there = self.dir(d)
        return (there - d * there.dot(d)).Length <= AXIS_TOL

    def same(self, other):
        return (self.about - other.about).Length <= TOL and all(
            (a - b).Length <= AXIS_TOL for a, b in zip(self.columns, other.columns))


class Everything:
    """What the boards of a selection are made from: `bodies` {name: (Body, factors, board, whether it only shows other
    scaled boards' shape)}, `places` [(object, property, where it goes)] and `rows` [(row, how the space it is in grows)]."""

    def __init__(self, model, boards, world):
        self.model, self.boards, self.world = model, boards, world
        self.live = model.bodies()
        self.bodies, self.places, self.rows, self.read_at = {}, {}, {}, {}
        for bid, obj in boards.items():
            self.board(bid, obj)

    def board(self, bid, obj):
        ref = self.model.board(obj)
        if ref.definition_frame()[0] is None or ref.definition_frame()[0].TypeId != "PartDesign::Body":
            raise OpError(f"{board_label(bid)} can't be scaled yet: only boards made in Napkin can", about=[bid])
        top = row_host(obj.arr) if ref.is_station else obj
        while (group := top.getParentGeoFeatureGroup()) is not None:
            top = group
        self.read(top, self.world, bid)
        scope = self.model.outside_scope(obj)           # a trim across a whole row, or on one copy, is a step on top
        for step in outside_dependents(scope) if scope is not None else ():
            if step.TypeId in READERS or step.TypeId == "Part::Mirroring":
                self.read(step, self.world, bid)

    # ---------- reading ----------
    def left_out(self, obj, who):
        """Refuse a board this one is made with that isn't in the selection: it would stay where it is."""
        for prop in ("BodyId",) if getattr(obj, "SSRole", "") == "body" else ("SSStationBody", "SSTrimBy", "SSMirrorOf"):
            other = getattr(obj, prop, "")
            if other and other in self.live and other not in self.boards:
                hidden = " (it's hidden: show it first)" if getattr(self.live[other], "SSHidden", False) else ""
                raise OpError(f"{board_label(who)} is cut by, or a mirror image of, {board_label(other)}: scale "
                              f"{board_label(other)} with it{hidden}", about=[who, other])

    def goes(self, obj, path, want, who):
        was = self.places.get((obj.Name, path))
        if was is not None and (was[2] - want).Length > TOL:
            raise OpError(f"{board_label(who)} is made from something that would have to be in two places: make it unique "
                          "(U) first", about=[who])
        self.places[obj.Name, path] = (obj, path, want)

    def read(self, obj, grow, who):
        """`obj` is used where it stands, in a space that grows so."""
        self.left_out(obj, who)
        if obj.TypeId in READERS or obj.TypeId == "Part::Mirroring" or obj.TypeId.startswith("Part::FeaturePython") \
                and not is_row(obj):
            if not obj.Placement.isIdentity(1e-9):
                raise self.unread(obj, who)
            self.inside(obj, grow, who)
            return
        self.goes(obj, "Placement.Base", grow.pt(obj.Placement.Base), who)
        self.inside(obj, grow.inside(obj.Placement.Rotation), who)

    def unread(self, obj, who):
        return OpError(f"{board_label(who)} can't be scaled with others yet: {step_name(obj)} was made on it alone. Scale it on "
                       "its own", about=[who])

    def inside(self, obj, grow, who):
        """What `obj` is made from, in its own space."""
        if (was := self.read_at.get(obj.Name)) is not None:
            if was.same(grow):
                return
            raise OpError(f"{board_label(who)} has linked copies turned another way: this stretch would need two different "
                          "shapes. Make it unique (U) first, or scale evenly", about=[who])
        self.read_at[obj.Name] = grow
        kind = obj.TypeId
        if kind == "PartDesign::Body":
            self.body(obj, grow, who)
        elif kind == "Part::Mirroring":
            if not grow.keeps_way(obj.Normal):
                from scale import skewed
                raise skewed(who)
            self.goes(obj, "Base", grow.pt(obj.Base), who)
            self.read(obj.Source, grow, who)
        elif kind in READERS:
            for prop in READERS[kind]:
                value = getattr(obj, prop)
                for used in value if isinstance(value, (list, tuple)) else [value]:
                    self.read(used, grow, who)
        elif kind == "App::Link":
            self.link(obj, grow, who)
        elif is_row(obj):
            self.row(obj, grow, who)
        elif kind == "App::Part":
            for part in obj.Group:
                if part.TypeId in ("PartDesign::Body", "App::Link", "App::Part", *READERS, "Part::Mirroring") or is_row(part):
                    self.read(part, grow, who)
        elif hasattr(obj, "Stencil") and hasattr(obj, "Base"):          # one piece picked out of a cut (CompoundFilter)
            self.read(obj.Base, grow, who)
            self.read(obj.Stencil, grow, who)
        elif kind == "Part::Feature":
            self.places[obj.Name, "Shape"] = (obj, "Shape", grow)         # a cutter kept as a plain shape
        elif obj.isDerivedFrom("PartDesign::Feature") and obj.getParentGeoFeatureGroup() is not None:
            self.inside(obj.getParentGeoFeatureGroup(), grow, who)
        else:
            raise self.unread(obj, who)

    def link(self, link, grow, who):
        used = link.LinkedObject
        if link.LinkTransform:
            return self.read(used, grow, who)
        self.left_out(used, who)
        self.inside(used, grow, who)

    def body(self, body, grow, who):
        factors = grow.factors()
        if factors is None:
            from scale import skewed
            raise skewed(who)
        chain = scaled_chain(body)
        if not chain or chain[0].Shape.isNull():
            raise OpError(f"{board_label(who)} has no shape to scale", about=[who])
        base = chain[0]
        derived = bool(others_shown(base, self.live))       # its own change comes through from what it shows
        self.bodies[body.Name] = (body, factors, who, derived)
        if derived:
            self.goes(base, "Placement.Base", grow.pt(base.Placement.Base), who)
            self.under(base.BaseFeature, grow, who)
        row = linear_row_of(body)
        for step in chain[1:]:
            if step.TypeId == "PartDesign::Boolean":            # a trim: its cutters are boards still standing
                for tool in step.Group:
                    self.read(tool, grow, who)
        if row is not None:
            for step in walk(body.Tip):
                if step == row:
                    break
                if step.TypeId != "PartDesign::Boolean":
                    raise self.unread(step, who)
                for tool in step.Group:
                    self.read(tool, grow, who)
            self.row(row, grow, who)

    def under(self, step, grow, who):
        """What a board made from others starts from, under FreeCAD's Scale when it has been stretched before."""
        while step.TypeId == "Part::Scale":
            step = step.Base
        self.read(step, grow, who)

    def row(self, row, grow, who):
        """A row's spacing and what it repeats. Its copies turned about a middle must each take the same stretch."""
        model = self.model
        out = [m.BodyId for m in model.row_members(row) if m.BodyId in self.live and m.BodyId not in self.boards]
        if out:
            raise OpError(f"{board_label(who)} is in a row with {board_label(out[0])}: select the whole row, or scale one copy "
                          "on its own and the row follows", about=[who, *out])
        self.rows[row.Name] = (row, grow)
        linked = row_answers(row).is_link_array
        own = getattr(row.Base, "Placement", App.Placement()).Rotation if linked else App.Rotation()
        for index, entry in model.draft_active_slots(row):
            turn = model.draft_slot_local_placement(row, index, entry).Rotation.multiply(own.inverted())
            here = grow.inside(turn)
            if linked:
                self.read(row.Base, here, who)
            elif not here.same(Grow(grow.columns, V(), grow.asked)):
                raise OpError(f"{board_label(who)}'s row turns: this stretch would need a different shape for each copy. "
                              "Scale it evenly, or along the axis it turns about", about=[who])


class OnBoard:
    """A map of a board's own space, as something drawn in the world on that board sees it."""

    def __init__(self, inside, was, now):
        self.inside, self.was, self.now = inside, was, now.back()

    def __call__(self, p):
        return self.now.pt(self.inside(self.was.pt(p)))

    def round_in(self, normal):
        return self.inside.round_in(self.was.dir(normal))


class ScaleTogetherActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def scale_together(self, boards, world, anchor, axes, factors, features):
        """Several boards by one stretch. Returns ({Body name: (its Stretch, a board of it)}, the BodyIds changed)."""
        from scale import Before
        grow = Grow.of(anchor, axes, factors)
        plan = Everything(self, boards, grow)
        joints = self._joints(boards)
        scaled = {name: (self._stretch_of(body, bid, s, V(), features, joints), bid)
                  for name, (body, s, bid, _) in plan.bodies.items()}
        self._check_ties(boards, scaled, world)
        was = {name: Before(self, body, scaled[name][0], bid, derived, joints)
               for name, (body, _, bid, derived) in plan.bodies.items()}
        stood = {bid: self.board(obj).definition_frame()[1].back().pt(V()) for bid, obj in boards.items()}
        drawn, poses = self._drawings_on(scaled), self._poses_with(boards, grow)

        def each(do, names):
            for name in names:
                try:
                    yield do(self.doc.getObject(name), was[name])
                except OpError as e:
                    if e.about:
                        raise
                    raise OpError(str(e), about=[was[name].bid]) from None
        riders = self._take_off_riders(plan, grow)
        list(each(self._scale_first_step, was))
        for row, space in plan.rows.values():
            self._scale_row(row, space)
        self._put_places([*poses, *plan.places.values()])
        # a board cut by others after those others: their later steps are part of its shape
        order = sorted(was, key=lambda n: sum(o.Name in was for o in self.doc.getObject(n).OutListRecursive))
        changed = [bid for some in each(self._scale_later_steps, order) for bid in some]
        self._put_riders_back(riders)
        for bid, obj in boards.items():
            now = self.board(self.body(bid)).definition_frame()[1].back().pt(V())
            if not tie_text(obj) and (now - grow.pt(stood[bid])).Length > 10 * TOL:
                raise OpError(f"{board_label(bid)} can't be scaled with the rest: where it stands comes from a formula. Clear "
                              "it first", about=[bid])
        self._scale_drawings_on(drawn, scaled)
        self._ties_stand(boards)
        if self._held_steps is not None:            # a tie or a fit may still move an end: what stands on it goes along
            import later_steps
            for name in was:
                self._held_steps[name] = later_steps.read(self, self.doc.getObject(name))
        return scaled, list(dict.fromkeys(changed))

    # ---------- joints ----------
    def _joints(self, boards):
        """The names of the later pulls and cuts another board of the selection is in, or round."""
        shapes = {bid: self.world_shape(obj) for bid, obj in boards.items()}
        found, frames = set(), {bid: self.board(obj).definition_frame() for bid, obj in boards.items()}
        for bid, (dfn, frame) in frames.items():
            back = frame.back()
            for feat in scaled_chain(dfn)[1:]:
                if feat.Name in found or feat.TypeId not in PULLS or feat.AddSubShape.isNull():
                    continue
                if getattr(feat, "SSTiedBoard", "") in boards:
                    found.add(feat.Name)
                    continue
                piece = back.shape(feat.AddSubShape)
                box = piece.BoundBox
                if any(other != bid and _overlap(box, shape.BoundBox) and piece.distToShape(shape)[0] <= TOL
                       for other, shape in shapes.items()):
                    found.add(feat.Name)
        return found

    # ---------- places ----------
    def _poses_with(self, boards, grow):
        """The place of each group that is in the selection whole."""
        out = []
        for group in self.assemblies().values():
            pose = getattr(group, "SSPose", None)
            if pose is None or pose.ExpressionEngine:
                continue
            if all(o.BodyId in boards for o in self.assembly_leaf_members(group)):
                out.append((pose, "Placement.Base", grow.pt(pose.Placement.Base)))
        return out

    def _put_places(self, places):
        """Everything where it goes: plain places at once, then those a formula or an attachment works out, by changing the
        part of it that is a plain number."""
        driven = []
        for obj, path, want in places:
            if path == "Shape":
                obj.Shape = _grown(obj.Shape, want)
            elif any(p.lstrip(".").startswith(path.split(".")[0]) for p, _ in getattr(obj, "ExpressionEngine", ())):
                driven.append((obj, path, want))
            elif (self.motion_value(obj, path) - want).Length > 1e-12:
                self.set_motion(obj, path, want)
        # One at a time, each after what it follows: a whole recompute leaves out all that stands on a board whose later
        # steps aren't back yet, a mirror's plane and the cutters on the board too.
        depth = lambda o: len(o.OutListRecursive)
        followed = {o.Name: o for obj, _, _ in driven for o in obj.OutListRecursive if self._place_follows(o)}
        wants = {}
        for obj, path, want in driven:
            wants.setdefault(obj.Name, []).append((path, want))
            followed[obj.Name] = obj
        for obj in sorted(followed.values(), key=depth):
            obj.recompute()
            for path, want in wants.get(obj.Name, ()):
                if (self.motion_value(obj, path) - want).Length > 1e-7:
                    self._shift_driven(obj, path, want)
                    obj.recompute()
        self.doc.recompute()

    @staticmethod
    def _place_follows(obj):
        """Whether a formula works out where something is, or a row's spacing."""
        return not obj.isDerivedFrom("PartDesign::Feature") and any(
            p.lstrip(".").split(".")[0] in ("Placement", "Base", "X", "Y", "Z", "IntervalX", "SSStep")
            for p, _ in getattr(obj, "ExpressionEngine", ()))

    def _take_off_riders(self, plan, grow):
        """A piece drawn on a board's face is attached to it, and FreeCAD loses the face while the board changes: off until
        everything stands. [(piece, what its face is on, a point of the face then, the way it faces)]"""
        out = []
        for obj, path, _ in plan.places.values():
            support = getattr(obj, "AttachmentSupport", None) if obj.TypeId == "PartDesign::Body" else None  # a link shows its board's
            if not support or str(getattr(obj, "MapMode", "")) != "FlatFace":
                continue
            seat = parent_placement(obj).multiply(obj.Placement).multiply(obj.AttachmentOffset.inverse())
            out.append((obj, support[0][0], grow.pt(seat.Base), seat.Rotation.multVec(V(0, 0, 1))))
            obj.MapMode = "Deactivated"
        for body, *_ in plan.bodies.values():       # a shared shape only its linked copies show: where it is attached means nothing
            if str(getattr(body, "MapMode", "")) == "FlatFace" and (body.Name, "Placement.Base") not in plan.places:
                body.MapMode, body.AttachmentSupport = "Deactivated", []
        return out

    def _put_riders_back(self, riders):
        """Each on its face again, found by where it is (G08), standing where it stands now."""
        from later_steps import face_on_plane
        from links import Follower
        for piece, on, point, up in riders:
            shape, stands = self.world_shape(piece), App.Placement(piece.Placement)
            hits = [(face.distToShape(shape)[0], i) for i, face in enumerate(self._native_world_shape(on).Faces, 1)
                    if face_on_plane(face, point, up)]
            if not hits:
                bid = getattr(piece, "BodyId", "")
                self.let_go(Follower(f"attach:{bid}", "attach", (bid, 0, None), "carry", [], on.Label, ref=piece),
                            why="the face it stood on went another way")
                continue
            piece.AttachmentSupport = [(on, f"Face{min(hits)[1]}")]
            piece.MapMode = "FlatFace"
            self.doc.recompute()
            piece.AttachmentOffset = piece.AttachmentOffset.multiply(piece.Placement.inverse()).multiply(stands)
        if riders:
            self.doc.recompute()

    def _shift_driven(self, obj, path, want):
        """Change what a formula adds to the place it follows, so that `obj` comes out at `want`."""
        text = " ".join(e for _, e in obj.ExpressionEngine)
        if path == "Base" or "SSAssemblyOffset" in text:
            if hasattr(obj, "SSAssemblyOffset"):
                obj.SSAssemblyOffset = obj.SSAssemblyOffset + want - self.motion_value(obj, path)
            return
        now, goal = App.Placement(obj.Placement), App.Placement(want, obj.Placement.Rotation)
        if "SSLocalPlacement" in text:
            obj.SSLocalPlacement = obj.SSLocalPlacement.multiply(now.inverse()).multiply(goal)
        elif prop := next((p for p in ("SSFrame", "SSOffset") if p in text), None):
            setattr(obj, prop, goal.multiply(now.inverse()).multiply(getattr(obj, prop)))
        elif row := next((o for o in obj.OutListRecursive if is_row(o) and o.Name in text), None):
            bid = getattr(obj, "SSStationBody", "") or getattr(obj, "SSMirrorOf", "") or getattr(obj, "BodyId", "")
            slot = next(((i, e) for i, e in enumerate(self.draft_entries(row))
                         if bid in (e.get("id"), *(p.get("id") for p in e.get("parts", ())))), None)
            if slot is None:
                return
            entry, host = slot[1], row_host(row)
            index = next((i for i, e in self.draft_active_slots(row) if e.get("id") == entry.get("id")), slot[0])
            for c in "xyz":
                obj.setExpression(f"Placement.Base.{c}", None)
            obj.Placement = goal
            at = host.Placement.multiply(self.draft_slot_local_placement(row, index, entry)).Base
            self.follow_row_slot(obj, row, int(entry.get("index", index)), entry.get("station", ""), extra_offset=want - at,
                                 nudge=getattr(obj, "SSArrayNudge", 0.0))

    # ---------- rows ----------
    def _scale_row(self, row, grow):
        """A row's spacing by the stretch: the count stays."""
        answers = row_answers(row)
        if answers.step == "turn":
            if answers.on_host:
                axis = row.Axis[0] if getattr(row, "Axis", None) else None
                if axis is not None and axis.Placement.Base.Length > TOL:
                    axis.Placement = App.Placement(grow.dir(axis.Placement.Base), axis.Placement.Rotation)
            else:
                row.Center = grow.dir(row.Center)
            return
        if answers.step == "pattern":
            way = self.linear_row_axis_local(row)
            longer = grow.dir(way).Length
            if longer * (1 - 1e-12) > grow.dir(way).dot(way):
                self.aim_linear_row(row, grow.dir(way))
            gaps = [g * longer if g >= 0.0 else g for g in row.Spacings]
            row.Offset, row.Length = row.Offset.Value * longer, row.Length.Value * longer
            row.Spacings = gaps
        else:
            spacing = self.row_spacing_obj(row)
            step = V(spacing.IntervalX) if hasattr(spacing, "IntervalX") else V(row.SSStep)
            longer = grow.dir(step).Length / step.Length if step.Length > TOL else 1.0
            if hasattr(spacing, "IntervalX") and not any(p.lstrip(".").startswith("IntervalX") for p, _ in spacing.ExpressionEngine):
                spacing.IntervalX = grow.dir(step)
            for point in getattr(getattr(row, "PointObject", None), "Links", ()):
                if not point.ExpressionEngine:
                    point.X, point.Y, point.Z = grow.dir(V(point.X.Value, point.Y.Value, point.Z.Value))
                elif hasattr(point, "SSArrayNudge"):
                    point.SSArrayNudge = point.SSArrayNudge * longer
        for prop in ("SSStep", "Span"):
            if hasattr(row, prop):
                setattr(row, prop, grow.dir(getattr(row, prop)))
        entries = self.draft_entries(row)
        if any(e.get("nudge") for e in entries):
            for e in entries:
                e["nudge"] = float(e.get("nudge", 0.0) or 0.0) * longer
            self._set_draft_entries(row, entries)

    # ---------- ties ----------
    def _ties_stand(self, boards):
        """The scaled boards are where their ties last saw them: the scale moved both, nobody pulled one off."""
        import plane_fit
        for board in boards.values():
            if not getattr(board, "SSTies", "") or (frame := plane_fit.tie_frame(board)) is None:
                continue
            _, _, _, origin, axes, sizes = frame
            data = json.loads(board.SSTies)
            data["at"] = list(board.Placement.Base)
            data["seen"] = {str(a): [origin.dot(axes[a]), sizes[a]] for a in range(3)}
            board.SSTies = json.dumps(data, sort_keys=True)

    # ---------- drawings lying on a board ----------
    def _drawings_on(self, scaled):
        """[(drawings that touch, the Body they lie on, that board's frame)] for those not pulled yet."""
        import later_steps
        found = {}
        boards = self.bodies()
        for sk in self.doc.findObjects(Type="Sketcher::SketchObject"):
            on = boards.get(getattr(sk, "OnBody", ""))
            if on is None or sk.getParentGeoFeatureGroup() is not None or not later_steps._free(sk) or sk.Shape.isNull():
                continue
            dfn, frame = self.board(on).definition_frame()
            if dfn is None or dfn.Name not in scaled:
                continue
            groups = found.setdefault(on.BodyId, [])
            touching = [g for g in groups if any(o.Shape.distToShape(sk.Shape)[0] <= TOL for o in g[0])]
            for g in touching:                  # lines drawn end to end are one drawing
                groups.remove(g)
            groups.append(([sk] + [o for g in touching for o in g[0]], dfn.Name, frame))
        return [g for groups in found.values() for g in groups]

    def _scale_drawings_on(self, drawn, scaled):
        """A drawing on a face goes with the face, as a later step's does: as far from the end it is nearest, its size kept;
        one from end to end grows."""
        from scale import PointMap, _bounds, _remap_sketch
        boards = self.bodies()
        for sketches, name, frame in drawn:
            st, bid = scaled[name]
            now = self.board(boards[sketches[0].OnBody]).definition_frame()[1]
            boxes = [_bounds(frame.shape(sk.Shape)) for sk in sketches]
            lo, hi = [min(b[0][i] for b in boxes) for i in range(3)], [max(b[1][i] for b in boxes) for i in range(3)]
            n = aligned(frame.dir(sketches[0].Placement.Rotation.multVec(V(0, 0, 1))))
            inside = st.later(lo, hi, -1 if n is None else n)
            self.forget_drawing_outlines(sketches)
            for sk in sketches:
                whole = ((0, len(sk.Geometry)),)
                try:
                    _remap_sketch(sk, [(*whole, OnBoard(inside, frame, now))], board_label(bid), "a drawing on it")
                except OpError:                 # it would lose its shape: only its place changes
                    mid = [(a + b) * 0.5 for a, b in zip(lo, hi)]
                    still = PointMap([(1.0, st.kept(i, m) - m) for i, m in enumerate(mid)])
                    _remap_sketch(sk, [(*whole, OnBoard(still, frame, now))], board_label(bid), "a drawing on it")

    # ---------- what was done to one copy alone (outside.py lifts it off and puts it back) ----------
    def _scale_lifted_before(self):
        """Each lifted edit with its copy's frames as they are."""
        out = []
        for rec in getattr(self, "lifted_edits", ()):
            if rec is not None and rec["body"] in self.bodies():
                board = self.body(rec["body"])
                out.append((rec, self.copy_frame(board), *self.board(board).definition_frame()))
        return out

    def _scale_lifted(self, lifted, scaled):
        """They go by the same rule as the board's own later steps."""
        from scale import PointMap, _bounds
        for rec, copy, dfn, frame in lifted:
            if dfn.Name not in scaled:
                continue
            st = scaled[dfn.Name][0]
            board = self.body(rec["body"])
            copy_now, frame_now = self.copy_frame(board), self.board(board).definition_frame()[1]
            own, back = copy.back(), frame_now.back()
            to = lambda p: frame.pt(own.pt(p))
            home = lambda q: copy_now.pt(back.pt(q))
            if "edges" in rec:
                rec["edges"] = [tuple(home(st.whole(to(p))) for p in edge) for edge in rec["edges"]]
            if "at" in rec:
                at = to(rec["at"])
                rec["at"] = home(V(*(st.kept(i, at[i]) for i in range(3))))
            if "held" in rec:
                face = frame.shape(own.shape(rec["held"]))
                n = aligned(frame.dir(own.dir(rec["normal"])))
                m = st.later(*_bounds(face), -1 if n is None else n)
                grow = Grow([V(*(m.axes[j][0] * float(i == j) for j in range(3))) for i in range(3)], V(), (1.0,))
                face = _grown(face, grow)
                face.translate(V(*(o for _, o in m.axes)))
                rec["held"] = copy_now.shape(back.shape(face))
            if st.features and st.even:
                for size in ("radius", "size", "size2", "diameter", "depth", "cut_diameter", "cut_depth", "distance"):
                    if isinstance(rec.get(size), (int, float)) and not (size == "size2" and rec.get("kind") == "angle"):
                        rec[size] *= st.s[0]


def _overlap(a, b):
    """Whether two boxes share more than a face."""
    return all(min(getattr(a, f"{c}Max"), getattr(b, f"{c}Max")) - max(getattr(a, f"{c}Min"), getattr(b, f"{c}Min")) > TOL
               for c in "XYZ")


def _grown(shape, grow):
    """A plain shape stretched about `grow`'s point; its flat faces stay flat."""
    x, y, z = grow.columns
    o = grow.about - grow.dir(grow.about)
    matrix = App.Matrix(x.x, y.x, z.x, o.x, x.y, y.y, z.y, o.y, x.z, y.z, z.z, o.z, 0, 0, 0, 1)
    if (x - V(1, 0, 0)).Length + (y - V(0, 1, 0)).Length + (z - V(0, 0, 1)).Length <= 1e-12:
        shape = shape.copy()
        shape.translate(o)
        return shape
    return shape.transformGeometry(matrix)
