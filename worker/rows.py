"""Rows: linear patterns and Draft arrays of copies, their members, spacing, conversion and deletion (A54-A57).

Auto-discovered `RowActions`, split from move.py (H337): move, copy, detach and make unique stay in `MoveActions`
and call into these. Behaviour unchanged."""
import json
import FreeCAD as App
from board_kinds import (is_row, linear_host_body, outside_dependents,
                         outside_member_shape, row_answers, row_host, row_kind)
from common import OpError, TOL, V, add_props, board_label, unit
from naming import set_label


class RowActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    @classmethod
    def row_position(cls, arr):
        if row_answers(arr).position_on_host:
            body = linear_host_body(arr)
            return body.Placement.Base if body is not None else V()
        return arr.Origin if hasattr(arr, "Origin") else arr.Placement.Base

    @classmethod
    def set_row_position(cls, arr, position):
        if row_answers(arr).position_on_host:
            body = linear_host_body(arr)
            if body is not None:
                body.Placement = App.Placement(position, body.Placement.Rotation)
        elif hasattr(arr, "Origin"):  # files awaiting the A47 updater
            arr.Origin = position
        else:
            arr.Placement = App.Placement(position, arr.Placement.Rotation)

    @classmethod
    def row_term(cls, arr, axis):
        if row_answers(arr).position_on_host:
            body = linear_host_body(arr)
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
        while (ref := self.board(obj)).is_mirror:
            yield obj, "Base"
            obj = ref.mirror_source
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
        sref = self.board(source)
        slot = self.row_slot(source)
        if slot is not None:
            path = sref.motion_path
            for c in "xyz":
                value = f"{source.Name}.{path}.{c}"
                arr.setExpression(f"Placement.Base.{c}", f"{value} * 1 mm" if path == "Base" else value)
        elif previous is None:
            self.bind_row_to_assembly(arr, self.assembly_of(source))
            if not sref.is_mirror:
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
        members, created = self._row_members(bid, source_label, hidden, pulled_from, count + 1, new_ids,
                                             {"nudge": 0.0})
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

    def respace_linear_row(self, lp, _value):
        """The panel's Offset or Length, already set on the row: its copies' gaps follow."""
        self._rebuild_linear_spacings(lp)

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
        if 0 < slot_idx < occ - 1:
            gaps[slot_idx - 1:slot_idx + 1] = [sum(gaps[slot_idx - 1:slot_idx + 1])]
        elif slot_idx == occ - 1:
            gaps = gaps[:-1]
        else:
            gaps = gaps[1:]
        self._set_linear_gaps(lp, gaps)
        entries = self.draft_entries(lp)
        for e in entries:
            if e.get("id") == bid:
                e[mark_key] = True
                break
        self._set_draft_entries(lp, entries)

    def _set_linear_gaps(self, arr, gaps):
        default = self.linear_row_default_gap(arr)
        spacings = [-1.0 if abs(gap - default) < 1e-6 else gap for gap in gaps]
        switched = arr.Mode == "Extent" and any(gap >= 0 for gap in spacings)
        if switched:
            arr.Mode = "Spacing"
            arr.Offset = default
        arr.Occurrences = len(gaps) + 1
        arr.Spacings = spacings
        if arr.Mode == "Extent" and gaps:
            arr.Length = sum(gaps)
        if switched:
            for board in self.row_members(arr):
                if getattr(board, "SSRole", "") == "body" and not self.board(board).is_station:
                    self.follow_row_slot(board, arr, board.SSArrayIndex, nudge=board.SSArrayNudge)

    def _rebase_straight_row(self, arr, placement):
        """Move the host to its new first copy and keep outside sketches and cutters in place."""
        host = row_host(arr)
        back = placement.inverse().multiply(host.Placement)
        assembly = self.assembly_of(host)
        self.clear_motion(host, "Placement.Base", self.assembly_pose(assembly))
        host.Placement = placement
        self.bind_row_to_assembly(arr, assembly)
        if row_answers(arr).on_host:
            self._rebase_pattern_sketches(host, arr, back)
        else:
            for obj in self.frame_followers(host):
                obj.SSLocalPlacement = back.multiply(obj.SSLocalPlacement)

    def _rebase_pattern_sketches(self, host, arr, back):
        for feature in self.post_pattern_pushes(host, arr):
            sketch = feature.Profile[0]
            sketch.Placement = back.multiply(sketch.Placement)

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
                self.refollow_frame(placed, row)

    def _strip_pattern(self, body, pattern, datum=None, component=None):
        """Take a row's pattern feature (and its axis datum) out of its Body, leaving the Body a clean, hidden
        single-board definition (named `component` when given), for a Draft array to use."""
        base_feat = pattern.BaseFeature
        body.Tip = base_feat
        body.removeObject(pattern)
        self.doc.removeObject(pattern.Name)
        if datum is not None:
            body.removeObject(datum)
            self.doc.removeObject(datum.Name)
        if base_feat is not None:
            base_feat.Visibility = True
        body.AllowCompound = False
        body.SSRole = "definition"
        if component is not None:
            body.ComponentName = component
        body.Placement = App.Placement()
        body.Visibility = False

    def _strip_linear_pattern(self, body, lp, component):
        """_strip_pattern for a LinearPattern row, with its RowAxis datum line if it has one."""
        axis = lp.Direction[0] if (lp.Direction and lp.Direction[0] is not None
                                   and lp.Direction[0].TypeId == "PartDesign::Line") else None
        self._strip_pattern(body, lp, axis, component)

    def convert_linear_to_point(self, lp):
        """A56: convert a PartDesign::LinearPattern row to a Draft Point Link Array of the Body
        (Body hidden, Base=Body, Draft Points in Stations compound, X/Y/Z driven by upstream VarSet IntervalX)."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        body = linear_host_body(lp)
        attached = (getattr(body, "AttachmentSupport", None)
                    and str(getattr(body, "MapMode", "Deactivated")) != "Deactivated")
        fitted = any(getattr(f, "SSTargetId", "") for f in body.Group)
        if attached or fitted:
            # Preserve the frame used by attachments and native fits (I118, H675).
            pa = self._row_of_part(lp)
            entries = self.draft_entries(pa)
            for e in entries:           # each station is its one part, the Body (its wood, its definition)
                e.setdefault("parts", [{"id": e["id"], "body_name": body.Name, "label": e.get("label", ""),
                                        "hidden": bool(e.get("hidden", False)), "pulled_from": ""}])
            self._set_draft_entries(pa, entries)
            return pa
        row_placement = body.Placement
        row_label = lp.Label
        u = self.linear_row_axis_local(lp)
        g_def = self.linear_row_default_gap(lp)
        local_step = u * g_def
        gaps = self.linear_row_gaps(lp)
        active = self.draft_active_slots(lp)
        entries = self.draft_entries(lp)
        lp_name = lp.Name
        outside = outside_dependents(lp)
        post_pattern = self.take_post_pattern_pushes(body, lp)
        self.repoint_through(outside, lp_name, body)
        lp_op = lp.SSOp
        lp_source = lp.SSSource
        lp_dist = bool(getattr(lp, "Distributed", False))
        lp_span = V(getattr(lp, "Span", V()))

        self._strip_linear_pattern(body, lp, lp_source)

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
            self.follow_spacing(pt, spacing, idx, nudge=nudge)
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
                self.follow_row_slot(o, pa, int(getattr(o, "SSArrayIndex", 0)), st)
        self.restore_post_pattern_pushes(pa, post_pattern, outside)
        self.rebind_outside_row(outside, body, pa)
        return pa

    def _row_ids(self, sources, n_total, new_ids):
        """Each source's station ids: its own, then n_total - 1 fresh ones (from new_ids, else <source>_<n>), and the
        list of fresh ones. An id already in use is refused."""
        existing_ids = set(self.bodies().keys())
        ids, created = {s: [s] for s in sources}, []
        for s in sources:
            for i in range(1, n_total):
                nid = new_ids.pop(0) if new_ids else f"{s}_{i + 1}"
                if nid in existing_ids or nid in created:
                    raise OpError(f"body id '{nid}' already exists", about=[nid])
                ids[s].append(nid)
                created.append(nid)
        return ids, created

    def _row_members(self, bid, label, hidden, pulled_from, n_total, new_ids, slot):
        """SSMembers of a one-board row, and the ids it creates. slot is each station's own field: a nudge on a
        PartDesign pattern row, a station name on a Draft row."""
        ids, created = self._row_ids([bid], n_total, new_ids)
        members = [{"id": bid, "index": 0, "label": label, "hidden": hidden, **slot, "external": False,
                    "deleted": False, **({"pulled_from": pulled_from} if pulled_from else {})}]
        members += [{"id": nid, "index": i, "label": board_label(nid), "hidden": False, **slot,
                     "external": False, "deleted": False} for i, nid in enumerate(ids[bid][1:], 1)]
        return members, created

    @staticmethod
    def _ortho_build(vecv, count, divide):
        """(stations, label, build) for a Draft Ortho Link Array along vecv: Nx steps of vecv, or /N of it.
        build(source, placement) makes the array of source and returns it with its kind and own properties."""
        def build(source, placement):
            import Draft
            rot_inv = placement.Rotation.inverted()
            local_step = rot_inv.multVec(vecv * (1.0 / count) if divide else vecv)
            local_span = rot_inv.multVec(vecv if divide else vecv * count)
            arr = Draft.make_ortho_array(source, v_x=local_step, v_y=V(0, 1, 0), v_z=V(0, 0, 1),
                                         n_x=count + 1, n_y=1, n_z=1, use_link=True)
            return arr, "ortho", {"Distributed": bool(divide), "Span": local_span, "SSStep": local_step}
        return count + 1, "row", build

    def _polar_build(self, centre, axis, angle, count, divide):
        """(stations, label, build) for a Draft PolarArray about axis through centre; see _ortho_build."""
        n_total, total_angle, step_angle = self._polar_counts(angle, count, divide)

        def build(source, placement):
            import Draft
            arr = Draft.make_polar_array(source, number=n_total, angle=total_angle,
                                         center=placement.inverse().multVec(centre), use_link=True)
            arr.Axis = placement.Rotation.inverted().multVec(axis)
            return arr, "polar_link", {"Distributed": bool(divide), "SSStepAngle": float(step_angle),
                                       "SSSpanAngle": float(total_angle)}
        return n_total, "polar row", build

    def _finish_draft_row(self, arr, source, label, placement, oid, sid, kind, props, members):
        """What every Draft row shares once built: its label and placement, the source hidden, its properties."""
        arr.Label = label
        arr.Placement = placement
        arr.AlwaysSyncPlacement = True
        arr.ExpandArray = False
        source.Visibility = False
        add_props(arr, SSRole="array", SSArrayKind=kind, SSOp=oid, SSSource=sid, **props,
                  SSMembers=json.dumps(members, separators=(",", ":")))
        if kind == "ortho" and props["Distributed"]:
            for c in "xyz":
                arr.setExpression(f"IntervalX.{c}", f"Span.{c} * 1 mm / (NumberX - 1)")

    def _make_draft_ortho_row(self, obj, vecv, count, divide, oid, new_ids):
        """A native Draft Ortho Link Array for a Move-copy row of a Body or component link (H317)."""
        return self._make_draft_row(obj, oid, new_ids, *self._ortho_build(vecv, count, divide))

    def _make_draft_polar_row(self, obj, centre, axis, angle, count, divide, oid, new_ids):
        """A native Draft PolarArray (use_link=True) of a single board or App::Link."""
        return self._make_draft_row(obj, oid, new_ids, *self._polar_build(centre, axis, angle, count, divide))

    def _make_draft_component_row(self, comp, targets, vecv, count, divide, oid, new_ids, group_ids):
        """A native Draft Ortho Link Array of a multi-Body App::Part component (H317)."""
        return self._make_component_row(comp, targets, oid, new_ids, group_ids,
                                        *self._ortho_build(vecv, count, divide))

    def _make_draft_component_polar_row(self, comp, targets, centre, axis, angle, count, divide, oid, new_ids,
                                        group_ids):
        """A native Draft PolarArray (use_link=True) of a multi-Body App::Part component."""
        return self._make_component_row(comp, targets, oid, new_ids, group_ids,
                                        *self._polar_build(centre, axis, angle, count, divide))

    def _make_draft_row(self, obj, oid, new_ids, n_total, suffix, build):
        """A Draft link array of one board or App::Link: the board becomes the row's hidden definition, and a mirror
        of the original keeps a hidden placed source link."""
        App.setActiveDocument(self.doc.Name)
        bid = obj.BodyId
        source_placement = obj.Placement
        source_label = obj.Label
        hidden = bool(getattr(obj, "SSHidden", False))
        asm = self.assembly_of(obj)
        pulled_from = getattr(obj, "SSPulledFrom", "")
        old_link = None
        if self.board(obj).is_link:
            dfn = obj.LinkedObject
            old_link = obj
            if asm is not None:
                asm.removeObject(obj)
            mirrors = [o for o in obj.InList if self.board(o).is_mirror and o.Source == obj]
            wrappers = [w for w in obj.InList if getattr(w, "SSRole", "") == "mirror-input"]
        else:
            dfn = obj
            mirrors = [o for o in dfn.InList if self.board(o).is_mirror and o.Source == dfn]
            wrappers = []
            if asm is not None:
                asm.removeObject(dfn)
            self.clear_motion(dfn, "Placement.Base", self.assembly_pose(asm))
            dfn.SSRole = "definition"
            dfn.ComponentName = bid
            set_label(dfn, source_label)
            dfn.Placement = App.Placement()
            dfn.Visibility = False
        members, created = self._row_members(bid, source_label, hidden, pulled_from, n_total, new_ids,
                                             {"station": ""})
        arr, kind, props = build(dfn, source_placement)
        self._finish_draft_row(arr, dfn, f"{source_label} {suffix}", source_placement, oid, bid, kind, props,
                               members)
        if asm is not None:
            asm.addObject(arr)
            self.bind_row_to_assembly(arr, asm)
        if mirrors or wrappers:
            # Keep a hidden placed link for any pre-existing mirror referencing the original board.
            if old_link is not None:
                old_link.SSRole = "source"
                old_link.BodyId = ""
                old_link.Visibility = False
                self.follow_row_slot(old_link, arr, 0)
            else:
                src_link = self.new_link(dfn, "", source_placement)
                src_link.SSRole = "source"
                src_link.Visibility = False
                self.follow_row_slot(src_link, arr, 0)
                for m in mirrors:
                    m.Source = self.mirror_input(src_link, m.BodyId)
        elif old_link is not None:
            old_link.BodyId = ""
            old_link.SSRole = "replaced-by-array"
            self.doc.removeObject(old_link.Name)
        return arr, [bid] + created

    def _make_component_row(self, comp, targets, oid, new_ids, group_ids, n_total, suffix, build):
        """A Draft link array of a multi-Body App::Part component: the component becomes the hidden definition and
        each station gets one fresh id per board, in target order, and its own assembly id."""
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
        per_target_ids, created = self._row_ids(targets, n_total, new_ids)
        members = []
        for i in range(n_total):
            id_map = {t: per_target_ids[t][i] for t in targets}
            parts = []
            for b, t in zip(sub_bodies, targets):
                pf = getattr(b, "SSPulledFrom", "")
                parts.append({
                    "id": id_map[t],
                    "body_name": b.Name,
                    "label": b.Label if i == 0 else board_label(id_map[t]),
                    "hidden": bool(getattr(b, "SSHidden", False)) if i == 0 else False,
                    "pulled_from": id_map.get(pf, "") if pf else "",
                })
            aid = comp_aid if i == 0 else group_ids[i - 1]
            members.append({"id": parts[0]["id"], "index": i, "assembly_id": aid,
                            "assembly_label": comp_label if i == 0 else aid, "station": "", "external": False,
                            "deleted": False, "parts": parts})
        arr, kind, props = build(comp, comp_placement)
        self._finish_draft_row(arr, comp, f"{comp_label} {suffix}", comp_placement, oid, targets[0], kind, props,
                               members)
        return arr, list(targets) + created

    @staticmethod
    def _polar_counts(angle, count, divide):
        """Return (total_occurrences, total_angle, step_angle) for a polar copy row."""
        if divide and abs(abs(angle) - 360.0) < 1e-6 and count > 1:
            return count, angle, angle / count
        if divide:
            return count + 1, angle, angle / count
        return count + 1, angle * count, angle

    def _make_polar_pattern_row(self, body, centre, axis, angle, count, divide, oid, new_ids):
        """Make a native PartDesign::PolarPattern in a single PartDesign::Body; return (None, []) if copies fuse."""
        bid = body.BodyId
        source_label = body.Label
        hidden = bool(getattr(body, "SSHidden", False))
        pulled_from = getattr(body, "SSPulledFrom", "")
        n_total, total_angle, step_angle = self._polar_counts(angle, count, divide)
        orig_tip = body.Tip
        orig_allow_compound = bool(getattr(body, "AllowCompound", False))
        orig_role = getattr(body, "SSRole", "body")
        local_centre = body.Placement.inverse().multVec(centre)
        local_axis = body.Placement.Rotation.inverted().multVec(axis)
        ax = body.newObject("PartDesign::Line", "PolarAxis")
        ax.Label = f"{source_label} polar axis"
        ax.MapMode = "Deactivated"
        ax.Placement = App.Placement(local_centre, App.Rotation(V(0, 0, 1), local_axis))
        ax.Visibility = False
        pp = body.newObject("PartDesign::PolarPattern", "PolarPattern")
        pp.Label = f"{source_label} polar row"
        pp.TransformMode = "Whole shape"
        pp.Originals = [orig_tip] if orig_tip is not None else []
        pp.Axis = (ax, [""])
        pp.Reversed = False
        pp.Angle = total_angle
        pp.Occurrences = n_total
        body.AllowCompound = True
        body.SSRole = "pattern-host"
        self.set_tip(body, pp)
        self.doc.recompute()
        if not pp.Shape.isValid() or len(pp.Shape.Solids) < n_total:
            body.Tip = orig_tip
            body.removeObject(pp)
            self.doc.removeObject(pp.Name)
            body.removeObject(ax)
            self.doc.removeObject(ax.Name)
            body.AllowCompound = orig_allow_compound
            body.SSRole = orig_role
            self.doc.recompute()
            return None, []
        members, created = self._row_members(bid, source_label, hidden, pulled_from, n_total, new_ids,
                                             {"nudge": 0.0})
        add_props(pp, SSRole="array", SSArrayKind="polar", SSOp=oid, SSSource=bid,
                  Distributed=bool(divide), SSStepAngle=float(step_angle), SSSpanAngle=float(total_angle),
                  SSMembers=json.dumps(members, separators=(",", ":")))
        return pp, [bid] + created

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
            self.follow_spacing(pt, spacing, idx, nudge=nudge)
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
                self.follow_row_slot(o, pa, int(getattr(o, "SSArrayIndex", 0)), st)
        self.rebind_outside_row(outside_dependents(arr), arr, pa)
        self.doc.removeObject(arr.Name)
        return pa

    def move_draft_station(self, obj, delta):
        """A56: along-axis bump on LinearPattern updates Spacings directly; off-axis move converts to
        Draft Point Link Array (leaving a dashed ghost at its old slot, A55)."""
        oref = self.board(obj)
        arr = oref.row
        bid = obj.BodyId
        gap = self.row_step(arr)
        is_axial = False
        nudge = 0.0
        if gap.Length >= TOL:
            axis = unit(gap)
            nudge = delta.dot(axis)
            is_axial = (delta - axis * nudge).Length <= TOL
        answers = row_answers(arr)
        if answers.nudges_along and is_axial and oref.is_station:
            res = self.nudge_linear_row_member(obj, nudge)
            if res is not None:
                return res, ""
        if answers.off_axis is not None:
            arr = getattr(self, answers.off_axis)(arr)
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
            self.follow_spacing(v, spacing, int(target_entry.get("index", 0)), nudge=new_nudge)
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

    def copy_row_members(self, op, offsets):
        """I136: copying a member (a row's board, with the pieces on it) inside the row adds a point to the row for
        each of `offsets`: one new board, not one on every copy. A turned row has no points to add to, so there the
        copy stands alone. None when a target isn't a whole member (a piece: copy_in_row puts it on every copy)."""
        stations = {}
        for t in op["targets"]:
            obj = self.bodies().get(t)
            if obj is None or self.row_slot(obj) is None or not self.board(obj).is_station:
                return None
            stations.setdefault((self.row_slot(obj).Name, obj.slot_idx), (self.row_slot(obj), obj._entry, []))[2].append(t)
        for arr, entry, targets in stations.values():
            parts = [p["id"] for p in entry.get("parts", ()) if not p.get("deleted")]
            if getattr(getattr(arr, "Base", None), "SSPieces", False):
                parts = parts[:1]                      # a board and its pieces: the board is the member
            if not set(parts) <= set(targets):
                return None
        arr = next(iter(stations.values()))[0]
        kind = row_answers(arr)
        if kind.step == "turn" or len({a.Name for a, _, _ in stations.values()}) > 1:
            return self.op_move({**op, "detach": False})
        if kind.step == "pattern":
            arr = self.convert_linear_to_point(arr)
        elif not kind.point_stations:
            arr = self.convert_ortho_to_point(arr)
        import Draft
        App.setActiveDocument(self.doc.Name)
        new_ids = list(op.get("new_ids", []))
        ids = {t: [new_ids.pop(0) if new_ids else f"{t}_{k + 2}" for k in range(len(offsets))] for t in op["targets"]}
        taken = [n for made in ids.values() for n in made if n in self.bodies()]
        if taken:
            raise OpError(f"'{taken[0]}' is already a board", about=taken)
        entries, links = self.draft_entries(arr), list(arr.PointObject.Links)
        by_id = {e["id"]: e for e in entries}
        turn, made = arr.Placement.Rotation.inverted(), []
        for _, entry, targets in stations.values():
            source = by_id[entry["id"]]
            v0 = self.doc.getObject(source["station"])
            follows = dict(v0.ExpressionEngine)
            for k, offset in enumerate(offsets):
                d = turn.multVec(offset)
                at = V(v0.X.Value, v0.Y.Value, v0.Z.Value) + d
                v = Draft.make_point(at.x, at.y, at.z)
                v.Label = f"Station {len(links) + 1}"
                v.Visibility = False
                if hasattr(v0, "SSArrayNudge"):
                    add_props(v, SSArrayNudge=v0.SSArrayNudge)
                for C, along in zip("XYZ", d):         # it follows the row's spacing as the copied one does (G04)
                    if C in follows:
                        v.setExpression(C, f"({follows[C]}) + ({along} mm)")
                links.append(v)
                nid = ids.get(source["id"], [None] * len(offsets))[k] or f"{source['id']}_{k + 2}"
                copy = {**source, "id": nid, "label": board_label(nid), "station": v.Name, "hidden": False,
                        "external": False, "deleted": False, "off_axis": True, "extra": True}
                copy.pop("extra_bodies", None)
                parts = [p for p in source.get("parts", ()) if not p.get("deleted")]
                if parts:
                    named = {p["id"]: nid if p["id"] == source["id"] else
                             ids[p["id"]][k] if p["id"] in ids else self.linked_pull_id("piece", p["id"], nid)
                             for p in parts}
                    copy["parts"] = [{**p, "id": named[p["id"]], "label": board_label(named[p["id"]]), "hidden": False,
                                      "pulled_from": named.get(p.get("pulled_from", ""), "")} for p in parts]
                    group = op.get("groups", {}).get(source.get("assembly_id", ""))
                    group = group[k] if isinstance(group, list) else group
                    copy["assembly_id"] = group or self.linked_pull_id("assembly", parts[-1]["id"], nid)
                    copy["assembly_label"] = f"{board_label(nid)} and piece"
                    made.extend(named.values())
                else:
                    made.append(nid)
                entries.append(copy)
        arr.PointObject.Links = links
        self._set_draft_entries(arr, entries)
        return list(dict.fromkeys([m.BodyId for m in self.row_members(arr)] + made))

    def _draft_array_number(self, arr, source, number, new_ids):
        """Change the board count of a native row (H292 + A56): its kind's `recount` (board_kinds.ROW_ANSWERS)."""
        changed = [m.BodyId for m in self.row_members(arr)]
        entries = self.draft_entries(arr)
        return getattr(self, row_answers(arr).recount)(arr, source, number, new_ids, changed, entries)

    def _recount_linear(self, arr, source, number, new_ids, changed, entries):
        """A LinearPattern row: Occurrences and per-gap Spacings (A56)."""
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

    def _recount_ortho(self, arr, source, number, new_ids, changed, entries):
        """A Draft Ortho row: NumberX."""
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
                entry = {"id": nid, "index": i, "label": board_label(nid),
                         "hidden": False, "station": "", "external": False, "deleted": False}
                changed.extend(self._parts_of_new_copy(entry, entries))
                entries.append(entry)
                changed.append(nid)
            self._set_draft_entries(arr, entries)
            arr.NumberX = number
            if not getattr(arr, "Distributed", False):
                arr.Span = V(arr.IntervalX) * (number - 1)
        return list(dict.fromkeys([source.BodyId] + changed))

    def _recount_polar(self, arr, source, number, new_ids, changed, entries):
        """A PolarPattern row: Occurrences. With a slot missing (a copy deleted or made unique) every copy keeps its
        place."""
        live = [e for e in entries if not e.get("deleted")]
        old_n = len(live)
        distributed = bool(getattr(arr, "Distributed", False))
        step_deg = float(getattr(arr, "SSStepAngle", 0.0))
        even = [int(e.get("index", i)) for i, e in enumerate(live) if not e.get("external")] == list(range(old_n))
        step = self.polar_row_step(arr)
        if number < old_n:
            keep = live[:number]
            drop = live[number:]
            doomed_ext = [e["id"] for e in drop if e.get("external") and e["id"] in self.bodies()]
            if doomed_ext:
                self.op_delete({"targets": doomed_ext})
            if not even:
                self._lay_out_polar_row(arr, keep, step)
                return list(dict.fromkeys([source.BodyId] + changed))
            self._set_draft_entries(arr, keep)
            new_occ = max(sum(1 for e in keep if not e.get("external")), 1)
            arr.Occurrences = new_occ
            if not distributed:
                arr.Angle = step_deg * max(new_occ - 1, 0)
        elif number > old_n:
            existing = set(self.bodies().keys())
            next_idx = (max(int(e.get("index", 0)) for e in live) + 1) if live else 0
            for k in range(old_n, number):
                idx = next_idx + (k - old_n) if even else self._free_polar_index(arr, live, step)
                nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{idx + 1}"
                if nid in existing:
                    raise OpError(f"'{nid}' is already a board", about=[source.BodyId])
                existing.add(nid)
                live.append({"id": nid, "index": idx, "label": board_label(nid),
                             "hidden": False, "nudge": 0.0, "external": False, "deleted": False})
                changed.append(nid)
            if not even:
                self._lay_out_polar_row(arr, sorted(live, key=lambda e: int(e.get("index", 0))), step)
                return list(dict.fromkeys([source.BodyId] + changed))
            self._set_draft_entries(arr, live)
            new_occ = max(sum(1 for e in live if not e.get("external")), 1)
            arr.Occurrences = new_occ
            if not distributed:
                arr.Angle = step_deg * max(new_occ - 1, 0)
        return list(dict.fromkeys([source.BodyId] + changed))

    def _recount_polar_link(self, arr, source, number, new_ids, changed, entries):
        """A Draft polar row: NumberPolar."""
        old_n = int(arr.NumberPolar)
        distributed = bool(getattr(arr, "Distributed", False))
        step_deg = float(getattr(arr, "SSStepAngle", 0.0))
        unique = [o for o in self.doc.Objects if getattr(o, "SSRole", "") == "body"
                  and getattr(o, "SSArray", "") == arr.Name and int(getattr(o, "SSArrayIndex", 0)) < number]
        was = {o.Name: self.draft_slot_local_placement(arr, int(o.SSArrayIndex), {}) for o in unique}
        if number < old_n:
            doomed_ext = [o.BodyId for o in self.doc.Objects
                          if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name
                          and int(getattr(o, "SSArrayIndex", 0)) >= number]
            if doomed_ext:
                self.op_delete({"targets": doomed_ext})
            entries = [e for i, e in enumerate(entries) if i < number]
            self._set_draft_entries(arr, entries)
            arr.NumberPolar = number
            if not distributed:
                arr.Angle = step_deg * max(number - 1, 0)
        elif number > old_n:
            existing = set(self.bodies().keys())
            for i in range(old_n, number):
                nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{i + 1}"
                if nid in existing:
                    raise OpError(f"'{nid}' is already a board", about=[source.BodyId])
                existing.add(nid)
                entry = {"id": nid, "index": i, "label": board_label(nid),
                         "hidden": False, "station": "", "external": False, "deleted": False}
                changed.extend(self._parts_of_new_copy(entry, entries))
                entries.append(entry)
                changed.append(nid)
            self._set_draft_entries(arr, entries)
            arr.NumberPolar = number
            if not distributed:
                arr.Angle = step_deg * max(number - 1, 0)
        changed += self._turn_with_slots(arr, unique, was)
        return list(dict.fromkeys([source.BodyId] + changed))

    def _turn_with_slots(self, arr, boards, was):
        """Boards made unique from a Draft polar row keep their slots (I103 (c)): when a new count shares a round
        row's angle out again, each turns with its slot, from `was` (its slot's placement before) to where the slot
        is now, and follows the row from there. Its pieces ride it. Returns the ids it moved."""
        moved = []
        for o in boards:
            now = self.draft_slot_local_placement(arr, int(o.SSArrayIndex), {})
            old = was[o.Name]
            if now.isSame(old, 1e-9):
                continue
            pl = arr.Placement
            turn = pl.multiply(now).multiply(old.inverse()).multiply(pl.inverse())
            for c in "xyz":
                o.setExpression(f"Placement.Base.{c}", None)
            o.Placement = turn.multiply(o.Placement)
            self.follow_row_slot(o, arr, int(o.SSArrayIndex))
            moved.append(o.BodyId)
        return moved

    @staticmethod
    def _spread_point_row(arr, number):
        """A point row made from a row divided over a span (Distributed) keeps that span when its count changes,
        as the LinearPattern it came from did: the spacing its stations follow becomes span / (count - 1)."""
        spacing = getattr(arr, "SSSpacing", None)
        if not getattr(arr, "Distributed", False) or spacing is None or number < 2:
            return
        if any(p.startswith("IntervalX") for p, _ in spacing.ExpressionEngine):
            return
        spacing.IntervalX = V(arr.Span) * (1.0 / (number - 1))

    def _parts_of_new_copy(self, entry, live):
        """A new copy in a row of an App::Part (a board and the pieces pulled inside it, A73): the window names the
        board, and each piece on the new copy takes an id worked out from it. Returns the ids it added."""
        template = next((e for e in reversed(live) if e.get("parts")), None)
        if template is None:
            return []
        nid = entry["id"]
        entry["parts"] = [{"id": nid if k == 0 else self.linked_pull_id("piece", p["id"], nid),
                           "body_name": p["body_name"], "label": "", "hidden": False,
                           "pulled_from": nid if p.get("pulled_from") else ""}
                          for k, p in enumerate(template["parts"])]
        for p in entry["parts"]:
            p["label"] = board_label(p["id"])
        entry["assembly_id"] = self.linked_pull_id("assembly", template["parts"][-1]["id"], nid)
        entry["assembly_label"] = f"{board_label(nid)} and piece"
        return [p["id"] for p in entry["parts"]]

    def _recount_point(self, arr, source, number, new_ids, changed, entries):
        """A Draft Point row: its station points (H292)."""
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
            self._spread_point_row(arr, number - sum(bool(e.get("extra")) for e in keep))
        elif number > old_n:
            import Draft
            App.setActiveDocument(self.doc.Name)
            spread = number - sum(bool(e.get("extra")) for e in live)    # a member copied inside (I136) isn't a gap
            step = V(arr.Span) * (1.0 / (spread - 1)) if (getattr(arr, "Distributed", False) and spread > 1) else V(arr.SSStep)
            self._spread_point_row(arr, spread)
            links = list(stations.Links)
            existing = set(self.bodies().keys())
            next_idx = (max(int(e.get("index", 0)) for e in live) + 1) if live else 0
            for k in range(old_n, number):
                idx = next_idx + (k - old_n)
                nid = new_ids.pop(0) if new_ids else f"{source.BodyId}_{idx + 1}"
                if nid in existing:
                    raise OpError(f"'{nid}' is already a board", about=[source.BodyId])
                existing.add(nid)
                p = step * idx   # the row's next station, as follow_spacing places it
                v = Draft.make_point(p.x, p.y, p.z)
                v.Label = f"Station {idx + 1}"
                v.Visibility = False
                spacing = getattr(arr, "SSSpacing", None)
                if spacing is not None:
                    self.follow_spacing(v, spacing, idx, nudge=0.0)
                links.append(v)
                entry = {"id": nid, "index": idx, "label": board_label(nid),
                         "hidden": False, "station": v.Name, "external": False, "deleted": False}
                changed.extend(self._parts_of_new_copy(entry, live))
                live.append(entry)
                changed.append(nid)
            stations.Links = links
            self._set_draft_entries(arr, live)
        return list(dict.fromkeys([source.BodyId] + changed))

    def _detach_linear_station(self, member):
        """Restore the shared single-solid definition before making a link to it."""
        bid = member.BodyId
        self.convert_linear_to_point(member.arr)
        self.detach_draft_member(self.body(bid))

    def _detach_polar_station(self, member):
        """Convert a PartDesign::PolarPattern to a Draft PolarArray of a single-board definition and detach `member`
        as a live App::Link to that definition, preserving its placement, outside edits and the remaining row."""
        import Draft
        pp = member.arr
        bid = member.BodyId
        body = row_host(pp)
        row_placement = body.Placement
        row_label = pp.Label
        pp_name = pp.Name
        pp_op = pp.SSOp
        pp_source = pp.SSSource
        pp_dist = bool(getattr(pp, "Distributed", False))
        step_angle = self.polar_row_step(pp)
        entries = self.draft_entries(pp)

        det_stock = self.board(member).upstream_shape()
        rem_stocks = [self.board(other).upstream_shape() for other in self.draft_row_members(pp) if other.BodyId != bid]
        det_affected = set()
        row_affected = set()
        for feat in self.post_pattern_pushes(body, pp):
            s_det = outside_member_shape(det_stock, feat)
            if abs((0.0 if s_det.isNull() else s_det.Volume) - det_stock.Volume) > 1e-3:
                det_affected.add(feat.SSOp)
            for rs in rem_stocks:
                s_rem = outside_member_shape(rs, feat)
                if abs((0.0 if s_rem.isNull() else s_rem.Volume) - rs.Volume) > 1e-3:
                    row_affected.add(feat.SSOp)
                    break

        det_placement = member.Placement
        det_label = member.Label
        det_hidden = member.SSHidden
        det_pulled = member.SSPulledFrom

        ax_obj = pp.Axis[0] if getattr(pp, "Axis", None) else None
        local_centre = V(ax_obj.Placement.Base) if ax_obj is not None else V()
        local_axis = ax_obj.Placement.Rotation.multVec(V(0, 0, 1)) if ax_obj is not None else V(0, 0, 1)
        if getattr(pp, "Reversed", False):
            local_axis = -local_axis

        outside = outside_dependents(pp)
        post_pattern = self.take_post_pattern_pushes(body, pp)
        self.repoint_through(outside, pp_name, body)

        self._strip_pattern(body, pp, ax_obj)

        by_idx = {int(e.get("index", i)): dict(e) for i, e in enumerate(entries)}
        max_idx = max(by_idx) if by_idx else 0
        n_total = max_idx + 1
        full_circle = n_total > 1 and abs(abs(step_angle * n_total) - 360.0) < 1e-6
        total_angle = step_angle * n_total if full_circle else step_angle * max(n_total - 1, 1)

        new_entries = []
        new_source = pp_source
        for idx in range(n_total):
            e = dict(by_idx.get(idx, {"id": f"{pp_source}_{idx + 1}", "index": idx,
                                      "label": board_label(f"{pp_source}_{idx + 1}"),
                                      "hidden": False, "external": False, "deleted": True}))
            e.pop("nudge", None)
            e["station"] = ""
            if e.get("id") == bid:
                e["deleted"] = True
            new_entries.append(e)
        if new_source == bid:
            new_source = next((e["id"] for e in new_entries if not e.get("deleted") and not e.get("external")), pp_source)
        body.ComponentName = new_source

        App.setActiveDocument(self.doc.Name)
        pa = Draft.make_polar_array(body, number=n_total, angle=total_angle, center=local_centre, use_link=True)
        pa.Axis = local_axis
        pa.Label = row_label
        pa.Placement = row_placement
        pa.AlwaysSyncPlacement = True
        pa.ExpandArray = False
        body.Visibility = False
        add_props(pa, SSRole="array", SSArrayKind="polar_link", SSOp=pp_op, SSSource=new_source,
                  Distributed=pp_dist, SSStepAngle=float(step_angle), SSSpanAngle=float(total_angle),
                  SSMembers=json.dumps(new_entries, separators=(",", ":")))

        asm = self.assembly_of(body)
        if asm is not None:
            asm.removeObject(body)
            asm.addObject(pa)
            self.bind_row_to_assembly(pa, asm)

        for o in list(self.doc.Objects):
            if getattr(o, "SSArray", "") == pp_name:
                o.SSArray = pa.Name
                self.follow_row_slot(o, pa, int(getattr(o, "SSArrayIndex", 0)))

        link = self.new_link(body, bid, det_placement, array="", index=0)
        set_label(link, det_label)
        link.SSHidden = det_hidden
        if det_pulled:
            add_props(link, SSPulledFrom=det_pulled)
        if asm is not None:
            asm.addObject(link)
            self.bind_assembly_member(link, asm)

        row_pushes = [p for p in post_pattern if p["oid"] in row_affected]
        det_pushes = [p for p in post_pattern if p["oid"] in det_affected]
        for p in post_pattern:
            if p["oid"] not in row_affected and p["oid"] not in det_affected:
                self.doc.removeObject(p["sketch"].Name)

        self.restore_post_pattern_pushes(pa, row_pushes, outside)
        self.rebind_outside_row(outside, body, pa)

        if det_pushes:
            self.doc.recompute()
            tools = {}
            for p in det_pushes:
                sketch = self.doc.copyObject(p["sketch"], False) if p["oid"] in row_affected else p["sketch"]
                self.follow_frame(sketch, link, p["pose"])
                direction = p["pose"].Rotation.multVec(V(0, 0, -1 if p["reversed_dir"] else 1))
                tool = self.extrusion(sketch, direction, p["depth"], "Outside tool")
                tool.DirMode = "Normal"
                tool.Reversed = p["reversed_dir"]
                tool.LengthRev = p["reverse"]
                if p["through"]:
                    self.follow_through(tool, link, direction, p["depth"], p["reverse"])
                elif (floor := tools.get(p["floor"])) is not None:
                    self.follow_floor(tool, floor, p["depth"])
                tools[p["oid"]] = tool
                self._stack_outside_tool(link, link, self._outside_input(link, link), tool, p["cut"], p["oid"])
                self.doc.recompute()
        return link

    def detach_draft_member(self, member):
        """Materialize standalone App::Link(s) for a native row member (or component station) and remove its slot."""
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
            if row_answers(arr).point_stations:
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
        if row_answers(arr).point_stations:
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
        if getattr(arr, "SSSource", "") == member.BodyId:
            heir = next((m.BodyId for m in self.draft_row_members(arr) if m.BodyId != member.BodyId), "")
            if heir:
                arr.SSSource = heir
                if getattr(member.LinkedObject, "ComponentName", "") == member.BodyId:
                    member.LinkedObject.ComponentName = heir
        return link

    def delete_draft_member(self, member, excluding):
        """Delete one copy from a native row, as its kind says (`RowAnswers.drop`); returns the copy that took the row
        over if it was the first, as a list."""
        return getattr(self, row_answers(member.arr).drop)(member, excluding)

    def _straight_row_heir(self, arr, excluding):
        members = self.row_members(arr, excluding)
        heir = next((m for m in members if not self.board(m).is_body), None)
        # A board made unique before the new first copy no longer has a slot to follow.
        tied = [m.BodyId for m in members if self.board(m).is_body
                and (heir is None or m.SSArrayIndex < heir.SSArrayIndex)]
        if tied:
            self.op_detach({"targets": tied})
        return heir

    def _drop_linear_member(self, member, excluding):
        """A LinearPattern: its gaps close up round the deleted copy; the first survivor takes the host Body over."""
        arr = member.arr
        bid = member.BodyId
        is_source = (arr.SSSource == bid)
        entries = self.draft_entries(arr)
        body = linear_host_body(arr)
        if is_source:
            heir = self._straight_row_heir(arr, excluding)
            if heir is None:
                arr.SSRole = "deleted"
                if body is not None:
                    body.SSRole = "deleted"
                return []
            heir_bid = heir.BodyId
            heir_pl = heir.Placement
            heir_idx = int(heir.SSArrayIndex)
            heir_nudge = float(getattr(heir, "SSArrayNudge", 0.0) or 0.0)
            self._rebase_straight_row(arr, heir_pl)
            arr.SSSource = heir_bid
            self._set_linear_gaps(arr, self.linear_row_gaps(arr)[heir.slot_idx:])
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
                    self.follow_row_slot(o, arr, o.SSArrayIndex, nudge=float(getattr(o, "SSArrayNudge", 0.0)) - heir_nudge)
            return [heir]
        self._remove_linear_slot(arr, member.slot_idx, bid, mark_key="deleted")
        return []

    def _drop_draft_member(self, member, excluding):
        """A Draft Ortho or Point row: the first survivor takes the array over if the first board goes."""
        arr = member.arr
        bid = member.BodyId
        is_source = (arr.SSSource == bid)
        entries = self.draft_entries(arr)
        rk = row_kind(arr)
        if member._part is not None:
            # Multi-Body component station: mark the part deleted, and promote if deleting the source station.
            if is_source and rk == "ortho":
                partners = [m for m in self.draft_row_members(arr) if m.slot_idx == member.slot_idx
                            and m.BodyId != bid and m.BodyId not in excluding]
                if partners:
                    arr.SSSource = partners[0].BodyId
                    is_source = False
            if is_source:
                later = [m for m in self.draft_row_members(arr) if m.BodyId not in excluding and m.slot_idx > member.slot_idx]
                survivors = [m for m in later if not getattr(m, "SSPulledFrom", "")]
                if not survivors:
                    survivors = later
                if not survivors:
                    arr.SSRole = "deleted"
                    if rk == "point" and hasattr(getattr(arr, "PointObject", None), "SSRole"):
                        arr.PointObject.SSRole = "deleted"
                    return []
                heir = survivors[0]
                if rk == "ortho":
                    shift_slots = heir.slot_idx
                    self._rebase_straight_row(arr, arr.Placement.multiply(self.draft_slot_local_placement(arr, shift_slots, heir._entry)))
                    arr.SSSource = heir.BodyId
                    self._set_draft_entries(arr, self._shifted_entries(entries, shift_slots))
                    self._shorten_straight_row(arr, shift_slots)
                else:
                    drop_st = member._entry.get("station", "")
                    kept = [e for e in entries if e.get("station") != drop_st]
                    self._drop_station(arr, drop_st)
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
            if rk == "point":
                for e in entries:
                    if e.get("deleted"):
                        self._drop_station(arr, e.get("station", ""))
                entries = [e for e in entries if not e.get("deleted")]
            self._set_draft_entries(arr, entries)
            return []
        if is_source:
            heir = self._straight_row_heir(arr, excluding) if rk == "ortho" else next(iter(self.row_members(arr, excluding)), None)
            if heir is None:
                # Whole array is gone: mark array (and stations/spacing) deleted for remove_unneeded().
                arr.SSRole = "deleted"
                if rk == "point":
                    if hasattr(getattr(arr, "PointObject", None), "SSRole"):
                        arr.PointObject.SSRole = "deleted"
                    if hasattr(getattr(arr, "SSSpacing", None), "SSRole"):
                        arr.SSSpacing.SSRole = "deleted"
                return []
            heir_bid = heir.BodyId
            if rk == "ortho":
                shift_slots = int(heir.SSArrayIndex)
                heir_nudge = float(getattr(heir, "SSArrayNudge", 0.0) or 0.0)
                heir_pl = heir.Placement
                self._rebase_straight_row(arr, heir_pl)
                arr.SSSource = heir_bid
                # If heir was a nudged App::Link, fold it back into slot 0 of arr.
                if self.board(heir).is_link:
                    asm = self.assembly_of(heir)
                    if asm is not None and heir in asm.Group:
                        asm.removeObject(heir)
                    for c in "xyz":
                        heir.setExpression(f"Placement.Base.{c}", None)
                    heir.BodyId = ""
                    heir.SSRole = "promoted-into-array"
                    self.doc.removeObject(heir.Name)
                remaining = self._shifted_entries(entries, shift_slots)
                for ne in remaining:
                    if ne["id"] == heir_bid:
                        ne.update(external=False, nudged=False, nudge=0.0)
                self._set_draft_entries(arr, remaining)
                self._shorten_straight_row(arr, shift_slots)
                for o in list(self.doc.Objects):
                    if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name:
                        o.SSArrayIndex = max(int(o.SSArrayIndex) - shift_slots, 0)
                        new_nudge = float(getattr(o, "SSArrayNudge", 0.0) or 0.0) - heir_nudge
                        self.follow_row_slot(o, arr, o.SSArrayIndex, nudge=new_nudge)
                # If the promoted heir had a non-zero nudge, shift remaining unnudged ArrayMembers by -heir_nudge
                # so every surviving board keeps its exact world position (A47).
                if abs(heir_nudge) > 1e-9:
                    for m in list(self.draft_row_members(arr)):
                        if m.BodyId != heir_bid:
                            self.nudge_draft_ortho_member(m, -heir_nudge)
            else:
                kept = [e for e in entries if e.get("id") != bid]
                for e in entries:
                    if e.get("id") == bid:
                        self._drop_station(arr, e.get("station", ""))
                arr.SSSource = heir.BodyId
                self._set_draft_entries(arr, kept)
            return [heir]
        # Deleting a non-source member
        if rk == "point":
            kept = [e for e in entries if e.get("id") != bid]
            for e in entries:
                if e.get("id") == bid:
                    self._drop_station(arr, e.get("station", ""))
            self._set_draft_entries(arr, kept)
        else:
            for e in entries:
                if e.get("id") == bid:
                    e["deleted"] = True
                    break
            self._set_draft_entries(arr, entries)
        return []

    @staticmethod
    def _shifted_entries(entries, shift):
        """A straight row's member records after its first `shift` slots go: the rest, renumbered from 0."""
        out = []
        for i, e in enumerate(entries[shift:], shift):
            ne = dict(e)
            ne["index"] = int(ne.get("index", i)) - shift
            out.append(ne)
        return out

    @staticmethod
    def _shorten_straight_row(arr, shift):
        """Take `shift` slots off a straight Draft row, keeping the step between copies."""
        new_n = max(int(arr.NumberX) - shift, 1)
        if getattr(arr, "Distributed", False):
            step = V(arr.IntervalX)
            if new_n > 1:
                arr.Span = step * (new_n - 1)
            else:
                for c in "xyz":
                    arr.setExpression(f"IntervalX.{c}", None)
                arr.IntervalX = step
        arr.NumberX = new_n

    def _drop_station(self, arr, name):
        """Take the station `name` out of a point row's stations and the document ('' does nothing)."""
        if not name:
            return
        stations = arr.PointObject
        stations.Links = [v for v in stations.Links if v.Name != name]
        if self.doc.getObject(name) is not None:
            self.doc.removeObject(name)

    def _drop_polar_member(self, member, excluding):
        """Either polar row. The first board hands the row to the next copy. Any other copy leaves its slot: taken out of
        a PolarPattern, left empty in a Draft array. A part of a component goes alone while the rest of it stays."""
        arr, bid = member.arr, member.BodyId
        partners = [m for m in self.draft_row_members(arr) if m.slot_idx == member.slot_idx and m.BodyId != bid
                    and m.BodyId not in excluding]
        if arr.SSSource == bid and not partners:
            return self._hand_on_polar_row(member)
        if arr.SSSource == bid:
            arr.SSSource = partners[0].BodyId
        if (vacate := row_answers(arr).vacate) is not None:
            getattr(self, vacate)(arr, member.slot_idx, bid)
            return []
        entries = self.draft_entries(arr)
        for entry in entries:
            parts = entry.get("parts", ())
            for item in parts or [entry]:
                if item["id"] == bid:
                    item["deleted"] = True
                    entry["deleted"] = all(p.get("deleted") for p in parts or [entry])
        self._set_draft_entries(arr, entries)
        return []

    def _hand_on_polar_row(self, member):
        """The next copy becomes a polar row's first board: the row turns to stand there (the turn leaves its own centre
        and axis where they are) and the slots before it go. What was placed from the row keeps its place. Returns the
        new first board, or nothing when no copy is left: then the row is deleted."""
        arr, host = member.arr, row_host(member.arr)
        boards = [o for o in self.doc.Objects if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name]
        later = [m for m in self.draft_row_members(arr) if m.slot_idx > member.slot_idx]
        if not later:
            if boards:
                self.op_detach({"targets": [o.BodyId for o in boards]})
            arr.SSRole = host.SSRole = "deleted"
            return []
        part = (member._part or {}).get("body_name")
        heir = min(later, key=lambda m: (m.slot_idx, (m._part or {}).get("body_name") != part))
        entries, step = self.draft_entries(arr), self.polar_row_step(arr)
        at = next(i for i, e in enumerate(entries) if e["id"] == heir._entry["id"])
        first = int(entries[at].get("index", at))
        # Boards made unique from slots before the new first one have no slot any more.
        if before := [o.BodyId for o in boards if int(o.SSArrayIndex) < first]:
            self.op_detach({"targets": before})
        for o in boards:
            if o.BodyId not in before:
                o.SSArrayIndex = int(o.SSArrayIndex) - first

        assembly = self.assembly_of(host)
        followers = [o for o in self.doc.Objects if self.follows_motion(o, host)]
        framed = self.frame_followers(host)   # outside features
        turn = self.draft_slot_local_placement(arr, heir.slot_idx, heir._entry)
        back = turn.inverse()
        self.clear_motion(host, "Placement.Base", self.assembly_pose(assembly))
        host.Placement = host.Placement.multiply(turn)
        self.bind_row_to_assembly(arr, assembly)
        if row_answers(arr).on_host:
            self._rebase_pattern_sketches(host, arr, back)
        for o in framed:
            o.SSLocalPlacement = back.multiply(o.SSLocalPlacement)
        for o in followers:
            if getattr(o, "SSRole", "") == "assembly-placement":
                self.follow_assembly(o, "Placement.Base", host)
            elif getattr(o, "SSRole", "") in ("body", "source"):
                self.follow_row_slot(o, arr, int(getattr(o, "SSArrayIndex", 0)))

        arr.SSSource = heir.BodyId
        kept = [dict(e, index=int(e.get("index", at + i)) - first) for i, e in enumerate(entries[at:])]
        self._lay_out_polar_row(arr, kept, step)
        return [self.body(heir.BodyId)]

    def _remove_polar_slot(self, arr, slot_idx, bid, *, mark_key="deleted"):
        """Take `bid`'s slot out of a PolarPattern: one copy fewer, and the two angles beside it become one."""
        step = self.polar_row_step(arr)
        entries = self.draft_entries(arr)
        for entry in entries:
            if entry.get("id") == bid:
                entry[mark_key] = True
        self._lay_out_polar_row(arr, entries, step)

    def _lay_out_polar_row(self, arr, entries, step):
        """Stand a polar row's copies at `step` degrees x their index, in FreeCAD's own properties. A PolarPattern with no
        slot missing is an Extent over its Angle; with one missing it is a Spacing of Offset `step`, the wider angle in
        Spacings (Extent doesn't read them). A Draft array keeps its empty slots."""
        answers = row_answers(arr)
        self._set_draft_entries(arr, entries)
        slots = list(range(len(entries)))
        if answers.on_host:
            slots = [int(e.get("index", i)) for i, e in enumerate(entries) if not e.get("deleted") and not e.get("external")]
        n = len(slots)
        even = slots == list(range(n))
        setattr(arr, answers.count_property, n)
        arr.SSStepAngle = step
        arr.Angle = step * n if even and abs(abs(step * n) - 360.0) < 1e-6 else step * max(slots[-1], 1)
        if answers.on_host:
            arr.Mode = "Extent" if even else "Spacing"
            arr.Offset = step
            arr.Spacings = [-1.0 if b - a == 1 else step * (b - a) for a, b in zip(slots, slots[1:])]

    def spread_polar_row(self, arr, angle):
        """The panel's Angle, already set on the row: its copies spread over it, an empty slot staying one."""
        if str(getattr(arr, "Mode", "Extent")) != "Spacing":
            if int(getattr(arr, row_answers(arr).count_property)) > 1:
                arr.SSStepAngle = self.polar_row_step(arr)
            return
        entries = self.draft_entries(arr)
        last = max(int(e.get("index", 0)) for e in entries if not e.get("deleted") and not e.get("external"))
        self._lay_out_polar_row(arr, entries, angle / (last + 1 if abs(abs(angle) - 360.0) < 1e-6 else last))

    def _free_polar_index(self, arr, live, step):
        """The index for one more copy of a PolarPattern with a slot missing: after the last, or a free one if that
        would come round to the first board."""
        taken = {int(e.get("index", 0)) for e in live}
        index = max(taken) + 1
        if abs(step * index) > 360.0 - 1e-6:
            index = next((i for i in range(1, index) if i not in taken), None)
        if index is None:
            raise OpError(f"{arr.Label} has no room on the circle for another copy", about=[arr.SSSource])
        return index

    def row_members(self, arr, excluding=()):
        return sorted((o for b, o in self.bodies().items()
                       if b not in excluding and getattr(o, "SSArray", "") == arr.Name),
                      key=lambda o: (o.SSArrayIndex, o.BodyId))

    def promote_row_sources(self, source, excluding):
        """Hand each row to its first occupied slot, keeping every survivor's world frame."""
        heirs = []
        arrays = [a for a in self.arrays_of(source) if a.SSSource == source.BodyId]
        for arr in arrays:
            if self.row_members(arr, excluding) and not self.board(source).is_mirror:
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

    def empty_row_slots(self, bodies=None):
        occupied = {}
        for obj in (self.bodies() if bodies is None else bodies).values():
            name = getattr(obj, "SSArray", "")
            if name:
                occupied.setdefault(name, set()).add(obj.SSArrayIndex)
        offsets = {}
        for arr in self.doc.Objects:
            if not is_row(arr) or hasattr(arr, "Origin"):
                continue
            answers = row_answers(arr)
            if answers.step == "turn":
                continue                      # no linear step: an offset would draw the ghost over the first board
            if answers.native:
                step = self.row_step(arr)
                if answers.ghosts == "deleted":
                    for e in self.draft_entries(arr):
                        idx = int(e.get("index", 0))
                        if idx > 0 and e.get("deleted"):
                            offsets.setdefault(arr.SSSource, []).append(list(step * idx))
                elif answers.ghosts == "empty_slots":
                    for slot in range(1, int(getattr(arr, answers.count_property))):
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
