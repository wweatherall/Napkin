"""Saved, editable straight drawings and polygon profiles (T82).

Auto-discovered `LineActions`: each segment is a Block-constrained Sketcher line tagged `SSLineId` in `Lines`.
A simple closed outline also makes a `Part::Feature` profile (`RectId`, `SSRole=line-profile`). Region pushes
(`region_face`, `ground_region_sheet`, `native_region`) extrude straight cells directly or slice curved faces/sheets
(`is_ground=True` rejects unclosed loops touching the sheet's outer wire).
Entry points: op_line, project_to_plane, polygon_face, region_face, ground_region_sheet, native_region."""
import math
import FreeCAD as App
import Part
import Sketcher
from common import OpError, PICK_TOL, SNAP_GAP, TOL, V, add_props, is_line, rotation_from, unit, vec
from guide import JOURNAL_ONLY_OPS
from op_contracts import op_refs

CURVED_PICK_TOL = 1.0   # mm: how far off a tangent plane a later point of a run may come


def divided_pull_rect(op):
    """The profile RectId when `op` pulls one area of a divided shape (rect/circle/polygon + region), else ''."""
    if not isinstance(op, dict) or op.get("type") not in ("push_pull", "new_board"):
        return ""
    tgt = op.get("target")
    if isinstance(tgt, dict) and tgt.get("rect") and "region" in tgt:
        return str(tgt["rect"])
    return ""


def _boxes_overlap(a, b, pad):
    return (a.XMin - pad <= b.XMax and b.XMin <= a.XMax + pad
            and a.YMin - pad <= b.YMax and b.YMin <= a.YMax + pad
            and a.ZMin - pad <= b.ZMax and b.ZMin <= a.ZMax + pad)


CONTRACT = {
    "type": "line",
    "fields": {
        "plane": {"required": True, "kind": "Plane"},
        "face_point": {"required": False, "kind": "[number, number, number]", "unit": "length", "movement": "Point"},
        "end": {"required": True, "kind": "[number, number, number]", "unit": "length", "movement": "Point"},
        "outline": {"required": False, "kind": "[[number, number, number]]", "unit": "length", "movement": "[Point]"},
        "snap_start": {"required": False, "kind": "bool", "default": False, "viewport_only": True},
        "snap_end": {"required": False, "kind": "bool", "default": False, "viewport_only": True},
    },
    "refers_to": ["plane.on.body"],
    "creates": ["id"],
    "tool": "viewport/tools/line_tool.gd",
}


class LineActions:
    def polygon_face(self, points, normal):
        pts = [vec(p) for p in points]
        if len(pts) < 3 or any(not math.isfinite(c) for p in pts for c in p):
            raise OpError("outline needs at least three finite points")
        n = unit(normal)
        if any(abs((p - pts[0]).dot(n)) > TOL for p in pts):
            raise OpError("outline points must lie on the drawing plane")
        pts = [p - n * (p - pts[0]).dot(n) for p in pts]
        face = Part.Face(Part.makePolygon(pts + [pts[0]]))
        if not face.isValid() or face.Area < TOL * TOL:
            raise OpError("outline must enclose a simple face")
        if face.normalAt(0, 0).dot(n) < 0: face.reverse()
        return face

    def region_face(self, spec):
        n = unit(vec(spec["normal"]))
        outer = self.polygon_face(spec["outline"], n)
        result = outer
        for points in spec.get("holes", []):
            hole = self.polygon_face(points, n)
            if abs((hole.CenterOfMass - outer.CenterOfMass).dot(n)) > TOL:
                raise OpError("region holes must lie on the outline plane")
            if abs(outer.common(hole).Area - hole.Area) > TOL:
                raise OpError("region hole leaves its outline")
            result = result.cut(hole)
        if len(result.Faces) != 1 or result.Area < TOL * TOL or not result.isValid():
            raise OpError("region must enclose one valid face")
        face = result.Faces[0]
        if face.normalAt(0, 0).dot(n) < 0: face.reverse()
        return face, n

    def ground_region_sheet(self, predicted, normal, drawings):
        """Planar bounding sheet on the region's plane, padded past predicted and drawings."""
        n = unit(normal)
        ref = V(1, 0, 0) if abs(n.x) < 0.9 else V(0, 1, 0)
        ex = unit(ref - n * ref.dot(n))
        ey = n.cross(ex)
        anchor = predicted.Vertexes[0].Point
        boxes = [predicted.BoundBox, *(e.BoundBox for e in drawings)]
        u_lo = v_lo = math.inf
        u_hi = v_hi = -math.inf
        for bb in boxes:
            for x in (bb.XMin, bb.XMax):
                for y in (bb.YMin, bb.YMax):
                    for z in (bb.ZMin, bb.ZMax):
                        d = V(x, y, z) - anchor
                        u, v = d.dot(ex), d.dot(ey)
                        u_lo, u_hi = min(u_lo, u), max(u_hi, u)
                        v_lo, v_hi = min(v_lo, v), max(v_hi, v)
        pad = max(20.0, math.hypot(u_hi - u_lo, v_hi - v_lo) * 0.5)
        u0, u1 = u_lo - pad, u_hi + pad
        v0, v1 = v_lo - pad, v_hi + pad
        corners = [
            anchor + ex * u0 + ey * v0,
            anchor + ex * u1 + ey * v0,
            anchor + ex * u1 + ey * v1,
            anchor + ex * u0 + ey * v1,
        ]
        sheet = Part.Face(Part.makePolygon(corners + [corners[0]]))
        if sheet.normalAt(0, 0).dot(n) < 0:
            sheet.reverse()
        return sheet

    @staticmethod
    def _onto_drawings(face, drawings, tol=1e-3):
        """The window's outline in single precision sits a few micrometres off the exact curves it was sampled from, and
        a boolean with the slice of a periodic B-spline then comes out empty (H807). Put each corner of a one-wire
        outline that is within `tol` of a drawing exactly on it."""
        if len(face.Wires) != 1:
            return face
        moved = False
        points = []
        for vertex in face.OuterWire.OrderedVertexes:
            point = vertex.Point
            for edge in drawings:
                dist, found, _ = Part.Vertex(point).distToShape(edge)
                if 1e-9 < dist < tol:
                    point, moved = found[0][1], True
                    break
            points.append(point)
        if not moved:
            return face
        return Part.Face(Part.makePolygon(points + [points[0]]))

    def _reaching(self, edge, source, drawings):
        """A drawn arc or curve with each end that stops within SNAP_GAP of the face's edge, or else of another drawing,
        put on it. The window has already found the area closed, on outlines made of short straight pieces; the true
        curves can sit that far off (H893). A line needs none of this: native_region makes it longer."""
        def met(point):
            for near in (source.Edges, [e for e in drawings if e is not edge]):
                if near:
                    dist, found, _ = Part.Vertex(point).distToShape(Part.Compound(near))
                    if dist < SNAP_GAP:
                        return found[0][1]
            return point
        return self.re_end_edge(edge, met(edge.valueAt(edge.FirstParameter)), met(edge.valueAt(edge.LastParameter)))

    def native_region(self, source, predicted, spec, is_ground=False):
        """Refine the selected tessellated cell against native curved boundaries and drawings."""
        ids = set(spec.get("lines", []))
        drawings = [edge for obj in self.doc.Objects
                    if getattr(obj, "SSLineId", "") in ids or getattr(obj, "RectId", "") in ids
                    for edge in Part.getShape(obj).Edges]
        if not drawings or all(is_line(e) for e in [*source.Edges, *drawings]):
            return predicted
        # The window's outline comes in single precision (304.79998779 for 304.8): a hair off the face, its
        # common with every slice is empty. Within the geometry tolerance, put it on the face.
        n = unit(vec(spec["normal"]))
        off = (predicted.Vertexes[0].Point - source.Vertexes[0].Point).dot(n)
        if 0 < abs(off) <= TOL:
            predicted = predicted.copy()
            predicted.translate(n * -off)
        if not is_ground:
            drawings = [e if is_line(e) or e.isClosed() else self._reaching(e, source, drawings) for e in drawings]
        predicted = self._onto_drawings(predicted, drawings)
        from BOPTools.SplitAPI import slice
        tools = []
        span = source.BoundBox.DiagonalLength * 2 + 1
        for edge in drawings:
            if not is_line(edge):
                tools.append(edge)
                continue
            a, b = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
            direction = unit(b - a)
            tools.append(Part.makeLine(a - direction * span, b + direction * span))
        pieces = slice(source, tools, "Split", TOL).Faces
        chosen = [f for f in pieces if f.common(predicted).Area > f.Area * 0.5]
        if not chosen:
            raise OpError("Couldn't close that area on this face: make sure each line, arc or curve reaches the edge or closes the loop")
        result = chosen[0]
        for f in chosen[1:]: result = result.fuse(f)
        result = result.removeSplitter()
        if is_ground and any(source.OuterWire.distToShape(e)[0] < TOL for e in result.Edges):
            raise OpError("Those drawings don't form a closed loop: join the open ends before pulling")
        # The existing 0.1 mm export deflection and 64-segment circle preview bound the expected difference.
        discrepancy = result.cut(predicted).Area + predicted.cut(result).Area
        ref = predicted if is_ground else source
        if len(result.Faces) != 1 or discrepancy > max(TOL, ref.Length * 0.2, ref.Area * 0.005):
            raise OpError("That area doesn't match the curved edge: redraw any line, arc or curve whose ends stop short of the edge")
        face = result.Faces[0]
        if face.normalAt(0, 0).dot(vec(spec["normal"])) < 0: face.reverse()
        return face

    def project_to_plane(self, spec, points, error):
        """Resolve `spec` via `plane_from` and project `points` onto its exact plane.

        On a board face (`on`), points from the window's mesh may sit up to `PICK_TOL`
        off the face's exact plane (H350) and are projected onto it; otherwise points
        must lie within `TOL` of the drawing plane.
        """
        origin, x, y, n, on = self.plane_from(spec)
        # On a curved face the window's plane, read from its mesh, tilts a hair from the true one (H806).
        limit = CURVED_PICK_TOL if self._touched is not None else (PICK_TOL + 1e-9) if on else TOL
        projected = []
        for p in points:
            if any(not math.isfinite(c) for c in p):
                raise OpError(error)
            off = (p - origin).dot(n)
            if abs(off) > limit:
                raise OpError(error)
            projected.append(p - n * off)
        return origin, x, y, n, on, projected

    def op_line(self, op):
        plane = op["plane"]
        points = [vec(op["end"])]
        if "face_point" in op:
            if "on" not in plane:
                raise OpError("a line's face point needs a board")
            points.insert(0, vec(plane["on"]["point"]))
            plane = dict(plane, on=dict(plane["on"], point=op["face_point"]))
        origin, x, y, n, on, projected = self.project_to_plane(
            plane, points, "line needs a finite nonzero endpoint on its plane"
        )
        if "face_point" in op:
            origin = projected[0]
        end = projected[-1]
        delta = end - origin
        if delta.Length < TOL:
            raise OpError("line needs a finite nonzero endpoint on its plane")
        sketch = self.doc.addObject("Sketcher::SketchObject", "Line")
        sketch.Label = op["id"]
        sketch.Placement = App.Placement(origin, rotation_from(x, y, n))
        sketch.addGeometry(Part.LineSegment(V(0, 0, 0), V(delta.dot(x), delta.dot(y), 0)), False)
        sketch.addConstraint(Sketcher.Constraint("Block", 0))
        add_props(sketch, SSLineId=op["id"], OnBody=on)
        self.group("Lines", "Lines").addObject(sketch)
        if op.get("outline"):
            # Self-crossing chains remain valid drawings; their bounded cells are found by the viewport.
            try:
                face = self.polygon_face([p - n * (p - origin).dot(n) for p in map(vec, op["outline"])], n)
            except (OpError, Part.OCCError):
                face = None
            if face is not None:
                profile = self.face_feature(face, op["id"] + " outline")
                add_props(profile, RectId=op["id"], OnBody=on, SSRole="line-profile")
                self.group("Rectangles", "Rectangles").addObject(profile)
        self.doc.recompute()
        return []

    @staticmethod
    def _edge_on_compound(edge, compound, wholly=True):
        """Whether `edge` lies wholly on `compound` (wholly=True) or overlaps it on its interior (wholly=False)."""
        if is_line(edge):
            p0, p1 = edge.FirstParameter, edge.LastParameter
            pts = [edge.valueAt(p0 + (p1 - p0) * k / 4.0) for k in range(5)]
        else:
            pts = list(edge.discretize(17))
        if wholly:
            return all(compound.distToShape(Part.Vertex(p))[0] <= TOL for p in pts)
        return any(compound.distToShape(Part.Vertex(p))[0] <= TOL for p in pts[1:-1])

    @staticmethod
    def _unpulled_cells_keeping_lines(unpulled_cells, divided_shape):
        """Which unpulled areas keep the lines bounding them (H897, William 2026-12-28).

        Divided shape (circle/rect/polygon + region): when at most one area is still unpulled, every dividing
        line inside it goes; while two or more areas are still unpulled, the lines bounding any of them stay.
        Loose shape (H804, no outer profile): every remaining closed loose area keeps its lines.
        """
        if divided_shape and len(unpulled_cells) <= 1:
            return []
        return unpulled_cells

    def _plane_loose_lines(self, anchor, n, on):
        """All live, free loose line/arc/curve sketches on `on` (or unattached) coplanar with `(anchor, n)`."""
        plane_objs = []
        for obj in list(self.doc.Objects):
            if not getattr(obj, "SSLineId", ""):
                continue
            line_on = getattr(obj, "OnBody", "")
            if line_on != on and not (on and line_on == ""):
                continue
            if not self._free(obj, set()):
                continue
            sh = self.world_shape(obj)
            if not sh.Edges or not sh.Vertexes:
                continue
            if all(abs((v.Point - anchor).dot(n)) <= TOL for v in sh.Vertexes):
                plane_objs.append((obj, list(sh.Edges)))
        return plane_objs

    def _retire_matching_lines(self, candidates, kept_unpulled, is_protected):
        """Remove candidate sketches not overlapping `kept_unpulled` and not protected by a current or later op."""
        if kept_unpulled:
            keep_boundary = Part.Compound([e for f in kept_unpulled for e in f.Edges])
            to_remove = [obj for obj, edges in candidates
                         if not is_protected(getattr(obj, "SSLineId", ""))
                         and not any(self._edge_on_compound(e, keep_boundary, wholly=False) for e in edges)]
        else:
            to_remove = [obj for obj, _ in candidates if not is_protected(getattr(obj, "SSLineId", ""))]
        for obj in to_remove:
            self._remove_loose_drawing(obj)
        if to_remove:
            self._retired_lines = True
        return bool(to_remove)

    def _is_line_protected_after(self):
        idx = self._op_index
        if idx < 0:
            return lambda _lid: False
        last_named = self._last_named
        return lambda lid: last_named.get(lid, -1) > idx

    def _is_line_protected_at(self, op):
        idx = self._op_index
        if idx >= 0:
            last_named = self._last_named
            return lambda lid: last_named.get(lid, -1) >= idx
        own = set(op_refs(op))
        return own.__contains__

    def retire_pulled_lines(self, world_face, n, on, tgt, is_cut=False):
        """Remove loose line/arc/curve sketches that bound a loose pulled shape and aren't used by another closed shape (T573).
        Divided profiles (`rect` + `region`) keep their lines during the pull and flush on the next non-area-pull action (H897)."""
        if "held" in tgt or ("rect" in tgt and "region" in tgt):
            return
        if not world_face.Vertexes or not world_face.Edges:
            return
        n = unit(n)
        if not on and "rect" not in tgt and "region" in tgt:
            # An outward loop has no support. Its sketches still belong to the original drawing plane.
            ids = set(tgt["region"].get("lines", []))
            owners = {obj.OnBody for obj in self.doc.Objects if getattr(obj, "SSLineId", "") in ids}
            if len(owners) == 1:
                on = owners.pop()
        plane_objs = self._plane_loose_lines(world_face.Vertexes[0].Point, n, on)
        if not plane_objs:
            return
        face_boundary = Part.Compound(world_face.Edges)
        cut_edges = list(world_face.Edges)
        if is_cut and "face" in tgt and "region" in tgt:
            anchor = world_face.Vertexes[0].Point
            for prior in getattr(self, "_prior_ops", ()):
                if prior.get("type") != "push_pull" or float(prior.get("distance", 0) or 0) >= 0:
                    continue
                ptgt = prior.get("target")
                if not isinstance(ptgt, dict) or "face" not in ptgt or "region" not in ptgt:
                    continue
                if ptgt["face"].get("body") != on:
                    continue
                try:
                    pf, pn = self.region_face(ptgt["region"])
                except (OpError, Part.OCCError):
                    continue
                if abs(pn.dot(n)) > 0.9999 and abs((pf.Vertexes[0].Point - anchor).dot(n)) <= TOL:
                    cut_edges.extend(pf.Edges)
        cut_boundary = Part.Compound(cut_edges) if len(cut_edges) > len(world_face.Edges) else face_boundary
        all_edges = [e for _, edges in plane_objs for e in edges]

        def _on_face(e):
            if cut_boundary is not face_boundary:
                if (self._edge_on_compound(e, face_boundary, wholly=False)
                        and self._edge_on_compound(e, cut_boundary, wholly=True)):
                    return True
                if not is_line(e) and not e.isClosed():
                    re = self._reaching(e, world_face, all_edges)
                    return (self._edge_on_compound(re, face_boundary, wholly=False)
                            and self._edge_on_compound(re, cut_boundary, wholly=True))
                return False
            if self._edge_on_compound(e, face_boundary, wholly=True):
                return True
            return (not is_line(e) and not e.isClosed()
                    and self._edge_on_compound(self._reaching(e, world_face, all_edges), face_boundary, wholly=True))

        candidates = [(obj, edges) for obj, edges in plane_objs if all(_on_face(e) for e in edges)]
        if not candidates:
            return
        if "face" in tgt and "region" in tgt:
            all_compound = Part.Compound(all_edges)
            closed_by_drawings = all(
                self._edge_on_compound(be, all_compound, wholly=True) for be in world_face.OuterWire.Edges
            )
            if not closed_by_drawings and not is_cut:
                return
        if len(world_face.Wires) == 1 and len(candidates) == len(plane_objs):
            other_faces = []
        else:
            from BOPTools.SplitAPI import slice
            sheet = self.ground_region_sheet(world_face, n, all_edges)
            pieces = slice(sheet, all_edges, "Split", TOL).Faces
            bounded = [f for f in pieces if all(sheet.OuterWire.distToShape(e)[0] > TOL for e in f.Edges)]
            other_faces = [f for f in bounded if f.common(world_face).Area <= f.Area * 0.5]
        kept = self._unpulled_cells_keeping_lines(other_faces, divided_shape=False)
        self._retire_matching_lines(candidates, kept, self._is_line_protected_after())

    def flush_divided_pulls(self, op, prior_ops):
        """Retire a divided shape's lines on the next action that isn't a pull of another area of the same shape (H897)."""
        last_native = next((p for p in reversed(prior_ops) if p.get("type") not in JOURNAL_ONLY_OPS), None)
        pending_rid = divided_pull_rect(last_native)
        if not pending_rid or divided_pull_rect(op) == pending_rid:
            return False
        pl = self.rect_obj(pending_rid)
        if pl is None:
            return False
        try:
            shape_face, n, on, _, _, _ = self._resolve_push_target({"rect": pending_rid})
        except OpError:
            return False
        if not shape_face.Vertexes or not shape_face.Edges:
            return False
        n = unit(n)
        plane_objs = self._plane_loose_lines(shape_face.Vertexes[0].Point, n, on)
        if not plane_objs:
            return False
        shape_bb = shape_face.BoundBox
        near_objs = [(obj, edges) for obj, edges in plane_objs
                     if any(_boxes_overlap(shape_bb, e.BoundBox, SNAP_GAP + TOL) for e in edges)]
        if not near_objs:
            return False
        live_ids = {getattr(obj, "SSLineId", "") for obj, _ in near_objs}
        last_draw = max((i for i, p in enumerate(prior_ops) if p.get("type") in ("line", "arc", "curve")), default=-1)
        pulled_faces = []
        anchor = shape_face.Vertexes[0].Point
        for idx, p in enumerate(prior_ops):
            if divided_pull_rect(p) != pending_rid:
                continue
            region = p["target"]["region"]
            p_lines = region.get("lines", [])
            if idx <= last_draw and not any(lid in live_ids for lid in p_lines):
                continue
            try:
                pf, _ = self.region_face(region)
            except (OpError, Part.OCCError):
                continue
            off = (pf.Vertexes[0].Point - anchor).dot(n)
            if 0 < abs(off) <= TOL:
                pf = pf.copy()
                pf.translate(n * -off)
            pulled_faces.append(pf)
        if not pulled_faces:
            return False
        all_near_edges = [e for _, edges in near_objs for e in edges]
        reached_objs = [
            (obj, [e if e.isClosed() else self._reaching(e, shape_face, all_near_edges) for e in edges])
            for obj, edges in near_objs
        ]
        tools = [e for _, edges in reached_objs for e in edges]
        from BOPTools.SplitAPI import slice
        cells = list(slice(shape_face, tools, "Split", TOL).Faces)
        pulled_cells, unpulled_cells = [], []
        for c in cells:
            uncovered = c
            for pf in pulled_faces:
                if uncovered.common(pf).Area > TOL * TOL:
                    uncovered = uncovered.cut(pf)
            if uncovered.Area < c.Area * 0.5:
                pulled_cells.append(c)
            else:
                unpulled_cells.append(c)
        if not pulled_cells:
            return False
        pulled_boundary = Part.Compound([e for f in pulled_cells for e in f.Edges])
        outer_wire = Part.Compound(shape_face.OuterWire.Edges) if getattr(pl, "SSRole", "") == "line-profile" else None
        candidates = []
        for obj, edges in reached_objs:
            if not all(self._edge_on_compound(e, pulled_boundary, wholly=True) for e in edges):
                continue
            if outer_wire is not None and all(self._edge_on_compound(e, outer_wire, wholly=True) for e in edges):
                continue
            candidates.append((obj, edges))
        if not candidates:
            return False
        kept = list(self._unpulled_cells_keeping_lines(unpulled_cells, divided_shape=True))
        if len(candidates) < len(plane_objs):
            all_edges = [e for _, edges in plane_objs for e in edges]
            sheet = self.ground_region_sheet(shape_face, n, all_edges)
            pieces = slice(sheet, all_edges, "Split", TOL).Faces
            for f in pieces:
                if (all(sheet.OuterWire.distToShape(e)[0] > TOL for e in f.Edges)
                        and f.cut(shape_face).Area > f.Area * 0.5):
                    kept.append(f)
        return self._retire_matching_lines(candidates, kept, self._is_line_protected_at(op))
