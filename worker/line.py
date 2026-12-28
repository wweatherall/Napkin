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

CURVED_PICK_TOL = 1.0   # mm: how far off a tangent plane a later point of a run may come


CONTRACT = {
    "type": "line",
    "fields": {
        "plane": {"required": True, "kind": "Plane"},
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
        origin, x, y, n, on, (end,) = self.project_to_plane(
            op["plane"], (vec(op["end"]),), "line needs a finite nonzero endpoint on its plane"
        )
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

    def retire_pulled_lines(self, world_face, n, on, tgt, is_cut=False):
        """Remove loose line/arc/curve sketches that bound `world_face` and aren't used by another closed shape (T573)."""
        if "held" in tgt or ("rect" in tgt and "region" in tgt):
            return
        if not world_face.Vertexes or not world_face.Edges:
            return
        n = unit(n)
        anchor = world_face.Vertexes[0].Point
        plane_objs = []
        for obj in list(self.doc.Objects):
            if not getattr(obj, "SSLineId", "") or getattr(obj, "OnBody", "") != on:
                continue
            if not self._free(obj, set()):
                continue
            sh = self.world_shape(obj)
            if not sh.Edges or not sh.Vertexes:
                continue
            if all(abs((v.Point - anchor).dot(n)) <= TOL for v in sh.Vertexes):
                plane_objs.append((obj, list(sh.Edges)))
        if not plane_objs:
            return
        face_boundary = Part.Compound(world_face.Edges)
        candidates = [(obj, edges) for obj, edges in plane_objs
                      if all(self._edge_on_compound(e, face_boundary, wholly=True) for e in edges)]
        if not candidates:
            return
        if "face" in tgt and "region" in tgt:
            all_compound = Part.Compound([e for _, edges in plane_objs for e in edges])
            closed_by_drawings = all(
                self._edge_on_compound(be, all_compound, wholly=True) for be in world_face.OuterWire.Edges
            )
            if not closed_by_drawings:
                return
        if len(world_face.Wires) == 1 and len(candidates) == len(plane_objs):
            other_faces = []
        else:
            from BOPTools.SplitAPI import slice
            all_edges = [e for _, edges in plane_objs for e in edges]
            sheet = self.ground_region_sheet(world_face, n, all_edges)
            pieces = slice(sheet, all_edges, "Split", TOL).Faces
            bounded = [f for f in pieces if all(sheet.OuterWire.distToShape(e)[0] > TOL for e in f.Edges)]
            other_faces = [f for f in bounded if f.common(world_face).Area <= f.Area * 0.5]
        if other_faces:
            other_boundary = Part.Compound([e for f in other_faces for e in f.Edges])
            to_remove = [obj for obj, edges in candidates
                         if not any(self._edge_on_compound(e, other_boundary, wholly=False) for e in edges)]
        else:
            to_remove = [obj for obj, _ in candidates]
        for obj in to_remove:
            self._remove_loose_drawing(obj)
