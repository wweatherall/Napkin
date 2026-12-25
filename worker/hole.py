"""Hole (T311, H414): one click places FreeCAD's own PartDesign::Hole on a board's face, with wood-screw presets.

The op names the face by geometry (`{body, normal, point}`, A03, G08) and the centre in model mm on it. In the
board's Body it adds a placed sketch (`MapMode = Deactivated`, like every Napkin sketch) holding one
`Part.Point` and a `PartDesign::Hole` on it: FreeCAD drills along minus the sketch normal, so the hole goes
square into the face, sloped faces too. `ThreadType = None` with `HoleCutCustomValues = True` carries the
diameter and the head cut as plain numbers, which covers wood screws (FreeCAD has no table for them) and metric
alike; machine standards and threads are a later job. `ModelThread` stays False (a modelled thread costs 0.6 to
1.6 s a hole, probes/H399-hole.py); Properties can turn it on.
A blind hole has a flat bottom (`DrillPoint = Flat`), as a Forstner or brad-point bit leaves it and as the draft
draws it. A through hole is `ThroughAll`, so it stays through when the board gets thicker.
A linked copy's hole goes into its definition (every copy follows), a mirror's into its source, as Push/Pull's
cuts do (`edit_frame`); the Hole goes last, on top of every fillet, chamfer and edge profile (T415, which
replaces H394's "under the dress-ups" and H629's exception for a hole on a dress-up's own face): a later dress-up
goes in under the holes and a later push under both (`feature_stack.insertion`), unless the hole is baked in
(`op_bake`). A centre off the face, or a hole that leaves the finished board's
volume unchanged, is refused saying why (G10).
Round sides (T336): a hole also goes into a FreeCAD Cylinder face (a dowel's side, a rounded edge), anywhere round
it. The centre is put on the exact surface and the hole drills against the surface's own normal there, so it points
at the axis whatever facet the window picked; FreeCAD's Hole takes it from a sketch on that tangent plane, as on a
flat face (probes/T336-curved-hole). Any other curved surface is refused naming it.
FreeCAD's custom countersink: the cone runs from `cut_diameter` at the face down to the hole's diameter at
`cut_angle` (included); `HoleCutDepth` is FreeCAD's own and not set. A counterbore is a step `cut_diameter` wide
and `cut_depth` deep (probes/H414-hole-cuts)."""
import math

import FreeCAD as App
import Part

from common import OpError, PICK_TOL, TOL, V, add_props, board_label, rotation_from, unit, vec
from naming import set_label
from feature_stack import walk

# Wood-screw presets (William, 2026-12-09), defined once here and sent to the window in `hello` (`holes`, C06).
# Flat-head wood screws, ASME B18.6.1: an 82 degree head (the US standard for these). Clearance is the usual
# shank clearance drill: #6 9/64", #8 11/64", #10 3/16", #12 7/32"; head is the flat head's nominal diameter
# (#8: 0.292-0.332" in makers' drawings of B18.6.1 screws, so 8.1 mm takes it). Inches to mm, to 0.1 mm.
# Sources: https://amesweb.info/Fasteners/Screws/Flat-Head-Wood-Screws.aspx,
# https://ns2.engineersedge.com/hardware/ansi_wood_screws_per_ansi_b1861__14855.htm
HOLE_PRESETS = {
    "screws": [
        {"name": "#6", "clearance": 3.6, "head": 6.6},
        {"name": "#8", "clearance": 4.4, "head": 8.1},
        {"name": "#10", "clearance": 4.8, "head": 9.5},
        {"name": "#12", "clearance": 5.6, "head": 10.8},
    ],
    "angles": [82.0, 90.0],             # 82: US flat-head wood screws; 90: metric countersunk screws
    "counterbore_depth": 6.0,           # mm: a screw head sunk below a 3/8" (10 mm) plug's seat; editable in Properties
    "custom_diameter": 6.0,             # mm: Custom's plain hole until one is typed
    "blind_depth": 20.0,                # mm: Blind's depth until one is typed
    "default": "#8",
}

CUT_TYPES = {"plain": "None", "countersink": "Countersink", "counterbore": "Counterbore"}

DRILL_SURFACES = ("Cylinder",)    # round faces a hole goes into, besides flat ones (T336)
MESH_SAG = 0.1                    # mm: the window's mesh is tessellated to 0.1 mm (export.py), so a pick on a round
                                  # face can sit that far inside the surface
CURVED_NORMAL_TOL = 0.866         # cosine (30 degrees): a facet's normal against the surface's, a small dowel's
                                  # coarse facets too; a rim's flat face is 90 degrees away

CONTRACTS = [{
    "type": "hole",
    "fields": {
        "face": {"required": True, "kind": "FaceRef", "description": "The board face the hole goes into."},
        "center": {"required": True, "kind": "Point", "description": "The hole's centre, model mm, on that face."},
        "diameter": {"required": True, "kind": "number", "unit": "length", "min": 0.001},
        "depth_type": {"required": False, "kind": "string", "choices": ["through", "blind"], "default": "through"},
        "depth": {"required": False, "kind": "number", "unit": "length", "min": 0.001, "description": "blind: the hole's depth from the face."},
        "cut_type": {"required": False, "kind": "string", "choices": ["plain", "countersink", "counterbore"], "default": "plain"},
        "cut_diameter": {"required": False, "kind": "number", "unit": "length", "min": 0.001,
                         "description": "countersink or counterbore: its diameter at the face (wider than the hole)."},
        "cut_depth": {"required": False, "kind": "number", "unit": "length", "min": 0.001, "description": "counterbore: the step's depth."},
        "cut_angle": {"required": False, "kind": "number", "unit": "angle", "min": 1, "max": 179,
                      "description": "countersink: the cone's included angle in degrees."},
        "outside": {"required": False, "kind": "bool", "default": False,
                    "description": "Only on the copy picked, from outside its row or component (I103)."},
        "preset": {"required": False, "kind": "string", "description": "The strip's name for it (#8), or empty."},
    },
    "refers_to": ["face.body"],
    "creates": ["id"],
    "tool": "viewport/tools/hole_tool.gd",
}]


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def hole_label(op):
    """`Screw hole #8` for a preset, else `Hole 6 mm` (G14)."""
    preset = str(op.get("preset") or "")
    return f"Screw hole {preset}" if preset and preset != "Custom" else f"Hole {_mm(float(op['diameter']))} mm"


def hole_spec(op):
    """The op's numbers checked against each other (G10): what FreeCAD is given."""
    d = float(op["diameter"])
    blind = op.get("depth_type", "through") == "blind"
    depth = float(op.get("depth") or 0.0)
    if blind and depth <= TOL:
        raise OpError("a blind hole needs a depth")
    cut = op.get("cut_type", "plain")
    if cut not in CUT_TYPES:
        raise OpError(f"no hole cut called '{cut}'")
    cut_d = float(op.get("cut_diameter") or 0.0)
    cut_depth = float(op.get("cut_depth") or 0.0)
    angle = float(op.get("cut_angle") or 90.0)
    if cut != "plain" and cut_d <= d + TOL:
        raise OpError(f"the {cut}'s diameter ({_mm(cut_d)} mm) must be wider than the hole ({_mm(d)} mm)")
    if cut == "counterbore" and cut_depth <= TOL:
        raise OpError("a counterbore needs a depth")
    if cut == "countersink":
        cone = (cut_d - d) / 2.0 / math.tan(math.radians(angle) / 2.0)
        cut_depth = cone
    if blind and cut != "plain" and cut_depth >= depth - TOL:
        raise OpError(f"the {cut} ({_mm(cut_depth)} mm deep) is as deep as the hole ({_mm(depth)} mm)")
    return {"d": d, "blind": blind, "depth": depth, "cut": cut, "cut_d": cut_d, "cut_depth": cut_depth, "angle": angle}


def drill_frame(face, p, wanted):
    """Where a hole picked at `p` starts on `face` and its outward normal there -> (point, normal). A flat face:
    `p` put exactly on its plane (H350). A round one: `p` put on the surface, and the surface's normal at that point,
    so a facet's pick drills square to the real surface. The normal is the face's outward one (FreeCAD orients it by
    the face). A reversed curved pick must not drill into the opposite wall."""
    srf = face.Surface
    if srf.__class__.__name__ == "Plane":
        u0, u1, v0, v1 = face.ParameterRange
        n = unit(face.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
        if n.dot(wanted) < 0:
            n = n * -1
        return p - n * (p - srf.Position).dot(n), n
    u, v = srf.parameter(p)
    n = unit(face.normalAt(u, v))
    return srf.value(u, v), n


class HoleActions:
    def resolve_drill_face(self, ref, surfaces=DRILL_SURFACES):
        """The face a hole goes into (T336): a flat face as `resolve_face` finds it, or a round side (`surfaces`; None:
        any curved face, for drawing on it, H806).
        The window picks on its mesh, so on a round face its point may sit MESH_SAG inside and its normal be a facet's:
        those match loosely, and `drill_frame` then takes the surface's own point and normal. Another curved surface is
        refused naming it (G10); a pick on two faces (a rim) stays ambiguous. -> (body, face, wanted normal)."""
        try:
            return self.resolve_face(ref)
        except OpError as flat_miss:
            obj = self.body(ref["body"])
            n_want = unit(vec(ref["normal"]))
            p = vec(ref["point"])
            hits, other = [], []
            for f in self.world_shape(obj).Faces:
                kind = f.Surface.__class__.__name__
                if kind == "Plane" or f.distToShape(Part.Vertex(p))[0] > MESH_SAG + PICK_TOL:
                    continue
                if drill_frame(f, p, n_want)[1].dot(n_want) < CURVED_NORMAL_TOL:
                    continue
                (hits if surfaces is None or kind in surfaces else other).append(f)
            if len(hits) > 1:
                raise OpError(f"{len(hits)} faces of '{ref['body']}' meet where you clicked. Click nearer the middle of one", about=[ref["body"]])
            if hits:
                return obj, hits[0], n_want
            if other:
                sname = other[0].Surface.__class__.__name__
                hint = (": for a hole in a ball, pull a circle into a rod where the hole goes, then Subtract it with "
                        "Solid Tools" if sname == "Sphere" else "")
                raise OpError(f"a hole goes into a flat face or a round side; that face of {board_label(ref['body'])} "
                              f"is curved another way ({sname}){hint}", about=[ref["body"]])
            raise flat_miss

    def op_hole(self, op):
        """One placed point sketch and one PartDesign::Hole in the face's board (T311): see the module docstring."""
        spec = hole_spec(op)
        ref = op["face"]
        board = self.body(ref["body"])
        bid = board.BodyId
        label = board_label(bid)
        _, face, wanted = self.resolve_drill_face(ref)
        center = vec(op["center"])
        flat = face.Surface.__class__.__name__ == "Plane"
        if face.distToShape(Part.Vertex(center))[0] > PICK_TOL + (0 if flat else MESH_SAG):
            raise OpError(f"the hole's centre isn't on that face of {label}", about=[bid])
        center, n = drill_frame(face, center, wanted)
        if not flat and n.dot(wanted) < CURVED_NORMAL_TOL:
            raise OpError(f"the hole's centre isn't on that side of {label}", about=[bid])
        name = hole_label(op)
        outside = self.goes_outside(op, board)
        if outside == "stack":
            return self.stack_hole(op, board, spec, center, n, name)
        if outside and (spec["blind"] or self.drilled_past(board, center, n, spec)):
            # On top of the whole row the drill would go on into the next copy: it stops at this one's far side.
            reach = self.drill_reach(self.world_shape(board), center, n)
            spec.update(depth=min(spec["depth"], reach) if spec["blind"] else reach, blind=True)
        volume_before = self.edit_solid(board, label)[0].Tip.Shape.Volume   # what the hole must take something from (G10)
        with self.edit_site(op, board, label) as (c, fr):
            local_c = fr.pt(center)
            local_n = unit(fr.dir(n))
            if not flat and spec["cut"] == "countersink":
                # Avoid a point tangency between the cutter cap and the curved wall
                # (OCCT can otherwise return an unchanged solid for a countersink).
                local_c = local_c + local_n * 0.001
            x = V(1, 0, 0) if abs(local_n.z) < 0.9 else V(0, 1, 0)
            if abs(x.dot(local_n)) > 0.9:            # a side facing X (a dowel's side, T336): any other direction across it
                x = V(0, 0, 1)
            x = unit(x - local_n * x.dot(local_n))
            sk = c.newObject("Sketcher::SketchObject", "Sketch")
            set_label(sk, f"{name} sketch")
            sk.Placement = App.Placement(local_c, rotation_from(x, local_n.cross(x), local_n))
            sk.addGeometry(Part.Point(V(0, 0, 0)), False)
            sk.Visibility = False
            h = c.newObject("PartDesign::Hole", "Hole")
            set_label(h, name)
            h.Profile = sk
            h.ThreadType = "None"
            h.ModelThread = False
            h.Threaded = False
            h.Diameter = spec["d"]
            if spec["blind"]:
                h.DepthType = "Dimension"
                h.Depth = spec["depth"]
                h.DrillPoint = "Flat"
            else:
                h.DepthType = "ThroughAll"
            h.HoleCutType = CUT_TYPES[spec["cut"]]
            h.HoleCutCustomValues = True
            if spec["cut"] != "plain":
                h.HoleCutDiameter = spec["cut_d"]
                h.HoleCutCountersinkAngle = spec["angle"]
            if spec["cut"] == "counterbore":
                h.HoleCutDepth = spec["cut_depth"]
            h.Refine = True
            add_props(h, SSOp=op["id"], SSOps=op["id"])
            self.set_tip(c, h)
        self.doc.recompute()
        if not h.isValid() or h.Shape.isNull() or not h.Shape.Solids:
            status = getattr(h, "getStatusString", lambda: "")()
            detail = f" ({status})" if status and status != "Valid" else ""
            raise OpError(f"FreeCAD couldn't drill {name} in {label}{detail}", about=[bid])
        if volume_before - c.Tip.Shape.Volume < 1e-6:   # the finished board (H629)
            raise OpError(f"{name} misses {label}: it would remove nothing", about=[bid])
        changed = []
        self.note_edited(changed, op, bid, c, board)
        return changed

    def hold_blind_holes(self, c, feat):
        """Before a fillet's radius or a chamfer's size changes (H632): each blind hole drilled on that dress-up's own
        face, noted by where it sits on the face (not by FreeCAD's names, G08): a fillet's angle round the curve and
        distance along the edge; a chamfer's share between its two long borders and distance along them. Holes
        elsewhere, through holes, and holes on the faces the dress-up was cut from are left alone."""
        old, base = feat.Shape, feat.Base[0].Shape
        held = []
        for h in [f for f in c.Group if f.TypeId == "PartDesign::Hole"]:
            if not getattr(h, "SSOp", "") or h.DepthType != "Dimension" or not h.Profile or feat not in walk(h.BaseFeature):
                continue
            sk = h.Profile[0]
            p = sk.Placement.Base
            rot = sk.Placement.Rotation
            tol = PICK_TOL + 0.01
            if _near(old, p) > tol or _near(base, p) <= tol:
                continue
            face = min(old.Faces, key=lambda f: f.distToShape(Part.Vertex(p))[0])
            kind = face.Surface.__class__.__name__
            if kind == "Cylinder":
                cyl = face.Surface
                d = unit(cyl.Axis)
                rv = p - cyl.Center
                rad = rv - d * rv.dot(d)
                held.append(dict(hole=h, sk=sk, kind=kind, rot=rot, d=d, t=p.dot(d), nr=unit(rad), rad=rad.Length,
                                 r=cyl.Radius, A=cyl.Center))
            elif kind == "Plane":
                edges = _long_lines(face)
                if len(edges) < 2:
                    continue
                d = unit(edges[0][1])
                n = _outward(face, old)
                off = (p - face.CenterOfMass).dot(n)
                pin = p - n * off
                q = [_foot(pin, e) for e in edges[:2]]
                if q[0] == q[1]:
                    continue
                u = unit(_plain_order(edges[:2]))
                d1, d2 = (pin - q[0]).Length, (pin - q[1]).Length
                held.append(dict(hole=h, sk=sk, kind=kind, rot=rot, d=d, t=p.dot(d), n=n, off=off, u=u,
                                 share=d1 / (d1 + d2) if d1 + d2 > TOL else 0.5))
        return held

    def move_blind_holes(self, held, feat, label, bid):
        """After the dress-up changed (H632): each held hole's sketch to the same place on the new face, its depth
        from the surface and its squareness kept. A spot the new face no longer has refuses the change saying so
        (G10); the caller's transaction takes the edit back."""
        if not held:
            return
        new = feat.Shape
        base = feat.Base[0].Shape
        for rec in held:
            sk, d = rec["sk"], rec["d"]
            name = rec["hole"].Label
            gone = OpError(f"{name} sits on {feat.Label}'s face of {label}, and that face has no room for it at the new size",
                           about=[bid])
            if rec["kind"] == "Cylinder":
                faces = [f for f in new.Faces if f.Surface.__class__.__name__ == "Cylinder"
                         and abs(unit(f.Surface.Axis).dot(d)) > 1 - 1e-6]
                if not faces:
                    raise gone
                def gap(f):
                    a = f.Surface.Center - rec["A"]
                    return (a - d * a.dot(d)).Length
                face = min(faces, key=gap)
                cyl = face.Surface
                a = cyl.Center
                axis_pt = a + d * (rec["t"] - a.dot(d))
                surface = axis_pt + rec["nr"] * cyl.Radius
                if face.distToShape(Part.Vertex(surface))[0] > PICK_TOL:
                    raise gone
                pos = axis_pt + rec["nr"] * (rec["rad"] + cyl.Radius - rec["r"])
                rot = rec["rot"]
            else:
                cands = []
                for f in new.Faces:
                    if f.Surface.__class__.__name__ != "Plane" or _near(base, f.CenterOfMass) <= PICK_TOL:
                        continue
                    lines = _long_lines(f)
                    if len(lines) >= 2 and abs(unit(lines[0][1]).dot(d)) > 1 - 1e-6:
                        cands.append((_outward(f, new).dot(rec["n"]), f, lines[:2]))
                cands = [x for x in cands if x[0] > 0.5]
                if not cands:
                    raise gone
                dot, face, lines = max(cands, key=lambda x: x[0])
                lines.sort(key=lambda e: e[0].dot(rec["u"]))
                qs = [_at_axial(e, d, rec["t"]) for e in lines]
                surface = qs[0] + (qs[1] - qs[0]) * rec["share"]
                if face.distToShape(Part.Vertex(surface))[0] > PICK_TOL:
                    raise gone
                n = _outward(face, new)
                pos = surface + n * rec["off"]
                rot = rec["rot"]
                if rec["n"].cross(n).Length > 1e-9:      # Rotation(a, b) of two equal directions is NaN
                    rot = App.Rotation(rec["n"], n).multiply(rot)
            sk.Placement = App.Placement(pos, rot)
        self.doc.recompute()
        for rec in held:
            h = rec["hole"]
            before = h.BaseFeature.Shape.Volume if h.BaseFeature is not None else 0.0
            if not h.isValid() or h.Shape.isNull() or not h.Shape.Solids or before - h.Shape.Volume < 1e-6:
                raise OpError(f"{h.Label} would no longer cut {label} on {feat.Label}'s face at the new size", about=[bid])

    def reseat_through_holes(self):
        """After every native op (model.apply, H444): a through hole's sketch back on the board's surface. A step put in
        before the hole (a pull made while stepped back, a thicker board) can bury the old face in new material, or a
        cut can take it away; FreeCAD's Through all drills from the sketch plane, so the hole would stop short or start
        in the air. The face is found again by geometry (A03): along the hole's axis, the outer end of the material
        the sketch now sits in, or, with air in front of it, the next surface behind. With no material on the axis at
        all, the sketch stays and the hole removes nothing. A blind hole keeps its depth from the face it was drilled
        on, so it doesn't move. Returns the BodyIds of boards whose holes moved."""
        moved = []
        # A model with no Hole has nothing to reseat: FreeCAD finds them by type, cheaper than walking every Body (H468).
        bodies = {b.Name for h in self.doc.findObjects(Type="PartDesign::Hole")
                  if (b := h.getParentGeoFeatureGroup()) is not None}
        if not bodies:
            return moved
        for body in (o for o in self.doc.findObjects(Type="PartDesign::Body") if o.Name in bodies):
            for h in [f for f in body.Group if f.TypeId == "PartDesign::Hole"]:
                if not getattr(h, "SSOp", "") or h.DepthType != "ThroughAll" or not h.Profile:
                    continue
                base = h.BaseFeature
                if base is None or base.Shape.isNull() or not base.Shape.Solids:
                    continue
                sk = h.Profile[0]
                at = _surface_along(base.Shape, sk.Placement.Base, sk.Placement.Rotation.multVec(V(0, 0, 1)))
                if at is None:
                    continue
                sk.Placement = App.Placement(at, sk.Placement.Rotation)
                self.doc.recompute()                 # later holes read this one's shape
                bid = getattr(body, "BodyId", "")
                if bid and bid not in moved:
                    moved.append(bid)
        return moved


def _on_surface(shape, p):
    """Whether `p` (body coordinates) is on `shape`'s surface. A hole goes in under the trailing fillets and chamfers
    (H394) only where its face is there before them: a dress-up's own face (a rounded or chamfered edge) isn't, so a
    hole on one goes after it (H629)."""
    return Part.Compound(shape.Faces).distToShape(Part.Vertex(p))[0] <= PICK_TOL


def _surface_along(shape, c, n, step=0.01):
    """Where a through hole's sketch at `c`, facing out along `n`, belongs on `shape` (body coordinates), or None
    when it is on the surface already (material behind it, air in front) or no material is on its axis."""
    solid_in_front = shape.isInside(c + n * step, TOL, False)
    solid_behind = shape.isInside(c - n * step, TOL, False)
    if solid_behind and not solid_in_front:
        return None
    reach = shape.BoundBox.DiagonalLength + (c - shape.BoundBox.Center).Length
    axis = Part.makeLine(c - n * reach, c + n * reach)
    runs = []
    for e in axis.common(shape).Edges:
        ts = sorted((v.Point - c).dot(n) for v in e.Vertexes)
        runs.append((ts[0], ts[-1]))
    if solid_in_front:                         # buried: out to where the material it sits in ends
        ends = [t1 for t0, t1 in runs if t0 <= step and t1 > 0]
        t = max(ends) if ends else None
    else:                                      # in the air: back to the next surface behind it
        ends = [t1 for t0, t1 in runs if t1 <= step]
        t = max(ends) if ends else None
    if t is None or abs(t) < TOL:
        return None
    return c + n * t


def _near(shape, p):
    return Part.Compound(shape.Faces).distToShape(Part.Vertex(p))[0]


def _outward(face, shape):
    """A flat face's normal pointing out of `shape` (the side with no material)."""
    n = unit(face.Surface.Axis)
    return n * -1 if shape.isInside(face.CenterOfMass + n * 0.01, TOL, False) else n


def _long_lines(face):
    """A flat face's two longest straight borders that run the same way -> [(point, direction)], longest first."""
    lines = [(e.Length, e.Vertexes[0].Point, e.Vertexes[-1].Point - e.Vertexes[0].Point) for e in face.Edges
             if e.Curve.__class__.__name__ == "Line"]
    lines.sort(key=lambda x: -x[0])
    if not lines:
        return []
    d = unit(lines[0][2])
    same = [(pt, dv) for _, pt, dv in lines if abs(unit(dv).dot(d)) > 1 - 1e-6]
    return same


def _foot(p, line):
    pt, dv = line
    dv = unit(dv)
    return pt + dv * (p - pt).dot(dv)


def _plain_order(lines):
    return lines[1][0] - lines[0][0] - unit(lines[0][1]) * (lines[1][0] - lines[0][0]).dot(unit(lines[0][1]))


def _at_axial(line, d, t):
    """The point on `line` whose coordinate along `d` is `t`."""
    pt, dv = line
    dv = unit(dv)
    return pt + dv * ((t - pt.dot(d)) / dv.dot(d))
