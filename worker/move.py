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

    @classmethod
    def row_position(cls, arr):
        if cls.is_linear_row(arr):
            body = cls.linear_host_body(arr)
            return body.Placement.Base if body is not None else V()
        return arr.Origin if hasattr(arr, "Origin") else arr.Placement.Base

    @classmethod
    def set_row_position(cls, arr, position):
        if cls.is_linear_row(arr):
            body = cls.linear_host_body(arr)
            if body is not None:
                body.Placement = App.Placement(position, body.Placement.Rotation)
        elif hasattr(arr, "Origin"):  # files awaiting the A47 updater
            arr.Origin = position
        else:
            arr.Placement = App.Placement(position, arr.Placement.Rotation)

    @classmethod
    def row_term(cls, arr, axis):
        if cls.is_linear_row(arr):
            body = cls.linear_host_body(arr)
            return f"{body.Name}.Placement.Base.{axis} / 1 mm" if body is not None else "0"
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

    def _make_linear_pattern_row(self, body, vecv, count, divide, oid, new_ids):
        """A56: a row of a single PartDesign::Body is a native PartDesign::LinearPattern in that Body
        (Mode Spacing for Nx, Extent for /N, AllowCompound=True, per-gap Spacings for nudges)."""
        bid = body.BodyId
        source_label = body.Label
        hidden = bool(getattr(body, "SSHidden", False))
        pulled_from = getattr(body, "SSPulledFrom", "")
        step_world = vecv * (1.0 / count) if divide else vecv
        rot_inv = body.Placement.Rotation.inverted()
        local_step = rot_inv.multVec(step_world)
        local_span = rot_inv.multVec(vecv if divide else vecv * count)
        existing_ids = set(self.bodies().keys())
        members = [{"id": bid, "index": 0, "label": source_label, "hidden": hidden,
                    "nudge": 0.0, "external": False, "deleted": False,
                    **({"pulled_from": pulled_from} if pulled_from else {})}]
        created = []
        for i in range(1, count + 1):
            nid = new_ids.pop(0) if new_ids else f"{bid}_{i + 1}"
            if nid in existing_ids or nid in created:
                raise OpError(f"body id '{nid}' already exists", about=[nid])
            created.append(nid)
            members.append({"id": nid, "index": i, "label": board_label(nid), "hidden": False,
                            "nudge": 0.0, "external": False, "deleted": False})
        body.AllowCompound = True
        body.SSRole = "pattern-host"
        lp = body.newObject("PartDesign::LinearPattern", "LinearPattern")
        lp.Label = f"{source_label} row"
        lp.TransformMode = "Whole shape"
        u = unit(local_step) if local_step.Length > 1e-12 else V(1, 0, 0)
        axis = next((i for i in range(3) if abs(abs(u[i]) - 1.0) < 1e-6), None)
        if axis is not None and getattr(body, "Origin", None) is not None:
            role = ("X_Axis", "Y_Axis", "Z_Axis")[axis]
            ax_obj = next((f for f in body.Origin.OriginFeatures if f.Role == role), None)
            lp.Direction = (ax_obj, [""])
            lp.Reversed = bool(u[axis] < 0)
        else:
            dl = body.newObject("PartDesign::Line", "RowAxis")
            dl.Label = f"{source_label} row axis"
            dl.Placement = App.Placement(V(), App.Rotation(V(0, 0, 1), u))
            dl.Visibility = False
            lp.Direction = (dl, [""])
            lp.Reversed = False
        lp.Mode = 0 if divide else 1  # 0 = Extent (/N), 1 = Spacing (Nx)
        lp.Offset = local_step.Length
        lp.Length = local_span.Length
        lp.Occurrences = count + 1
        lp.Spacings = [-1.0] * count
        self.set_tip(body, lp)
        add_props(lp, SSRole="array", SSArrayKind="linear", SSOp=oid, SSSource=bid,
                  Distributed=bool(divide), Span=local_span, SSStep=local_step,
                  SSMembers=json.dumps(members, separators=(",", ":")))
        return lp, [bid] + created

    def _rebuild_linear_spacings(self, lp):
        """Recompute lp.Spacings from live entries' logical indices and nudges after an Offset/Length edit."""
        entries = self.draft_entries(lp)
        live = [e for e in entries if not e.get("deleted") and not e.get("external")]
        occ = len(live)
        if occ <= 1:
            lp.Spacings = []
            return
        g_def = self.linear_row_default_gap(lp)
        positions = [g_def * int(e.get("index", i)) + float(e.get("nudge", 0.0) or 0.0) for i, e in enumerate(live)]
        sp = []
        for k in range(occ - 1):
            gap = positions[k + 1] - positions[k]
            sp.append(-1.0 if abs(gap - g_def) < 1e-6 else float(gap))
        lp.Spacings = sp

    def nudge_linear_row_member(self, member, nudge):
        """A56: an along-axis bump updates PartDesign::LinearPattern.Spacings directly (zero extra objects)."""
        lp = member.arr
        k = member.slot_idx
        occ = int(lp.Occurrences)
        gaps = self.linear_row_gaps(lp)
        if k <= 0 or k >= occ:
            raise OpError(f"cannot nudge slot {k} of '{lp.Label}'", about=[member.BodyId])
        new_before = gaps[k - 1] + nudge
        new_after = (gaps[k] - nudge) if k < occ - 1 else None
        if new_before < TOL or (new_after is not None and new_after < TOL):
            # Gap would invert past a neighbour: fall back to PointArray.
            return None
        g_def = self.linear_row_default_gap(lp)
        sp = list(lp.Spacings)
        while len(sp) < occ - 1:
            sp.append(-1.0)
        sp[k - 1] = -1.0 if abs(new_before - g_def) < 1e-6 else float(new_before)
        if new_after is not None:
            sp[k] = -1.0 if abs(new_after - g_def) < 1e-6 else float(new_after)
        lp.Spacings = sp[:occ - 1]
        entries = self.draft_entries(lp)
        for e in entries:
            if e.get("id") == member.BodyId:
                e["nudge"] = float(e.get("nudge", 0.0) or 0.0) + float(nudge)
                break
        self._set_draft_entries(lp, entries)
        return lp

    def _remove_linear_slot(self, lp, slot_idx, bid, *, mark_key="deleted"):
        """A56: remove slot `slot_idx` from a PartDesign::LinearPattern by decrementing Occurrences and
        merging its two adjacent gaps in Spacings so no other copy moves."""
        occ = int(lp.Occurrences)
        gaps = self.linear_row_gaps(lp)
        g_def = self.linear_row_default_gap(lp)
        sp = list(lp.Spacings)
        while len(sp) < occ - 1:
            sp.append(-1.0)
        if 0 < slot_idx < occ - 1:
            merged = gaps[slot_idx - 1] + gaps[slot_idx]
            new_sp = sp[:slot_idx - 1] + [float(merged)] + sp[slot_idx + 1:]
        elif slot_idx == occ - 1:
            new_sp = sp[:-1]
        else:
            new_sp = sp[1:]
        lp.Occurrences = max(occ - 1, 1)
        lp.Spacings = new_sp[:max(lp.Occurrences - 1, 0)]
        if str(getattr(lp, "Mode", "")) == "Extent" and lp.Occurrences > 1:
            new_gaps = [float(x) if x >= 0.0 else g_def for x in lp.Spacings]
            lp.Length = sum(new_gaps)
        entries = self.draft_entries(lp)
        for e in entries:
            if e.get("id") == bid:
                e[mark_key] = True
                break
        self._set_draft_entries(lp, entries)

    @staticmethod
    def rebind_outside_through(dependents, pattern_name, body):
        """Point row conversion leaves the stock and its outside through expressions live."""
        prefix = f"{pattern_name}.BaseFeature."
        for feature in dependents:
            if feature.TypeId == "Part::Cut":
                for prop, expression in feature.Tool.ExpressionEngine:
                    if prefix in expression:
                        feature.Tool.setExpression(prop, expression.replace(prefix, f"{body.Name}.Tip."))

    def rebind_outside_row(self, dependents, old_frame, row):
        """Keep the stack and its row coordinates when a native row changes representation."""
        for obj in dependents:
            obj.SSOutsideScope = row
            if obj.SSRole == "body":
                placed = obj
            elif obj.TypeId == "Part::Compound":
                placed = None
                if self.outside_base(obj) == old_frame:
                    obj.Links = [row, *obj.Links[1:]]
            else:
                tool = obj.Tool
                placed = tool if hasattr(tool, "SSLocalPlacement") else tool.Base
                if obj.Base == old_frame:
                    obj.Base = row
            if placed is not None:
                placed.setExpression("Placement", f"{row.Name}.Placement * SSLocalPlacement")

    def convert_linear_to_point(self, lp):
        """A56: convert a PartDesign::LinearPattern row to a Draft Point Link Array of the Body
        (Body hidden, Base=Body, Draft Points in Stations compound, X/Y/Z driven by upstream VarSet IntervalX)."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        body = self.linear_host_body(lp)
        row_placement = body.Placement
        row_label = lp.Label
        u = self.linear_row_axis_local(lp)
        g_def = self.linear_row_default_gap(lp)
        local_step = u * g_def
        gaps = self.linear_row_gaps(lp)
        active = self.draft_active_slots(lp)
        entries = self.draft_entries(lp)
        lp_name = lp.Name
        outside = self.outside_dependents(lp)
        post_pattern = self.take_post_pattern_pushes(body, lp)
        self.rebind_outside_through(outside, lp_name, body)
        lp_op = lp.SSOp
        lp_source = lp.SSSource
        lp_dist = bool(getattr(lp, "Distributed", False))
        lp_span = V(getattr(lp, "Span", V()))

        # Strip LinearPattern (and any RowAxis datum line) from Body so Body is a clean single-board definition.
        base_feat = lp.BaseFeature
        row_axis = lp.Direction[0] if (lp.Direction and lp.Direction[0] is not None
                                       and lp.Direction[0].TypeId == "PartDesign::Line") else None
        body.Tip = base_feat
        body.removeObject(lp)
        self.doc.removeObject(lp.Name)
        if row_axis is not None:
            body.removeObject(row_axis)
            self.doc.removeObject(row_axis.Name)
        if base_feat is not None:
            base_feat.Visibility = True
        body.AllowCompound = False
        body.SSRole = "definition"
        body.ComponentName = lp_source
        body.Placement = App.Placement()
        body.Visibility = False

        # Upstream VarSet holds editable IntervalX for regular/nudged Draft Points.
        spacing = self.doc.addObject("App::VarSet", "RowSpacing")
        spacing.Label = f"{row_label} spacing"
        spacing.addProperty("App::PropertyVectorDistance", "IntervalX", "Draft")
        spacing.IntervalX = local_step
        stations = self.doc.addObject("Part::Compound", "Stations")
        stations.Label = f"{row_label} stations"
        stations.Visibility = False

        active_by_id = {e["id"]: (slot_idx, e) for slot_idx, e in active}
        station_links = []
        new_entries = []
        station_by_id = {}
        for entry in entries:
            e = dict(entry)
            bid = e["id"]
            if e.get("deleted"):
                new_entries.append(e)
                continue
            idx = int(e.get("index", 0))
            nudge = float(e.get("nudge", 0.0) or 0.0)
            if bid in active_by_id:
                slot_idx, _ = active_by_id[bid]
                p = u * sum(gaps[:slot_idx])
            else:
                p = local_step * idx + u * nudge
            pt = Draft.make_point(p.x, p.y, p.z)
            pt.Label = f"Station {idx + 1}"
            pt.Visibility = False
            self._bind_station_to_spacing(pt, spacing, idx, nudge=nudge)
            e["station"] = pt.Name
            station_by_id[bid] = pt.Name
            if not e.get("external"):
                station_links.append(pt)
            new_entries.append(e)
        stations.Links = station_links
        self.doc.recompute()
        pa = Draft.make_point_array(body, stations, use_link=True)
        pa.Label = row_label
        pa.Placement = row_placement
        pa.AlwaysSyncPlacement = True
        pa.ExpandArray = False
        body.Visibility = False
        add_props(pa, SSRole="array", SSArrayKind="point", SSOp=lp_op, SSSource=lp_source,
                  Distributed=lp_dist, Span=lp_span, SSStep=local_step,
                  SSMembers=json.dumps(new_entries, separators=(",", ":")))
        pa.addProperty("App::PropertyLink", "SSSpacing", "Napkin")
        pa.SSSpacing = spacing
        asm = self.assembly_of(body)
        if asm is not None:
            asm.removeObject(body)
            asm.addObject(pa)
            self.bind_row_to_assembly(pa, asm)
        for o in list(self.doc.Objects):
            if getattr(o, "SSArray", "") == lp_name:
                o.SSArray = pa.Name
                key_id = getattr(o, "SSMirrorOf", "") or getattr(o, "BodyId", "")
                st = station_by_id.get(key_id, "")
                self._bind_external_to_draft_row(o, pa, int(getattr(o, "SSArrayIndex", 0)), st)
        self.restore_post_pattern_pushes(pa, post_pattern, outside)
        self.rebind_outside_row(outside, body, pa)
        return pa

    def _make_draft_ortho_row(self, obj, vecv, count, divide, oid, new_ids):
        """Create a native Draft Ortho Link Array for a Move-copy row of a Body or component link (H317)."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        bid = obj.BodyId
        source_placement = obj.Placement
        source_label = obj.Label
        hidden = bool(getattr(obj, "SSHidden", False))
        asm = self.assembly_of(obj)
        pulled_from = getattr(obj, "SSPulledFrom", "")
        old_link = None
        if obj.TypeId == "App::Link":
            dfn = obj.LinkedObject
            old_link = obj
            if asm is not None:
                asm.removeObject(obj)
            mirrors = [o for o in obj.InList if self.is_mirror(o) and o.Source == obj]
            wrappers = [w for w in obj.InList if getattr(w, "SSRole", "") == "mirror-input"]
        else:
            dfn = obj
            mirrors = [o for o in dfn.InList if self.is_mirror(o) and o.Source == dfn]
            wrappers = []
            if asm is not None:
                asm.removeObject(dfn)
            self.clear_motion(dfn, "Placement.Base", self.assembly_pose(asm))
            dfn.SSRole = "definition"
            dfn.ComponentName = bid
            set_label(dfn, source_label)
            dfn.Placement = App.Placement()
            dfn.Visibility = False
        step_world = vecv * (1.0 / count) if divide else vecv
        rot_inv = source_placement.Rotation.inverted()
        local_step = rot_inv.multVec(step_world)
        local_span = rot_inv.multVec(vecv if divide else vecv * count)
        existing_ids = set(self.bodies().keys())
        members = [{"id": bid, "index": 0, "label": source_label, "hidden": hidden,
                    "station": "", "external": False, "deleted": False,
                    **({"pulled_from": pulled_from} if pulled_from else {})}]
        created = []
        for i in range(1, count + 1):
            nid = new_ids.pop(0) if new_ids else f"{bid}_{i + 1}"
            if nid in existing_ids or nid in created:
                raise OpError(f"body id '{nid}' already exists", about=[nid])
            created.append(nid)
            members.append({"id": nid, "index": i, "label": board_label(nid), "hidden": False,
                            "station": "", "external": False, "deleted": False})
        arr = Draft.make_ortho_array(dfn, v_x=local_step, v_y=V(0, 1, 0), v_z=V(0, 0, 1),
                                     n_x=count + 1, n_y=1, n_z=1, use_link=True)
        arr.Label = f"{source_label} row"
        arr.Placement = source_placement
        arr.AlwaysSyncPlacement = True
        arr.ExpandArray = False
        dfn.Visibility = False
        add_props(arr, SSRole="array", SSArrayKind="ortho", SSOp=oid, SSSource=bid,
                  Distributed=bool(divide), Span=local_span, SSStep=local_step,
                  SSMembers=json.dumps(members, separators=(",", ":")))
        if divide and count >= 1:
            for c in "xyz":
                arr.setExpression(f"IntervalX.{c}", f"Span.{c} * 1 mm / (NumberX - 1)")
        if asm is not None:
            asm.addObject(arr)
            self.bind_row_to_assembly(arr, asm)
        if mirrors or wrappers:
            # Keep a hidden placed link for any pre-existing mirror referencing the original board.
            if old_link is not None:
                old_link.SSRole = "source"
                old_link.BodyId = ""
                old_link.Visibility = False
                self._bind_external_to_draft_row(old_link, arr, 0)
            else:
                src_link = self.new_link(dfn, "", source_placement)
                src_link.SSRole = "source"
                src_link.Visibility = False
                self._bind_external_to_draft_row(src_link, arr, 0)
                for m in mirrors:
                    m.Source = self.mirror_input(src_link, m.BodyId)
        elif old_link is not None:
            old_link.BodyId = ""
            old_link.SSRole = "replaced-by-array"
            self.doc.removeObject(old_link.Name)
        return arr, [bid] + created

    def _make_draft_component_row(self, comp, targets, vecv, count, divide, oid, new_ids, group_ids):
        """Create a native Draft Ortho Link Array of a multi-Body App::Part component (H317)."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        comp_aid = comp.AssemblyId
        comp_label = comp.Label
        comp_placement = comp.Placement
        pose = self.assembly_pose(comp)
        sub_bodies = [self.body(t) for t in targets]
        # Preserve each sub-body's placement relative to comp.
        for b in sub_bodies:
            if pose is not None:
                self.clear_motion(b, "Placement.Base", pose)
        if pose is not None:
            comp.SSPose = None
            self.doc.removeObject(pose.Name)
        comp.SSRole = "component-definition"
        comp.Visibility = False
        comp.Placement = App.Placement()
        for b in sub_bodies:
            b.SSRole = "component-part"
        step_world = vecv * (1.0 / count) if divide else vecv
        rot_inv = comp_placement.Rotation.inverted()
        local_step = rot_inv.multVec(step_world)
        local_span = rot_inv.multVec(vecv if divide else vecv * count)
        existing_ids = set(self.bodies().keys())
        # Station 0 uses the original BodyIds; stations 1..count consume new_ids per target in target order.
        per_target_ids = {t: [t] for t in targets}
        created = []
        for t in targets:
            for i in range(1, count + 1):
                nid = new_ids.pop(0) if new_ids else f"{t}_{i + 1}"
                if nid in existing_ids or nid in created:
                    raise OpError(f"body id '{nid}' already exists", about=[nid])
                per_target_ids[t].append(nid)
                created.append(nid)
        members = []
        for i in range(count + 1):
            aid = comp_aid if i == 0 else group_ids[i - 1]
            parts = []
            id_map = {t: per_target_ids[t][i] for t in targets}
            for b, t in zip(sub_bodies, targets):
                pf = getattr(b, "SSPulledFrom", "")
                parts.append({
                    "id": id_map[t],
                    "body_name": b.Name,
                    "label": b.Label if i == 0 else board_label(id_map[t]),
                    "hidden": bool(getattr(b, "SSHidden", False)) if i == 0 else False,
                    "pulled_from": id_map.get(pf, "") if pf else "",
                })
            members.append({
                "id": parts[0]["id"],
                "index": i,
                "assembly_id": aid,
                "assembly_label": comp_label if i == 0 else aid,
                "station": "",
                "external": False,
                "deleted": False,
                "parts": parts,
            })
        arr = Draft.make_ortho_array(comp, v_x=local_step, v_y=V(0, 1, 0), v_z=V(0, 0, 1),
                                     n_x=count + 1, n_y=1, n_z=1, use_link=True)
        arr.Label = f"{comp_label} row"
        arr.Placement = comp_placement
        arr.AlwaysSyncPlacement = True
        arr.ExpandArray = False
        comp.Visibility = False
        add_props(arr, SSRole="array", SSArrayKind="ortho", SSOp=oid, SSSource=targets[0],
                  Distributed=bool(divide), Span=local_span, SSStep=local_step,
                  SSMembers=json.dumps(members, separators=(",", ":")))
        if divide and count >= 1:
            for c in "xyz":
                arr.setExpression(f"IntervalX.{c}", f"Span.{c} * 1 mm / (NumberX - 1)")
        return arr, list(targets) + created

    def _bind_external_to_draft_row(self, obj, arr, index, station_name="", extra_offset=None, nudge=0.0):
        """Bind a standalone body (e.g. Made Unique copy) to follow a native row."""
        host = self.linear_host_body(arr) if self.is_linear_row(arr) else arr
        rot_id = host.Placement.Rotation.isIdentity(1e-9)
        extra = V(extra_offset) if extra_offset is not None else V()
        if not hasattr(obj, "SSArrayNudge"):
            add_props(obj, SSArrayNudge=0.0)
        obj.SSArrayNudge = float(nudge)
        if self.is_linear_row(arr) and rot_id:
            u = self.linear_row_axis_local(arr)
            offset = obj.Placement.Base - host.Placement.Base
            for c in "xyz":
                oc = getattr(offset, c)
                obj.setExpression(f"Placement.Base.{c}", f"{host.Name}.Placement.Base.{c} + ({oc:.17g}) * 1 mm")
        elif self.is_point_row(arr) and station_name and rot_id:
            for c, C in zip("xyz", "XYZ"):
                ec = getattr(extra, c)
                suffix = f" + ({ec:.17g}) * 1 mm" if abs(ec) > 1e-12 else ""
                obj.setExpression(f"Placement.Base.{c}", f"{arr.Name}.Placement.Base.{c} + {station_name}.{C}{suffix}")
        elif self.is_ortho_row(arr) and rot_id:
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
    def _bind_station_to_spacing(vertex, spacing, index, nudge=0.0):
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

    def convert_ortho_to_point(self, arr):
        """Convert a Draft Ortho Link Array (component or linked-board row) to a Draft Point Link Array."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        step = V(arr.IntervalX)
        spacing = self.doc.addObject("App::VarSet", "RowSpacing")
        spacing.Label = f"{arr.Label} spacing"
        spacing.addProperty("App::PropertyVectorDistance", "IntervalX", "Draft")
        spacing.IntervalX = step
        stations = self.doc.addObject("Part::Compound", "Stations")
        stations.Label = f"{arr.Label} stations"
        stations.Visibility = False
        station_links = []
        new_entries = []
        station_by_id = {}
        for slot_idx, entry in self.draft_active_slots(arr):
            e = dict(entry)
            if e.get("deleted"):
                new_entries.append(e)
                continue
            idx = int(e.get("index", slot_idx))
            nudge = float(e.get("nudge", 0.0) or 0.0)
            axis = unit(step) if step.Length >= TOL else V()
            p = step * idx + axis * nudge
            pt = Draft.make_point(p.x, p.y, p.z)
            pt.Label = f"Station {idx + 1}"
            pt.Visibility = False
            self._bind_station_to_spacing(pt, spacing, idx, nudge=nudge)
            e["station"] = pt.Name
            station_by_id[e["id"]] = pt.Name
            for part in e.get("parts", ()):
                station_by_id[part["id"]] = pt.Name
            if not e.get("external"):
                station_links.append(pt)
            new_entries.append(e)
        stations.Links = station_links
        self.doc.recompute()
        pa = Draft.make_point_array(arr.Base, stations, use_link=True)
        pa.Label = arr.Label
        pa.Placement = arr.Placement
        pa.AlwaysSyncPlacement = True
        pa.ExpandArray = False
        pa.Base.Visibility = False
        add_props(pa, SSRole="array", SSArrayKind="point", SSOp=arr.SSOp, SSSource=arr.SSSource,
                  Distributed=bool(getattr(arr, "Distributed", False)),
                  Span=V(getattr(arr, "Span", V())), SSStep=step,
                  SSMembers=json.dumps(new_entries, separators=(",", ":")))
        pa.addProperty("App::PropertyLink", "SSSpacing", "Napkin")
        pa.SSSpacing = spacing
        asm = self.assembly_of(arr)
        if asm is not None:
            asm.removeObject(arr)
            asm.addObject(pa)
            self.bind_row_to_assembly(pa, asm)
        for o in list(self.doc.Objects):
            if getattr(o, "SSArray", "") == arr.Name:
                o.SSArray = pa.Name
                key_id = getattr(o, "SSMirrorOf", "") or getattr(o, "BodyId", "")
                st = station_by_id.get(key_id, "")
                self._bind_external_to_draft_row(o, pa, int(getattr(o, "SSArrayIndex", 0)), st)
        self.rebind_outside_row(self.outside_dependents(arr), arr, pa)
        self.doc.removeObject(arr.Name)
        return pa

    def move_draft_station(self, obj, delta):
        """A56: along-axis bump on LinearPattern updates Spacings directly; off-axis move converts to
        Draft Point Link Array (leaving a dashed ghost at its old slot, A55)."""
        arr = obj.arr if self.is_array_member(obj) else self.row_slot(obj)
        bid = obj.BodyId
        gap = self.row_step(arr)
        is_axial = False
        nudge = 0.0
        if gap.Length >= TOL:
            axis = unit(gap)
            nudge = delta.dot(axis)
            is_axial = (delta - axis * nudge).Length <= TOL
        if self.is_linear_row(arr):
            if is_axial and self.is_array_member(obj):
                res = self.nudge_linear_row_member(obj, nudge)
                if res is not None:
                    return res, ""
            arr = self.convert_linear_to_point(arr)
        elif self.is_ortho_row(arr):
            arr = self.convert_ortho_to_point(arr)
        entries = self.draft_entries(arr)
        st_name = ""
        target_entry = None
        for e in entries:
            if "parts" in e:
                if any(p["id"] == bid for p in e["parts"]):
                    st_name = e.get("station", "")
                    target_entry = e
                    break
            elif e.get("id") == bid:
                st_name = e.get("station", "")
                target_entry = e
                break
        v = self.doc.getObject(st_name) if st_name else None
        if v is None:
            raise OpError(f"station for '{bid}' not found", about=[bid])
        spacing = getattr(arr, "SSSpacing", None)
        if is_axial and not target_entry.get("off_axis") and spacing is not None:
            new_nudge = float(target_entry.get("nudge", 0.0) or 0.0) + nudge
            target_entry["nudge"] = new_nudge
            self._bind_station_to_spacing(v, spacing, int(target_entry.get("index", 0)), nudge=new_nudge)
            self._set_draft_entries(arr, entries)
            return arr, st_name
        cur_pos = V(v.X.Value, v.Y.Value, v.Z.Value)
        for C in "XYZ":
            v.setExpression(C, None)
        local_delta = arr.Placement.Rotation.inverted().multVec(delta)
        new_pos = cur_pos + local_delta
        v.X, v.Y, v.Z = new_pos.x, new_pos.y, new_pos.z
        target_entry["off_axis"] = True
        self._set_draft_entries(arr, entries)
        return arr, st_name

    def _draft_array_number(self, arr, source, number, new_ids):
        """Change the board count of a LinearPattern, Ortho, or Point row (H292 + A56)."""
        changed = [m.BodyId for m in self.row_members(arr)]
        entries = self.draft_entries(arr)
        if self.is_linear_row(arr):
            live = [e for e in entries if not e.get("deleted")]
            old_n = len(live)
            if number < old_n:
                keep = live[:number]
                drop = live[number:]
                doomed_ext = [e["id"] for e in drop if e.get("external") and e["id"] in self.bodies()]
                if doomed_ext:
                    self.op_delete({"targets": doomed_ext})
                self._set_draft_entries(arr, keep)
                new_occ = sum(1 for e in keep if not e.get("external"))
                arr.Occurrences = max(new_occ, 1)
                self._rebuild_linear_spacings(arr)
                if not getattr(arr, "Distributed", False):
                    arr.Length = arr.Offset.Value * max(arr.Occurrences - 1, 0)
            elif number > old_n:
                existing = set(self.bodies().keys())
                next_idx = (max(int(e.get("index", 0)) for e in live) + 1) if live else 0
                for k in range(old_n, number):
                    idx = next_idx + (k - old_n)
                    nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{idx + 1}"
                    if nid in existing:
                        raise OpError(f"'{nid}' is already a board", about=[source.BodyId])
                    existing.add(nid)
                    live.append({"id": nid, "index": idx, "label": board_label(nid),
                                 "hidden": False, "nudge": 0.0, "external": False, "deleted": False})
                    changed.append(nid)
                self._set_draft_entries(arr, live)
                new_occ = sum(1 for e in live if not e.get("external"))
                arr.Occurrences = max(new_occ, 1)
                self._rebuild_linear_spacings(arr)
                if not getattr(arr, "Distributed", False):
                    arr.Length = arr.Offset.Value * max(arr.Occurrences - 1, 0)
            return list(dict.fromkeys([source.BodyId] + changed))
        if self.is_ortho_row(arr):
            old_n = int(arr.NumberX)
            if number < old_n:
                doomed_ext = [o.BodyId for o in self.doc.Objects
                              if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name
                              and int(getattr(o, "SSArrayIndex", 0)) >= number]
                if doomed_ext:
                    self.op_delete({"targets": doomed_ext})
                entries = [e for i, e in enumerate(entries) if i < number]
                self._set_draft_entries(arr, entries)
                if getattr(arr, "Distributed", False):
                    if number == 1:
                        step = V(arr.IntervalX)
                        for c in "xyz":
                            arr.setExpression(f"IntervalX.{c}", None)
                        arr.IntervalX = step
                    elif not any(p.startswith("IntervalX") for p, _ in arr.ExpressionEngine):
                        for c in "xyz":
                            arr.setExpression(f"IntervalX.{c}", f"Span.{c} * 1 mm / (NumberX - 1)")
                arr.NumberX = number
                if not getattr(arr, "Distributed", False):
                    arr.Span = V(arr.IntervalX) * (number - 1)
            elif number > old_n:
                if getattr(arr, "Distributed", False) and not any(p.startswith("IntervalX") for p, _ in arr.ExpressionEngine):
                    for c in "xyz":
                        arr.setExpression(f"IntervalX.{c}", f"Span.{c} * 1 mm / (NumberX - 1)")
                existing = set(self.bodies().keys())
                for i in range(old_n, number):
                    nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{i + 1}"
                    if nid in existing:
                        raise OpError(f"'{nid}' is already a board", about=[source.BodyId])
                    existing.add(nid)
                    entries.append({"id": nid, "index": i, "label": board_label(nid),
                                    "hidden": False, "station": "", "external": False, "deleted": False})
                    changed.append(nid)
                self._set_draft_entries(arr, entries)
                arr.NumberX = number
                if not getattr(arr, "Distributed", False):
                    arr.Span = V(arr.IntervalX) * (number - 1)
            return list(dict.fromkeys([source.BodyId] + changed))
        # Point Link Array: shrink or grow the station list while keeping surviving moved stations intact.
        stations = arr.PointObject
        live = [e for e in entries if not e.get("deleted")]
        old_n = len(live)
        if number < old_n:
            keep = live[:number]
            drop = live[number:]
            doomed_ext = [e["id"] for e in drop if e.get("external") and e["id"] in self.bodies()]
            if doomed_ext:
                self.op_delete({"targets": doomed_ext})
            drop_stations = {e.get("station", "") for e in drop if e.get("station")}
            stations.Links = [v for v in stations.Links if v.Name not in drop_stations]
            for st_name in drop_stations:
                if self.doc.getObject(st_name) is not None:
                    self.doc.removeObject(st_name)
            self._set_draft_entries(arr, keep)
        elif number > old_n:
            import Draft
            App.setActiveDocument(self.doc.Name)
            step = V(arr.Span) * (1.0 / (number - 1)) if (getattr(arr, "Distributed", False) and number > 1) else V(arr.SSStep)
            links = list(stations.Links)
            existing = set(self.bodies().keys())
            next_idx = (max(int(e.get("index", 0)) for e in live) + 1) if live else 0
            for k in range(old_n, number):
                idx = next_idx + (k - old_n)
                nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{idx + 1}"
                if nid in existing:
                    raise OpError(f"'{nid}' is already a board", about=[source.BodyId])
                existing.add(nid)
                v = Draft.make_point(p.x, p.y, p.z)
                v.Label = f"Station {idx + 1}"
                v.Visibility = False
                spacing = getattr(arr, "SSSpacing", None)
                if spacing is not None:
                    self._bind_station_to_spacing(v, spacing, idx, nudge=0.0)
                links.append(v)
                live.append({"id": nid, "index": idx, "label": board_label(nid),
                             "hidden": False, "station": v.Name, "external": False, "deleted": False})
                changed.append(nid)
            stations.Links = links
            self._set_draft_entries(arr, live)
        return list(dict.fromkeys([source.BodyId] + changed))

    def detach_draft_member(self, member):
        """Materialize standalone App::Link(s) for a native row member (or component station) and remove its slot."""
        arr = member.arr
        if self.is_linear_row(arr):
            # Convert LinearPattern -> Point Link Array first so Body becomes a clean single-solid definition,
            # then detach this member as an App::Link to that shared Body definition.
            bid = member.BodyId
            self.convert_linear_to_point(arr)
            member = self.body(bid)
            arr = member.arr
        asm = self.assembly_of(arr)
        entries = self.draft_entries(arr)
        if member._part is not None:
            # Multi-Body component station: materialize links for every part in this station and keep their assembly.
            entry = member._entry
            aid = entry.get("assembly_id", "")
            aid_label = entry.get("assembly_label", "") or aid
            local_pl = self.draft_slot_local_placement(arr, member.slot_idx, entry)
            station_pl = arr.Placement.multiply(local_pl)
            links = []
            for p in entry.get("parts", ()):
                sub = self.doc.getObject(p["body_name"])
                if sub is None:
                    continue
                pl = station_pl.multiply(sub.Placement)
                link = self.new_link(sub, p["id"], pl, array="", index=0)
                set_label(link, p.get("label") or board_label(p["id"]))
                link.SSHidden = bool(p.get("hidden", False))
                if p.get("pulled_from"):
                    add_props(link, SSPulledFrom=p["pulled_from"])
                links.append(link)
            if self.is_point_row(arr):
                stations = arr.PointObject
                st_name = entry.get("station", "")
                kept = [e for e in entries if e.get("assembly_id") != aid]
                if st_name:
                    stations.Links = [v for v in stations.Links if v.Name != st_name]
                    if self.doc.getObject(st_name) is not None:
                        self.doc.removeObject(st_name)
                self._set_draft_entries(arr, kept)
            else:
                for e in entries:
                    if e.get("assembly_id") == aid:
                        e["deleted"] = True
                        break
                self._set_draft_entries(arr, entries)
            if aid and len(links) >= 2:
                self.op_make_assembly({"targets": [l.BodyId for l in links], "new_id": aid, "name": aid_label})
            return links[0] if links else None
        link = self.new_link(member.LinkedObject, member.BodyId, member.Placement, array="", index=0)
        set_label(link, member.Label)
        link.SSHidden = member.SSHidden
        if member.SSPulledFrom:
            add_props(link, SSPulledFrom=member.SSPulledFrom)
        if asm is not None:
            asm.addObject(link)
            self.bind_assembly_member(link, asm)
        if self.is_point_row(arr):
            stations = arr.PointObject
            st_name = ""
            kept = []
            for e in entries:
                if e.get("id") == member.BodyId:
                    st_name = e.get("station", "")
                else:
                    kept.append(e)
            if st_name:
                stations.Links = [v for v in stations.Links if v.Name != st_name]
                if self.doc.getObject(st_name) is not None:
                    self.doc.removeObject(st_name)
            self._set_draft_entries(arr, kept)
        else:
            for e in entries:
                if e.get("id") == member.BodyId:
                    e["deleted"] = True
                    break
            self._set_draft_entries(arr, entries)
        return link

    def delete_draft_member(self, member, excluding):
        """Delete one member from a Draft Link Array, promoting the first survivor if it was the source."""
        arr = member.arr
        bid = member.BodyId
        is_source = (arr.SSSource == bid)
        entries = self.draft_entries(arr)
        if self.is_linear_row(arr):
            body = self.linear_host_body(arr)
            if is_source:
                survivors = [m for m in self.row_members(arr, excluding)]
                if not survivors:
                    arr.SSRole = "deleted"
                    if body is not None:
                        body.SSRole = "deleted"
                    return []
                heir = survivors[0]
                heir_bid = heir.BodyId
                heir_pl = heir.Placement
                heir_idx = int(heir.SSArrayIndex)
                heir_nudge = float(getattr(heir, "SSArrayNudge", 0.0) or 0.0)
                if body is not None:
                    body.Placement = heir_pl
                arr.SSSource = heir_bid
                occ = int(arr.Occurrences)
                sp = list(arr.Spacings)
                while len(sp) < occ - 1:
                    sp.append(-1.0)
                drop_slots = heir.slot_idx if self.is_array_member(heir) else 1
                new_occ = max(occ - drop_slots, 1)
                new_sp = sp[drop_slots:]
                arr.Occurrences = new_occ
                arr.Spacings = new_sp[:max(new_occ - 1, 0)]
                if str(getattr(arr, "Mode", "")) == "Extent" and new_occ > 1:
                    g_def = self.linear_row_default_gap(arr)
                    arr.Length = sum(float(x) if x >= 0.0 else g_def for x in arr.Spacings)
                remaining = []
                for e in entries:
                    idx = int(e.get("index", 0))
                    if idx < heir_idx or e.get("id") == bid:
                        continue
                    ne = dict(e)
                    ne["index"] = idx - heir_idx
                    ne["nudge"] = float(ne.get("nudge", 0.0) or 0.0) - heir_nudge
                    remaining.append(ne)
                self._set_draft_entries(arr, remaining)
                for o in list(self.doc.Objects):
                    if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name:
                        o.SSArrayIndex = max(int(o.SSArrayIndex) - heir_idx, 0)
                        self._bind_external_to_draft_row(o, arr, o.SSArrayIndex, nudge=float(getattr(o, "SSArrayNudge", 0.0)) - heir_nudge)
                return [heir]
            self._remove_linear_slot(arr, member.slot_idx, bid, mark_key="deleted")
            return []
        if member._part is not None:
            # Multi-Body component station: mark the part deleted, and promote if deleting the source station.
            if is_source:
                survivors = [m for m in self.row_members(arr, excluding)
                             if m.slot_idx != member.slot_idx and not getattr(m, "SSPulledFrom", "")]
                if not survivors:
                    survivors = [m for m in self.row_members(arr, excluding) if m.slot_idx != member.slot_idx]
                if not survivors:
                    arr.SSRole = "deleted"
                    if self.is_point_row(arr) and getattr(arr, "PointObject", None) is not None:
                        arr.PointObject.SSRole = "deleted"
                    return []
                heir = survivors[0]
                if self.is_ortho_row(arr):
                    shift_slots = heir.slot_idx
                    arr.Placement = arr.Placement.multiply(self.draft_slot_local_placement(arr, shift_slots, heir._entry))
                    arr.SSSource = heir.BodyId
                    remaining = []
                    for i, e in enumerate(entries):
                        if i < shift_slots:
                            continue
                        ne = dict(e)
                        ne["index"] = int(ne.get("index", i)) - shift_slots
                        remaining.append(ne)
                    self._set_draft_entries(arr, remaining)
                    new_n = max(int(arr.NumberX) - shift_slots, 1)
                    if getattr(arr, "Distributed", False):
                        step = V(arr.IntervalX)
                        if new_n > 1:
                            arr.Span = step * (new_n - 1)
                        else:
                            for c in "xyz":
                                arr.setExpression(f"IntervalX.{c}", None)
                            arr.IntervalX = step
                    arr.NumberX = new_n
                else:
                    stations = arr.PointObject
                    drop_st = member._entry.get("station", "")
                    kept = [e for e in entries if e.get("station") != drop_st]
                    if drop_st:
                        stations.Links = [v for v in stations.Links if v.Name != drop_st]
                        if self.doc.getObject(drop_st) is not None:
                            self.doc.removeObject(drop_st)
                    arr.SSSource = heir.BodyId
                    self._set_draft_entries(arr, kept)
                return [heir]
            for e in entries:
                if "parts" in e:
                    for p in e["parts"]:
                        if p["id"] == bid:
                            p["deleted"] = True
                            if all(pp.get("deleted") for pp in e["parts"]):
                                e["deleted"] = True
                            break
            if self.is_point_row(arr):
                stations = arr.PointObject
                kept = []
                for e in entries:
                    if e.get("deleted"):
                        st_name = e.get("station", "")
                        if st_name:
                            stations.Links = [v for v in stations.Links if v.Name != st_name]
                            if self.doc.getObject(st_name) is not None:
                                self.doc.removeObject(st_name)
                    else:
                        kept.append(e)
                entries = kept
            self._set_draft_entries(arr, entries)
            return []
        if self.is_linear_row(arr):
            body = self.linear_host_body(arr)
            if is_source:
                survivors = [m for m in self.row_members(arr, excluding)]
                if not survivors:
                    arr.SSRole = "deleted"
                    if body is not None:
                        body.SSRole = "deleted"
                    return []
                heir = survivors[0]
                heir_bid = heir.BodyId
                heir_pl = heir.Placement
                heir_idx = int(heir.SSArrayIndex)
                heir_nudge = float(getattr(heir, "SSArrayNudge", 0.0) or 0.0)
                if body is not None:
                    body.Placement = heir_pl
                arr.SSSource = heir_bid
                # Drop slots ahead of heir in LinearPattern.Spacings and re-index remaining entries.
                occ = int(arr.Occurrences)
                sp = list(arr.Spacings)
                while len(sp) < occ - 1:
                    sp.append(-1.0)
                drop_slots = heir.slot_idx if self.is_array_member(heir) else 1
                new_occ = max(occ - drop_slots, 1)
                new_sp = sp[drop_slots:]
                arr.Occurrences = new_occ
                arr.Spacings = new_sp[:max(new_occ - 1, 0)]
                if str(getattr(arr, "Mode", "")) == "Extent" and new_occ > 1:
                    g_def = self.linear_row_default_gap(arr)
                    arr.Length = sum(float(x) if x >= 0.0 else g_def for x in arr.Spacings)
                remaining = []
                for e in entries:
                    idx = int(e.get("index", 0))
                    if idx < heir_idx or e.get("id") == bid:
                        continue
                    ne = dict(e)
                    ne["index"] = idx - heir_idx
                    ne["nudge"] = float(ne.get("nudge", 0.0) or 0.0) - heir_nudge
                    remaining.append(ne)
                self._set_draft_entries(arr, remaining)
                for o in list(self.doc.Objects):
                    if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name:
                        o.SSArrayIndex = max(int(o.SSArrayIndex) - heir_idx, 0)
                        self._bind_external_to_draft_row(o, arr, o.SSArrayIndex, nudge=float(getattr(o, "SSArrayNudge", 0.0)) - heir_nudge)
                return [heir]
            # Deleting a middle or tail copy: decrement Occurrences and merge adjacent gaps in Spacings (A56).
            self._remove_linear_slot(arr, member.slot_idx, bid, mark_key="deleted")
            return []
        if is_source:
            survivors = [m for m in self.row_members(arr, excluding)]
            if not survivors:
                # Whole array is gone: mark array (and stations/spacing) deleted for remove_unneeded().
                arr.SSRole = "deleted"
                if self.is_point_row(arr):
                    if getattr(arr, "PointObject", None) is not None:
                        arr.PointObject.SSRole = "deleted"
                    if getattr(arr, "SSSpacing", None) is not None:
                        arr.SSSpacing.SSRole = "deleted"
                return []
            heir = survivors[0]
            heir_bid = heir.BodyId
            if self.is_ortho_row(arr):
                shift_slots = int(heir.SSArrayIndex)
                heir_nudge = float(getattr(heir, "SSArrayNudge", 0.0) or 0.0)
                heir_pl = heir.Placement
                arr.Placement = heir_pl
                arr.SSSource = heir_bid
                # If heir was a nudged App::Link, fold it back into slot 0 of arr.
                if not self.is_array_member(heir) and self.is_instance(heir):
                    asm = self.assembly_of(heir)
                    if asm is not None and heir in asm.Group:
                        asm.removeObject(heir)
                    for c in "xyz":
                        heir.setExpression(f"Placement.Base.{c}", None)
                    heir.BodyId = ""
                    heir.SSRole = "promoted-into-array"
                    self.doc.removeObject(heir.Name)
                remaining = []
                for i, e in enumerate(entries):
                    if i < shift_slots:
                        continue
                    ne = dict(e)
                    ne["index"] = int(ne.get("index", i)) - shift_slots
                    if ne["id"] == heir_bid:
                        ne["external"] = False
                        ne["nudged"] = False
                        ne["nudge"] = 0.0
                    remaining.append(ne)
                self._set_draft_entries(arr, remaining)
                new_n = max(int(arr.NumberX) - shift_slots, 1)
                if getattr(arr, "Distributed", False):
                    step = V(arr.IntervalX)
                    if new_n > 1:
                        arr.Span = step * (new_n - 1)
                    else:
                        for c in "xyz":
                            arr.setExpression(f"IntervalX.{c}", None)
                        arr.IntervalX = step
                arr.NumberX = new_n
                for o in list(self.doc.Objects):
                    if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name:
                        o.SSArrayIndex = max(int(o.SSArrayIndex) - shift_slots, 0)
                        new_nudge = float(getattr(o, "SSArrayNudge", 0.0) or 0.0) - heir_nudge
                        self._bind_external_to_draft_row(o, arr, o.SSArrayIndex, nudge=new_nudge)
                # If the promoted heir had a non-zero nudge, shift remaining unnudged ArrayMembers by -heir_nudge
                # so every surviving board keeps its exact world position (A47).
                if abs(heir_nudge) > 1e-9:
                    for m in list(self.draft_row_members(arr)):
                        if m.BodyId != heir_bid:
                            self.nudge_draft_ortho_member(m, -heir_nudge)
            else:
                stations = arr.PointObject
                drop_st = ""
                kept = []
                for e in entries:
                    if e.get("id") == bid:
                        drop_st = e.get("station", "")
                    else:
                        kept.append(e)
                if drop_st:
                    stations.Links = [v for v in stations.Links if v.Name != drop_st]
                    if self.doc.getObject(drop_st) is not None:
                        self.doc.removeObject(drop_st)
                arr.SSSource = heir.BodyId
                self._set_draft_entries(arr, kept)
            return [heir]
        # Deleting a non-source member
        if self.is_point_row(arr):
            stations = arr.PointObject
            drop_st = ""
            kept = []
            for e in entries:
                if e.get("id") == bid:
                    drop_st = e.get("station", "")
                else:
                    kept.append(e)
            if drop_st:
                stations.Links = [v for v in stations.Links if v.Name != drop_st]
                if self.doc.getObject(drop_st) is not None:
                    self.doc.removeObject(drop_st)
            self._set_draft_entries(arr, kept)
        else:
            for e in entries:
                if e.get("id") == bid:
                    e["deleted"] = True
                    break
            self._set_draft_entries(arr, entries)
        return []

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
            if self.is_draft_row(arr):
                step = self.row_step(arr)
                if self.is_linear_row(arr):
                    for e in self.draft_entries(arr):
                        idx = int(e.get("index", 0))
                        if idx > 0 and e.get("deleted"):
                            offsets.setdefault(arr.SSSource, []).append(list(step * idx))
                elif self.is_ortho_row(arr):
                    for slot in range(1, int(arr.NumberX)):
                        if slot not in occupied.get(arr.Name, ()):
                            offsets.setdefault(arr.SSSource, []).append(list(step * slot))
                else:
                    # A55: on a Point link array, any copy moved off the row's axis leaves a dashed ghost at its old slot.
                    for e in self.draft_entries(arr):
                        idx = int(e.get("index", 0))
                        if idx > 0 and (e.get("off_axis") or e.get("deleted")):
                            offsets.setdefault(arr.SSSource, []).append(list(step * idx))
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
            # Draft Ortho Link Array for already-linked component instances (App::Link) or legacy App::Part.
            if ((count > 1 or divide) and home not in groups and not self.is_mirror(obj)
                    and not self.is_array_member(obj) and self.row_slot(obj) is None
                    and not self.arrays_of(obj)
                    and obj.TypeId in ("App::Part", "App::Link")):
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
