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
import json
import math

from edge_shapes import _mm
from outside import EDIT, is_outside_edit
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
        "outside": {"required": False, "kind": "bool", "default": False,
                    "description": "Only on the copy picked, from outside its row or component (I103)."},
        "stop_start": {"required": False, "kind": "Point",
                       "description": "Optional start stop point on one straight edge in model mm (stops the cut here)."},
        "stop_end": {"required": False, "kind": "Point",
                     "description": "Optional end stop point on one straight edge in model mm (stops the cut here)."},
        "stop_start_face": {"required": False, "kind": "FaceRef",
                            "description": "Start at this face of another board and follow it."},
        "stop_end_face": {"required": False, "kind": "FaceRef",
                          "description": "Stop at this face of another board and follow it."},
    },
    "refers_to": ["stop_start_face.body", "stop_end_face.body"],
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
        "outside": {"required": False, "kind": "bool", "default": False,
                    "description": "Only on the copy picked, from outside its row or component (I103)."},
    },
    "refers_to": [],
    "creates": ["id"],
    "tool": "viewport/tools/fillet_tool.gd",
}]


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


def curve_geometry(segs, width, depth, side=1):
    """The scaled curve from (width, 0) to (0, depth) in sketch millimetres; `side` -1 draws it to (0, -depth), as a sketch
    seen from the other end of the edge has it."""
    g = []
    uniform = abs(width - depth) < 1e-9
    for s in segs:
        if "line" in s:
            (x0, y0), (x1, y1) = s["line"]
            g.append(Part.LineSegment(V(x0 * width, side * y0 * depth, 0), V(x1 * width, side * y1 * depth, 0)))
        elif "spline" in s:
            poles = [V(x * width, side * y * depth, 0) for x, y in s["spline"]["poles"]]
            knots = [i / (len(poles) - 3) for i in range(len(poles) - 2)]
            curve = Part.BSplineCurve()
            curve.buildFromPolesMultsKnots(poles, [4] + [1] * (len(knots) - 2) + [4], knots, False, 3)
            g.append(curve)
        else:
            a = s["arc"]
            cx, cy, r = a["c"][0] * width, side * a["c"][1] * depth, a["r"]
            a0, a1 = sorted((side * math.radians(a["a0"]), side * math.radians(a["a1"])))
            if uniform:
                g.append(Part.ArcOfCircle(Part.Circle(V(cx, cy, 0), V(0, 0, 1), r * width), a0, a1))
            else:
                g.append(_ellipse_arc(cx, cy, r * width, r * depth, a0, a1))
    return g


def sketch_geometry(segs, width, depth, out_x, out_y):
    """The closed cutter polygon in sketch millimetres: the curve, then out to (-out_x, -out_y), the air beyond the
    corner (a little overlap for profile_add)."""
    g = curve_geometry(segs, width, depth)
    g.append(Part.LineSegment(V(-out_x, -out_y, 0), V(width, -out_y, 0)))
    g.append(Part.LineSegment(V(width, -out_y, 0), V(width, 0, 0)))
    if out_x > 0:
        g.append(Part.LineSegment(V(0, depth, 0), V(-out_x, depth, 0)))
        g.append(Part.LineSegment(V(-out_x, depth, 0), V(-out_x, -out_y, 0)))
    else:
        g.append(Part.LineSegment(V(0, depth, 0), V(0, -out_y, 0)))
    return g


class Drawn:
    """A router profile as an edge tool's shape (edge_shapes.py): `width` along the face it rides, `depth` across it."""

    def __init__(self, op):
        self.additive = op["type"] == "profile_add"
        segs = profile_segments(op.get("profile"))
        self.segs = _reflect(segs) if self.additive else segs
        size, width, depth = op.get("size"), op.get("width"), op.get("depth")
        if size is None and (width is None or depth is None):
            raise OpError("give a size, or a width and a depth")
        self.width, self.depth = (float(size),) * 2 if size is not None else (float(width), float(depth))
        if self.width <= 0 or self.depth <= 0:
            raise OpError("a profile's size must be over zero")
        self.name = str(op["profile"].get("name") or "profile")
        self.ride, self.flip = vec(op["face"]["normal"]), bool(op.get("flip", False))
        self.what = f"{self.name} profile"
        self.kept = json.dumps({"name": self.name, "width": self.width, "depth": self.depth})

    @property
    def tail(self):
        even = abs(self.width - self.depth) < 1e-9
        return f"{_mm(self.width)} mm" if even else f"{_mm(self.width)} x {_mm(self.depth)} mm"

    @property
    def label(self):
        return f"{self.name.capitalize()} {self.tail}"

    def section(self, faces, fr):
        want = unit(fr.dir(self.ride))
        ridden = next((i for i, f in enumerate(faces) if f["normal"].dot(want) >= NORMAL_TOL), None)
        if ridden is None:
            raise OpError("the face to ride isn't beside that edge any more")
        if abs(faces[0]["normal"].dot(faces[1]["normal"])) > 1e-6:
            raise OpError("a stopped profile needs an edge between two square faces")
        if self.flip:
            ridden = 1 - ridden
        return faces[ridden]["into"] * self.width, faces[1 - ridden]["into"] * self.depth, self.curve

    def curve(self, wide, deep):
        """The curve in a sketch, from the end of its width `wide` to the end of its depth `deep`, square to each other."""
        side = 1 if wide.x * deep.y - wide.y * deep.x > 0 else -1
        turn = App.Placement(V(), App.Rotation(V(0, 0, 1), math.degrees(math.atan2(wide.y, wide.x))))
        lines = curve_geometry(self.segs, self.width, self.depth, side)
        for line in lines:
            line.rotate(turn)
        return lines


class ProfileRun:
    """Where a profile runs on a solid: the edges, the face it rides, and what each edge is like (`profile_edge_facts`)."""

    def __init__(self, names, edges, ref_face, others, facts):
        self.names, self.edges, self.others, self.facts = names, edges, others, facts
        self.normal = ref_face.normalAt(0, 0)
        self.inside = all(f[2] for f in facts)

    def square(self, edge):
        """Whether `edge` is straight, with a flat face square to the ridden one beside it."""
        other = next(o for e, o in zip(self.edges, self.others) if e is edge)
        return is_line(edge) and other.Surface.TypeId == "Part::GeomPlane" \
            and abs(other.normalAt(0, 0).dot(self.normal)) < 1e-6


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

    def _profile_op(self, op):
        cut = Drawn(op)
        bid = op["face"]["body"]
        if any(r["body"] != bid for r in op.get("targets") or []):
            raise OpError("a profile runs along the edges of one board's face")
        if not cut.additive:                    # only a cut can stop short of an edge's ends
            if (changed := self._resize_stopped(op, cut)) is not None:
                return changed
            if self._is_stopped(op):
                return self._cut_stopped(op, cut)
        board = self.body(bid)
        label = board_label(bid)
        if self.goes_outside(op, board) == "stack":
            return self.stack_profile(op, board, cut)
        with self.edit_site(op, board, label) as (c, fr):
            if not self._resize_profile(op, c, fr, label, cut):
                self._new_profile(op, c, fr, label, cut)
        changed = []
        self.note_edited(changed, op, bid, c, board)
        return changed

    def profile_run(self, shape, op, cut, fr, label):
        """The edges of `shape` the op names and the face it rides, checked against the profile's size (a ProfileRun)."""
        bid = op["face"]["body"]
        ref_face = self.profile_ref_face(shape, op["face"], fr, label)
        names, edges, ref_face = self.profile_spine(shape, op.get("targets") or [], op["face"], ref_face, fr, label, cut.flip)
        if not edges:
            raise OpError(f"no edges to run a profile along on {label}")
        others = [self.profile_other_face(shape, e, ref_face) for e in edges]
        for e, other in zip(edges, others):
            if other is None:
                raise OpError(f"the edge from {_pt(e.Vertexes[0].Point)} to {_pt(e.Vertexes[-1].Point)} of {label} "
                              "doesn't join two faces", about=[bid])
        run = ProfileRun(names, edges, ref_face, others, [self.profile_edge_facts(e, ref_face, o) for e, o in zip(edges, others)])
        if cut.additive and not run.inside:
            raise OpError(f"{op['type']} fills an inside corner, but an edge of {label} is an outside one", about=[bid])
        if not cut.additive and any(f[2] for f in run.facts) and not run.inside:
            raise OpError(f"the edges of {label} mix outside and inside corners: run the profile along one kind at a time", about=[bid])
        for e, f in zip(edges, run.facts):
            if not is_line(e) and e.Curve.TypeId == "Part::GeomCircle" and not f[2] and not cut.additive:
                if (e.Curve.Center - f[0]).dot(f[1]) > 0 and e.Curve.Radius < cut.width - 1e-9:
                    raise OpError(f"the curved edge near {_pt(f[0])} of {label} is tighter (radius {_mm(e.Curve.Radius)} mm) "
                                  f"than the profile is wide ({_mm(cut.width)} mm)", about=[bid])
        if not cut.additive:
            floor = min(v.Point.dot(run.normal) for v in shape.Vertexes)
            room = ref_face.Vertexes[0].Point.dot(run.normal) - floor
            if cut.depth >= room - TOL:
                raise OpError(f"the {cut.name} profile is {_mm(cut.depth)} mm deep, but {label} is only {_mm(room)} mm thick under "
                              "the face it rides: it would cut right through", about=[bid])
        return run

    def _resize_profile(self, op, c, fr, label, cut):
        """The same edges once more: the profile already on them takes this curve, size and face. False when none has them."""
        kind = "PartDesign::AdditivePipe" if cut.additive else "PartDesign::SubtractivePipe"
        for pipe in self.same_side(c, [o for o in c.Group if o.TypeId == kind and getattr(o, "SSProfile", "")]):
            base, names = pipe.Spine
            try:
                hit = set(self.fillet_edges(base.Shape, op.get("targets") or [], fr)) == set(names)
            except OpError:
                continue
            if hit:
                if is_outside_edit(pipe):
                    setattr(pipe, EDIT, self._edit_settings(op))
                self._set_pipe(pipe, pipe.Profile[0], self.profile_run(base.Shape, op, cut, fr, label), cut)
                self.doc.recompute()
                self._check_pipe(pipe, c, base.Shape, label, cut, op["face"]["body"])
                return True
        return False

    def _new_profile(self, op, c, fr, label, cut):
        bid = op["face"]["body"]
        with self.under_holes(c, bid) as holes:
            tip = c.Tip
            try:
                run = self.profile_run(tip.Shape, op, cut, fr, label)
            except OpError as e:
                raise (self.hole_edge_refusal(c, holes, op["targets"], fr) if op.get("targets") else None) or e
            sk = c.newObject("Sketcher::SketchObject", "ProfileSketch")
            sk.MapMode = "Deactivated"
            pipe = c.newObject("PartDesign::AdditivePipe" if cut.additive else "PartDesign::SubtractivePipe", "ProfilePipe")
            pipe.Spine = (tip, run.names)
            pipe.Mode = "Binormal"
            pipe.Transition = "Right corner"
            add_props(pipe, SSOp=op["id"], SSOps=op["id"], SSProfile="")
            self._set_pipe(pipe, sk, run, cut)
            pipe.Profile = sk
            add_props(sk, SSOp=op["id"], SSOps=op["id"])
            sk.Visibility = False
            self.set_tip(c, pipe)
            self.doc.recompute()
            self._check_pipe(pipe, c, tip.Shape, label, cut, bid)

    @staticmethod
    def _set_pipe(pipe, sk, run, cut):
        """Draw the cutter across the first edge and set the pipe's own settings."""
        origin, into = run.facts[0][0], run.facts[0][1]
        local_y = run.normal * (1.0 if cut.additive else -1.0)
        local_z = into.cross(local_y)
        local_z.normalize()
        sk.Placement = App.Placement(origin, App.Rotation(App.Matrix(
            into.x, local_y.x, local_z.x, 0, into.y, local_y.y, local_z.y, 0, into.z, local_y.z, local_z.z, 0, 0, 0, 0, 1)))
        if cut.additive:
            out_x = out_y = 0.1
        elif run.inside:                                # the bottom bearing rides the wall
            out_x, out_y = 0.0, 1.0
        else:
            out_x = out_y = max(1.0, cut.depth * max(f[3] for f in run.facts) + 1.0)
        sk.deleteAllGeometry()
        for g in sketch_geometry(cut.segs, cut.width, cut.depth, out_x, out_y):
            sk.addGeometry(g, False)
        sk.Label = f"{cut.name.capitalize()} profile sketch"
        pipe.Binormal = run.normal
        pipe.Label = f"{'Add' if cut.additive else 'Cut'} {cut.name} {cut.tail}"
        pipe.SSProfile = cut.kept

    @staticmethod
    def _check_pipe(pipe, c, before, label, cut, bid):
        sh = pipe.Shape
        ok = pipe.isValid() and not sh.isNull() and sh.isValid() and len(sh.Solids) == len(before.Solids)
        change = (sh.Volume - before.Volume) if ok else 0.0
        if not ok or (change < TOL if cut.additive else change > -TOL):
            edges = [before.getElement(n) for n in pipe.Spine[1]]
            where = ", ".join(f"{_pt(e.Vertexes[0].Point)} to {_pt(e.Vertexes[-1].Point)}" for e in edges[:3])
            more = f" and {len(edges) - 3} more" if len(edges) > 3 else ""
            raise OpError(f"FreeCAD couldn't run the {cut.name} profile ({cut.tail}) along the edge{'s' if len(edges) > 1 else ''} "
                          f"{where}{more} of {label}: " + ("the result isn't one sound solid" if not ok else "it changes nothing"), about=[bid])
        if not c.Tip.isValid() or c.Tip.Shape.isNull() or not c.Tip.Shape.Solids:
            raise OpError(f"a later step on {label} doesn't fit the {cut.name} profile at {cut.tail}", about=[bid])

    def op_profile_cut(self, op):
        """Cut a profile along edges like a router bit (T293, I98, H360): outside edges with a cutter that
        reaches past the side face; inside edges with a bit whose bottom bearing rides the wall."""
        return self._profile_op(op)

    def op_profile_add(self, op):
        """Fill inside corners with moulding of a profile (T293, I98, H360)."""
        return self._profile_op(op)
