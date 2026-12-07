"""Model: Napkin operations on a FreeCAD document. This file reads the document and has the building
blocks (boards, extrusions, booleans); each kind of action is a mixin in its own file, found by action_mixins().
The op types Model handles are its op_<type> methods (HANDLERS).

`action_mixins()` discovers every top-level `*Actions` class by reading sources with `ast` before importing;
a method name defined by two mixins is an error. `resolve_face` finds a planar face by normal and point containment
(rejecting missing/ambiguous matches). `edit_frame()` translates edits through component placements and mirrors into
definition coordinates: new tools must not assume world and local frames coincide.
Entry points: apply, HANDLERS, action_mixins, resolve_face, drawing_face_offset, drawing_owners, edit_frame, boolean."""
import ast
import importlib
import json
import math
import os

import FreeCAD as App
import Part
import Sketcher
from common import (
    Frame, NORMAL_TOL, OpError, TOL, V, add_props, board_label, rotation_from, unit, vec,
)
from naming import set_label

CONTRACTS = [
    {
        "type": "fit",
        "ensures": ["plane_fit.check_fitted_end"],
        "fields": {
            "body": {"kind": "nonempty string"},
            "target_body": {"kind": "nonempty string"},
            "axis": {"kind": "integer", "choices": [0, 1, 2]},
            "face": {"kind": "FacePlane"},
            "fit_mode": {"kind": "integer", "choices": [0, 1, 2]},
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
            "mode": {"kind": "string", "choices": ["value", "expression"]},
            "expected": {"required": False, "kind": "PropertySnapshot", "nullable": True},
        },
        "refers_to": ["body"],
        "creates": ["id"],
        "tool": "viewport/property_panel.gd",
    },
    {
        "type": "unfit",
        "fields": {
            "body": {"required": True, "kind": "string"},
            "axis": {"required": True, "kind": "integer"},
            "value": {"required": True, "kind": "string"},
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
            "distance": {"required": True, "kind": "number"},
            "body": {"required": True, "kind": "string"},
            "assembly": {"required": False, "kind": "string"},
            "group": {"required": False, "kind": "string"},
            "outside": {"required": False, "kind": "bool", "default": False},
            "share_piece": {"required": False, "kind": "bool", "default": False},
            "fit": {"required": False, "kind": "FitSpec"},
        },
        "refers_to": ["target.rect", "target.face.body", "target.region.lines[]", "assembly", "fit.target_body"],
        "creates": ["id", "body", "group"],
        "tool": "viewport/tools/push_tool.gd",
    },
    {
        "type": "resize_stock",
        "fields": {
            "target": {"required": True, "kind": "Target"},
            "distance": {"required": True, "kind": "number"},
        },
        "refers_to": ["target.face.body"],
        "creates": ["id"],
        "tool": "viewport/tools/push_tool.gd",
    },
]


def action_mixins():
    """The action mixins: every class named *Actions at the top level of a worker module (push.py: PushActions,
    ...). A new kind of action joins Model by being a new file with such a class: nothing here lists them. Each
    file's source is read (ast) before anything is imported, so modules without one (replay.py, drawing.py, ...)
    are never imported. In file-name order; two mixins defining the same name is an error (so the order never
    decides which one runs)."""
    here = os.path.dirname(os.path.abspath(__file__))
    found = []
    for name in sorted(os.listdir(here)):
        if not name.endswith(".py") or name.startswith("test_") or name == "model.py":
            continue
        with open(os.path.join(here, name), encoding="utf-8") as f:
            tree = ast.parse(f.read(), name)
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.endswith("Actions"):
                found.append(getattr(importlib.import_module(name[:-3]), node.name))
    owner = {}
    for cls in found:
        for attr in vars(cls):
            if attr.startswith("__"):
                continue
            if attr in owner:
                raise ImportError(f"{owner[attr]} and {cls.__name__} both define {attr}")
            owner[attr] = cls.__name__
    return found


class ArrayMember:
    """Adapter presenting one station's board in a Draft Ortho/Point Link Array as a Napkin body (H317)."""

    TypeId = "Napkin::ArrayMember"
    SSRole = "body"
    ExpressionEngine = ()

    def __init__(self, model, arr, slot_idx, entry, part=None):
        self._model = model
        self.arr = arr
        self.slot_idx = slot_idx
        self._entry = entry
        self._part = part
        info = part if part is not None else entry
        self.BodyId = info["id"]
        self._label = info.get("label") or board_label(self.BodyId)
        self.SSArrayIndex = int(entry.get("index", slot_idx))
        self.SSArrayNudge = float(entry.get("nudge", 0.0))
        self.SSPulledFrom = info.get("pulled_from", "")
        self.Name = f"{arr.Name}#{self.BodyId}"
        self.Document = arr.Document

    @property
    def SSArray(self):
        return "" if self.BodyId == getattr(self.arr, "SSSource", "") else self.arr.Name

    @property
    def Label(self):
        return self._label

    @Label.setter
    def Label(self, value):
        self._label = value
        self._model._update_draft_member_field(self.arr, self.BodyId, "label", value)

    @property
    def SSHidden(self):
        info = self._part if self._part is not None else self._entry
        return bool(info.get("hidden", False))

    @SSHidden.setter
    def SSHidden(self, value):
        self._model._update_draft_member_field(self.arr, self.BodyId, "hidden", bool(value))

    @property
    def Visibility(self):
        return not self.SSHidden

    @property
    def LinkedObject(self):
        if self._model.is_linear_row(self.arr):
            return self._model.linear_host_body(self.arr)
        if self._part is not None:
            sub = self.arr.Document.getObject(self._part["body_name"])
            if sub is not None:
                return sub
        return self.arr.Base

    @property
    def Placement(self):
        local_pl = self._model.draft_slot_local_placement(self.arr, self.slot_idx, self._entry)
        if self._model.is_linear_row(self.arr):
            body = self._model.linear_host_body(self.arr)
            return body.Placement.multiply(local_pl) if body is not None else local_pl
        world_pl = self.arr.Placement.multiply(local_pl)
        if self._part is not None:
            sub = self.LinkedObject
            if sub is not None:
                world_pl = world_pl.multiply(sub.Placement)
        return world_pl

    @property
    def Shape(self):
        return self._model.world_shape(self)

    @property
    def InList(self):
        return []

    @property
    def OutList(self):
        return [self.LinkedObject] if self.LinkedObject is not None else []

    @property
    def PropertiesList(self):
        return ["BodyId", "SSRole", "SSArray", "SSArrayIndex", "SSArrayNudge", "SSHidden", "Placement", "Label"]

    def __eq__(self, other):
        return isinstance(other, ArrayMember) and self.arr.Name == other.arr.Name and self.BodyId == other.BodyId

    def __hash__(self):
        return hash((self.arr.Name, self.BodyId))

    def __repr__(self):
        return f"<ArrayMember {self.BodyId} in {self.arr.Name}[{self.slot_idx}]>"


class ArrayAssembly:
    """Adapter presenting one station's multi-Body App::Part component in a Draft Link Array as an assembly."""

    TypeId = "Napkin::ArrayAssembly"
    SSRole = "assembly"
    SSKind = "component"
    SSPose = None
    InList = ()

    def __init__(self, model, arr, slot_idx, entry, members):
        self._model = model
        self.arr = arr
        self.slot_idx = slot_idx
        self._entry = entry
        self.AssemblyId = entry["assembly_id"]
        self.Label = entry.get("assembly_label") or self.AssemblyId
        self.Name = f"{arr.Name}#asm#{self.AssemblyId}"
        self.Group = list(members)
        self.SSAnchor = members[0].BodyId if members else ""
        self.SSParentArray = arr.Name if entry.get("index", slot_idx) == 0 else ""
        self.SSPulledPiece = next((m.BodyId for m in members if getattr(m, "SSPulledFrom", "")), "")

    def __eq__(self, other):
        return isinstance(other, ArrayAssembly) and self.arr.Name == other.arr.Name and self.AssemblyId == other.AssemblyId

    def __hash__(self):
        return hash((self.arr.Name, self.AssemblyId))


class Model(*action_mixins()):
    """Napkin operations on a FreeCAD document. Holds no state of its own."""

    def __init__(self, doc):
        self.doc = doc

    # ---------- Native row helpers (A56 LinearPattern + Draft Ortho/Point Link Arrays) ----------
    @staticmethod
    def is_linear_row(obj):
        return obj is not None and getattr(obj, "SSRole", "") == "array" and getattr(obj, "SSArrayKind", "") == "linear"

    @staticmethod
    def is_draft_row(obj):
        return (obj is not None and getattr(obj, "SSRole", "") == "array"
                and getattr(obj, "SSArrayKind", "") in ("linear", "ortho", "point"))

    @staticmethod
    def is_ortho_row(obj):
        return obj is not None and getattr(obj, "SSRole", "") == "array" and getattr(obj, "SSArrayKind", "") == "ortho"

    @staticmethod
    def is_point_row(obj):
        return obj is not None and getattr(obj, "SSRole", "") == "array" and getattr(obj, "SSArrayKind", "") == "point"

    @staticmethod
    def linear_host_body(arr):
        """The PartDesign::Body owning a PartDesign::LinearPattern row."""
        return arr.getParentGeoFeatureGroup() if arr is not None and hasattr(arr, "getParentGeoFeatureGroup") else None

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
        sp = list(getattr(arr, "Spacings", ()))
        return [float(sp[k]) if (k < len(sp) and sp[k] >= 0.0) else g_def for k in range(occ - 1)]

    @staticmethod
    def is_array_member(obj):
        return isinstance(obj, ArrayMember)

    @staticmethod
    def is_array_assembly(obj):
        return isinstance(obj, ArrayAssembly)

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
        kind = getattr(arr, "SSArrayKind", "")
        if kind == "linear":
            n = max(int(getattr(arr, "Occurrences", 0)), 0)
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
        if kind == "ortho":
            n = max(int(getattr(arr, "NumberX", 0)), 0)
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
        if kind == "point":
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
        kind = getattr(arr, "SSArrayKind", "")
        if kind == "linear":
            gaps = self.linear_row_gaps(arr)
            dist = sum(gaps[:slot_idx])
            u = self.linear_row_axis_local(arr)
            return App.Placement(u * dist, App.Rotation())
        base_pl = getattr(getattr(arr, "Base", None), "Placement", None) or App.Placement()
        if kind == "point":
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
            if members:
                yield ArrayAssembly(self, arr, slot_idx, entry, members)

    def row_total_count(self, arr):
        """Total number of boards/stations in a row (including original and any external unique members)."""
        if self.is_linear_row(arr):
            ext = sum(1 for o in self.doc.Objects
                      if getattr(o, "SSRole", "") == "body" and getattr(o, "SSArray", "") == arr.Name)
            return max(int(getattr(arr, "Occurrences", 1)), 1) + ext
        if self.is_ortho_row(arr):
            return max(int(getattr(arr, "NumberX", 1)), 1)
        if self.is_point_row(arr):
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
        return int(getattr(arr, "Count", 0)) + 1

    def row_spacing_obj(self, arr):
        """Object carrying editable IntervalX/Offset for a native row."""
        if self.is_point_row(arr):
            sp = getattr(arr, "SSSpacing", None)
            if sp is not None:
                return sp
        return arr

    def row_step(self, arr):
        """World-space step vector between regular slots of `arr`."""
        if self.is_linear_row(arr):
            body = self.linear_host_body(arr)
            u = self.linear_row_axis_local(arr)
            g = self.linear_row_default_gap(arr)
            local = u * g
            return body.Placement.Rotation.multVec(local) if body is not None else local
        if self.is_ortho_row(arr):
            return arr.Placement.Rotation.multVec(V(arr.IntervalX))
        if self.is_point_row(arr):
            sp = getattr(arr, "SSSpacing", None)
            raw = V(sp.IntervalX) if sp is not None and hasattr(sp, "IntervalX") else V(getattr(arr, "SSStep", V()))
            return arr.Placement.Rotation.multVec(raw)
        return V(getattr(arr, "Step", V()))

    def row_span(self, arr):
        """World-space span vector of `arr`."""
        if self.is_linear_row(arr):
            body = self.linear_host_body(arr)
            u = self.linear_row_axis_local(arr)
            mode = str(getattr(arr, "Mode", "Spacing"))
            if mode == "Extent" or mode == "0":
                local = u * float(arr.Length.Value)
            else:
                local = u * (float(arr.Offset.Value) * max(int(arr.Occurrences) - 1, 0))
            return body.Placement.Rotation.multVec(local) if body is not None else local
        if self.is_draft_row(arr):
            if getattr(arr, "Distributed", False):
                return arr.Placement.Rotation.multVec(V(getattr(arr, "Span", V())))
            return self.row_step(arr) * max(self.row_total_count(arr) - 1, 0)
        if getattr(arr, "Distributed", False):
            return V(getattr(arr, "Span", V()))
        return V(getattr(arr, "Step", V())) * int(getattr(arr, "Count", 0))

    # ---------- reading the document ----------
    def bodies(self):
        out = {}
        for o in self.doc.Objects:
            role = getattr(o, "SSRole", None)
            if role == "body" and o.BodyId:
                out[o.BodyId] = o
            elif role == "array" and self.is_draft_row(o):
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
            if self.is_draft_row(o):
                for asm in self.draft_row_assemblies(o):
                    if asm.AssemblyId not in out:
                        out[asm.AssemblyId] = asm
        return out

    def row_sources(self):
        """The BodyIds that have rows copied from them: one pass over the document, for `row_of` (H265)."""
        return {a.SSSource for a in self.doc.Objects if getattr(a, "SSRole", "") == "array"}

    def row_of(self, obj, sources):
        """The row a board belongs to (its source's BodyId), or "": `arrays_of(obj)[0].SSSource`, without
        scanning the document per board (every holder `arrays_of` returns has that SSSource)."""
        outside = getattr(obj, "SSOutsideScope", None)
        if self.is_draft_row(outside):
            return outside.SSSource
        name = getattr(obj, "SSArray", "")
        src = self.doc.getObject(name).SSSource if name else getattr(obj, "BodyId", None)
        return src if src in sources else ""

    def assembly_of(self, obj):
        """The assembly a board is in (a FreeCAD group of boards, T20), or None."""
        if self.is_array_member(obj):
            if self.is_linear_row(obj.arr):
                body = self.linear_host_body(obj.arr)
                return self.assembly_of(body) if body is not None else None
            if obj._part is not None and obj._entry.get("assembly_id"):
                return self.assemblies().get(obj._entry["assembly_id"])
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
            surface = face.Surface
            if not isinstance(surface, Part.Plane):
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
            if isinstance(edge.Curve, Part.Line) and len(edge.Vertexes) == 2:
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
        return obj.TypeId in ("App::Link", "Napkin::ArrayMember")

    @staticmethod
    def is_mirror(obj):
        return obj.TypeId == "Part::Mirroring"

    @staticmethod
    def mirror_source(m):
        """The body a mirror reflects, stepping over the wrapper a component instance gets (mirror_input)."""
        s = m.Source
        if getattr(s, "SSRole", None) == "mirror-input":
            s = s.Links[0]
        return s.LinkedObject if getattr(s, "SSRole", "") == "mirror-placed-source" else s

    @classmethod
    def mirror_plane(cls, mirror):
        placement = cls._parent_placement(mirror)
        return placement.multVec(mirror.Base), placement.Rotation.multVec(mirror.Normal)

    @staticmethod
    def is_pd_body(obj):
        return obj is not None and obj.TypeId == "PartDesign::Body"

    @staticmethod
    def is_board_container(obj):
        return obj is not None and obj.TypeId in ("PartDesign::Body", "App::Part") and hasattr(obj, "Tip")

    @staticmethod
    def _parent_placement(obj):
        """Accumulated placement of any enclosing App::Part containers (identity when at document root)."""
        grp = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
        if grp is None:
            return App.Placement()
        chain = []
        while grp is not None:
            chain.append(grp.Placement)
            grp = grp.getParentGeoFeatureGroup() if hasattr(grp, "getParentGeoFeatureGroup") else None
        pl = App.Placement()
        for p in reversed(chain):
            pl = pl.multiply(p)
        return pl

    @staticmethod
    def outside_dependents(scope):
        return [obj for obj in scope.InList if getattr(obj, "SSOutsideScope", None) == scope]

    @classmethod
    def outside_features(cls, scope):
        return [obj for obj in cls.outside_dependents(scope) if obj.SSRole == "outside-feature"]

    @staticmethod
    def outside_base(feature):
        if feature.TypeId == "Part::Compound":
            return next(iter(feature.Links), None)
        return feature.Base

    @classmethod
    def outside_tip(cls, scope):
        features = cls.outside_features(scope)
        bases = {base.Name for feature in features if (base := cls.outside_base(feature)) is not None}
        return next((feature for feature in features if feature.Name not in bases), None)

    @classmethod
    def outside_scope(cls, obj):
        if isinstance(obj, ArrayMember):
            return obj.arr
        if (scope := getattr(obj, "SSOutsideScope", None)) is not None and obj.SSRole == "body":
            return scope
        owner = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
        if getattr(owner, "SSRole", "") == "assembly" and getattr(owner, "SSKind", "") == "component":
            return owner
        return obj if obj.TypeId == "App::Link" else None

    @classmethod
    def _linear_row_of_body(cls, obj):
        for feature in getattr(obj, "Group", ()):
            if cls.is_linear_row(feature):
                return feature
        return None

    @classmethod
    def _single_board_tip(cls, obj):
        """Tip feature representing a single unpatterned board for a Body definition."""
        lp = cls._linear_row_of_body(obj)
        if lp is not None and getattr(lp, "BaseFeature", None) is not None:
            return lp.BaseFeature
        return getattr(obj, "Tip", None)

    @classmethod
    def _array_member_shape(cls, obj):
        dfn = obj.LinkedObject
        if cls.is_linear_row(obj.arr):
            tip = obj.arr.BaseFeature
        else:
            tip = cls._single_board_tip(dfn)
        base = tip.Shape if tip is not None and not tip.Shape.isNull() else Part.getShape(dfn)
        if base is None or base.isNull():
            return Part.Shape()
        shape = base.copy()
        shape.transformShape(obj.Placement.toMatrix(), True)
        return shape

    @classmethod
    def _outside_member_shape(cls, shape, tip):
        if shape.isNull():
            return shape
        # Station identities come from overlap with the placed upstream definitions.
        # FreeCAD can reorder its solids after a recompute or split one board into several.
        bounds = shape.BoundBox
        solids = [solid for solid in cls.world_shape(tip).Solids
                  if bounds.intersect(solid.BoundBox) and solid.common(shape).Volume > 1e-3]
        if not solids:
            return Part.Shape()
        return solids[0] if len(solids) == 1 else Part.makeCompound(solids)

    @classmethod
    def world_shape(cls, obj):
        if isinstance(obj, ArrayMember):
            shape = cls._array_member_shape(obj)
            outside = cls.outside_tip(obj.arr)
            if outside is not None:
                return cls._outside_member_shape(shape, outside)
            if cls.is_linear_row(obj.arr):
                lp = obj.arr
                body = cls.linear_host_body(lp)
                if body is not None and body.Tip is not lp and not body.Shape.isNull():
                    return cls._outside_member_shape(shape, body)
            return shape
        shape = cls._native_world_shape(obj)
        scope = cls.outside_scope(obj) if getattr(obj, "SSRole", "") == "body" else None
        if scope is not None and (tip := cls.outside_tip(scope)) is not None:
            return cls._outside_member_shape(shape, tip)
        return shape

    @classmethod
    def _native_world_shape(cls, obj):
        lo = getattr(obj, "LinkedObject", None) if getattr(obj, "TypeId", "") == "App::Link" else None
        if lo is not None and (lp := cls._linear_row_of_body(lo)) is not None and getattr(lp, "BaseFeature", None) is not None:
            base = lp.BaseFeature.Shape
            if base is None or base.isNull():
                return Part.Shape()
            shape = base.copy()
            shape.transformShape(obj.Placement.toMatrix(), True)
        else:
            shape = Part.getShape(obj)
        parent_pl = cls._parent_placement(obj)
        if not parent_pl.isIdentity(1e-9) and shape is not None and not shape.isNull():
            shape = shape.copy()
            shape.transformShape(parent_pl.toMatrix(), True)
        return shape

    def definition(self, obj):
        """The board container whose features an edit really changes."""
        while self.is_mirror(obj):
            obj = self.mirror_source(obj)
        dfn = obj.LinkedObject if self.is_instance(obj) else obj
        if dfn is not None and not self.is_board_container(dfn) and hasattr(dfn, "getParentGeoFeatureGroup"):
            parent = dfn.getParentGeoFeatureGroup()
            if self.is_board_container(parent):
                return parent
        return dfn

    def edit_frame(self, obj):
        """Container that an edit on `obj` lands in, and the world -> container frame.
        Editing a mirrored copy edits its source with the tool mirrored back (A11 / I-series);
        editing a component instance edits the definition, through the instance's placement."""
        fr = Frame()
        while self.is_mirror(obj):
            fr.mirror(*self.mirror_plane(obj))
            obj = self.mirror_source(obj)
        if self.is_array_member(obj):
            fr.into(obj.Placement)
            obj = obj.LinkedObject
        else:
            parent_pl = self._parent_placement(obj)
            if not parent_pl.isIdentity(1e-9):
                fr.into(parent_pl)
            if self.is_instance(obj):
                fr.into(obj.Placement)
                obj = obj.LinkedObject
            else:
                fr.into(obj.Placement)
        if not self.is_board_container(obj):
            raise OpError(f"'{obj.Label}' is not a Napkin board")
        return obj, fr

    def group(self, name, label):
        g = self.doc.getObject(name)
        if g is None:
            g = self.doc.addObject("App::DocumentObjectGroup", name)
            g.Label = label
        return g

    def resolve_face(self, ref):
        """Find a planar face by geometry: matching outward normal and containing the point."""
        obj = self.body(ref["body"])
        n_want = unit(vec(ref["normal"]))
        p = vec(ref["point"])
        hits = []
        for f in self.world_shape(obj).Faces:
            srf = f.Surface
            if srf.__class__.__name__ != "Plane":
                continue
            if abs((p - srf.Position).dot(srf.Axis)) > TOL:     # cheap: the point isn't on this face's plane
                continue
            u0, u1, v0, v1 = f.ParameterRange
            n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
            if n.dot(n_want) < NORMAL_TOL:
                continue
            if f.distToShape(Part.Vertex(p))[0] < TOL:
                hits.append(f)
        if not hits:
            raise OpError(f"no face of '{ref['body']}' faces {list(ref['normal'])} through {list(ref['point'])}", about=[ref["body"]])
        if len(hits) > 1:
            raise OpError(f"{len(hits)} faces of '{ref['body']}' match; reference is ambiguous", about=[ref["body"]])
        return obj, hits[0], n_want

    def plane_from(self, spec):
        if "on" in spec:
            self.resolve_face(spec["on"])
            n = unit(vec(spec["on"]["normal"]))
            origin = vec(spec["on"]["point"])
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

    @staticmethod
    def _add_face_wires_to_sketch(sk, local_face):
        """Project a planar face's wires (in body-local coords) into `sk`'s XY plane and add as sketch geometry."""
        inv = sk.Placement.inverse()
        plane_face = local_face.copy()
        where, plane_face.Placement = plane_face.Placement, App.Placement()
        plane_face.transformShape(inv.multiply(where).toMatrix(), True)
        for wire in plane_face.Wires:
            # A drawn arc can end a hair short of the board's edge (the window's single precision): the face joins
            # them within tolerance, the sketch wouldn't close. Straight sides snap onto the arcs' ends.
            ends = [V(p.x, p.y, 0.0) for e in wire.Edges if isinstance(e.Curve, Part.Circle) and not e.isClosed()
                    for p in (e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter))]

            def snapped(p):
                near = min(ends, key=lambda q: (q - p).Length, default=None)
                return near if near is not None and (near - p).Length <= TOL else p
            for edge in wire.Edges:
                curve = edge.Curve
                if isinstance(curve, Part.Line):
                    p0, p1 = edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)
                    p0, p1 = snapped(V(p0.x, p0.y, 0.0)), snapped(V(p1.x, p1.y, 0.0))
                    if (p1 - p0).Length > 1e-7:
                        sk.addGeometry(Part.LineSegment(p0, p1), False)
                elif isinstance(curve, Part.Circle):
                    c = V(curve.Center.x, curve.Center.y, 0.0)
                    r = curve.Radius
                    if edge.isClosed():
                        sk.addGeometry(Part.Circle(c, V(0, 0, 1), r), False)
                    else:
                        u0, u1 = edge.FirstParameter, edge.LastParameter
                        p0 = edge.valueAt(u0)
                        pm = edge.valueAt(0.5 * (u0 + u1))
                        p1 = edge.valueAt(u1)
                        p0, pm, p1 = V(p0.x, p0.y, 0.0), V(pm.x, pm.y, 0.0), V(p1.x, p1.y, 0.0)
                        # Build a +Z-oriented arc passing through (p0, pm, p1).
                        a0 = math.atan2(p0.y - c.y, p0.x - c.x)
                        am = math.atan2(pm.y - c.y, pm.x - c.x)
                        a1 = math.atan2(p1.y - c.y, p1.x - c.x)
                        ccw = ((am - a0) % (2 * math.pi)) < ((a1 - a0) % (2 * math.pi))
                        start_a, end_a = (a0, a1) if ccw else (a1, a0)
                        if end_a <= start_a:
                            end_a += 2 * math.pi
                        sk.addGeometry(Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), r), start_a, end_a), False)
                else:
                    pts = edge.discretize(Deflection=0.1)
                    for a, b in zip(pts, pts[1:]):
                        pa, pb = V(a.x, a.y, 0.0), V(b.x, b.y, 0.0)
                        if (pb - pa).Length > 1e-7:
                            sk.addGeometry(Part.LineSegment(pa, pb), False)

    def pd_profile_sketch(self, body, local_face, label, *, pose=None):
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
        self._add_face_wires_to_sketch(sk, local_face)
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

    def pd_pad(self, body, profile, length, label, *, reversed_dir=False, oid="", after_pattern=False):
        lp = body.Tip if (not after_pattern and self.is_linear_row(getattr(body, "Tip", None))) else None
        if lp is not None:
            body.Tip = lp.BaseFeature
        pad = body.newObject("PartDesign::Pad", "Pad")
        set_label(pad, label)
        pad.Profile = profile
        pad.Length = abs(length)
        pad.Reversed = bool(reversed_dir)
        pad.Refine = True
        profile.Visibility = False
        if oid:
            add_props(pad, SSOp=oid, SSOps=oid)
        if lp is not None:
            if lp.BaseFeature is not None:
                lp.BaseFeature.Visibility = False
            lp.BaseFeature = pad
            pad.Visibility = False
            body.Tip = lp
            lp.Visibility = True
        else:
            self.set_tip(body, pad)
        return pad

    def pd_pocket(self, body, profile, length, label, *, through=False, reversed_dir=False, oid="", tied_to="", after_pattern=False):
        lp = body.Tip if (not after_pattern and self.is_linear_row(getattr(body, "Tip", None))) else None
        if lp is not None:
            body.Tip = lp.BaseFeature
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
        pock.Reversed = bool(reversed_dir)
        pock.Refine = True
        profile.Visibility = False
        add_props(pock, SSOp=oid, SSOps=oid, SSTiedTo=tied_to, **({"SSThrough": True} if through else {}))
        if lp is not None:
            if lp.BaseFeature is not None:
                lp.BaseFeature.Visibility = False
            lp.BaseFeature = pock
            pock.Visibility = False
            body.Tip = lp
            lp.Visibility = True
        else:
            self.set_tip(body, pock)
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
        gp = pl.Placement
        grp = pl.getParentGeoFeatureGroup()
        while grp is not None:
            gp = grp.Placement.multiply(gp)
            grp = grp.getParentGeoFeatureGroup()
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

    @staticmethod
    def is_array(obj):
        return getattr(getattr(obj, "Proxy", None), "__class__", type(None)).__name__ == "Array"

    @staticmethod
    def is_cut_run(obj):
        return obj is not None and obj.TypeId == "Part::Cut" and getattr(obj.Tool, "SSRole", None) == "cutters"

    @staticmethod
    def is_merge_run(obj):
        return obj is not None and obj.TypeId == "Part::MultiFuse" and getattr(obj, "SSRole", None) == "merge-run"

    def tools_of(self, b):
        """The pieces a boolean cuts away (or adds): each is an extrusion, or a Draft array made from one."""
        if self.is_cut_run(b):
            return list(b.Tool.Links)
        if self.is_merge_run(b):
            return list(b.Shapes[1:])
        return [b.Tool] if getattr(b, "Tool", None) is not None else []      # one boolean per op (older files)

    def replace_tool(self, b, old, new):
        if self.is_cut_run(b):
            b.Tool.Links = [new if t == old else t for t in b.Tool.Links]
        elif self.is_merge_run(b):
            b.Shapes = [new if t == old else t for t in b.Shapes]
        else:
            b.Tool = new

    def boolean(self, container, tool_feat, distance, oid):
        """Back-to-back cuts on a board share one Part::Cut whose tool is a compound of all the cutters, and
        back-to-back merges one Part::MultiFuse (Q20). FreeCAD's booleans slow down along a chain (Q18): one
        boolean per run keeps every edit about as fast as the first. Each op is still one undo step."""
        tip = container.Tip
        if distance < 0 and self.is_cut_run(tip):
            tip.Tool.Links = tip.Tool.Links + [tool_feat]
            return tip
        if distance > 0 and self.is_merge_run(tip):
            tip.Shapes = tip.Shapes + [tool_feat]
            return tip
        if distance < 0:
            cutters = self.doc.addObject("Part::Compound", "Cutters")
            cutters.Label = f"{oid} cutters"
            add_props(cutters, SSRole="cutters")
            cutters.Links = [tool_feat]
            b = self.doc.addObject("Part::Cut", "Cut")
            b.Base = tip
            b.Tool = cutters
            b.Label = f"{oid} cuts"
            self.put_in(container, cutters)
        else:
            b = self.doc.addObject("Part::MultiFuse", "Fuse")
            b.Shapes = [tip, tool_feat]
            b.Label = f"{oid} merges"
            add_props(b, SSRole="merge-run")
        b.Refine = True
        add_props(b, SSOp=oid)
        self.set_tip(container, b)
        return b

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
        if op.get("mode") not in ("value", "expression"):
            raise OpError(f"unknown property_edit mode {op.get('mode')!r}")
        from object_properties import apply
        return apply(self, op)

    def apply(self, op):
        if op["type"] not in self.HANDLERS:
            raise OpError(f"unknown op type '{op['type']}'")
        import op_contracts
        import plane_fit
        from guide import JOURNAL_ONLY_OPS
        native = op["type"] not in JOURNAL_ONLY_OPS
        fit_inputs = plane_fit.refit_inputs(self) if native else None
        audit_path = os.environ.get("SERVE_FIELD_AUDIT")
        if audit_path:
            from field_audit import AuditedDict, append_record
            sent = list(op.keys())
            audited = AuditedDict(op)
            failed = True
            try:
                problem = op_contracts.validate(op)
                if problem:
                    raise OpError(problem, about=[op["id"]] if "id" in op else ())
                changed = getattr(self, "op_" + op["type"])(audited)
                failed = False
            finally:
                append_record(audit_path, op["type"], sent, audited.read_keys(), failed=failed)
        else:
            problem = op_contracts.validate(op)
            if problem:
                raise OpError(problem, about=[op["id"]] if "id" in op else ())
            changed = getattr(self, "op_" + op["type"])(op)
        if not native:
            return changed
        self.sync_draft_visibility()
        self.doc.recompute()  # Resolve native features and expressions before reading fit frames.
        fitted = plane_fit.refit_changed(self, fit_inputs)
        if fitted:
            self.doc.recompute()  # One recompute for the entire affected fit batch.
        cut_stops = self._refresh_pd_cut_stops()
        if cut_stops:
            self.doc.recompute()
        if fitted or cut_stops:
            changed = list(dict.fromkeys(list(changed or []) + fitted + cut_stops))
        bad = [o.Label for o in self.doc.Objects if "Invalid" in o.State or "Error" in o.State]
        if bad:
            raise OpError(f"FreeCAD couldn't recompute: {', '.join(bad[:3])}")
        return changed


# The op types: one per op_<type> method, in Model or a mixin (an op's handler is its op_ method; helpers aren't
# named op_).
Model.HANDLERS = frozenset(n[3:] for n in dir(Model) if n.startswith("op_"))
