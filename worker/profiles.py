"""Edge profiles (T293, I98, H360): `profile_cut` and `profile_add` sweep a router-style profile along edges with
PartDesign::SubtractivePipe / AdditivePipe, exact and editable, like a router bit run along a board's edge.

A profile is an open curve in a unit square, drawn from the reference face to the side face: x runs along the
reference face away from the edge (1 = the far end), y runs into the board (profile_cut) or up out of it
(profile_add); the curve starts at (1, 0) on the reference face and ends at (0, 1) on the side face. Segments are
lines `{"line": [[x, y], [x, y]]}` and circular arcs `{"arc": {"c": [x, y], "r": r, "a0": deg, "a1": deg}}`
(counter-clockwise from a0 to a1), or a cubic B-spline by its control points,
`{"spline": {"poles": [[x, y], ...]}}` (clamped, uniform knots, degree 3: FreeCAD Sketcher's own BSplineCurve, which a
sketch takes where it doesn't take a Bezier; it starts at its first pole and ends at its last). The op embeds its own copy (`profile.segments`) so a model never depends on the
user's library; the five presets (`PRESETS`) are only what the tool offers. One number (`size`) scales the curve
uniformly, so circles stay exact; `width` and `depth` stretch it (a circle becomes an ellipse).

The op: `face` is the reference face, the flat face the router's base rides (found by geometry, A03); `targets` are
edges of it (`{body, a, b}` as fillet), or none for the face's whole outline. `flip` rides the other face beside the
edge instead. One pipe per Body, in the op's one undo transaction (A22). Probe rules (probes/H357-profiles): the
cutter reaches past a side face that leans away (an obtuse board edge) so no lip is left; the result must be one
valid solid, checked on the Shape, not just the feature.

On an inside (concave) edge `profile_cut` is a router bit with a bearing on its bottom (William, 2026-12-07): the
bearing rides the wall, and the profile cuts into the reference face right up to the wall, never into it
(probes/H360-bottom-bearing). `profile_add` fills an inside corner with moulding: the same preset, turned so its
curve faces the room (a cove stays a cove)."""
import math

from common import App, OpError, Part, PICK_TOL, NORMAL_TOL, TOL, V, add_props, board_label, is_line, unit, vec



def _line(a, b):
    return {"line": [list(a), list(b)]}


def _arc(cx, cy, r, a0, a1):
    return {"arc": {"c": [cx, cy], "r": r, "a0": a0, "a1": a1}}


PRESETS = {
    "cove": [_arc(0, 0, 1, 0, 90)],
    "ogee": [_arc(0.5, 0, 0.5, 0, 90), _arc(0.5, 1, 0.5, 180, 270)],
    "roman ogee": [_line((1, 0), (1, 0.2)), _arc(0.6, 0.2, 0.4, 0, 90), _arc(0.6, 1.0, 0.4, 180, 270),
                   _line((0.2, 1), (0, 1))],
    "bead": [_line((1, 0), (1, 0.2)), _arc(1, 1, 0.8, 180, 270), _line((0.2, 1), (0, 1))],
    "roundover": [_arc(1, 1, 1, 180, 270)],
}

CONTRACTS = [{
    "type": "profile_cut",
    "fields": {
        "face": {"required": True, "kind": "FaceRef",
                 "description": "The reference face: the flat face the router's base rides, {body, normal, point}."},
        "targets": {"required": False, "kind": "[EdgeRef]",
                    "description": "Edges of it to run along, each {body, a, b}; none = the face's whole outline."},
        "profile": {"required": True, "kind": "any",
                    "description": "{name, segments}: the open curve from (1,0) on the reference face to (0,1) on "
                                   "the side face, as lines and arcs in the unit square; no segments = the preset "
                                   "called name (cove, ogee, roman ogee, bead, roundover)."},
        "size": {"required": False, "kind": "number", "unit": "length", "min": 0.01,
                 "description": "Uniform scale of the profile, mm (width and depth both)."},
        "width": {"required": False, "kind": "number", "unit": "length", "min": 0.01,
                  "description": "Along the reference face, mm; with depth, instead of size."},
        "depth": {"required": False, "kind": "number", "unit": "length", "min": 0.01,
                  "description": "Into the board (profile_cut) or out of it (profile_add), mm."},
        "flip": {"required": False, "kind": "bool", "default": False,
                 "description": "Ride the other face beside the edge."},
    },
    "refers_to": [],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}, {
    "type": "profile_add",
    "fields": {
        "face": {"required": True, "kind": "FaceRef",
                 "description": "The reference face: the flat face the router's base rides, {body, normal, point}."},
        "targets": {"required": False, "kind": "[EdgeRef]",
                    "description": "Edges of it to run along, each {body, a, b}; none = the face's whole outline."},
        "profile": {"required": True, "kind": "any",
                    "description": "{name, segments}: the open curve from (1,0) on the reference face to (0,1) on "
                                   "the side face, as lines and arcs in the unit square; no segments = the preset "
                                   "called name (cove, ogee, roman ogee, bead, roundover)."},
        "size": {"required": False, "kind": "number", "unit": "length", "min": 0.01,
                 "description": "Uniform scale of the profile, mm (width and depth both)."},
        "width": {"required": False, "kind": "number", "unit": "length", "min": 0.01,
                  "description": "Along the reference face, mm; with depth, instead of size."},
        "depth": {"required": False, "kind": "number", "unit": "length", "min": 0.01,
                  "description": "Into the board (profile_cut) or out of it (profile_add), mm."},
        "flip": {"required": False, "kind": "bool", "default": False,
                 "description": "Ride the other face beside the edge."},
    },
    "refers_to": [],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}]


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def _pt(p):
    return f"({_mm(p.x)}, {_mm(p.y)}, {_mm(p.z)})"


def profile_segments(profile):
    """The profile's segments, from the op's own copy or, with none, the preset it names; checked."""
    if not isinstance(profile, dict):
        raise OpError("a profile op needs a profile")
    segs = profile.get("segments")
    if not segs:
        name = str(profile.get("name", "")).lower()
        if name not in PRESETS:
            raise OpError(f"no profile called '{profile.get('name', '')}': the presets are " + ", ".join(PRESETS))
        segs = PRESETS[name]
    for s in segs:
        if "line" in s:
            ok = len(s["line"]) == 2 and all(len(p) == 2 for p in s["line"])
        elif "arc" in s:
            a = s["arc"]
            ok = len(a["c"]) == 2 and a["r"] > 0 and a["a1"] > a["a0"]
        elif "spline" in s:
            poles = s["spline"].get("poles", [])
            ok = len(poles) >= 4 and all(len(p) == 2 for p in poles)
        else:
            ok = False
        if not ok:
            raise OpError(f"a profile segment isn't a line or an arc: {s}")
    return segs


def _reflect(segs):
    """The same curve turned half way round the square's centre: where profile_add's moulding faces the room."""
    out = []
    for s in segs:
        if "line" in s:
            out.append({"line": [[1 - p[0], 1 - p[1]] for p in s["line"]]})
        elif "spline" in s:
            out.append({"spline": {"poles": [[1 - p[0], 1 - p[1]] for p in s["spline"]["poles"]]}})
        else:
            a = s["arc"]
            out.append({"arc": {"c": [1 - a["c"][0], 1 - a["c"][1]], "r": a["r"], "a0": a["a0"] + 180.0, "a1": a["a1"] + 180.0}})
    return out


def _ellipse_arc(cx, cy, rx, ry, a0, a1):
    """Part.ArcOfEllipse for the points (cx + rx cos t, cy + ry sin t), t from a0 to a1 (radians)."""
    if rx >= ry:
        return Part.ArcOfEllipse(Part.Ellipse(V(cx, cy, 0), rx, ry), a0, a1)
    e = Part.Ellipse(V(0, 0, 0), ry, rx)          # long axis along y: turn it a quarter, which moves t by 90 degrees
    arc = Part.ArcOfEllipse(e, a0 - math.pi / 2, a1 - math.pi / 2)
    arc.rotate(App.Placement(V(0, 0, 0), App.Rotation(V(0, 0, 1), 90)))
    arc.translate(V(cx, cy, 0))
    return arc


def sketch_geometry(segs, width, depth, out_x, out_y):
    """The closed cutter polygon in sketch millimetres: the scaled curve from (width, 0) to (0, depth), then
    out to (-out_x, -out_y), the air beyond the corner (a little overlap for profile_add)."""
    g = []
    uniform = abs(width - depth) < 1e-9
    for s in segs:
        if "line" in s:
            (x0, y0), (x1, y1) = s["line"]
            g.append(Part.LineSegment(V(x0 * width, y0 * depth, 0), V(x1 * width, y1 * depth, 0)))
        elif "spline" in s:
            poles = [V(x * width, y * depth, 0) for x, y in s["spline"]["poles"]]
            knots = [i / (len(poles) - 3) for i in range(len(poles) - 2)]
            curve = Part.BSplineCurve()
            curve.buildFromPolesMultsKnots(poles, [4] + [1] * (len(knots) - 2) + [4], knots, False, 3)
            g.append(curve)
        else:
            a = s["arc"]
            cx, cy, r = a["c"][0] * width, a["c"][1] * depth, a["r"]
            a0, a1 = math.radians(a["a0"]), math.radians(a["a1"])
            if uniform:
                g.append(Part.ArcOfCircle(Part.Circle(V(cx, cy, 0), V(0, 0, 1), r * width), a0, a1))
            else:
                g.append(_ellipse_arc(cx, cy, r * width, r * depth, a0, a1))
    g.append(Part.LineSegment(V(-out_x, -out_y, 0), V(width, -out_y, 0)))
    g.append(Part.LineSegment(V(width, -out_y, 0), V(width, 0, 0)))
    if out_x > 0:
        g.append(Part.LineSegment(V(0, depth, 0), V(-out_x, depth, 0)))
        g.append(Part.LineSegment(V(-out_x, depth, 0), V(-out_x, -out_y, 0)))
    else:
        g.append(Part.LineSegment(V(0, depth, 0), V(0, -out_y, 0)))
    return g


class ProfileActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    # ---------------- finding the geometry ----------------

    @staticmethod
    def profile_ref_face(shape, ref, fr, label):
        """The planar face of `shape` (a board's solid in its own frame) the reference names, by normal and point."""
        want = unit(fr.dir(vec(ref["normal"])))
        p = fr.pt(vec(ref["point"]))
        hits = []
        for f in shape.Faces:
            if f.Surface.TypeId != "Part::GeomPlane":
                continue
            if f.normalAt(0, 0).dot(want) < NORMAL_TOL:
                continue
            if f.distToShape(Part.Vertex(p))[0] < PICK_TOL:
                hits.append(f)
        if len(hits) != 1:
            raise OpError(f"the face to ride isn't a flat face of {label} any more" if not hits
                          else f"{len(hits)} faces of {label} match the face to ride", about=[ref["body"]])
        return hits[0]

    @staticmethod
    def profile_other_face(shape, edge, ref_face):
        others = [f for f in shape.ancestorsOfType(edge, Part.Face) if not f.isSame(ref_face)]
        return others[0] if len(others) == 1 else None

    @staticmethod
    def profile_edge_facts(edge, ref_face, other):
        """(into, concave, out): from an edge's start, `into` the direction across the reference face away from the
        edge, whether the side face rises out of the reference face (an inside corner), and how far the profile
        has to reach past the corner for the side face to lean away (mm per mm of depth: 0 unless it does)."""
        n = ref_face.normalAt(0, 0)
        u = edge.FirstParameter
        origin = edge.valueAt(u)
        t = edge.tangentAt(u)
        t.normalize()
        into = n.cross(t)
        into.normalize()
        if ref_face.distToShape(Part.Vertex(origin + into * 0.5))[0] > 0.05:
            into = into * -1.0
        uv = other.Surface.parameter(origin)
        n2 = other.normalAt(uv[0], uv[1])
        concave = n2.dot(into) > 1e-6
        lean = 0.0
        if not concave:
            cos_in = -n.dot(n2)                       # the angle inside the board between the two faces
            sin_in = math.sqrt(max(0.0, 1.0 - cos_in * cos_in))
            if cos_in < -1e-6 and sin_in > 1e-6:
                lean = -cos_in / sin_in
        return origin, into, concave, lean

    def profile_spine(self, shape, refs, face_ref, ref_face, fr, label, flip):
        """(edges of the spine, the reference face to ride): the named edges, or the face's outline, each checked to
        border the reference face; with `flip` the other face beside them all."""
        if refs:
            names = self.fillet_edges(shape, refs, fr)
        else:
            names = []
            for we in ref_face.OuterWire.OrderedEdges:
                for i, se in enumerate(shape.Edges):
                    if we.isSame(se):
                        names.append(f"Edge{i + 1}")
                        break
        edges = [shape.getElement(n) for n in names]
        for n, e in zip(names, edges):
            if not any(f.isSame(ref_face) for f in shape.ancestorsOfType(e, Part.Face)):
                raise OpError(f"the edge from {_pt(e.Vertexes[0].Point)} to {_pt(e.Vertexes[-1].Point)} of {label} "
                              "isn't on the face to ride", about=[face_ref["body"]])
        if flip:
            others = [self.profile_other_face(shape, e, ref_face) for e in edges]
            if any(o is None for o in others) or any(not o.isSame(others[0]) for o in others):
                raise OpError(f"the edges of {label} don't all meet one other face, so there is no other face to ride")
            if others[0].Surface.TypeId != "Part::GeomPlane":
                raise OpError(f"the other face beside the edge of {label} isn't flat, so it can't be ridden")
            ref_face = others[0]
        return names, edges, ref_face

    # ---------------- the op ----------------

    def _profile_op(self, op, additive):
        what = "profile_add" if additive else "profile_cut"
        segs = profile_segments(op.get("profile"))
        size, width, depth = op.get("size"), op.get("width"), op.get("depth")
        if size is None and (width is None or depth is None):
            raise OpError("give a size, or a width and a depth")
        if size is not None:
            width = depth = float(size)
        width, depth = float(width), float(depth)
        if width <= 0 or depth <= 0:
            raise OpError("a profile's size must be over zero")
        face_ref = op["face"]
        title = str(op["profile"].get("name") or "profile")
        refs = op.get("targets") or []
        for r in refs:
            if r["body"] != face_ref["body"]:
                raise OpError("a profile runs along the edges of one board's face")
        flip = bool(op.get("flip", False))
        bid = face_ref["body"]
        board = self.body(bid)
        label = board_label(bid)
        c, fr = self.edit_solid(board, label)
        with self.under_row_pattern(c), self.under_holes(c, bid) as holes:
            tip = c.Tip
            shape = tip.Shape
            try:
                ref_face = self.profile_ref_face(shape, face_ref, fr, label)
                names, edges, ref_face = self.profile_spine(shape, refs, face_ref, ref_face, fr, label, flip)
            except OpError as e:
                raise (self.hole_edge_refusal(c, holes, refs, fr) if refs else None) or e
            if not edges:
                raise OpError(f"no edges to run a profile along on {label}")
            facts = []
            for e in edges:
                other = self.profile_other_face(shape, e, ref_face)
                if other is None:
                    raise OpError(f"the edge from {_pt(e.Vertexes[0].Point)} to {_pt(e.Vertexes[-1].Point)} of {label} "
                                  "doesn't join two faces", about=[bid])
                facts.append(self.profile_edge_facts(e, ref_face, other))
            inside = [f[2] for f in facts]
            if additive and not all(inside):
                raise OpError(f"{what} fills an inside corner, but an edge of {label} is an outside one", about=[bid])
            if not additive and any(inside) and not all(inside):
                raise OpError(f"the edges of {label} mix outside and inside corners: run the profile along one kind at a time", about=[bid])
            bearing = (not additive) and all(inside)
            n_ref = ref_face.normalAt(0, 0)
            origin, into = facts[0][0], facts[0][1]
            for e, f in zip(edges, facts):
                if not is_line(e) and e.Curve.TypeId == "Part::GeomCircle" and not f[2] and not additive:
                    centre = e.Curve.Center
                    if (centre - f[0]).dot(f[1]) > 0 and e.Curve.Radius < width - 1e-9:
                        raise OpError(f"the curved edge near {_pt(f[0])} of {label} is tighter (radius {_mm(e.Curve.Radius)} mm) "
                                      f"than the profile is wide ({_mm(width)} mm)", about=[bid])
            if not additive:
                floor = min(v.Point.dot(n_ref) for v in shape.Vertexes)
                room = ref_face.Vertexes[0].Point.dot(n_ref) - floor
                if depth >= room - TOL:
                    raise OpError(f"the {title} profile is {_mm(depth)} mm deep, but {label} is only {_mm(room)} mm thick under "
                                  "the face it rides: it would cut right through", about=[bid])
            local_y = n_ref * (1.0 if additive else -1.0)
            local_z = into.cross(local_y)
            local_z.normalize()
            mat = App.Matrix(into.x, local_y.x, local_z.x, 0, into.y, local_y.y, local_z.y, 0, into.z, local_y.z, local_z.z, 0, 0, 0, 0, 1)
            placed = App.Placement(origin, App.Rotation(mat))
            lean = max(f[3] for f in facts)
            if additive:
                out_x = out_y = 0.1
            elif bearing:
                out_x, out_y = 0.0, 1.0
            else:
                out_x = out_y = max(1.0, depth * lean + 1.0)
            tail = f"{_mm(width)} mm" if abs(width - depth) < 1e-9 else f"{_mm(width)} x {_mm(depth)} mm"
            sk = c.newObject("Sketcher::SketchObject", "ProfileSketch")
            sk.Label = f"{title.capitalize()} profile sketch"
            sk.MapMode = "Deactivated"
            sk.Placement = placed
            for g in sketch_geometry(_reflect(segs) if additive else segs, width, depth, out_x, out_y):
                sk.addGeometry(g, False)
            pipe = c.newObject("PartDesign::AdditivePipe" if additive else "PartDesign::SubtractivePipe", "ProfilePipe")
            pipe.Label = f"{'Add' if additive else 'Cut'} {title} {tail}"
            pipe.Profile = sk
            pipe.Spine = (tip, names)
            pipe.Mode = "Binormal"
            pipe.Binormal = n_ref
            pipe.Transition = "Right corner"
            add_props(pipe, SSOp=op["id"], SSOps=op["id"])
            add_props(sk, SSOp=op["id"], SSOps=op["id"])
            sk.Visibility = False
            self.set_tip(c, pipe)
            self.doc.recompute()
            before = tip.Shape.Volume
            sh = pipe.Shape
            ok = pipe.isValid() and not sh.isNull() and sh.isValid() and len(sh.Solids) == 1
            change = (sh.Volume - before) if ok else 0.0
            if not ok or (change < TOL if additive else change > -TOL):
                where = ", ".join(f"{_pt(e.Vertexes[0].Point)} to {_pt(e.Vertexes[-1].Point)}" for e in edges[:3])
                more = f" and {len(edges) - 3} more" if len(edges) > 3 else ""
                raise OpError(f"FreeCAD couldn't run the {title} profile ({tail}) along the edge{'s' if len(edges) > 1 else ''} "
                              f"{where}{more} of {label}: " + ("the result isn't one sound solid" if not ok else "it changes nothing"), about=[bid])
        changed = []
        self.add_edited(changed, bid, c, board)
        return changed

    def op_profile_cut(self, op):
        """Cut a profile along edges like a router bit (T293, I98, H360): outside edges with a cutter that
        reaches past the side face; inside edges with a bit whose bottom bearing rides the wall."""
        return self._profile_op(op, False)

    def op_profile_add(self, op):
        """Fill inside corners with moulding of a profile (T293, I98, H360)."""
        return self._profile_op(op, True)
