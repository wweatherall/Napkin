"""Fillet and chamfer (T108, I94, H310, H356): round a board's edges with FreeCAD's own PartDesign::Fillet, exact and editable.

The op lists edges by geometry (`{body, a, b}`: two points on the edge in model mm, A03); faces and boards are
expanded to their edges by the tool before the op is made. Each edge is found again from its points every time the
op is applied (a rebuild, an undo, a reopen), in the board's current solid, so it never stores FreeCAD's edge
numbers. One PartDesign::Fillet per Body the edges belong to, all in the op's one undo transaction (A22). A linked
copy's edges round its definition (every copy follows), a mirror's its source, as Push/Pull does (`edit_frame`).
An edge FreeCAD can't round at that radius rejects the op, naming the edges and why (G10); the tool leaves out
the edges it can see won't fit before it sends the op (I94).

A `chamfer` op (H356, I98) takes the same edges and makes one PartDesign::Chamfer per Body (two when its edges need
opposite FlipDirection, see `chamfer_groups`): `kind` "equal" is one distance `size`; "distances" adds `size2`, the
distance on the other face; "angle" reads `size2` as degrees from the reference face. It is its own op rather than a `kind` of
`fillet` because its fields differ (one radius against up to three numbers and a flip). The reference face (where
`size` is measured) of an edge is the one whose outward normal has the larger (z, y, x), or the other with `flip`:
the window and the worker both work that out from the geometry, never from FreeCAD's face order, which differs by
edge (probe: probes/H356-chamfer); the worker sets each PartDesign::Chamfer's FlipDirection to match.
Kind "point" uses the full width of the narrower adjacent face, with an editable triangular Pocket when
FreeCAD's Chamfer cannot consume that face exactly (H522). Stopped cuts (H717) use a planar corner profile
 and a native Pocket along a bounded interval of one straight edge. The stop face references are kept in the
 other board's frame, so moving that board updates the Pocket in the same undo transaction."""
from collections import namedtuple
from contextlib import contextmanager
from copy import copy
import json
import math
from time import monotonic

import FreeCAD as App
import Sketcher

from common import OpError, Part, TOL, add_props, board_label, is_flat, is_line, plane_of, vec
from outside import EDIT, is_outside_edit
from edge_shapes import _mm, draw_section, shape_of_feature, shape_of_op, straight
from feature_stack import (BAKED, DRESSUP_TYPES, HOLE, KEPT_LAST, begin_source_edit,
                           finish_source_edit, insertion, board_shape_chain, shape_chain, walk)
from later_steps import find_face, made
from naming import bake_stacks, rolled_back, step_name

CONTRACTS = [{
    "type": "bake",
    "fields": {
        "body": {"kind": "nonempty string", "description": "The board, as Properties shows it."},
        "of": {"kind": "nonempty string", "description": "The op that made the fillet, chamfer, edge profile or hole step."},
    },
    "refers_to": ["body"],
    "creates": ["id"],
    "tool": "viewport/property_panel.gd",
}, {
    "type": "change_edges",
    "fields": {
        "body": {"required": True, "kind": "nonempty string", "description": "The board in Properties."},
        "object": {"required": True, "kind": "nonempty string", "description": "The step's FreeCAD name."},
        "of": {"required": False, "kind": "[string]", "description": "The ops that made the step."},
        "targets": {"required": True, "kind": "[EdgeRef]",
                    "description": "All its edges on the board immediately before the step, in world mm."},
    },
    "refers_to": ["body"],
    "creates": ["id"],
    "tool": "viewport/property_panel.gd",
}, {
    "type": "fillet",
    "fields": {
        "targets": {"required": True, "kind": "[EdgeRef]",
                    "description": "Edges to round, each {body, a, b}: two points on it in model mm."},
        "radius": {"required": True, "kind": "number", "unit": "length", "min": 0.001},
        "outside": {"required": False, "kind": "bool", "default": False,
                    "description": "Only on the copy picked, from outside its row or component (I103)."},
        "stop_start": {"required": False, "kind": "Point",
                       "description": "Optional start stop point on the edge in model mm (stops the fillet here)."},
        "stop_end": {"required": False, "kind": "Point",
                     "description": "Optional end stop point on the edge in model mm (stops the fillet here)."},
        "stop_start_face": {"required": False, "kind": "FaceRef",
                            "description": "Optional face the start stop meets (re-resolved on rebuild)."},
        "stop_end_face": {"required": False, "kind": "FaceRef",
                          "description": "Optional face the end stop meets (re-resolved on rebuild)."},
    },
    "refers_to": ["stop_start_face.body", "stop_end_face.body"],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}, {
    "type": "chamfer",
    "fields": {
        "targets": {"required": True, "kind": "[EdgeRef]",
                    "description": "Edges to chamfer, each {body, a, b}: two points on it in model mm."},
        "size": {"required": False, "kind": "number", "unit": "length", "min": 0.001,
                 "description": "Distance on the reference face, required except for kind point."},
        "kind": {"required": False, "kind": "string", "choices": ["equal", "distances", "angle", "point"], "default": "equal"},
        "size2": {"required": False, "kind": "number", "unit": "length", "unit_when": {"kind": {"angle": "angle"}}, "min": 0.001,
                  "description": "kind distances: the distance on the other face; kind angle: degrees from the reference face (under 90)."},
        "flip": {"required": False, "kind": "bool", "default": False,
                 "description": "Measure size on the other face."},
        "outside": {"required": False, "kind": "bool", "default": False,
                    "description": "Only on the copy picked, from outside its row or component (I103)."},
        "stop_start": {"required": False, "kind": "Point",
                       "description": "Optional start stop point on the edge in model mm (stops the chamfer here)."},
        "stop_end": {"required": False, "kind": "Point",
                     "description": "Optional end stop point on the edge in model mm (stops the chamfer here)."},
        "stop_start_face": {"required": False, "kind": "FaceRef",
                            "description": "Optional face the start stop meets (re-resolved on rebuild)."},
        "stop_end_face": {"required": False, "kind": "FaceRef",
                          "description": "Optional face the end stop meets (re-resolved on rebuild)."},
    },
    "refers_to": ["stop_start_face.body", "stop_end_face.body"],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}]

EDGE_REFUSAL_SECONDS = 15.0  # Wall time for all trials after the original cut failed.
EDGE_TOL = 0.01         # mm: an edge reference's points come from the window's float mesh


class _SearchExpired(Exception):
    """Stop between kernel calls. A trial already in progress has to finish."""


def baked(feat):
    """Whether a dress-up or hole was baked in (T415): it is one of the board's ordinary steps, not kept last."""
    return getattr(feat, "Label2", "") == BAKED


def feature_ops(feat):
    """The op IDs a feature records (`SSOps`, else `SSOp`)."""
    return [i for i in (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "")).split(",") if i]


_MitreProfile = namedtuple("_MitreProfile", "sketch rotation direction depth")


def _has_edges(shape):
    """False for a ball: its seam, where the round surface meets itself, and its two poles aren't edges of the wood."""
    return any(not e.Degenerated and not e.isSeam(f) for f in shape.Faces for e in f.Edges)


class FilletActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    @staticmethod
    def _edge_matches(e, a, b, allow_middle=False):
        va, vb, mid = Part.Vertex(a), Part.Vertex(b), Part.Vertex((a + b) * 0.5)
        if e.distToShape(va)[0] <= EDGE_TOL and e.distToShape(vb)[0] <= EDGE_TOL \
                and (not is_line(e) or e.distToShape(mid)[0] <= EDGE_TOL):
            return True
        if allow_middle and e.distToShape(mid)[0] <= EDGE_TOL:
            if not is_line(e):
                return True
            ev = e.Vertexes[-1].Point - e.Vertexes[0].Point
            if ev.Length >= TOL:
                along = b - a
                if along.Length >= TOL and abs(ev.normalize().dot(along.normalize())) > 0.999:
                    return True
        return False

    def fillet_edges(self, shape, refs, fr, allow_middle=False, *, pairs=None):
        """Edge names ("EdgeN") in `shape` (a board's solid in its own frame) for the edge references, in
        order, each once. A reference whose points both lie on one edge picks it (a curved edge arrives as
        many short pieces: they all pick the same edge). With `allow_middle`, a straight edge whose ends
        were trimmed by an adjacent fillet or chamfer still matches by its midpoint and direction."""
        names = []
        for ref in refs:
            a, b = fr.pt(vec(ref["a"])), fr.pt(vec(ref["b"]))
            if (a - b).Length < TOL:
                raise OpError("an edge to round has no length", about=[ref["body"]])
            best = None
            for i, e in enumerate(shape.Edges):
                if self._edge_matches(e, a, b, allow_middle=False):
                    best = i
                    break
            if best is None and allow_middle:
                for i, e in enumerate(shape.Edges):
                    if self._edge_matches(e, a, b, allow_middle=True):
                        best = i
                        break
            if best is None:
                label = board_label(ref["body"])
                if not _has_edges(shape):
                    raise OpError(f"{label} has no edges to round or chamfer", about=[ref["body"]])
                raise OpError(f"an edge to round isn't on {label} any more", about=[ref["body"]])
            name = f"Edge{best + 1}"
            if pairs is not None:
                pairs.append((name, ref))
            if name not in names:
                names.append(name)
        return names

    def _find_existing_dressups(self, c, refs, fr):
        """Match edge references against existing PartDesign::Fillet / PartDesign::Chamfer features in Body `c`.
        Returns (hits, fresh) where `hits` maps feat -> [(edge_name, ref), ...] and `fresh` holds unmatched refs."""
        dressups = self.same_side(c, [o for o in getattr(c, "Group", [])
                                      if o.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer")])
        hits = {}
        fresh = []
        for ref in refs:
            a, b = fr.pt(vec(ref["a"])), fr.pt(vec(ref["b"]))
            if (a - b).Length < TOL:
                raise OpError("an edge to round has no length", about=[ref["body"]])
            found = None
            for feat in dressups:
                base = getattr(feat, "Base", None)
                if not base or not base[0] or base[0].Shape.isNull():
                    continue
                bshape = base[0].Shape
                for en in base[1]:
                    try:
                        edge = bshape.getElement(en)
                    except Exception:
                        continue
                    if self._edge_matches(edge, a, b, allow_middle=True):
                        found = (feat, en)
                        break
                if found is not None:
                    break
            if found is not None:
                feat, en = found
                hits.setdefault(feat, []).append((en, ref))
            else:
                fresh.append(ref)
        return hits, fresh

    @classmethod
    def _capture_dressup_edges(cls, feat):
        """Record a dressup feature's edges as local-space (a, b) endpoints so they can be re-resolved by geometry."""
        base = getattr(feat, "Base", None)
        if not base or not base[0] or base[0].Shape.isNull():
            return []
        bshape = base[0].Shape
        pts = []
        for en in base[1]:
            try:
                pts.append(cls._edge_points(bshape.getElement(en)))
            except Exception:
                continue
        return pts

    @staticmethod
    def _edge_points(e):
        """Two points that find edge `e` again: its ends, or a start and a middle where it closes on itself."""
        if len(e.Vertexes) >= 2:
            return e.Vertexes[0].Point, e.Vertexes[-1].Point
        return e.valueAt(e.FirstParameter), e.valueAt((e.FirstParameter + e.LastParameter) * 0.5)

    def _resolve_local_edges(self, shape, pts):
        """Re-find local-space (a, b) edge endpoints on `shape` (exact first, then midpoint+collinearity)."""
        names = []
        for a, b in pts:
            best = None
            for i, e in enumerate(shape.Edges):
                if self._edge_matches(e, a, b, allow_middle=False):
                    best = i
                    break
            if best is None:
                for i, e in enumerate(shape.Edges):
                    if self._edge_matches(e, a, b, allow_middle=True):
                        best = i
                        break
            if best is None:
                return None
            name = f"Edge{best + 1}"
            if name not in names:
                names.append(name)
        return names

    def _release_existing_edges(self, c, hits, label, bid):
        """Remove picked edges from existing Fillet/Chamfer features in Body `c` (shrinking or removing empty ones)
        and re-resolve any downstream dressup features by geometry so their edge references survive."""
        group = list(getattr(c, "Group", []))
        earliest = min(group.index(f) for f in hits if f in group)
        downstream = [o for o in group[earliest + 1:] if o.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer")]
        saved_pts = {o.Name: self._capture_dressup_edges(o) for o in downstream}

        # Shrink or remove affected features from tip backwards.
        for feat in reversed(group):
            if feat not in hits:
                continue
            base_obj, old_edges = feat.Base[0], list(feat.Base[1])
            drop_set = {en for en, _ in hits[feat]}
            kept = [en for en in old_edges if en not in drop_set]
            if kept:
                feat.Base = (base_obj, kept)
            else:
                for nxt in group:
                    if nxt is feat:
                        continue
                    if nxt.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer") and getattr(nxt, "Base", None) and nxt.Base[0] is feat:
                        nxt.Base = (base_obj, list(nxt.Base[1]))
                    elif getattr(nxt, "BaseFeature", None) is feat:
                        nxt.BaseFeature = base_obj
                if c.Tip is feat:
                    self.set_tip(c, base_obj)
                self.doc.removeObject(feat.Name)
        self.doc.recompute()

        # Re-resolve downstream dressup features whose Base[0] shape changed.
        for o in list(getattr(c, "Group", [])):
            if o.Name not in saved_pts or not saved_pts[o.Name]:
                continue
            base_obj = o.Base[0] if getattr(o, "Base", None) else None
            if base_obj is None or base_obj.Shape.isNull():
                continue
            if o.Name in {f.Name for f in hits}:
                continue
            re_names = self._resolve_local_edges(base_obj.Shape, saved_pts[o.Name])
            if re_names and list(o.Base[1]) != re_names:
                o.Base = (base_obj, re_names)
                self.doc.recompute()

        if c.Tip is None or not c.Tip.isValid() or c.Tip.Shape.isNull() or not c.Tip.Shape.Solids:
            raise OpError(f"FreeCAD couldn't update {label}'s existing edges", about=[bid])

    # ---------------- dress-up ordering (H394, T322) ----------------

    @staticmethod
    def _capture_edge_specs(shape, edge_names):
        """Capture local-space geometric descriptors of `edge_names` on `shape` so they can be re-found after a push."""
        specs = []
        for en in edge_names:
            try:
                e = shape.getElement(en)
            except Exception:
                continue
            if len(e.Vertexes) >= 2:
                a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
            else:
                a = e.valueAt(e.FirstParameter)
                b = e.valueAt((e.FirstParameter + e.LastParameter) * 0.5)
            mid = e.valueAt((e.FirstParameter + e.LastParameter) * 0.5)
            lin = is_line(e)
            d_vec = (b - a).normalize() if lin and (b - a).Length >= TOL else None
            specs.append({"a": a, "b": b, "mid": mid, "line": lin, "dir": d_vec})
        return specs

    def capture_dressup_stack(self, dressups):
        """Snapshot a list of trailing dress-up features before a push modifies their base solid."""
        captured = []
        held = self.hold_dressup_holes(dressups)
        for feat in dressups:
            if feat.TypeId == HOLE:
                sk = feat.Profile[0] if feat.Profile else None
                captured.append({"feat": feat, "kind": "hole", "label": step_name(feat), "specs": [], "sk": sk,
                                 "sk_base": vec(sk.Placement.Base) if sk is not None else None,
                                 "sk_n": sk.Placement.Rotation.multVec(App.Vector(0, 0, 1)) if sk is not None else None})
            elif feat.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer"):
                base = getattr(feat, "Base", None)
                bshape = base[0].Shape if base and base[0] and not base[0].Shape.isNull() else None
                specs = self._capture_edge_specs(bshape, list(base[1])) if bshape is not None else []
                captured.append({"feat": feat, "kind": "dressup", "label": step_name(feat), "specs": specs})
            else:
                spine = getattr(feat, "Spine", None)
                sshape = spine[0].Shape if spine and spine[0] and not spine[0].Shape.isNull() else None
                specs = self._capture_edge_specs(sshape, list(spine[1])) if sshape is not None else []
                prof = getattr(feat, "Profile", None)
                sk = prof[0] if isinstance(prof, (tuple, list)) and prof else prof
                sk_base = vec(sk.Placement.Base) if sk is not None and hasattr(sk, "Placement") else None
                captured.append({
                    "feat": feat, "kind": "pipe", "label": step_name(feat),
                    "specs": specs, "sk": sk, "sk_base": sk_base,
                })
        if held:
            captured.append({"kind": "held", "held": held})
        return captured

    def hold_dressup_holes(self, stack):
        """Blind holes drilled into a stacked dress-up's own face (a rounded edge's side, a chamfer), by where they sit
        on it (H632's `hold_blind_holes`), so they follow it when the stack is put back on a changed board (T415)."""
        if not any(f.TypeId == HOLE for f in stack):
            return []
        held = []
        for feat in stack:
            if feat.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer") and feat.isValid() and not feat.Shape.isNull():
                c = feat.getParentGeoFeatureGroup()
                recs = self.hold_blind_holes(c, feat) if c is not None else []
                if recs:
                    held.append((feat, recs))
        return held

    @classmethod
    def _find_edges_on(cls, shape, a, b, mid, is_lin, d_vec):
        """Find matching edge name(s) on `shape`: exact first, then collinear overlapping segment(s) for lines."""
        for i, e in enumerate(shape.Edges):
            if cls._edge_matches(e, a, b, allow_middle=False):
                return [f"Edge{i + 1}"]
        if is_lin and d_vec is not None:
            length = (b - a).dot(d_vec)
            t0, t1 = (0.0, length) if length >= 0.0 else (length, 0.0)
            hits = []
            for i, e in enumerate(shape.Edges):
                if not is_line(e) or len(e.Vertexes) < 2:
                    continue
                p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
                ev = p1 - p0
                if ev.Length < TOL or abs(ev.normalize().dot(d_vec)) <= 0.999:
                    continue
                rel0 = p0 - a
                if (rel0 - d_vec * rel0.dot(d_vec)).Length > EDGE_TOL:
                    continue
                u0, u1 = rel0.dot(d_vec), (p1 - a).dot(d_vec)
                if u0 > u1:
                    u0, u1 = u1, u0
                if min(t1, u1) - max(t0, u0) > TOL:
                    hits.append(f"Edge{i + 1}")
            if hits:
                return hits
            return []
        for i, e in enumerate(shape.Edges):
            if cls._edge_matches(e, a, b, allow_middle=True):
                return [f"Edge{i + 1}"]
        return []

    @classmethod
    def _match_edge_spec(cls, shape, spec, face_shift=None):
        """Re-resolve a captured edge spec on `shape`, trying the pushed-face shift first when the edge lay on it."""
        a, b, mid = spec["a"], spec["b"], spec["mid"]
        if face_shift is not None:
            face_pt, face_n, delta = face_shift
            if (abs((a - face_pt).dot(face_n)) <= EDGE_TOL
                    and abs((b - face_pt).dot(face_n)) <= EDGE_TOL
                    and abs((mid - face_pt).dot(face_n)) <= EDGE_TOL):
                shifted = cls._find_edges_on(shape, a + delta, b + delta, mid + delta, spec["line"], spec["dir"])
                if shifted:
                    return shifted, True
        return cls._find_edges_on(shape, a, b, mid, spec["line"], spec["dir"]), False

    @staticmethod
    def _edge_brief(spec):
        a, b = spec["a"], spec["b"]
        return f"({_mm(a.x)}, {_mm(a.y)}, {_mm(a.z)})-({_mm(b.x)}, {_mm(b.y)}, {_mm(b.z)})"

    def replay_dressup_stack(self, c, bid, captured, *, face_shift=None, strict=""):
        """Re-apply captured trailing dress-ups and holes on top of `c.Tip`, dropping any edge removed by the push with
        a status note, and rejecting with FreeCAD's reason if a surviving dress-up no longer fits (H394, G10). A hole
        goes back on its new base; a blind hole's sketch on the pushed face moves with it, and one on a dress-up's own
        face follows that face (T415). With `strict` (a refusal's text), losing an edge refuses instead."""
        label = board_label(bid)
        prev_tip = c.Tip
        held = []
        for rec in captured:
            if rec["kind"] == "held":
                held = rec["held"]
                continue
            feat = rec["feat"]
            if rec["kind"] == "hole":
                sk = rec["sk"]
                recomp = [feat]
                if face_shift is not None and sk is not None and rec["sk_base"] is not None:
                    face_pt, face_n, delta = face_shift
                    if abs((rec["sk_base"] - face_pt).dot(face_n)) <= EDGE_TOL and rec["sk_n"].dot(face_n) > 0.999:
                        pl = sk.Placement
                        pl.Base = rec["sk_base"] + delta
                        sk.Placement = pl
                        recomp = [sk, feat]
                feat.BaseFeature = prev_tip
                self.set_tip(c, feat)
                self.doc.recompute(recomp)
                if not feat.isValid() or feat.Shape.isNull() or not feat.Shape.Solids:
                    fc_status = getattr(feat, "getStatusString", lambda: "")()
                    detail = f" ({fc_status})" if fc_status and fc_status != "Valid" else ""
                    raise OpError(f"FreeCAD couldn't keep {rec['label']} on {label}{detail}", about=[bid])
                prev_tip = feat
                continue
            kept_names = []
            dropped_specs = []
            any_shifted = False
            bshape = prev_tip.Shape
            for spec in rec["specs"]:
                matched, shifted = self._match_edge_spec(bshape, spec, face_shift=face_shift)
                if matched:
                    for en in matched:
                        if en not in kept_names:
                            kept_names.append(en)
                    if shifted:
                        any_shifted = True
                else:
                    dropped_specs.append(spec)
            if strict and (dropped_specs or not kept_names):
                raise OpError(strict, about=[bid])
            if not kept_names:
                what = "edges were" if len(rec["specs"]) > 1 else "edge was"
                self.add_status_note(f"dropped {rec['label']} on {label}: its {what} removed")
                sk = rec.get("sk")
                self.doc.removeObject(feat.Name)
                if sk is not None and self.doc.getObject(sk.Name) is not None:
                    self.doc.removeObject(sk.Name)
                continue
            if dropped_specs:
                edges_txt = ", ".join(self._edge_brief(s) for s in dropped_specs[:2])
                more = f" (+{len(dropped_specs) - 2} more)" if len(dropped_specs) > 2 else ""
                plural = "edges" if len(dropped_specs) > 1 else "edge"
                self.add_status_note(f"dropped removed {plural} {edges_txt}{more} from {rec['label']} on {label}")
            if rec["kind"] == "dressup":
                feat.Base = (prev_tip, kept_names)
                self.set_tip(c, feat)
                self.doc.recompute([feat])
                if not feat.isValid() or feat.Shape.isNull() or not feat.Shape.Solids:
                    fc_status = getattr(feat, "getStatusString", lambda: "")()
                    reason = shape_of_feature(feat).refusal(self, bshape, kept_names, label)
                    if fc_status and fc_status != "Valid" and fc_status.lower() not in reason.lower():
                        reason = f"{reason} ({fc_status})"
                    raise OpError(reason, about=[bid])
                prev_tip = feat
            else:
                sk = rec.get("sk")
                recomp = [feat]
                if any_shifted and face_shift is not None and sk is not None and rec.get("sk_base") is not None:
                    face_pt, face_n, delta = face_shift
                    if abs((rec["sk_base"] - face_pt).dot(face_n)) <= EDGE_TOL:
                        pl = sk.Placement
                        pl.Base = rec["sk_base"] + delta
                        sk.Placement = pl
                        recomp = [sk, feat]
                if hasattr(feat, "BaseFeature"):
                    feat.BaseFeature = prev_tip
                feat.Spine = (prev_tip, kept_names)
                self.set_tip(c, feat)
                self.doc.recompute(recomp)
                sh = feat.Shape
                if not feat.isValid() or sh.isNull() or not sh.isValid() or len(sh.Solids) != 1:
                    fc_status = getattr(feat, "getStatusString", lambda: "")()
                    detail = f": {fc_status}" if fc_status and fc_status != "Valid" else ""
                    raise OpError(f"FreeCAD couldn't keep {rec['label']} on {label}{detail}", about=[bid])
                prev_tip = feat
        self.set_tip(c, prev_tip)
        for feat, recs in held:
            if self.doc.getObject(feat.Name) is not None:
                self.move_blind_holes(recs, feat, label, bid)
        return prev_tip

    @contextmanager
    def under_row_pattern(self, c):
        """Work on the one board a native row repeats: the Body steps under its LinearPattern or PolarPattern (if it has
        one), and what was built becomes the pattern's base, so every copy gets it. A refusal needs no clean-up: the
        op's transaction is taken back."""
        site = begin_source_edit(c)
        yield
        finish_source_edit(self, c, site)

    @contextmanager
    def under_holes(self, c, bid):
        """Build under the trailing screw holes (T415: holes last), which go back on top. Yields the captured holes
        (or None), for `hole_edge_refusal`."""
        holes = self.holes_off(c)
        yield holes
        self.holes_on(c, bid, holes)

    def holes_off(self, c):
        """Step Body `c` back under its trailing screw holes (T415: holes last), so a dress-up goes in under them.
        Returns the captured holes for `holes_on`, or None when the Tip isn't a hole."""
        pre, holes = insertion(c, "dress-up")
        if not holes or pre is None:
            return None
        captured = self.capture_dressup_stack(holes)
        c.Tip = pre
        self.doc.recompute()
        return captured

    def holes_on(self, c, bid, captured):
        """Put the holes `holes_off` took off back on top of the new Tip."""
        if captured:
            self.replay_dressup_stack(c, bid, captured)

    def hole_edge_refusal(self, c, captured, refs, fr, allow_middle=False):
        """The refusal when an edge to round or chamfer is only there once the holes are drilled: a hole's rim."""
        top = captured[-1]["feat"] if captured else None
        if top is not None:
            try:
                self.fillet_edges(top.Shape, refs, fr, allow_middle=allow_middle)
            except OpError:
                return None
            return OpError(f"That edge is a screw hole's rim on {board_label(refs[0]['body'])}: screw holes go last, "
                           f"so right-click the hole in Properties and Bake in first", about=[refs[0]["body"]])
        return None

    def op_bake(self, op):
        """Bake in (T415): a fillet, chamfer, edge profile or screw hole step becomes one of the board's ordinary
        steps. It moves to the bottom of the stack kept last (dress-ups, then holes) and is marked baked, so later
        pushes, dress-ups and holes go on top of it and it no longer moves to the end. Refused, leaving nothing, when
        it works on an edge a step above it makes (G10)."""
        bid, of = op["body"], op["of"]
        board = self.body(bid)
        label = board_label(bid)
        c, _ = self.edit_solid(board, label)
        found = [(row, pre, stack) for row, pre, stack in bake_stacks(c) if any(of in feature_ops(f) for f in stack)]
        if not found:
            done = [f for f in c.Group if f.TypeId in KEPT_LAST and of in feature_ops(f) and baked(f)]
            if done:
                raise OpError(f"{step_name(done[0])} is already baked in on {label}", about=[bid])
            raise OpError(f"Only a fillet, chamfer, edge profile or screw hole that {label} shows can be baked in",
                          about=[bid])
        row, pre, stack = found[0]
        feats = [f for f in stack if of in feature_ops(f)]
        if stack[:len(feats)] != feats:
            tip = c.Tip
            before = tip.Shape.Volume
            refusal = (f"{step_name(feats[0])} is on an edge or face a later step of {label} makes: "
                       f"bake that step in first")
            captured = self.capture_dressup_stack(feats + [f for f in stack if f not in feats])
            captured = [e for e in captured if e.get("kind") != "held"]    # nothing changes size: no hole to carry
            # steps past Tip (scrubbed back) built on the old top go on the new one, an array host's too (they hang
            # off its history end, not the pattern's chain); their edges are found again by geometry around the op (H415)
            after = [f for f in c.Group if f.isDerivedFrom("PartDesign::Feature") and f is not row and f not in stack
                     and (getattr(f, "BaseFeature", None) is stack[-1]
                          or ((self._edge_link(f) or (None, None))[1] is stack[-1]))]
            c.Tip = pre
            self.doc.recompute()
            try:
                new_base = self.replay_dressup_stack(c, bid, captured, strict=refusal)
            except OpError:
                raise OpError(refusal, about=[bid])
            if row is not None:
                row.BaseFeature = new_base
            for f in after:
                link = self._edge_link(f)
                if link is not None and link[1] is stack[-1]:
                    setattr(f, link[0], (new_base, list(getattr(f, link[0])[1])))
                if getattr(f, "BaseFeature", None) is stack[-1]:
                    f.BaseFeature = new_base
            if tip is not stack[-1]:
                self.set_tip(c, tip)
            self.group_in_chain_order(c)
            self.doc.recompute()
            if not c.Tip.isValid() or c.Tip.Shape.isNull() or abs(c.Tip.Shape.Volume - before) > 1e-6 * max(1.0, before):
                raise OpError(refusal, about=[bid])    # a hole on a face the step above it makes would be filled in
        for f in feats:
            f.Label2 = BAKED
        self.doc.recompute()
        changed = []
        self.add_edited(changed, bid, c, board)
        return changed

    @staticmethod
    def group_in_chain_order(c):
        """Put Body `c`'s solid steps in its Group in the order its chain runs, each in the slot one of them had:
        FreeCAD adds a new step after the Tip and links the next one in Group order onto it, so a Group out of step
        with the chain (Bake in reorders the chain alone) would link the wrong step."""
        chain = shape_chain(c)
        names = {f.Name for f in chain}
        group = list(c.Group)
        slots = [i for i, o in enumerate(group) if o.Name in names]
        if [group[i] for i in slots] == chain or len(slots) != len(chain):
            return
        for i, f in zip(slots, chain):
            group[i] = f
        c.Group = group

    # ---------------- steps past Tip (H415, T312) ----------------

    @staticmethod
    def _edge_link(feat):
        """The (property, object, edge names) a dress-up takes its edges from: Base for a Fillet or Chamfer, Spine
        for an edge profile's pipe; None when it has none."""
        prop = "Base" if feat.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer") else "Spine"
        link = getattr(feat, prop, None)
        if not link or link[0] is None:
            return None
        return prop, link[0], [n.lstrip("?") for n in link[1]]

    def hold_rolled_back_dressups(self):
        """Before an op: each stepped-back Body's dress-ups past Tip, their edges by geometry (H415). FreeCAD names a
        dress-up's edges by number, and a step inserted before it (a cut made while stepped back) renumbers them;
        `refind_rolled_back_dressups` finds them again. `before` is the chain up to each one, to tell an inserted or
        removed step from an edit that only moves edges (those keep FreeCAD's names, as before)."""
        held = []
        # Only a Body holding a dress-up can have one past Tip: FreeCAD finds those by type without a Python walk
        # of the document, so a model with none skips the shape chains (H468).
        bodies = {b.Name for t in DRESSUP_TYPES for f in self.doc.findObjects(Type=t)
                  if (b := f.getParentGeoFeatureGroup()) is not None}
        if not bodies:
            return held
        for body in (o for o in self.doc.findObjects(Type="PartDesign::Body") if o.Name in bodies):
            later = rolled_back(body)
            if not any(f.TypeId in DRESSUP_TYPES for f in later):
                continue
            chain = [f.Name for f in board_shape_chain(body)]
            for feat in later:
                link = self._edge_link(feat) if feat.TypeId in DRESSUP_TYPES else None
                if link is None or link[1].Shape.isNull():
                    continue
                specs = self._capture_edge_specs(link[1].Shape, link[2])
                if specs:
                    held.append(dict(body=body, feat=feat, label=step_name(feat), specs=specs,
                                     before=chain[:chain.index(feat.Name)]))
        return held

    def refind_rolled_back_dressups(self, held, face_shifts):
        """After an op: a held dress-up whose earlier steps changed takes its edges again by geometry, in chain order
        (each recomputed before the next reads its base). A pushed face's edges follow its shift in the body's frame.
        An edge the op removed is dropped with Push/Pull's note; one
        left with none keeps its old names, so it shows red and going forward is refused, as before (G10). Tip stays."""
        changed = False
        for rec in held:
            feat, body = rec["feat"], rec["body"]
            if self.doc.getObject(feat.Name) is None or self.doc.getObject(body.Name) is None:
                continue
            chain = [f.Name for f in board_shape_chain(body)]
            if feat.Name not in chain or chain[:chain.index(feat.Name)] == rec["before"]:
                continue
            link = self._edge_link(feat)
            if link is None or link[1].Shape.isNull():
                continue
            prop, base, old = link
            names, dropped = [], []
            for spec in rec["specs"]:
                found, _ = self._match_edge_spec(base.Shape, spec, face_shift=face_shifts.get(body.Name))
                names += [n for n in found if n not in names]
                if not found:
                    dropped.append(spec)
            if not names:
                continue
            board = board_label(getattr(body, "BodyId", "") or body.Label)
            if dropped:
                edges_txt = ", ".join(self._edge_brief(s) for s in dropped[:2])
                more = f" (+{len(dropped) - 2} more)" if len(dropped) > 2 else ""
                plural = "edges" if len(dropped) > 1 else "edge"
                self.add_status_note(f"dropped removed {plural} {edges_txt}{more} from {rec['label']} on {board}")
            if names != list(getattr(feat, prop)[1]):
                setattr(feat, prop, (base, names))
                self.doc.recompute()
                changed = True
        return changed

    @staticmethod
    def _square_faces(shape, edge):
        """Only at a square corner does the radius give the setback on both faces."""
        if not is_line(edge):
            return []
        faces = shape.ancestorsOfType(edge, Part.Face)
        if len(faces) != 2 or not all(is_flat(f) for f in faces):
            return []
        return faces if abs(faces[0].normalAt(0, 0).dot(faces[1].normalAt(0, 0))) < TOL else []

    def fillet_room(self, shape, edge):
        """The narrowest face beside a square edge, in mm."""
        widths = []
        p0, p1 = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
        along = p1 - p0
        if along.Length < TOL:
            return None
        along.normalize()
        for f in self._square_faces(shape, edge):
            across = f.normalAt(0, 0).cross(along)
            if across.Length < TOL:
                continue
            across.normalize()
            spans = [(v.Point - p0).dot(across) for v in f.Vertexes]
            widths.append(max(spans) - min(spans))
        return min(widths) if widths else None

    @staticmethod
    def _smaller_cut(size, fits):
        """A size that actually worked for the full set. OCC can fail at tiny sizes too."""
        high = math.ceil(size * 100)
        low = next((n for n in (high // 2, high // 4, high // 8, high // 16, 1)
                    if 0 < n < high and fits(n / 100)), 0)
        if not low:
            return 0.001 if size > 0.001 and fits(0.001) else None
        while high - low > 1:
            mid = (low + high) // 2
            if fits(mid / 100):
                low = mid
            else:
                high = mid
        return low / 100

    @staticmethod
    def _keep_together(names, fits):
        """A tested subset in pick order, never a claim to have found the only or the largest one.
        Try a block at once, splitting only the blocks that conflict with what we can keep."""
        kept = []

        def add(group):
            if (not kept and len(group) == 1) or fits(kept + group):
                kept.extend(group)
            elif len(group) > 1:
                half = len(group) // 2
                add(group[:half])
                add(group[half:])

        if names:
            add(names)
        return kept

    def edge_refusal(self, shape, names, label, cut, size, fits, other=None, details=None):
        """Test the requested size separately and together. Only the edge tool has picks it can offer to omit."""
        deadline = monotonic() + EDGE_REFUSAL_SECONDS

        def check_time():
            if monotonic() >= deadline:
                raise _SearchExpired

        def trial(group, distance):
            check_time()
            return fits(group, distance, check_time)

        def sizes(d):
            text = f"{d:g} mm"
            if other is not None and abs(size - other) >= 1e-9:
                text += f" and {d * other / size:.4g} mm"
            return text

        n = len(names)
        edges = {name: shape.getElement(name) for name in names}
        what = f"these {n} edges together" if n != 1 else (
            "this edge" if is_line(edges[names[0]]) else "this curved edge")
        where = f" on {label}" if label else ""
        message = f"Can't {cut.verb} {what}{where} at {sizes(size)}."
        blocked = details.get("blocked") if details is not None else None
        bad = []
        kept = None
        stopped = False
        try:
            for name in names:
                if n == 1 or not trial([name], size):
                    bad.append(name)
            if blocked is not None:
                good = [name for name in names if name not in bad]
                kept = self._keep_together(good, lambda group: group != names and trial(group, size))
            smaller = self._smaller_cut(size, lambda d: trial(names, d))
        except _SearchExpired:
            stopped = True

        limits = []
        if stopped:
            if bad:
                count = "1 edge fails" if len(bad) == 1 else f"{len(bad)} edges fail"
                message += f" At least {count} even alone."
        elif n:
            if not bad:
                message += f" Each edge works alone at {sizes(size)}."
                if cut.what == "fillet" and n == 2 and self._opposite_roundings(shape, *edges.values(), size):
                    message += " The roundings run into each other."
            else:
                lengths = {_mm(edges[name].Length) for name in bad}
                length = f" ({lengths.pop()} mm long)" if len(lengths) == 1 else ""
                if n > 1:
                    message += (f" One edge{length} fails even alone." if len(bad) == 1
                                else f" {len(bad)} edges{length} fail even alone.")
                if cut.what == "fillet":
                    rooms = [self.fillet_room(shape, edges[name]) for name in bad]
                    limits = [r for r in rooms if r is not None and r <= size]
                    if limits:
                        message += f" An adjacent face is only {_mm(min(limits))} mm across."
        if blocked is not None:
            # Until the entire subset search finishes, only individual failures are certain.
            blocked.update(bad if kept is None else set(names) - set(kept))
        if kept:
            message += f" Leave out {n - len(kept)} to keep {len(kept)} at {sizes(size)}."
        if stopped:
            return message + " Napkin stopped looking. Try fewer edges."
        if details is not None:
            details["smaller"] = smaller
        if smaller:
            # A trial just under the width can round back up to it in the model's units.
            if n == 1 and limits and min(limits) - smaller <= 0.01 + TOL:
                return message + (" Try a smaller radius." if blocked is not None else "")
            return f"{message} The largest size tried that fits is {sizes(smaller)}."
        message += " The search found no size that fits, even down to 0.001 mm."
        if blocked is not None and len(blocked) == n:
            message += " Pick different edges."
        return message

    def _opposite_roundings(self, shape, a, b, radius):
        """Only call it a collision on opposing parallel square edges of the same face."""
        first, second = self._square_faces(shape, a), self._square_faces(shape, b)
        if not any(f.isSame(g) for f in first for g in second):
            return False
        if a.tangentAt(a.FirstParameter).cross(b.tangentAt(b.FirstParameter)).Length > TOL:
            return False
        return a.distToShape(b)[0] <= 2 * radius

    def op_fillet(self, op):
        """Round the target edges at `radius` (T108, I94)."""
        return self._cut_edges(op)

    def op_chamfer(self, op):
        """Chamfer the target edges (H356, I98)."""
        return self._chamfer_to_point(op) if op.get("kind") == "point" else self._cut_edges(op)

    def _cut_edges(self, op):
        """Fillet and chamfer are one operation with two shapes (T552, edge_shapes.py): one dress-up per board (two when
        the edges need opposite FlipDirection), edges found by geometry at every rebuild (A03); a size FreeCAD can't
        make rejects the op, saying which and why."""
        cut = shape_of_op(op)
        if (changed := self._resize_stopped(op, cut)) is not None:
            return changed
        if self._is_stopped(op):
            return self._cut_stopped(op, cut)
        if not op["targets"]:
            raise OpError(f"no edges to {cut.verb}")
        by_body = {}
        for ref in op["targets"]:
            by_body.setdefault(ref["body"], []).append(ref)
        changed = []
        for bid, refs in by_body.items():
            board = self.body(bid)
            label = board_label(bid)
            if self.goes_outside(op, board) == "stack":
                changed += self.stack_dressup(op, board, refs, cut)
                continue
            with self.edit_site(op, board, label) as (c, fr):
                self._cut_board_edges(op, c, fr, bid, refs, label, cut)
            self.note_edited(changed, op, bid, c, board)
        return changed

    def edge_step(self, op):
        """The native step and the frame of the copy picked in Properties (T677)."""
        board = self.body(op["body"])
        body, fr = self.edit_frame(board)
        feat = self._step_to_delete(board_shape_chain(body), op)
        if (feat is None or feat.TypeId not in ("PartDesign::Fillet", "PartDesign::Chamfer")
                or getattr(feat, "SSChamferToPoint", False) or not feat.Base or not feat.Base[0]
                or feat.Base[0].Shape.isNull()):
            raise OpError("Choose a fillet or chamfer with a board to cut in Properties.")
        return board, body, fr, feat

    def op_change_edges(self, op):
        """Keep the step, its size and its place in the chain. Later steps still follow their old geometry."""
        bid, refs = op["body"], op["targets"]
        if not refs:
            raise OpError("Keep at least one edge. Delete removes the step.")
        if any(ref["body"] != bid for ref in refs):
            raise OpError("Choose edges on the same board as the step.")
        board, body, fr, feat = self.edge_step(op)
        base = feat.Base[0]
        pairs = []
        names = self.fillet_edges(base.Shape, refs, fr, pairs=pairs)
        cut = shape_of_feature(feat)
        label = board_label(bid)
        swapped = self._swapped_edges(cut, base.Shape, list(feat.Base[1]), names)
        if swapped:
            some = "an edge" if len(swapped) == 1 else f"{len(swapped)} edges"
            raise OpError(f"This chamfer's two sizes would be swapped on {some} you added. "
                          "Use the Chamfer tool there instead.", about=[bid],
                          blocked_targets=[i for i, ref in enumerate(refs) if any(r is ref and n in swapped for n, r in pairs)])
        if not cut.fits(self, base.Shape, names):
            raise self._edge_error(op, cut, base.Shape, names, label, bid, pairs)
        held = self.hold_blind_holes(body, feat)
        feat.Base = (base, names)
        self.doc.recompute()
        if not made(feat) or not feat.Shape.isValid():
            raise OpError(cut.unmade(label), about=[bid])
        # settle() must re-find the new picks on this step, and the old picks on every step after it.
        # The original Step belongs to the shared cache. Keep its old shape for the later steps.
        before = list(self._held_steps.get(body.Name, []))
        for i, old in enumerate(before):
            if old.name == feat.Name:
                before[i] = copy(old)
                before[i].edges = names
                self._held_steps[body.Name] = before
                break
        self.move_blind_holes(held, feat, label, bid)
        changed = []
        self.add_edited(changed, bid, body, board)
        return changed

    def _swapped_edges(self, cut, shape, old, names):
        """The added edges whose two chamfer sizes one step can't put the way round its own edges have them: a step has
        one FlipDirection, and `op_chamfer` makes a second step for the edges that need the other."""
        if cut.what != "chamfer" or cut.even:
            return []
        known = next((n for n in old if self.chamfer_faces(shape, shape.getElement(n))), None)
        if known is None:
            return []
        flip = self.chamfer_groups(shape, [known], False).get(cut.freecad_flip) is None     # the step's own `flip`
        added = [n for n in names if n not in old and self.chamfer_faces(shape, shape.getElement(n))]
        return self.chamfer_groups(shape, added, flip).get(not cut.freecad_flip, [])

    def _edge_error(self, op, cut, shape, names, label, bid, pairs):
        """Carry the original picks back to the view, including every piece of a curved edge."""
        blocked = set()
        message = cut.refusal(self, shape, names, label, {"blocked": blocked})
        refs = [ref for name, ref in pairs if name in blocked]
        indices = [i for i, ref in enumerate(op["targets"]) if ref in refs]
        return OpError(message, about=[bid], blocked_targets=indices)

    def _cut_board_edges(self, op, c, fr, bid, refs, label, cut):
        """Cut `refs` on Body `c`: resize the dress-up of this kind that has exactly these edges, else add one."""
        hits, fresh = self._find_existing_dressups(c, refs, fr)
        if not fresh and len(hits) == 1:
            feat, pairs = next(iter(hits.items()))
            if feat.TypeId == cut.feature and len({en for en, _ in pairs}) == len(feat.Base[1]):
                shape, names = feat.Base[0].Shape, list(feat.Base[1])
                sides = cut.sides(self, shape, names)
                if len(sides) == 1:
                    if not cut.fits(self, shape, names):
                        raise self._edge_error(op, cut, shape, names, label, bid, pairs)
                    held = self.hold_blind_holes(c, feat)       # blind holes on this one's face follow it (H632)
                    cut.put(feat, next(iter(sides)))
                    self.doc.recompute()
                    if not made(feat) or c.Tip is None or not made(c.Tip):
                        raise OpError(cut.unmade(label), about=[bid])
                    self.move_blind_holes(held, feat, label, bid)
                    return
        if hits:
            self._release_existing_edges(c, hits, label, bid)
        with self.under_holes(c, bid) as holes:     # a new one goes in under the screw holes (T415)
            tip = c.Tip
            shape = tip.Shape
            try:
                pairs = []
                names = self.fillet_edges(shape, refs, fr, allow_middle=bool(hits), pairs=pairs)
            except OpError as e:
                raise self.hole_edge_refusal(c, holes, refs, fr, bool(hits)) or e
            sides = cut.sides(self, shape, names)
            if not cut.fits(self, shape, names):
                raise self._edge_error(op, cut, shape, names, label, bid, pairs)
            for flip, group in sorted(sides.items()):
                base = c.Tip
                if base is not tip:        # the second group: its edges were trimmed by the first, find them by their middles
                    group = self.edges_by_middle(base.Shape, [r for name, r in pairs if name in group], fr)
                feat = c.newObject(cut.feature, cut.Name)
                feat.Base = (base, group)
                cut.put(feat, flip)
                add_props(feat, SSOp=op["id"], SSOps=op["id"])
                self.set_tip(c, feat)
                self.doc.recompute()
                if not made(feat):
                    raise OpError(cut.unmade(label), about=[bid])

    # ---------------- chamfer (H356, I98) ----------------

    @staticmethod
    def chamfer_faces(shape, edge):
        """The two planar faces beside a straight edge as [{normal (outward), into (in the face, away from the
        edge), face (the native planar face)}], the reference face first (the larger outward (z, y, x));
        None for a curved edge or a curved face beside it."""
        if not is_line(edge):
            return None
        faces = shape.ancestorsOfType(edge, Part.Face)
        if len(faces) != 2:
            return None
        p0, p1 = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
        along = p1 - p0
        if along.Length < TOL:
            return None
        along.normalize()
        out = []
        for f in faces:
            if not is_flat(f):
                return None
            n = f.normalAt(0, 0)            # Part's normalAt already points out of the solid
            into = n.cross(along)
            into.normalize()
            if (f.CenterOfMass - p0).dot(into) < 0:
                into = into * -1
            out.append({"normal": n, "into": into, "face": f})
        out.sort(key=lambda d: tuple(round(x, 6) for x in (d["normal"].z, d["normal"].y, d["normal"].x)), reverse=True)
        return out

    @classmethod
    def chamfer_groups(cls, shape, names, flip, check_time=None):
        """Edge names split by the FlipDirection each needs for `size` to land on the reference face (flipped
        by `flip`): FreeCAD measures from whichever face its own order puts first, which differs from edge to
        edge, so each edge is tried with a tiny two-distance chamfer and the side its first distance lands on is
        compared with the reference face. Returns {False: [names], True: [names]} (empty groups left out)."""
        groups = {}
        for name in names:
            edge = shape.getElement(name)
            faces = cls.chamfer_faces(shape, edge)
            need = False
            if faces:
                mid = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
                want = faces[1 if flip else 0]["into"]
                if check_time:
                    check_time()
                try:
                    probe = shape.makeChamfer(0.01, 0.02, [edge])
                    lands = probe.distToShape(Part.Vertex(mid + want * 0.01))[0] < 1e-5
                except Exception:       # the probe itself failed: leave it to the real chamfer to say why
                    lands = True
                need = not lands
            groups.setdefault(need, []).append(name)
        return groups

    @staticmethod
    def chamfer_shape(shape, edges, size, other, flipped=(), check_time=None):
        """The solid a chamfer of `size` (and `other` on the second face) on `edges` leaves, or None. `flipped`: those
        of the edges whose own face order FreeCAD measures the other way round (`chamfer_groups`); like the feature,
        they are cut after the rest, found again by their middles (H842)."""
        flipped = flipped if other is not None else ()       # an even chamfer is the same either way round
        rest = [e for e in edges if not any(e.isSame(f) for f in flipped)]
        try:
            cut = shape
            for group, first, second in ((rest, size, other), (list(flipped), other, size)):
                if not group:
                    continue
                if cut is not shape:
                    group = [FilletActions._line_through_middle(cut, e) for e in group]
                    if None in group:
                        return None
                if check_time:
                    check_time()
                cut = cut.makeChamfer(first, group) if second is None else cut.makeChamfer(first, second, group)
            if not cut.isNull() and cut.isValid() and cut.Solids:
                return cut
        except _SearchExpired:
            raise
        except Exception:
            pass
        return None

    @staticmethod
    def _line_through_middle(shape, edge):
        """The straight edge of `shape` along `edge` through its middle (a neighbour's cut trims only its ends)."""
        mid = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        along = (edge.Vertexes[-1].Point - edge.Vertexes[0].Point).normalize()
        for e in shape.Edges:
            if is_line(e) and e.distToShape(Part.Vertex(mid))[0] < 1e-6:
                d = e.Vertexes[-1].Point - e.Vertexes[0].Point
                if d.Length > TOL and abs(d.normalize().dot(along)) > 1 - 1e-9:
                    return e
        return None

    @staticmethod
    def _chamfer_full_width(face, start, along, length, into):
        """Width of a face with a straight opposite boundary spanning the selected edge."""
        width = max((v.Point - start).dot(into) for v in face.Vertexes)
        for edge in face.OuterWire.Edges:
            if not is_line(edge):
                continue
            points = [v.Point - start for v in edge.Vertexes]
            if max(abs(p.dot(into) - width) for p in points) > EDGE_TOL:
                continue
            a, b = sorted(p.dot(along) for p in points)
            if abs(a) <= EDGE_TOL and abs(b - length) <= EDGE_TOL:
                return width
        return 0.0

    def _point_section(self, shape, edge, bid):
        """(start, along, length, width, a, b) of a chamfer to a point: `width` is the whole of the narrower face."""
        faces = self.chamfer_faces(shape, edge)
        if not faces or faces[0]["into"].dot(faces[1]["normal"]) >= -TOL:
            raise OpError("A chamfer to a point needs a straight outside edge between two flat faces", about=[bid])
        start, end = [v.Point for v in edge.Vertexes]
        length = (end - start).Length
        along = (end - start) / length
        width = min(self._chamfer_full_width(f["face"], start, along, length, f["into"]) for f in faces)
        if width <= EDGE_TOL:
            raise OpError("A chamfer to a point needs flat faces with straight, parallel borders along the edge", about=[bid])
        return (start, along, length, width, *(f["into"] * width for f in faces))

    def _chamfer_to_point(self, op):
        if len(op["targets"]) != 1:
            raise OpError("Pick one straight edge to chamfer to a point")
        ref = op["targets"][0]
        bid = ref["body"]
        board = self.body(bid)
        if self.goes_outside(op, board) == "stack":
            def point(solid, name, fr):
                start, along, length, _, a, b = self._point_section(solid, solid.getElement(name), bid)
                return start, along, length, a, b, straight
            return self.stack_section(op, board, "Chamfer to a point", point)
        with self.edit_site(op, board, board_label(bid)) as (body, frame), self.under_holes(body, bid) as holes:
            base = body.Tip
            shape = base.Shape
            try:
                name = self.fillet_edges(shape, [ref], frame)[0]
            except OpError as e:
                raise self.hole_edge_refusal(body, holes, [ref], frame) or e
            edge = shape.getElement(name)
            start, along, length, width, a, b = self._point_section(shape, edge, bid)
            volume = a.cross(b).Length * length * 0.5

            def full_cut(cut):
                return (cut is not None and not cut.isNull() and cut.isValid() and len(cut.Solids) == len(shape.Solids)
                        and math.isclose(shape.Volume - cut.Volume, volume, rel_tol=1e-6, abs_tol=1e-5))

            label = "Chamfer to a point"
            if full_cut(self.chamfer_shape(shape, [edge], width, None)):
                feat = body.newObject("PartDesign::Chamfer", "Chamfer")
                feat.Base = (base, [name])
                feat.Size = width
                feat.Label = label
                add_props(feat, SSOp=op["id"], SSOps=op["id"], SSChamferToPoint=True)
                self.set_tip(body, feat)
                self.doc.recompute()
                if not feat.isValid() or not full_cut(feat.Shape):
                    self.set_tip(body, base)
                    self.doc.removeObject(feat.Name)

            if body.Tip == base:
                sketch = self._section_sketch(body, start, along, "Chamfer triangle", a, b)
                feat = self.pd_pocket(body, sketch, length, label, oid=op["id"], after_pattern=True)
                add_props(feat, SSChamferToPoint=True)
                self.doc.recompute()
            if not feat.isValid() or not full_cut(feat.Shape):
                raise OpError(f"FreeCAD couldn't cut the full width along this edge of {board_label(bid)}", about=[bid])
        changed = []
        self.note_edited(changed, op, bid, body, board)
        return changed

    @staticmethod
    def edges_by_middle(shape, refs, fr):
        """Edge names in `shape` of the straight edges holding the middle of each reference (a chamfer made just
        before shortened their ends, so the references' end points no longer fit)."""
        names = []
        for ref in refs:
            a, b = fr.pt(vec(ref["a"])), fr.pt(vec(ref["b"]))
            mid = Part.Vertex((a + b) * 0.5)
            for i, e in enumerate(shape.Edges):
                if is_line(e) and e.distToShape(mid)[0] <= EDGE_TOL:
                    if f"Edge{i + 1}" not in names:
                        names.append(f"Edge{i + 1}")
                    break
            else:
                raise OpError("an edge to cut isn't there any more", about=[ref["body"]])
        return names

    # ---------------- stopped chamfer and fillet (H717, T497) ----------------

    @staticmethod
    def _is_stopped(op):
        return any(op.get(k) is not None for k in ("stop_start", "stop_end", "stop_start_face", "stop_end_face"))

    @staticmethod
    def _stop_offset_from_point(p_local, start, along, length, label, bid):
        rel = p_local - start
        t = rel.dot(along)
        perp = (rel - along * t).Length
        if perp > EDGE_TOL:
            raise OpError(f"a stop point isn't on that edge of {label}", about=[bid])
        if t < -EDGE_TOL or t > length + EDGE_TOL:
            raise OpError(f"a stop point lies past the end of that edge of {label}", about=[bid])
        return max(0.0, min(length, t))

    def _on_original_stop(self, target, hit, normal):
        # A stopped cut can remove the very vertex its mate references. Test the
        # finite face before the cuts, still in the target's current frame.
        import plane_fit
        # A later hole, fillet or pull can now be the Tip. Walk the active
        # history to the stopped cut, leaving normal edge picking unchanged.
        tip = getattr(self.definition(target), "Tip", None)
        pocket = next((f for f in walk(tip) if getattr(f, "SSStopped", False)), None)
        shape = self._pre_stopped_shape(pocket)
        if shape is None:
            return False
        fr = plane_fit._target_frame(target)
        vertex = Part.Vertex(fr.pt(hit))
        return any(is_flat(f) and f.normalAt(0, 0).dot(fr.dir(normal)) > 0.999
                   and f.distToShape(vertex)[0] <= EDGE_TOL for f in shape.Faces)

    def _stop_offset_from_face(self, face_ref, fr, start, along, length, label, bid):
        if face_ref["body"] == bid:
            raise OpError("a stop must meet another board", about=[bid])
        target, face, wanted = self.resolve_face(face_ref)
        u0, u1, v0, v1 = face.ParameterRange
        n_world = face.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        if n_world.dot(wanted) < 0:
            n_world = n_world * -1
        fp = fr.pt(plane_of(face).Position)
        fn = fr.dir(n_world)
        denom = along.dot(fn)
        if abs(denom) < 1e-6:
            raise OpError(f"that stop face is parallel to the edge of {label}", about=[bid])
        t = (fp - start).dot(fn) / denom
        if t < -EDGE_TOL or t > length + EDGE_TOL:
            raise OpError(f"that stop face doesn't meet the edge of {label}", about=[bid])
        from plane_fit import _frame_to_world
        hit, _ = _frame_to_world(fr, start + along * t, fn)
        if face.distToShape(Part.Vertex(hit))[0] > EDGE_TOL and not self._on_original_stop(target, hit, n_world):
            raise OpError(f"that stop face doesn't meet the edge of {label}", about=[bid])
        self.check_loop((bid, len(board_shape_chain(self.body(bid))) + 1, None),
                        [(target.BodyId, hit, n_world)])
        return max(0.0, min(length, t))

    def _resolve_stopped_range(self, op, edge, fr, label, bid):
        start, end = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
        length = (end - start).Length
        if length < TOL:
            raise OpError(f"an edge of {label} has no length", about=[bid])
        # The journal names which end is the start, independent of OCC vertex order.
        ref = op["targets"][0]
        if (fr.pt(vec(ref["b"])) - fr.pt(vec(ref["a"]))).dot(end - start) < 0:
            start, end = end, start
        along = (end - start) / length
        start_point, end_point = op.get("stop_start"), op.get("stop_end")
        start_face, end_face = op.get("stop_start_face"), op.get("stop_end_face")
        s0 = 0.0
        s1 = length
        if start_face is not None:
            s0 = self._stop_offset_from_face(start_face, fr, start, along, length, label, bid)
        elif start_point is not None:
            s0 = self._stop_offset_from_point(fr.pt(vec(start_point)), start, along, length, label, bid)
        if end_face is not None:
            s1 = self._stop_offset_from_face(end_face, fr, start, along, length, label, bid)
        elif end_point is not None:
            s1 = self._stop_offset_from_point(fr.pt(vec(end_point)), start, along, length, label, bid)
        if s1 - s0 <= EDGE_TOL:
            raise OpError(f"the stopped section on {label} has no length", about=[bid])
        return start, along, length, s0, s1

    @staticmethod
    def _section_sketch(body, origin, along, label, a, b, across=straight):
        """A section (edge_shapes.py) drawn across the edge at `origin`."""
        sketch = body.newObject("Sketcher::SketchObject", "Sketch")
        sketch.Label = label
        sketch.Placement = App.Placement(origin, draw_section(sketch, along, a, b, across))
        return sketch

    @staticmethod
    def _pre_stopped_feature(base):
        """The solid before any contiguous trailing stopped-cut Pockets (H725), or None if `base` isn't one."""
        cur = base
        while cur is not None and (getattr(cur, "SSStopped", False) or getattr(cur, "SSMitre", "")):
            cur = getattr(cur, "BaseFeature", None)
        if cur is None or cur is base or cur.Shape.isNull():
            return None
        return cur

    @classmethod
    def _pre_stopped_shape(cls, base):
        feature = cls._pre_stopped_feature(base)
        return feature.Shape if feature is not None else None

    @staticmethod
    def _stopped_sketch_label(cut):
        return f"Stopped {cut.what.removesuffix(' profile')} profile"

    def _section_on(self, cut, shape, name, fr, label, bid):
        """The section `cut` takes across an edge of `shape`, once the edge and the faces beside it can take it."""
        edge = shape.getElement(name)
        faces = self.chamfer_faces(shape, edge)
        if not faces or faces[0]["into"].dot(faces[1]["normal"]) >= -TOL:
            raise OpError(f"A stopped {cut.what} needs a straight outside edge between two flat faces", about=[bid])
        a, b, across = cut.section(faces, fr)
        start = edge.Vertexes[0].Point
        for leg in (a, b):
            face = max(faces, key=lambda f: f["into"].dot(leg))
            if leg.Length >= max((v.Point - start).dot(face["into"]) for v in face["face"].Vertexes) - EDGE_TOL:
                raise OpError(f"the cut is wider than the face beside the edge of {label}", about=[bid])
        return a, b, across

    def _stopped_section(self, op, cut, shape, name, fr, label, bid):
        """((start, along, edge length, first stop, last stop), section) of a cut that stops along an edge of `shape`."""
        section = self._section_on(cut, shape, name, fr, label, bid)
        return self._resolve_stopped_range(op, shape.getElement(name), fr, label, bid), section

    @staticmethod
    def stopped_ends(pocket):
        """Where a stopped cut in a Body starts and ends, in the Body's frame."""
        pose = pocket.Profile[0].Placement
        return pose.Base, pose.multVec(App.Vector(0, 0, -pocket.Length.Value))

    def _resize_stopped(self, op, cut):
        """A stopped cut picked again (the op names the stretch it covers): the same stops and ties, this shape and size.
        None when the op's edge isn't one. On one copy of a group the cutter is made again (`stack_section`)."""
        targets = op["targets"] if "targets" in op else []
        if len(targets) != 1 or self._is_stopped(op):
            return None
        bid = targets[0]["body"]
        board = self.body(bid)
        label = board_label(bid)
        if self.goes_outside(op, board) == "stack":
            again = self.stacked_stop(op, board)
            return self._cut_stopped({**op, "stop_start": targets[0]["a"], "stop_end": targets[0]["b"]}, cut) if again else None
        body = self.definition(board)
        if not any(getattr(o, "SSStopped", False) for o in getattr(body, "Group", [])):
            return None
        body, fr = self.edit_solid(board, label)
        if self.goes_outside(op, board):
            fr = self.body_frame(body)
        picked = [fr.pt(vec(targets[0][k])) for k in "ab"]
        for pocket in self.same_side(body, [o for o in body.Group if getattr(o, "SSStopped", False)]):
            ends = self.stopped_ends(pocket)
            if not any(max((p - q).Length for p, q in zip(picked, pair)) <= EDGE_TOL for pair in (ends, ends[::-1])):
                continue
            under = self._pre_stopped_shape(pocket)
            name = self._resolve_local_edges(under, [ends])
            if not name:
                raise OpError(f"the edge under that stopped {pocket.SSStopKind} isn't on {label} any more", about=[bid])
            section = self._section_on(cut, under, name[0], fr, label, bid)
            sketch = pocket.Profile[0]
            sketch.deleteAllGeometry()
            draw_section(sketch, pocket.SSStopDirection, *section)
            sketch.Label = self._stopped_sketch_label(cut)
            if is_outside_edit(pocket):
                setattr(pocket, EDIT, self._edit_settings({**op, "stop_start": None}))      # still a stopped one
            pocket.Label = f"Stopped {cut.label.lower()}"
            pocket.SSStopKind = cut.what
            pocket.SSProfile = cut.kept
            self.doc.recompute()
            if not made(pocket) or not made(body.Tip):
                raise OpError(f"FreeCAD couldn't cut the stopped {cut.what} on {label}", about=[bid])
            changed = []
            self.note_edited(changed, op, bid, body, board)
            return changed
        return None

    def _cut_stopped(self, op, cut):
        """Build a stopped chamfer or fillet as an editable native PartDesign::Pocket along a straight edge
        between two flat faces (H717, T497). Changing Sketch.Placement.Base or Pocket.Length in Properties edits
        the stop point and length directly."""
        targets = op["targets"]
        if len(targets) != 1:
            raise OpError(f"Pick one straight edge for a stopped {cut.what}")
        ref = targets[0]
        bid = ref["body"]
        board = self.body(bid)
        label = board_label(bid)
        if self.goes_outside(op, board) == "stack":
            def stopped(solid, name, fr):
                (start, along, _, s0, s1), section = self._stopped_section(op, cut, solid, name, fr, label, bid)
                return start + along * s0, along, s1 - s0, *section
            return self.stack_section(op, board, f"Stopped {cut.label.lower()}", stopped)
        # On one copy of a row the ends stay where they were put: a live tie follows the shared board's own frame.
        faces_tied = not self.goes_outside(op, board)
        with self.edit_site(op, board, label) as (body, fr), self.under_holes(body, bid) as holes:
            base = body.Tip
            shape = base.Shape
            edge_shape = shape
            try:
                name = self.fillet_edges(shape, [ref], fr)[0]
            except OpError as e:
                # An earlier stopped cut on an adjacent edge may have clipped this edge's corner vertex (H725):
                # look up the edge by its position on the solid before the trailing stopped cuts.
                pre_shape = self._pre_stopped_shape(base)
                if pre_shape is None:
                    raise self.hole_edge_refusal(body, holes, [ref], fr) or e
                try:
                    name = self.fillet_edges(pre_shape, [ref], fr)[0]
                except OpError:
                    raise self.hole_edge_refusal(body, holes, [ref], fr) or e
                edge_shape = pre_shape
            (start, along, edge_len, s0, s1), (a, b, across) = self._stopped_section(op, cut, edge_shape, name, fr, label, bid)
            cut_len = s1 - s0
            vol_before = shape.Volume
            sketch = self._section_sketch(body, start + along * s0, along, self._stopped_sketch_label(cut), a, b, across)
            feat = self.pd_pocket(body, sketch, cut_len, f"Stopped {cut.label.lower()}", oid=op["id"], after_pattern=True)
            add_props(
                feat,
                SSStopped=True,
                SSStopKind=cut.what,
                SSProfile=cut.kept,
                SSStopStart=float(s0),
                SSStopEnd=float(s1),
                SSStopSource=bid,
                SSStopOrigin=start,
                SSStopDirection=along,
                SSStopEdgeLength=edge_len,
                SSStopStartFace=self._local_stop_face(op.get("stop_start_face") if faces_tied else None),
                SSStopEndFace=self._local_stop_face(op.get("stop_end_face") if faces_tied else None),
            )
            for prop in ("SSStopStart", "SSStopEnd", "SSStopOrigin", "SSStopDirection", "SSStopEdgeLength"):
                feat.setEditorMode(prop, 1)
            self.doc.recompute()
            if not feat.isValid() or feat.Shape.isNull() or not feat.Shape.isValid() or len(feat.Shape.Solids) != len(shape.Solids) or feat.Shape.Volume >= vol_before - 1e-6:
                raise OpError(f"FreeCAD couldn't cut the stopped {cut.what} on {label}", about=[bid])
        changed = []
        self.note_edited(changed, op, bid, body, board)
        return changed

    def _local_stop_face(self, ref):
        """Record a tied face in its board's frame, so a later Move can find it again."""
        if not ref:
            return ""
        import plane_fit
        target, _, _ = self.resolve_face(ref)
        point, normal = plane_fit._target_local_plane(target, vec(ref["point"]), vec(ref["normal"]))
        return json.dumps({"body": ref["body"], "point": list(point), "normal": list(normal)})

    def _live_stop(self, saved, boards, fr, origin, along, length, before=None):
        import plane_fit
        ref = json.loads(saved)
        target = boards.get(ref["body"])
        found = find_face(self, target, vec(ref["point"]), vec(ref["normal"]), before=before)
        if found.status == "gone":
            return None, None, target
        p, n = found.point, found.normal
        local_normal = fr.dir(n)
        denom = along.dot(local_normal)
        if abs(denom) < 1e-6:
            return None, None, target
        distance = (fr.pt(p) - origin).dot(local_normal) / denom
        if not -EDGE_TOL <= distance <= length + EDGE_TOL:
            return None, None, target
        # A face that moved sideways off the edge is no longer a stop: check the target-local span of the faces on
        # that plane, so a housing cut inside the face keeps the stop while moving the mating board off drops it.
        world_hit, _ = plane_fit._frame_to_world(fr, origin + along * distance, local_normal)
        tframe = plane_fit._target_frame(target)
        box = App.BoundBox()
        for f in found.faces:
            for vx in f.Vertexes:
                box.add(tframe.pt(vx.Point))
        box.enlarge(EDGE_TOL)
        if not box.isInside(tframe.pt(world_hit)) and not self._on_original_stop(target, world_hit, n):
            return None, None, target
        updated = json.dumps({"body": ref["body"], "point": list(found.local_point), "normal": list(found.local_normal)})
        return max(0.0, min(length, distance)), updated, target

    def _resize_stopped_edge(self, pocket, source, changed):
        """On rectangular stock the two inward legs and the edge direction
        identify one corner even after a Pad or rectangle dimension changes."""
        import plane_fit
        body, frame = self.edit_frame(source)
        base = self._pre_stopped_feature(pocket)
        stock = plane_fit.stock(source, base) if base is not None else None
        if not stock:
            return
        _, point, axes, sizes = stock
        if hasattr(base, "SSStock"):
            # stock() reports the retained blank. A square fit can extend
            # either end or shorten it. Oblique fits have no single length.
            end = plane_fit.fitted_end(source, base)
            i = base.SSAxis
            if not end or abs(end[0].dot(axes[i])) < 1 - 1e-8:
                return
            distance = (end[1] - point).dot(axes[i])
            if getattr(base, "SSReverse", False):
                point = point + axes[i] * distance
                sizes[i] -= distance
            else:
                sizes[i] = distance
        sketch = pocket.Profile[0]
        pose = sketch.Placement
        along = pocket.SSStopDirection
        inward = [along] + [pose.Rotation.multVec(v).normalize() for v in
                            (sketch.Geometry[0].EndPoint, sketch.Geometry[-1].StartPoint)]
        origin = frame.pt(point)
        length = None
        for axis, size in zip(axes, sizes):
            local = frame.dir(axis)
            dots = [local.dot(d) for d in inward]
            if max(map(abs, dots)) < 1 - 1e-8:
                return
            if min(dots) < -0.999999:
                origin += local * size
            if abs(dots[0]) > 0.999999:
                length = size
        shift = origin - pocket.SSStopOrigin
        if length is None or (shift.Length < TOL and abs(length - pocket.SSStopEdgeLength) < TOL):
            return
        if not pocket.SSStopEndFace and abs(pocket.SSStopEnd - pocket.SSStopEdgeLength) < TOL:
            pocket.Length = length - pocket.SSStopStart
            pocket.SSStopEnd = length
        sketch.Placement = App.Placement(pose.Base + shift, pose.Rotation)
        pocket.SSStopOrigin = origin
        pocket.SSStopEdgeLength = length
        self.add_edited(changed, pocket.SSStopSource, body, source)

    STOP_FACES = ("SSStopStartFace", "SSStopEndFace")
    MITRE_KEPT = "kept"      # SSMitre of a corner whose stop was untied: a plain shape that follows nothing

    def _tied_stops(self):
        return [p for p in self.doc.findObjects(Type="PartDesign::Pocket")
                if getattr(p, "SSStopped", False) and (p.SSStopStartFace or p.SSStopEndFace)]

    def _live_mitres(self):
        return {m.SSMitre: m for m in self.doc.findObjects(Type="PartDesign::Boolean")
                if getattr(m, "SSMitre", "") not in ("", self.MITRE_KEPT)}

    @staticmethod
    def _stop_tie_id(pocket, side):
        return f"stop:{pocket.SSStopSource}:{pocket.Name}:{'end' if side else 'start'}"

    def _keep_mitre(self, cut):
        """A mitred corner stops following its two cuts: what it takes off now, as a plain solid."""
        link = cut.Group[0]
        common = link.LinkedObject
        tools = [common.Base, common.Tool]
        kept = self.doc.addObject("Part::Feature", "KeptMitre")
        kept.Shape = common.Shape.copy()
        kept.Label = f"{cut.Label} (kept)"
        add_props(kept, SSRole="cutter-kept")
        kept.Visibility = False
        link.LinkedObject = kept
        cut.SSMitre = self.MITRE_KEPT
        for name in [common.Name, *(t.Name for t in tools), *(t.Base.Name for t in tools)]:
            self.doc.removeObject(name)

    def refresh_stopped_edges(self, before=None):
        """Update tied stops and their joint cutters after linked boards change. A broken tie freezes at its last usable length."""
        changed = []
        pockets = self._tied_stops()
        mitres = self._live_mitres()
        if not pockets and not mitres:
            return changed
        boards = self.bodies()
        # Relocate both sketches before asking where their mating faces are.
        for pocket in pockets:
            source = boards.get(pocket.SSStopSource)
            if source is not None:
                self._resize_stopped_edge(pocket, source, changed)
        if changed:
            self.doc.recompute()
        for pocket in pockets:
            source = boards.get(pocket.SSStopSource)
            if source is None:
                continue
            body, fr = self.edit_frame(source)
            sketch = pocket.Profile[0]
            origin, along = pocket.SSStopOrigin, pocket.SSStopDirection
            pose = sketch.Placement
            old_start = (pose.Base - origin).dot(along)
            old_end = old_start + pocket.Length.Value
            offsets = [old_start, old_end]
            for i, prop in enumerate(self.STOP_FACES):
                saved = getattr(pocket, prop)
                if not saved:
                    continue
                distance, updated, target = self._live_stop(saved, boards, fr, origin, along, pocket.SSStopEdgeLength, before=before)
                if distance is None:
                    from links import Follower
                    self.let_go(Follower(self._stop_tie_id(pocket, i), "stop", (pocket.SSStopSource, 1, None), "end", [],
                                         target.Label if target is not None else "its face",
                                         part=f"{pocket.SSStopKind} stop", ref=(pocket, prop)), why=True)
                else:
                    offsets[i] = distance
                    if updated != saved:
                        setattr(pocket, prop, updated)
            start, end = offsets
            if end - start <= EDGE_TOL:
                pocket.SSStopStartFace = pocket.SSStopEndFace = ""
                continue
            if abs(start - old_start) < TOL and abs(end - old_end) < TOL:
                continue
            sketch.Placement = App.Placement(pose.Base + along * (start - old_start), pose.Rotation)
            pocket.Length = end - start
            self.doc.recompute()
            if not pocket.isValid() or pocket.Shape.isNull() or not pocket.Shape.isValid() or len(pocket.Shape.Solids) != 1:
                sketch.Placement = pose
                pocket.Length = old_end - old_start
                pocket.SSStopStartFace = pocket.SSStopEndFace = ""
                self.doc.recompute()
                continue
            pocket.SSStopStart, pocket.SSStopEnd = start, end
            self.add_edited(changed, pocket.SSStopSource, body, source)
        self._refresh_mitres(pockets, boards, mitres, changed)
        return changed

    @staticmethod
    def _mitre_profile(pocket, frame, along, across, destination):
        """Orient a link to the original sketch in the through board's frame.
        The two straight legs border the slope, arc or drawn curve (edge_shapes.py `draw_section`)."""
        from plane_fit import _frame_to_world
        sketch = pocket.Profile[0]

        def world_axis(v):
            return _frame_to_world(frame, App.Vector(), sketch.Placement.Rotation.multVec(v))[1]

        legs = [world_axis(sketch.Geometry[0].EndPoint), world_axis(sketch.Geometry[-1].StartPoint)]
        width, depth = sorted(legs, key=lambda v: v.dot(across), reverse=True)
        if width.dot(across) < 1 - 1e-8 or abs(depth.dot(across)) > 1e-6:
            return None
        x = destination.dir(world_axis(App.Vector(1, 0, 0)))
        y = destination.dir(world_axis(App.Vector(0, 1, 0)))
        return _MitreProfile(sketch, App.Rotation(x, y, x.cross(y), "XYZ"), destination.dir(along), depth)

    def _mitred_corners(self, pockets, boards):
        """Every corner where one stopped cut runs into another's butt end: (key, through board, other board, the
        corner in the through board's frame, both profiles, what the other cut is)."""
        from plane_fit import _frame_to_world, family_bodies
        ends = {}
        for p in pockets:
            bid = p.SSStopSource
            if bid not in boards:
                continue
            body, source_frame = self.edit_frame(boards[bid])
            for side, saved in enumerate((p.SSStopStartFace, p.SSStopEndFace)):
                if not saved:
                    continue
                distance = p.SSStopEnd if side else p.SSStopStart
                room = p.SSStopEdgeLength - distance if side else distance
                direction = p.SSStopDirection * (1 if side else -1)
                # A butt cut belongs to the shared definition. Each instance
                # presents it at a different world point to the through board.
                instances = family_bodies(self, boards[bid]) if room <= EDGE_TOL else [bid]
                other = json.loads(saved)["body"]
                for instance in instances:
                    placement = source_frame if instance == bid else self.edit_frame(boards[instance])[1]
                    point, axis = _frame_to_world(placement, p.SSStopOrigin + p.SSStopDirection * distance, direction)
                    ends.setdefault((instance, other), []).append(
                        (p, body, placement, point, axis, room))

        for (bid, other), candidates in ends.items():
            for p, body, fr, point, axis, room in candidates:
                if room <= EDGE_TOL:
                    continue
                for q, mate, mf, corner, cross, overhang in ends.get((other, bid), ()):
                    if (mate == body or overhang > EDGE_TOL or (point - corner).Length > EDGE_TOL
                            or abs(axis.dot(cross)) > 1e-6):
                        continue
                    # Each profile must face into the other cutter's extension
                    # and both must be on the same side of the frame.
                    a = self._mitre_profile(p, fr, axis, cross, fr)
                    b = self._mitre_profile(q, mf, cross, axis, fr)
                    if not a or not b or a.depth.dot(b.depth) < 1 - 1e-8:
                        continue
                    key = p.Name + ":" + q.Name
                    origin = fr.pt(point)
                    yield key, bid, other, origin, (a, b), q.SSStopKind

    def _refresh_mitres(self, pockets, boards, existing, changed):
        """Intersect the two cutters beyond their stops. Only the through
        board contains that intersection. Link sketches, never the other Body's Tip."""
        for key, bid, other, origin, profiles, kind in self._mitred_corners(pockets, boards):
            body = self.edit_frame(boards[bid])[0]
            cut = existing.pop(key, None)
            if cut is None:
                self._make_mitre(body, origin, profiles, key, bid, other, kind)
            else:
                common = cut.Group[0].LinkedObject
                delta = origin - common.Base.Base.Placement.Base
                if delta.Length < TOL:
                    continue
                for tool in (common.Base, common.Tool):
                    pose = tool.Base.Placement
                    tool.Base.Placement = App.Placement(origin, pose.Rotation)
            self.add_edited(changed, bid, body, boards[bid])

        for cut in existing.values():
            self._remove_mitre(cut, boards, changed)

    def _remove_mitre(self, cut, boards, changed):
        body = cut.getParentGeoFeatureGroup()
        common = cut.Group[0].LinkedObject
        # The deletion pass may have retained a deleted board's sketch
        # solely because one of our links was still using it.
        profiles = [tool.Base.LinkedObject for tool in (common.Base, common.Tool)]
        names = [o.Name for o in (cut, cut.Group[0], common, common.Base, common.Tool,
                                  common.Base.Base, common.Tool.Base)]
        ids = [b for b, obj in boards.items() if self.definition(obj) == body]
        # Dress-ups store edge references as well as a predecessor. Refind
        # their edges geometrically on the square stop before deleting it.
        above = []
        for step in walk(body.Tip):
            if step == cut:
                captured = self.capture_dressup_stack(above[::-1])
                self.set_tip(body, cut.BaseFeature)
                if captured:
                    self.replay_dressup_stack(body, ids[0] if ids else body.Label, captured)
                break
            if step.TypeId not in KEPT_LAST:
                break
            above.append(step)
        for child in cut.InList:
            if getattr(child, "BaseFeature", None) == cut:
                child.BaseFeature = cut.BaseFeature
        for name in names:
            self.doc.removeObject(name)
        for profile in profiles:
            if profile is not None and not profile.InList and profile.getParentGeoFeatureGroup() is None:
                self.doc.removeObject(profile.Name)
        changed.extend(ids)

    def _make_mitre(self, body, origin, profiles, key, bid, other, kind):
        with self.under_holes(body, bid):
            tools = []
            # Give both sweeps room to grow if either sketch is edited in
            # FreeCAD. Their intersection itself limits the cut in both axes.
            span = body.Tip.Shape.BoundBox.DiagonalLength
            for profile in profiles:
                sketch = self.doc.addObject("App::Link", "MitreProfile")
                sketch.LinkedObject = profile.sketch
                sketch.Placement = App.Placement(origin, profile.rotation)
                tool = self.extrusion(sketch, profile.direction, span, "Mitre extension")
                sketch.Visibility = tool.Visibility = False
                tools.append(tool)
            common = self.doc.addObject("Part::Common", "MitreIntersection")
            common.Base, common.Tool = tools
            common.Visibility = False
            cut = body.newObject("PartDesign::Boolean", "Mitre")
            link = self.doc.addObject("App::Link", "MitreTool")
            link.LinkedObject = common
            link.Visibility = False
            cut.setObjects([link])
            cut.Type = 1
            cut.Refine = True
            cut.Label = "Mitre for " + board_label(other) + " " + kind
            add_props(cut, SSMitre=key)
            self.set_tip(body, cut)
