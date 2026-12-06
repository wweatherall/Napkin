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
        if self.is_mirror(obj) or obj.TypeId not in ("App::Part", "PartDesign::Body"):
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
        if obj.TypeId not in ("App::Part", "PartDesign::Body") or getattr(obj, "SSRole", "") != "body":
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

    @staticmethod
    def row_position(arr):
        return arr.Origin if hasattr(arr, "Origin") else arr.Placement.Base

    @staticmethod
    def set_row_position(arr, position):
        if hasattr(arr, "Origin"):  # files awaiting the A47 updater
            arr.Origin = position
        else:
            arr.Placement = App.Placement(position, arr.Placement.Rotation)

    @staticmethod
    def row_term(arr, axis):
        return f"{arr.Name}.Origin.{axis}" if hasattr(arr, "Origin") else f"{arr.Name}.Placement.Base.{axis} / 1 mm"

    @staticmethod
    def motion_paths(path):
        return [(f"{path}.{c}", c) for c in "xyz"]

    @staticmethod
    def set_motion(obj, path, value):
        if path == "Placement.Base":
            obj.Placement = App.Placement(value, obj.Placement.Rotation)
        else:
            setattr(obj, path, value)

    @staticmethod
    def motion_value(obj, path):
        return V(obj.Placement.Base if path == "Placement.Base" else getattr(obj, path))

    def row_motion(self, obj):
        while self.is_mirror(obj):
            yield obj, "Base"
            obj = self.mirror_source(obj)
        yield obj, "Placement.Base"

    def array_follow(self, obj, arr, index, offsets=None, nudge=0.0):
        """Compose the holder's position, slot spacing and signed nudge in native expressions."""
        paths = list(self.row_motion(obj))
        offsets = offsets if offsets is not None else [V() for _ in paths]
        step = f"{arr.Name}.Step"
        norm = "sqrt(" + " + ".join(f"{step}.{c} ^ 2" for c in "xyz") + ")"
        for (target, path), offset in zip(paths, offsets):
            if not hasattr(target, "SSArrayNudge"):
                add_props(target, SSArrayNudge=0.0)
            target.SSArrayNudge = nudge
            scale = f"{index}"
            if index and not hasattr(arr, "Origin"):
                scale += f" + SSArrayNudge / max({norm}; 1e-12)"
            for prop, c in self.motion_paths(path):
                coordinate = f"{self.row_term(arr, c)} + {step}.{c} * ({scale}) + ({getattr(offset, c):.17g})"
                target.setExpression(prop, f"({coordinate}) * 1 mm" if path == "Placement.Base" and not hasattr(arr, "Origin") else coordinate)

    def new_array(self, source, vector, count, divide, oid):
        """An editable native placement plus the spacing relationship of an Nx or /N row."""
        arr = self.doc.addObject("App::Placement", "Array")
        arr.Label = f"{oid} array"
        position = self.board_position(source)
        self.set_row_position(arr, position)
        add_props(arr, SSRole="array", SSOp=oid, SSSource=source.BodyId, Distributed=bool(divide), Count=int(count),
                  Step=V(vector * (1.0 / count) if divide else vector), Span=V(vector if divide else vector * count))
        if divide:
            for c in "xyz":
                arr.setExpression(f"Step.{c}", f"Span.{c} / Count")
        previous = next((a for a in self.arrays_of(source) if a is not arr), None)
        slot = self.row_slot(source)
        if slot is not None:
            path = "Base" if self.is_mirror(source) else "Placement.Base"
            for c in "xyz":
                value = f"{source.Name}.{path}.{c}"
                arr.setExpression(f"Placement.Base.{c}", f"{value} * 1 mm" if path == "Base" else value)
        elif previous is None:
            self.bind_row_to_assembly(arr, self.assembly_of(source))
            if not self.is_mirror(source):
                self.array_follow(source, arr, 0)
        else:
            for c in "xyz":
                arr.setExpression(f"Placement.Base.{c}", f"({self.row_term(previous, c)}) * 1 mm")
        return arr

    def row_members(self, arr, excluding=()):
        return sorted((o for b, o in self.bodies().items()
                       if b not in excluding and getattr(o, "SSArray", "") == arr.Name),
                      key=lambda o: (o.SSArrayIndex, o.BodyId))

    def promote_row_sources(self, source, excluding):
        """Hand each row to its first occupied slot, keeping every survivor's world frame."""
        heirs = []
        arrays = [a for a in self.arrays_of(source) if a.SSSource == source.BodyId]
        for arr in arrays:
            if self.row_members(arr, excluding) and not self.is_mirror(source):
                self.clear_motion(source, "Placement.Base", arr)
        for arr in arrays:
            members = self.row_members(arr, excluding)
            if not members:
                self.release_assembly_row(self.assembly_of(source), arr)
                continue
            heir = members[0]
            heirs.append(heir)
            if hasattr(arr, "Origin"):
                self.detach_array_member(heir)
                arr.SSSource = heir.BodyId
                continue
            old_home = self.assembly_of(source)
            promote_assembly = getattr(old_home, "SSParentArray", "") == arr.Name and self.pulled_pieces(heir)
            position = self.board_position(heir)
            index, nudge, gap = heir.SSArrayIndex, heir.SSArrayNudge, arr.Step
            axis = gap * (1.0 / gap.Length) if gap.Length else V()
            for c in "xyz":
                arr.setExpression(f"Placement.Base.{c}", None)
            self.release_assembly_row(old_home, arr)
            self.set_row_position(arr, position)
            arr.SSSource = heir.BodyId
            if not any(path == "Count" for path, _ in arr.ExpressionEngine):
                arr.Count = max(arr.Count - index, 0)
                if arr.Distributed:
                    if arr.Count:
                        arr.Span = gap * arr.Count
                    else:
                        for c in "xyz":
                            arr.setExpression(f"Step.{c}", None)
                        arr.Step = gap
            self.bind_row_to_assembly(arr, self.assembly_of(heir))
            for member in members:
                new_index = member.SSArrayIndex - index
                new_nudge = member.SSArrayNudge - nudge
                expected = position + gap * new_index + axis * new_nudge
                offsets = [self.motion_value(o, path) - expected for o, path in self.row_motion(member)]
                member.SSArrayIndex = new_index
                self.array_follow(member, arr, new_index, offsets, new_nudge)
            heir.SSArray = ""
            heir.SSArrayNudge = 0.0
            if promote_assembly:
                self.place_assembly_in_row(self.assembly_of(heir), [arr])
        return heirs

    def empty_row_slots(self):
        occupied = {}
        for obj in self.bodies().values():
            name = getattr(obj, "SSArray", "")
            if name:
                occupied.setdefault(name, set()).add(obj.SSArrayIndex)
        offsets = {}
        for arr in self.doc.Objects:
            if getattr(arr, "SSRole", "") != "array" or hasattr(arr, "Origin"):
                continue
            for slot in range(1, arr.Count + 1):
                if slot not in occupied.get(arr.Name, ()):
                    offsets.setdefault(arr.SSSource, []).append(list(arr.Step * slot))
        return offsets

    def row_slot(self, obj):
        name = getattr(obj, "SSArray", "")
        return self.doc.getObject(name) if name else None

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
        if self.is_instance(obj) or (obj.TypeId in ("App::Part", "PartDesign::Body") and getattr(obj, "SSRole", "") == "body"):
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
        if self.is_pd_body(c):
            snap = c.newObject("PartDesign::FeaturePython", "Copy")
        else:
            snap = self.doc.addObject("Part::Feature", "Copy")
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
        """The Cut or Pocket that holds the hole made by push/pull `oid`, and the tool that makes it there."""
        for o in container.Group:
            if o.TypeId == "PartDesign::Pocket":
                ops = set((getattr(o, "SSOps", "") or getattr(o, "SSOp", "")).split(","))
                if oid in ops:
                    return o, o
            if o.TypeId != "Part::Cut":
                continue
            for t in self.tools_of(o):
                src = t.Base if self.is_array(t) else t
                if getattr(src, "SSOp", None) == oid:
                    return o, t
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
        """Move a hole (or a bump) on its board, or copy it: copies become a Draft OrthoArray of the
        cutter, so FreeCAD makes all the holes in one cut and you can change the count there."""
        ref = op["cut"]
        target = self.body(ref["body"])
        c, fr = self.edit_frame(target)
        b, tool = self.cutter_of(c, ref["op"])
        lv = fr.dir(vec(op["vector"]))
        if lv.Length < TOL:
            raise OpError("distance is zero")
        if b.TypeId == "PartDesign::Pocket":
            return self._move_pd_cut(op, ref, c, b, lv)
        before = b.Shape.Volume
        is_array = self.is_array(tool)
        if not op.get("copy", False):
            cutter = tool.Base if is_array else tool       # the extrusion; move what it's made from
            self.shift(cutter.Base, lv)
            self.doc.recompute()
            if b.Base.Shape.common(tool.Shape).Volume < 1e-3:
                raise OpError("moved there, it no longer touches the board")
            return [ref["body"]]
        if is_array:
            raise OpError("this hole is already an array: retype the count right after making it")
        count = int(op.get("count", 1))
        step = lv * (1.0 / count) if op.get("divide", False) else lv
        import Draft
        App.setActiveDocument(self.doc.Name)    # Draft builds in the active document, which may be another model's
        arr = Draft.make_ortho_array(tool, v_x=step, v_y=V(0, 1, 0), v_z=V(0, 0, 1),
                                     n_x=count + 1, n_y=1, n_z=1, use_link=False)
        arr.Label = f"{op['id']} array of {ref['op']}"
        add_props(arr, SSOp=op["id"])
        c.addObject(arr)
        tool.Visibility = False
        arr.Visibility = False
        self.replace_tool(b, tool, arr)
        self.doc.recompute()
        if abs(b.Shape.Volume - before) < 1e-3:
            raise OpError("the copies don't reach the board")
        return [ref["body"]]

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
        if op.get("selection") and not op.get("copy", False):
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
        for t in op["targets"]:
            if t in self.assemblies() and not copy:
                changed += self.move_assembly(self.assemblies()[t], vecv)
                continue
            obj = self.body(t)
            if not copy:
                changed += self.move_selection({**op, "targets": [t]})
                continue
            if op.get("detach") and self.row_slot(obj) is not None:
                self.op_detach({"targets": [t]})
            home = getattr(self.assembly_of(obj), "AssemblyId", "")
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
            obj = self.body(t)
            self.detach_array_member(obj)
            group = self.assembly_of(obj)
            if getattr(group, "SSAnchor", "") == t:
                anchors.add(group)
        for group in anchors:
            self.place_assembly(group)
        return list(targets)

    def op_make_unique(self, op):
        """Make unique (I28): the board gets its own copy of the shared features, so editing it no longer changes
        its siblings. It keeps its place in an array (Q29)."""
        changed = []
        targets = dict.fromkeys(op["targets"])
        for t in op["targets"]:
            for piece in self.pulled_pieces(self.body(t)):
                if self.is_instance(piece):
                    targets.setdefault(piece.BodyId)
        for t in targets:
            link = self.body(t)
            if not self.is_instance(link):
                raise OpError(f"'{t}' isn't linked to anything", about=[t])
            dfn = link.LinkedObject
            assembly = self.assembly_of(link)
            siblings = self.linked_instances(link)
            self.doc.recompute()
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
                self.array_follow(copy, self.doc.getObject(array), index, nudge=nudge)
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
            for bid, obj in list(members.items()):
                slot = self.row_slot(obj)
                if slot is None or slot.SSSource in members:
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
        return nudged + self.move_members(list(members.values()), delta, allow_external=True)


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
