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
import json
import math

import FreeCAD as App
import Sketcher

from common import OpError, Part, TOL, add_props, board_label, is_line, vec
from feature_stack import (BAKED, DRESSUP_TYPES, HOLE, KEPT_LAST, begin_source_edit,
                           finish_source_edit, insertion, board_shape_chain, shape_chain, walk)
from naming import bake_stacks, rolled_back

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

EDGE_TOL = 0.01         # mm: an edge reference's points come from the window's float mesh


def baked(feat):
    """Whether a dress-up or hole was baked in (T415): it is one of the board's ordinary steps, not kept last."""
    return getattr(feat, "Label2", "") == BAKED


def feature_ops(feat):
    """The op IDs a feature records (`SSOps`, else `SSOp`)."""
    return [i for i in (getattr(feat, "SSOps", "") or getattr(feat, "SSOp", "")).split(",") if i]


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def fillet_label(radius):
    return f"Fillet {_mm(radius)} mm"


def chamfer_label(size, size2=None, angle=None):
    tail = f"{_mm(size)} mm" if size2 is None and angle is None else (
        f"{_mm(size)} x {_mm(size2)} mm" if size2 is not None else f"{_mm(size)} mm at {_mm(angle)}°")
    return f"Chamfer {tail}"


_MitreProfile = namedtuple("_MitreProfile", "sketch rotation direction depth")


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

    def fillet_edges(self, shape, refs, fr, allow_middle=False):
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
                raise OpError(f"an edge to round isn't on {board_label(ref['body'])} any more", about=[ref["body"]])
            name = f"Edge{best + 1}"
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
                captured.append({"feat": feat, "kind": "hole", "label": feat.Label, "specs": [], "sk": sk,
                                 "sk_base": vec(sk.Placement.Base) if sk is not None else None,
                                 "sk_n": sk.Placement.Rotation.multVec(App.Vector(0, 0, 1)) if sk is not None else None})
            elif feat.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer"):
                base = getattr(feat, "Base", None)
                bshape = base[0].Shape if base and base[0] and not base[0].Shape.isNull() else None
                specs = self._capture_edge_specs(bshape, list(base[1])) if bshape is not None else []
                captured.append({"feat": feat, "kind": "dressup", "label": feat.Label, "specs": specs})
            else:
                spine = getattr(feat, "Spine", None)
                sshape = spine[0].Shape if spine and spine[0] and not spine[0].Shape.isNull() else None
                specs = self._capture_edge_specs(sshape, list(spine[1])) if sshape is not None else []
                prof = getattr(feat, "Profile", None)
                sk = prof[0] if isinstance(prof, (tuple, list)) and prof else prof
                sk_base = vec(sk.Placement.Base) if sk is not None and hasattr(sk, "Placement") else None
                captured.append({
                    "feat": feat, "kind": "pipe", "label": feat.Label,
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
                if face_shift is not None and sk is not None and rec["sk_base"] is not None:
                    face_pt, face_n, delta = face_shift
                    if abs((rec["sk_base"] - face_pt).dot(face_n)) <= EDGE_TOL and rec["sk_n"].dot(face_n) > 0.999:
                        pl = sk.Placement
                        pl.Base = rec["sk_base"] + delta
                        sk.Placement = pl
                feat.BaseFeature = prev_tip
                self.set_tip(c, feat)
                self.doc.recompute()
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
                self.doc.recompute()
                if not feat.isValid() or feat.Shape.isNull() or not feat.Shape.Solids:
                    fc_status = getattr(feat, "getStatusString", lambda: "")()
                    if feat.TypeId == "PartDesign::Fillet":
                        reason = self.fillet_refusal(bshape, kept_names, feat.Radius.Value, label)
                    else:
                        size = feat.Size.Value
                        ctype = str(getattr(feat, "ChamferType", "Equal distance"))
                        size2 = feat.Size2.Value if ctype == "Two distances" else None
                        angle = feat.Angle.Value if ctype == "Distance and Angle" else None
                        faces = self.chamfer_faces(bshape, bshape.getElement(kept_names[0]))
                        other = self.chamfer_second(size, size2, angle, faces) if faces else (size if size2 is None else size2)
                        reason = self.chamfer_refusal(bshape, kept_names, size, None if size2 is None and angle is None else other, label)
                    if fc_status and fc_status != "Valid" and fc_status.lower() not in reason.lower():
                        reason = f"{reason} ({fc_status})"
                    raise OpError(reason, about=[bid])
                prev_tip = feat
            else:
                sk = rec.get("sk")
                if any_shifted and face_shift is not None and sk is not None and rec.get("sk_base") is not None:
                    face_pt, face_n, delta = face_shift
                    if abs((rec["sk_base"] - face_pt).dot(face_n)) <= EDGE_TOL:
                        pl = sk.Placement
                        pl.Base = rec["sk_base"] + delta
                        sk.Placement = pl
                if hasattr(feat, "BaseFeature"):
                    feat.BaseFeature = prev_tip
                feat.Spine = (prev_tip, kept_names)
                self.set_tip(c, feat)
                self.doc.recompute()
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
                raise OpError(f"{done[0].Label} is already baked in on {label}", about=[bid])
            raise OpError(f"Only a fillet, chamfer, edge profile or screw hole that {label} shows can be baked in",
                          about=[bid])
        row, pre, stack = found[0]
        feats = [f for f in stack if of in feature_ops(f)]
        if stack[:len(feats)] != feats:
            tip = c.Tip
            before = tip.Shape.Volume
            refusal = (f"{feats[0].Label} is on an edge or face a later step of {label} makes: "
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
                    held.append(dict(body=body, feat=feat, label=feat.Label, specs=specs,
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
    def fillet_room(shape, edge):
        """How far across the faces beside `edge` reach, the narrowest of them (mm), or None for curved faces."""
        widths = []
        p0, p1 = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
        along = p1 - p0
        if along.Length < TOL:
            return None
        along.normalize()
        for f in shape.ancestorsOfType(edge, Part.Face):
            if f.Surface.TypeId != "Part::GeomPlane":
                continue
            across = f.normalAt(0, 0).cross(along)
            if across.Length < TOL:
                continue
            across.normalize()
            spans = [(v.Point - p0).dot(across) for v in f.Vertexes]
            widths.append(max(spans) - min(spans))
        return min(widths) if widths else None

    def fillet_refusal(self, shape, names, radius, label):
        """Why FreeCAD can't round these edges at this radius, in words (I71's way: the limit, then the room)."""
        alone = []
        for name in names:
            edge = shape.getElement(name)
            try:
                if not shape.makeFillet(radius, [edge]).isValid():
                    alone.append(edge)
            except Exception:       # OCC's StdFail_NotDone: no rounding at this radius
                alone.append(edge)
        if not alone:
            return (f"can't round these {len(names)} edges of {label} together at {_mm(radius)} mm: "
                    "their roundings run into each other; try a smaller radius")
        rooms = [r for r in (self.fillet_room(shape, e) for e in alone) if r is not None]
        many = len(alone) > 1
        what = f"{len(alone)} edges" if many else "an edge"
        why = (f": the face beside {'them' if many else 'it'} is only {_mm(min(rooms))} mm across" if rooms
               else ": the faces beside it are too small")
        return f"can't round {what} of {label} at {_mm(radius)} mm{why}"

    def op_fillet(self, op):
        """Round the target edges at `radius` (T108, I94): one PartDesign::Fillet per board, edges found by
        geometry at every rebuild (A03); a radius FreeCAD can't make rejects the op, saying which and why."""
        if self._is_stopped(op):
            return self._apply_stopped(op, is_chamfer=False)
        radius = float(op["radius"])
        targets = op["targets"]
        if not targets:
            raise OpError("no edges to round")
        by_body = {}
        for ref in targets:
            by_body.setdefault(ref["body"], []).append(ref)
        changed = []
        for bid, refs in by_body.items():
            board = self.body(bid)
            label = board_label(bid)
            if self.goes_outside(op, board) == "stack":
                changed += self.stack_dressup(op, board, refs, lambda solid, name: (radius, radius),
                                              lambda solid, names: self._fillet_misfit(solid, names, radius, label),
                                              fillet_label(radius))
                continue
            with self.edit_site(op, board, label) as (c, fr):
                self._fillet_board(op, c, fr, bid, refs, label, radius)
            self.note_edited(changed, op, bid, c, board)
        return changed

    def _fillet_misfit(self, shape, names, radius, label):
        """Why these edges can't take this radius, or "" when they can."""
        try:
            ok = shape.makeFillet(radius, [shape.getElement(n) for n in names]).isValid()
        except Exception:       # OCC's StdFail_NotDone: no rounding at this radius
            ok = False
        return "" if ok else self.fillet_refusal(shape, names, radius, label)

    def _fillet_board(self, op, c, fr, bid, refs, label, radius):
        """Round `refs` on Body `c`: resize the fillet that has exactly these edges, else add one."""
        tip = c.Tip
        hits, fresh = self._find_existing_dressups(c, refs, fr)
        if not fresh and len(hits) == 1:
            feat, pairs = next(iter(hits.items()))
            if feat.TypeId == "PartDesign::Fillet" and len({en for en, _ in pairs}) == len(feat.Base[1]):
                bshape = feat.Base[0].Shape
                bnames = list(feat.Base[1])
                if why := self._fillet_misfit(bshape, bnames, radius, label):
                    raise OpError(why, about=[bid])
                held = self.hold_blind_holes(c, feat)       # blind holes on this fillet's face follow it (H632)
                feat.Radius = radius
                feat.Label = fillet_label(radius)
                self.doc.recompute()
                if not feat.isValid() or c.Tip is None or not c.Tip.isValid() or c.Tip.Shape.isNull() or not c.Tip.Shape.Solids:
                    raise OpError(f"FreeCAD couldn't round {label}'s edges at {_mm(radius)} mm", about=[bid])
                self.move_blind_holes(held, feat, label, bid)
                return
        if hits:
            self._release_existing_edges(c, hits, label, bid)
        with self.under_holes(c, bid) as holes:     # a new fillet goes in under the screw holes (T415)
            tip = c.Tip
            shape = tip.Shape
            try:
                names = self.fillet_edges(shape, refs, fr, allow_middle=bool(hits))
            except OpError as e:
                raise self.hole_edge_refusal(c, holes, refs, fr, bool(hits)) or e
            if why := self._fillet_misfit(shape, names, radius, label):
                raise OpError(why, about=[bid])
            f = c.newObject("PartDesign::Fillet", "Fillet")
            f.Label = fillet_label(radius)
            f.Base = (tip, names)
            f.Radius = radius
            add_props(f, SSOp=op["id"], SSOps=op["id"])
            self.set_tip(c, f)
            self.doc.recompute()
            if not f.isValid() or f.Shape.isNull() or not f.Shape.Solids:
                raise OpError(f"FreeCAD couldn't round {label}'s edges at {_mm(radius)} mm", about=[bid])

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
            if f.Surface.TypeId != "Part::GeomPlane":
                return None
            n = f.normalAt(0, 0)            # Part's normalAt already points out of the solid
            into = n.cross(along)
            into.normalize()
            if (f.CenterOfMass - p0).dot(into) < 0:
                into = into * -1
            out.append({"normal": n, "into": into, "face": f})
        out.sort(key=lambda d: tuple(round(x, 6) for x in (d["normal"].z, d["normal"].y, d["normal"].x)), reverse=True)
        return out

    @staticmethod
    def chamfer_second(size, size2, angle, faces):
        """The distance on the face that isn't the reference one."""
        if size2 is not None:
            return size2
        if angle is None:
            return size
        turn = math.acos(max(-1.0, min(1.0, faces[0]["normal"].dot(faces[1]["normal"]))))
        alpha = math.pi - turn                  # the angle inside the board between the faces
        return size * math.sin(math.radians(angle)) / math.sin(alpha + math.radians(angle))

    def chamfer_groups(self, shape, names, flip):
        """Edge names split by the FlipDirection each needs for `size` to land on the reference face (flipped
        by `flip`): FreeCAD measures from whichever face its own order puts first, which differs from edge to
        edge, so each edge is tried with a tiny two-distance chamfer and the side its first distance lands on is
        compared with the reference face. Returns {False: [names], True: [names]} (empty groups left out)."""
        groups = {}
        for name in names:
            edge = shape.getElement(name)
            faces = self.chamfer_faces(shape, edge)
            need = False
            if faces:
                mid = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
                want = faces[1 if flip else 0]["into"]
                try:
                    probe = shape.makeChamfer(0.01, 0.02, [edge])
                    lands = probe.distToShape(Part.Vertex(mid + want * 0.01))[0] < 1e-5
                except Exception:       # the probe itself failed: leave it to the real chamfer to say why
                    lands = True
                need = not lands
            groups.setdefault(need, []).append(name)
        return groups

    @staticmethod
    def _chamfer_shape(shape, edges, size, other):
        try:
            cut = shape.makeChamfer(size, edges) if other is None else shape.makeChamfer(size, other, edges)
            if not cut.isNull() and cut.isValid() and cut.Solids:
                return cut
        except Exception:
            pass
        return None

    def chamfer_refusal(self, shape, names, size, other, label):
        """Find a smaller cut FreeCAD will make, keeping the two distances in proportion."""
        edges = [shape.getElement(name) for name in names]
        text = f"{_mm(size)} mm" if other is None or abs(size - other) < 1e-9 else f"{_mm(size)} and {_mm(other)} mm"
        curved = len(edges) == 1 and not is_line(edges[0])
        what = ("this curved edge" if curved else "this edge") if len(edges) == 1 else f"these {len(edges)} edges together"
        message = f"Can't chamfer {what} on {label} at {text}."
        # Keep the search on the displayed 0.01-mm grid. Try several scales before giving
        # up: a curved corner can fail at tiny distances as well as at the requested size.
        def fits(distance):
            second = distance * other / size if other is not None else None
            return self._chamfer_shape(shape, edges, distance, second) is not None

        high = math.ceil(size * 100)
        low = next((n for n in (high // 2, high // 4, high // 8, high // 16, 1)
                    if 0 < n < high and fits(n / 100)), 0)
        if not low:
            if size <= 0.001 or not fits(0.001):
                return f"{message} FreeCAD found no size that fits, even down to 0.001 mm."
            trial = "0.001 mm"
            if other is not None and abs(size - other) >= 1e-9:
                trial += f" and {0.001 * other / size:.4g} mm"
            return f"{message} The largest size FreeCAD found that fits is {trial}."
        while high - low > 1:
            mid = (low + high) // 2
            if fits(mid / 100):
                low = mid
            else:
                high = mid
        distance = low / 100
        trial = f"{_mm(distance)} mm"
        if other is not None and abs(size - other) >= 1e-9:
            trial += f" and {distance * other / size:.4g} mm"
        return f"{message} The largest size FreeCAD found that fits is {trial}."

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

    def _chamfer_to_point(self, op):
        if len(op["targets"]) != 1:
            raise OpError("Pick one straight edge to chamfer to a point")
        ref = op["targets"][0]
        bid = ref["body"]
        board = self.body(bid)
        self._refuse_on_stack(op, board, "chamfer to a point")
        with self.edit_site(op, board, board_label(bid)) as (body, frame), self.under_holes(body, bid) as holes:
            base = body.Tip
            shape = base.Shape
            try:
                name = self.fillet_edges(shape, [ref], frame)[0]
            except OpError as e:
                raise self.hole_edge_refusal(body, holes, [ref], frame) or e
            edge = shape.getElement(name)
            faces = self.chamfer_faces(shape, edge)
            if not faces or faces[0]["into"].dot(faces[1]["normal"]) >= -TOL:
                raise OpError("A chamfer to a point needs a straight outside edge between two flat faces", about=[bid])
            start, end = [v.Point for v in edge.Vertexes]
            length = (end - start).Length
            along = (end - start) / length
            width = min(self._chamfer_full_width(f["face"], start, along, length, f["into"]) for f in faces)
            if width <= EDGE_TOL:
                raise OpError("A chamfer to a point needs flat faces with straight, parallel borders along the edge", about=[bid])

            a, b = [f["into"] * width for f in faces]
            volume = a.cross(b).Length * length * 0.5

            def full_cut(cut):
                return (cut is not None and not cut.isNull() and cut.isValid() and len(cut.Solids) == len(shape.Solids)
                        and math.isclose(shape.Volume - cut.Volume, volume, rel_tol=1e-6, abs_tol=1e-5))

            label = "Chamfer to a point"
            if full_cut(self._chamfer_shape(shape, [edge], width, None)):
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
                sketch = body.newObject("Sketcher::SketchObject", "Sketch")
                sketch.Label = "Chamfer triangle"
                rotation = App.Rotation(App.Vector(0, 0, 1), -along)
                sketch.Placement = App.Placement(start, rotation)
                inv = rotation.inverted()
                points = [App.Vector(0, 0, 0)]
                for setback in (a, b):
                    p = inv.multVec(setback)
                    points.append(App.Vector(p.x, p.y, 0))
                sketch.addGeometry([Part.LineSegment(points[i], points[(i + 1) % 3]) for i in range(3)], False)
                sketch.addConstraint([Sketcher.Constraint("Coincident", i, 2, (i + 1) % 3, 1) for i in range(3)])
                feat = self.pd_pocket(body, sketch, length, label, oid=op["id"], after_pattern=True)
                add_props(feat, SSChamferToPoint=True)
                self.doc.recompute()
            if not feat.isValid() or not full_cut(feat.Shape):
                raise OpError(f"FreeCAD couldn't cut the full width along this edge of {board_label(bid)}", about=[bid])
        changed = []
        self.note_edited(changed, op, bid, body, board)
        return changed

    def _refuse_on_stack(self, op, board, what):
        """These cuts are PartDesign Pockets, which can't reach one copy of a component (A57): say how to make them."""
        if self.goes_outside(op, board) == "stack":
            raise OpError(f"A {what} can't go on one copy of a group from outside: double-click into the group to cut "
                          f"every copy, or Make unique to cut this one", about=[board.BodyId])

    @staticmethod
    def _set_chamfer(feat, size, size2, angle, flip):
        """Set a PartDesign::Chamfer's kind, distances, side and label."""
        if size2 is not None:
            feat.ChamferType = "Two distances"
            feat.Size, feat.Size2 = size, size2
        elif angle is not None:
            feat.ChamferType = "Distance and Angle"
            feat.Size, feat.Angle = size, angle
        else:
            feat.ChamferType = "Equal distance"
            feat.Size = size
        feat.FlipDirection = flip
        feat.Label = chamfer_label(size, size2, angle)

    def _chamfer_other(self, shape, names, size, size2, angle):
        """The chamfer's second distance along the first edge's other face; None for an equal chamfer."""
        if size2 is None and angle is None:
            return None
        faces = self.chamfer_faces(shape, shape.getElement(names[0]))
        return self.chamfer_second(size, size2, angle, faces) if faces else (size if size2 is None else size2)

    def op_chamfer(self, op):
        """Chamfer the target edges (H356, I98): one PartDesign::Chamfer per board (two when the edges need
        opposite FlipDirection), edges found by geometry at every rebuild (A03); distances FreeCAD can't make
        reject the op, saying which and why."""
        kind = op.get("kind", "equal")
        if kind == "point":
            return self._chamfer_to_point(op)
        if self._is_stopped(op):
            return self._apply_stopped(op, is_chamfer=True)
        if "size" not in op:
            raise OpError("a chamfer needs a distance")
        size = float(op["size"])
        second = op.get("size2")
        flip = bool(op.get("flip", False))
        if kind not in ("equal", "distances", "angle"):
            raise OpError(f"unknown chamfer kind {kind}")
        if kind != "equal" and second is None:
            raise OpError(f"a chamfer of kind {kind} needs size2")
        size2 = float(second) if kind == "distances" else None
        angle = float(second) if kind == "angle" else None
        if angle is not None and not 0.0 < angle < 90.0:
            raise OpError("a chamfer's angle must be between 0 and 90 degrees")
        targets = op["targets"]
        if not targets:
            raise OpError("no edges to chamfer")
        by_body = {}
        for ref in targets:
            by_body.setdefault(ref["body"], []).append(ref)
        changed = []
        for bid, refs in by_body.items():
            board = self.body(bid)
            label = board_label(bid)
            if self.goes_outside(op, board) == "stack":
                def setbacks(solid, name):
                    other = self._chamfer_other(solid, [name], size, size2, angle)
                    pair = (size, size if other is None else other)
                    return pair[::-1] if True in self.chamfer_groups(solid, [name], flip) else pair

                def misfit(solid, names):
                    other = self._chamfer_other(solid, names, size, size2, angle)
                    cut = self._chamfer_shape(solid, [solid.getElement(n) for n in names], size, other)
                    return "" if cut is not None else self.chamfer_refusal(solid, names, size, other, label)
                changed += self.stack_dressup(op, board, refs, setbacks, misfit, chamfer_label(size, size2, angle))
                continue
            with self.edit_site(op, board, label) as (c, fr):
                self._chamfer_board(op, c, fr, bid, refs, label, size, size2, angle, flip)
            self.note_edited(changed, op, bid, c, board)
        return changed

    def _chamfer_board(self, op, c, fr, bid, refs, label, size, size2, angle, flip):
        """Chamfer `refs` on Body `c`: resize the chamfer that has exactly these edges, else add one."""
        tip = c.Tip
        hits, fresh = self._find_existing_dressups(c, refs, fr)
        if not fresh and len(hits) == 1:
            feat, pairs = next(iter(hits.items()))
            if feat.TypeId == "PartDesign::Chamfer" and len({en for en, _ in pairs}) == len(feat.Base[1]):
                bshape = feat.Base[0].Shape
                bnames = list(feat.Base[1])
                groups = self.chamfer_groups(bshape, bnames, flip) if (size2 is not None or angle is not None) else {False: bnames}
                if len(groups) == 1:
                    need = next(iter(groups))
                    other = self._chamfer_other(bshape, bnames, size, size2, angle)
                    if self._chamfer_shape(bshape, [bshape.getElement(n) for n in bnames], size, other) is None:
                        raise OpError(self.chamfer_refusal(bshape, bnames, size, other, label), about=[bid])
                    held = self.hold_blind_holes(c, feat)   # blind holes on this chamfer's face follow it (H632)
                    self._set_chamfer(feat, size, size2, angle, need)
                    self.doc.recompute()
                    if not feat.isValid() or c.Tip is None or not c.Tip.isValid() or c.Tip.Shape.isNull() or not c.Tip.Shape.Solids:
                        raise OpError(self.chamfer_refusal(bshape, bnames, size, other, label), about=[bid])
                    self.move_blind_holes(held, feat, label, bid)
                    return
        if hits:
            self._release_existing_edges(c, hits, label, bid)
        with self.under_holes(c, bid) as holes:     # a new chamfer goes in under the screw holes (T415)
            tip = c.Tip
            shape = tip.Shape
            try:
                names = self.fillet_edges(shape, refs, fr, allow_middle=bool(hits))
            except OpError as e:
                raise self.hole_edge_refusal(c, holes, refs, fr, bool(hits)) or e
            groups = self.chamfer_groups(shape, names, flip) if (size2 is not None or angle is not None) else {False: names}
            other = self._chamfer_other(shape, names, size, size2, angle)
            if self._chamfer_shape(shape, [shape.getElement(n) for n in names], size, other) is None:
                raise OpError(self.chamfer_refusal(shape, names, size, other, label), about=[bid])
            for need, group in sorted(groups.items()):
                base = c.Tip
                if base is not tip:        # the second group: its edges were trimmed by the first, find them by their middles
                    group = self.chamfer_by_middle(base.Shape, [r for r in refs if self.fillet_edges(shape, [r], fr, allow_middle=bool(hits))[0] in group], fr)
                f = c.newObject("PartDesign::Chamfer", "Chamfer")
                f.Base = (base, group)
                self._set_chamfer(f, size, size2, angle, need)
                add_props(f, SSOp=op["id"], SSOps=op["id"])
                self.set_tip(c, f)
                self.doc.recompute()
                if not f.isValid() or f.Shape.isNull() or not f.Shape.Solids:
                    raise OpError(self.chamfer_refusal(shape, names, size, other, label), about=[bid])

    @staticmethod
    def chamfer_by_middle(shape, refs, fr):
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
                raise OpError("an edge to chamfer isn't there any more", about=[ref["body"]])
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
        return any(f.Surface.TypeId == "Part::GeomPlane" and f.normalAt(0, 0).dot(fr.dir(normal)) > 0.999
                   and f.distToShape(vertex)[0] <= EDGE_TOL for f in shape.Faces)

    def _stop_offset_from_face(self, face_ref, fr, start, along, length, label, bid):
        if face_ref["body"] == bid:
            raise OpError("a stop must meet another board", about=[bid])
        target, face, wanted = self.resolve_face(face_ref)
        u0, u1, v0, v1 = face.ParameterRange
        n_world = face.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        if n_world.dot(wanted) < 0:
            n_world = n_world * -1
        fp = fr.pt(face.Surface.Position)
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
    def _make_stopped_sketch(body, origin, along, label, *, chamfer=True, a=None, b=None,
                             radius=None, n0=None):
        sketch = body.newObject("Sketcher::SketchObject", "Sketch")
        sketch.Label = label
        rotation = App.Rotation(App.Vector(0, 0, 1), -along)
        sketch.Placement = App.Placement(origin, rotation)
        inv = rotation.inverted()
        if chamfer:
            pa = inv.multVec(a)
            pb = inv.multVec(b)
            pts = [App.Vector(0, 0, 0), App.Vector(pa.x, pa.y, 0), App.Vector(pb.x, pb.y, 0)]
            sketch.addGeometry([Part.LineSegment(pts[i], pts[(i + 1) % 3]) for i in range(3)], False)
            sketch.addConstraint([Sketcher.Constraint("Coincident", i, 2, (i + 1) % 3, 1) for i in range(3)])
        else:
            c = a - n0 * radius
            vc = inv.multVec(c)
            vc.z = 0.0
            vp0 = inv.multVec(a)
            vp0.z = 0.0
            vp1 = inv.multVec(b)
            vp1.z = 0.0
            if (vc - vp0).Length < TOL or (vc - vp1).Length < TOL:
                raise OpError("cannot build a stopped fillet profile on that corner")
            # Build the arc CCW around the sketch's +Z normal so PlaneGCS keeps StartPoint/EndPoint in order
            # (Part.Arc with CW points gets twisted by Sketcher's Coincident solver).
            ang0 = math.atan2(vp0.y - vc.y, vp0.x - vc.x)
            ang1 = math.atan2(vp1.y - vc.y, vp1.x - vc.x)
            diff = (ang1 - ang0) % (2 * math.pi)
            if diff > math.pi:
                vp0, vp1 = vp1, vp0
                ang0 = ang1
                diff = (2 * math.pi) - diff
            p0 = App.Vector(0, 0, 0)
            arc = Part.ArcOfCircle(Part.Circle(vc, App.Vector(0, 0, 1), radius), ang0, ang0 + diff)
            sketch.addGeometry([
                Part.LineSegment(p0, vp0),
                arc,
                Part.LineSegment(vp1, p0),
            ], False)
            sketch.addConstraint([Sketcher.Constraint("Coincident", i, 2, (i + 1) % 3, 1) for i in range(3)])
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

    def _apply_stopped(self, op, is_chamfer):
        """Build a stopped chamfer or fillet as an editable native PartDesign::Pocket along a straight edge
        between two flat faces (H717, T497). Changing Sketch.Placement.Base or Pocket.Length in Properties edits
        the stop point and length directly."""
        targets = op["targets"]
        if len(targets) != 1:
            raise OpError(f"Pick one straight edge for a stopped {'chamfer' if is_chamfer else 'fillet'}")
        ref = targets[0]
        bid = ref["body"]
        board = self.body(bid)
        label = board_label(bid)
        self._refuse_on_stack(op, board, f"stopped {'chamfer' if is_chamfer else 'fillet'}")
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
            edge = edge_shape.getElement(name)
            faces = self.chamfer_faces(edge_shape, edge)
            if not faces or faces[0]["into"].dot(faces[1]["normal"]) >= -TOL:
                what = "chamfer" if is_chamfer else "fillet"
                raise OpError(f"A stopped {what} needs a straight outside edge between two flat faces", about=[bid])

            start, along, edge_len, s0, s1 = self._resolve_stopped_range(op, edge, fr, label, bid)
            cut_len = s1 - s0
            vol_before = shape.Volume

            if is_chamfer:
                kind = op.get("kind", "equal")
                if "size" not in op:
                    raise OpError("a chamfer needs a distance", about=[bid])
                size = float(op["size"])
                second = op.get("size2")
                flip = bool(op.get("flip", False))
                if kind not in ("equal", "distances", "angle"):
                    raise OpError(f"unknown chamfer kind {kind}", about=[bid])
                if kind != "equal" and second is None:
                    raise OpError(f"a chamfer of kind {kind} needs size2", about=[bid])
                size2 = float(second) if kind == "distances" else None
                angle = float(second) if kind == "angle" else None
                if angle is not None and not 0.0 < angle < 90.0:
                    raise OpError("a chamfer's angle must be between 0 and 90 degrees", about=[bid])
                other = self.chamfer_second(size, size2, angle, faces)
                d0, d1 = (other, size) if flip else (size, other)
                a = faces[0]["into"] * d0
                b = faces[1]["into"] * d1
                feat_label = f"Stopped {chamfer_label(size, size2, angle).lower()}"
                sketch = self._make_stopped_sketch(body, start + along * s0, along, "Stopped chamfer profile",
                                                   chamfer=True, a=a, b=b)
            else:
                radius = float(op["radius"])
                turn = math.acos(max(-1.0, min(1.0, faces[0]["normal"].dot(faces[1]["normal"]))))
                setback = radius * math.tan(turn * 0.5)
                a = faces[0]["into"] * setback
                b = faces[1]["into"] * setback
                feat_label = f"Stopped {fillet_label(radius).lower()}"
                sketch = self._make_stopped_sketch(body, start + along * s0, along, "Stopped fillet profile",
                                                   chamfer=False, a=a, b=b, radius=radius, n0=faces[0]["normal"])

            for offset, face in zip((a, b), faces):
                width = max((v.Point - start).dot(face["into"]) for v in face["face"].Vertexes)
                if offset.Length >= width - EDGE_TOL:
                    raise OpError(f"the cut is wider than the face beside the edge of {label}", about=[bid])
            feat = self.pd_pocket(body, sketch, cut_len, feat_label, oid=op["id"], after_pattern=True)
            add_props(
                feat,
                SSStopped=True,
                SSStopKind="chamfer" if is_chamfer else "fillet",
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
                what = "chamfer" if is_chamfer else "fillet"
                raise OpError(f"FreeCAD couldn't cut the stopped {what} on {label}", about=[bid])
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

    def _live_stop(self, saved, boards, fr, origin, along, length):
        import plane_fit
        ref = json.loads(saved)
        target = boards.get(ref["body"])
        if target is None:
            return None
        point, normal = plane_fit._frame_to_world(
            plane_fit._target_frame(target), vec(ref["point"]), vec(ref["normal"]))
        faces = [(p, n) for p, n in plane_fit.planar_faces(target) if n.dot(normal) > 0.999]
        if not faces:
            return None
        p, n = min(faces, key=lambda item: abs((item[0] - point).dot(item[1])))
        local_normal = fr.dir(n)
        denom = along.dot(local_normal)
        if abs(denom) < 1e-6:
            return None
        distance = (fr.pt(p) - origin).dot(local_normal) / denom
        if not -EDGE_TOL <= distance <= length + EDGE_TOL:
            return None
        # A face that has moved sideways off the edge is no longer a stop.
        world_hit, _ = plane_fit._frame_to_world(fr, origin + along * distance, local_normal)
        if not any(f.Surface.TypeId == "Part::GeomPlane" and f.normalAt(0, 0).dot(n) > 0.999 and
                   f.distToShape(Part.Vertex(world_hit))[0] <= EDGE_TOL
                   for f in self.world_shape(target).Faces) and not self._on_original_stop(target, world_hit, n):
            return None
        return max(0.0, min(length, distance))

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
                            (sketch.Geometry[0].EndPoint, sketch.Geometry[2].StartPoint)]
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

    def refresh_stopped_edges(self):
        """Update tied stops and their joint cutters after linked boards change. A broken tie freezes at its last usable length."""
        changed = []
        pockets = [p for p in self.doc.findObjects(Type="PartDesign::Pocket")
                   if getattr(p, "SSStopped", False) and (p.SSStopStartFace or p.SSStopEndFace)]
        mitres = {m.SSMitre: m for m in self.doc.findObjects(Type="PartDesign::Boolean")
                  if getattr(m, "SSMitre", "")}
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
            for i, prop in enumerate(("SSStopStartFace", "SSStopEndFace")):
                saved = getattr(pocket, prop)
                if not saved:
                    continue
                distance = self._live_stop(saved, boards, fr, origin, along, pocket.SSStopEdgeLength)
                if distance is None:
                    setattr(pocket, prop, "")
                else:
                    offsets[i] = distance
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
        The two straight legs border the slope or arc in _make_stopped_sketch."""
        from plane_fit import _frame_to_world
        sketch = pocket.Profile[0]

        def world_axis(v):
            return _frame_to_world(frame, App.Vector(), sketch.Placement.Rotation.multVec(v))[1]

        legs = [world_axis(sketch.Geometry[0].EndPoint), world_axis(sketch.Geometry[2].StartPoint)]
        width, depth = sorted(legs, key=lambda v: v.dot(across), reverse=True)
        if width.dot(across) < 1 - 1e-8 or abs(depth.dot(across)) > 1e-6:
            return None
        x = destination.dir(world_axis(App.Vector(1, 0, 0)))
        y = destination.dir(world_axis(App.Vector(0, 1, 0)))
        return _MitreProfile(sketch, App.Rotation(x, y, x.cross(y), "XYZ"), destination.dir(along), depth)

    def _refresh_mitres(self, pockets, boards, existing, changed):
        """Intersect the two cutters beyond their stops. Only the through
        board contains that intersection. Link sketches, never the other Body's Tip."""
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
                    cut = existing.pop(key, None)
                    if cut is None:
                        self._make_mitre(body, origin, (a, b), key, bid, other, q.SSStopKind)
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
