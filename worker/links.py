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
        """Bind a standalone body (e.g. Made Unique copy) to follow a native row."""
        host = row_host(arr)
        step = row_answers(arr).step
        rot_id = host.Placement.Rotation.isIdentity(1e-9)
        extra = V(extra_offset) if extra_offset is not None else V()
        if not hasattr(obj, "SSArrayNudge"):
            add_props(obj, SSArrayNudge=0.0)
        obj.SSArrayNudge = float(nudge)
        if step == "pattern" and rot_id:
            # H377: the unique piece keeps its slot's place in the row's math: holder position + the row's gap x its
            # index + what's left over (a nudge), so a later change of spacing moves it with its slot.
            u = self.linear_row_axis_local(arr)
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
        elif step == "spacing" and station_name and rot_id:
            for c, C in zip("xyz", "XYZ"):
                ec = getattr(extra, c)
                suffix = f" + ({ec:.17g}) * 1 mm" if abs(ec) > 1e-12 else ""
                obj.setExpression(f"Placement.Base.{c}", f"{arr.Name}.Placement.Base.{c} + {station_name}.{C}{suffix}")
        elif step == "interval" and rot_id:
            norm = "sqrt(" + " + ".join(f"({arr.Name}.IntervalX.{a} / 1 mm) ^ 2" for a in "xyz") + ")"
            scale = f"{index} + SSArrayNudge / max({norm}; 1e-12)" if index or abs(nudge) > 1e-12 else "0"
            for c in "xyz":
                ec = getattr(extra, c)
                suffix = f" + ({ec:.17g}) * 1 mm" if abs(ec) > 1e-12 else ""
                obj.setExpression(f"Placement.Base.{c}", f"{arr.Name}.Placement.Base.{c} + {arr.Name}.IntervalX.{c} * ({scale}){suffix}")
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

    def refresh_face_ties(self):
        """Keep native length expressions on the same plane after a Napkin edit: tied cuts and, since H600, tied
        pulls (T334). The tie lives on the feature: SSTiedBoard, SSTieNormal and SSTiePoint (target-local)."""
        import plane_fit
        changed = []
        # Only a native Pocket or Pad carries a tie: FreeCAD finds them by type, cheaper than every object (H468).
        tied = [o for kind in ("PartDesign::Pocket", "PartDesign::Pad") for o in self.doc.findObjects(Type=kind)
                if getattr(o, "SSTiedBoard", "")]
        if not tied:
            return changed
        bodies = self.bodies()
        for pocket in tied:
            target, source = bodies.get(pocket.SSTiedBoard), bodies.get(pocket.SSTieSource)
            factor = float(getattr(pocket, "SSTieFactor", 1.0) or 1.0)
            expression = None
            _, source_placement = plane_fit._def(source)
            if target is not None and source_placement is not None:
                profile, local_dir = self._pd_end_dir(pocket)
                direction = source_placement.Rotation.multVec(local_dir)
                toward = direction if factor > 0 else -direction   # ÷-2: the end goes away from the face (T345)
                start = source_placement.multVec(profile.Placement.Base)
                plane = self.tie_plane(target, pocket, start, toward)
                if plane is not None:
                    depth = (plane[0] - start).dot(toward)
                    if depth <= TOL:
                        raise OpError("The entire target plane must be ahead of the starting end")
                    depth *= abs(factor)      # T345: a share of the way (÷2 halfway); 1 for an end on the face
                    if depth <= TOL:
                        raise OpError("That share of the way to the face is too small to make")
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
        feat.SSTiedTo = ""
