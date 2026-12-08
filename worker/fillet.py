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
edge (probe: probes/H356-chamfer); the worker sets each PartDesign::Chamfer's FlipDirection to match."""
import math

from common import OpError, Part, TOL, add_props, board_label, is_line, vec

CONTRACTS = [{
    "type": "fillet",
    "fields": {
        "targets": {"required": True, "kind": "[EdgeRef]",
                    "description": "Edges to round, each {body, a, b}: two points on it in model mm."},
        "radius": {"required": True, "kind": "number", "min": 0.001},
    },
    "refers_to": [],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}, {
    "type": "chamfer",
    "fields": {
        "targets": {"required": True, "kind": "[EdgeRef]",
                    "description": "Edges to chamfer, each {body, a, b}: two points on it in model mm."},
        "size": {"required": True, "kind": "number", "min": 0.001,
                 "description": "Distance on the reference face (the only distance for kind equal)."},
        "kind": {"required": False, "kind": "string", "choices": ["equal", "distances", "angle"], "default": "equal"},
        "size2": {"required": False, "kind": "number", "min": 0.001,
                  "description": "kind distances: the distance on the other face; kind angle: degrees from the reference face (under 90)."},
        "flip": {"required": False, "kind": "bool", "default": False,
                 "description": "Measure size on the other face."},
    },
    "refers_to": [],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}]

EDGE_TOL = 0.01         # mm: an edge reference's points come from the window's float mesh


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


class FilletActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def fillet_edges(self, shape, refs, fr):
        """Edge names ("EdgeN") in `shape` (a board's solid in its own frame) for the edge references, in
        order, each once. A reference whose points both lie on one edge picks it (a curved edge arrives as
        many short pieces: they all pick the same edge)."""
        names = []
        for ref in refs:
            a, b = fr.pt(vec(ref["a"])), fr.pt(vec(ref["b"]))
            if (a - b).Length < TOL:
                raise OpError("an edge to round has no length", about=[ref["body"]])
            va, vb, mid = Part.Vertex(a), Part.Vertex(b), Part.Vertex((a + b) * 0.5)
            best = None
            for i, e in enumerate(shape.Edges):
                if e.distToShape(va)[0] <= EDGE_TOL and e.distToShape(vb)[0] <= EDGE_TOL \
                        and (not is_line(e) or e.distToShape(mid)[0] <= EDGE_TOL):
                    best = i
                    break
            if best is None:
                raise OpError(f"an edge to round isn't on {board_label(ref['body'])} any more", about=[ref["body"]])
            name = f"Edge{best + 1}"
            if name not in names:
                names.append(name)
        return names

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
            c, fr = self.edit_frame(board)
            tip = c.Tip
            if tip is None or tip.Shape.isNull():
                raise OpError(f"{label} has no solid yet", about=[bid])
            shape = tip.Shape
            names = self.fillet_edges(shape, refs, fr)
            try:
                ok = shape.makeFillet(radius, [shape.getElement(n) for n in names]).isValid()
            except Exception:
                ok = False
            if not ok:
                raise OpError(self.fillet_refusal(shape, names, radius, label), about=[bid])
            f = c.newObject("PartDesign::Fillet", "Fillet")
            f.Label = f"Fillet {_mm(radius)} mm"
            f.Base = (tip, names)
            f.Radius = radius
            add_props(f, SSOp=op["id"], SSOps=op["id"])
            self.set_tip(c, f)
            self.doc.recompute()
            if not f.isValid() or f.Shape.isNull() or not f.Shape.Solids:
                raise OpError(f"FreeCAD couldn't round {label}'s edges at {_mm(radius)} mm", about=[bid])
            changed.append(bid)
            if c is not board:
                import plane_fit
                changed.extend(b for b in plane_fit.family_bodies(self, board) if b not in changed)
        return changed

    # ---------------- chamfer (H356, I98) ----------------

    @staticmethod
    def chamfer_faces(shape, edge):
        """The two planar faces beside a straight edge as [{normal (outward), into (in the face, away from the
        edge), n (the face's wire neighbours' key)}], the reference face first (the larger outward (z, y, x));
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
            out.append({"normal": n, "into": into})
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

    def chamfer_refusal(self, shape, names, size, size2, label):
        """Why FreeCAD can't chamfer these edges at these distances, in words (like fillet_refusal)."""
        alone = []
        for name in names:
            edge = shape.getElement(name)
            try:
                if not shape.makeChamfer(size, size2, [edge]).isValid():
                    alone.append(edge)
            except Exception:
                alone.append(edge)
        text = f"{_mm(size)} mm" if abs(size - size2) < 1e-9 else f"{_mm(size)} and {_mm(size2)} mm"
        if not alone:
            return (f"can't chamfer these {len(names)} edges of {label} together at {text}: "
                    "their chamfers run into each other; try smaller distances")
        rooms = [r for r in (self.fillet_room(shape, e) for e in alone) if r is not None]
        many = len(alone) > 1
        what = f"{len(alone)} edges" if many else "an edge"
        why = (f": the face beside {'them' if many else 'it'} is only {_mm(min(rooms))} mm across" if rooms
               else ": the faces beside it are too small")
        return f"can't chamfer {what} of {label} at {text}{why}"

    def op_chamfer(self, op):
        """Chamfer the target edges (H356, I98): one PartDesign::Chamfer per board (two when the edges need
        opposite FlipDirection), edges found by geometry at every rebuild (A03); distances FreeCAD can't make
        reject the op, saying which and why."""
        size = float(op["size"])
        kind = op.get("kind", "equal")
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
            c, fr = self.edit_frame(board)
            tip = c.Tip
            if tip is None or tip.Shape.isNull():
                raise OpError(f"{label} has no solid yet", about=[bid])
            shape = tip.Shape
            names = self.fillet_edges(shape, refs, fr)
            groups = self.chamfer_groups(shape, names, flip) if (size2 is not None or angle is not None) else {False: names}
            first = shape.getElement(names[0])
            faces = self.chamfer_faces(shape, first)
            other = self.chamfer_second(size, size2, angle, faces) if faces else (size if size2 is None else size2)
            try:
                ok = shape.makeChamfer(size, other, [shape.getElement(n) for n in names]).isValid()
            except Exception:
                ok = False
            if not ok:
                raise OpError(self.chamfer_refusal(shape, names, size, other, label), about=[bid])
            for need, group in sorted(groups.items()):
                base = c.Tip
                if base is not tip:        # the second group: its edges were trimmed by the first, find them by their middles
                    group = self.chamfer_by_middle(base.Shape, [r for r in refs if self.fillet_edges(shape, [r], fr)[0] in group], fr)
                f = c.newObject("PartDesign::Chamfer", "Chamfer")
                f.Base = (base, group)
                if size2 is not None:
                    f.ChamferType = "Two distances"
                    f.Size, f.Size2 = size, size2
                elif angle is not None:
                    f.ChamferType = "Distance and Angle"
                    f.Size, f.Angle = size, angle
                else:
                    f.ChamferType = "Equal distance"
                    f.Size = size
                f.FlipDirection = need
                tail = f"{_mm(size)} mm" if size2 is None and angle is None else (
                    f"{_mm(size)} x {_mm(size2)} mm" if size2 is not None else f"{_mm(size)} mm at {_mm(angle)}°")
                f.Label = f"Chamfer {tail}"
                add_props(f, SSOp=op["id"], SSOps=op["id"])
                self.set_tip(c, f)
                self.doc.recompute()
                if not f.isValid() or f.Shape.isNull() or not f.Shape.Solids:
                    raise OpError(f"FreeCAD couldn't chamfer {label}'s edges at {tail}", about=[bid])
            changed.append(bid)
            if c is not board:
                import plane_fit
                changed.extend(b for b in plane_fit.family_bodies(self, board) if b not in changed)
        return changed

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
