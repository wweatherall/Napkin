"""Fillet (T108, I94, H310): round a board's edges with FreeCAD's own PartDesign::Fillet, exact and editable.

The op lists edges by geometry (`{body, a, b}`: two points on the edge in model mm, A03); faces and boards are
expanded to their edges by the tool before the op is made. Each edge is found again from its points every time the
op is applied (a rebuild, an undo, a reopen), in the board's current solid, so it never stores FreeCAD's edge
numbers. One PartDesign::Fillet per Body the edges belong to, all in the op's one undo transaction (A22). A linked
copy's edges round its definition (every copy follows), a mirror's its source, as Push/Pull does (`edit_frame`).
An edge FreeCAD can't round at that radius rejects the op, naming the edges and why (G10); the tool leaves out
the edges it can see won't fit before it sends the op (I94)."""
from common import OpError, Part, TOL, add_props, board_label, vec

CONTRACT = {
    "type": "fillet",
    "fields": {
        "targets": {"required": True, "kind": "[EdgeRef]",
                    "description": "Edges to round, each {body, a, b}: two points on it in model mm."},
        "radius": {"required": True, "kind": "number", "min": 0.001},
    },
    "refers_to": [],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}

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
                        and (e.Curve.TypeId != "Part::GeomLine" or e.distToShape(mid)[0] <= EDGE_TOL):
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
            if not self.is_pd_body(c):
                raise OpError(f"{label} is an older kind of board: update the file (tools/UPDATE_OLD_FILES.py "
                              "--partdesign) to round its edges", about=[bid])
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
