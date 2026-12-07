"""Move and copy: moving boards and holes, linked copies and arrays (A22c, T12), detach and make unique.

Auto-discovered `MoveActions`: `op_make_unique` detaches inherited `PlaneFit` ties while preserving geometry and
hands `SSSourceBodyId` driving duty to a surviving sibling. Copying a plain board converts it to an `App::Link`
component; array holders are `App::Placement` objects with expression-driven member placements."""
import json
import FreeCAD as App
import Part
from common import OpError, TOL, V, add_props, board_label, unit, vec
from naming import set_label

CONTRACTS = [
    {
        "type": "move",
        "fields": {
            "targets": {"required": False, "required_without": "cut", "kind": "[string]"},
            "vector": {"kind": "Displacement"},
            "cut": {"required": False, "kind": "CutRef"},
            "copy": {"required": False, "kind": "bool", "default": False},
            "count": {"required": False, "kind": "int-convertible", "default": 1},
            "divide": {"required": False, "kind": "bool", "default": False},
            "new_ids": {"required": False, "kind": "[string]"},
            "selection": {"required": False, "kind": "bool", "default": False},
            "detach": {"required": False, "kind": "bool", "default": False},
            "groups": {"required": False, "kind": "AssemblyCopyIds"},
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
            "number": {"required": True, "kind": "int-convertible", "description": "Boards in the row, at least 1."},
            "new_ids": {"required": False, "kind": "[string]"},
        },
        "refers_to": ["body", "row"],
        "creates": ["id", "new_ids"],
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
        obj = self.body(bid)
        if self.is_instance(obj):
            raise OpError(f"'{bid}' is already a component instance", about=[bid])
        if self.is_mirror(obj) or obj.TypeId != "PartDesign::Body":
            raise OpError(f"'{bid}' can't be made a component", about=[bid])
        dfn = obj
        instance_label = dfn.Label
        mirrors = [o for o in dfn.InList if self.is_mirror(o) and o.Source == dfn]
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
                  SSArrayIndex=index, SSArrayNudge=nudge, SSHidden=bool(getattr(obj, "SSHidden", False)))
        if parent := getattr(dfn, "SSPulledFrom", ""):
            add_props(link, SSPulledFrom=parent)
        if asm is not None:
            asm.addObject(link)
        if slot is not None:
            self.array_follow(link, slot, index, nudge=nudge)
        else:
            self.bind_assembly_member(link, asm)
        return [bid]

    def as_component(self, obj):
        """A plain board about to be copied becomes a component (A22c): its features move into a hidden definition
        and the board itself becomes a link to it, like its copies. One undo step with the copy."""
        if obj.TypeId != "PartDesign::Body" or getattr(obj, "SSRole", "") != "body":
            return obj
        bid = obj.BodyId
        self.op_make_component({"body": bid, "name": bid})
        return self.body(bid)

    def linked_instances(self, source):
        if not self.is_instance(source):
            return []
        return [obj for obj in self.bodies().values()
                if obj != source and self.is_instance(obj) and obj.LinkedObject == source.LinkedObject]

    def new_link(self, dfn, nid, placement, array="", index=0):
        link = self.doc.addObject("App::Link", "Instance")
        link.LinkedObject = dfn
        link.Placement = placement
        link.Label = board_label(nid)
        add_props(link, BodyId=nid, SSRole="body", SSArray=array, SSArrayIndex=index, SSArrayNudge=0.0, SSHidden=False)
        return link

    def separate_row_move(self, obj, delta):
        """Returns true when a move inside a row updated just this member's along-row nudge."""
        arr = self.row_slot(obj)
        gap = arr.Step
        if not hasattr(arr, "Origin") and gap.Length >= TOL:
            axis = unit(gap)
            nudge = delta.dot(axis)
            if (delta - axis * nudge).Length <= TOL:
                for target, _ in self.row_motion(obj):
                    target.SSArrayNudge += nudge
                return True
        self.detach_array_member(obj)
        return False

    def copy_body(self, obj, nid, step, arr=None, index=0):
        if self.is_instance(obj) or (obj.TypeId == "PartDesign::Body" and getattr(obj, "SSRole", "") == "body"):
            obj = self.as_component(obj)
            link = self.new_link(obj.LinkedObject, nid, App.Placement(obj.Placement.Base + step, obj.Placement.Rotation),
                                 arr.Name if arr else "", index)
            asm = self.assembly_of(obj)
            if asm is not None:
                asm.addObject(link)                  # copies made inside an assembly belong to it
            if arr is not None:
                self.array_follow(link, arr, index)
            else:
                self.bind_assembly_member(link, asm)
            return
        if self.is_mirror(obj):            # a mirrored copy copied: an independent board of its shape
            c = self.new_board(nid)
            s = self.world_shape(obj).copy()
            s.translate(step)
        else:
            c = self.new_board(nid, App.Placement(obj.Placement.Base + step, obj.Placement.Rotation))
            s = obj.Tip.Shape.copy()
        snap = c.newObject("PartDesign::FeaturePython", "Copy")
        snap.Shape = s
        snap.Label = f"{nid} (copy)"
        self.set_tip(c, snap)
        c.SSMaterial = getattr(self.definition(obj), "SSMaterial", "") or ""

    def copy_assembly_mirror(self, obj, nid, step, arr=None, index=0):
        """Copy a mirrored assembly member as live native mirrors of linked hidden sources.

        The placed hidden source keeps its own frame, so editing either the original
        or a copy reaches the same definition through the existing mirror edit frame.
        """
        def clone(source, visible=False):
            if self.is_mirror(source):
                child = clone(self.mirror_source(source))
                result = self.doc.addObject("Part::Mirroring", "Mirror")
                result.Source = self.mirror_input(child, nid)
                result.Base = source.Base + step
                result.Normal = source.Normal
                # A copied mirror owns its hidden source for movement, like a flip.
                add_props(result, BodyId=nid if visible else "", SSRole="body" if visible else "source",
                          Replaced=True, SSHidden=False, SSArray=arr.Name if arr is not None and visible else "",
                          SSArrayIndex=index, SSArrayNudge=0.0)
            else:
                source = self.as_component(source)
                result = self.new_link(self.definition(source), "", App.Placement(source.Placement.Base + step, source.Placement.Rotation))
                result.SSRole = "source"
            result.Label = board_label(nid) if visible else f"{nid} (linked mirror source)"
            result.Visibility = visible
            return result

        result = clone(obj, True)
        if arr is not None:
            start = self.row_position(arr)
            offsets = [self.motion_value(target, path) - start for target, path in self.row_motion(obj)]
            self.array_follow(result, arr, index, offsets)
        return result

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
                cut_dir = sz if pock.Reversed else sz * -1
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
        changed = []
        new_ids = list(op.get("new_ids", []))
        groups, made_groups = op.get("groups", {}), {}   # copying whole assemblies: old AssemblyId -> new one (I47)
        # A group id per copy, in the same order as each board's generated ids. Keep the
        # original string form readable for journals containing a single assembly copy.
        destinations = set()
        for home, ids in groups.items():
            if not isinstance(ids, list):
                ids = [ids]
            if len(ids) != count or len(set(ids)) != count or destinations.intersection(ids):
                raise OpError("each copied assembly needs its own assembly id")
            destinations.update(ids)
        assembly_arrays = {}
        # Check for whole App::Part component Move-copy row (H317)
        handled_targets = set()
        if copy and (count > 1 or divide) and groups:
            for home_aid, g_ids in groups.items():
                comp = self.assemblies().get(home_aid)
                if (comp is not None and getattr(comp, "TypeId", "") == "App::Part"
                        and getattr(comp, "SSKind", "") == "component"):
                    comp_members = [o.BodyId for o in self.assembly_members(comp)]
                    if comp_members and all(m in op["targets"] for m in comp_members) and not any(self.is_mirror(self.body(m)) for m in comp_members):
                        comp_targets = [t for t in op["targets"] if t in comp_members]
                        ids_list = g_ids if isinstance(g_ids, list) else [g_ids]
                        _, comp_changed = self._make_draft_component_row(comp, comp_targets, vecv, count, divide, op["id"], new_ids, ids_list)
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
            # A56: single PartDesign::Body Move-copy row -> native PartDesign::LinearPattern in that Body.
            if ((count > 1 or divide) and home not in groups and not self.is_mirror(obj)
                    and not self.is_array_member(obj) and self.row_slot(obj) is None
                    and not self.arrays_of(obj)
                    and obj.TypeId == "PartDesign::Body"):
                _, row_changed = self._make_linear_pattern_row(obj, vecv, count, divide, op["id"], new_ids)
                changed += row_changed
                continue
            # Draft Ortho Link Array for already-linked component instances (App::Link).
            if ((count > 1 or divide) and home not in groups and not self.is_mirror(obj)
                    and not self.is_array_member(obj) and self.row_slot(obj) is None
                    and not self.arrays_of(obj)
                    and obj.TypeId == "App::Link"):
                _, row_changed = self._make_draft_ortho_row(obj, vecv, count, divide, op["id"], new_ids)
                changed += row_changed
                continue
            obj = self.as_component(obj)             # a plain board becomes a component first, once (A22c)
            arr = self.new_array(obj, vecv, count, divide, op["id"]) if (count > 1 or divide) and (not self.is_mirror(obj) or home in groups) else None
            if arr is not None and home in groups:
                assembly_arrays.setdefault(home, []).append(arr)
            for i in range(1, count + 1):
                step = vecv * (i / count) if divide else vecv * i
                nid = new_ids.pop(0) if new_ids else f"{t}_{i + 1}"
                if home in groups and self.is_mirror(obj):
                    self.copy_assembly_mirror(obj, nid, step, arr, i)
                else:
                    self.copy_body(obj, nid, step, arr, i)
                if groups.get(home):
                    ids = groups[home]
                    self.copy_into_assembly(nid, ids[i - 1] if isinstance(ids, list) else ids, made_groups, home, t)
                changed.append(nid)
            if arr is not None:
                changed.append(t)
        if made_groups:
            self.doc.recompute()
            for home, arrays in assembly_arrays.items():
                self.place_assembly_in_row(self.assemblies()[home], arrays)
            for assembly, anchor, copies in made_groups.values():
                self.finish_assembly_copy(assembly, anchor, copies)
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
        if getattr(self.assembly_of(source), "SSParentArray", "") == arr.Name or self.is_mirror(source):
            raise OpError("a row of assemblies changes its Number with Move ×N", about=[op["body"]])
        if self.is_draft_row(arr):
            return self._draft_array_number(arr, source, number, list(op.get("new_ids", [])))
        old, new = int(arr.Count), number - 1
        changed = [m.BodyId for m in self.row_members(arr)]
        doomed = [m.BodyId for m in self.row_members(arr) if m.SSArrayIndex > new]
        if doomed:
            self.op_delete({"targets": doomed})
        if arr.Distributed:
            if new < 1:                                  # no slots: Span / 0 has no Offset, so the Offset holds still
                step = V(arr.Step)
                for c in "xyz":
                    arr.setExpression(f"Step.{c}", None)
                arr.Step = step
            elif not any(path.startswith("Step") for path, _ in arr.ExpressionEngine):
                for c in "xyz":
                    arr.setExpression(f"Step.{c}", f"Span.{c} / Count")
        arr.Count = new
        if not arr.Distributed and not any(path.startswith("Span") for path, _ in arr.ExpressionEngine):
            arr.Span = arr.Step * new
        new_ids = list(op.get("new_ids", []))
        step = V(arr.Span) * (1.0 / new) if arr.Distributed and new else V(arr.Step)
        for i in range(old + 1, new + 1):
            nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{i + 1}"
            if nid in self.bodies():
                raise OpError(f"'{nid}' is already a board", about=[op["body"]])
            self.copy_body(source, nid, step * i, arr, i)
            changed.append(nid)
        return list(dict.fromkeys([source.BodyId] + changed))

    def detach_array_member(self, obj):
        for target, path in self.row_motion(obj):
            value = self.motion_value(target, path)
            for prop, _ in self.motion_paths(path):
                target.setExpression(prop, None)
            self.set_motion(target, path, value)
        obj.SSArray = ""
        if hasattr(obj, "SSArrayNudge"):
            obj.SSArrayNudge = 0.0
        self.bind_assembly_member(obj, self.assembly_of(obj))

    def op_detach(self, op):
        """Detach from array (Q29): the board keeps where it is and stops following the row."""
        anchors = set()
        targets = dict.fromkeys(op["targets"])
        for t in op["targets"]:
            obj = self.body(t)
            if self.row_slot(obj) is None:
                raise OpError(f"'{t}' isn't a copy in an array", about=[t])
            for piece in self.pulled_pieces(obj):
                if self.row_slot(piece) is not None:
                    targets.setdefault(piece.BodyId)
        for t in targets:
            obj = self.bodies().get(t)
            if obj is None or self.row_slot(obj) is None:
                continue
            if self.is_array_member(obj):
                self.detach_draft_member(obj)
            else:
                self.detach_array_member(obj)
            group = self.assembly_of(self.body(t))
            if getattr(group, "SSAnchor", "") == t:
                anchors.add(group)
        for group in anchors:
            self.place_assembly(group)
        return list(targets)

    def op_make_unique(self, op):
        """Make unique (I28): the board gets its own copy of the shared features, so editing it no longer changes
        its siblings. It keeps its place in an array (Q29)."""
        from plane_fit import freeze_native_fit

        changed = []
        targets = dict.fromkeys(op["targets"])
        for t in op["targets"]:
            for piece in self.pulled_pieces(self.body(t)):
                if self.is_instance(piece):
                    targets.setdefault(piece.BodyId)
        already_made = set()
        for t in targets:
            if t in already_made:
                continue
            link = self.body(t)
            if not self.is_instance(link):
                raise OpError(f"'{t}' isn't linked to anything", about=[t])
            dfn = link.LinkedObject
            assembly = self.assembly_of(link)
            siblings = self.linked_instances(link)
            self.doc.recompute()
            if self.is_array_member(link):
                arr = link.arr
                is_source = (arr.SSSource == t)
                if link._part is not None:
                    # Multi-Body component station: materialize every part in this station (cloned if in targets, linked if not).
                    entry = link._entry
                    aid = entry.get("assembly_id", "")
                    aid_label = entry.get("assembly_label", "") or aid
                    local_pl = self.draft_slot_local_placement(arr, link.slot_idx, entry)
                    station_pl = arr.Placement.multiply(local_pl)
                    station_index = link.SSArrayIndex
                    st_name = entry.get("station", "")
                    heirs = self.delete_draft_member(link, targets) if is_source else []
                    made_objs = []
                    for p in entry.get("parts", ()):
                        if p.get("deleted"):
                            continue
                        sub = self.doc.getObject(p["body_name"])
                        if sub is None:
                            continue
                        pl = station_pl.multiply(sub.Placement)
                        pid = p["id"]
                        if pid in targets:
                            obj_p = self.doc.copyObject(sub, True)
                            for g in list(obj_p.InList):
                                if g.TypeId in ("App::DocumentObjectGroup", "App::Part"):
                                    g.removeObject(obj_p)
                            set_label(obj_p, p.get("label") or board_label(pid))
                            obj_p.SSRole = "body"
                            obj_p.BodyId = pid
                            obj_p.ComponentName = ""
                            obj_p.Visibility = True
                            obj_p.Placement = pl
                            if hasattr(getattr(obj_p, "Tip", None), "SSStock"):
                                freeze_native_fit(obj_p.Tip)
                                obj_p.Tip.SSTargetId = ""
                                obj_p.Tip.SSFitResult = "Detached · shape kept"
                                if hasattr(obj_p.Tip, "SSSourceBodyId"):
                                    obj_p.Tip.SSSourceBodyId = ""
                        else:
                            obj_p = self.new_link(sub, pid, pl, array="" if is_source else arr.Name,
                                                  index=0 if is_source else station_index)
                            set_label(obj_p, p.get("label") or board_label(pid))
                        for nm, val in dict(SSArray="" if is_source else arr.Name,
                                            SSArrayIndex=0 if is_source else station_index,
                                            SSArrayNudge=0.0).items():
                            if hasattr(obj_p, nm):
                                setattr(obj_p, nm, val)
                            else:
                                add_props(obj_p, **{nm: val})
                        if not hasattr(obj_p, "SSHidden"):
                            add_props(obj_p, SSHidden=False)
                        obj_p.SSHidden = bool(p.get("hidden", False))
                        if p.get("pulled_from"):
                            if "SSPulledFrom" in obj_p.PropertiesList:
                                obj_p.SSPulledFrom = p["pulled_from"]
                            else:
                                add_props(obj_p, SSPulledFrom=p["pulled_from"])
                        if not is_source:
                            self._bind_external_to_draft_row(obj_p, arr, station_index, st_name, extra_offset=sub.Placement.Base)
                        made_objs.append(obj_p)
                        if pid in targets:
                            already_made.add(pid)
                            changed.append(pid)
                    if not is_source:
                        entries = self.draft_entries(arr)
                        for e in entries:
                            if e.get("assembly_id") == aid:
                                e["external"] = True
                                break
                        self._set_draft_entries(arr, entries)
                        if self.is_point_row(arr) and st_name:
                            stations = arr.PointObject
                            stations.Links = [v for v in stations.Links if v.Name != st_name]
                    if aid and len(made_objs) >= 2:
                        self.op_make_assembly({"targets": [o.BodyId for o in made_objs], "new_id": aid, "name": aid_label})
                    continue
                if self.is_linear_row(arr):
                    # A56 Make Unique on LinearPattern: remove slot from pattern (merging gaps in Spacings)
                    # and place a cloned standalone PartDesign::Body (without LinearPattern) in its former place.
                    body = self.linear_host_body(arr)
                    member_placement = link.Placement
                    member_label = link.Label
                    member_hidden = link.SSHidden
                    member_index = link.SSArrayIndex
                    member_nudge = link.SSArrayNudge
                    member_pulled = link.SSPulledFrom
                    slot_idx = link.slot_idx
                    affected = set()
                    stock = self._array_member_shape(link)
                    volume = stock.Volume
                    for feature in self.post_pattern_pushes(body, arr):
                        shape = self._outside_member_shape(stock, feature)
                        new_volume = 0.0 if shape.isNull() else shape.Volume
                        if abs(new_volume - volume) > 1e-3:
                            affected.add(feature.SSOp)
                        volume = new_volume
                    # Clone Body, strip the cloned LinearPattern & RowAxis so the unique Body is a single solid.
                    copy = self.doc.copyObject(body, True)
                    for g in list(copy.InList):
                        if g.TypeId == "App::DocumentObjectGroup":
                            g.removeObject(copy)
                    cloned_lp = next((o for o in copy.Group if getattr(o, "SSRole", "") == "array"), None)
                    pushes = self.take_post_pattern_pushes(copy, cloned_lp) if cloned_lp is not None else ()
                    if cloned_lp is not None:
                        base_f = cloned_lp.BaseFeature
                        cloned_ax = cloned_lp.Direction[0] if (cloned_lp.Direction and cloned_lp.Direction[0] is not None
                                                               and cloned_lp.Direction[0].TypeId == "PartDesign::Line") else None
                        copy.Tip = base_f
                        copy.removeObject(cloned_lp)
                        self.doc.removeObject(cloned_lp.Name)
                        if cloned_ax is not None:
                            copy.removeObject(cloned_ax)
                            self.doc.removeObject(cloned_ax.Name)
                        if base_f is not None:
                            base_f.Visibility = True
                    copy.AllowCompound = False
                    set_label(copy, member_label)
                    copy.SSRole = "body"
                    copy.BodyId = t
                    copy.ComponentName = ""
                    copy.Visibility = True
                    copy.Placement = member_placement
                    self.restore_unique_pushes(copy, self._parent_placement(body).multiply(member_placement), pushes, affected)
                    if assembly is not None and not self.is_array_assembly(assembly):
                        assembly.addObject(copy)
                    if member_pulled:
                        if "SSPulledFrom" in copy.PropertiesList:
                            copy.SSPulledFrom = member_pulled
                        else:
                            add_props(copy, SSPulledFrom=member_pulled)
                    if hasattr(getattr(copy, "Tip", None), "SSStock"):
                        freeze_native_fit(copy.Tip)
                        copy.Tip.SSTargetId = ""
                        copy.Tip.SSFitResult = "Detached · shape kept"
                        if hasattr(copy.Tip, "SSSourceBodyId"):
                            copy.Tip.SSSourceBodyId = ""
                    if is_source:
                        heirs = self.delete_draft_member(link, targets)
                        heir = heirs[0] if heirs else None
                    else:
                        self._remove_linear_slot(arr, slot_idx, t, mark_key="external")
                        heir = None
                    array_name = "" if is_source else arr.Name
                    for name, value in dict(SSArray=array_name, SSArrayIndex=0 if is_source else member_index,
                                            SSArrayNudge=0.0 if is_source else member_nudge).items():
                        if hasattr(copy, name):
                            setattr(copy, name, value)
                        else:
                            add_props(copy, **{name: value})
                    if not hasattr(copy, "SSHidden"):
                        add_props(copy, SSHidden=False)
                    copy.SSHidden = member_hidden
                    if not is_source:
                        self._bind_external_to_draft_row(copy, arr, member_index, nudge=member_nudge)
                    elif assembly is not None and not self.is_array_assembly(assembly):
                        self.bind_assembly_member(copy, assembly)
                    successor = heir if heir is not None else (siblings[0] if siblings else None)
                    if successor is not None and body.BodyId == t:
                        body.BodyId = successor.BodyId
                    changed.append(t)
                    continue
                member_placement = link.Placement
                member_label = link.Label
                member_hidden = link.SSHidden
                member_index = link.SSArrayIndex
                member_pulled = link.SSPulledFrom
                heirs = self.delete_draft_member(link, targets) if is_source else []
                heir = heirs[0] if heirs else None
                copy = self.doc.copyObject(dfn, True)
                for g in copy.InList:
                    if g.TypeId == "App::DocumentObjectGroup":
                        g.removeObject(copy)
                set_label(copy, member_label)
                copy.SSRole = "body"
                copy.BodyId = t
                copy.ComponentName = ""
                copy.Visibility = True
                copy.Placement = member_placement
                if assembly is not None and not self.is_array_assembly(assembly):
                    assembly.addObject(copy)
                if member_pulled:
                    if "SSPulledFrom" in copy.PropertiesList:
                        copy.SSPulledFrom = member_pulled
                    else:
                        add_props(copy, SSPulledFrom=member_pulled)
                if hasattr(getattr(copy, "Tip", None), "SSStock"):
                    freeze_native_fit(copy.Tip)
                    copy.Tip.SSTargetId = ""
                    copy.Tip.SSFitResult = "Detached · shape kept"
                    if hasattr(copy.Tip, "SSSourceBodyId"):
                        copy.Tip.SSSourceBodyId = ""
                array_name = "" if is_source else arr.Name
                for name, value in dict(SSArray=array_name, SSArrayIndex=0 if is_source else member_index, SSArrayNudge=0.0).items():
                    if hasattr(copy, name):
                        setattr(copy, name, value)
                    else:
                        add_props(copy, **{name: value})
                if not hasattr(copy, "SSHidden"):
                    add_props(copy, SSHidden=False)
                copy.SSHidden = member_hidden
                if not is_source:
                    entries = self.draft_entries(arr)
                    st_name = ""
                    for e in entries:
                        if e.get("id") == t:
                            e["external"] = True
                            st_name = e.get("station", "")
                            break
                    self._set_draft_entries(arr, entries)
                    if self.is_point_row(arr) and st_name:
                        stations = arr.PointObject
                        stations.Links = [v for v in stations.Links if v.Name != st_name]
                    self._bind_external_to_draft_row(copy, arr, member_index, st_name)
                elif assembly is not None and not self.is_array_assembly(assembly):
                    self.bind_assembly_member(copy, assembly)
                successor = heir if heir is not None else (siblings[0] if siblings else None)
                if successor is not None and dfn.BodyId == t:
                    dfn.BodyId = successor.BodyId
                if hasattr(getattr(dfn, "Tip", None), "SSStock") and getattr(dfn.Tip, "SSSourceBodyId", "") == t:
                    dfn.Tip.SSSourceBodyId = successor.BodyId if successor is not None else ""
                    if successor is None:
                        dfn.Tip.SSTargetId = ""
                changed.append(t)
                continue
            heirs = self.promote_row_sources(link, targets)
            heir = heirs[0] if heirs else None
            copy = self.doc.copyObject(dfn, True)
            for g in copy.InList:
                if g.TypeId == "App::DocumentObjectGroup":
                    g.removeObject(copy)
            set_label(copy, link.Label)
            copy.SSRole = "body"
            copy.BodyId = t
            copy.ComponentName = ""
            copy.Visibility = True
            copy.Placement = link.Placement
            if assembly is not None:
                assembly.removeObject(link)
                assembly.addObject(copy)
            if parent := getattr(link, "SSPulledFrom", ""):
                if "SSPulledFrom" in copy.PropertiesList:
                    copy.SSPulledFrom = parent
                else:
                    add_props(copy, SSPulledFrom=parent)
            if hasattr(getattr(copy, "Tip", None), "SSStock"):
                freeze_native_fit(copy.Tip)
                copy.Tip.SSTargetId = ""
                copy.Tip.SSFitResult = "Detached · shape kept"
                if hasattr(copy.Tip, "SSSourceBodyId"):
                    copy.Tip.SSSourceBodyId = ""
            array = getattr(link, "SSArray", "")
            index = int(getattr(link, "SSArrayIndex", 0))
            nudge = float(getattr(link, "SSArrayNudge", 0.0))
            for name, value in dict(SSArray=array, SSArrayIndex=index, SSArrayNudge=nudge).items():
                if hasattr(copy, name):
                    setattr(copy, name, value)
                else:
                    add_props(copy, **{name: value})
            if not hasattr(copy, "SSHidden"):           # (a definition from a file older than T28)
                add_props(copy, SSHidden=False)
            copy.SSHidden = bool(getattr(link, "SSHidden", False))
            if array:
                arr_obj = self.doc.getObject(array)
                if self.is_draft_row(arr_obj):
                    entries = self.draft_entries(arr_obj)
                    st_name = ""
                    for e in entries:
                        if e.get("id") == t:
                            e["external"] = True
                            e["nudged"] = False
                            st_name = e.get("station", "")
                            break
                    self._set_draft_entries(arr_obj, entries)
                    self._bind_external_to_draft_row(copy, arr_obj, index, st_name, nudge=nudge)
                else:
                    self.array_follow(copy, arr_obj, index, nudge=nudge)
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
            successor = heir if heir is not None else (siblings[0] if siblings else None)
            if successor is not None and dfn.BodyId == t:
                dfn.BodyId = successor.BodyId
            if hasattr(getattr(dfn, "Tip", None), "SSStock") and getattr(dfn.Tip, "SSSourceBodyId", "") == t:
                dfn.Tip.SSSourceBodyId = successor.BodyId if successor is not None else ""
                if successor is None:
                    dfn.Tip.SSTargetId = ""
            changed.append(t)
        return changed

    def move_selection(self, op):
        members = {t: self.body(t) for t in op["targets"]}
        delta = vec(op["vector"])
        nudged = []
        if op.get("detach"):
            detached_anchors = set()
            moved_stations = set()
            for bid in list(members):
                obj = self.bodies().get(bid)
                if obj is None:
                    continue
                members[bid] = obj
                slot = self.row_slot(obj)
                if slot is None or slot.SSSource in members:
                    continue
                if self.is_draft_row(slot) and (self.is_array_member(obj) or self.is_instance(obj)):
                    key = (slot.Name, (obj._entry.get("station", "") or obj.slot_idx) if self.is_array_member(obj) else obj.BodyId)
                    if key not in moved_stations:
                        new_arr, st_name = self.move_draft_station(obj, delta)
                        if st_name:
                            moved_stations.add((new_arr.Name, st_name))
                        else:
                            moved_stations.add(key)
                    nudged.append(bid)
                    del members[bid]
                    continue
                group = self.assembly_of(obj)
                if self.separate_row_move(obj, delta):
                    nudged.append(bid)
                    del members[bid]
                    pose = self.assembly_pose(group)
                    if pose is not None and self.follows_motion(pose, obj):
                        for piece in self.assembly_members(group):
                            if piece.BodyId in members and self.follows_motion(piece, pose):
                                nudged.append(piece.BodyId)
                                del members[piece.BodyId]
                elif getattr(group, "SSAnchor", "") == bid:
                    detached_anchors.add(group)
            for group in detached_anchors:
                self.place_assembly(group)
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
    a, b = expected.BoundBox, actual.BoundBox
    extent_error = max(abs(getattr(a, key) - getattr(b, key))
                       for key in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax"))
    if extent_error > TOL:
        return False, f"bounds differ by {extent_error:.6g} mm"
    va, vb = expected.Volume, actual.Volume
    tolerance = max(0.001, 1e-8 * max(va, vb))
    if abs(va - vb) > tolerance:
        return False, f"volume differs by {abs(va - vb):.6g} mm³"
    common = expected.common(actual).Volume
    difference = max(va, vb) - common
    return difference <= tolerance, f"{difference:.6g} mm³ outside the shared solid"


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
