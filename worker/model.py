"""Model: Napkin operations on a FreeCAD document. This file reads the document and has the building
blocks (boards, extrusions, booleans); each kind of action is a mixin in its own file, found by action_mixins().
The op types Model handles are its op_<type> methods (HANDLERS).

`action_mixins()` discovers every top-level `*Actions` class by reading sources with `ast` before importing;
a method name defined by two mixins is an error. `resolve_face` finds a planar face by normal and point containment
(rejecting missing/ambiguous matches). `edit_frame()` translates edits through component placements and mirrors into
definition coordinates: new tools must not assume world and local frames coincide.
Entry points: apply, HANDLERS, action_mixins, resolve_face, drawing_face_offset, drawing_owners, edit_frame, boolean."""
import importlib
import json
import math
import os
from contextlib import nullcontext

import FreeCAD as App
import Part
import Sketcher
from board_kinds import (
    ArrayAssembly, ArrayMember, BoardRef, is_array_assembly, is_row, linear_host_body as _linear_host_body, linear_row_of,
    mirror_plane_of, mirror_source_of, native_world_shape,
    outside_base as _outside_base, outside_dependents as _outside_dependents,
    outside_features as _outside_features, outside_scope_of, outside_tip as _outside_tip,
    parent_placement as _bk_parent_placement, row_answers, row_host, row_kind,
)
from common import (
    Frame, NORMAL_TOL, OpError, PICK_TOL, TOL, V, add_props, board_label, is_line, mesh_sag, plane_of,
    rotation_from, unit, vec,
)
from op_contracts import discover_mixins
from naming import board_shape_chain, rolled_back, set_label, step_name, step_of

CONTRACTS = [
    {
        "type": "set_board_tip",
        "fields": {
            "body": {"kind": "nonempty string"},
            "step": {"kind": "integer", "unit": "number"},
            "prev_step": {"required": False, "kind": "integer", "unit": "number", "viewport_only": True},
            "members": {"required": False, "kind": "BoardSteps"},   # T347: a group's click, each shape's step
        },
        "refers_to": ["body"],
        "creates": ["id"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "fit",
        "ensures": ["plane_fit.check_fitted_end"],
        "fields": {
            "body": {"kind": "nonempty string"},
            "target_body": {"kind": "nonempty string"},
            "axis": {"kind": "integer", "unit": "number", "choices": [0, 1, 2]},
            "face": {"kind": "FacePlane"},
            "fit_mode": {"kind": "integer", "unit": "number", "choices": [0, 1, 2]},
            "reverse": {"required": False, "kind": "bool", "default": False},
        },
        "refers_to": ["body", "target_body"],
        "creates": ["id"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "property_edit",
        "fields": {
            "body": {"kind": "nonempty string"},
            "object": {"kind": "nonempty string"},
            "property": {"kind": "nonempty string"},
            "value": {"kind": "any"},
            "mode": {"kind": "string", "choices": ["value", "expression", "token"]},
            "expected": {"required": False, "kind": "PropertySnapshot", "nullable": True},
            "tape": {"required": False, "kind": "TapeMeasure"},
            "token": {"required": False, "kind": "string"},      # H625: a token's reference name (mode "token")
            "face": {"required": False, "kind": "TieFace"},      # H628: a picked face as the token (mode "token"), instead of tape
            "default_unit": {"required": False, "kind": "string", "choices": ["mm", "cm", "m", "in", "ft"]},
            "note": {"required": False, "kind": "string", "ignored": True},   # why, for the history (H743)
        },
        "refers_to": ["body", "tape.a.body", "tape.b.body", "face.body"],
        "creates": ["id"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "unfit",
        "fields": {
            "body": {"required": True, "kind": "string"},
            "axis": {"required": True, "kind": "integer", "unit": "number"},
            "value": {"required": True, "kind": "string"},
            "default_unit": {"required": False, "kind": "string", "choices": ["mm", "cm", "m", "in", "ft"]},
        },
        "refers_to": ["body"],
        "creates": ["id"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "new_board",
        "ensures": ["plane_fit.check_fitted_end"],
        "fields": {
            "target": {"required": True, "kind": "Target"},
            "distance": {"required": True, "kind": "number", "unit": "length"},
            "body": {"required": True, "kind": "string"},
            "assembly": {"required": False, "kind": "string"},
            "group": {"required": False, "kind": "string"},
            "outside": {"required": False, "kind": "bool", "default": False},
            "support": {"required": False, "kind": "string"},
            "share_piece": {"required": False, "kind": "bool", "default": False},
            # A73 (H665): a separate piece pulled inside a board's linked set: the new piece's id on each other copy
            "copies": {"required": False, "kind": "AssemblyCopyIds"},
            "fit": {"required": False, "kind": "FitSpec"},
            "to_face": {"required": False, "kind": "TieFace", "nullable": True},
            "tape": {"required": False, "kind": "TapeMeasure"},     # H620: the pull's length follows a tape reading
            "ties": {"required": False, "kind": "TieSwitches"},     # H699: what the new board ties to (I125)
            "direction": {"required": False, "kind": "UnitDirection"},  # I174: custom world-space outward travel axis
        },
        "refers_to": ["target.rect", "target.face.body", "target.region.lines[]", "assembly", "support", "fit.target_body",
                      "to_face.body", "tape.a.body", "tape.b.body"],
        "creates": ["id", "body", "group", "copies.*"],
        "tool": "viewport/tools/push_tool.gd",
    },
    {
        "type": "resize_stock",
        "fields": {
            "target": {"required": True, "kind": "Target"},
            "distance": {"required": True, "kind": "number", "unit": "length"},
        },
        "refers_to": ["target.face.body"],
        "creates": ["id"],
        "tool": "viewport/tools/push_tool.gd",
    },
]


def face_way(normal):
    """Which way a face looks, in the window's words (rect_tool.gd `_face_name`): "faces the back"."""
    axis = max(range(3), key=lambda i: abs(normal[i]))
    if abs(normal[axis]) < 0.99:
        return "slopes that way"
    return ("faces right", "faces the back", "faces up")[axis] if normal[axis] > 0 else ("faces left", "faces the front", "faces down")[axis]


def action_mixins(worker_dir=None):
    """The action mixins: every class named *Actions at the top level of a worker module (push.py: PushActions,
    ...). A new kind of action joins Model by being a new file with such a class: nothing here lists them. Each
    file's source is checked and parsed once (shared with op_contracts) before anything is imported, so modules
    without one (replay.py, drawing.py, ...) are never imported. In file-name order; two mixins defining the same
    name is an error (so the order never decides which one runs)."""
    mixins = discover_mixins() if worker_dir is None else discover_mixins(worker_dir)
    found = [getattr(importlib.import_module(module), cls) for module, cls in mixins]
    owner = {}
    for cls in found:
        for attr in vars(cls):
            if attr.startswith("__"):
                continue
            if attr in owner:
                raise ImportError(f"{owner[attr]} and {cls.__name__} both define {attr}")
            owner[attr] = cls.__name__
    return found


class Model(*action_mixins()):
    """Napkin operations on a FreeCAD document. Holds no state of its own, only what it can work out again."""

    def __init__(self, doc):
        self.doc = doc
        self.status_notes = []
        self.known_ops = lambda: ()      # Session provides branch + current ops for naming deleted drawings on errors
        self.overlaps = {}               # BodyId -> a row copy's last overlap answer (H811, BoardRef._kept_overlap)
        self._touched = None             # H806: where the plane just asked for touches a curved face
        self._held_steps = {}           # per op: each Body's later steps as they were before it (later_steps.hold)
        self._dressup_face_shifts = {}   # per-op pushed face shifts in each edited Body's frame
        self._prior_ops = ()
        self._last_named = {}
        self._op_index = -1
        self._retired_lines = False

    def add_status_note(self, note):
        """Record an informational note for the current op's status entry (e.g. a dropped dress-up edge, H394)."""
        if note and note not in self.status_notes:
            self.status_notes.append(note)

    def board(self, target):
        """Return a stateless BoardRef for a BodyId string or board object (H340)."""
        return BoardRef(self, self.body(target) if isinstance(target, str) else target)

    # ---------- Native row helpers (thin wrappers over board_kinds.py) ----------
    @staticmethod
    def is_linear_row(obj):
        return row_kind(obj) == "linear"

    @staticmethod
    def is_ortho_row(obj):
        return row_kind(obj) == "ortho"

    @staticmethod
    def is_point_row(obj):
        return row_kind(obj) == "point"

    @staticmethod
    def linear_host_body(arr):
        """The PartDesign::Body owning a PartDesign::LinearPattern row."""
        return _linear_host_body(arr)

    @staticmethod
    def linear_row_axis_local(arr):
        """Unit direction vector of a PartDesign::LinearPattern in its Body's local frame."""
        direction = getattr(arr, "Direction", None)
        u = None
        if direction and direction[0] is not None:
            d_obj = direction[0]
            role = getattr(d_obj, "Role", "")
            if role == "X_Axis":
                u = V(1, 0, 0)
            elif role == "Y_Axis":
                u = V(0, 1, 0)
            elif role == "Z_Axis":
                u = V(0, 0, 1)
            elif d_obj.TypeId == "PartDesign::Line":
                u = unit(d_obj.Placement.Rotation.multVec(V(0, 0, 1)))
        if u is None:
            step = V(getattr(arr, "SSStep", V(1, 0, 0)))
            u = unit(step) if step.Length > 1e-12 else V(1, 0, 0)
        return u * -1.0 if getattr(arr, "Reversed", False) else u

    @staticmethod
    def linear_row_default_gap(arr):
        """Default per-gap spacing in mm for a PartDesign::LinearPattern (Offset for Spacing, Length/(n-1) for Extent)."""
        occ = max(int(getattr(arr, "Occurrences", 1)), 1)
        mode = str(getattr(arr, "Mode", "Spacing"))
        if mode == "Extent" or mode == "0":
            return float(arr.Length.Value) / (occ - 1) if occ > 1 else float(arr.Offset.Value)
        return float(arr.Offset.Value)

    @classmethod
    def linear_row_gaps(cls, arr):
        """Per-gap distances in mm for slots 0..Occurrences-1 of a PartDesign::LinearPattern."""
        occ = max(int(getattr(arr, "Occurrences", 1)), 1)
        g_def = cls.linear_row_default_gap(arr)
        sp = list(arr.Spacings) if str(arr.Mode) == "Spacing" else []
        return [float(sp[k]) if (k < len(sp) and sp[k] >= 0.0) else g_def for k in range(occ - 1)]

    @staticmethod
    def polar_row_step(arr):
        """Degrees from one slot of a polar row to the next: a PolarPattern's Offset in Spacing mode, else its (or the
        Draft array's) Angle shared out; a full circle's last copy stops one step short of the first."""
        if str(getattr(arr, "Mode", "Extent")) == "Spacing":
            return float(arr.Offset.Value)
        n = int(getattr(arr, row_answers(arr).count_property, 1))
        if n <= 1:
            return float(getattr(arr, "SSStepAngle", 0.0))
        raw = getattr(arr, "Angle", 0.0)
        angle = float(raw.Value) if hasattr(raw, "Value") else float(raw)
        return angle / n if abs(abs(angle) - 360.0) < 1e-6 else angle / (n - 1)

    @classmethod
    def polar_slot_angle(cls, arr, slot_idx):
        """Degrees from a polar row's first board to slot `slot_idx`. Only Spacing mode reads Spacings (-1: the Offset)."""
        step = cls.polar_row_step(arr)
        if str(getattr(arr, "Mode", "Extent")) != "Spacing":
            return step * slot_idx
        sp = list(arr.Spacings)
        return sum(step if k >= len(sp) or sp[k] == -1.0 else float(sp[k]) for k in range(slot_idx))

    @staticmethod
    def is_array_member(obj):
        return isinstance(obj, ArrayMember)

    @staticmethod
    def draft_entries(arr):
        raw = getattr(arr, "SSMembers", "") or "[]"
        try:
            return json.loads(raw)
        except Exception:
            return []

    @staticmethod
    def _set_draft_entries(arr, entries):
        arr.SSMembers = json.dumps(entries, separators=(",", ":"))

    def _update_draft_member_field(self, arr, bid, key, value):
        entries = self.draft_entries(arr)
        changed = False
        for entry in entries:
            if "parts" in entry:
                for p in entry["parts"]:
                    if p["id"] == bid:
                        p[key] = value
                        changed = True
                        break
            elif entry.get("id") == bid:
                entry[key] = value
                changed = True
                break
        if changed:
            self._set_draft_entries(arr, entries)

    def draft_active_slots(self, arr):
        """Return list of (slot_idx, entry) for active slots in a LinearPattern, Ortho, or Point row.
        Tolerates native FreeCAD edits to Occurrences, NumberX, or PointObject.Links."""
        entries = self.draft_entries(arr)
        answers = row_answers(arr)
        if answers.on_host:
            n = max(int(getattr(arr, answers.count_property, 0)), 0)
            live = [e for e in entries if not e.get("deleted") and not e.get("external")]
            out = []
            for i in range(n):
                if i < len(live):
                    entry = live[i]
                else:
                    src = getattr(arr, "SSSource", arr.Name)
                    nid = f"{src}_{i + 1}"
                    entry = {"id": nid, "index": i, "label": board_label(nid),
                             "hidden": False, "nudge": 0.0, "external": False, "deleted": False}
                out.append((i, entry))
            return out
        if is_row(arr) and not answers.point_stations:
            n = max(int(getattr(arr, answers.count_property, 0)), 0)
            out = []
            by_slot = entries[:n]
            for i in range(n):
                if i < len(by_slot):
                    entry = by_slot[i]
                else:
                    src = getattr(arr, "SSSource", arr.Name)
                    entry = {"id": f"{src}_{i + 1}", "index": i, "label": board_label(f"{src}_{i + 1}"),
                             "hidden": False, "station": "", "external": False, "deleted": False}
                out.append((i, entry))
            return out
        if answers.point_stations:
            pt_obj = getattr(arr, "PointObject", None)
            links = list(getattr(pt_obj, "Links", ())) if pt_obj is not None else []
            by_station = {e.get("station"): e for e in entries if e.get("station") and not e.get("external") and not e.get("deleted")}
            out = []
            for i, vertex in enumerate(links):
                entry = by_station.get(vertex.Name)
                if entry is None:
                    src = getattr(arr, "SSSource", arr.Name)
                    nid = f"{src}_{i + 1}"
                    entry = {"id": nid, "index": i, "label": board_label(nid),
                             "hidden": False, "station": vertex.Name, "external": False, "deleted": False}
                out.append((i, entry))
            return out
        return []

    def draft_slot_local_placement(self, arr, slot_idx, entry):
        """Slot placement in `arr`'s local frame (before `arr.Placement`)."""
        answers = row_answers(arr)
        if answers.step == "turn":
            slot_angle = self.polar_slot_angle(arr, slot_idx)
            if answers.on_host:
                ax_obj = arr.Axis[0] if getattr(arr, "Axis", None) else None
                local_centre = V(ax_obj.Placement.Base) if ax_obj is not None else V()
                local_axis = ax_obj.Placement.Rotation.multVec(V(0, 0, 1)) if ax_obj is not None else V(0, 0, 1)
                if getattr(arr, "Reversed", False):
                    local_axis = -local_axis
                return (App.Placement(local_centre, App.Rotation())
                        .multiply(App.Placement(V(), App.Rotation(local_axis, slot_angle)))
                        .multiply(App.Placement(-local_centre, App.Rotation())))
            local_centre = V(getattr(arr, "Center", V()))
            local_axis = V(getattr(arr, "Axis", V(0, 0, 1)))
            if local_axis.Length < 1e-12:
                local_axis = V(0, 0, 1)
            turn = (App.Placement(local_centre, App.Rotation())
                    .multiply(App.Placement(V(), App.Rotation(local_axis, slot_angle)))
                    .multiply(App.Placement(-local_centre, App.Rotation())))
            base_pl = getattr(getattr(arr, "Base", None), "Placement", None) or App.Placement()
            return turn.multiply(base_pl) if not base_pl.isIdentity(1e-9) else turn
        if answers.step == "pattern":
            gaps = self.linear_row_gaps(arr)
            dist = sum(gaps[:slot_idx])
            u = self.linear_row_axis_local(arr)
            return App.Placement(u * dist, App.Rotation())
        base_pl = getattr(getattr(arr, "Base", None), "Placement", None) or App.Placement()
        if answers.point_stations:
            st_name = entry.get("station", "")
            v = arr.Document.getObject(st_name) if st_name else None
            if v is None:
                pt_obj = getattr(arr, "PointObject", None)
                links = list(getattr(pt_obj, "Links", ())) if pt_obj is not None else []
                v = links[slot_idx] if slot_idx < len(links) else None
            pos = V(v.X.Value, v.Y.Value, v.Z.Value) if v is not None else V()
            pl = App.Placement(pos, App.Rotation())
        else:
            step = V(getattr(arr, "IntervalX", V()))
            pl = App.Placement(step * slot_idx, App.Rotation())
        return pl.multiply(base_pl) if not base_pl.isIdentity(1e-9) else pl

    def draft_row_members(self, arr):
        """Yield ArrayMember objects for all live, non-external, non-deleted members of a Draft Link Array."""
        for slot_idx, entry in self.draft_active_slots(arr):
            if entry.get("external") or entry.get("deleted") or entry.get("solid_consumed"):
                continue
            if "parts" in entry:
                for p in entry["parts"]:
                    if not p.get("deleted") and not p.get("external") and not p.get("solid_consumed"):
                        yield ArrayMember(self, arr, slot_idx, entry, part=p)
            else:
                yield ArrayMember(self, arr, slot_idx, entry)

    def draft_row_assemblies(self, arr):
        """Yield ArrayAssembly objects for a multi-Body App::Part component Draft Link Array."""
        for slot_idx, entry in self.draft_active_slots(arr):
            if entry.get("external") or entry.get("deleted") or not entry.get("assembly_id"):
                continue
            members = [ArrayMember(self, arr, slot_idx, entry, part=p)
                       for p in entry.get("parts", ())
                       if not p.get("deleted") and not p.get("external") and not p.get("solid_consumed")]
            for bid in entry.get("extra_bodies", ()):
                extra = next((o for o in self.doc.Objects if getattr(o, "SSRole", "") == "body" and getattr(o, "BodyId", "") == bid), None)
                if extra is not None:
                    members.append(extra)
            inner, held = entry.get("groups", ()), {}       # each inner group's own boards and groups, by its Part
            for member in members:
                held.setdefault((getattr(member, "_part", None) or {}).get("group", ""), []).append(member)
            for info in reversed(inner):                    # listed outermost first
                if own := held.get(info["body_name"]):
                    group = ArrayAssembly(self, arr, slot_idx, entry, own, info)
                    held.setdefault(info.get("inside", ""), []).append(group)
                    yield group
            if members:
                yield ArrayAssembly(self, arr, slot_idx, entry, held.get("", []))

    def row_total_count(self, arr):
        """Total number of boards/stations in a row (including original and any external unique members)."""
        answers = row_answers(arr)
        if answers.on_host:
            ext = sum(1 for o in self.doc.Objects
                      if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name)
            return max(int(getattr(arr, answers.count_property, 1)), 1) + ext
        if is_row(arr) and not answers.point_stations:
            return max(int(getattr(arr, answers.count_property, 1)), 1)
        if answers.point_stations:
            entries = self.draft_entries(arr)
            pt_obj = getattr(arr, "PointObject", None)
            live_stations = {v.Name for v in getattr(pt_obj, "Links", ())} if pt_obj is not None else set()
            count = 0
            for e in entries:
                if e.get("deleted"):
                    continue
                if e.get("external") or e.get("station") in live_stations:
                    count += 1
            return max(count, len(live_stations))
        return 1

    def row_spacing_obj(self, arr):
        """Object carrying editable IntervalX/Offset for a native row."""
        if row_answers(arr).step == "spacing":
            sp = getattr(arr, "SSSpacing", None)
            if sp is not None:
                return sp
        return arr

    def row_step(self, arr):
        """World-space step vector between regular slots of `arr`."""
        step = row_answers(arr).step
        if step == "turn":
            return V()
        if step == "pattern":
            body = row_host(arr)
            u = self.linear_row_axis_local(arr)
            g = self.linear_row_default_gap(arr)
            local = u * g
            return body.Placement.Rotation.multVec(local) if body is not None else local
        if step == "interval":
            return arr.Placement.Rotation.multVec(V(arr.IntervalX))
        if step == "spacing":
            sp = getattr(arr, "SSSpacing", None)
            raw = V(sp.IntervalX) if sp is not None and hasattr(sp, "IntervalX") else V(getattr(arr, "SSStep", V()))
            return arr.Placement.Rotation.multVec(raw)
        return V(getattr(arr, "Step", V()))

    def row_span(self, arr):
        """World-space span vector of `arr`."""
        answers = row_answers(arr)
        if answers.step == "turn":
            return V()
        if answers.step == "pattern":
            body = row_host(arr)
            u = self.linear_row_axis_local(arr)
            mode = str(getattr(arr, "Mode", "Spacing"))
            if mode == "Extent" or mode == "0":
                local = u * float(arr.Length.Value)
            else:
                local = u * (float(arr.Offset.Value) * max(int(arr.Occurrences) - 1, 0))
            return body.Placement.Rotation.multVec(local) if body is not None else local
        if getattr(arr, "Distributed", False):
            return arr.Placement.Rotation.multVec(V(getattr(arr, "Span", V())))
        return self.row_step(arr) * max(self.row_total_count(arr) - 1, 0)

    # ---------- reading the document ----------
    def bodies(self):
        out = {}
        for o in self.doc.Objects:
            role = getattr(o, "SSRole", None)
            if role == "body" and o.BodyId:
                out[o.BodyId] = o
            elif is_row(o):
                for member in self.draft_row_members(o):
                    if member.BodyId not in out:
                        out[member.BodyId] = member
        return out

    def body(self, bid):
        obj = self.bodies().get(bid)
        if obj is None:
            raise OpError(f"unknown body '{bid}'", about=[bid])
        return obj

    def assemblies(self):
        out = {o.AssemblyId: o for o in self.doc.Objects if getattr(o, "SSRole", None) == "assembly"}
        for o in self.doc.Objects:
            if is_row(o):
                for asm in self.draft_row_assemblies(o):
                    if asm.AssemblyId not in out:
                        out[asm.AssemblyId] = asm
        return out

    def row_sources(self):
        """The BodyIds that have rows copied from them: one pass over the document, for `row_of` (H265)."""
        return {a.SSSource for a in self.doc.Objects if is_row(a)}

    def row_of(self, obj, sources):
        """The row a board belongs to (its source's BodyId), or "": `arrays_of(obj)[0].SSSource`, without
        scanning the document per board (every holder `arrays_of` returns has that SSSource)."""
        outside = getattr(obj, "SSOutsideScope", None)
        if is_row(outside):
            return outside.SSSource
        name = getattr(obj, "SSArray", "")
        src = self.doc.getObject(name).SSSource if name else getattr(obj, "BodyId", None)
        return src if src in sources else ""

    def assembly_of(self, obj):
        """The assembly a board, a row or a group is in (a FreeCAD group of boards, T20), or None."""
        if is_array_assembly(obj):
            return obj.outer or self.assembly_of(obj.arr)
        ref = self.board(obj)
        if ref.is_station:
            if ref.is_pattern_station:
                body = ref.row_host
                return self.assembly_of(body) if body is not None else None
            if obj._part is not None and obj._entry.get("assembly_id"):
                inner = obj._part.get("group", "")
                return self.assemblies().get(next((g["id"] for g in obj._entry.get("groups", ())
                                                   if g["body_name"] == inner), obj._entry["assembly_id"]))
            return self.assembly_of(obj.arr)
        scope = getattr(obj, "SSOutsideScope", None)
        if scope is not None and obj.SSRole == "body" and getattr(scope, "SSRole", "") == "assembly":
            return scope
        for g in obj.InList:
            if getattr(g, "SSRole", None) == "assembly":
                return g
        return None

    def rect_obj(self, rid):
        for o in self.doc.Objects:
            if getattr(o, "RectId", None) == rid:
                return o
        return None

    def drawing(self, identity):
        """A native drawing feature, with a line preferred to its generated outline."""
        if not identity:
            return None
        line = next((o for o in self.doc.Objects if getattr(o, "SSLineId", None) == identity), None)
        return line if line is not None else self.rect_obj(identity)

    def editable_drawing(self, identity):
        obj = self.drawing(identity)
        if obj is None or not all(g.TypeId == "App::DocumentObjectGroup" and getattr(g, "SSRole", "") != "assembly"
                                  for g in obj.InList):
            raise OpError(f"'{identity}' is not a stand-alone drawing", about=[identity])
        return obj

    def drawing_owners(self):
        """OnBody by drawing ID, preferring the line to any derived outline with the same ID."""
        owners = {}
        for obj in self.doc.Objects:
            line = getattr(obj, "SSLineId", "")
            profile = getattr(obj, "RectId", "")
            if line:
                owners[line] = getattr(obj, "OnBody", "")
            elif profile:
                owners.setdefault(profile, getattr(obj, "OnBody", ""))
        return owners

    def drawing_face_offset(self, obj, board_shape, offset):
        """Return the in-face translation, or None if the drawing leaves its original face."""
        if getattr(obj, "SSLineId", ""):
            shape = self.world_shape(obj)
            normal = obj.Placement.Rotation.multVec(V(0, 0, 1))
        else:
            shape, normal, *_ = self._resolve_push_target({"rect": obj.RectId})
        if abs(offset.dot(normal)) > TOL or not shape.Vertexes:
            return None
        point = shape.Vertexes[0].Point
        for face in board_shape.Faces:
            surface = plane_of(face)
            if surface is None:
                continue
            distance = (point - surface.Position).dot(surface.Axis)
            if abs(distance) > TOL or face.normalAt(0, 0).dot(normal) < NORMAL_TOL:
                continue
            correction = surface.Axis * distance
            original = shape.translated(-correction)
            if face.distToShape(original)[0] > TOL:
                continue
            projected = offset - surface.Axis * offset.dot(surface.Axis)
            moved = original.translated(projected)
            covered = moved.common(face)
            # A filled profile must cover no void, and a line or exact arc must fit along its whole length.
            if moved.Faces:
                inside = covered.Area > 0 and moved.Area - covered.Area <= TOL * TOL
            else:
                inside = covered.Length > 0 and moved.Length - covered.Length <= TOL
            if inside:
                return projected - correction
        return None

    def forget_drawing_outlines(self, drawings):
        """An edited line can invalidate a generated face. Keep faces still driving a native feature."""
        def segment(edge):
            if is_line(edge) and len(edge.Vertexes) == 2:
                return tuple(v.Point for v in edge.Vertexes)
            return None

        changed = [pair for drawing in drawings if getattr(drawing, "SSLineId", "")
                   for edge in self.world_shape(drawing).Edges if (pair := segment(edge))]
        if not changed:
            return

        def affected(a, b):
            return any((a.isEqual(x, TOL) and b.isEqual(y, TOL)) or
                       (a.isEqual(y, TOL) and b.isEqual(x, TOL)) for x, y in changed)

        for outline in self.doc.Objects:
            if getattr(outline, "SSRole", "") == "line-profile" and self._free(outline, set()):
                if any(affected(*pair) for edge in self.world_shape(outline).Edges if (pair := segment(edge))):
                    self.doc.removeObject(outline.Name)

    @staticmethod
    def is_instance(obj):
        return BoardRef(None, obj).is_instance

    @staticmethod
    def is_mirror(obj):
        return BoardRef(None, obj).is_mirror

    @staticmethod
    def mirror_source(m):
        return mirror_source_of(m)

    @classmethod
    def mirror_plane(cls, mirror):
        return mirror_plane_of(mirror)

    @staticmethod
    def _parent_placement(obj):
        return _bk_parent_placement(obj)

    @staticmethod
    def outside_dependents(scope):
        return _outside_dependents(scope)

    @classmethod
    def outside_features(cls, scope):
        return _outside_features(scope)

    @staticmethod
    def outside_base(feature):
        return _outside_base(feature)

    @classmethod
    def outside_tip(cls, scope):
        return _outside_tip(scope)

    @classmethod
    def outside_scope(cls, obj):
        return outside_scope_of(obj)

    def world_shape(self, obj):
        return BoardRef(self, obj).world_shape()

    @classmethod
    def _native_world_shape(cls, obj):
        return native_world_shape(obj)

    def definition(self, obj):
        return self.board(obj).definition

    def edit_frame(self, obj):
        return self.board(obj).edit_frame()

    def edit_solid(self, board, label):
        """edit_frame for an op that changes the board's solid: refuses a board with no solid yet."""
        c, fr = self.edit_frame(board)
        if c.Tip is None or c.Tip.Shape.isNull():
            raise OpError(f"{label} has no solid yet", about=[board.BodyId])
        return c, fr

    def add_edited(self, changed, bid, c, board):
        """Record board `bid` as changed; an edit inside a shared definition (c is not the board) changes its family."""
        changed.append(bid)
        if c is not board:
            import plane_fit
            changed.extend(b for b in plane_fit.family_bodies(self, board) if b not in changed)

    def group(self, name, label):
        g = self.doc.getObject(name)
        if g is None:
            g = self.doc.addObject("App::DocumentObjectGroup", name)
            g.Label = label
        return g

    def resolve_face(self, ref, shape=None):
        """Find a planar face by geometry: matching outward normal and containing the point. The window's point
        comes from its mesh (a few micrometres off the exact plane on a sloped face, H350), so the match allows
        PICK_TOL; callers that need the plane itself take it from the face (plane_from does)."""
        obj = self.body(ref["body"])
        n_want = unit(vec(ref["normal"]))
        p = vec(ref["point"])
        hits, curved = [], []
        for f in (self.world_shape(obj) if shape is None else shape).Faces:
            srf = plane_of(f)
            if srf is None:
                curved.append(f)
                continue
            if abs((p - srf.Position).dot(srf.Axis)) > PICK_TOL + 1e-9:     # cheap: the point isn't on this face's plane
                continue
            u0, u1, v0, v1 = f.ParameterRange
            n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
            if n.dot(n_want) < NORMAL_TOL:
                continue
            if f.distToShape(Part.Vertex(p))[0] <= PICK_TOL + 1e-9:
                hits.append(f)
        def facing(f):      # the point on a curved face (inside it, by the mesh's sag), which faces the way the click did
            if f.distToShape(Part.Vertex(p))[0] > mesh_sag(f) + PICK_TOL:
                return False
            return f.normalAt(*f.Surface.parameter(p)).dot(n_want) > 0.9
        if not hits and any(facing(f) for f in curved):
            raise OpError(f"that face of {board_label(ref['body'])} is curved: this needs a flat face", about=[ref["body"]])
        if not hits:
            raise OpError(f"no face of '{ref['body']}' {face_way(n_want)} where you clicked. Point at that face again", about=[ref["body"]])
        if len(hits) > 1:
            raise OpError(f"{len(hits)} faces of '{ref['body']}' meet where you clicked. Click nearer the middle of one", about=[ref["body"]])
        return obj, hits[0], n_want

    def plane_from(self, spec):
        if "on" in spec and (curved := self.curved_plane(spec["on"])) is not None:
            origin, n, self._touched, on = curved
        elif "on" in spec:
            _, face, wanted = self.resolve_face(spec["on"])
            u0, u1, v0, v1 = face.ParameterRange
            n = unit(face.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
            if n.dot(wanted) < 0:
                n = n * -1
            point = vec(spec["on"]["point"])
            origin = point - n * (point - plane_of(face).Position).dot(n)     # exactly on the face, not on the pick
            on = spec["on"]["body"]
        else:
            n = unit(vec(spec["normal"]))
            origin = vec(spec["origin"])
            on = ""
        if "xdir" in spec:
            x = unit(vec(spec["xdir"]))
        elif abs(n.z) > 0.9:
            x = V(1, 0, 0)            # horizontal planes: u along world X
        else:
            x = unit(V(0, 0, 1).cross(n))   # vertical planes: u horizontal, v up
        x = unit(x - n * x.dot(n))
        y = n.cross(x)
        return origin, x, y, n, on

    def curved_plane(self, ref):
        """`tangent_plane` when `ref` is on a curved face, else None (a flat face, or nothing: `resolve_face` says)."""
        if "touch" in ref:
            return self.tangent_plane(ref)
        try:
            self.resolve_face(ref)
            return None
        except OpError as flat_miss:
            try:
                return self.tangent_plane(ref)
            except OpError as e:
                if str(e).startswith("no face of"):
                    raise flat_miss
                raise

    # ---------- building blocks ----------
    def new_board(self, bid, placement=None):
        if bid in self.bodies():
            raise OpError(f"body id '{bid}' already exists", about=[bid])
        c = self.doc.addObject("PartDesign::Body", "Board")
        set_label(c, board_label(bid))
        c.AllowCompound = False
        add_props(c, BodyId=bid, SSRole="body", SSMaterial="", ComponentName="", SSGrain=App.Vector(0, 0, 0),
                  SSHidden=False)
        if placement is not None:
            c.Placement = placement
        return c

    def set_tip(self, container, feat):
        old = container.Tip
        if feat not in getattr(container, "Group", ()):
            container.addObject(feat)
        if old is not None and old != feat:
            old.Visibility = False
            if hasattr(old, "ShapeMaterial") and hasattr(feat, "ShapeMaterial") and getattr(container, "SSMaterial", ""):
                feat.ShapeMaterial = old.ShapeMaterial     # FreeCAD sees the material on the board's current solid
        feat.Visibility = True
        container.Tip = feat

    @staticmethod
    def _sketch_rect_dims(sk):
        """Return (length, width) from named Length/Width constraints on a rect-profile sketch, or None."""
        if sk is None or sk.TypeId != "Sketcher::SketchObject":
            return None
        by_name = {c.Name: c.Value for c in getattr(sk, "Constraints", []) if c.Name in ("Length", "Width")}
        if "Length" in by_name and "Width" in by_name:
            return float(by_name["Length"]), float(by_name["Width"])
        return None

    def pd_rect_sketch(self, body, p0, ex, ey, label, *, rect_id="", on_body=""):
        """A placed, constrained rectangular Sketcher::SketchObject inside a PartDesign::Body (A54)."""
        z = unit(ex.cross(ey))
        x = unit(ex)
        y = z.cross(x)
        w, h = ex.Length, ey.Length
        create = self.doc.addObject if body is None else body.newObject
        sk = create("Sketcher::SketchObject", "Sketch")
        set_label(sk, label)
        sk.Placement = App.Placement(p0, rotation_from(x, y, z))
        corners = [V(0, 0, 0), V(w, 0, 0), V(w, h, 0), V(0, h, 0)]
        for a, b in zip(corners, corners[1:] + corners[:1]):
            sk.addGeometry(Part.LineSegment(a, b), False)
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 2, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", 2, 2, 3, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", 3, 2, 0, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
        sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
        sk.addConstraint(Sketcher.Constraint("Horizontal", 2))
        sk.addConstraint(Sketcher.Constraint("Vertical", 1))
        sk.addConstraint(Sketcher.Constraint("Vertical", 3))
        c_len = sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, w))
        sk.renameConstraint(c_len, "Length")
        c_wid = sk.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, h))
        sk.renameConstraint(c_wid, "Width")
        props = {"SSRole": "rect-profile"}
        if rect_id:
            props["RectId"] = rect_id
            props["OnBody"] = on_body
        add_props(sk, **props)
        sk.Visibility = False
        return sk

    @classmethod
    def _add_face_wires_to_sketch(cls, sk, local_face, on_x=False):
        """Project a planar face's wires (in body-local coords) into `sk`'s XY plane and add as sketch geometry."""
        for wire in cls.outline_in_plane(local_face, sk.Placement, on_x):
            for curve in wire:
                sk.addGeometry(curve, False)

    @staticmethod
    def _trimmed_spline(edge, *, flat_z=False):
        """A copy of a B-spline or ellipse edge trimmed to its parameter range, optionally flattened to z=0."""
        curve = edge.Curve
        if isinstance(curve, Part.Ellipse):
            spline = curve.toBSpline(edge.FirstParameter, edge.LastParameter)
        else:
            spline = curve.copy()
            if abs(edge.FirstParameter - spline.FirstParameter) > 1e-9 or abs(edge.LastParameter - spline.LastParameter) > 1e-9:
                spline.segment(edge.FirstParameter, edge.LastParameter)
        if flat_z:
            for i, p in enumerate(spline.getPoles(), 1):
                spline.setPole(i, V(p.x, p.y, 0.0))
        return spline

    @classmethod
    def re_end_edge(cls, edge, q0, q1):
        """An open arc or curve with its ends moved to `q0`, `q1`: an arc through its middle, or a clamped B-spline."""
        if edge.isClosed():
            return edge
        u0, u1 = edge.FirstParameter, edge.LastParameter
        p0, p1 = edge.valueAt(u0), edge.valueAt(u1)
        if (q0 - p0).Length <= 1e-9 and (q1 - p1).Length <= 1e-9:
            return edge
        if is_line(edge):
            return Part.makeLine(q0, q1) if (q1 - q0).Length > TOL else edge
        curve = edge.Curve
        if isinstance(curve, Part.Circle):
            pm = edge.valueAt(0.5 * (u0 + u1))
            if (q1 - q0).Length > TOL and (pm - q0).cross(q1 - q0).Length > TOL * (q1 - q0).Length:
                return Part.Arc(q0, pm, q1).toShape()
            return Part.makeLine(q0, q1) if (q1 - q0).Length > 1e-7 else edge
        if isinstance(curve, (Part.BSplineCurve, Part.Ellipse)):
            spline = cls._trimmed_spline(edge)
            if not spline.isPeriodic():
                if (q0 - p0).Length > 1e-9:
                    spline.setPole(1, q0)
                if (q1 - p1).Length > 1e-9:
                    spline.setPole(spline.NbPoles, q1)
                return spline.toShape()
        return edge

    @classmethod
    def outline_in_plane(cls, face, pose, on_x=False):
        """A planar face's wires as lists of curves in the XY plane of `pose`, each end exactly on the next one's.
        `on_x`: what comes within TOL of the x axis is put on it. A Revolve spins about it, and FreeCAD can't spin an
        outline that crosses its axis by even a millionth of a millimetre (H900)."""
        plane_face, out = face.copy(), []
        where, plane_face.Placement = plane_face.Placement, App.Placement()
        plane_face.transformShape(pose.inverse().multiply(where).toMatrix(), True)
        for wire in plane_face.Wires:
            curves = []
            out.append(curves)
            # A drawn arc can end a hair short of the board's edge (the window's single precision): the face joins
            # them within tolerance, the sketch wouldn't close. Every end goes onto the first arc's end there (then a
            # curve's): a tangent arc or a curve isn't rounded as other arcs are, so those miss each other too (H874).
            bent = sorted((e for e in wire.Edges if not is_line(e) and not e.isClosed()),
                          key=lambda e: not isinstance(e.Curve, Part.Circle))
            ends = []
            for p in (e.valueAt(t) for e in bent for t in (e.FirstParameter, e.LastParameter)):
                p = V(p.x, p.y, 0.0)
                if all((p - q).Length > TOL for q in ends):
                    ends.append(p)
            if not ends and all(is_line(e) for e in wire.Edges):
                # Snap near-equal x/y across polygonal vertices so float32 ULP noise (~1e-5 mm) doesn't tilt faces
                # past FreeCAD's Refine tolerance and leave seam lines on later face pulls.
                xs, ys = [], []

                def _snap_coord(val, pool):
                    for ref in pool:
                        if abs(val - ref) <= TOL * 0.1:
                            return ref
                    pool.append(val)
                    return val

                ends = [V(_snap_coord(p.x, xs), _snap_coord(p.y, ys), 0.0)
                        for e in wire.Edges for p in (e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter))]

            def snapped(p):
                near = min(ends, key=lambda q: (q - p).Length, default=None)
                p = near if near is not None and (near - p).Length <= TOL else p
                return V(p.x, 0.0, 0.0) if on_x and abs(p.y) <= TOL else p

            def spline_met(spline):
                """The clamped spline with its two ends on its neighbours'."""
                for i in (1, spline.NbPoles):
                    if not spline.isPeriodic() and (snapped(spline.getPole(i)) - spline.getPole(i)).Length > 1e-9:
                        spline.setPole(i, snapped(spline.getPole(i)))
                return spline
            for edge in wire.Edges:
                curve = edge.Curve
                if is_line(edge):
                    p0, p1 = edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)
                    p0, p1 = snapped(V(p0.x, p0.y, 0.0)), snapped(V(p1.x, p1.y, 0.0))
                    if (p1 - p0).Length > 1e-7:
                        curves.append(Part.LineSegment(p0, p1))
                elif isinstance(curve, Part.Circle):
                    c = V(curve.Center.x, curve.Center.y, 0.0)
                    r = curve.Radius
                    if edge.isClosed():
                        if on_x and abs(r - abs(c.y)) <= TOL:
                            c.y = math.copysign(r, c.y)         # it touches the axis
                        curves.append(Part.Circle(c, V(0, 0, 1), r))
                    else:
                        u0, u1 = edge.FirstParameter, edge.LastParameter
                        p0 = edge.valueAt(u0)
                        pm = edge.valueAt(0.5 * (u0 + u1))
                        p1 = edge.valueAt(u1)
                        p0, pm, p1 = V(p0.x, p0.y, 0.0), V(pm.x, pm.y, 0.0), V(p1.x, p1.y, 0.0)
                        q0, q1 = snapped(p0), snapped(p1)
                        if max((q0 - p0).Length, (q1 - p1).Length) > 1e-9 and (q1 - q0).Length > TOL:
                            met = Part.Arc(q0, pm, q1).toShape().Curve      # through its neighbours' ends and its own middle
                            c, r, p0, p1 = V(met.Center.x, met.Center.y, 0.0), met.Radius, q0, q1
                        # Build a +Z-oriented arc passing through (p0, pm, p1).
                        a0 = math.atan2(p0.y - c.y, p0.x - c.x)
                        am = math.atan2(pm.y - c.y, pm.x - c.x)
                        a1 = math.atan2(p1.y - c.y, p1.x - c.x)
                        ccw = ((am - a0) % (2 * math.pi)) < ((a1 - a0) % (2 * math.pi))
                        start_a, end_a = (a0, a1) if ccw else (a1, a0)
                        if end_a <= start_a:
                            end_a += 2 * math.pi
                        curves.append(Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), r), start_a, end_a))
                elif isinstance(curve, (Part.BSplineCurve, Part.Ellipse)):
                    # H363: a drawn curve (or oval board's end, scale_base.py) stays one exact B-spline in the sketch.
                    curves.append(spline_met(cls._trimmed_spline(edge, flat_z=True)))
                else:
                    pts = edge.discretize(Deflection=0.1)
                    for a, b in zip(pts, pts[1:]):
                        pa, pb = V(a.x, a.y, 0.0), V(b.x, b.y, 0.0)
                        if (pb - pa).Length > 1e-7:
                            curves.append(Part.LineSegment(pa, pb))
        return out

    def pd_profile_sketch(self, body, local_face, label, *, pose=None, on_x=False):
        """Convert a planar face (in body-local coords) into a placed Sketcher::SketchObject inside `body`."""
        if pose is None:
            srf = local_face.Surface
            u0, u1, v0, v1 = local_face.ParameterRange
            n = unit(local_face.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
            x = V(1, 0, 0) if abs(n.z) > 0.9 else unit(V(0, 0, 1).cross(n))
            x = unit(x - n * x.dot(n))
            y = n.cross(x)
            origin = srf.Position if hasattr(srf, "Position") else local_face.CenterOfMass
            pose = App.Placement(origin, rotation_from(x, y, n))
        create = self.doc.addObject if body is None else body.newObject
        sk = create("Sketcher::SketchObject", "Sketch")
        set_label(sk, label)
        sk.Placement = pose
        self._add_face_wires_to_sketch(sk, local_face, on_x)
        sk.Visibility = False
        return sk

    def pd_adopt_sketch(self, body, sk, pose, label):
        """Move an existing loose Sketcher::SketchObject into `body` with the given local Placement."""
        for g in list(sk.InList):
            if g.TypeId == "App::DocumentObjectGroup":
                g.removeObject(sk)
        if sk not in body.Group:
            body.addObject(sk)
        sk.Placement = pose
        set_label(sk, label)
        sk.Visibility = False
        return sk

    def under_row(self, body, after_pattern=False):
        """A row's host takes a new feature before its pattern, so every copy has it: step the Tip back
        to the pattern's base and return the pattern (None when the body isn't a row's host)."""
        lp = body.Tip if (not after_pattern and row_kind(getattr(body, "Tip", None)) in ("linear", "polar")) else None
        if lp is not None:
            body.Tip = lp.BaseFeature
        return lp

    def seat_feature(self, body, feat, lp):
        """Make `feat` the body's result: as the base of the row pattern `lp` (from under_row), else as the Tip."""
        if lp is None:
            self.set_tip(body, feat)
            return
        if lp.BaseFeature is not None:
            lp.BaseFeature.Visibility = False
        lp.BaseFeature = feat
        if lp.Originals:
            lp.Originals = [feat]
        feat.Visibility = False
        body.Tip = lp
        lp.Visibility = True

    def pd_pad(self, body, profile, length, label, *, reversed_dir=False, oid="", after_pattern=False, direction=None):
        lp = self.under_row(body, after_pattern)
        pad = body.newObject("PartDesign::Pad", "Pad")
        set_label(pad, label)
        pad.Profile = profile
        pad.Length = abs(length)
        if direction is not None:
            pad.UseCustomVector = True
            pad.AlongSketchNormal = False
            pad.Direction = unit(direction)
            pad.Reversed = False
        else:
            pad.Reversed = bool(reversed_dir)
        pad.Refine = True
        profile.Visibility = False
        if oid:
            add_props(pad, SSOp=oid, SSOps=oid)
        self.seat_feature(body, pad, lp)
        return pad

    def pd_pocket(self, body, profile, length, label, *, through=False, reversed_dir=False, oid="", tied_to="",
                  after_pattern=False, direction=None):
        lp = self.under_row(body, after_pattern)
        pock = body.newObject("PartDesign::Pocket", "Pocket")
        set_label(pock, label)
        pock.Profile = profile
        if through:
            pock.Type = 1  # ThroughAll
            if hasattr(pock, "SideType"):
                pock.SideType = "Symmetric"
            else:
                pock.Midplane = True
        else:
            pock.Type = 0  # Length
            pock.Length = abs(length)
        if direction is not None:
            pock.UseCustomVector = True
            pock.AlongSketchNormal = False
            pock.Direction = unit(direction)
            pock.Reversed = False
        else:
            pock.Reversed = bool(reversed_dir)
        pock.Refine = True
        profile.Visibility = False
        add_props(pock, SSOp=oid, SSOps=oid, SSTiedTo=tied_to, **({"SSThrough": True} if through else {}))
        self.seat_feature(body, pock, lp)
        return pock

    def put_in(self, container, *objs):
        for o in objs:
            for g in o.InList:
                if g.TypeId == "App::DocumentObjectGroup":
                    g.removeObject(o)
            container.addObject(o)
            o.Visibility = False

    def plane_feature(self, p0, ex, ey, label, existing=None):
        """A Part::Plane covering p0 + s*ex + t*ey (0<=s,t<=1)."""
        z = unit(ex.cross(ey))
        x = unit(ex)
        y = z.cross(x)
        pl = existing or self.doc.addObject("Part::Plane", "Rect")
        pl.Length = ex.Length
        pl.Width = ey.Length
        pl.Placement = App.Placement(p0, rotation_from(x, y, z))
        if existing is None:
            pl.Label = label
        return pl

    def face_feature(self, face, label):
        f = self.doc.addObject("Part::Feature", "Face")
        f.Shape = face
        f.Label = label
        return f

    def extrusion(self, base, direction, length, label):
        ex = self.doc.addObject("Part::Extrusion", "Extrude")
        ex.Base = base
        ex.DirMode = "Custom"
        ex.Dir = unit(direction)
        ex.LengthFwd = abs(length)
        ex.Solid = True
        ex.Label = label
        return ex

    def rect_world(self, pl):
        gp = _bk_parent_placement(pl).multiply(pl.Placement)
        r = gp.Rotation
        p0 = gp.Base
        dims = self._sketch_rect_dims(pl)
        if dims is not None:
            length, width = dims
        else:
            length, width = pl.Length.Value, pl.Width.Value
        ex = r.multVec(V(1, 0, 0)) * length
        ey = r.multVec(V(0, 1, 0)) * width
        n = unit(r.multVec(V(0, 0, 1)))
        return p0, ex, ey, n

    @staticmethod
    def check_result(base, result, distance):
        """Napkin's rejections (I08), judged on what FreeCAD just computed (`result`) against the board
        before this op (`base`); no second boolean of our own. A rejected op's transaction is aborted."""
        if result.isNull() or not result.Solids:
            raise OpError("operation removed the whole body" if distance < 0 else "FreeCAD couldn't compute the merge")
        change = result.Volume - base.Volume
        if distance < 0 and abs(change) < 1e-3:
            raise OpError("the cut doesn't reach the board, so nothing was removed")
        if distance > 0 and change < 1e-3:
            raise OpError("nothing was added: the new piece is entirely inside the board")
        if distance > 0 and len(result.Solids) > len(base.Solids):
            raise OpError("the new piece doesn't touch the board it was drawn on")
        return result.Volume

    def op_new_board(self, op):
        """Create a new board from a profile or region, optionally fitted to another board (I74)."""
        return self._new_board_op(op)

    def op_resize_stock(self, op):
        """Resize an unfitted rectangular stock face directly, falling back to a boolean pad/cut (I74)."""
        return self._resize_stock_op(op)

    def op_fit(self, op):
        """Fit a board's stock axis to a face on another board (T162): see plane_fit.apply."""
        import plane_fit
        return plane_fit.apply(self, op)

    def op_unfit(self, op):
        """Remove a plane fit and restore plain stock at the entered length (T162): see plane_fit.replace."""
        import plane_fit
        return plane_fit.replace(self, op)

    def op_property_edit(self, op):
        """A native property changed in the Properties panel (T46): see object_properties.apply."""
        if op.get("mode") not in ("value", "expression", "token"):
            raise OpError(f"unknown property_edit mode {op.get('mode')!r}")
        from object_properties import apply
        return apply(self, op)

    def set_board_step(self, definition, feature, chain):
        pattern = linear_row_of(definition)
        if pattern is None:
            self.set_tip(definition, feature)
            return
        # Keep the pattern (and any later whole-row features) in the Body. Its input selects the shared step.
        if feature != chain[-1] and "SSHistoryEnd" not in pattern.PropertiesList:
            pattern.addProperty("App::PropertyLink", "SSHistoryEnd", "Napkin")
            pattern.SSHistoryEnd = chain[-1]
        pattern.BaseFeature = feature
        if pattern.Originals:
            pattern.Originals = [feature]
        if feature == chain[-1] and "SSHistoryEnd" in pattern.PropertiesList:
            pattern.removeProperty("SSHistoryEnd")

    def op_set_board_tip(self, op):
        """Show a board at one of its 3D shape steps (T312): Tip moves to that step's feature and the later steps stay
        in the Body, built on whatever comes before them (FreeCAD's own rollback, saved as it is, William Q2). `step`
        counts from 1; past the end means the last step. `prev_step` is the window's (where a coalesced scrub began).
        Going forward over a step FreeCAD can no longer build is refused, naming the step (G10).
        A group's click (T347) carries `members`, `{BodyId: step}` for each shape in the group (its Group history
        step's `at`, naming.group_steps): each shape goes to its own step, in one action."""
        bid, step = op["body"], int(op["step"])
        members = op.get("members")
        if not members:
            return self._set_board_tip(bid, step)
        self.body(bid)                  # the selected board, refused like any other if it's gone
        changed = []
        for member, at in members.items():
            changed += [b for b in self._set_board_tip(member, int(at)) if b not in changed]
        return changed

    def _set_board_tip(self, bid, step):
        ref = self.board(self.body(bid))
        definition = ref.definition
        if not ref.shown.steps_back:
            raise OpError(f"{board_label(bid)}'s shape comes from a row or a mirror: step back on the board it copies",
                          about=[bid])
        chain = board_shape_chain(definition)
        if not chain:
            raise OpError(f"{board_label(bid)} has no shape steps", about=[bid])
        step = min(max(step, 1), len(chain))
        self.set_board_step(definition, chain[step - 1], chain)
        self.doc.recompute()
        for i, feat in enumerate(chain[:step]):
            if not feat.isValid() or feat.Shape.isNull():
                raise OpError(f"Step {i + 1} of {board_label(bid)}, {step_of(feat, i)['label']}, no longer fits the "
                              f"earlier change: change it, or the step before it", about=[bid])
        return [b for b, o in self.bodies().items() if self.definition(o) == definition]

    def past_tip(self):
        """Names of the shape steps after each Body's Tip (T312): they may fail while rolled back, and say so when
        the board goes forward to them, rather than refusing the edit made at the earlier step."""
        return {f.Name for o in self.doc.Objects if o.TypeId == "PartDesign::Body" for f in rolled_back(o)}

    def catch_up_rolled_back(self, bad, later):
        """A step past Tip that fails stops FreeCAD recomputing its Body (the Body depends on every feature in it), so
        the board would keep its old shape: recompute those Bodies on their own, from their Tip (T312)."""
        for body in {o.getParentGeoFeatureGroup().Name: o.getParentGeoFeatureGroup() for o in bad
                     if o.Name in later and o.getParentGeoFeatureGroup() is not None}.values():
            body.recompute()

    def _run_op(self, op, read=None):
        """Check the op and run its handler: (the op as the handler got it, the boards changed). With `read` (a set),
        that op notes each field read from it there (field_audit)."""
        import op_contracts
        problem = op_contracts.validate(op)
        if problem:
            raise OpError(problem, about=[op["id"]] if "id" in op else ())
        own = op_contracts.coerce_integers(op)
        if read is not None:
            from field_audit import AuditedDict
            own = AuditedDict(own, _read=read)
        return own, getattr(self, "op_" + op["type"])(own)

    def apply(self, op):
        audit_path = os.environ.get("SERVE_FIELD_AUDIT")
        if not audit_path or op["type"] not in self.HANDLERS:
            return self._apply(op)
        from field_audit import append_record
        read, failed = set(), True
        try:
            changed = self._apply(op, read)
            failed = False
        finally:
            append_record(audit_path, op["type"], list(op), sorted(read), failed=failed)
        return changed

    def _apply(self, op, read=None):
        if op["type"] not in self.HANDLERS:
            raise OpError(f"unknown op type '{op['type']}'")
        import later_steps
        import op_contracts
        import plane_fit
        from guide import JOURNAL_ONLY_OPS
        native = op["type"] not in JOURNAL_ONLY_OPS
        self._retired_lines = False
        prior_ops = self._prior_ops if native else ()
        steps = self._held_steps = later_steps.hold(self) if native else {}
        face_before = later_steps.hold_faces(self) if native else None
        fit_inputs = plane_fit.refit_inputs(self, faces=face_before) if native else None
        spins = self.spins_made() if native else {}
        balls_cut = self.balls_cut() if native else {}
        # A step inserted or removed before a stepped-back board's later dress-ups renumbers their edges: hold them
        # by geometry around every native op, not in each op that can insert one (H415).
        held = self.hold_rolled_back_dressups() if native else []
        outside_held = self.hold_outside_edges(op) if native else []
        self._dressup_face_shifts.clear()
        self._piece_typed = False
        self._scaled, self._scaled_balls = {}, {}       # what Scale made anew, for what stands on it (scale.py)
        self._redrawn, self._redrawn_now = {}, {}       # outlines drawn again (edit_drawing.py): used up by later_steps
        shapes = self._shown_shapes() if op["type"] == "property_edit" else {}
        # A tool acting on a tape-linked value sets its own number and breaks the link; a Properties edit and Untie
        # handle tape links themselves (object_properties, links.untie)
        lifted = self.lift_tape_links(op) if native and op["type"] not in ("property_edit", "untie") else []
        sitting = self.hold_sitting() if native else None
        self._touched, drawn_before = None, {o.Name for o in self.doc.Objects}
        try:
            if native and prior_ops:
                self.flush_divided_pulls(op, prior_ops)
            with self.outside_edits_lifted(op) if native else nullcontext(), \
                    self.row_trims_kept(op) if native else nullcontext(), \
                    self.copies_keep_trims(op) if native else nullcontext():
                own, changed = self._run_op(op, read)
            if self._touched is not None:
                self.mark_touch(drawn_before, self._touched)
            if op["type"] in ("push_pull", "new_board") and own.get("tape"):
                self.tape_the_pull(own)
        except BaseException:
            if lifted:
                self.settle_tape_links(lifted, restore_all=True)
            raise
        if lifted:
            self.settle_tape_links(lifted)
        if not native:
            return changed
        self.keep_sitting(sitting)
        self.sync_draft_visibility()
        if op["type"] == "move" and plane_fit.snap_ties_after_move(self, own, before=face_before):
            pass        # H699: Move left it face to face with another board (`move_snap_ties`)
        for body in filter(None, map(self.doc.getObject, steps)):
            later_steps.ride_ahead(self, body)
        self.doc.recompute()  # Resolve native features and expressions before reading fit frames.
        # What stood on a face that moved goes with it, and later fillets find their edges again (H785).
        changed = list(dict.fromkeys(list(changed or []) + later_steps.settle(self, steps) + self.refresh_row_copies()
                                     + self.refresh_row_mirrors()))
        self.refind_outside_edges(op, outside_held)
        tied = plane_fit.refresh_board_ties(self, before=face_before)   # boards drawn against others back on their faces (I125, H699)
        if tied:
            self.doc.recompute()
            changed = list(dict.fromkeys(list(changed or []) + tied + later_steps.settle(self, steps)))
        reseated = self.reseat_through_holes()  # a step put in before a through hole: back on the surface (H444)
        if reseated:
            changed = list(dict.fromkeys(list(changed or []) + reseated))
        if held and self.refind_rolled_back_dressups(held, self._dressup_face_shifts):
            self.doc.recompute()
        fitted = plane_fit.refit_changed(self, fit_inputs)
        if fitted:
            self.doc.recompute()  # One recompute for the entire affected fit batch.
            fitted += later_steps.settle(self, steps)
        sat = self.carry_sitting(before=face_before)       # balls go with what they sit on (H861)
        if op["type"] == "move":
            sat += self.snap_sits(own)
        cut_stops, taped, round_before = [], [], face_before
        has_tapes = bool(self.tape_links())
        for round_idx in range(4):      # a face tie can read a board a tape link moves, and the other way round
            before_round = later_steps.hold_faces(self) if (round_idx or tied or fitted or sat) else face_before
            stops = self.refresh_face_ties(before=round_before) + self.refresh_stopped_edges(before=round_before)
            if stops:
                self.doc.recompute()
            tapes_faces = later_steps.hold_faces(self) if has_tapes and stops else before_round
            before_tapes = plane_fit.refit_inputs(self, faces=tapes_faces) if (has_tapes and fit_inputs) else None
            tapes = self.refresh_tape_links() if has_tapes else []
            if tapes and before_tapes:
                refit = plane_fit.refit_changed(self, before_tapes)   # a tape moved a board a fit follows (H817)
                if refit:
                    self.doc.recompute()
                    tapes = tapes + refit
            if stops or tapes:
                retied = plane_fit.refresh_board_ties(self, before=before_round)
                if retied:
                    self.doc.recompute()
                    stops = stops + retied
                sat += self.carry_sitting(before=before_round)
                stops += later_steps.settle(self, steps)
            cut_stops += stops
            taped += tapes
            if not tapes:
                break
            round_before = tapes_faces
        else:
            print(f"WORKER {op.get('id', op['type'])}: face ties and tape links still moving after 4 rounds "
                  f"({', '.join(sorted(set(map(str, tapes))))})", flush=True)
        if fitted or cut_stops or taped or sat:
            changed = list(dict.fromkeys(list(changed or []) + fitted + cut_stops + taped + sat))
        trims = self.refresh_trims()          # a fit or a tape link has moved a board that cuts others (H784)
        if trims:
            self.doc.recompute()
        self.mend_spins(spins, op)
        self.mend_booleans(balls_cut, op)
        trims += later_steps.settle(self, steps, last=True)      # everything has moved: refuse now if a step can't follow
        trims += self.reseat_riders(before=face_before)
        if trims:
            changed = list(dict.fromkeys(list(changed or []) + trims))
        bad = [o for o in self.doc.Objects if "Invalid" in o.State or "Error" in o.State]
        if bad:
            later = self.past_tip()
            self.catch_up_rolled_back(bad, later)
            bad = [o for o in bad if o.Name not in later]
        for o in bad:
            body = o.getParentGeoFeatureGroup()
            if o.isDerivedFrom("PartDesign::Feature") and body is not None and body.TypeId == "PartDesign::Body":
                typed = op.get("object", "") in (o.Name, *(used.Name for used in o.OutList if used.TypeId.startswith("Sketcher")))
                raise later_steps.refusal(self, body, o, edited=typed)
        if bad:
            raise OpError(f"FreeCAD couldn't recompute: {', '.join(step_name(o) for o in bad[:3])}")
        if op["type"] == "property_edit":     # the edit can't tell what followed it, so it names every board (H862)
            now = self._shown_shapes()
            changed = [b for b in changed if b == op["body"] or b not in shapes or b not in now
                       or not self._same_shape(shapes[b], now[b])]
        return changed

    def _shown_shapes(self):
        """{BodyId: its shape in the world}."""
        return {bid: self.world_shape(obj) for bid, obj in self.bodies().items()}

    @staticmethod
    def _same_shape(a, b):
        """Whether two readings of a board show the same thing: FreeCAD's own shape in the same place, which costs
        nothing to see, else (it was built again) the same box, volume and area."""
        if a.isPartner(b) and a.Placement.isSame(b.Placement, 1e-7):
            return True
        if a.isNull() or b.isNull():
            return a.isNull() == b.isNull()
        def size(shape):
            box = shape.BoundBox
            return (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax, shape.Volume, shape.Area)
        return all(abs(x - y) <= 1e-4 for x, y in zip(size(a), size(b)))


# The op types: one per op_<type> method, in Model or a mixin (an op's handler is its op_ method; helpers aren't
# named op_).
Model.HANDLERS = frozenset(n[3:] for n in dir(Model) if n.startswith("op_"))
