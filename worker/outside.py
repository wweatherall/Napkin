"""One-copy edits: an edge, hole, or push worked on a single copy of a row, component, or mirrored pair (I103 (3), A52, A57).

Called "one-copy edit" in code and comments so it never collides with FreeCAD's save ("outside" in older code).
The op flag (`outside: true`) and persisted FreeCAD properties (`SSOutsideEdit`, `SSOutsideTarget`, `SSOutsideScope`,
`SSRole="outside-feature"`) keep their saved names.

`outside: true` on a `fillet`, `chamfer`, `hole` or profile puts it on the one copy picked, as Push/Pull's `outside` does. Where it
goes is the board kind's answer (`BoardRef.outside_mode`):
- `after_pattern`: a PartDesign feature after the pattern in the row's own Body (A57). `edit_site` is the one place that
  chooses between that and under the pattern, where every copy gets it.
- `stack`: PartDesign can't reach one copy of a component or of a Draft row, so a Part::Fillet, Part::Chamfer, Part::Cut
  or Part::Fuse goes on top of the whole group, in the same stack as a one-copy cut (`outside_tip`).
Each side of a mirrored pair has a stack of its own, on the board it is on. The original's isn't what its mirror reads, so
the mirror stays plain. On the mirrored side a cutter is made on the original's side, following that board, then reflected
in the same planes (`reflected_tool`), so it stays with its side when either board or the plane moves.
A loose linked copy has no one-copy side (I103): the edit goes where it always did.

Each one-copy feature remembers its copy (`SSOutsideTarget`) and its settings (`SSOutsideEdit`). An action that can
change what the row is made of (moving a copy off the line, Make unique, a new count) would leave them on the wrong copy
or on none, so `outside_edits_lifted` takes them off first and puts each back on its own copy afterwards, wherever that
copy is by then. No conversion has to know about them."""
import json
from contextlib import contextmanager

import FreeCAD as App

from board_kinds import (beside, linear_row_of, mirror_chain, mirror_plane_of, outside_base, outside_features, own_solids,
                         parent_placement,
                         row_kind)
from common import Frame, OpError, Part, TOL, V, add_props, board_label, unit, vec
from edge_shapes import draw_section, drawn_section
from feature_stack import HOLE
from naming import set_label

EDIT = "SSOutsideEdit"
DRESSUPS = ("PartDesign::Fillet", "PartDesign::Chamfer")
PIPES = ("PartDesign::SubtractivePipe", "PartDesign::AdditivePipe")
SPINS = ("PartDesign::Revolution", "PartDesign::Groove")
PROFILES = ("profile_cut", "profile_add")

OWN = {"push_pull": "cut or pull", "revolve": "turned cut", "fillet": "rounding", "chamfer": "chamfer", "hole": "hole",
       "profile_cut": "edge profile", "profile_add": "edge profile"}          # a one-copy edit in words

# Actions that leave a row's or component's make-up alone: FreeCAD carries the edges through them itself.
IN_PLACE = {"change_edges", "edit_drawing", "push_pull", "resize_stock", "revolve", "fillet", "chamfer", "hole", "profile_cut", "profile_add", "bake", "loft", "sweep",
            "set_material", "turn_grain", "hide", "rename", "rect", "circle", "polygon", "line", "arc", "curve", "guide",
            "delete_guides", "probe", "set_board_tip", "fit", "unfit", "untie"}


def is_edge_pocket(feat):
    """A stopped cut or a chamfer to a point in a Body: a section pushed along an edge (fillet.py)."""
    return feat.TypeId == "PartDesign::Pocket" and (getattr(feat, "SSStopped", False) or getattr(feat, "SSChamferToPoint", False))


def is_outside_edit(obj):
    return bool(getattr(obj, EDIT, ""))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _strings(v)


class OutsideActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    _putting_back = False
    lifted_edits = ()               # while an action runs: the edits `outside_edits_lifted` took off, as it will make them

    # ---------------- where an edit goes ----------------

    def goes_outside(self, op, board):
        """"after_pattern" or "stack" when `op` is for this copy alone, "" when it goes into the shared board."""
        if not op.get("outside"):
            return ""
        ref = self.board(board)
        if self.outside_scope(board) == board and not self._putting_back and self.assembly_of(board) is None:
            return ""                                   # I103 (3): a loose linked or mirrored copy has no outside
        return ref.outside_mode or ""

    @contextmanager
    def edit_site(self, op, board, label):
        """Yields (Body, world -> Body Frame) for an edge or hole edit, its Tip where the new feature belongs: under a
        row's pattern (every copy gets it), or after it for a one-copy edit."""
        c, fr = self.edit_solid(board, label)
        if not self.goes_outside(op, board):
            with self.under_row_pattern(c):
                yield c, fr
            return
        fr = self.body_frame(c)
        before = {f.Name for f in c.Group}
        yield c, fr
        for feat in c.Group:
            if feat.Name not in before and feat.isDerivedFrom("PartDesign::Feature"):
                add_props(feat, SSOutsideTarget=board.BodyId)
                if feat.TypeId in (*DRESSUPS, *PIPES, *SPINS, HOLE) or is_edge_pocket(feat):
                    add_props(feat, **{EDIT: self._edit_settings(op)})

    @staticmethod
    def body_frame(c):
        fr = Frame()
        fr.into(parent_placement(c).multiply(c.Placement))
        return fr

    def note_edited(self, changed, op, bid, c, board):
        """`add_edited` for an edit that may be on one copy only."""
        if self.goes_outside(op, board):
            changed.append(bid)
        else:
            self.add_edited(changed, bid, c, board)

    @staticmethod
    def _edit_settings(op):
        placed = ("id", "targets", "face", "center", "outside")
        if op["type"] == "revolve":             # its drawing is read from the step itself; an edge profile's is a setting
            placed += ("profile", "axis", "body", "into")
        return json.dumps({k: v for k, v in op.items() if k not in placed})

    @staticmethod
    def same_side(c, features):
        """Of `features`, those on the side of the row's pattern that Body `c`'s Tip is on: a one-copy pick never
        resizes the fillet every copy has, nor the other way round."""
        row = linear_row_of(c)
        if row is None:
            return features
        after = {f.Name for f in c.Group if f != row and row in f.OutListRecursive}
        outside = c.Tip == row or c.Tip.Name in after
        return [f for f in features if (f.Name in after) == outside]

    # ---------------- a mirrored side ----------------

    @staticmethod
    def mirror_frame(board):
        """World -> the original's side of the world, for a mirrored board; no steps for any other."""
        fr = Frame()
        for mirror in mirror_chain(board)[0]:
            fr.mirror(*mirror_plane_of(mirror))
        return fr

    @staticmethod
    def mirror_site(board):
        """The placed board a mirrored side's cutters follow, or None on any other board."""
        mirrors, root = mirror_chain(board)
        if not mirrors:
            return None
        owner = mirrors[0].getParentGeoFeatureGroup()
        if any(o.getParentGeoFeatureGroup() != owner for o in (*mirrors, root)):
            raise OpError(f"{board_label(board.BodyId)} is mirrored from inside another group: double-click in to change "
                          "both sides", about=[board.BodyId])
        return root

    def reflected_tool(self, tool, board):
        """`tool`, made on the original's side, as it cuts the mirrored side: reflected in each mirror's own plane, live."""
        for mirror in reversed(mirror_chain(board)[0]):
            image = self.doc.addObject("Part::Mirroring", "MirroredTool")
            if (owner := mirror.getParentGeoFeatureGroup()) is not None:
                owner.addObject(image)
            set_label(image, f"{tool.Label} (mirrored)")
            image.Source = tool
            for prop in ("Base", "Normal"):
                for c in "xyz":
                    image.setExpression(f"{prop}.{c}", f"{mirror.Name}.{prop}.{c}")
            tool.Visibility = image.Visibility = False
            tool = image
        return tool

    @staticmethod
    def plain_tool(tool):
        """The cutter itself, under any reflections."""
        while tool.TypeId == "Part::Mirroring":
            tool = tool.Source
        return tool

    def copy_frame(self, board):
        """World -> a copy's own frame; a mirrored side's is its original's, reflected."""
        fr = self.mirror_frame(board)
        fr.into(self.board(mirror_chain(board)[1]).world_placement)
        return fr

    def remember_push(self, feat, op, board, cut):
        """A cut or pull on one side of a mirrored pair is lifted and put back as the edges and holes are."""
        keep = {"type": "push_pull", "cut": cut, "through": bool(op.get("through"))}
        if to_face := op.get("to_face"):
            fr = self.copy_frame(board)
            keep["to_face"] = dict(to_face, point=list(fr.pt(vec(to_face["point"]))),
                                   normal=list(fr.dir(vec(to_face["normal"]))))
        add_props(feat, SSOutsideTarget=board.BodyId, **{EDIT: json.dumps(keep)})

    # ---------------- on top of a component or a Draft row ----------------

    def _stack_top(self, board):
        """What a one-copy edit builds on: (scope, frame, base object, its shape, the picked copy's own solids in it,
        world -> shape Frame)."""
        scope = self._push_outside_scope(board.BodyId)
        frame = self._outside_frame(scope)
        member = self.world_shape(board)
        base = self._outside_input(scope, frame)
        self.doc.recompute()
        whole = Part.getShape(base)
        fr = Frame()
        fr.into(parent_placement(base))
        local = fr.shape(member)
        mine = own_solids(whole.Solids, local, lambda: [fr.shape(self.world_shape(o)) for o in beside(board)])
        if not mine:
            raise OpError(f"{board_label(board.BodyId)} has no solid yet", about=[board.BodyId])
        return scope, frame, base, whole, mine, fr

    def _stack_result(self, feat, scope, frame, op, bid, hidden):
        """Make `feat` the group's visible result, and remember its copy and settings."""
        owner = frame.getParentGeoFeatureGroup()
        if owner is not None:
            owner.addObject(feat)
        add_props(feat, SSRole="outside-feature", SSOp=op["id"], SSOutsideTarget=bid, **{EDIT: self._edit_settings(op)})
        self._tag_outside_scope(feat, scope)
        for obj in hidden:
            obj.Visibility = False
        feat.Visibility = True
        self.doc.recompute()

    def stack_dressup(self, op, board, refs, cut):
        """A Part::Fillet or Part::Chamfer on one copy, of the shape `cut` (edge_shapes.py)."""
        bid = board.BodyId
        label = board_label(bid)
        kind = f"Part::{cut.Name}"
        again = self._stack_same_edges(kind, board, refs)
        if again is not None:                           # the same edges once more: resize, as on a board
            self._remove_edits([again])
        scope, frame, base, whole, mine, fr = self._stack_top(board)
        numbers = {e.hashCode(): i + 1 for i, e in enumerate(whole.Edges)}
        by_solid, missing = {}, None
        for ref in refs:
            for i, solid in enumerate(mine):
                try:
                    name = self.fillet_edges(solid, [ref], fr)[0]
                except OpError as e:
                    missing = e
                    continue
                by_solid.setdefault(i, []).append((name, ref))
                break
            else:
                raise missing
        edges = []
        for i, pairs in by_solid.items():
            names = list(dict.fromkeys(name for name, _ in pairs))
            if not cut.fits(self, mine[i], names):
                raise self._edge_error(op, cut, mine[i], names, label, bid, pairs)
            for name in names:
                edge = mine[i].getElement(name)
                number = numbers.get(edge.hashCode()) or next(
                    n + 1 for n, e in enumerate(whole.Edges) if e.isSame(edge))
                edges.append((number, *cut.setbacks(self, mine[i], name)))
        feat = self.doc.addObject(kind, f"Outside{cut.Name}")
        set_label(feat, cut.label)
        feat.Base = base
        feat.Edges = edges
        self._stack_result(feat, scope, frame, op, bid, [base])
        shape = feat.Shape
        if not feat.isValid() or shape.isNull() or not shape.isValid() or abs(shape.Volume - whole.Volume) < 1e-6:
            raise OpError(f"FreeCAD couldn't make {cut.label} on {label}", about=[bid])
        return [bid]

    def _stack_same_edges(self, kind, board, refs):
        """The one-copy fillet or chamfer that already has exactly these edges of this copy, or None."""
        for feat in self.outside_edits_on(board):
            if feat.TypeId != kind:
                continue
            fr = Frame()
            fr.into(parent_placement(feat))
            edges = [Part.getShape(feat.Base).Edges[e[0] - 1] for e in feat.Edges]
            picks = [(fr.pt(vec(r["a"])), fr.pt(vec(r["b"]))) for r in refs]
            if all(any(self._edge_matches(e, a, b, True) for a, b in picks) for e in edges) \
                    and all(any(self._edge_matches(e, a, b, True) for e in edges) for a, b in picks):
                return feat
        return None

    @staticmethod
    def drill_reach(shape, center, n):
        """How far a hole at `center`, drilled along -n, goes before it leaves `shape`'s far side."""
        return max(((center - v.Point).dot(n) for v in shape.Vertexes), default=0.0)

    def drilled_past(self, board, center, n, spec):
        """Whether a through hole in this copy of a native row would run on into another copy."""
        ray = Part.makeCylinder(max(spec["d"], spec["cut_d"]) / 2, 1e5, center, n * -1)
        return any(ray.common(self.world_shape(o)).Volume > 1e-3
                   for o in self.draft_row_members(board.arr) if o.BodyId != board.BodyId)

    def stack_hole(self, op, board, spec, center, n, title):
        """A hole in one copy: round cutters on the drill's axis, taken out of the group in one Part::Cut."""
        bid = board.BodyId
        label = board_label(bid)
        stack = self._stack_top(board)
        frame = stack[1]
        reach = self.drill_reach(self.world_shape(board), center, n)
        depth = min(spec["depth"], reach) if spec["blind"] else reach
        if depth <= TOL:
            raise OpError(f"{title} misses {label}: it would remove nothing", about=[bid])
        side = self.mirror_frame(board)
        site = self.mirror_site(board) or frame
        pose = App.Placement(side.pt(center), App.Rotation(V(0, 0, 1), side.dir(n) * -1))
        cutters = []

        def cutter(kind, **sizes):
            obj = self.doc.addObject(kind, "HoleCutter")
            set_label(obj, f"{title} cutter")
            for name, value in sizes.items():
                setattr(obj, name, value)
            self.follow_frame(obj, site, pose)
            obj.Visibility = False
            cutters.append(obj)

        if spec["blind"]:
            cutter("Part::Cylinder", Radius=spec["d"] / 2, Height=depth)
        else:                       # an extruded circle, as a one-copy through cut: it stays through a thicker board (I24)
            circle = self.doc.addObject("Sketcher::SketchObject", "HoleCircle")
            set_label(circle, f"{title} circle")
            circle.addGeometry(Part.Circle(V(), V(0, 0, 1), spec["d"] / 2), False)
            self.follow_frame(circle, site, pose)
            bore = self.extrusion(circle, side.dir(n) * -1, depth, f"{title} cutter")
            bore.DirMode = "Normal"
            self.follow_through(bore, board, n * -1, depth)
            if frame.getParentGeoFeatureGroup() is not None:
                frame.getParentGeoFeatureGroup().addObject(bore)
            circle.Visibility = bore.Visibility = False
            cutters.append(bore)
        if spec["cut"] == "counterbore":
            cutter("Part::Cylinder", Radius=spec["cut_d"] / 2, Height=min(spec["cut_depth"], reach))
        elif spec["cut"] == "countersink":
            cutter("Part::Cone", Radius1=spec["cut_d"] / 2, Radius2=spec["d"] / 2, Height=spec["cut_depth"])
        return self._stack_boolean(op, board, stack, cutters, "Hole", title, "drill")

    def _stack_boolean(self, op, board, stack, cutters, name, title, verb, add=False):
        """Cut `cutters`, made on the original's side, out of one copy in the group (or `add` them to it)."""
        scope, frame, base, whole, mine, _ = stack
        bid = board.BodyId
        label = board_label(bid)
        tool = cutters[0]
        owner = frame.getParentGeoFeatureGroup()
        if len(cutters) > 1:
            tool = self.doc.addObject("Part::MultiFuse", f"{name}Cutter")
            if owner is not None:
                owner.addObject(tool)
            set_label(tool, f"{title} cutter")
            tool.Shapes = cutters
        tool = self.reflected_tool(tool, board)
        self.doc.recompute()
        others = [s for s in whole.Solids if not any(s.isSame(m) for m in mine)]
        if any(s.BoundBox.intersect(tool.Shape.BoundBox) and s.common(tool.Shape).Volume > 1e-3 for s in others):
            raise OpError(f"{title} in {label} would cut the board beside it too: double-click into the group to {verb} "
                          f"{label} alone, on every copy", about=[bid])
        feat = self.doc.addObject("Part::Fuse" if add else "Part::Cut", f"Outside{name}")
        set_label(feat, title)
        feat.Base, feat.Tool = base, tool
        feat.Refine = True
        self._stack_result(feat, scope, frame, op, bid, [base, tool])
        shape = feat.Shape
        if not feat.isValid() or shape.isNull() or not shape.isValid() or not shape.Solids:
            raise OpError(f"FreeCAD couldn't {verb} {title} in {label}", about=[bid])
        if (shape.Volume - whole.Volume) * (1 if add else -1) < 1e-6:
            raise OpError(f"{title} misses {label}: it would " + ("add" if add else "remove") + " nothing", about=[bid])
        return [bid]

    def stack_profile(self, op, board, cut):
        """A profile along edges of one copy: its section pushed along each edge, taken out of the group in one Part::Cut
        (or added to it). Two of them that meet at a corner mitre there."""
        bid = board.BodyId
        label = board_label(bid)
        again = self._stack_same_profile(op, board)
        if again is not None:                           # the same edges once more: resize, as on a board
            self._remove_edits([again])
        stack = self._stack_top(board)
        _, frame, _, _, mine, fr = stack
        for i, solid in enumerate(mine):
            try:
                self.profile_ref_face(solid, op["face"], fr, label)
                break
            except OpError:
                if i == len(mine) - 1:
                    raise
        run = self.profile_run(solid, op, cut, fr, label)
        bars = []
        for edge, (_, into, _, _) in zip(run.edges, run.facts):
            if not run.square(edge):
                raise OpError(f"on one copy a profile runs along straight edges between square faces: double-click into the "
                              f"group to run this one on every copy of {label}", about=[bid])
            start, end = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
            bars.append((start, unit(end - start), (end - start).Length, into * cut.width,
                         run.normal * (cut.depth if cut.additive else -cut.depth), cut.curve))
        return self._stack_bars(op, board, stack, bars, cut.label, cut.additive)

    def stack_section(self, op, board, title, section):
        """A cut on one edge of one copy that FreeCAD's own fillet and chamfer can't make: stopped, or to a point.
        `section(solid, edge name, world -> solid Frame)` gives its bar: (start, along, length, a, b, across)."""
        again = self.stacked_stop(op, board)
        if again is not None:
            self._remove_edits([again])
        stack = self._stack_top(board)
        mine, fr = stack[4], stack[5]
        for i, solid in enumerate(mine):
            try:
                name = self.fillet_edges(solid, op["targets"], fr)[0]
                break
            except OpError:
                if i == len(mine) - 1:
                    raise
        return self._stack_bars(op, board, stack, [section(solid, name, fr)], title)

    def _stack_bars(self, op, board, stack, bars, title, add=False):
        """Sections pushed along edges (each bar: start, along, length, a, b, across), cut out of one copy or added to it."""
        frame, fr = stack[1], stack[5]
        side, back = self.mirror_frame(board), fr.back()
        site = self.mirror_site(board) or frame
        to_side = lambda v: side.dir(back.dir(v))
        cutters = []
        for start, along, length, a, b, across in bars:
            sketch = self.doc.addObject("Sketcher::SketchObject", "EdgeSection")
            set_label(sketch, f"{title} section")
            turn = draw_section(sketch, to_side(along), to_side(a), to_side(b), across)
            self.follow_frame(sketch, site, App.Placement(side.pt(back.pt(start)), turn))
            tool = self.extrusion(sketch, V(0, 0, 1), length, f"{title} cutter")
            tool.DirMode, tool.Reversed = "Normal", True    # along the edge, whichever way the group is turned
            if sketch.getParentGeoFeatureGroup() is not None:
                sketch.getParentGeoFeatureGroup().addObject(tool)
            sketch.Visibility = tool.Visibility = False
            cutters.append(tool)
        return self._stack_boolean(op, board, stack, cutters, "Edge", title, "run", add)

    def stacked_stop(self, op, board):
        """The one-copy stopped cut that covers exactly the stretch the op names (or stops at), or None."""
        ends = [vec(op.get(stop) or op["targets"][0][end]) for stop, end in (("stop_start", "a"), ("stop_end", "b"))]
        return next((f for f in self._edits_along(board, [ends]) if self.is_stopped_edit(f)), None)

    def _stack_same_profile(self, op, board):
        """The one-copy profile of this kind that already has exactly these edges of this copy, or None."""
        picks = [(vec(t["a"]), vec(t["b"])) for t in op.get("targets") or []]
        return next((f for f in self._edits_along(board, picks) if not self.is_stopped_edit(f)
                     and json.loads(getattr(f, EDIT))["type"] == op["type"]), None)

    def _edits_along(self, board, picks):
        """This copy's one-copy edits made with an edge cutter whose stretches are exactly `picks`, in the world."""
        place = self.copy_frame(board).back()
        same = lambda p, q: any(max((p[0] - a).Length, (p[1] - b).Length) < 0.01 for a, b in (q, q[::-1]))
        for feat in self.outside_edits_on(board):
            if self.is_edge_cutter(feat):
                edges = [tuple(map(place.pt, e)) for e in self._read_edit(feat, board)["edges"]]
                if len(picks) == len(edges) and all(any(same(p, e) for e in edges) for p in picks):
                    yield feat

    @staticmethod
    def is_edge_cutter(feat):
        """Whether a one-copy edit is a section pushed along edges (`_stack_bars`), not a hole or a drawn cut."""
        return feat.TypeId in ("Part::Cut", "Part::Fuse") and is_outside_edit(feat) \
            and json.loads(getattr(feat, EDIT))["type"] in (*PROFILES, "fillet", "chamfer")

    @staticmethod
    def is_stopped_edit(feat):
        """Whether a one-copy edge cutter's cut stops partway along its edge."""
        return any(k.startswith("stop_") for k in json.loads(getattr(feat, EDIT)))

    def edge_cuts_shown(self, feat, board):
        """An edge cut FreeCAD's own fillet and chamfer didn't make, as the window offers it for a resize: (its sizes, the
        solid under it, the edges' names or their stretches in that solid's frame); None for anything else."""
        frame = self.outside_edit_frame(feat) if is_outside_edit(feat) else None
        if feat.TypeId in PIPES and getattr(feat, "SSProfile", ""):
            down = feat.Profile[0].Placement.Rotation.multVec(V(0, 1, 0))
            add = feat.TypeId.endswith("AdditivePipe")
            return {"kind": "profile", **json.loads(feat.SSProfile), "additive": add, "ride": down * (1 if add else -1)}, \
                feat.Spine[0].Shape, list(feat.Spine[1])
        if getattr(feat, "SSStopped", False):
            under = self._pre_stopped_shape(feat)
            if under is None:
                return None
            profile = json.loads(getattr(feat, "SSProfile", "") or "{}").get("name", "")
            meta = drawn_section(feat.Profile[0], feat.SSStopKind, profile)
            if meta["kind"] == "profile":
                meta["ride"] = feat.Profile[0].Placement.Rotation.multVec(feat.Profile[0].Geometry[-1].StartPoint) * -1
            return {**meta, "stopped": True}, under, [self.stopped_ends(feat)]
        if frame is None or not self.is_edge_cutter(feat):
            return None
        rec = self._read_edit(feat, board)
        if rec.get("kind") == "point":
            return None
        tool = self.plain_tool(feat.Tool)
        bar = tool.Shapes[0] if tool.TypeId == "Part::MultiFuse" else tool
        meta = drawn_section(bar.Base, rec["type"], (rec.get("profile") or {}).get("name", ""))
        place, own = self.copy_frame(board).back(), frame.inverse()
        if meta["kind"] == "profile":
            meta.update(additive=rec["type"] == "profile_add", ride=own.Rotation.multVec(place.dir(rec["ride"])))
        if rec.get("stopped"):
            meta["stopped"] = True
        return meta, Part.getShape(feat.Base), [tuple(own.multVec(place.pt(p)) for p in edge) for edge in rec["edges"]]

    def edge_cutters(self, feat):
        """[(start, end, the ridden face's normal)] of a one-copy edge cut's cutters, in their group's
        coordinates; the normal is a profile's."""
        tool = self.plain_tool(feat.Tool)
        out = []
        for bar in tool.Shapes if tool.TypeId == "Part::MultiFuse" else [tool]:
            pose, lines = bar.Base.Placement, bar.Base.Geometry
            down = pose.Rotation.multVec(lines[-1].StartPoint)
            out.append((pose.Base, pose.multVec(V(0, 0, -bar.LengthFwd.Value)),
                        unit(down) * (1 if feat.TypeId == "Part::Fuse" else -1)))
        return out

    @staticmethod
    def outside_edit_frame(feat):
        """The world placement of the coordinates a one-copy edit is written in: its Body's, or its group's."""
        if not feat.TypeId.startswith("PartDesign::"):
            return parent_placement(feat)
        body = feat.getParentGeoFeatureGroup()
        return parent_placement(body).multiply(body.Placement)

    def outside_edits_on(self, board):
        """The one-copy fillets, chamfers, profiles and holes on this copy."""
        ref = self.board(board)
        scope = self.outside_scope(board)
        near = outside_features(scope) if scope is not None else []
        if ref.is_pattern_station:
            near = [*near, *ref.row_host.Group]
        return [f for f in near if is_outside_edit(f) and f.SSOutsideTarget == board.BodyId]

    # ---------------- kept on their edges through an edit beneath them ----------------

    def hold_outside_edges(self, op):
        """Before an action beneath them (a face pushed inside the row): each one-copy fillet, chamfer and profile, read with
        its edges by geometry, in its copy's own frame. FreeCAD follows an edge whose faces change size, not one whose face a new
        step makes again. The others are lifted (`outside_edits_lifted`)."""
        if op["type"] not in IN_PLACE and op["type"] != "property_edit":
            return []
        boards = self.bodies()
        held = []
        for feat in (o for o in self.doc.Objects if is_outside_edit(o)):
            board = boards.get(feat.SSOutsideTarget)
            if board is not None and "edges" in (rec := self._read_edit(feat, board)):
                held.append((feat.Name, feat.Label, rec))
        return held

    def refind_outside_edges(self, op, held):
        """After the action: an edge on a pushed face has moved with it, and a fillet FreeCAD lost takes its edges again
        by where they are. One whose edge is gone refuses the action, naming it (G10)."""
        changed = False
        for name, label, rec in held:
            bid, edges = rec["body"], rec["edges"]
            feat = self.doc.getObject(name)
            if feat is None or bid not in self.bodies():
                continue
            board = self.body(bid)
            shift = None if op.get("outside") else self._dressup_face_shifts.get(self.definition(board).Name)
            pushed = shift is not None and any(abs((p - shift[0]).dot(shift[1])) <= TOL for e in edges for p in e)
            if feat.isValid() and not pushed:
                continue
            if rec["type"] in PROFILES or self.is_edge_cutter(feat) or is_edge_pocket(feat):    # its cutter stands where the edge was: made again where it is
                moved = lambda p: p + shift[2] if pushed and abs((p - shift[0]).dot(shift[1])) <= TOL else p
                self._remove_edits([feat])
                self._put_back([dict(rec, edges=[tuple(map(moved, e)) for e in edges])])
                changed = True
                continue
            on_body = feat.TypeId in DRESSUPS
            base = feat.Base[0] if on_body else feat.Base
            shape = base.Shape if on_body else Part.getShape(base)
            own, world = self.outside_edit_frame(feat).inverse(), self.copy_frame(board).back()
            local = lambda p: own.multVec(world.pt(p))
            numbers = []
            for a, b in edges:
                on_face = shift is not None and all(abs((p - shift[0]).dot(shift[1])) <= TOL for p in (a, b))
                move = shift[2] if on_face else V()
                hits = self._resolve_local_edges(shape, [(local(a + move), local(b + move))])
                if not hits:
                    raise OpError(f"{label} on {board_label(bid)} would lose its edge: remove it first, or leave that "
                                  f"face where it is", about=[bid])
                numbers += [int(h[4:]) for h in hits if int(h[4:]) not in numbers]
            if on_body:
                feat.Base = (base, [f"Edge{n}" for n in numbers])
            else:
                sizes = [tuple(e[1:]) for e in feat.Edges]
                feat.Edges = [(n, *sizes[min(i, len(sizes) - 1)]) for i, n in enumerate(numbers)]
            self.doc.recompute()
            changed = True
        return changed

    # ---------------- carried through a change of the row ----------------

    @contextmanager
    def outside_edits_lifted(self, op):
        """Around an action: the one-copy edits of every row and component it can change the make-up of come off, and go
        back on their own copies after it. A copy that is gone takes its edits with it; an edit that no longer fits
        refuses the action (G10)."""
        lifted = self.lifted_edits = self._lift_one_copy_edits(op)
        try:
            yield
        finally:
            self.lifted_edits = ()
        if not lifted:
            return
        self.doc.recompute()
        self._put_back(lifted, deleting=op["type"] == "delete_step")

    def _put_back(self, records, deleting=False):
        self._putting_back = True
        try:
            for rec in records:
                if rec["body"] in self.bodies():
                    back = self._edit_in_world(rec)
                    try:
                        getattr(self, "op_" + back["type"])(back)
                    except OpError as e:
                        if not deleting:
                            raise
                        raise OpError(f"That step can't be deleted: {board_label(rec['body'])}'s own {OWN[rec['type']]} needs it",
                                      about=[rec["body"]]) from e
        finally:
            self._putting_back = False

    def _lift_one_copy_edits(self, op):
        if op["type"] in IN_PLACE:
            return []
        edits = [o for o in self.doc.Objects if is_outside_edit(o)]
        if not edits:
            return []
        if op["type"] == "property_edit":
            obj = self.doc.getObject(str(op.get("object", "")))
            resized = is_outside_edit(obj) and str(op["property"]).startswith("unique.")     # unique_parts.py
            if obj is None or not resized and row_kind(obj) is None and (
                    obj.isDerivedFrom("PartDesign::Feature") or obj.isDerivedFrom("Sketcher::SketchObject")
                    or is_outside_edit(obj)):
                return []                               # a board's own step: its row stays as it is
        named = set(_strings(op))
        if op["type"] == "property_edit" and (resized or obj.TypeId == "Part::Extrusion"):   # it may be another member's
            named |= {scope.Name for f in (obj, *obj.InList) if (scope := getattr(f, "SSOutsideScope", None)) is not None}
            named.add(getattr(obj, "SSOutsideTarget", ""))
        named |= {on for o in self.doc.Objects if getattr(o, "RectId", "") in named and (on := getattr(o, "OnBody", ""))}
        boards = self.bodies()
        out = []
        for feat in edits:
            board = boards.get(feat.SSOutsideTarget)
            if board is None or named & self._moves_with(board):
                out.append((feat, self._read_edit(feat, board) if board is not None else None))
        self._remove_edits([feat for feat, _ in out])
        return [rec for _, rec in out if rec is not None]

    def _moves_with(self, board):
        """The IDs an action can name to change the row or component `board` is a copy in."""
        ids = {board.BodyId}
        scope = self.outside_scope(board)
        if scope is not None:
            ids |= {scope.Name, getattr(scope, "SSOp", "")}
            ids |= {bid for bid, o in self.bodies().items() if self.outside_scope(o) == scope}
        for assembly in self.board(board).assemblies:
            ids |= {getattr(assembly, "AssemblyId", ""), assembly.Name}
            ids |= {o.BodyId for o in self.assembly_members(assembly)}
        return ids - {""}

    def _read_edit(self, feat, board):
        """The edit as it stands (its size may have been changed in Properties), placed in its copy's own frame."""
        rec = {**json.loads(getattr(feat, EDIT)), "id": feat.SSOp, "body": board.BodyId, "feature": feat.Name,
               "mirrored": self.copy_frame(board).mirrored}
        root = self.board(mirror_chain(board)[1])        # a mirrored side's cutters are on its original's side
        local = root.world_placement.inverse().multiply(self.outside_edit_frame(feat))
        if rec["type"] == "revolve":
            return self.read_spin(feat, rec, local)
        if rec["type"] == "push_pull":
            tool = self.plain_tool(feat.Tool)
            face = Part.makeFace(tool.Base.Shape.Wires, "Part::FaceMakerBullseye")
            face.transformShape(local.toMatrix(), True)
            along = tool.Base.Placement.Rotation.multVec(V(0, 0, 1))
            rec.update(held=face, normal=local.Rotation.multVec(along) * (-1 if rec["cut"] else 1),
                       distance=tool.LengthFwd.Value * (-1 if rec["cut"] else 1))
            return rec
        if rec["type"] in PROFILES or self.is_edge_cutter(feat) or is_edge_pocket(feat):
            if feat.TypeId in PIPES:
                spine, names = feat.Spine
                down = feat.Profile[0].Placement.Rotation.multVec(V(0, 1, 0))
                ride = down * (1 if rec["type"] == "profile_add" else -1)
                bars = [(*self._edge_points(spine.Shape.getElement(n)), ride) for n in names]
            elif is_edge_pocket(feat):
                sketch = feat.Profile[0]
                bars = [(*self.stopped_ends(feat), sketch.Placement.Rotation.multVec(sketch.Geometry[-1].StartPoint) * -1)]
            else:
                bars = self.edge_cutters(feat)
            rec["edges"] = [(local.multVec(a), local.multVec(b)) for a, b, _ in bars]
            if self.is_stopped_edit(feat):          # its stops are its ends now
                rec = {k: v for k, v in rec.items() if not k.startswith("stop_")}
                rec["stopped"] = True
            if rec["type"] in PROFILES:
                rec["ride"] = unit(local.Rotation.multVec(bars[0][2]))
                rec.pop("flip", None)                   # the face it rides is the one named now
            return rec
        if feat.TypeId == HOLE:
            pose = local.multiply(feat.Profile[0].Placement)
            rec.update(at=pose.Base, normal=pose.Rotation.multVec(V(0, 0, 1)), diameter=feat.Diameter.Value)
            if rec.get("depth_type") == "blind":
                rec["depth"] = feat.Depth.Value
            if rec.get("cut_type", "plain") != "plain":
                rec["cut_diameter"] = feat.HoleCutDiameter.Value
                rec["cut_angle"] = feat.HoleCutCountersinkAngle.Value
                if rec["cut_type"] == "counterbore":
                    rec["cut_depth"] = feat.HoleCutDepth.Value
            return rec
        if feat.TypeId == "Part::Cut":
            tool = self.plain_tool(feat.Tool)
            bore = tool.Shapes[0] if tool.TypeId == "Part::MultiFuse" else tool
            through = bore.TypeId == "Part::Extrusion"
            pose = local.multiply((bore.Base if through else bore).Placement)
            radius = bore.Base.Geometry[0].Radius if through else bore.Radius.Value
            rec.update(at=pose.Base, normal=pose.Rotation.multVec(V(0, 0, -1)), diameter=radius * 2)
            return rec
        if feat.TypeId in DRESSUPS:
            points = self._capture_dressup_edges(feat)
        else:
            shape = Part.getShape(feat.Base)
            points = [self._edge_points(shape.Edges[e[0] - 1]) for e in feat.Edges]
        world, own = self.outside_edit_frame(feat), self.copy_frame(board)
        rec["edges"] = [tuple(own.pt(world.multVec(p)) for p in edge) for edge in points]
        if feat.TypeId == "PartDesign::Fillet":
            rec["radius"] = feat.Radius.Value
        elif feat.TypeId == "Part::Fillet":
            rec["radius"] = feat.Edges[0][1]
        elif feat.TypeId == "PartDesign::Chamfer":
            rec["size"] = feat.Size.Value
            kind = {"Two distances": "distances", "Distance and Angle": "angle"}.get(str(feat.ChamferType), "equal")
            rec["kind"] = kind
            if kind != "equal":
                rec["size2"] = feat.Size2.Value if kind == "distances" else feat.Angle.Value
        return rec

    def _edit_in_world(self, rec):
        """The op that makes a lifted edit again where its copy is now."""
        op = {k: v for k, v in rec.items() if k not in ("body", "feature", "edges", "ride", "stopped", "at", "normal", "held", "cut", "mirrored")}
        board = self.body(rec["body"])
        if self.board(board).outside_mode:               # none when the board is no longer a copy: its own steps
            op["outside"] = True
        place = self.copy_frame(board).back()
        if rec["mirrored"] != place.mirrored:           # a mirror image made unique: its own frame has x the other way
            place.steps.insert(0, ("mirror", V(), V(1, 0, 0)))
        if rec["type"] == "revolve":
            return self.spin_in_world(op, rec, place)
        if "edges" in rec:
            op["targets"] = [{"body": rec["body"], "a": list(place.pt(a)), "b": list(place.pt(b))}
                             for a, b in rec["edges"]]
            if rec.get("stopped"):
                op.update(stop_start=op["targets"][0]["a"], stop_end=op["targets"][0]["b"])
            if "ride" in rec:
                op["face"] = {"body": rec["body"], "normal": list(unit(place.dir(rec["ride"]))),
                              "point": list(place.pt((rec["edges"][0][0] + rec["edges"][0][1]) * 0.5))}
            return op
        normal = unit(place.dir(rec["normal"]))
        if "held" in rec:
            op["target"] = {"held": (place.shape(rec["held"]), normal, rec["body"])}
            if to_face := rec.get("to_face"):
                op["to_face"] = dict(to_face, point=list(place.pt(vec(to_face["point"]))),
                                     normal=list(place.dir(vec(to_face["normal"]))))
        else:
            at = list(place.pt(rec["at"]))
            op["center"] = at
            op["face"] = {"body": rec["body"], "point": at, "normal": list(normal)}
        return op

    def _remove_edits(self, feats):
        """Take one-copy edits out, closing the stack or the Body's history over each gap."""
        for feat in reversed(feats):
            if feat.TypeId.startswith("PartDesign::"):
                self._remove_after_pattern(feat)
            else:
                self._remove_from_stack(feat)
        if feats:
            self.doc.recompute()

    def _remove_after_pattern(self, feat):
        body = feat.getParentGeoFeatureGroup()
        sketch = feat.Profile[0] if (feat.TypeId in (HOLE, *PIPES, *SPINS) or is_edge_pocket(feat)) and feat.Profile else None
        base = feat.BaseFeature or feat.Base[0]
        for later in body.Group:
            if later != feat and later.TypeId in DRESSUPS and later.Base and later.Base[0] == feat:
                later.Base = (base, list(later.Base[1]))
            if later != feat and getattr(later, "BaseFeature", None) == feat:
                later.BaseFeature = base
        if body.Tip == feat:
            self.set_tip(body, base)
        doomed = [obj for obj in (sketch, feat) if obj is not None]
        for obj in reversed(doomed):
            body.removeObject(obj)
        for obj in doomed:
            self.doc.removeObject(obj.Name)

    def _remove_from_stack(self, feat):
        base = feat.Base
        scope = feat.SSOutsideScope
        for later in outside_features(scope):
            if later != feat and outside_base(later) == feat:
                if later.TypeId == "Part::Compound":
                    later.Links = [base, *later.Links[1:]]
                else:
                    later.Base = base
        doomed = [feat]
        if feat.TypeId in ("Part::Cut", "Part::Fuse"):
            images, tool = [], feat.Tool
            while tool.TypeId == "Part::Mirroring":
                images.insert(0, tool)
                tool = tool.Source
            cutters = tool.Shapes if tool.TypeId == "Part::MultiFuse" else []
            doomed = [p.Base for p in (tool, *cutters) if p.TypeId == "Part::Extrusion"]
            doomed += [p.Source for p in (tool, *cutters) if p.TypeId == "Part::Revolution"]
            doomed += [*cutters, tool, *images, feat]
        if getattr(base, "SSRole", "") == "outside-input" and base.InList == [feat]:
            doomed.insert(0, base)
        # An object removed with its formulas comes back from Undo showing them but no longer following them (1.1.4):
        # cleared first, as a change of its own, they come back live. What others depend on goes first.
        for obj in doomed:
            for path, _ in obj.ExpressionEngine:
                obj.setExpression(path, None)
        for name in [obj.Name for obj in doomed]:
            self.doc.removeObject(name)
        if doomed[0] is not base and not outside_features(scope):
            base.Visibility = True
