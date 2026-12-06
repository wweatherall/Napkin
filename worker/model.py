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


class Model(*action_mixins()):
    """Napkin operations on a FreeCAD document. Holds no state of its own."""

    def __init__(self, doc):
        self.doc = doc

    # ---------- reading the document ----------
    def bodies(self):
        out = {}
        for o in self.doc.Objects:
            if getattr(o, "SSRole", None) == "body" and o.BodyId:
                out[o.BodyId] = o
        return out

    def body(self, bid):
        obj = self.bodies().get(bid)
        if obj is None:
            raise OpError(f"unknown body '{bid}'", about=[bid])
        return obj

    def assemblies(self):
        return {o.AssemblyId: o for o in self.doc.Objects if getattr(o, "SSRole", None) == "assembly"}

    def row_sources(self):
        """The BodyIds that have rows copied from them: one pass over the document, for `row_of` (H265)."""
        return {a.SSSource for a in self.doc.Objects if getattr(a, "SSRole", "") == "array"}

    def row_of(self, obj, sources):
        """The row a board belongs to (its source's BodyId), or "": `arrays_of(obj)[0].SSSource`, without
        scanning the document per board (every holder `arrays_of` returns has that SSSource)."""
        name = getattr(obj, "SSArray", "")
        src = self.doc.getObject(name).SSSource if name else getattr(obj, "BodyId", None)
        return src if src in sources else ""

    def assembly_of(self, obj):
        """The assembly a board is in (a FreeCAD group of boards, T20), or None."""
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
        return obj.TypeId == "App::Link"

    @staticmethod
    def is_mirror(obj):
        return obj.TypeId == "Part::Mirroring"

    @staticmethod
    def mirror_source(m):
        """The body a mirror reflects, stepping over the wrapper a component instance gets (mirror_input)."""
        s = m.Source
        if getattr(s, "SSRole", None) == "mirror-input":
            s = s.Links[0]
        return s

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

    @classmethod
    def world_shape(cls, obj):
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
        return obj.LinkedObject if self.is_instance(obj) else obj

    def edit_frame(self, obj):
        """Container that an edit on `obj` lands in, and the world -> container frame.
        Editing a mirrored copy edits its source with the tool mirrored back (A11 / I-series);
        editing a component instance edits the definition, through the instance's placement."""
        fr = Frame()
        while self.is_mirror(obj):
            fr.mirror(obj.Base, obj.Normal)
            obj = self.mirror_source(obj)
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
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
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
            for edge in wire.Edges:
                curve = edge.Curve
                if isinstance(curve, Part.Line):
                    p0, p1 = edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)
                    p0, p1 = V(p0.x, p0.y, 0.0), V(p1.x, p1.y, 0.0)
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
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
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

    def pd_pad(self, body, profile, length, label, *, reversed_dir=False, oid=""):
        pad = body.newObject("PartDesign::Pad", "Pad")
        set_label(pad, label)
        pad.Profile = profile
        pad.Length = abs(length)
        pad.Reversed = bool(reversed_dir)
        pad.Refine = True
        profile.Visibility = False
        if oid:
            add_props(pad, SSOp=oid, SSOps=oid)
        self.set_tip(body, pad)
        return pad

    def pd_pocket(self, body, profile, length, label, *, through=False, reversed_dir=False, oid="", tied_to=""):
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
        self.doc.recompute()  # Resolve native features and expressions before reading fit frames.
        fitted = plane_fit.refit_changed(self, fit_inputs)
        if fitted:
            self.doc.recompute()  # One recompute for the entire affected fit batch.
            changed = list(dict.fromkeys(list(changed or []) + fitted))
        bad = [o.Label for o in self.doc.Objects if "Invalid" in o.State or "Error" in o.State]
        if bad:
            raise OpError(f"FreeCAD couldn't recompute: {', '.join(bad[:3])}")
        return changed


# The op types: one per op_<type> method, in Model or a mixin (an op's handler is its op_ method; helpers aren't
# named op_).
Model.HANDLERS = frozenset(n[3:] for n in dir(Model) if n.startswith("op_"))
