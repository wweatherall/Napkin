"""Live links: one home for "this follows that" (William, 2026-12-17; design: docs/proposals/live-links.md).

Auto-discovered `LinkActions`. A live link is a native FreeCAD expression (or, where FreeCAD can't follow, a value
Napkin sets after each edit) that keeps one object's placement or length following another object. Each kind has
one public way to write it here, so a new linked feature (T345 linked values, linked Move) uses these, not a copy.

Kinds moved here so far:
- frame: a placement follows a frame and keeps its offset in it (`follow_frame`, `refollow_frame`,
  `frame_followers`). Outside sketches, cutters and pieces on a row or component instance (A52, A57).
- row slot: a position follows its slot in a native row (`follow_row_slot`, `follow_spacing`). Made-unique copies,
  mirror inputs, solid-tool stencils and Draft Point stations (A55, A56, H377).
- through: a cutter's two lengths follow the picked board's stock extent (`through_limits`, `follow_through`,
  `follow_through_pocket`, `repoint_through`), so an outside cut stays through when the stock changes (I24).
- floor: a cutter's length follows an earlier cutter's floor (`follow_floor`, `follow_pocket_floor`; T59, I26b).
- face: a pull's or cut's end follows another board's face (`tie_to_face`, `tie_plane`, `refresh_face_ties`;
  T334, I40, H600), or a share of the way to it (`SSTieFactor`, `tie_factor`: ÷2 is halfway, T345).

One break rule (William, 2026-12-17): a link that can't be kept becomes a plain number at its last value
(`break_length_link`). A face tie that breaks stops appearing in `pocket_ties`, so the session reports it as
broken and the window plays the crumble (H343). Kinds still written elsewhere are listed in the design note."""
import json
import math

from board_kinds import is_component, row_answers, row_host
from common import NORMAL_TOL, OpError, TOL, V, add_props, unit, vec


class LinkActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    # ---------- frame: a placement follows a frame, keeping its offset ----------
    def follow_frame(self, obj, frame, world_pose):
        """Keep `obj` at `world_pose` in `frame`'s coordinates: Placement = frame (and a component's pose) *
        SSLocalPlacement. `obj` joins the frame's own GeoFeatureGroup."""
        owner = frame.getParentGeoFeatureGroup()
        if owner is not None:
            owner.addObject(obj)
        frame_world = self._parent_placement(frame).multiply(frame.Placement)
        expression = f"{frame.Name}.Placement"
        if is_component(frame) and (pose := self.assembly_pose(frame)) is not None:
            frame_world = frame_world.multiply(pose.Placement)
            expression += f" * {pose.Name}.Placement"
        obj.addProperty("App::PropertyPlacement", "SSLocalPlacement", "Napkin")
        obj.SSLocalPlacement = frame_world.inverse().multiply(world_pose)
        obj.setExpression("Placement", expression + " * SSLocalPlacement")

    @staticmethod
    def refollow_frame(obj, frame):
        """Point an existing frame link at another frame (a row that changed representation), keeping its offset."""
        obj.setExpression("Placement", f"{frame.Name}.Placement * SSLocalPlacement")

    def frame_followers(self, frame):
        """Every object whose placement follows `frame` through a frame link."""
        return [o for o in self.doc.Objects if hasattr(o, "SSLocalPlacement")
                and any(e.startswith(frame.Name + ".Placement") for _, e in o.ExpressionEngine)]

    # ---------- row slot: a position follows its slot in a native row ----------
    def follow_row_slot(self, obj, arr, index, station_name="", extra_offset=None, nudge=0.0):
        """Bind a standalone body (e.g. Made Unique copy) to follow a native row, standing at any angle.
        extra_offset: its place from the slot, in the world; by default the one a repeated group gives its board."""
        host = row_host(arr)
        step = row_answers(arr).step
        turn = host.Placement.Rotation
        entry, part = next(((e, p) for e in self.draft_entries(arr) for p in [*e.get("parts", ()), e]
                            if p.get("id") == getattr(obj, "BodyId", "")), ({}, {}))
        if extra_offset is None and part.get("body_name"):
            board = self.doc.getObject(part["body_name"])
            made_unique = board.TypeId == "Part::Mirroring" and obj.TypeId == "PartDesign::Body"    # not a link to it
            own = self.image_stands(board)[1] if made_unique else board.Placement
            extra_offset = turn.multVec(own.Base)
        extra = V(extra_offset) if extra_offset is not None else V()
        station_name = station_name or entry.get("station", "")
        columns = [turn.multVec(V(*(float(i == k) for i in range(3)))) for k in range(3)]

        def turned(names, c):
            """World component `c` of the row's own vector (names of its x, y, z)."""
            parts = [(round(getattr(column, c), 15), name) for column, name in zip(columns, names)]
            return " + ".join(name if k == 1.0 else f"({k:.17g}) * {name}" for k, name in parts if k) or "0 mm"

        if not hasattr(obj, "SSArrayNudge"):
            add_props(obj, SSArrayNudge=0.0)
        obj.SSArrayNudge = float(nudge)
        if step == "pattern":
            # H377: the unique piece keeps its slot's place in the row's math: holder position + the row's gap x its
            # index + what's left over (a nudge), so a later change of spacing moves it with its slot.
            u = turn.multVec(self.linear_row_axis_local(arr))
            gap_now = self.linear_row_default_gap(arr)
            if str(getattr(arr, "Mode", "Spacing")) in ("Extent", "0"):
                gap = f"({arr.Name}.Occurrences > 1 ? {arr.Name}.Length / ({arr.Name}.Occurrences - 1) : {arr.Name}.Length)"
            else:
                gap = f"{arr.Name}.Offset"
            slot = V(u * (gap_now * index))
            offset = obj.Placement.Base - host.Placement.Base - slot
            for c in "xyz":
                oc = getattr(offset, c)
                uc = getattr(u, c)
                along = f" + ({uc:.17g}) * {gap} * {int(index)}" if abs(uc) > 1e-12 and index else ""
                obj.setExpression(f"Placement.Base.{c}", f"{host.Name}.Placement.Base.{c} + ({oc:.17g}) * 1 mm{along}")
        elif step == "spacing" and station_name:
            for c in "xyz":
                ec = getattr(extra, c)
                suffix = f" + ({ec:.17g}) * 1 mm" if abs(ec) > 1e-12 else ""
                place = turned([f"{station_name}.{C}" for C in "XYZ"], c)
                obj.setExpression(f"Placement.Base.{c}", f"{arr.Name}.Placement.Base.{c} + {place}{suffix}")
        elif step == "interval":
            norm = "sqrt(" + " + ".join(f"({arr.Name}.IntervalX.{a} / 1 mm) ^ 2" for a in "xyz") + ")"
            scale = f"{index} + SSArrayNudge / max({norm}; 1e-12)" if index or abs(nudge) > 1e-12 else "0"
            for c in "xyz":
                ec = getattr(extra, c)
                suffix = f" + ({ec:.17g}) * 1 mm" if abs(ec) > 1e-12 else ""
                gap = turned([f"{arr.Name}.IntervalX.{a}" for a in "xyz"], c)
                obj.setExpression(f"Placement.Base.{c}",
                                  f"{arr.Name}.Placement.Base.{c} + ({gap}) * ({scale}){suffix}")
        else:
            offset = obj.Placement.Base - host.Placement.Base
            for c in "xyz":
                obj.setExpression(f"Placement.Base.{c}", f"{host.Name}.Placement.Base.{c} + ({getattr(offset, c):.17g}) * 1 mm")

    @staticmethod
    def follow_spacing(vertex, spacing, index, nudge=0.0):
        """Drive a Point Link Array station Draft Point from the row's upstream IntervalX VarSet."""
        if abs(nudge) > 1e-12 or hasattr(vertex, "SSArrayNudge"):
            if not hasattr(vertex, "SSArrayNudge"):
                add_props(vertex, SSArrayNudge=0.0)
            vertex.SSArrayNudge = float(nudge)
            norm = "sqrt(" + " + ".join(f"({spacing.Name}.IntervalX.{a} / 1 mm) ^ 2" for a in "xyz") + ")"
            scale = f"{index} + SSArrayNudge / max({norm}; 1e-12)"
        else:
            scale = str(index)
        for c, C in zip("xyz", "XYZ"):
            vertex.setExpression(C, f"{spacing.Name}.IntervalX.{c} * ({scale})")

    # ---------- through: a cutter's lengths follow the picked board's stock ----------
    def through_limits(self, target, direction, depth, reverse=0):
        """Grow the cutter with the picked board's upstream stock in its own axes."""
        _, frame = self.edit_frame(target)
        local = unit(frame.dir(direction))
        axis = self._axis_of(local)
        if axis is None:
            return
        ref = self.board(target)
        if ref.is_pattern_station:
            upstream = target.arr.BaseFeature
            reference = f"{target.arr.Name}.BaseFeature"
        else:
            definition = ref.definition
            upstream = definition.Tip
            reference = f"{definition.Name}.Tip"
        coordinate = "XYZ"[axis]
        far, near = ("Max", "Min") if local[axis] > 0 else ("Min", "Max")
        sign = 1 if local[axis] > 0 else -1
        limits = []
        for side, initial, sense in ((far, depth, sign), (near, reverse, -sign)):
            edge = coordinate + side
            offset = initial - sense * getattr(upstream.Shape.BoundBox, edge)
            extent = f"{reference}.Shape.BoundBox.{edge}"
            limits.append(f"max(0; {offset!r} + ({sense}) * {extent}) * 1 mm")
        return limits

    def follow_through(self, tool, target, direction, depth, reverse=0):
        """A Part::Extrusion cutter that stays through `target`'s stock (SSThrough)."""
        limits = self.through_limits(target, direction, depth, reverse)
        if limits:
            tool.setExpression("LengthFwd", limits[0])
            tool.setExpression("LengthRev", limits[1])
        add_props(tool, SSThrough=True)

    def follow_through_pocket(self, feat, target, direction, depth):
        """A PartDesign::Pocket after a row's pattern (A57) that stays through `target`'s stock on both sides."""
        add_props(feat, SSThrough=True)
        limits = self.through_limits(target, direction, depth)
        if limits:
            feat.SideType = "Two sides"
            feat.setExpression("Length", limits[0])
            feat.setExpression("Length2", limits[1])

    @staticmethod
    def repoint_through(dependents, pattern_name, body):
        """Point row conversion leaves the stock and its outside through expressions live."""
        prefix = f"{pattern_name}.BaseFeature."
        for feature in dependents:
            if feature.TypeId == "Part::Cut":
                for prop, expression in feature.Tool.ExpressionEngine:
                    if prefix in expression:
                        feature.Tool.setExpression(prop, expression.replace(prefix, f"{body.Name}.Tip."))

    # ---------- floor: a cutter's length follows an earlier cutter's floor ----------
    @staticmethod
    def follow_floor(tool, floor, depth):
        """A Part::Extrusion cutter that ends on `floor`'s floor: its LengthFwd is the floor's plus what it was
        deeper when made."""
        offset = depth - floor.LengthFwd.Value
        tool.setExpression("LengthFwd", f"{floor.Name}.LengthFwd + ({offset!r}) * 1 mm")

    @staticmethod
    def follow_pocket_floor(pock, sk, floor_feat, direction):
        """A PartDesign::Pocket made up to another pocket's floor (T59, I26b): its Length follows the floor pocket's depth."""
        u = unit(direction)
        fsk = floor_feat.Profile[0]
        offsets = [f"({u[i]!r}) * ({fsk.Name}.Placement.Base.{axis} - {sk.Name}.Placement.Base.{axis})"
                   for i, axis in enumerate("xyz") if abs(u[i]) > 1e-9]
        expr = " + ".join([f"{floor_feat.Name}.Length", *offsets])
        pock.setExpression("Length", expr)

    # ---------- face: a pull's or cut's end follows another board's face (T334) ----------
    @staticmethod
    def tie_factor(to_face):
        """The share of the way to the tied face a pull or cut goes (T345: typed ÷2 is 0.5). 1 when the op names none.
        A share needs the board whose face it is (`to_face.body`): an end tied to its own board's floor (T59) has no
        share. Any share but 0 works, as the arithmetic says (William, T345 PR #10): ÷0.5 (2) ends twice as far, past
        the face; ÷-2 (-0.5) goes half the way the other way, so a pull toward the face becomes a cut away from it.
        The feature itself (Pad or Pocket, its direction) carries which way; the tie keeps the signed share."""
        if not to_face or to_face.get("factor") is None:
            return 1.0
        factor = float(to_face["factor"])
        if not math.isfinite(factor) or factor == 0.0:
            raise OpError("A share of the way to a face can't be divided by 0")
        if factor != 1.0 and not to_face.get("body"):
            raise OpError("A share of the way to a face needs the board whose face it is")
        return factor

    @staticmethod
    def share_expression(expression, factor):
        """A tied Length expression: the way to the face, times the share (T345), never below FreeCAD's minimum."""
        if factor == 1.0:
            return f"max(0.000001 mm; {expression})"
        return f"max(0.000001 mm; ({expression}) * {abs(factor)!r})"   # the feature's own direction carries the sign

    @staticmethod
    def tie_to_face(feat, source_id, stop, to_face, d):
        """Bind a new Pad's or Pocket's end to the face it was pulled to (T334, I40): the one place a tie is written.
        Stored target-local (SSTieNormal, SSTiePoint) so it survives the target moving, resizing and recomputing;
        where FreeCAD can follow the plane natively (plain stock) the Length is an expression; on any other target
        (a pocketed, joined or mirrored board) Napkin sets the Length after each edit (`refresh_face_ties`).
        `d` is the length already shared (T345): `SSTieFactor` of the way to the face, so ÷2 stays halfway."""
        import plane_fit
        board, expression = stop
        factor = LinkActions.tie_factor(to_face)
        local_point, local_normal = plane_fit._target_local_plane(board, vec(to_face["point"]), vec(to_face["normal"]))
        add_props(feat, SSTieSource=source_id, SSTiedBoard=board.BodyId, SSTieNormal=local_normal,
                  SSTiePoint=local_point, SSTieFactor=factor)
        if not hasattr(feat, "SSTiedTo"):
            add_props(feat, SSTiedTo="")
        feat.addProperty("App::PropertyLength", "SSTieLength", "Napkin")
        feat.SSTieLength = abs(d)
        if expression is not None:
            feat.setExpression("Length", LinkActions.share_expression(expression, factor))

    @staticmethod
    def tie_plane(target, feat, start, direction):
        """The one face plane of `target` a tied Pad or Pocket ends on: the parallel planar face nearest the stored
        target-local point (`SSTiePoint`), so another face with the same normal (a step, a pocket floor, faces that
        swap order after a recompute) is never taken instead. Files from before H600 have no point: the face nearest
        the end's last length is taken. None when no face of `target` faces that way any more."""
        import plane_fit
        frame = plane_fit._target_frame(target)
        local_point = getattr(feat, "SSTiePoint", None)
        if local_point is not None:
            want_pt, wanted = plane_fit._frame_to_world(frame, local_point, feat.SSTieNormal)
        else:
            _, wanted = plane_fit._frame_to_world(frame, V(), feat.SSTieNormal)
            want_pt = start + direction * feat.SSTieLength.Value
        planes = [(pt, n) for pt, n in plane_fit.planar_faces(target) if n.dot(wanted) >= NORMAL_TOL]
        if not planes:
            return None
        return min(planes, key=lambda plane: abs((plane[0] - want_pt).dot(plane[1])))

    def let_go_of_face(self, feat, target, why=""):
        """H714 (I77, I125): a tie whose face is behind its end, or gone (H817), keeps the length it had and says so;
        the edit goes on. The plain number is the feature's current Length (a stale expression value is not trusted)."""
        value = feat.Length.Value
        self.break_length_link(feat, value)
        if hasattr(feat, "SSTieLength"):
            feat.SSTieLength = value
        owner = feat.getParentGeoFeatureGroup()
        name = getattr(owner, "Label", None) or feat.Label
        self.add_status_note(f"{name}'s end let go of {target.Label}" + (f": {why}" if why else ""))

    @staticmethod
    def _behind_a_trim(feat, source):
        """Where a step stands in the world when a Trim from before H784 put a new Body in its board's place: the step
        stays in the old, hidden Body, and the new one starts at the origin with that Body's shape in it. None when
        the step is in the board itself."""
        import plane_fit
        body = feat.getParentGeoFeatureGroup()
        if source is None or body is None or body is source or getattr(body, "SSRole", "") != "deleted" \
                or getattr(source, "TypeId", "") != "PartDesign::Body" or getattr(body, "BodyId", "") != source.BodyId \
                or getattr(source, "BaseFeature", None) is None:
            return None
        return plane_fit._def(source)[1].multiply(body.Placement)

    def ties_read_again(self, bid, was, now):
        """Board `bid`'s own frame changed though it stands where it stood (a mirrored copy made a board of its own):
        the faces that others' ends are tied to, kept in that frame, are written in the new one."""
        def turn(point, normal):
            return now.pt(was.back().pt(point)), now.dir(was.back().dir(normal))

        for feat in self.doc.Objects:
            for board, point, normal in (("SSTiedBoard", "SSTiePoint", "SSTieNormal"),
                                         ("SSTargetId", "SSTargetPoint", "SSTargetNormal")):
                if getattr(feat, board, "") == bid and hasattr(feat, point) and hasattr(feat, normal):
                    at, facing = turn(getattr(feat, point), getattr(feat, normal))
                    setattr(feat, point, at)
                    setattr(feat, normal, facing)
            if getattr(feat, "SSTies", ""):
                data = json.loads(feat.SSTies)
                for tie in data.get("ties", []):
                    if tie["target"] == bid:
                        at, facing = turn(tie["point"], tie["normal"])
                        tie.update(point=list(at), normal=list(facing))
                feat.SSTies = json.dumps(data, sort_keys=True)

    def _tied_ends(self):
        """Each tied Pad or Pocket with where it stands: (feature, target, source, factor, start, toward, behind);
        start and toward are None when its target or source can't be read."""
        import plane_fit
        # Only a native Pocket or Pad carries a tie: FreeCAD finds them by type, cheaper than every object (H468).
        tied = [o for kind in ("PartDesign::Pocket", "PartDesign::Pad") for o in self.doc.findObjects(Type=kind)
                if getattr(o, "SSTiedBoard", "")]
        if not tied:
            return
        bodies = self.bodies()
        for pocket in tied:
            target, source = bodies.get(pocket.SSTiedBoard), bodies.get(pocket.SSTieSource)
            factor = float(getattr(pocket, "SSTieFactor", 1.0) or 1.0)
            _, source_placement = plane_fit._def(source)
            behind = self._behind_a_trim(pocket, source)
            if behind is not None:
                source_placement = behind
            start = toward = None
            if target is not None and source_placement is not None:
                profile, local_dir = self._pd_end_dir(pocket)
                direction = source_placement.Rotation.multVec(local_dir)
                toward = direction if factor > 0 else -direction   # ÷-2: the end goes away from the face (T345)
                start = source_placement.multVec(profile.Placement.Base)
            yield pocket, target, source, factor, start, toward, behind

    def _feature_planes(self, target):
        """Where `target`'s own Pads and Pockets of one plain length start and end, in its frame: name ->
        (start point, end point, unit direction). A face that is one of these is followed by that step (H817)."""
        import plane_fit
        dfn, _ = plane_fit._def(target)
        if dfn is None or getattr(dfn, "TypeId", "") != "PartDesign::Body":
            return {}
        out = {}
        for feat in dfn.Group:
            if feat.TypeId not in ("PartDesign::Pad", "PartDesign::Pocket") or getattr(feat, "Type", "") != "Length" \
                    or getattr(feat, "Midplane", False):
                continue
            sketch, local_dir = self._pd_end_dir(feat)
            if sketch is None:
                continue
            at = sketch.Placement.Base
            out[feat.Name] = (at, at + local_dir * feat.Length.Value, local_dir)
        return out

    def face_tie_references(self):
        """Before an action (I26b, I40, H817): for each tied end whose face is where one of its target's own steps
        starts or ends, that step, so the end follows the step and not whichever face looks the same way afterwards:
        feature name -> (step name or None, the face's plane in the target's frame, the target's steps then)."""
        import plane_fit
        refs = {}
        for pocket, target, _, _, start, toward, _ in self._tied_ends():
            if start is None:
                continue
            plane = self.tie_plane(target, pocket, start, toward)
            if plane is None:
                continue
            frame = plane_fit._target_frame(target)
            point, normal = frame.pt(plane[0]), frame.dir(plane[1])
            steps = self._feature_planes(target)
            refs[pocket.Name] = (next((name for name, (a, b, d) in steps.items() if abs(d.dot(normal)) > 0.9999
                                       and any(abs((p - point).dot(normal)) <= TOL for p in (a, b))), None),
                                 (point, normal), set(steps))
        return refs

    def _followed_plane(self, target, pocket, start, toward, ref):
        """The face plane a tied end goes to now: (plane or None, gone). With a reference taken before the action
        whose face was one of the target's steps, that step's plane, or a new step pushed from it (the face pushed
        out or in); with nothing left there the face was cut away (gone). Otherwise `tie_plane`'s nearest face."""
        import plane_fit
        if ref is None or ref[0] is None:
            return self.tie_plane(target, pocket, start, toward), False
        name, (point, normal), before = ref
        steps = self._feature_planes(target)
        frame = plane_fit._target_frame(target)
        wanted = []
        if name in steps:
            a, b, d = steps[name]
            old_side = min((a, b), key=lambda p: abs((p - point).dot(normal)))
            wanted.append(old_side)
            point = point + normal * (old_side - point).dot(normal)     # the step itself may have grown or shrunk
        wanted += [b for step, (a, b, d) in steps.items() if step not in before and abs(d.dot(normal)) > 0.9999
                   and abs((a - point).dot(normal)) <= TOL]                 # pushed from the face this action
        faces = plane_fit.planar_faces(target)
        for local in wanted:      # the face where it was first: a pull off part of it leaves the end there
            at, world_normal = plane_fit._frame_to_world(frame, local, normal)
            for pt, n in faces:
                if n.dot(world_normal) >= NORMAL_TOL and abs((pt - at).dot(n)) <= TOL:
                    return (pt, n), False
        return None, True

    def refresh_face_ties(self, refs=None):
        """Keep native length expressions on the same plane after a Napkin edit: tied cuts and, since H600, tied
        pulls (T334). The tie lives on the feature: SSTiedBoard, SSTieNormal and SSTiePoint (target-local).
        `refs` (`face_tie_references`, taken before the action) say which step each end's face was; one whose face
        was cut away keeps its length and says so (I26b, I40)."""
        import plane_fit
        changed = []
        for pocket, target, source, factor, start, toward, behind in self._tied_ends():
            expression = None
            if start is not None:
                plane, gone = self._followed_plane(target, pocket, start, toward, (refs or {}).get(pocket.Name))
                if gone:
                    self.let_go_of_face(pocket, target, "its face was cut away")
                    if source is not None:
                        changed.extend(plane_fit.family_bodies(self, source))
                    continue
                if plane is not None:
                    depth = (plane[0] - start).dot(toward)
                    if depth <= TOL:
                        self.let_go_of_face(pocket, target)     # H714: a tie that can't hold lets go, never refuses
                        continue
                    depth *= abs(factor)      # T345: a share of the way (÷2 halfway); 1 for an end on the face
                    if depth <= TOL:
                        self.let_go_of_face(pocket, target)
                        continue
                    if behind is None:
                        expression = plane_fit.parallel_length_expression(source, target, plane, start, toward)
                    if expression is None:
                        # Not plain stock: FreeCAD can't follow the plane itself, so Napkin moves the end (T334).
                        if self._has_expr(pocket, "Length"):
                            pocket.setExpression("Length", None)
                        if abs(pocket.Length.Value - depth) <= 1e-8:
                            continue
                        pocket.Length = depth
                        pocket.SSTieLength = depth
                        if source is not None:
                            changed.extend(plane_fit.family_bodies(self, source))
                        continue
            if expression is None:
                self.break_length_link(pocket, pocket.SSTieLength)
            else:
                previous = pocket.ExpressionEngine
                pocket.setExpression("Length", self.share_expression(expression, factor))
                if abs(depth - pocket.SSTieLength.Value) <= 1e-8 and pocket.ExpressionEngine == previous:
                    continue
                pocket.SSTieLength = depth
            if source is not None:
                changed.extend(plane_fit.family_bodies(self, source))
        return changed

    def turn_tie_round(self, feat, factor):
        """A tied end given a share of the other sign (÷2 to ÷-2 in its Properties cell): the end goes the other way
        from the face by that share, still linked (William, 2026-12-18: "mathematically valid so it should be
        possible"). The same answer as pulling with that share in the first place (`tie_factor`): a separate piece's
        own Pad turns round (Reversed), and a pull on a board becomes a cut, a cut a pull, made from the same profile
        at the same step. The new feature takes over the old one's place, its Napkin marks (SSOp, the tie) and any
        link to it; `refresh_face_ties` then sets its length. Returns the feature that now carries the tie."""
        body = feat.getParentGeoFeatureGroup()
        if feat.TypeId == "PartDesign::Pad" and feat.BaseFeature is None:
            feat.Reversed = not feat.Reversed    # the piece's whole solid: it grows from the drawing the other way
            feat.SSTieFactor = factor
            return feat
        from naming import set_label
        kind = "PartDesign::Pocket" if feat.TypeId == "PartDesign::Pad" else "PartDesign::Pad"
        new = self.doc.addObject(kind, "Pocket" if kind == "PartDesign::Pocket" else "Pad")
        body.insertObject(new, feat, True)
        set_label(new, "Cut" if kind == "PartDesign::Pocket" else "Push")
        new.Profile = feat.Profile
        new.Length = feat.Length
        new.Reversed = feat.Reversed      # same flag, other kind: the end runs the other way (`_pd_end_dir`)
        new.Refine = feat.Refine
        for name in feat.PropertiesList:
            if feat.getGroupOfProperty(name) == "Napkin":
                new.addProperty(feat.getTypeIdOfProperty(name), name, "Napkin", "")
                setattr(new, name, getattr(feat, name))
        new.SSTieFactor = factor
        new.SSTiedTo = feat.SSTiedBoard if kind == "PartDesign::Pocket" else ""   # as `tie_to_face` marks a tied cut
        new.Visibility = feat.Visibility
        old_name, tip = feat.Name, body.Tip == feat
        floor_keys = {old_name, getattr(feat, "SSOp", "") or old_name}   # what a cut down to its floor names (T59)
        for user in [o for o in feat.InList if o not in (body, new)]:
            for name in user.PropertiesList:
                if user.getGroupOfProperty(name) == "Base" and name in ("Label", "Label2"):
                    continue
                value = getattr(user, name, None)
                if value is feat:
                    setattr(user, name, new)
                elif isinstance(value, list) and any(v is feat for v in value):
                    setattr(user, name, [new if v is feat else v for v in value])
                elif isinstance(value, tuple) and value and value[0] is feat:   # a sub-link: (object, sub-names)
                    setattr(user, name, (new,) + tuple(value[1:]))
            for path, text in list(getattr(user, "ExpressionEngine", [])):
                import re
                turned = re.sub(rf"(?<![\w.]){re.escape(old_name)}(?=\.)", new.Name, text)
                if turned == text:
                    continue
                floor_form = rf"\s*{re.escape(old_name)}\.Length(\s*\+\s*\(?[-+0-9.e]+\)?\s*\*\s*\(\s*\w+\.Placement\.Base\.[xyz]\s*-\s*\w+\.Placement\.Base\.[xyz]\s*\))+\s*"   # one offset at least, as it always writes
                if (path == "Length" and user.TypeId == "PartDesign::Pocket"
                        and getattr(user, "SSTiedTo", "") in floor_keys and re.fullmatch(floor_form, text)):
                    # a cut down to this cut's floor (T59), in `follow_pocket_floor`'s own form: the floor is gone, so
                    # it keeps its depth, unlinked; a formula typed there since is renamed like any other
                    self.break_length_link(user, user.Length.Value)
                else:
                    user.setExpression(path, turned)
        if tip:
            body.Tip = new
        for path, _ in list(feat.ExpressionEngine):
            # FreeCAD keeps a removed object for undo, expressions and all, and its `Pad002.Length` binding would
            # write to the next object given that name (challenger, round 1): it goes without them
            feat.setExpression(path, None)
        body.removeObject(feat)
        self.doc.removeObject(old_name)
        return new

    # ---------- the break rule ----------
    @staticmethod
    def break_length_link(feat, value):
        """A Pad's or Pocket's tie that can't be kept becomes a plain number (William, 2026-12-17): its Length
        expression goes, the Length keeps `value`, and the tie marks are cleared."""
        feat.setExpression("Length", None)
        feat.Length = value
        if hasattr(feat, "SSTiedBoard"):
            feat.SSTiedBoard = ""
        if hasattr(feat, "SSTieFactor"):
            feat.SSTieFactor = 1.0
        if hasattr(feat, "SSTiedTo"):
            feat.SSTiedTo = ""

    # ---------- tape: a value follows a tape-measure distance between two points ----------
    # William, 2026-12-17: click a cell in Properties, click the tape measure (the Guide tool, I90, I91), measure; the
    # first measurement goes into that cell as a live link. Each end is its board's placement plus offsets from the
    # board's sizes, so the value follows when either board moves or resizes; an edge gives the parallel distance, as
    # the tape always does. The link is an `App::VarSet` (SSRole "tape-link") holding the measured `Distance` and the
    # typed `Share` (÷2 is 0.5), and the cell's native property gets the expression `Distance * Share`, so the file
    # shows in FreeCAD what the value follows. Napkin re-measures after each edit (`refresh_tape_links`); a link whose
    # end board is gone becomes a plain number and the window plays the crumble (the break rule above).

    TAPE_ROLE = "tape-link"
    TAPE_SNAP_MM = 0.01      # an end this close to a side, the middle or the far side keeps that share of the size

    def tape_box(self, board):
        """(origin, axes, sizes) in world mm: the bounding box of the board's own solid, along its stock's axes where
        it has a stock, else along its definition's own frame. None when it can't be read.

        The axes come from the board's first solid (a resize, a fit or a pulled piece never turns them, so a stored
        end keeps its meaning); the box from the board's own world shape now (a pull or a fit that grows it is
        followed; a row's station is its own piece, not the row's) (challenger rounds 7, 8)."""
        import FreeCAD as App
        import plane_fit
        _, fr = self.board(board).definition_frame()
        world = self.world_shape(board)        # this board alone: a row's station is its own piece, not the row's
        if world is None or world.isNull():
            return None
        frame = self._tape_stock(board)
        if frame is not None:
            _, _, axes, _ = frame
            axes = [unit(V(a)) for a in axes]
            world = world.copy()
            third = axes[0].cross(axes[1])
            flip = third.dot(axes[2]) < 0       # a reversed pad's third axis runs the other way
            m = App.Matrix(axes[0].x, axes[1].x, third.x, 0, axes[0].y, axes[1].y, third.y, 0,
                           axes[0].z, axes[1].z, third.z, 0, 0, 0, 0, 1)
            rot = App.Placement(m)
            world.Placement = rot.inverse().multiply(world.Placement)
            box = world.BoundBox
            lows = [box.XMin, box.YMin, -box.ZMax if flip else box.ZMin]
            origin = axes[0] * lows[0] + axes[1] * lows[1] + axes[2] * lows[2]
            return origin, axes, [box.XLength, box.YLength, box.ZLength]
        box = fr.shape(world).BoundBox         # world -> the definition's own frame, through mirrors
        origin, _ = plane_fit._frame_to_world(fr, V(box.XMin, box.YMin, box.ZMin), V(1, 0, 0))
        zero, _ = plane_fit._frame_to_world(fr, V(), V(1, 0, 0))
        # _frame_to_world maps points through placements; a direction's world vector is point(d) - point(0)
        axes = [unit(plane_fit._frame_to_world(fr, d, V(1, 0, 0))[0] - zero) for d in (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1))]
        return origin, axes, [box.XLength, box.YLength, box.ZLength]

    @staticmethod
    def _tape_stock(board):
        """plane_fit's stock frame for the board's axes: its first solid's, where that is a stock. None for a board with
        no straight stock (a round board, a loft): its definition's own frame is used."""
        import plane_fit
        dfn, _ = plane_fit._def(board)
        root = getattr(dfn, "Tip", None) if dfn is not None else None
        while getattr(root, "BaseFeature", None) is not None:
            root = root.BaseFeature
        if root is None:
            return plane_fit.stock(board)    # a board that isn't a PartDesign body (a plane extruded)
        frame = plane_fit.stock(board, feature=root)
        # a fit keeps the first solid as its stock; a piece pulled off a round board or a loft, fitted or not, is no
        # frame for the board (its sketch's axes would turn the stored ends: challenger rounds 9, 10)
        return frame

    def tape_anchor(self, point, body_id=""):
        """A tape end stored so it follows its board: per axis of the board's box, a share of the size (0 the near
        side, 0.5 the middle, 1 the far side) when the point is on one of those, else a fixed offset in mm from the
        near side (a hole's centre, a point along a long edge). A point on no board stays where it is in the world."""
        p = vec(point)
        board = self.bodies().get(body_id) if body_id else None
        if body_id and board is None:
            raise OpError(f"The tape end is on a board that isn't in the model ({body_id})")
        box = self.tape_box(board) if board is not None else None
        if box is None:
            return {"world": [p.x, p.y, p.z]}
        origin, axes, sizes = box
        spec = []
        for axis, size in zip(axes, sizes):
            t = (p - origin).dot(axis)
            share = next((f for f in (0.0, 0.5, 1.0) if size > TOL and abs(t - f * size) <= self.TAPE_SNAP_MM), None)
            spec.append(["share", share] if share is not None else ["mm", t])
        return dict({"body": body_id, "axes": spec}, **self._tape_stamp(board, axes))

    def _tape_stamp(self, board, axes):
        """What a stored end's shares were read along: the board's definition and the box's axes in the world. An op
        that rebuilds the board (a Solid Tools trim makes a new body) may give other axes, where the stored shares
        would mean other points (challenger round 11); a turn, a spin or a move keeps the definition (round 12)."""
        dfn, _ = self.board(board).definition_frame()
        r = lambda v: [round(float(c), 9) for c in v]
        return {"def": getattr(dfn, "Name", ""), "wax": [r(a) for a in axes]}

    @staticmethod
    def _same_axes(was, now):
        return was is not None and len(was) == len(now) and all(V(*a).dot(V(*b)) >= 1 - 1e-6 for a, b in zip(was, now))

    def tape_point(self, anchor):
        """The world point of a stored tape end now, or None when its board is gone or was rebuilt on other axes."""
        return self._tape_read(anchor)[0]

    def _tape_read(self, anchor):
        """(the end's world point now or None, its stamp now or None)."""
        if "world" in anchor:
            return vec(anchor["world"]), None
        board = self.bodies().get(anchor.get("body", ""))
        box = self.tape_box(board) if board is not None else None
        if box is None:
            return None, None
        origin, axes, sizes = box
        stamp = None
        if "def" in anchor:
            stamp = self._tape_stamp(board, axes)
            # rebuilt as another object: only taken where its axes are where they were (it mustn't turn in place)
            if anchor["def"] != stamp["def"] and not self._same_axes(anchor.get("wax"), stamp["wax"]):
                return None, None  # the board was rebuilt on other axes: the end can't be found again, the link breaks
        p = V(origin)
        for axis, size, (kind, x) in zip(axes, sizes, anchor["axes"]):
            p = p + axis * (float(x) * size if kind == "share" else float(x))
        return p, stamp

    @staticmethod
    def _tape_restamp(link, *reads):
        """Keep each end's stamp current after an op (a turn changes its world axes, a rebuild its definition), so the
        next rebuild is checked against where the board is now."""
        import json
        for prop, (end, stamp) in zip(("SSEndA", "SSEndB"), reads):
            if stamp is not None and any(end.get(k) != v for k, v in stamp.items()):
                setattr(link, prop, json.dumps(dict(end, **stamp)))

    @staticmethod
    def tape_measure(a, b, along):
        """The tape's reading between two world points: straight across, or along a fixed direction (an edge's
        parallel distance, an axis lock), always zero or more, as the tape shows it."""
        if along is not None and V(along).Length > 1e-9:
            return abs((b - a).dot(unit(V(along))))
        return (b - a).Length

    @staticmethod
    def tape_share(text):
        """The share a typed ÷N or /N gives a tape link: 1/N. Any N but 0 (÷0.5 is twice, ÷-2 half the other way);
        None for anything else."""
        import math
        import re
        m = re.fullmatch(r"\s*[÷/]\s*(-?[0-9]*\.?[0-9]+)\s*", str(text))
        if m is None:
            return None
        divisor = float(m.group(1))
        if not math.isfinite(divisor) or divisor == 0.0:
            raise OpError("Divide by any number but 0")
        return 1.0 / divisor

    def tape_links(self):
        return [o for o in self.doc.findObjects(Type="App::VarSet") if getattr(o, "SSRole", "") == self.TAPE_ROLE]

    def tape_link(self, obj, path):
        return next((link for link in self.tape_links()
                     if link.SSTarget == obj.Name and link.SSPath == path), None)

    @staticmethod
    def _tape_ends(link):
        import json
        return json.loads(link.SSEndA), json.loads(link.SSEndB)

    def _tape_reads(self):
        """BodyId -> the boards its tape links and face ties read: what a new link must not loop back through."""
        reads = {}
        for link in self.tape_links():
            for end in self._tape_ends(link):
                if end.get("body"):
                    reads.setdefault(link.SSOwner, set()).add(end["body"])
        for kind in ("PartDesign::Pocket", "PartDesign::Pad"):
            for feat in self.doc.findObjects(Type=kind):
                if getattr(feat, "SSTiedBoard", "") and getattr(feat, "SSTieSource", ""):
                    reads.setdefault(feat.SSTieSource, set()).add(feat.SSTiedBoard)
        return reads

    def _tape_loops(self, owner, ends):
        """True when an end reads the board whose value it would set, directly or through other links."""
        import plane_fit
        board = self.bodies().get(owner)
        family = set(plane_fit.family_bodies(self, board)) if board is not None else {owner}
        family.add(owner)
        reads = self._tape_reads()
        seen, todo = set(), [e["body"] for e in ends if e.get("body")]
        while todo:
            bid = todo.pop()
            if bid in family:
                return True
            if bid in seen:
                continue
            seen.add(bid)
            todo.extend(reads.get(bid, ()))
        return False

    def tape_value(self, tape):
        """What a tape link sets now: the reading between its two ends times its share. The ends come straight from
        the op (world points at the moment of measuring)."""
        factor = float(tape.get("factor", 1.0))
        if factor == 0.0:
            raise OpError("Divide by any number but 0")
        a, b = vec(tape["a"]["point"]), vec(tape["b"]["point"])
        return self.tape_measure(a, b, tape.get("along")) * factor

    def face_tape(self, obj, path, owner, face):
        """H628: a face as a tape reference. It measures from the owner board's own face the cell's size grows from
        (Length: its X, Width: its Y, a pull's Length: its Z; any other cell, the board axis the face looks along) to
        the picked face, along that face's normal, so it follows both boards. `face` is {point, normal, body}. The
        picked face must be flat and square to that size (G10: say which is wrong)."""
        import plane_fit
        board, target = self.bodies().get(owner), self.bodies().get(face.get("body", ""))
        box = self.tape_box(board) if board is not None else None
        if box is None or target is None:
            raise OpError("A face reference needs a board on each side")
        point, normal = vec(face["point"]), unit(vec(face["normal"]))
        if not any(abs((point - pt).dot(n)) <= 0.05 and n.dot(normal) >= NORMAL_TOL
                   for pt, n in plane_fit.planar_faces(target)):
            raise OpError("A face reference needs a flat face: this one is curved")
        origin, axes, sizes = box
        fixed = {"Constraints.Length": 0, "Constraints.Width": 1, "Length": 2}.get(path)
        axis = fixed if fixed is not None else max(range(3), key=lambda i: abs(axes[i].dot(normal)))
        if abs(axes[axis].dot(normal)) < NORMAL_TOL:
            raise OpError("This face isn't square to the size it would measure: pick a face that faces along it")
        share = [0.5, 0.5, 0.5]
        share[axis] = self._fixed_end(obj, path, owner, axis)
        start = V(origin)
        for i in range(3):
            start = start + axes[i] * (sizes[i] * share[i])
        return dict(a=dict(point=[start.x, start.y, start.z], body=owner),
                    b=dict(point=[point.x, point.y, point.z], body=face["body"]),
                    along=[normal.x, normal.y, normal.z], along_body=face["body"], face=True)

    def _fixed_end(self, obj, path, owner, axis):
        """Which end of the owner's box stays put as the size at `obj.path` grows, as a share (0 or 1): grow it 1 mm,
        look, and put it back. However the model moves the board with its size, this sees it."""
        size = _read_plain(obj, path)
        if size is None:
            return 0.0

        def ends():
            origin, axes, sizes = self.tape_box(self.bodies()[owner])
            low = origin.dot(axes[axis])
            return low, low + sizes[axis]

        held = [(p, e) for p, e in obj.ExpressionEngine if p.lstrip(".") == _expr_path(obj, path)]
        before = ends()
        for p, _ in held:
            obj.setExpression(p, None)
        _write_plain(obj, path, size + 1.0)
        self.doc.recompute()
        low, high = (abs(now - was) for now, was in zip(ends(), before))
        _write_plain(obj, path, size)
        for p, e in held:
            obj.setExpression(p, e)
        self.doc.recompute()
        return 1.0 if high < low - 1e-6 else 0.0

    def link_tape(self, obj, path, owner, tape, *, name=None, expression=True):
        """Tie `obj.path` to a tape measurement (William, 2026-12-17). The value is already written (object_properties
        checks and writes it as a typed value); this stores the ends and sets the expression that keeps it live.
        H625: `expression=False` adds a reference the cell's formula will name itself (a token, `name` its VarSet
        name): the cell's value and formula stay as they are, and the tape's own reading is the reference's reading."""
        import json
        import re
        ends = [self.tape_anchor(tape[k]["point"], tape[k].get("body", "")) for k in ("a", "b")]
        if path.startswith("Placement.") and _follows_placement(obj):
            raise OpError("This board's position follows its group: move the group, or measure into another value")
        # a face reference starts on the owner's own face the size it sets never moves: only its far end can loop
        if self._tape_loops(owner, ends[1:] if tape.get("face") else ends):
            raise OpError("This tape link would loop back: it measures the board it sets, or one that follows it")
        if expression:
            for old in self.tape_links_of(obj, path):
                self.doc.removeObject(old.Name)
        elif float(tape.get("factor", 1.0)) != 1.0:
            raise OpError("A share goes after the reference in the formula: type ÷N there")
        if name is not None and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise OpError("A reference needs a plain name")
        if name is not None and self.doc.getObject(name) is not None:
            raise OpError("That reference is already in the model")
        if path == "Constraints.Radius" and _expr_path(obj, path) != path:
            obj.renameConstraint(_radius_index(obj), "Radius")    # a round board's radius gets the name its cell uses
        a, b = (self.tape_point(e) for e in ends)
        distance = self.tape_measure(a, b, tape.get("along"))
        along, along_body = self._tape_along_spec(tape.get("along"), tape.get("along_body", ""))
        link = self.doc.addObject("App::VarSet", name or "TapeLink")
        link.Label = f"Tape link: {obj.Label} {path}"
        add_props(link, SSRole=self.TAPE_ROLE, SSTarget=obj.Name, SSPath=path, SSOwner=owner,
                  SSEndA=json.dumps(ends[0]), SSEndB=json.dumps(ends[1]), SSAlong=along, SSAlongBody=along_body,
                  Share=float(tape.get("factor", 1.0)), SSFace=bool(tape.get("face", False)))
        link.addProperty("App::PropertyLength", "Distance", "Napkin")
        link.Distance = distance
        if expression:
            obj.setExpression(_expr_path(obj, path), f"{link.Name}.Distance * {link.Name}.Share")
        return link

    def _tape_along_spec(self, along, body_id):
        """An edge's parallel or a face's normal turns with the board it was taken on (`along_body`): stored as its
        components on that board's axes. An axis lock, or a direction with no board, stays a fixed world direction."""
        if not along or V(*along).Length <= 1e-9:
            return V(), ""
        d = unit(vec(along))
        board = self.bodies().get(body_id) if body_id else None
        if body_id and board is None:
            raise OpError(f"The tape's direction is on a board that isn't in the model ({body_id})")
        box = self.tape_box(board) if board is not None else None
        if box is None:
            return d, ""
        return V(*(d.dot(axis) for axis in box[1])), body_id

    def _tape_along(self, link):
        """The direction a link reads along now, or None for a straight reading."""
        if link.SSAlong.Length <= 1e-9:
            return None
        body = getattr(link, "SSAlongBody", "")
        if not body:
            return link.SSAlong
        board = self.bodies().get(body)
        box = self.tape_box(board) if board is not None else None
        if box is None:
            return None
        c = link.SSAlong
        return box[1][0] * c.x + box[1][1] * c.y + box[1][2] * c.z

    def lift_tape_links(self, op):
        """Before a tool's op (anything but a Properties edit) on a board that sets a tape-linked value: take those
        tape expressions off, so the tool sees plain values (a pull resizes the board instead of adding a piece on the
        end, a move isn't undone by the expression). `settle_tape_links` puts back the ones the tool left alone."""
        links = self.tape_links()
        if not links:
            return []
        named, reach = self._op_reach(op)
        bodies = self.bodies()
        held, formulas = [], {}
        for link in links:
            obj = self.doc.getObject(link.SSTarget)
            if obj is None:
                continue
            owner = bodies.get(link.SSOwner)
            if link.SSOwner not in named and obj.Name not in reach and (owner is None or owner.Name not in reach):
                continue
            # a board's own position (not a sketch's inside it) goes with whatever places the board after the op
            placed = link.SSPath.startswith("Placement.") and owner is not None and owner.Name == obj.Name
            cell = (obj.Name, link.SSPath)
            if cell not in formulas:     # the formula as it stood: a cell with several references holds one formula
                formulas[cell] = self.cell_expression(obj, link.SSPath)
            held.append((link.Name, obj.Name, link.SSPath, _read_plain(obj, link.SSPath), placed, formulas[cell]))
            obj.setExpression(_expr_path(obj, link.SSPath), None)
        return held

    def _op_reach(self, op):
        """The ids an op names, and the names of every object those reach: a board's own sketches (shared by its
        linked copies, so pulling a copy reaches the sketch a link sets), an assembly's members, a row's boards."""
        named = _op_strings(op)
        roots = []
        bodies, assemblies = self.bodies(), self.assemblies()
        for s in named:
            if s in bodies:
                roots.append(bodies[s])
            if s in assemblies:
                roots.append(assemblies[s])
                roots.extend(self.assembly_members(assemblies[s]))
        roots.extend(o for o in self.doc.Objects if getattr(o, "SSSource", None) in named)
        reach = set()
        for root in roots:
            reach.add(root.Name)
            arr = getattr(root, "arr", None)
            # a row's board is an adapter over its row object; the row's first board places the whole row
            for real in (root, arr, row_host(arr) if arr is not None else None):
                if real is not None and hasattr(real, "OutListRecursive"):
                    reach.add(real.Name)
                    reach.update(o.Name for o in real.OutListRecursive)
        return named, reach

    def settle_tape_links(self, held, restore_all=False):
        """After the tool's op: a value the tool changed itself keeps the tool's number and the links break, as typing a
        number does (the window crumbles them); every other cell goes back on, with its formula (H625: a cell with
        several references keeps them all, a reference the op removed breaks alone)."""
        cells, dead = {}, {}
        for link_name, obj_name, path, before, placed, formula in held:
            link, obj = self.doc.getObject(link_name), self.doc.getObject(obj_name)
            if link is None:
                continue
            if not restore_all and placed:
                # a copy makes the board a placed instance; make unique swaps the instance for a body of its own:
                # the position link goes with whatever places the board now
                board = self.bodies().get(link.SSOwner)
                if board is not None and hasattr(board, "setExpression") and _read_plain(board, path) is not None:
                    link.SSTarget, obj = board.Name, board
            if obj is not None and not restore_all:
                obj = self._tape_reseat(link, obj)
            if obj is None:
                # what it set is gone (a row made from a copy replaces the copy's instance), or no single object fits
                # (a copy with two sketches like it): the link breaks, and the window crumbles it
                if not restore_all:
                    dead[link.Name] = self.tape_link_value(link)
                    self.doc.removeObject(link.Name)
                continue
            cell = cells.setdefault((obj.Name, _expr_path(obj, path)), dict(obj=obj, path=path, before=before,
                                                                            formula=formula, links=[]))
            cell["links"].append(link)
        for cell in cells.values():
            obj, path = cell["obj"], cell["path"]
            links = cell["links"]
            if not restore_all and _has_expression(obj, _expr_path(obj, path)):
                # the tool gave the value a formula of its own (grouping makes a position follow the group): the
                # tool's formula stays and the links break
                for link in links:
                    self.doc.removeObject(link.Name)
                continue
            now, before = _read_plain(obj, path), cell["before"]
            single = len(links) == 1 and cell["formula"] in (None, self._single_tape_text(links[0]))
            if single:
                moved_with = now is not None and before is not None and \
                    abs(now - self._tape_reading(links[0]) * float(links[0].Share)) <= 1e-6
            else:
                moved_with = False
            kept = restore_all or now is None or before is None or abs(now - before) <= 1e-7 or moved_with
            if not kept:
                for link in links:
                    self.doc.removeObject(link.Name)
                continue
            text = cell["formula"] or self._single_tape_text(links[0])
            for name, value in dead.items():
                text = _replace_tape_token(text, name, value)
            if self.referenced_tape_names(text):
                obj.setExpression(_expr_path(obj, path), text)
            else:
                value = self._evaluate_length(obj, text)
                obj.setExpression(_expr_path(obj, path), None)
                _write_plain(obj, path, value)

    def _tape_reading(self, link):
        """What a link reads with its ends where they are now (nan when an end is gone)."""
        a_end, b_end = self._tape_ends(link)
        a, b = self.tape_point(a_end), self.tape_point(b_end)
        if a is None or b is None:
            return float("nan")
        return self.tape_measure(a, b, self._tape_along(link))

    def _tape_reseat(self, link, obj):
        """The object a link sets, after an op that may have split boards apart. Make unique gives the board its own
        copies of what it shared: the link goes with the board, onto its own copy. Deleting the board while a copy
        still uses the object hands the link to that copy. None when nothing fits (the link then stays off)."""
        import object_properties
        bodies = self.bodies()
        if link.SSOwner in bodies:
            objs = object_properties.related(self, link.SSOwner)
            if any(o.Name == obj.Name for o in objs):
                return obj
            fits = [o for o in objs if o.TypeId == obj.TypeId and _read_plain(o, link.SSPath) is not None]
            if len(fits) > 1:   # make unique copies each sketch: keep the one in the old one's place in its body
                fits = [o for o in fits if _stem(o.Label) == _stem(obj.Label)] or fits
            if len(fits) != 1:
                return None
            link.SSTarget = fits[0].Name
            return fits[0]
        for bid in bodies:
            if any(o.Name == obj.Name for o in object_properties.related(self, bid)):
                link.SSOwner = bid
                return obj
        return obj

    def unlink_tape(self, link):
        """The break rule for a tape link (H625, per reference): a reference the cell's formula names breaks alone, its
        place in the formula taking the number it reads now while the other references stay live; a cell with no
        reference left becomes a plain number. A link the formula doesn't name just goes."""
        obj = self.doc.getObject(link.SSTarget)
        text = self.cell_expression(obj, link.SSPath) if obj is not None else None
        if obj is not None and text is not None and link.Name in self.referenced_tape_names(text):
            if text.strip() == self._single_tape_text(link):
                value = self.tape_link_value(link)
                obj.setExpression(_expr_path(obj, link.SSPath), None)
                _write_plain(obj, link.SSPath, value)
            else:
                text = _replace_tape_token(text, link.Name, self.tape_link_value(link))
                if self.referenced_tape_names(text):
                    obj.setExpression(_expr_path(obj, link.SSPath), text)
                else:
                    value = self._evaluate_length(obj, text)
                    obj.setExpression(_expr_path(obj, link.SSPath), None)
                    _write_plain(obj, link.SSPath, value)
        self.doc.removeObject(link.Name)

    @staticmethod
    def _single_tape_text(link):
        return f"{link.Name}.Distance * {link.Name}.Share"

    def tape_links_of(self, obj, path):
        """Every tape reference a cell holds (H625: a cell can hold several, with maths between them)."""
        return [link for link in self.tape_links() if link.SSTarget == obj.Name and link.SSPath == path]

    def cell_expression(self, obj, path):
        """The formula a native length cell holds now, or None for a plain value."""
        want = _expr_path(obj, path)
        for p, e in getattr(obj, "ExpressionEngine", []) or []:
            if p.lstrip(".") == want:
                return e
        return None

    def referenced_tape_names(self, text):
        """Names of the tape references (VarSets) a formula names."""
        import re
        return {link.Name for link in self.tape_links()
                if re.search(rf"(?<![A-Za-z0-9_]){re.escape(link.Name)}\.", text or "")}

    def drop_unreferenced_tape_links(self, obj, path):
        """A cell's tape references its formula no longer names (a token the user deleted) go with it."""
        text = self.cell_expression(obj, path) or ""
        named = self.referenced_tape_names(text)
        for link in self.tape_links_of(obj, path):
            if link.Name not in named:
                self.doc.removeObject(link.Name)

    @staticmethod
    def _evaluate_length(obj, text):
        q = obj.evalExpression(text)
        return float(getattr(q, "Value", q))

    @staticmethod
    def tape_link_value(link):
        return float(link.Distance.Value) * float(link.Share)

    def _check_tape_value(self, link, value):
        if not link.SSPath.startswith("Placement") and value <= TOL:
            obj = self.doc.getObject(link.SSTarget)
            what = f"{obj.Label} {link.SSPath}" if obj is not None else link.SSPath
            raise OpError(f"The tape link would make {what} zero or less: a size has to stay above 0")

    def set_tape_share(self, link, factor):
        value = float(link.Distance.Value) * factor
        old = link.Share
        link.Share = factor
        try:
            self._check_tape_value(link, value)
        except OpError:
            link.Share = old
            raise

    def refresh_tape_links(self):
        """Re-measure every tape link after an edit: its ends follow their boards, so the value follows when either
        board moves or resizes. A link whose end board is gone becomes a plain number (the break rule); one whose
        cell is gone goes with it. Returns the boards whose values changed."""
        import plane_fit
        changed = []
        links = self.tape_links()
        if not links:
            return changed
        for _ in range(len(links) + 2):  # a link may read a board another link just changed: one level a pass
            moved = False
            for link in self.tape_links():
                obj = self.doc.getObject(link.SSTarget)
                if obj is None:
                    self.doc.removeObject(link.Name)
                    continue
                a_end, b_end = self._tape_ends(link)
                (a, stamp_a), (b, stamp_b) = self._tape_read(a_end), self._tape_read(b_end)
                owner = self.bodies().get(link.SSOwner)
                gone = getattr(link, "SSAlongBody", "") and link.SSAlong.Length > 1e-9 and self._tape_along(link) is None
                if a is None or b is None or gone:   # an end, or the board its direction turns with, is gone
                    self.unlink_tape(link)
                    if owner is not None:
                        changed.extend(plane_fit.family_bodies(self, owner))
                    continue
                self._tape_restamp(link, (a_end, stamp_a), (b_end, stamp_b))
                distance = self.tape_measure(a, b, self._tape_along(link))
                if abs(distance - link.Distance.Value) <= 1e-7:
                    continue
                self._check_tape_value(link, distance * float(link.Share))
                link.Distance = distance
                moved = True
                if owner is not None:
                    changed.extend(plane_fit.family_bodies(self, owner))
            if not moved:
                break
            self.doc.recompute()
        else:
            raise OpError("These tape links keep changing each other: one of them measures what another sets")
        return list(dict.fromkeys(changed))

    def tape_ties(self, bodies=None):
        """Live tape links as ties (H343): the window draws the chain where the tape was and crumbles it on a break."""
        out = []
        r3 = lambda v: [round(float(v.x), 6) + 0.0, round(float(v.y), 6) + 0.0, round(float(v.z), 6) + 0.0]
        bodies = self.bodies() if bodies is None else bodies
        for link in self.tape_links():
            if link.SSOwner not in bodies:
                continue
            a_end, b_end = self._tape_ends(link)
            a, b = self.tape_point(a_end), self.tape_point(b_end)
            if a is None or b is None:
                continue
            span = b - a
            normal = unit(span) if span.Length > 1e-9 else V(0, 0, 1)
            out.append({"id": self._tape_tie_id(link), "kind": "tape", "board": link.SSOwner,
                        "label": f"the tape, {self._tape_label(link)}", "part": self._tape_part(link),
                        "point": r3((a + b) * 0.5), "normal": r3(normal),
                        "target_board": b_end.get("body", "") or a_end.get("body", ""),
                        "target_face": {"point": r3(b), "normal": r3(normal)}})
        return out

    def untie_tapes(self, bid, which=""):
        """Untie on a value a tape sets: it keeps the number it reads now. Whether any did."""
        links = [link for link in self.tape_links() if link.SSOwner == bid and which in ("", self._tape_tie_id(link))]
        for link in links:
            self.unlink_tape(link)
        return bool(links)

    @staticmethod
    def _tape_tie_id(link):
        return f"tape:{link.SSOwner}:{link.Name}"

    def _tape_label(self, link):
        """The boards a tape runs between, by name."""
        bodies = self.bodies()
        ends = [bodies.get(end.get("body", "")) for end in self._tape_ends(link)]
        return " to ".join(board.Label if board is not None else "a point" for board in ends)

    @staticmethod
    def _tape_part(link):
        """The value a tape sets, in words: `Width`, `X position`."""
        name = link.SSPath.split(".")[-1]
        return f"{name.upper()} position" if name in ("x", "y", "z") else name

    def tape_summary(self, objects):
        """What Properties shows for each tape-linked value of `objects` (the cells it draws itself, like a
        rectangular board's sizes and position, read this; the values sections get `link` on the field)."""
        names = {o.Name for o in objects}
        return [self.tape_cell(link) for link in self.tape_links() if link.SSTarget in names]

    def tape_cell(self, link):
        factor = float(link.Share)
        points = [self.tape_point(end) for end in self._tape_ends(link)]
        ends = [[round(float(pt.x), 6) + 0.0, round(float(pt.y), 6) + 0.0, round(float(pt.z), 6) + 0.0] for pt in points] if all(pt is not None for pt in points) else []
        face = None
        if getattr(link, "SSFace", False) and ends:
            along = self._tape_along(link)
            if along is not None:
                n = unit(V(along))
                face = dict(point=ends[1], normal=[round(float(n.x), 6) + 0.0, round(float(n.y), 6) + 0.0, round(float(n.z), 6) + 0.0])
        return dict(kind="tape", ends=ends, face_lit=face, object=link.SSTarget, property=link.SSPath, label=self._tape_label(link), face="tape",
                    factor=factor, divisor=round(1.0 / factor, 9), distance_mm=float(link.Distance.Value),
                    can_share=True, reference=link.Name)


def _replace_tape_token(text, name, value):
    """A formula with one tape reference broken (H625): `Name.Distance` takes its last reading as a number of mm,
    `Name.Share` (its share, already in the number) becomes 1, so the rest of the formula keeps its arithmetic."""
    import re
    token = re.escape(name)
    text = re.sub(rf"(?<![A-Za-z0-9_.]){token}\.Distance(?![A-Za-z0-9_])", f"({float(value)!r} mm)", text)
    return re.sub(rf"(?<![A-Za-z0-9_.]){token}\.Share(?![A-Za-z0-9_])", "1", text)


def _op_strings(op):
    """Every string in an op (its board ids among them): which boards an op may change."""
    out, todo = set(), [op]
    while todo:
        item = todo.pop()
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict):
            todo.extend(dict.values(item))   # a scan for ids, not a read of the op's fields (field_audit)
        elif isinstance(item, (list, tuple)):
            todo.extend(item)
    return out


def _follows_placement(obj):
    """True when the object's position follows something else (a board in a group follows the group's pose)."""
    return any(p.lstrip(".").startswith("Placement") and ("SSAssemblyOffset" in e or p.lstrip(".") == "Placement")
               for p, e in getattr(obj, "ExpressionEngine", []) or [])


def _has_expression(obj, path):
    return any(p.lstrip(".") == path for p, _ in getattr(obj, "ExpressionEngine", []) or [])


def _stem(label):
    """A label without the number FreeCAD adds to a copy's (Sketch001 -> Sketch)."""
    import re
    return re.sub(r"\d+$", "", str(label))


def _radius_index(obj):
    return next((i for i, c in enumerate(getattr(obj, "Constraints", []) or []) if c.Type == "Radius"), None)


def _expr_path(obj, path):
    """The path FreeCAD's expressions use for a Properties path: a round board's radius has no constraint name, so
    it goes by its index."""
    if path == "Constraints.Radius" and getattr(obj, "TypeId", "") == "Sketcher::SketchObject":
        if not any(c.Name == "Radius" for c in obj.Constraints):
            index = _radius_index(obj)
            if index is not None:
                return f"Constraints[{index}]"
    return path


def _read_plain(obj, path):
    """The number at a native property path (the reverse of `_write_plain`), or None when it can't be read."""
    parts = path.split(".")
    try:
        if parts[0] == "Constraints" and len(parts) == 2:
            named = _expr_path(obj, path)
            if named != path:
                return float(obj.Constraints[int(named[len("Constraints["):-1])].Value)
            return float(obj.getDatum(parts[1]).Value)
        value = obj
        for part in parts:
            value = getattr(value, part)
        return float(getattr(value, "Value", value))
    except Exception:
        return None


def _write_plain(obj, path, value):
    """Write a plain number to a native property path the way Properties does (a constraint's datum, a placement's
    coordinate, a length)."""
    import FreeCAD as App
    parts = path.split(".")
    if parts[0] == "Constraints" and len(parts) == 2:
        index = next((i for i, c in enumerate(obj.Constraints) if c.Name == parts[1]), None)
        if index is None and parts[1] == "Radius":
            index = _radius_index(obj)
        if index is not None:
            obj.setDatum(index, App.Units.Quantity(f"{value} mm"))
        return
    if len(parts) == 1:
        setattr(obj, path, value)
    elif len(parts) == 3:
        place = getattr(obj, parts[0])
        base = place.Base
        setattr(base, parts[2], value)
        place.Base = base
        setattr(obj, parts[0], place)
    else:
        holder = getattr(obj, parts[0])
        setattr(holder, parts[1], value)
        setattr(obj, parts[0], holder)
