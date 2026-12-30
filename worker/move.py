"""Move and copy: moving boards and holes, linked copies and arrays (A22c, T12), detach and make unique.

Auto-discovered `MoveActions`: `op_make_unique` detaches inherited `PlaneFit` ties while preserving geometry and
hands `SSSourceBodyId` driving duty to a surviving sibling. Copying a plain board converts it to an `App::Link`
component."""
import json
import FreeCAD as App
import Part
from board_kinds import (is_array_assembly, linear_row_of, mirror_plane_of, mirror_source_of, outside_dependents, outside_member_shape,
                         parent_placement, repeated_by, row_answers, row_host, row_kind)
from common import OpError, TOL, V, add_props, board_label, exact_box, unit, vec
from flip import FLIP, flip_board, let_go, reflection
from naming import set_label

CONTRACTS = [
    {
        "type": "move",
        "fields": {
            "targets": {"required": False, "required_without": "cut", "kind": "[string]"},
            "vector": {"kind": "Displacement"},
            "cut": {"required": False, "kind": "CutRef"},
            "copy": {"required": False, "kind": "bool", "default": False},
            "count": {"required": False, "kind": "int-convertible", "unit": "number", "default": 1},
            "divide": {"required": False, "kind": "bool", "default": False},
            "new_ids": {"required": False, "kind": "[string]"},
            "selection": {"required": False, "kind": "bool", "default": False},
            "detach": {"required": False, "kind": "bool", "default": False},
            "groups": {"required": False, "kind": "AssemblyCopyIds"},
            "ties": {"required": False, "kind": "TieSwitches"},     # H699: move_snap_ties (plane_fit.snap_ties_after_move)
            "note": {"required": False, "kind": "string", "ignored": True},
        },
        "refers_to": ["targets", "cut.body", "cut.op"],
        "creates": ["id", "new_ids", "groups.*"],
        "tool": "viewport/tools/move_tool.gd",
        "ensures": ["move.check_board_translation", "move.check_copy_translation"],
    },
    {
        "type": "array_number",
        "fields": {
            "body": {"required": True, "kind": "string", "description": "The row's first board (its source)."},
            "row": {"required": True, "kind": "string", "description": "The id of the move that made the row."},
            "number": {"required": True, "kind": "int-convertible", "unit": "number", "description": "Boards in the row, at least 1."},
            "new_ids": {"required": False, "kind": "[string]"},
        },
        "refers_to": ["body", "row"],
        "creates": ["id", "new_ids"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "array_spacing",
        "fields": {
            "body": {"required": True, "kind": "string", "description": "The row's first board (its source)."},
            "row": {"required": True, "kind": "string", "description": "The id of the move that made the row."},
            "vector": {"required": True, "kind": "Displacement", "description": "World spacing vector between consecutive copies."},
        },
        "refers_to": ["body", "row"],
        "creates": ["id"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "make_component",
        "fields": {
            "body": {"required": True, "kind": "string"},
            "name": {"required": True, "kind": "string"},
        },
        "refers_to": ["body"],
        "creates": ["id"],
        "tool": "",
    },
    {
        "type": "detach",
        "fields": {
            "targets": {"required": True, "kind": "[string]"},
        },
        "refers_to": ["targets"],
        "creates": ["id"],
        "tool": "viewport/selection.gd",
    },
    {
        "type": "make_unique",
        "ensures": ["move.check_unique_shape_and_link"],
        "fields": {
            "targets": {"required": True, "kind": "[string]"},
        },
        "refers_to": ["targets"],
        "creates": ["id"],
        "tool": "viewport/selection.gd",
    },
]


class MoveActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_make_component(self, op):
        bid = op["body"]
        ref = self.board(bid)
        obj = ref.obj
        if ref.is_instance:
            raise OpError(f"'{bid}' is already a component instance", about=[bid])
        if not ref.is_body:
            raise OpError(f"'{bid}' can't be made a component", about=[bid])
        dfn = obj
        instance_label = dfn.Label
        mirrors = [o for o in dfn.InList if self.board(o).is_mirror and o.Source == dfn]
        on_top = outside_dependents(dfn)
        asm = self.assembly_of(obj)
        slot = self.row_slot(obj)
        index, nudge = getattr(obj, "SSArrayIndex", 0), getattr(obj, "SSArrayNudge", 0.0)
        dfn.SSRole = "definition"
        dfn.ComponentName = op["name"]
        dfn.Label = op["name"]
        self.group("ComponentDefinitions", "Component definitions").addObject(dfn)
        dfn.Visibility = False
        link = self.doc.addObject("App::Link", "Instance")
        link.LinkedObject = dfn
        link.Placement = dfn.Placement
        self.clear_motion(dfn, "Placement.Base", slot or self.assembly_pose(asm))
        dfn.Placement = App.Placement()              # A47: the hidden definition sits at zero
        for mirror in mirrors:
            mirror.Source = self.mirror_input(link, mirror.BodyId)
        set_label(link, instance_label)
        add_props(link, BodyId=bid, SSRole="body", SSArray=slot.Name if slot else "",
                  SSArrayIndex=index, SSArrayNudge=nudge, SSHidden=bool(getattr(obj, "SSHidden", False)),
                  SSAssemblyOffset=V())
        if parent := getattr(dfn, "SSPulledFrom", ""):
            add_props(link, SSPulledFrom=parent)
        if asm is not None:
            asm.addObject(link)
        self.bind_assembly_member(link, asm)
        followers = self.frame_followers(dfn) if on_top else []
        for obj in on_top:                           # a trim on top of this one board stays on it, not on what it shares
            obj.SSOutsideScope = link
            if getattr(obj, "Base", None) == dfn:
                obj.Base = link
            for placed in followers:
                if placed in obj.OutListRecursive:
                    self.refollow_frame(placed, link)
        return [bid]

    def as_component(self, obj):
        """A plain board about to be copied becomes a component (A22c): its features move into a hidden definition
        and the board itself becomes a link to it, like its copies. One undo step with the copy."""
        if not self.board(obj).is_plain_body:
            return obj
        bid = obj.BodyId
        self.op_make_component({"body": bid, "name": bid})
        return self.body(bid)

    def linked_instances(self, source):
        if not self.board(source).is_instance:
            return []
        return [obj for obj in self.bodies().values()
                if obj != source and self.board(obj).is_instance and repeated_by(obj) == repeated_by(source)]

    def new_link(self, dfn, nid, placement, array="", index=0):
        link = self.doc.addObject("App::Link", "Instance")
        # a linked board that is a repeated group's part: its definition, since the part goes when its row does
        self.point_link(link, repeated_by(dfn) if (dfn.TypeId, getattr(dfn, "SSRole", "")) == ("App::Link", "component-part") else dfn)
        link.Placement = placement
        link.Label = board_label(nid)
        # Its own offset in its group: a link without one reads and writes its definition's, moving every other copy.
        add_props(link, BodyId=nid, SSRole="body", SSArray=array, SSArrayIndex=index, SSArrayNudge=0.0, SSHidden=False,
                  SSAssemblyOffset=V())
        return link

    @staticmethod
    def copies_a_row(link):
        """Whether this linked copy is of a board in a one-Body row, so its Body holds the whole row."""
        return getattr(link, "SSCopyOf", None) is not None

    @staticmethod
    def point_link(link, shared):
        """Make `link` a copy of the Body `shared` (or of an image or a link). The Body of a one-Body row is the whole row,
        in FreeCAD too: a copy of one of its boards shows the step the pattern repeats (H872), and keeps the Body in
        `SSCopyOf`, for what the copy is and so the Body stays while it is copied. Returns whether anything changed."""
        row = linear_row_of(shared) if shared.TypeId == "PartDesign::Body" else None
        step = row.BaseFeature if row is not None else None
        body, shows, moved = (shared, step, True) if step is not None else (None, shared, False)
        if body is not None and not hasattr(link, "SSCopyOf"):
            link.addProperty("App::PropertyLink", "SSCopyOf", "Napkin")
        if link.LinkedObject == shows and getattr(link, "SSCopyOf", None) == body and (body is None or link.LinkTransform):
            return False
        if body is not None or getattr(link, "SSCopyOf", None) is not None:
            link.SSCopyOf = body
            link.LinkTransform = moved              # a step has a place of its own in its Body
        link.LinkedObject = shows
        return True

    def refresh_row_copies(self):
        """After every action: the copies of boards in one-Body rows show the step their row repeats now, whose name changes
        with each cut, and the Body itself once it is no longer a row. A file saved before H872 has links to the whole row,
        with boards the window never showed: they are put right as it opens. Returns the BodyIds that changed."""
        changed = []
        for link in self.doc.findObjects(Type="App::Link"):
            body = getattr(link, "SSCopyOf", None)
            if body is None:
                body = link.LinkedObject
                if not (getattr(link, "BodyId", "") or getattr(link, "SSRole", "") in ("component-part", "source")) \
                        or getattr(body, "SSRole", "") not in ("pattern-host", "deleted") or body.TypeId != "PartDesign::Body":
                    continue
            if (gone := next((f for f in body.Group if hasattr(f, "SSArrayKind") and f.SSRole == "deleted"), None)) is not None:
                for reader in gone.InList:                      # a cut its boards made stays where it was
                    if reader != body:
                        self._read_no_more(reader, {gone.Name})
                self._one_of_row(body, gone)                    # the row was deleted: what it repeated is a board on its own
                body.SSRole, body.Visibility = "definition", False
            if self.point_link(link, body):
                changed += [o.BodyId for o in (link, *link.InListRecursive) if getattr(o, "SSRole", "") == "body" and o.BodyId]
        if changed:
            self.doc.recompute()
        return changed

    def copy_body(self, obj, nid, step):
        ref = self.board(obj)
        if ref.is_instance or ref.is_plain_body:
            obj = self.as_component(obj)
            link = self.new_link(repeated_by(obj), nid, App.Placement(obj.Placement.Base + step, obj.Placement.Rotation))
            asm = self.assembly_of(obj)
            if is_array_assembly(asm):               # a row's station (H665's Part rows): the copy stands alone
                asm = None
            if asm is not None:
                asm.addObject(link)                  # copies made inside an assembly belong to it
            self.bind_assembly_member(link, asm)
            return
        if ref.is_mirror:                  # a mirrored copy copied: an independent board of its shape
            c = self.new_board(nid)
            s = ref.world_shape().copy()
            s.translate(step)
        else:
            c = self.new_board(nid, App.Placement(obj.Placement.Base + step, obj.Placement.Rotation))
            s = obj.Tip.Shape.copy()
        snap = c.newObject("PartDesign::FeaturePython", "Copy")
        snap.Shape = s
        snap.Label = f"{nid} (copy)"
        self.set_tip(c, snap)
        c.SSMaterial = getattr(ref.definition, "SSMaterial", "") or ""

    def copy_assembly_mirror(self, obj, nid, step):
        """Copy a mirrored assembly member as live native mirrors of linked hidden sources.

        The placed hidden source keeps its own frame, so editing either the original
        or a copy reaches the same definition through the existing mirror edit frame.
        """
        def clone(source, visible=False):
            sref = self.board(source)
            if sref.is_mirror:
                child = clone(sref.mirror_source)
                result = self.doc.addObject("Part::Mirroring", "Mirror")
                result.Source = self.mirror_input(child, nid)
                result.Base = source.Base + step
                result.Normal = source.Normal
                # A copied mirror owns its hidden source for movement, like a flip.
                add_props(result, BodyId=nid if visible else "", SSRole="body" if visible else "source",
                          Replaced=True, SSHidden=False, SSArray="", SSArrayIndex=0, SSArrayNudge=0.0)
            else:
                source = self.as_component(source)
                result = self.new_link(self.definition(source), "", App.Placement(source.Placement.Base + step, source.Placement.Rotation))
                result.SSRole = "source"
            result.Label = board_label(nid) if visible else f"{nid} (linked mirror source)"
            result.Visibility = visible
            return result

        return clone(obj, True)

    def cutter_of(self, container, oid):
        """The Pocket that holds the hole made by push/pull `oid`."""
        for o in container.Group:
            if o.TypeId == "PartDesign::Pocket":
                ops = set((getattr(o, "SSOps", "") or getattr(o, "SSOp", "")).split(","))
                if oid in ops:
                    return o, o
        raise OpError(f"no cut from '{oid}' on this board", about=[oid])

    @staticmethod
    def shift(obj, v):
        obj.Placement = App.Placement(obj.Placement.Base + v, obj.Placement.Rotation)

    def _move_pd_cut(self, op, ref, c, pock, lv):
        sk = pock.Profile[0]
        oid = ref["op"]
        before = c.Tip.Shape.Volume
        base_shape = pock.BaseFeature.Shape if getattr(pock, "BaseFeature", None) is not None else None
        existing_lp = next((o for o in c.Group if o.TypeId == "PartDesign::LinearPattern"
                            and pock in getattr(o, "Originals", [])), None)
        ranges = json.loads(sk.SSOpRanges) if getattr(sk, "SSOpRanges", "") else {}
        if len(ranges) > 1 and oid in ranges:
            # Moving or copying one hole out of a multi-hole run sketch: transform only that op's geometry slice.
            start, end = ranges[oid]
            local_v = sk.Placement.Rotation.inverted().multVec(lv)
            if not op.get("copy", False):
                # Replace geometry in [start, end) with shifted copies; remove constraints referencing them if any.
                to_del = [i for i in range(len(sk.Constraints) - 1, -1, -1)
                          if start <= sk.Constraints[i].First < end or start <= sk.Constraints[i].Second < end]
                for i in to_del:
                    sk.delConstraint(i)
                for idx in range(start, end):
                    g = sk.Geometry[idx].copy()
                    g.translate(V(local_v.x, local_v.y, 0.0))
                    sk.Geometry = list(sk.Geometry[:idx]) + [g] + list(sk.Geometry[idx + 1:])
                self.doc.recompute()
                # Verify the moved hole still removes material from the board.
                hole_edges = [sk.Geometry[i].toShape() for i in range(start, end)]
                hole_wire = Part.Wire(Part.__sortEdges__(hole_edges))
                hole_face = Part.Face(hole_wire)
                hole_face.Placement = sk.Placement
                sz = sk.Placement.Rotation.multVec(V(0, 0, 1))
                cut_dir = (unit(V(pock.Direction)) * (-1 if pock.Reversed else 1)
                           if getattr(pock, "UseCustomVector", False) else (sz if pock.Reversed else sz * -1))
                depth = pock.Length.Value if getattr(pock, "Type", "") != "ThroughAll" else 1000.0
                tool_solid = hole_face.extrude(cut_dir * depth)
                if base_shape is not None and base_shape.common(tool_solid).Volume < 1e-3:
                    raise OpError("moved there, it no longer touches the board")
                return [ref["body"]]
            count = int(op.get("count", 1))
            step = lv * (1.0 / count) if op.get("divide", False) else lv
            local_step = sk.Placement.Rotation.inverted().multVec(step)
            orig_geo = [sk.Geometry[i] for i in range(start, end) if not sk.getConstruction(i)]
            extra_ranges = list(ranges.get(oid + ":copies", []))
            for k in range(1, count + 1):
                offset = local_step * k
                s0 = len(sk.Geometry)
                for g in orig_geo:
                    cg = g.copy()
                    cg.translate(V(offset.x, offset.y, 0.0))
                    sk.addGeometry(cg, False)
                extra_ranges.append([s0, len(sk.Geometry)])
            ranges[oid + ":copies"] = extra_ranges
            sk.SSOpRanges = json.dumps(ranges)
            self.doc.recompute()
            if abs(c.Tip.Shape.Volume - before) < 1e-3:
                raise OpError("the copies don't reach the board")
            return [ref["body"]]
        if not op.get("copy", False):
            self.shift(sk, lv)
            self.doc.recompute()
            if base_shape is not None and abs(base_shape.Volume - pock.Shape.Volume) < 1e-3:
                raise OpError("moved there, it no longer touches the board")
            return [ref["body"]]
        if existing_lp is not None or getattr(pock, "SSCutArray", False):
            raise OpError("this hole is already an array: retype the count right after making it")
        count = int(op.get("count", 1))
        step = lv * (1.0 / count) if op.get("divide", False) else lv
        u = unit(step)
        axis = next((i for i in range(3) if abs(abs(u[i]) - 1.0) < 1e-6), None)
        if axis is not None and getattr(c, "Origin", None) is not None:
            role = ("X_Axis", "Y_Axis", "Z_Axis")[axis]
            ax_obj = next((f for f in c.Origin.OriginFeatures if f.Role == role), None)
            if ax_obj is not None:
                lp = c.newObject("PartDesign::LinearPattern", "HoleArray")
                lp.Label = f"{op['id']} array of {ref['op']}"
                lp.Originals = [pock]
                lp.Direction = (ax_obj, [""])
                lp.Reversed = bool(u[axis] < 0)
                if hasattr(lp, "Mode") and hasattr(lp, "Offset"):
                    lp.Mode = 1  # Offset / spacing mode
                    lp.Offset = step.Length
                else:
                    lp.Length = step.Length * count
                lp.Occurrences = count + 1
                add_props(lp, SSOp=op["id"], SSCutStep=step)
                self.set_tip(c, lp)
                self.doc.recompute()
                if abs(c.Tip.Shape.Volume - before) < 1e-3:
                    raise OpError("the copies don't reach the board")
                return [ref["body"]]
        local_step = sk.Placement.Rotation.inverted().multVec(step)
        orig_geo = [(idx, g) for idx, g in enumerate(sk.Geometry) if not sk.getConstruction(idx)]
        for k in range(1, count + 1):
            offset = local_step * k
            for _, g in orig_geo:
                cg = g.copy()
                cg.translate(V(offset.x, offset.y, 0.0))
                sk.addGeometry(cg, False)
        if getattr(sk, "SSRole", "") == "rect-profile":
            sk.SSRole = "run-profile"
        if not hasattr(pock, "SSCutArray"):
            add_props(pock, SSCutArray=True)
        else:
            pock.SSCutArray = True
        self.doc.recompute()
        if abs(pock.Shape.Volume - before) < 1e-3:
            raise OpError("the copies don't reach the board")
        return [ref["body"]]

    def move_cut(self, op):
        """Move a hole on its board, or copy it into a PartDesign::LinearPattern / multi-hole pocket."""
        ref = op["cut"]
        target = self.body(ref["body"])
        c, fr = self.edit_frame(target)
        b, _ = self.cutter_of(c, ref["op"])
        lv = fr.dir(vec(op["vector"]))
        if lv.Length < TOL:
            raise OpError("distance is zero")
        return self._move_pd_cut(op, ref, c, b, lv)

    @staticmethod
    def copy_group_ids(op, count):
        """The op's `groups`, checked before anything is copied (H834, H842): a group id per copy, in the same order
        as each board's generated ids, none used twice. A single id may stay a string, as older journals have it."""
        groups, destinations = op.get("groups", {}), set()
        for ids in groups.values():
            ids = ids if isinstance(ids, list) else [ids]
            if len(ids) != count or len(set(ids)) != count or destinations.intersection(ids):
                raise OpError("each copied assembly needs its own assembly id")
            destinations.update(ids)
        return groups

    def op_move(self, op):
        if op.get("cut"):
            return self.move_cut(op)
        boards = self.bodies()
        drawings = [t for t in op["targets"] if t not in boards and self.drawing(t) is not None]
        if drawings:
            if op.get("copy", False):
                raise OpError("Drawings can be moved. Copy requires boards.", about=drawings)
            targets = [self.editable_drawing(t) for t in dict.fromkeys(drawings)]
            offset = vec(op["vector"])
            board_targets = [t for t in op["targets"] if t not in drawings]
            owners = {obj.OnBody for obj in targets if obj.OnBody in boards}
            before = {bid: self.world_shape(boards[bid]) for bid in owners} if offset.Length > 0.0 else {}
            changed = self.op_move({**op, "targets": board_targets}) if board_targets else []
            if offset.Length > 0.0:
                board_offsets = {}
                if board_targets:
                    self.doc.recompute()
                    # These moves translate solid geometry, including placements driven by arrays and mirrors.
                    board_offsets = {bid: self.world_shape(boards[bid]).BoundBox.Center - shape.BoundBox.Center
                                     for bid, shape in before.items()}
                self.forget_drawing_outlines(targets)
                for obj in targets:
                    board_shift = board_offsets.get(obj.OnBody, V(0, 0, 0))
                    shape = before.get(obj.OnBody)
                    on_face = self.drawing_face_offset(obj, shape, offset - board_shift) if shape is not None else None
                    self.shift(obj, offset if on_face is None else on_face + board_shift)
                    if on_face is None:
                        obj.OnBody = ""
            return list(dict.fromkeys(drawings)) + changed
        if (op.get("selection") or not any(t in self.assemblies() for t in op["targets"])) and not op.get("copy", False):
            return self.move_selection(op)
        vecv = vec(op["vector"])
        copy = op.get("copy", False)
        count = int(op.get("count", 1))
        divide = op.get("divide", False)
        step = vecv * (1.0 / count) if divide else vecv
        groups, made_groups = self.copy_group_ids(op, count), {}   # copying whole assemblies: old AssemblyId -> new one (I47)
        if copy and op.get("detach"):
            member = self.copy_row_members(op, [step * k for k in range(1, count + 1)])     # I136
            if member is not None:
                return member
        inside = copy and self.copy_in_row(op, [App.Placement(step * k, App.Rotation()) for k in range(1, count + 1)])
        if inside:                                   # A73: inside a row, a piece's copy is on every copy (H675)
            return inside
        changed = []
        new_ids = list(op.get("new_ids", []))
        # Check for whole App::Part component Move-copy row (H317)
        handled_targets = set()
        if copy and (count > 1 or divide) and groups:
            for comp, comp_targets in self.repeated_groups(groups, op["targets"]):
                _, comp_changed = self._make_draft_component_row(
                    comp, comp_targets, vecv, count, divide, op["id"], new_ids, groups)
                changed += comp_changed
                handled_targets.update(comp_targets)
        for t in op["targets"]:
            if t in handled_targets:
                continue
            if t in self.assemblies() and not copy:
                changed += self.move_assembly(self.assemblies()[t], vecv)
                continue
            obj = self.body(t)
            if not copy:
                changed += self.move_selection({**op, "targets": [t]})
                continue
            if op.get("detach") and self.row_slot(obj) is not None:
                self.op_detach({"targets": [t]})
                obj = self.body(t)
            home = getattr(self.assembly_of(obj), "AssemblyId", "")
            ref = self.board(obj)
            # A56: single PartDesign::Body Move-copy row -> native PartDesign::LinearPattern in that Body.
            if ((count > 1 or divide) and home not in groups
                    and ref.is_body and self.row_slot(obj) is None
                    and not self.arrays_of(obj)):
                _, row_changed = self._make_linear_pattern_row(obj, vecv, count, divide, op["id"], new_ids)
                changed += row_changed
                continue
            # Draft Ortho Link Array for already-linked component instances (App::Link).
            # A copy of a row's board is copied loose instead: an array repeats a whole Body, here the whole row (H872).
            if ((count > 1 or divide) and home not in groups
                    and ref.is_link and not self.copies_a_row(obj) and self.row_slot(obj) is None
                    and not self.arrays_of(obj)):
                _, row_changed = self._make_draft_ortho_row(obj, vecv, count, divide, op["id"], new_ids)
                changed += row_changed
                continue
            if ref.is_mirror and home not in groups:
                obj = self.trimmed_image_as_board(op["id"], obj)
            obj = self.as_component(obj)             # a plain board becomes a component first, once (A22c)
            ref = self.board(obj)
            for i in range(1, count + 1):            # a copy of a row or of one of its boards, a mirror, part of a group
                nid = new_ids.pop(0) if new_ids else f"{t}_{i + 1}"
                if home in groups and ref.is_mirror:
                    self.copy_assembly_mirror(obj, nid, step * i)
                else:
                    self.copy_body(obj, nid, step * i)
                if groups.get(home):
                    ids = groups[home]
                    self.copy_into_assembly(nid, ids[i - 1] if isinstance(ids, list) else ids, made_groups, home, t)
                changed.append(nid)
        if made_groups:
            self.doc.recompute()
            self.finish_assembly_copies(groups, made_groups)
        return list(dict.fromkeys(changed))

    def op_array_number(self, op):
        """An array's Number typed in the Properties panel (H292, T237): copies are added at the end of the row or the
        last ones deleted (as Delete would, made unique or not), in one undo step. A row made with /N keeps its Span
        and works its Offset out again; one made with Nx keeps its Offset and its Span grows or shrinks."""
        source = self.body(op["body"])
        arr = next((a for a in self.arrays_of(source)
                    if a.SSSource == source.BodyId and getattr(a, "SSOp", "") == op["row"]), None)
        if arr is None:
            raise OpError(f"'{op['body']}' doesn't start a row made by '{op['row']}'", about=[op["body"]])
        number = int(op["number"])
        if number < 1:
            raise OpError("an array keeps at least its first board: Number is 1 or more", about=[op["body"]])
        if any(path == "Count" for path, _ in arr.ExpressionEngine):
            raise OpError("this array's Number follows an expression", about=[op["body"]])
        return self._draft_array_number(arr, source, number, list(op.get("new_ids", [])))

    @staticmethod
    def aim_linear_row(arr, way):
        """Point a LinearPattern along `way`, in its Body's own space: along one of the Body's axes, or a line of its own."""
        host = row_host(arr) or arr
        u = unit(way)
        axis = next((i for i in range(3) if abs(abs(u[i]) - 1.0) < 1e-6), None)
        if axis is not None and getattr(host, "Origin", None) is not None:
            role = ("X_Axis", "Y_Axis", "Z_Axis")[axis]
            ax_obj = next((f for f in host.Origin.OriginFeatures if f.Role == role), None)
            arr.Direction = (ax_obj, [""])
            arr.Reversed = bool(u[axis] < 0)
        else:
            dl = next((o for o in host.Group if o.TypeId == "PartDesign::Line" and o.Name.startswith("RowAxis")), None)
            if dl is None:
                dl = host.newObject("PartDesign::Line", "RowAxis")
                dl.Label = f"{host.Label} row axis"
                dl.Visibility = False
            dl.Placement = App.Placement(V(), App.Rotation(V(0, 0, 1), u))
            arr.Direction = (dl, [""])
            arr.Reversed = False

    def op_array_spacing(self, op):
        """Set a row's world spacing vector `(x, y, z)` exactly (T468): its members move to match."""
        source = self.body(op["body"])
        arr = next((a for a in self.arrays_of(source)
                    if a.SSSource == source.BodyId and getattr(a, "SSOp", "") == op["row"]), None)
        if arr is None:
            raise OpError(f"'{op['body']}' doesn't start a row made by '{op['row']}'", about=[op["body"]])
        step_world = vec(op["vector"])
        if step_world.Length < TOL:
            raise OpError("row spacing cannot be zero", about=[op["body"]])
        kind = row_kind(arr)
        count = max(self.row_total_count(arr) - 1, 1)
        if kind == "linear":
            host = row_host(arr) or arr
            local_step = host.Placement.Rotation.inverted().multVec(step_world)
            local_span = local_step * count
            self.aim_linear_row(arr, local_step)
            arr.Offset = local_step.Length
            arr.Length = local_span.Length
            arr.SSStep = local_step
            arr.Span = local_span
            self._rebuild_linear_spacings(arr)
        elif kind in ("ortho", "point"):
            spacing = self.row_spacing_obj(arr)
            local_step = arr.Placement.Rotation.inverted().multVec(step_world)
            if bool(getattr(arr, "Distributed", False)) and kind == "ortho":
                arr.Span = local_step * count
            else:
                spacing.IntervalX = local_step
                arr.SSStep = local_step
                if hasattr(arr, "Span"):
                    arr.Span = local_step * count
        else:
            raise OpError("this row has no linear spacing", about=[op["body"]])
        return list(dict.fromkeys([source.BodyId] + [m.BodyId for m in self.row_members(arr)]))

    def detach_array_member(self, obj):
        getattr(self, self.board(obj).detach_plan)(obj)

    def _detach_row_expressions(self, obj):
        for target, path in self.row_motion(obj):
            value = self.motion_value(target, path)
            for prop, _ in self.motion_paths(path):
                target.setExpression(prop, None)
            self.set_motion(target, path, value)
        obj.SSArray = ""
        if hasattr(obj, "SSArrayNudge"):
            obj.SSArrayNudge = 0.0
        self.bind_assembly_member(obj, self.assembly_of(obj))

    def op_detach(self, op, *, first=False):
        """Detach from array (Q29): the board keeps where it is and stops following the row. `first` lets the board that
        stands for the row leave too, and the next copy takes over."""
        def row_of(obj):
            return self.row_slot(obj) or (obj.arr if first and self.board(obj).is_station else None)
        anchors = set()
        targets = dict.fromkeys(op["targets"])
        for t in op["targets"]:
            obj = self.body(t)
            if row_of(obj) is None:
                raise OpError(f"'{t}' isn't a copy in an array", about=[t])
            for piece in self.pulled_pieces(obj):
                if self.row_slot(piece) is not None:
                    targets.setdefault(piece.BodyId)
        for t in targets:
            obj = self.bodies().get(t)
            if obj is None or row_of(obj) is None:
                continue
            saved_cutters = self._snapshot_station_cutters(row_of(obj)) if hasattr(self, "_snapshot_station_cutters") else []
            self.detach_array_member(obj)
            if saved_cutters:
                self._rebind_station_cutters(saved_cutters, {t})
            group = self.assembly_of(self.body(t))
            if getattr(group, "SSAnchor", "") == t:
                anchors.add(group)
        for group in anchors:
            self.place_assembly(group)
        return list(targets)

    def op_make_unique(self, op):
        """Make unique (I28): the board gets its own copy of the shared features, so editing it no longer changes
        its siblings. It keeps its place in an array (Q29). Its kind's `unique_plan` says which method makes it."""
        changed = []
        targets = {}
        for t in op["targets"]:
            board, owners = self.body(t), [t]
            # I135: a piece belongs to its board, so the board (made first: the piece rides it) goes with it
            while getattr(board, "SSPulledFrom", "") and (owner := self.bodies().get(board.SSPulledFrom)) is not None \
                    and owner.BodyId not in owners and self.board(owner).unique_plan:
                board = owner
                owners.insert(0, owner.BodyId)
            targets.update(dict.fromkeys(owners))
            for piece in self.pulled_pieces(board) + self._loose_pieces(board):
                if self.board(piece).unique_plan:
                    targets.setdefault(piece.BodyId)
        for t in list(targets):          # an original that shares only with its mirror image: that becomes the new board
            ref = self.board(t)
            if ref.kind in ("body", "link") and not self.linked_instances(ref.obj):
                images = [m.BodyId for m in self.mirror_images(ref.obj)]
                if images:
                    del targets[t]
                    targets.update(dict.fromkeys(images))
        for t in targets:
            if t in changed:            # made with its component's station
                continue
            ref = self.board(t)
            if ref.unique_plan is None:
                raise OpError(f"'{t}' isn't linked to anything", about=[t])
            assembly = self.assembly_of(ref.obj)
            siblings = self.linked_instances(ref.obj)
            saved_cutters = (self._snapshot_station_cutters(ref.obj.arr)
                             if ref.is_station and hasattr(self, "_snapshot_station_cutters") else [])
            self.doc.recompute()
            made = getattr(self, ref.unique_plan)(ref, targets, assembly, siblings)
            if saved_cutters:
                self._rebind_station_cutters(saved_cutters, made)
            for bid in made:
                self._mirror_reads_board(bid)
                self._join_mirror_group(bid)
            changed += made
        return changed

    # ---------- Make unique, one method per plan (board_kinds.UNIQUE_PLANS) ----------
    # Each takes the board, all the op's targets, the board's assembly and its linked siblings (both read before
    # anything changes), and returns the BodyIds it made unique.

    def _unique_draft_station(self, ref, targets, assembly, siblings):
        """A station whose board is the row's shared definition: the row gives up the slot and a copy of the
        definition stands there, still bound to the row."""
        link, arr, t = ref.obj, ref.obj.arr, ref.id
        if link._part is not None:
            return self._unique_component_station(ref, targets)
        is_source = arr.SSSource == t
        dfn = link.LinkedObject
        placement, label, hidden = link.Placement, link.Label, link.SSHidden
        index, pulled = link.SSArrayIndex, link.SSPulledFrom
        heirs = self.delete_draft_member(link, [t] if row_kind(arr) == "ortho" else targets) if is_source else []
        copy = self._clone_board(dfn)
        self._name_board(copy, t, label, placement)
        if assembly is not None and not is_array_assembly(assembly):
            assembly.addObject(copy)
        if pulled:
            self._set_or_add(copy, SSPulledFrom=pulled)
        self._drop_cloned_fit(copy)
        self._set_or_add(copy, SSArray="" if is_source else arr.Name, SSArrayIndex=0 if is_source else index,
                         SSArrayNudge=0.0, SSHidden=hidden)
        if not is_source:
            entries = self.draft_entries(arr)
            station = self._mark_external(entries, "id", t)
            self._set_draft_entries(arr, entries)
            self._drop_station_point(arr, station)
            self.follow_row_slot(copy, arr, index, station)
        elif assembly is not None and not is_array_assembly(assembly):
            self.bind_assembly_member(copy, assembly)
        self._hand_over_definition(dfn, t, heirs, siblings)
        return [t]

    def _unique_component_station(self, ref, targets):
        """A station of a multi-Body component: every part in it becomes its own board, a copy of the part if it is
        a target and a link to it if not."""
        link, arr, t = ref.obj, ref.obj.arr, ref.id
        is_source = arr.SSSource == t
        entry = link._entry
        aid = entry.get("assembly_id", "")
        station_pl = arr.Placement.multiply(self.draft_slot_local_placement(arr, link.slot_idx, entry))
        array, index = ("", 0) if is_source else (arr.Name, link.SSArrayIndex)
        station = entry.get("station", "")
        if is_source:
            parts = [p["id"] for p in entry.get("parts", ())]
            self.delete_draft_member(link, parts if row_kind(arr) == "ortho" else [*targets, *parts])
        made, changed, cloned = [], [], {}
        # a piece after the part it rides, so it can ride that part's own copy
        for p in sorted(entry.get("parts", ()), key=lambda p: bool(p.get("pulled_from"))):
            if p.get("deleted"):
                continue
            sub = self.doc.getObject(p["body_name"])
            if sub is None:
                continue
            pid, placement = p["id"], station_pl.multiply(sub.Placement)
            label = p.get("label") or board_label(pid)
            rides = False
            if pid in targets:
                piece = self._clone_board(sub)
                rides = self._ride_station_copy(piece, cloned)
                if sub.TypeId == "Part::Mirroring":
                    placement = station_pl.multiply(piece.Placement)
                self._name_board(piece, pid, label, placement)
                self._drop_cloned_fit(piece)
                cloned[sub.Name] = piece
                changed.append(pid)
            else:
                piece = self.new_link(sub, pid, placement, array=array, index=index)
                set_label(piece, label)
            self._set_or_add(piece, SSArray=array, SSArrayIndex=index, SSArrayNudge=0.0,
                             SSHidden=bool(p.get("hidden", False)))
            if p.get("pulled_from"):
                self._set_or_add(piece, SSPulledFrom=p["pulled_from"])
            if not is_source and not rides:
                self.follow_row_slot(piece, arr, index, station)
            made.append(piece)
        if not is_source:
            entries = self.draft_entries(arr)
            self._mark_external(entries, "assembly_id", aid)
            self._set_draft_entries(arr, entries)
            self._drop_station_point(arr, station)
        self.regroup_station(entry, {o.BodyId for o in made})
        return changed

    def _ride_station_copy(self, piece, cloned):
        """A unique station's piece attached to a part of its row's Part rides that part's own unique copy, so it
        moves with it wherever the row puts it (H675); one whose part stays linked is placed by the row's slot."""
        support = getattr(piece, "AttachmentSupport", None)
        if not support or str(getattr(piece, "MapMode", "Deactivated")) == "Deactivated":
            return False
        board = cloned.get(support[0][0].Name)
        if board is None:
            if getattr(support[0][0], "SSRole", "") == "component-part":
                piece.MapMode = "Deactivated"      # out of the Part's scope from here: the slot places it
            return False
        piece.AttachmentSupport = [(board, support[0][1])]
        return True

    def _ride_unique_board(self, copy, link):
        """A loose copy's piece made unique (H675) rides the face of its board's own unique copy; if its board is
        still a link, the piece follows that link (returned) instead of the shared definition's face."""
        support = getattr(copy, "AttachmentSupport", None)
        board_id = getattr(link, "SSPulledFrom", "")
        if not support or not board_id or str(getattr(copy, "MapMode", "Deactivated")) == "Deactivated":
            return None
        board = self.bodies().get(board_id)
        if board is None:
            return None
        if self.board(board).is_plain_body:
            copy.AttachmentSupport = [(board, support[0][1])]
            return None
        copy.MapMode = "Deactivated"
        return board if self.board(board).is_link else None

    def _unique_pattern_station(self, ref, targets, assembly, siblings):
        """A56, a LinearPattern or PolarPattern station: the slot leaves the pattern (merging its gaps in Spacings) and
        a copy of the host Body without the pattern stands in its place."""
        link, arr, t = ref.obj, ref.obj.arr, ref.id
        is_source = arr.SSSource == t
        body = ref.row_host
        placement, label, hidden = link.Placement, link.Label, link.SSHidden
        index, nudge, pulled = link.SSArrayIndex, link.SSArrayNudge, link.SSPulledFrom
        affected = set()
        stock = ref.upstream_shape()
        volume = stock.Volume
        for feature in self.post_pattern_pushes(body, arr):
            shape = outside_member_shape(stock, feature)
            new_volume = 0.0 if shape.isNull() else shape.Volume
            if abs(new_volume - volume) > 1e-3:
                affected.add(feature.SSOp)
            volume = new_volume
        copy = self._clone_board(body)
        pushes = self._strip_cloned_pattern(copy)
        copy.AllowCompound = False
        self._name_board(copy, t, label, placement)
        self.restore_unique_pushes(copy, self._parent_placement(body).multiply(placement), pushes, affected)
        if assembly is not None and not is_array_assembly(assembly):
            assembly.addObject(copy)
        if pulled:
            self._set_or_add(copy, SSPulledFrom=pulled)
        self._drop_cloned_fit(copy)
        heirs = []
        if is_source:
            heirs = self.delete_draft_member(link, [t] if row_kind(arr) == "linear" else targets)
        else:
            getattr(self, row_answers(arr).vacate)(arr, link.slot_idx, t, mark_key="external")
        self._set_or_add(copy, SSArray="" if is_source else arr.Name, SSArrayIndex=0 if is_source else index,
                         SSArrayNudge=0.0 if is_source else nudge, SSHidden=hidden)
        if not is_source:
            self.follow_row_slot(copy, arr, index, nudge=nudge)
        elif assembly is not None and not is_array_assembly(assembly):
            self.bind_assembly_member(copy, assembly)
        successor = next(iter(heirs or siblings), None)
        if successor is not None and body.BodyId == t:
            body.BodyId = successor.BodyId
        return [t]

    def _mirror_reads_board(self, bid):
        """The mirror image of a copy in a row reads the row's slot; once the copy is a board of its own, it reads that."""
        for link in [o for o in self.doc.Objects if getattr(o, "SSMirrorOf", "") == bid]:
            for reader in link.InList:
                if getattr(reader, "SSRole", "") == "mirror-input":
                    reader.Links = [self.placed_source(self.body(bid), reader.getParentGeoFeatureGroup())]
            self.doc.removeObject(link.Name)

    def _join_mirror_group(self, bid):
        """A copy in a row is in its mirror group by name only; a board of its own is in it."""
        for group in self.doc.Objects:
            extra = [x for x in getattr(group, "SSExtraMembers", "").split(",") if x]
            if bid in extra and not self.board(board := self.body(bid)).is_station:
                group.SSExtraMembers = ",".join(x for x in extra if x != bid)
                group.addObject(board)
                if self.row_slot(board) is None:
                    self.bind_assembly_member(board, group)

    def mirror_images(self, board):
        """The mirrored copies made straight from this board."""
        return [o for o in self.bodies().values() if self.board(o).is_mirror and self.board(o).mirror_source is board]

    def _unique_mirror(self, ref, targets, assembly, siblings):
        """A mirrored copy: a board with the original's features, mirrored, takes its place. Neither side moves, and
        they stay in their group."""
        mirror, t = ref.obj, ref.id
        shared = self.definition(mirror)
        if not any(self.definition(o) is shared for b, o in self.bodies().items() if b != t):
            raise OpError(f"'{t}' isn't linked to anything", about=[t])
        return self._mirrored_board(ref, assembly)

    def _mirrored_board(self, ref, assembly):
        mirror, t = ref.obj, ref.id
        label, hidden, pulled = mirror.Label, bool(mirror.SSHidden), getattr(mirror, "SSPulledFrom", "")
        was = ref.definition_frame()[1]
        copy = self._clone_board(mirror)
        if (owner := mirror.getParentGeoFeatureGroup()) is not None:
            owner.addObject(copy)
        self._name_board(copy, t, label, copy.Placement)
        self._set_or_add(copy, SSArray="", SSArrayIndex=0, SSArrayNudge=0.0, SSHidden=hidden, SSPulledFrom=pulled)
        for follower in self.frame_followers(mirror):
            self.refollow_frame(follower, copy)
        for reader in list(mirror.InList):
            if reader.TypeId == "Part::Mirroring":
                reader.Source = copy
            elif reader.TypeId == "App::Link":
                raise OpError(f"'{t}' has linked copies", about=[t])
        for group in ref.assemblies:
            group.removeObject(mirror)
            group.addObject(copy)
            self.settle_mirror_group(group)
        if mirror.Replaced:                              # a flipped board: the one it was flipped from isn't shown
            mirror_source_of(mirror).SSRole = "deleted"
        mirror.SSRole = "deleted"
        self.bind_assembly_member(copy, assembly)
        self.ties_read_again(t, was, self.board(copy).definition_frame()[1])
        self.remove_unneeded()
        return [t]

    def _loose_pieces(self, board):
        """The links of a piece pulled off a loose linked copy that ride `board` (A73, H675)."""
        if not self.board(board).is_link:
            return []
        return [o for o in self.frame_followers(board) if getattr(o, "SSPulledFrom", "") == board.BodyId
                and getattr(o, "BodyId", "") and self.board(o).is_link]

    def _unique_link(self, ref, targets, assembly, siblings):
        """A linked copy: a copy of its definition replaces the link, in its assembly, row and mirrors."""
        link, t = ref.obj, ref.id
        dfn = repeated_by(link)
        whole_row = self.copies_a_row(link)
        world = link.Placement.multiply(dfn.Placement) if link.LinkTransform and not whole_row else link.Placement
        copy = self._clone_board(dfn)
        if whole_row:                                    # the one board, not its row (H872)
            self._one_of_row(copy)
        if dfn.TypeId == "Part::Mirroring":
            world = link.Placement.multiply(copy.Placement)
        rides = self._ride_unique_board(copy, link)
        self._name_board(copy, t, link.Label, world)
        if rides is not None:
            self.follow_frame(copy, rides, world)
        for follower in self.frame_followers(link):
            self.refollow_frame(follower, copy)
        if assembly is not None:
            assembly.removeObject(link)
            assembly.addObject(copy)
        if parent := getattr(link, "SSPulledFrom", ""):
            self._set_or_add(copy, SSPulledFrom=parent)
        self._drop_cloned_fit(copy)
        array = getattr(link, "SSArray", "")
        index = int(getattr(link, "SSArrayIndex", 0))
        nudge = float(getattr(link, "SSArrayNudge", 0.0))
        self._set_or_add(copy, SSArray=array, SSArrayIndex=index, SSArrayNudge=nudge,
                         SSHidden=bool(getattr(link, "SSHidden", False)))
        if array:
            arr = self.doc.getObject(array)
            entries = self.draft_entries(arr)
            station = self._mark_external(entries, "id", t, nudged=False)
            self._set_draft_entries(arr, entries)
            self.follow_row_slot(copy, arr, index, station, nudge=nudge)
        else:
            self.bind_assembly_member(copy, assembly)
        for wrapper in link.InList:
            if getattr(wrapper, "SSRole", "") == "mirror-input":
                wrapper.Links = [copy]
        link.BodyId = ""
        link.SSRole = "unique-replaced"
        if getattr(assembly, "SSAnchor", "") == t:
            self.place_assembly(assembly, t)
        self.doc.removeObject(link.Name)
        self._hand_over_definition(dfn, t, [], siblings)
        return [t]

    # ---------- What the make-unique plans share ----------

    def _clone_board(self, source):
        """A copy of a board's Body and everything it is built from, in no group or component. Of a mirror image: a
        Body with the original's features mirrored, standing where the image stands (in what holds the mirror)."""
        if source.TypeId == "Part::Mirroring":
            return self._clone_mirror_image(source)
        before = {o.Name for o in self.doc.Objects}
        copy = self.doc.copyObject(source, True)
        for holder in self.board(copy).holders:
            holder.removeObject(copy)
        self._drop_copied_support(source, copy, before)
        self._keep_trims(copy, before)
        return copy

    def _keep_trims(self, copy, before):
        """A trimmed board's copy keeps the shape it was trimmed to and stops following the board that trimmed it, as a
        fitted one does (`_drop_cloned_fit`)."""
        from plane_fit import keep_cutter

        cuts = [o for o in copy.OutListRecursive if o.TypeId == "Part::Cut" and o.Tool is not None and o.Name not in before]
        for cut in cuts:
            keep_cutter(self, cut)
        links = [o for o in copy.OutListRecursive if getattr(o, "SSTrimBy", "") and o.Name not in before]
        for link in links:
            self.keep_trim(link)
        if cuts or links:
            self._drop_orphans(copy, before)

    def _drop_orphans(self, copy, before):
        """FreeCAD copied everything the board read, other boards too: what the copy no longer reads goes."""
        used = {copy.Name} | {o.Name for o in copy.OutListRecursive}
        extra = {o.Name for o in self.doc.Objects if o.Name not in before and o.Name not in used}
        while extra:                       # what others depend on first, its dependents after (deletion.remove_unneeded)
            ready = [n for n in extra if not any(d.Name in extra for d in self.doc.getObject(n).OutList if d.Name != n)]
            for name in ready or list(extra):
                if self.doc.getObject(name) is not None:
                    self.doc.removeObject(name)
            extra = {n for n in extra if self.doc.getObject(n) is not None}

    def image_stands(self, mirror):
        """(the Body `mirror` reflects, the placement a Body with that one's features mirrored needs to stand as it does,
        in what holds the mirror, and whether it is a mirror image: an image of an image is a plain copy)."""
        planes, board = [], mirror
        while getattr(board, "TypeId", "") == "Part::Mirroring":
            planes.append(mirror_plane_of(board))
            board = mirror_source_of(board)
        original, placement = self.board(mirror).placed_definition
        if original is None:
            raise OpError("FreeCAD can't mirror what this board is built from")
        stands = placement.toMatrix()
        for plane in reversed(planes):
            stands = reflection(*plane) * stands
        flipped = len(planes) % 2 == 1
        if flipped:
            stands = stands * FLIP
        return original, parent_placement(mirror).inverse().multiply(App.Placement(stands)), flipped

    def _clone_mirror_image(self, mirror):
        """A Body of its own that stands as `mirror` does: a copy of the original, its features mirrored (flip.py)."""
        original, placement, flipped = self.image_stands(mirror)
        before = {o.Name for o in self.doc.Objects}
        copy = self._clone_board(original)
        let_go(copy)                                     # what it's tied to is on the original's side
        if flipped:
            flip_board(original, copy)
            if hasattr(copy, "SSGrain"):
                copy.SSGrain = FLIP.multVec(copy.SSGrain)
        self._strip_cloned_pattern(copy)
        self._drop_cloned_fit(copy)
        copy.Placement = placement
        self.doc.recompute()
        same, detail = _same_world_solid(Part.getShape(mirror), copy.Shape)
        if not same:
            raise OpError(f"FreeCAD can't mirror this board's features ({detail})")
        self._drop_orphans(copy, before)
        return copy

    def _drop_copied_support(self, source, copy, before):
        """A copy with dependencies copies the board an attached piece rides (A61) as well: an orphan, hidden Body
        the copy would ride from then on, frozen where the original was (the H665 challenger's unique rail's tenon
        stayed behind on a recount). The copy rides what the original rides, and the orphan goes."""
        support = getattr(source, "AttachmentSupport", None)
        mine = getattr(copy, "AttachmentSupport", None)
        if not support or not mine or mine[0][0] is support[0][0]:
            return
        orphan = mine[0][0]
        if orphan.Name in before or orphan.TypeId != "PartDesign::Body":
            return
        copy.AttachmentSupport = [(support[0][0], mine[0][1])]
        made = [o for o in self.doc.Objects if o.Name not in before]
        doomed = {orphan.Name} | {o.Name for o in orphan.OutListRecursive if o.Name not in before}
        if any(d.Name not in doomed for n in doomed for d in self.doc.getObject(n).InList if d.Name not in before
               and d.Name not in doomed and d is not orphan) or not all(o.Name in doomed or o is copy
                                                                     or o in copy.OutListRecursive for o in made):
            pass   # something of the copy's own still uses it: keep it (the copy rides the original even so)
        else:
            while doomed:      # what others depend on first, its dependents after (deletion.remove_unneeded)
                doomed = {n for n in doomed if self.doc.getObject(n) is not None}
                ready = [n for n in doomed if not any(d.Name in doomed for d in self.doc.getObject(n).OutList
                                                      if d.Name != n)]
                for n in ready or list(doomed):
                    self.doc.removeObject(n)
                    doomed.discard(n)

    def _name_board(self, copy, bid, label, placement):
        """Make a cloned Body the board `bid`."""
        set_label(copy, label)
        copy.SSRole = "body"
        copy.BodyId = bid
        copy.ComponentName = ""
        copy.Visibility = True
        copy.Placement = placement
        for feat in copy.Group:
            if getattr(feat, "SSStopSource", "") and not (feat.SSStopStartFace or feat.SSStopEndFace):
                feat.SSStopSource = bid
        if getattr(copy, "AttachmentSupport", None) and str(getattr(copy, "MapMode", "Deactivated")) != "Deactivated":
            # An attached board (a separate piece, A61) keeps riding the face, at this copy's place on it (H665):
            # the attachment would otherwise put every unique copy back where the first one is.
            self.doc.recompute()
            copy.AttachmentOffset = copy.AttachmentOffset.multiply(copy.Placement.inverse()).multiply(placement)

    def _strip_cloned_pattern(self, copy, lp=None):
        """Take the row's pattern (`lp`, one no longer a row) and its axis out of a cloned row Body, so it is a single
        solid; returns the pushes that came after the pattern."""
        lp = lp or linear_row_of(copy)
        if lp is None:
            return ()
        pushes = self.take_post_pattern_pushes(copy, lp)
        base = lp.BaseFeature
        line = lp.Axis if hasattr(lp, "Axis") else lp.Direction
        axis = line[0] if line else None
        copy.Tip = base
        copy.removeObject(lp)
        self.doc.removeObject(lp.Name)
        if axis is not None and axis.TypeId == "PartDesign::Line":
            copy.removeObject(axis)
            self.doc.removeObject(axis.Name)
        if base is not None:
            base.Visibility = True
        return pushes

    def _one_of_row(self, body, lp=None):
        """The Body of a one-Body row as the one board it repeats, without what was done to single copies from outside."""
        for push in self._strip_cloned_pattern(body, lp):
            self.doc.removeObject(push["sketch"].Name)
        body.AllowCompound = False

    @staticmethod
    def _set_or_add(obj, **props):
        """Set Napkin properties, adding any the object lacks (a definition from a file older than T28)."""
        for name, value in props.items():
            if hasattr(obj, name):
                setattr(obj, name, value)
            else:
                add_props(obj, **{name: value})

    @staticmethod
    def _drop_cloned_fit(copy):
        """A fitted board's copy keeps its shape and stops following the fit."""
        from plane_fit import freeze_native_fit

        tip = getattr(copy, "Tip", None)
        if hasattr(tip, "SSStock"):
            freeze_native_fit(tip)
            tip.SSTargetId = ""
            tip.SSFitResult = "Detached · shape kept"
            if hasattr(tip, "SSSourceBodyId"):
                tip.SSSourceBodyId = ""

    @staticmethod
    def _mark_external(entries, key, value, **marks):
        """Mark the row entry whose `key` is `value` as standing outside the row; returns its station's name."""
        for entry in entries:
            if entry.get(key) == value:
                entry.update(external=True, **marks)
                return entry.get("station", "")
        return ""

    @staticmethod
    def _drop_station_point(arr, station):
        if row_answers(arr).point_stations and station:
            stations = arr.PointObject
            stations.Links = [v for v in stations.Links if v.Name != station]

    @staticmethod
    def _hand_over_definition(dfn, bid, heirs, siblings):
        """The shared definition answers to a surviving copy once board `bid` has its own."""
        successor = next(iter(heirs or siblings), None)
        if successor is not None and dfn.BodyId == bid:
            dfn.BodyId = successor.BodyId
        tip = getattr(dfn, "Tip", None)
        if hasattr(tip, "SSStock") and getattr(tip, "SSSourceBodyId", "") == bid:
            tip.SSSourceBodyId = successor.BodyId if successor is not None else ""
            if successor is None:
                tip.SSTargetId = ""

    def shapes_repeated_group(self, obj):
        """Whether moving or turning just this board changes the group its row repeats, so every copy: it's in the
        first copy, and isn't the board that stands for the row."""
        return self.board(obj).is_station and obj._part is not None and obj.slot_idx == 0 and obj.BodyId != obj.arr.SSSource

    def copies_of_part(self, member):
        """The BodyIds of the same part of a repeated group in every copy."""
        return [m.BodyId for m in self.draft_row_members(member.arr) if m._part["body_name"] == member._part["body_name"]]

    def station_moves_in_row(self, member, picked):
        """Whether a picked copy keeps its slot as it moves: a turned row has no point to move, and a copied group
        moves in its row only whole (a piece goes with the board it was pulled off)."""
        answers = row_answers(member.arr)
        if not (answers.nudges_along or answers.off_axis or answers.point_stations):
            return False
        tied = lambda p: p["id"] in picked or p.get("pulled_from") in picked or any(
            q["id"] in picked and q.get("pulled_from") == p["id"] for q in member._entry["parts"])
        return member._part is None or all(tied(p) for p in member._entry["parts"] if not p.get("deleted"))

    def move_selection(self, op):
        members = {t: self.body(t) for t in op["targets"]}
        delta = vec(op["vector"])
        nudged = []
        if op.get("detach"):
            moved_stations = set()
            picked = set(members)
            for bid in list(members):
                obj = self.bodies().get(bid)
                if obj is None:
                    continue
                members[bid] = obj
                slot = self.row_slot(obj)
                if slot is None or slot.SSSource in members:
                    continue
                oref = self.board(obj)
                if oref.is_station and self.shapes_repeated_group(obj) and not self.station_moves_in_row(obj, picked):
                    part = obj.LinkedObject
                    into = obj.Placement.multiply(part.Placement.inverse()).Rotation.inverted()
                    part.Placement = App.Placement(part.Placement.Base + into.multVec(delta), part.Placement.Rotation)
                    nudged += self.copies_of_part(obj)
                    del members[bid]
                elif not oref.is_instance or oref.is_station and not self.station_moves_in_row(obj, picked):
                    self.op_detach({"targets": [bid]})       # it, or its whole copy, leaves the row; then the picked boards move
                    members[bid] = self.body(bid)
                else:
                    key = (slot.Name, (obj._entry.get("station", "") or obj.slot_idx) if oref.is_station else obj.BodyId)
                    if key not in moved_stations:
                        new_arr, st_name = self.move_draft_station(obj, delta)
                        moved_stations.add((new_arr.Name, st_name) if st_name else key)
                    nudged.append(bid)
                    del members[bid]
        for obj in list(members.values()):
            for arr in self.arrays_of(obj):
                members[arr.SSSource] = self.body(arr.SSSource)
                members.update({o.BodyId: o for o in self.row_members(arr)})
        attached = [bid for bid, obj in members.items() if getattr(obj, "SSOutsideScope", None) is not None]
        for bid in attached:
            del members[bid]
        changed = self.move_members(list(members.values()), delta, allow_external=True)
        return nudged + changed + attached


def _same_world_solid(expected, actual):
    """Compare occupied solid, independently of the feature tree and face order."""
    if actual is None or actual.isNull():
        return False, "missing solid"
    if expected.isSame(actual):
        return True, ""
    a, b = exact_box(expected), exact_box(actual)
    extent_error = max(abs(getattr(a, key) - getattr(b, key))
                       for key in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax"))
    if extent_error > TOL:
        return False, f"bounds differ by {extent_error:.6g} mm"
    va, vb = expected.Volume, actual.Volume
    tolerance = max(0.001, 1e-8 * max(va, vb))
    volume = abs(va - vb)
    difference = max(va, vb) - expected.common(actual).Volume if volume <= tolerance else volume
    if difference <= tolerance:
        return True, ""
    if volume <= 0.01 * max(va, vb) and any(isinstance(f.Surface, Part.BSplineSurface) for f in expected.Faces):
        # FreeCAD adds these up only to within 1%, by where each surface starts (scale_base.py): ask the surfaces
        off = max(_off_surface(expected, actual), _off_surface(actual, expected))
        return off < 0.01, f"a point {off:.6g} mm off its surface"
    return False, f"volume differs by {volume:.6g} mm³" if volume > tolerance else f"{difference:.6g} mm³ outside the shared solid"


def _off_surface(shape, other):
    """How far the farthest corner of `shape`, or of 60 more points on it, lies from `other`'s surface."""
    points = shape.tessellate(1.0)[0]
    skin = Part.Compound(other.Faces)
    return max(skin.distToShape(Part.Vertex(p))[0]
               for p in [v.Point for v in shape.Vertexes] + points[::max(1, len(points) // 60)])


def _check_translated_solid(source, actual, offset):
    expected = source.copy()
    expected.translate(offset)
    return _same_world_solid(expected, actual)


def check_board_translation(op, before, after):
    if op.get("cut") or op.get("copy"):
        return True, ""
    offset = vec(op["vector"])
    shapes = before["shapes"]
    failures = {}
    targets = {bid: offset for target in op["targets"]
               for bid in before["groups"].get(target, [target]) if bid in shapes}
    if not op.get("detach"):
        for bid in list(targets):
            for companion in before["rows"].get(bid, ()):
                if companion in shapes:
                    targets.setdefault(companion, offset)
    # Moving a selected mirror can move its visible original in the reflected direction.
    # Assembly moves name their leaf members directly, so their explicit offsets take precedence.
    for bid in list(targets):
        if bid in before["mirrors"]:
            original, normal = before["mirrors"][bid]
            if original in shapes and bid not in before["rows"]:
                normal = unit(normal)
                targets.setdefault(original, offset - normal * (2 * offset.dot(normal)))
    for bid, delta in targets.items():
        if bid in before.get("framed", ()):
            continue    # H699: its Trim cut stays where its cutter is, so the board moves under the cut
        if bid in before["fit_anchors"] and bid in after["fit_anchors"]:
            # A live fit can reshape its end as it moves. The fixed end still translates.
            error = (after["fit_anchors"][bid] - before["fit_anchors"][bid] - delta).Length
            passed, detail = error <= TOL, f"fixed end differs by {error:.6g} mm"
        else:
            passed, detail = _check_translated_solid(shapes[bid], after["shapes"].get(bid), delta)
        if not passed:
            failures[bid] = detail
    return not failures, failures


def check_copy_translation(op, before, after):
    if op.get("cut") or not op.get("copy"):
        return True, ""
    offset = vec(op["vector"])
    count = int(op.get("count", 1))
    ids = iter(op.get("new_ids", ()))
    failures = {}
    for bid in op["targets"]:
        source = before["shapes"][bid]
        passed, detail = _same_world_solid(source, after["shapes"].get(bid))
        if not passed:
            failures[bid] = detail
        for i in range(1, count + 1):
            dest = next(ids, f"{bid}_{i + 1}")
            fraction = i / count if op.get("divide") else i
            passed, detail = _check_translated_solid(source, after["shapes"].get(dest), offset * fraction)
            if dest in before["shapes"]:
                failures[dest] = "copy ID already existed"
            elif not passed:
                failures[dest] = detail
    return not failures, failures


def check_unique_shape_and_link(op, before, after):
    selected = set(op["targets"])
    targets = selected | {bid for bid in before["links"] if before["pulled_from"].get(bid) in selected}
    failures = {}
    for bid in sorted(targets):
        passed, detail = _same_world_solid(before["shapes"][bid], after["shapes"].get(bid))
        if not passed:
            failures[bid] = detail
        elif bid in after["links"]:
            failures[bid] = "still linked to a component definition"
    return not failures, failures
