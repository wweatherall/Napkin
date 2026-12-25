"""Rectangles and Push/Pull: new boards, cuts and joins, through-cuts (I24), pocket-floor ties (T59).

Auto-discovered `PushActions`: handles rect, rectangle/circle/polygon/line-profile/region pushes, through-cuts
(`SSThrough`, `Type = ThroughAll`), pocket-floor ties (`_find_floor_cutter`, `links.follow_pocket_floor`,
`SSTiedTo`, `_detach_floor_cuts`), `edge_fit`, and `resize_stock` (returning sibling `BodyId`s via
`plane_fit.family_bodies`)."""
import json
import math
import re
import FreeCAD as App
import Part
import later_steps
from board_kinds import (is_array_assembly, is_board, is_component, is_folder, is_row, linear_host_body, linear_row_of,
                         outside_dependents, outside_pieces, outside_tip, row_answers, row_host)
from common import NORMAL_TOL, Frame, OpError, TOL, V, add_props, board_label, rotation_from, unit, vec
from naming import set_label
from outside import is_outside_edit
from feature_stack import insertion, insertion_for


CONTRACTS = [
    {
        "type": "push_pull",
        "fields": {
            "target": {"kind": "Target"},
            "distance": {"kind": "float-convertible", "unit": "length", "min_abs": 0.001},
            "outside": {"required": False, "kind": "bool", "default": False},
            "through": {"required": False, "kind": "bool", "default": False},
            "to_face": {"required": False, "kind": "TieFace", "nullable": True},
            "reach": {"required": False, "kind": "[string]"},
            "tape": {"required": False, "kind": "TapeMeasure"},     # H620: the pull's length follows a tape reading
            # The handler reads these only to reject obsolete modes when truthy.
            "body": {"required": False, "kind": "any"},
            "edge_fit": {"required": False, "kind": "any"},
            "resize_stock": {"required": False, "kind": "any"},
            "note": {"required": False, "kind": "string", "ignored": True},
        },
        "refers_to": ["target.region.lines", "target.rect", "target.face.body", "to_face.body", "reach", "tape.a.body", "tape.b.body"],
        "creates": ["id"],
        "tool": "viewport/tools/push_tool.gd",
    },
    {
        "type": "rect",
        "fields": {
            "plane": {"required": True, "kind": "Plane"},
            "size": {"required": True, "kind": "[number, number]", "unit": "length", "movement": "PlaneLocal"},
            "corner": {"required": False, "kind": "[number, number]", "unit": "length", "movement": "PlaneLocal", "default": [0, 0]},
            "x": {"required": False, "kind": "[number, number, number]", "unit": "number", "movement": "Direction"},
        },
        "refers_to": ["plane.on.body"],
        "creates": ["id"],
        "tool": "viewport/tools/rect_tool.gd",
    },
    {
        "type": "untie",      # H699: Untie on the view's right-click menu: one tie (by its live tie id) or every tie
        "fields": {
            "body": {"required": True, "kind": "string"},
            "tie": {"required": False, "kind": "string", "default": ""},
            "note": {"required": False, "kind": "string", "ignored": True},   # why, for the history (H743)
        },
        "refers_to": ["body"],
        "creates": ["id"],
        "tool": "viewport/menus.gd",
    },
]


SHARE_UNTIED = ("Couldn't keep this share linked: the end has to be square to the other board's face, that share of "
                "the way there (T345)")

class PushActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    # ---------- helpers ----------
    @staticmethod
    def _axis_of(u):
        return next((i for i in range(3) if abs(abs(u[i]) - 1.0) < 1e-6), None)

    @staticmethod
    def _has_expr(obj, prop):
        return any(path.lstrip(".") == prop for path, _ in getattr(obj, "ExpressionEngine", []))

    # ---------- operations ----------
    @staticmethod
    def _pd_pocket_dir(pock):
        prof = getattr(pock, "Profile", None)
        if not prof or prof[0] is None:
            return None, None
        sk = prof[0]
        sz = unit(sk.Placement.Rotation.multVec(V(0, 0, 1)))
        return sk, (sz if pock.Reversed else sz * -1)

    @staticmethod
    def _pd_point_in_pocket_profile(sk, point):
        """Check whether `point` (in body-local coords) projects inside `sk`'s closed profile wires."""
        if sk.Shape is None or sk.Shape.isNull():
            return False
        sz = unit(sk.Placement.Rotation.multVec(V(0, 0, 1)))
        p_proj = point - sz * (point - sk.Placement.Base).dot(sz)
        vtx = Part.Vertex(p_proj)
        for w in sk.Shape.Wires:
            if not w.isClosed():
                continue
            try:
                f = Part.Face(w)
                if f.distToShape(vtx)[0] <= TOL:
                    return True
            except Exception:
                continue
        return False

    def _find_floor_cutter(self, container, direction, face_normal, point, *, include_outside=False):
        """Find the first PartDesign::Pocket cutter in container whose far end is the floor at (point, face_normal)."""
        u = unit(direction)
        if unit(face_normal).dot(u) > -NORMAL_TOL:
            return None
        patterns = {}
        for o in container.Group:
            if o.TypeId == "PartDesign::LinearPattern":
                for orig in getattr(o, "Originals", []):
                    patterns[orig.Name] = o
        for b in container.Group:
            if b.TypeId != "PartDesign::Pocket":
                continue
            if getattr(b, "SSOutsideTarget", "") and not include_outside:
                continue
            if getattr(b, "SSThrough", False) or getattr(b, "Type", "") == "ThroughAll" or self._has_expr(b, "Length2"):
                continue
            sk, sd = self._pd_pocket_dir(b)
            if sk is None or (sd - u).Length > 1e-6:
                continue
            if abs((point - sk.Placement.Base).dot(sd) - b.Length.Value) <= TOL:
                if self._pd_point_in_pocket_profile(sk, point):
                    return b
                lp = patterns.get(b.Name)
                if lp is not None and int(getattr(lp, "Occurrences", 1)) > 1:
                    step = getattr(lp, "SSCutStep", V())
                    if any(self._pd_point_in_pocket_profile(sk, point - step * k) for k in range(1, int(lp.Occurrences))):
                        return b
        return None

    def _detach_floor_cuts(self, board, face_normal, point):
        """Pushing a tied pocket's floor, or a tied pull's end (T334), again detaches it, keeping its current length (I26b)."""
        c, fr = self.edit_frame(board)
        p = fr.pt(point)
        fn = unit(fr.dir(face_normal))
        for b in c.Group:
            pad = b.TypeId == "PartDesign::Pad" and getattr(b, "SSTiedBoard", "")
            if not pad and (b.TypeId != "PartDesign::Pocket" or not getattr(b, "SSTiedTo", "")):
                continue
            sk, sd = self._pd_end_dir(b)
            # a pocket's floor faces back against its cut; a pulled piece's end faces along its pull (T334)
            if sk is None or (fn.dot(sd) < NORMAL_TOL if pad else fn.dot(sd) > -NORMAL_TOL):
                continue
            if (abs((p - sk.Placement.Base).dot(sd) - b.Length.Value) <= TOL
                    and self._pd_point_in_pocket_profile(sk, p)):
                self.break_length_link(b, b.Length.Value)

    @staticmethod
    def _pd_pocket_floor_center(sk, sd, depth):
        """Floor center of a PartDesign::Pocket in body-local coordinates."""
        if sk.Shape is not None and not sk.Shape.isNull():
            center = sk.Shape.BoundBox.Center
            sz = unit(sk.Placement.Rotation.multVec(V(0, 0, 1)))
            base = center - sz * (center - sk.Placement.Base).dot(sz)
        else:
            base = sk.Placement.Base
        return base + sd * depth

    @staticmethod
    def _pull_tie_id(bid, feat):
        return f"pocket:{bid}:{getattr(feat, 'SSOp', '') or feat.Name}"

    def untie_pulls(self, bid, which=""):
        """Untie on a pull or cut that ends on a face or another cut's floor: its Length stays as it is, a plain
        number. Whether any did."""
        ids = {t["id"] for t in self.pocket_ties() if t["board"] == bid and which in ("", t["id"])}
        if not ids:
            return False
        import plane_fit
        for feat in plane_fit._def(self.body(bid))[0].Group:
            if (getattr(feat, "SSTiedBoard", "") or getattr(feat, "SSTiedTo", "")) and self._pull_tie_id(bid, feat) in ids:
                self.break_length_link(feat, feat.Length.Value)
        return True

    def pocket_ties(self, bodies=None):
        """All live pocket-floor and face-following blind-pocket ties in world coordinates (H343, T63). `part` is the
        pull or cut that follows, by its name in FreeCAD."""
        import plane_fit
        bodies = self.bodies() if bodies is None else bodies
        out = []
        r3 = lambda v: [round(float(v.x), 6) + 0.0, round(float(v.y), 6) + 0.0, round(float(v.z), 6) + 0.0]
        for bid, obj in bodies.items():
            dfn, placement = plane_fit._def(obj)
            if dfn is None:
                continue
            for pock in dfn.Group:
                tied_board = getattr(pock, "SSTiedBoard", "") or ""
                tied_to = getattr(pock, "SSTiedTo", "") or ""
                is_pad = pock.TypeId == "PartDesign::Pad"
                if is_pad and not tied_board or pock.TypeId not in ("PartDesign::Pocket", "PartDesign::Pad"):
                    continue
                if not tied_board and not (tied_to and self._has_expr(pock, "Length")):
                    continue
                sk, sd = self._pd_end_dir(pock)
                if sk is None:
                    continue
                floor_local = self._pd_pocket_floor_center(sk, sd, pock.Length.Value)
                world_pt = placement.multVec(floor_local)
                world_n = unit(placement.Rotation.multVec(sd if is_pad else -sd))
                if tied_board:
                    source_id = getattr(pock, "SSTieSource", "") or ""
                    if source_id and source_id != bid:
                        continue
                    target = bodies.get(tied_board)
                    if target is None:
                        continue
                    found = self._find_face_tie(target, pock, placement.multVec(sk.Placement.Base),
                                                unit(placement.Rotation.multVec(sd)))
                    if found.status == "gone":
                        continue
                    t_pt, t_n = found.point, found.normal
                    t_pt = world_pt - t_n * (world_pt - t_pt).dot(t_n)
                    out.append({
                        "id": self._pull_tie_id(bid, pock),
                        "kind": "pad_face" if is_pad else "pocket_face",
                        "board": bid,
                        "label": target.Label,
                        "part": pock.Label,
                        "point": r3(world_pt),
                        "normal": r3(world_n),
                        "target_board": tied_board,
                        "target_face": {"point": r3(t_pt), "normal": r3(t_n)},
                    })
                else:
                    floor = next(
                        (o for o in dfn.Group
                         if o.TypeId == "PartDesign::Pocket"
                         and (getattr(o, "SSOp", "") == tied_to or o.Name == tied_to)),
                        None,
                    )
                    if floor is None:
                        continue
                    fsk, fsd = self._pd_pocket_dir(floor)
                    if fsk is None:
                        continue
                    t_local = self._pd_pocket_floor_center(fsk, fsd, floor.Length.Value)
                    t_pt = placement.multVec(t_local)
                    t_n = unit(placement.Rotation.multVec(-fsd))
                    out.append({
                        "id": self._pull_tie_id(bid, pock),
                        "kind": "pocket_floor",
                        "board": bid,
                        "label": f"the floor of {floor.Label}",
                        "part": pock.Label,
                        "point": r3(world_pt),
                        "normal": r3(world_n),
                        "target_board": bid,
                        "target_face": {"point": r3(t_pt), "normal": r3(t_n)},
                    })
        return out

    def op_rect(self, op):
        rid = op["id"]
        if self.rect_obj(rid) is not None:
            raise OpError(f"rect id '{rid}' already exists", about=[rid])
        origin, x, y, n, on = self.plane_from(op["plane"])
        if op.get("x") is not None:
            rx = vec(op["x"])
            rx = rx - n * rx.dot(n)
            if rx.Length < TOL:
                raise OpError("rect x axis is degenerate")
            x = unit(rx)
            y = unit(n.cross(x))
        u, v = op.get("corner", [0, 0])
        w, h = op["size"]
        if w <= 0 or h <= 0:
            raise OpError("rect size must be positive")
        pl = self.plane_feature(origin + x * u + y * v, x * w, y * h, rid)
        add_props(pl, RectId=rid, OnBody=on)
        self.group("Rectangles", "Rectangles").addObject(pl)
        return []

    def _resolve_push_target(self, tgt, shape=None):
        """Resolve a push_pull or new_board target dict into (world_face, n, on, pl, geom)."""
        if "held" in tgt:                            # an outside cut or pull going back on its copy (outside.py)
            return (*tgt["held"], None, False, None)
        if "rect" in tgt:
            pl = self.rect_obj(tgt["rect"])
            if pl is None:
                raise OpError(f"unknown rect '{tgt['rect']}'", about=[tgt["rect"]])
            polygonal = getattr(pl, "SSRole", "") == "line-profile"
            ngon = getattr(pl, "SSRole", "") == "polygon-profile"
            rect_sketch = getattr(pl, "SSRole", "") == "rect-profile"
            circular = pl.TypeId == "Sketcher::SketchObject" and not ngon and not rect_sketch
            if polygonal:
                world_face = pl.Shape.Faces[0]
                n = world_face.normalAt(0, 0)
                geom = ("poly", None)
            elif ngon:
                p0, ex, ey, n, radius, sides = self.polygon_world(pl)
                corners = [p0 + (ex * math.cos(2 * math.pi * i / sides) + ey * math.sin(2 * math.pi * i / sides)) * radius
                           for i in range(sides)]
                world_face = Part.Face(Part.makePolygon(corners + corners[:1]))
                geom = ("ngon", (p0, ex, ey, radius, sides))
            elif circular:
                p0, ex, ey, n, radius = self.circle_world(pl)
                world_face = Part.Face(Part.Wire([Part.makeCircle(radius, p0, n)]))
                geom = ("circle", (p0, ex, ey, radius))
            else:
                p0, ex, ey, n = self.rect_world(pl)
                world_face = Part.Face(Part.makePolygon([p0, p0 + ex, p0 + ex + ey, p0 + ey, p0]))
                geom = ("rect", (p0, ex, ey))
            on = pl.OnBody
            loose = any(is_folder(g) for g in pl.InList)
        elif "face" in tgt:
            _, world_face, n = self.resolve_face(tgt["face"], shape)
            on = tgt["face"]["body"]
            pl, loose, geom = None, False, None
        elif "region" in tgt:
            world_face, n = self.region_face(tgt["region"])
            on, pl, loose, geom = "", None, False, None
        else:
            raise OpError("push needs a profile, face or closed region")

        if "region" in tgt:
            known = {getattr(o, "SSLineId", "") or getattr(o, "RectId", "") for o in self.doc.Objects}
            known.discard("")
            if any(lid not in known for lid in tgt["region"].get("lines", [])):
                raise OpError("region refers to a missing drawing")
            source = world_face
            if "face" in tgt or "rect" in tgt:     # a region alone is already world_face, built above
                world_face, region_n = self.region_face(tgt["region"])
                if n.dot(region_n) < 0.999999:
                    raise OpError("region normal differs from target plane")
                world_face = self.native_region(source, world_face, tgt["region"])
                if abs(source.common(world_face).Area - world_face.Area) > max(TOL, world_face.Area * 1e-6):
                    raise OpError("region leaves its target face")
            else:
                ids = set(tgt["region"].get("lines", []))
                drawings = [edge for obj in self.doc.Objects
                            if getattr(obj, "SSLineId", "") in ids or getattr(obj, "RectId", "") in ids
                            for edge in Part.getShape(obj).Edges]
                if any(not isinstance(e.Curve, Part.Line) for e in drawings):
                    sheet = self.ground_region_sheet(world_face, n, drawings)
                    world_face = self.native_region(sheet, world_face, tgt["region"], is_ground=True)
            pl = None  # materialize this region, never extrude the whole source profile
        return world_face, n, on, pl, loose, geom

    @staticmethod
    def corner_nearest(points, origin):
        """A48: of a board's corners, the one nearest `origin` (the first wins a tie). A piece pulled off a board's
        face starts at its drawing's corner nearest its component's origin (`_new_board_op`). Separated from its
        component (op `ungroup`, H293), it starts at its corner nearest the model's origin: `rebase_at_corner`
        calls this with origin (0, 0, 0), keeping the board where it is in the world."""
        best = None
        for p in points:
            if best is None or (p - origin).Length < (best - origin).Length - TOL:
                best = p
        return best

    @classmethod
    def _rect_from_corner(cls, geom, origin):
        """The same rectangle drawn from its corner nearest `origin` (A48), its two sides kept in the same turn."""
        p0, ex, ey = geom[1]
        starts = [(p0, ex, ey), (p0 + ex, ey, ex * -1), (p0 + ex + ey, ex * -1, ey * -1), (p0 + ey, ey * -1, ex)]
        corner = cls.corner_nearest([s[0] for s in starts], origin)
        return ("rect", next(s for s in starts if (s[0] - corner).Length < TOL)) + geom[2:]

    def _board_pose(self, world_face, n, pl, geom, tgt, near=None):
        """Where a new board is and which way it faces (A47): a rectangle's start corner, a circle's or polygon's
        centre, a line-drawn outline's first point, a face's lowest corner in its own axes; z along the drawing's
        normal, x along the drawing's own x (a line drawing or a face: world X on a level plane, level otherwise).
        `near` (A48, a piece pulled into a component): an outline's start is its corner nearest that point instead
        (a rectangle is re-drawn from that corner by `_rect_from_corner`; a circle or polygon keeps its centre)."""
        if pl is not None and geom[0] != "poly":
            p0, ex, ey = geom[1][0], geom[1][1], geom[1][2]
            return App.Placement(p0, rotation_from(unit(ex), unit(ey), unit(ex.cross(ey))))
        x = V(1, 0, 0) if abs(n.z) > 0.9 else unit(V(0, 0, 1).cross(n))
        x = unit(x - n * x.dot(n))
        y = n.cross(x)
        if near is not None:
            start = self.corner_nearest([v.Point for v in world_face.OuterWire.OrderedVertexes], near)
        elif "region" in tgt:
            start = vec(tgt["region"]["outline"][0])
        elif pl is not None:
            start = world_face.OuterWire.OrderedVertexes[0].Point
        else:
            pts = [v.Point for v in world_face.Vertexes] or [world_face.CenterOfMass]
            start = x * min(p.dot(x) for p in pts) + y * min(p.dot(y) for p in pts) + n * pts[0].dot(n)
        return App.Placement(start, rotation_from(x, y, n))

    def face_support(self, obj):
        """The board whose face `obj` rides, or None."""
        if (obj.TypeId == "PartDesign::Body" and getattr(obj, "MapMode", "") == "FlatFace"
                and getattr(obj, "AttachmentSupport", None)):
            support = obj.AttachmentSupport[0][0]
            if getattr(support, "BodyId", ""):
                return support
            if getattr(support, "SSRole", "") == "mirror-placed-source":
                return support.LinkedObject
            return self.bodies().get(getattr(support, "SSMirrorOf", ""))      # a copy in a row (placed_source)
        return None

    def move_attached_piece(self, obj, turn, moving_names):
        """Apply a world motion through the attachment offset, once per selected chain."""
        support = self.face_support(obj)
        if support is None:
            return False
        while support is not None:
            if support.Name in moving_names:
                return True
            support = self.face_support(support)
        world = obj.getGlobalPlacement()
        after = turn.multiply(world)
        n = world.Rotation.multVec(V(0, 0, 1))
        if getattr(obj, "SSAttachTie", "") and (after.Rotation.multVec(V(0, 0, 1)).dot(n) < 1 - 1e-9
                                                 or abs((after.Base - world.Base).dot(n)) > TOL):
            # H699: a piece drawn on a face (its attach tie made under the switches in SSAttachTie) moved off that
            # face lets go, as a tied end does; with move_unties off the move is refused.
            if not json.loads(obj.SSAttachTie).get("move_unties", True):
                target = self.face_support(obj)
                raise OpError(f"{obj.Label} is tied to {target.Label} that way: untie it to move it there",
                              about=[obj.BodyId])
            parent = world.multiply(obj.Placement.inverse())
            obj.MapMode = "Deactivated"
            obj.AttachmentSupport = []
            obj.SSAttachTie = ""
            obj.Placement = parent.inverse().multiply(after)
            return True
        obj.AttachmentOffset = obj.AttachmentOffset.multiply(world.inverse()).multiply(turn).multiply(world)
        return True

    def attach_pulled_piece(self, piece, source, profile, normal, pose):
        """Pick by overlap in the drawing plane. FreeCAD maintains the resulting subelement link."""
        candidates = []
        for index, face in enumerate(self.world_shape(source).Faces, 1):
            if not isinstance(face.Surface, Part.Plane) or face.normalAt(0, 0).dot(normal) < NORMAL_TOL:
                continue
            if abs((face.CenterOfMass - profile.CenterOfMass).dot(normal)) <= TOL:
                overlap = face.common(profile).Area
                if overlap > TOL * TOL:
                    candidates.append((overlap, index))
        if not candidates:
            raise OpError("the drawn profile no longer overlaps its support face", about=[source.BodyId])
        index = max(candidates)[1]
        piece.addExtension("Part::AttachExtensionPython")
        piece.AttachmentSupport = [(source, f"Face{index}")]
        piece.MapMode = "FlatFace"
        self.doc.recompute()
        piece.AttachmentOffset = piece.getGlobalPlacement().inverse().multiply(pose)

    def op_untie(self, op):
        """Untie (H699): the board keeps its size and place, and stops following what it was tied to, of any kind."""
        import plane_fit
        board = self.body(op["body"])
        if not plane_fit.untie(self, board, op.get("tie", "")):
            raise OpError(f"{board.Label} isn't tied to anything", about=[op["body"]])
        return plane_fit.family_bodies(self, board) or [op["body"]]

    def _new_board_op(self, op):
        """Create a new board from a profile or region, optionally fitted to another board (I74)."""
        d = float(op["distance"])
        if abs(d) < TOL:
            raise OpError("distance is zero")
        tgt = op["target"]
        oid = op["id"]
        bid = op["body"]
        if not bid:
            raise OpError("new_board needs a body id")
        fit = op.get("fit")
        to_face = op.get("to_face")      # T345: a separate piece a share of the way to another board's face
        if to_face is not None and (fit or op.get("outside") or op.get("group") or op.get("share_piece")):
            raise OpError("to_face on a new board is only for a plain or separate piece; use fit for an end on the face")
        if to_face is not None and not to_face.get("body"):
            raise OpError("to_face on a new board needs the board whose face it is")
        self.tie_factor(to_face)
        world_face, n, on, pl, loose, geom = self._resolve_push_target(tgt)
        if self.touch_of(pl, tgt) is not None:
            raise OpError("a drawing on a curved face pulls in or out of that board; a separate piece can't sit on it",
                          about=[on] if on else [])
        group = op.get("group", "")
        outside = self._push_outside_scope(on) if op.get("outside") else None
        if outside is not None and (group or op.get("assembly") or op.get("share_piece") or fit):
            raise OpError("an outside piece belongs to the row or instance it was pulled from")
        if group and not on:
            raise OpError("a new component needs the board the shape was drawn on")
        near = self._component_origin(op, on) if on and (group or op.get("assembly")) else None
        support = op.get("support")
        if support:
            if on != support or group or outside is not None or d < 0:
                raise OpError("a separate piece needs the face it was drawn on", about=[support])
            if near is None:
                near = self.board_position(self.body(on))
        if near is not None and geom and geom[0] == "rect":
            geom = self._rect_from_corner(geom, near)
        # A47: the board holds its whole pose (where the drawing started, which way it faces); the drawing sits
        # at zero inside it, so the extrusion runs along the board's own z.
        pose = self._board_pose(world_face, n, pl, geom, tgt, near)
        c = self.new_board(bid, pose)
        import plane_fit
        switches = plane_fit.tie_switches(op)
        if switches:
            add_props(c, SSTies="", SSAttachTie="")   # H699: where its ties to other boards live (made now, for undo)
        fr = Frame()
        fr.into(pose)
        sk_label = f"{c.Label} sketch"
        if pl is not None and geom[0] != "poly":
            kind, args = geom
            zero, ex, ey = V(0, 0, 0), fr.dir(args[1]), fr.dir(args[2])
            sk_pose = App.Placement(zero, rotation_from(unit(ex), unit(ey), unit(ex.cross(ey))))
            if kind == "ngon":
                sk = pl if loose else self.polygon_feature(zero, ex, ey, args[3], args[4], sk_label)
                base = self.pd_adopt_sketch(c, sk, sk_pose, sk_label)
            elif kind == "circle":
                sk = pl if loose else self.circle_feature(zero, ex, ey, args[3], sk_label)
                base = self.pd_adopt_sketch(c, sk, sk_pose, sk_label)
            else:
                base = self.pd_rect_sketch(
                    c, zero, ex, ey, sk_label,
                    rect_id=tgt["rect"] if loose else "", on_body=on if loose else "",
                )
                if loose:
                    self._remove_loose_drawing(pl)
        else:
            local = world_face.copy()
            where, local.Placement = local.Placement, App.Placement()   # a face read off a board carries its place
            local.transformShape(pose.inverse().multiply(where).toMatrix(), True)   # baked in: the face sits at zero
            base = self.pd_profile_sketch(c, local, sk_label, pose=App.Placement())
            if loose and pl is not None:
                add_props(base, RectId=tgt["rect"], OnBody=on)
                self._remove_loose_drawing(pl)
        pad = self.pd_pad(c, base, abs(d), "Push", reversed_dir=(d < 0), oid=oid)
        if to_face is not None:
            # A separate piece tied like a joined pull (H600): its own Pad's end keeps its share of the way (T345)
            factor = self.tie_factor(to_face)
            toward = (1 if d > 0 else -1) * (1 if factor > 0 else -1)   # ÷-2 ends away from the face
            stop = self._parallel_face_stop(c, world_face, n * toward, abs(d) / abs(factor), to_face)
            if stop is None and self.tie_factor(to_face) != 1.0:
                raise OpError(SHARE_UNTIED)     # ÷2 means nothing without the face it is half of (T345)
            if stop is not None:
                self.tie_to_face(pad, bid, stop, to_face, d)
        assembly = op.get("assembly")
        share_piece = op.get("share_piece", False)
        source = self.body(on) if share_piece and on and (group or assembly) else None
        siblings = self.linked_instances(source) if source is not None else []
        changed = [bid]
        copies = op.get("copies")
        every = (self._piece_on_every_copy(c, on, world_face, n, pose, copies)
                 if support and copies is not None else None)
        if every is not None:                    # A73: inside a linked set, on every copy
            changed = list(dict.fromkeys([bid] + every))
            support = None
        elif outside is not None:
            frame = self._outside_frame(outside)
            self.follow_frame(c, frame, pose)
            self._tag_outside_scope(c, outside)
            if row_answers(outside).piece_stacks:
                self._stack_outside_piece(c, outside, frame, oid)
        elif siblings:                           # A50: both boards keep their own shared definitions
            changed = self.attach_linked_pull(source, c, siblings, group, self.pulled_assembly_name(group), assembly)
        elif group:                              # A53 (⌥): separate Body, both in one App::Part component
            on_obj = self.body(on)
            if not self.board(on_obj).is_mirror and self.board(c).is_body:
                comp = self.doc.addObject("App::Part", "Component")
                set_label(comp, self.pulled_assembly_name(group))
                add_props(comp, AssemblyId=group, SSRole="assembly", SSKind="component", SSPulledPiece=bid)
                comp.addObject(on_obj)
                comp.addObject(c)
                self.place_assembly(comp, anchor_id=on)
            else:
                self.op_make_assembly({"targets": [on, bid], "new_id": group, "name": self.pulled_assembly_name(group)})
                add_props(self.assemblies()[group], SSPulledPiece=bid)   # ungroup re-bases it (A48, H293)
            changed.append(on)
        elif assembly:                           # drawn inside an entered assembly: it joins it (T20)
            asm = self.assemblies().get(assembly)
            if asm is None:
                raise OpError(f"unknown assembly '{assembly}'", about=[assembly])
            if is_array_assembly(asm):
                support = None  # the station frame places this piece (T20)
                arr = asm.arr
                entries = self.draft_entries(arr)
                for e in entries:
                    if e.get("assembly_id") == assembly:
                        e.setdefault("extra_bodies", []).append(c.BodyId)
                        local_pl = self.draft_slot_local_placement(arr, asm.slot_idx, e)
                        station_pl = arr.Placement.multiply(local_pl)
                        self.follow_row_slot(c, arr, asm.slot_idx, e.get("station", ""),
                                                         extra_offset=c.Placement.Base - station_pl.Base)
                        break
                self._set_draft_entries(arr, entries)
            else:
                asm.addObject(c)
                if not support:
                    self.bind_assembly_member(c, asm)
        if support and switches.get("drawn_on_face", True):   # I125: a piece drawn on a face follows it
            self.attach_pulled_piece(c, self.body(on), world_face, n, pose)
            if switches:     # the switches its attach tie was made under (move_unties), as add_board_ties keeps
                c.SSAttachTie = json.dumps({"move_unties": switches["move_unties"]})
        self.doc.recompute()
        if not self.world_shape(c).Solids:
            raise OpError("the push didn't make a solid")
        if ("region" in tgt and "rect" not in tgt) or (loose and pl is not None and geom and geom[0] == "poly"):
            self.retire_pulled_lines(world_face, n, on, tgt, is_cut=False)
        if switches and not (group or outside is not None or every is not None or siblings):
            # I125: drawn between two boards' faces, or from a corner on another board's corner, it follows them
            plane_fit.add_board_ties(self, c, plane_fit.find_board_ties(self, c, switches), switches)
        if fit:
            fitted = plane_fit.apply(self, dict(body=bid, target_body=fit["target_body"], axis=2,
                                                face=fit["face"], fit_mode=fit.get("fit_mode", 0)))
            return list(dict.fromkeys(changed + fitted))
        return changed

    # ---------- A73 (H665): a separate piece pulled inside a linked set is made on every copy ----------
    def _piece_on_every_copy(self, piece, on, world_face, normal, pose, copies):
        """The one way an edit inside a row reaches every copy: it goes into what the row repeats. A joined pull or a
        cut already does (its feature goes into the board's Body, before the row's pattern); a separate piece is a
        Body of its own, so the row's definition becomes an App::Part holding the board and the piece, and the row's
        Draft link array repeats the Part. Every later edit of the piece, from any tool, is an edit of that one Body.
        No board moves: the Part sits at the origin and each part keeps its own placement and attachment (a row of a
        board attached to a face, or fitted to one, keeps both). `copies` maps each other member to its piece's id.
        Returns the boards that changed, or None when `on` isn't in a straight row (the piece lands once)."""
        member = self.body(on)
        ref = self.board(member)
        if ref.kind == "link" and self.linked_instances(member):
            return self._piece_on_every_link(piece, member, ref, world_face, normal, pose, copies)
        into = self._into_row_part(member)
        if into is None:
            return None
        arr, comp, board_body, to_def = into
        face = world_face.copy()
        face.Placement = to_def.multiply(face.Placement)
        piece.Placement = to_def.multiply(piece.Placement)
        piece.SSRole = "component-part"
        comp.addObject(piece)
        self.attach_pulled_piece(piece, board_body, face, to_def.Rotation.multVec(normal), to_def.multiply(pose))
        return self.join_row_part(arr, piece, board_body, on, piece.BodyId, copies, pulled=True)

    def _into_row_part(self, member):
        """The one way into what a row repeats (A73, I118): the row `member` stands in, as a row of an App::Part
        (made now if it repeats one Body: a LinearPattern or PolarPattern row turns into a Draft row of the Part,
        no board moved). Returns (row, Part, the part `member` is, world -> the Part's frame at `member`'s station),
        or None when `member` isn't a station of such a row."""
        ref = self.board(member)
        if not ref.is_station or ref.kind not in ("linear_station", "ortho_station", "point_station",
                                                  "polar_station", "polar_link_station"):
            return None
        arr = member.arr
        kind = row_answers(arr)
        board_body = ref.definition
        if kind.on_host:            # a Linear- or PolarPattern row: the Body is at its first copy's place, in the world
            frame = board_body.Placement
        else:                       # a Draft row: each part sits in the Part at the origin
            frame = board_body.Placement if self._row_part(arr) else App.Placement()
        to_def = frame.multiply(ref.world_placement.inverse())
        if kind.on_host:
            arr = self._row_of_part(arr) if kind.step == "pattern" else self._polar_row_of_part(arr)
        comp = self._row_part(arr)
        if comp is None:
            comp = self._part_for_row(board_body)
            arr.Base = comp
        return arr, comp, board_body, to_def

    def copy_in_row(self, op, turns):
        """Move's Copy or Rotate's copy made inside a row (op `detach`) goes into what the row repeats, so every copy
        has it, as a piece pulled there does (A73, H675): a link in the row's Part to the part copied, placed by
        each of `turns` (world placements, one per new copy). None when a target isn't a station of a row."""
        if not op.get("detach") or not op.get("targets"):
            return None
        sources = [self.body(t) for t in op["targets"]]
        if not all(self.board(s).is_station and self.board(s).kind in (
                "linear_station", "ortho_station", "point_station", "polar_station", "polar_link_station")
                for s in sources):
            return None
        new_ids = list(op.get("new_ids", []))
        changed = []
        for src in sources:
            bid = src.BodyId
            src = self.body(bid)            # an earlier target's conversion makes new stations
            world = self.board(src).world_placement
            arr, comp, sub, to_def = self._into_row_part(src)
            for k, turn in enumerate(turns):
                nid = new_ids.pop(0) if new_ids else f"{bid}_{k + 2}"
                link = self.doc.addObject("App::Link", "Copy")
                link.LinkedObject = sub
                comp.addObject(link)
                link.Placement = to_def.multiply(turn).multiply(world)
                set_label(link, board_label(nid))
                add_props(link, BodyId="", SSRole="component-part", SSHidden=False)
                self.doc.recompute()
                changed += self.join_row_part(arr, link, sub, bid, nid, {})
        return list(dict.fromkeys(changed))

    def _piece_on_every_link(self, piece, member, ref, world_face, normal, pose, copies):
        """A loose linked copy has no outside (I103 (3)): its piece is drawn on the shared definition. The piece's
        Body rides the definition's face, hidden, as the boards' definition is, and every copy gets a link to it
        that follows its own board (Placement = the board's, the piece's own place kept: LinkTransform), so a
        later change to the piece or the board shows on all of them (A73, H675)."""
        dfn = ref.definition
        to_def = dfn.Placement.multiply(member.Placement.inverse())
        face = world_face.copy()
        face.Placement = to_def.multiply(face.Placement)
        piece.Placement = to_def.multiply(piece.Placement)
        self.attach_pulled_piece(piece, dfn, face, to_def.Rotation.multVec(normal), to_def.multiply(pose))
        pid = piece.BodyId
        piece.SSRole = "definition"
        piece.Visibility = False
        changed = []
        for anchor in [member, *self.linked_instances(member)]:
            aid = anchor.BodyId
            nid = pid if anchor is member else (copies.get(aid) or self.linked_pull_id("piece", pid, aid))
            link = self.new_link(piece, nid, anchor.Placement)
            link.LinkTransform = True
            set_label(link, board_label(nid))
            add_props(link, SSPulledFrom=aid)
            self.follow_frame(link, anchor, anchor.Placement.multiply(dfn.Placement.inverse()))
            if (asm := self.assembly_of(anchor)) is not None:
                asm.addObject(link)
                self.bind_assembly_member(link, asm)
            changed += [aid, nid]
        return changed

    def join_row_part(self, arr, new_obj, anchor_body, drawn_on, new_id, copies, pulled=False):
        """A board made inside a station of a row of an App::Part is now one of the Part's parts (A73, H665): every
        station lists it, beside the part `anchor_body` it was made from. Its id on the station drawn on is
        `new_id`; on another, the window's (`copies`, by that station's anchor id) or one worked out from it.
        Returns the boards that changed."""
        changed, entries = [], []
        for e in self.draft_entries(arr):
            e = dict(e)
            parts = e.get("parts") or [{"id": e["id"], "body_name": anchor_body.Name, "label": e.get("label", ""),
                                         "hidden": bool(e.get("hidden", False)), "pulled_from": ""}]
            anchor = next((p["id"] for p in parts if p["body_name"] == anchor_body.Name), e["id"])
            pid = new_id if anchor == drawn_on else (copies.get(anchor) or self.linked_pull_id("piece", new_id, anchor))
            if "parts" not in e:
                e["assembly_id"] = self.linked_pull_id("assembly", new_id, e["id"])
                e["assembly_label"] = f"{e.get('label') or board_label(e['id'])} and piece"
            group = next((p["group"] for p in parts if p["id"] == anchor and p.get("group")), "")
            e["parts"] = parts + [{"id": pid, "body_name": new_obj.Name, "label": board_label(pid),
                                   "hidden": False, "pulled_from": anchor if pulled else "",
                                   **({"group": group} if group else {})}]
            entries.append(e)
            if not e.get("deleted") and not e.get("external"):
                changed.extend((anchor, pid))
        self._set_draft_entries(arr, entries)
        return list(dict.fromkeys(changed))

    def mirror_in_row(self, op):
        """A mirror made inside a row of an App::Part (op 28 in William's 203707: a tenon across its rail's middle)
        goes into the Part, so every copy has it (A73, H665). None when a target isn't a part of such a row."""
        sources = [self.body(t) for t in op["targets"]]
        if op.get("replace") or not sources or not all(
                self.board(s).is_station and s._part is not None and self._row_part(s.arr) is not None
                for s in sources) or len({(s.arr.Name, s.slot_idx) for s in sources}) > 1:
            return None     # parts of several stations: the row itself, mirrored from outside (H675)
        new_ids = list(op.get("new_ids", []))
        p, n = vec(op["plane"]["point"]), unit(vec(op["plane"]["normal"]))
        changed = []
        for src in sources:
            arr, sub = src.arr, src.LinkedObject
            station = src.Placement.multiply(sub.Placement.inverse())     # the station's frame, to the Part's
            back = station.inverse()
            nid = new_ids.pop(0) if new_ids else f"{src.BodyId}_m"
            m = self.doc.addObject("Part::Mirroring", "Mirror")
            self._row_part(arr).addObject(m)
            m.Base = back.multVec(p)
            m.Normal = back.Rotation.multVec(n)
            m.Source = sub
            set_label(m, board_label(nid))
            add_props(m, BodyId="", SSRole="component-part", Replaced=False, SSHidden=False)
            self.doc.recompute()
            if m.Shape.isNull() or not m.Shape.Solids:
                raise OpError(f"could not mirror '{src.BodyId}'", about=[src.BodyId])
            changed += self.join_row_part(arr, m, sub, src.BodyId, nid, {})
        return list(dict.fromkeys(changed))

    @staticmethod
    def _row_part(arr):
        base = getattr(arr, "Base", None)
        return base if base is not None and base.TypeId == "App::Part" else None

    def _part_for_row(self, body):
        """The App::Part a row of one Body comes to repeat, holding that Body (the piece joins it next)."""
        comp = self.doc.addObject("App::Part", "Component")
        set_label(comp, f"{body.Label} and piece")
        add_props(comp, SSRole="component-definition", SSKind="component", SSPieces=True)   # A73: a board and its pieces
        for g in list(body.InList):
            if g.TypeId == "App::DocumentObjectGroup":
                g.removeObject(body)
        comp.addObject(body)
        body.SSRole = "component-part"
        comp.Visibility = False
        return comp

    def _row_of_part(self, lp):
        """A LinearPattern row becomes a Draft Point Link Array of an App::Part holding its Body, the Body left
        exactly where it was (attached or fitted ones too: unlike convert_linear_to_point, nothing is zeroed). The
        Part and the array sit at the origin; the station points are the copies' world offsets, following one
        spacing (and each copy's nudge) as a point row's do."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        body = linear_host_body(lp)
        turn = body.Placement.Rotation
        row_label = lp.Label
        step = turn.multVec(self.linear_row_axis_local(lp) * self.linear_row_default_gap(lp))
        entries = self.draft_entries(lp)
        lp_name, lp_op, lp_source = lp.Name, lp.SSOp, lp.SSSource
        lp_dist, lp_span = bool(getattr(lp, "Distributed", False)), turn.multVec(V(getattr(lp, "Span", V())))
        outside = outside_dependents(lp)
        mirrors = [o for o in body.InList if self.board(o).is_mirror and getattr(o, "Source", None) == body]
        post_pattern = self.take_post_pattern_pushes(body, lp)
        self.repoint_through(outside, lp_name, body)
        datum = lp.Direction[0] if (lp.Direction and lp.Direction[0] is not None
                                    and lp.Direction[0].TypeId == "PartDesign::Line") else None
        base_feat = lp.BaseFeature
        body.Tip = base_feat
        body.removeObject(lp)
        self.doc.removeObject(lp_name)
        if datum is not None:
            body.removeObject(datum)
            self.doc.removeObject(datum.Name)
        if base_feat is not None:
            base_feat.Visibility = True
        body.AllowCompound = False
        body.ComponentName = lp_source
        asm = self.assembly_of(body)
        comp = self._part_for_row(body)
        spacing = self.doc.addObject("App::VarSet", "RowSpacing")
        spacing.Label = f"{row_label} spacing"
        spacing.addProperty("App::PropertyVectorDistance", "IntervalX", "Draft")
        spacing.IntervalX = step
        stations = self.doc.addObject("Part::Compound", "Stations")
        stations.Label = f"{row_label} stations"
        stations.Visibility = False
        links, new_entries, station_by_id = [], [], {}
        for entry in entries:
            e = dict(entry)
            if e.get("deleted"):
                new_entries.append(e)
                continue
            idx = int(e.get("index", 0))
            nudge = float(e.get("nudge", 0.0) or 0.0)
            pt = Draft.make_point(0, 0, 0)
            pt.Label = f"Station {idx + 1}"
            pt.Visibility = False
            self.follow_spacing(pt, spacing, idx, nudge=nudge)
            e["station"] = pt.Name
            station_by_id[e["id"]] = pt.Name
            if not e.get("external"):
                links.append(pt)
            new_entries.append(e)
        stations.Links = links
        self.doc.recompute([spacing, *links, stations])   # not the mirrors: they read the row once it exists
        pa = Draft.make_point_array(comp, stations, use_link=True)
        pa.Label = row_label
        pa.AlwaysSyncPlacement = True
        pa.ExpandArray = False
        add_props(pa, SSRole="array", SSArrayKind="point", SSOp=lp_op, SSSource=lp_source,
                  Distributed=lp_dist, Span=lp_span, SSStep=step,
                  SSMembers=json.dumps(new_entries, separators=(",", ":")))
        pa.addProperty("App::PropertyLink", "SSSpacing", "Napkin")
        pa.SSSpacing = spacing
        if asm is not None:
            asm.addObject(pa)
            self.bind_row_to_assembly(pa, asm)
        for o in list(self.doc.Objects):
            if getattr(o, "SSArray", "") == lp_name:
                o.SSArray = pa.Name
                key_id = getattr(o, "SSMirrorOf", "") or getattr(o, "BodyId", "")
                self.follow_row_slot(o, pa, int(getattr(o, "SSArrayIndex", 0)), station_by_id.get(key_id, ""))
        self.restore_post_pattern_pushes(pa, post_pattern, outside)
        self.rebind_outside_row(outside, body, pa)
        for m in mirrors:
            # A mirror of the pattern's Body mirrored the whole row; it mirrors the row (and its pieces) still,
            # through a compound of the array, not the Body now alone inside the Part (out of its scope)
            c = self.doc.addObject("Part::Compound", "MirrorInput")
            c.Links = [pa]
            c.Label = f"{row_label} (placed)"
            c.Visibility = False
            add_props(c, SSRole="mirror-input")
            m.Source = c
        return pa

    def _polar_row_of_part(self, pp):
        """_row_of_part for a turned row: a PolarPattern row becomes a Draft polar Link Array of an App::Part holding
        its Body, the Body left where it is (an attached one too). The Part and the array sit at the origin, so the
        pattern's axis, in the Body's frame, goes into the world (H675)."""
        import Draft
        App.setActiveDocument(self.doc.Name)
        body = row_host(pp)
        where = body.Placement
        row_label, pp_name, pp_op, pp_source = pp.Label, pp.Name, pp.SSOp, pp.SSSource
        pp_dist = bool(getattr(pp, "Distributed", False))
        step_angle = self.polar_row_step(pp)
        entries = self.draft_entries(pp)
        ax_obj = pp.Axis[0] if getattr(pp, "Axis", None) else None
        centre = V(ax_obj.Placement.Base) if ax_obj is not None else V()
        axis = ax_obj.Placement.Rotation.multVec(V(0, 0, 1)) if ax_obj is not None else V(0, 0, 1)
        if getattr(pp, "Reversed", False):
            axis = -axis
        outside = outside_dependents(pp)
        post_pattern = self.take_post_pattern_pushes(body, pp)
        self.repoint_through(outside, pp_name, body)
        asm = self.assembly_of(body)
        self._strip_pattern(body, pp, ax_obj, pp_source)
        body.Placement = where                      # _strip_pattern zeroes it: here it stays put
        body.Visibility = True
        comp = self._part_for_row(body)
        n_total = max((int(e.get("index", i)) for i, e in enumerate(entries)), default=0) + 1
        full = n_total > 1 and abs(abs(step_angle * n_total) - 360.0) < 1e-6
        total = step_angle * n_total if full else step_angle * max(n_total - 1, 1)
        new_entries = []
        for e in entries:
            e = dict(e)
            e.pop("nudge", None)
            e["station"] = ""
            new_entries.append(e)
        pa = Draft.make_polar_array(comp, number=n_total, angle=total, center=where.multVec(centre), use_link=True)
        pa.Axis = where.Rotation.multVec(axis)
        pa.Label = row_label
        pa.AlwaysSyncPlacement = True
        pa.ExpandArray = False
        add_props(pa, SSRole="array", SSArrayKind="polar_link", SSOp=pp_op, SSSource=pp_source,
                  Distributed=pp_dist, SSStepAngle=float(step_angle), SSSpanAngle=float(total),
                  SSMembers=json.dumps(new_entries, separators=(",", ":")))
        if asm is not None:
            asm.removeObject(body)
            asm.addObject(pa)
            self.bind_row_to_assembly(pa, asm)
        for o in list(self.doc.Objects):
            if getattr(o, "SSArray", "") == pp_name:
                o.SSArray = pa.Name
                self.follow_row_slot(o, pa, int(getattr(o, "SSArrayIndex", 0)))
        self.restore_post_pattern_pushes(pa, post_pattern, outside)
        self.rebind_outside_row(outside, body, pa)
        return pa

    @staticmethod
    def pulled_assembly_name(group):
        number = re.fullmatch(r"a([0-9]+)(?:_[0-9a-f]{32})?", group)
        return f"Assembly {number[1]}" if number else group

    def _component_origin(self, op, on):
        """Where the component a pulled piece goes into starts (A48): a new one's is the board it came off
        (`group`, A49), an existing assembly's is its own position."""
        board = self.body(on)
        if op.get("group"):
            if op.get("fit") or op.get("assembly"):
                raise OpError("a pulled piece makes its own component: no fit or assembly with group")
            if op["group"] in self.assemblies():
                raise OpError(f"assembly '{op['group']}' already exists", about=[op["group"]])
            if self.assembly_of(board) is not None:
                raise OpError(f"'{on}' is already in an assembly: the piece joins that one", about=[on])
            return self.board_position(board)
        pose = self.assembly_pose(self.assemblies().get(op["assembly"])) if op["assembly"] in self.assemblies() else None
        return pose.Placement.Base if pose is not None else self.board_position(board)

    def _resize_stock_op(self, op):
        """Resize an unfitted rectangular stock face directly, falling back to boolean pad/cut if resize_face refuses."""
        d = float(op["distance"])
        if abs(d) < TOL:
            raise OpError("distance is zero")
        tgt = op["target"]
        if "face" not in tgt or "region" in tgt:
            raise OpError("resize_stock needs a face target")
        import plane_fit
        board = self.body(tgt["face"]["body"])
        self._detach_floor_cuts(board, vec(tgt["face"]["normal"]), vec(tgt["face"]["point"]))
        c, fr = self.edit_frame(board)
        pre_tip, dressups = insertion(c)
        if dressups and pre_tip is not None:
            captured = self.capture_dressup_stack(dressups)
            orig_tip = c.Tip
            c.Tip = pre_tip
            self.doc.recompute()
            try:
                board, picked, normal = self.resolve_face(tgt["face"])
            except OpError:
                c.Tip = orig_tip
                self.doc.recompute()
                try:
                    self.resolve_face(tgt["face"])
                except OpError:
                    pass
                else:
                    raise OpError("can't push that face: a chamfer, edge profile or screw hole makes it, and those go on last. Right-click its step in Properties and Bake in first",
                                  about=[board.BodyId])
                raise
            if plane_fit.resize_face(self, board, normal, d, picked):
                later_steps.ride_ahead(self, c)
                self.doc.recompute([pre_tip])       # not the dress-ups: they go back one at a time
                local_pt = fr.pt(vec(tgt["face"]["point"]))
                local_n = unit(fr.dir(normal))
                self.replay_dressup_stack(c, board.BodyId, captured, face_shift=(local_pt, local_n, local_n * d))
                return plane_fit.family_bodies(self, board)
            c.Tip = orig_tip
            self.doc.recompute()
            return self._push_boolean(op)
        board, picked, normal = self.resolve_face(tgt["face"])
        if plane_fit.resize_face(self, board, normal, d, picked):
            return plane_fit.family_bodies(self, board)
        return self._push_boolean(op)

    def tape_the_pull(self, op):
        """H620: the pull's Pad or Pocket takes its Length from a tape reading (links.py `link_tape`), the link a
        Properties cell gets. The pull was built at the measured distance; this keeps it following the boards."""
        feats = [o for kind in ("PartDesign::Pad", "PartDesign::Pocket") for o in self.doc.findObjects(Type=kind)
                 if getattr(o, "SSOp", "") == op.get("id")]
        if not feats:
            raise OpError("This pull can't follow a tape here")
        feat = feats[-1]
        if getattr(feat, "SSTiedBoard", ""):
            feat.SSTiedBoard = ""       # a tape and a face tie both write Length: the tape the pull was given wins
            feat.setExpression("Length", None)
        host = feat.getParentGeoFeatureGroup()
        self.link_tape(feat, "Length", getattr(host, "BodyId", "") or op.get("body", ""), op["tape"])

    def op_push_pull(self, op):
        d = float(op["distance"])
        if abs(d) < TOL:
            raise OpError("distance is zero")
        tgt = op["target"]
        if op.get("body"):
            raise OpError("use new_board to create a board")
        if op.get("edge_fit"):
            raise OpError("edge_fit is only on new_board; use fit for an existing face")
        if op.get("resize_stock"):
            raise OpError("use resize_stock to resize stock")
        to_face = op.get("to_face")
        if to_face is not None and op.get("through"):
            raise OpError("to_face is only for a pull or a blind cut")
        share = self.tie_factor(to_face) != 1.0    # refuse a share that can't be kept before anything is built (T345)
        if share and op.get("outside"):
            raise OpError("A share of the way to a face works on a board itself, not from outside its row or component")
        if not op.get("outside") and "face" in tgt and "region" not in tgt:
            import plane_fit
            board = self.body(tgt["face"]["body"])
            c, fr = self.edit_frame(board)
            pre_tip, dressups = insertion(c)
            if dressups and pre_tip is not None and hasattr(pre_tip, "SSStock"):
                captured = self.capture_dressup_stack(dressups)
                orig_tip = c.Tip
                c.Tip = pre_tip
                self.doc.recompute()
                if plane_fit.fitted_end(board) is not None:
                    res = plane_fit.push_fitted_end(self, board, unit(vec(tgt["face"]["normal"])), vec(tgt["face"]["point"]), d)
                    if res:
                        if to_face is not None:
                            raise OpError("to_face is only for a cut into a board")
                        self.doc.recompute()
                        local_pt = fr.pt(vec(tgt["face"]["point"]))
                        local_n = unit(fr.dir(unit(vec(tgt["face"]["normal"]))))
                        self.replay_dressup_stack(c, board.BodyId, captured, face_shift=(local_pt, local_n, local_n * d))
                        return plane_fit.family_bodies(self, board)
                c.Tip = orig_tip
                self.doc.recompute()
            elif plane_fit.fitted_end(board) is not None:      # pushing a tied end again detaches it (I26b, I40)
                if plane_fit.push_fitted_end(self, board, unit(vec(tgt["face"]["normal"])), vec(tgt["face"]["point"]), d):
                    if to_face is not None:
                        raise OpError("to_face is only for a cut into a board")
                    return plane_fit.family_bodies(self, board)
            self._detach_floor_cuts(board, vec(tgt["face"]["normal"]), vec(tgt["face"]["point"]))
        self._share_untied = share
        changed = self._push_boolean(op)
        if self._share_untied:      # built by a path that keeps no tie (a cut reaching other boards, a Part board)
            raise OpError("Couldn't keep this share linked here: a share works on a pull or a cut into one board")
        return changed

    def _remove_loose_drawing(self, pl):
        for g in list(pl.InList):
            if is_folder(g):
                g.removeObject(pl)
        self.doc.removeObject(pl.Name)

    def _try_join_pd_run(self, c, world_face, fr, pl, loose, geom, d, oid, through, tied_to, local_n, cut_dir):
        """Combine consecutive same-plane, same-depth, non-overlapping Pockets (or non-base Pads) into one sketch (A22b)."""
        tip = c.Tip
        if d < 0:
            if tip.TypeId != "PartDesign::Pocket":
                return None
        else:
            if tip.TypeId != "PartDesign::Pad":
                return None
            # Never merge an added Pad into the board's base stock Pad.
            if tip.BaseFeature is None:
                return None
        prof = getattr(tip, "Profile", None)
        run_sk = prof[0] if prof else None
        if run_sk is None or run_sk.TypeId != "Sketcher::SketchObject":
            return None
        sk_z = unit(run_sk.Placement.Rotation.multVec(V(0, 0, 1)))
        sk_p = run_sk.Placement.Base
        local_pt = fr.pt(world_face.CenterOfMass)
        if abs(local_n.dot(sk_z)) < NORMAL_TOL or abs((local_pt - sk_p).dot(sk_z)) > TOL:
            return None
        if d < 0:
            if tip.Reversed != (cut_dir.dot(sk_z) > 0):
                return None
            if through:
                if not (getattr(tip, "SSThrough", False) or getattr(tip, "Type", "") == "ThroughAll"):
                    return None
            else:
                if (getattr(tip, "SSThrough", False) or getattr(tip, "Type", "") == "ThroughAll"
                        or abs(tip.Length.Value - abs(d)) > TOL or tied_to or getattr(tip, "SSTiedTo", "")
                        or self._has_expr(tip, "Length")):
                    return None
        else:
            if tip.Reversed != (cut_dir.dot(sk_z) < 0):
                return None
            # a pull tied to a face (H600, T345) is its own Pad: merging would lose its link or lend it to the other
            if (abs(tip.Length.Value - abs(d)) > TOL or self._has_expr(tip, "Length") or tied_to
                    or getattr(tip, "SSTiedBoard", "") or getattr(tip, "SSTiedTo", "")):
                return None
        # Check that the new profile does not overlap existing profiles in run_sk (both in body-local coords).
        local_face = fr.shape(world_face)
        inv = run_sk.Placement.inverse()
        if run_sk.Shape is not None and not run_sk.Shape.isNull():
            if run_sk.Shape.distToShape(local_face)[0] < TOL:
                return None
            for w in run_sk.Shape.Wires:
                if w.isClosed():
                    try:
                        if Part.Face(w).common(local_face).Area > 1e-4:
                            return None
                    except Exception:
                        return None
        # Append geometry into run_sk, recording per-op geometry ranges for move/copy/cuts_of.
        prev_count = len(run_sk.Geometry)
        if not hasattr(run_sk, "SSOpRanges"):
            add_props(run_sk, SSOpRanges=json.dumps({getattr(tip, "SSOp", ""): [0, prev_count]}))
        ranges = json.loads(run_sk.SSOpRanges) if getattr(run_sk, "SSOpRanges", "") else {}
        if pl is not None and geom and geom[0] == "circle":
            lp0 = fr.pt(geom[1][0])
            c_loc = inv.multVec(lp0)
            run_sk.addGeometry(Part.Circle(V(c_loc.x, c_loc.y, 0.0), V(0, 0, 1), geom[1][3]), False)
        else:
            self._add_face_wires_to_sketch(run_sk, local_face)
        ranges[oid] = [prev_count, len(run_sk.Geometry)]
        run_sk.SSOpRanges = json.dumps(ranges)
        if getattr(run_sk, "SSRole", "") == "rect-profile":
            run_sk.SSRole = "run-profile"
        if loose and pl is not None:
            self._remove_loose_drawing(pl)
        if hasattr(tip, "SSOps"):
            tip.SSOps = (tip.SSOps + "," + oid).strip(",")
        if d < 0:
            set_label(tip, "Hole run")
            set_label(run_sk, "Hole run sketch")
        return tip

    def _parallel_face_stop(self, target, world_face, direction, depth, to_face):
        """The board whose face a pull or cut ends on (T334, I40), and the native Length expression that keeps the end
        on that face's plane. `to_face.body` names the board the gesture snapped to: only it is tried, never another
        board that merely lies on the same plane. Old journals carry no body: they keep the earlier search for one
        unique board on the plane, so their meaning doesn't change. None: a plain measurement."""
        import plane_fit
        if to_face is None or self.board(target).is_mirror:
            return None
        point, normal = vec(to_face["point"]), unit(vec(to_face["normal"]))
        start = world_face.CenterOfMass
        if abs(normal.dot(direction)) < 1 - 1e-9 or abs((point - start).dot(direction) - depth) > TOL:
            return None
        lookup = dict(normal=to_face["normal"], point=to_face["point"])
        named = to_face.get("body")
        bodies = self.bodies()
        candidates = []
        for bid, board in bodies.items():
            if named is not None and bid != named:
                continue
            if board == target or self.definition(board) == self.definition(target) or getattr(board, "SSHidden", False):
                continue
            expression = plane_fit.parallel_length_expression(target, board, (point, normal), start, direction)
            if expression is None and named is None:
                continue  # the old search ties only where FreeCAD can keep it natively
            try:
                self.resolve_face(dict(lookup, body=bid))
            except OpError:
                continue
            candidates.append((board, expression))
        if len(candidates) != 1:
            return None
        board, expression = candidates[0]
        if plane_fit.dependency_reaches(board, self.definition(target), bodies):
            raise OpError("This tie would create a cycle", about=[target.BodyId, board.BodyId])
        return board, expression

    @staticmethod
    def _pd_end_dir(feat):
        """(profile sketch, body-local direction from the sketch to the end) of a native Pad or Pocket."""
        prof = getattr(feat, "Profile", None)
        if not prof or prof[0] is None:
            return None, None
        sk = prof[0]
        sz = unit(sk.Placement.Rotation.multVec(V(0, 0, 1)))
        if feat.TypeId == "PartDesign::Pocket":
            return sk, (sz if feat.Reversed else sz * -1)
        return sk, (sz * -1 if feat.Reversed else sz)

    def _push_partdesign(self, op, target, c, fr, world_face, n, on, pl, loose, geom, *,
                         after_pattern=False, distance=None):
        d = float(op["distance"]) if distance is None else distance
        tgt = op["target"]
        oid = op["id"]
        to_face = op.get("to_face")
        through = bool(op.get("through")) and d < 0
        source_row = linear_row_of(c) if not after_pattern else None
        on_pattern = source_row is not None and c.Tip == source_row
        before = (source_row.BaseFeature if on_pattern else c.Tip).Shape.copy()
        local_n = unit(fr.dir(n))
        cut_dir = unit(fr.dir(n * d))
        factor = self.tie_factor(to_face)     # T345: ÷2 goes half the way to the tied face
        floor_feat = None
        if to_face is not None and factor == 1.0:    # a share is of another board's face, never a floor (T59)
            floor_feat = self._find_floor_cutter(
                c, cut_dir, fr.dir(vec(to_face["normal"])), fr.pt(vec(to_face["point"])), include_outside=after_pattern)
        stop = None
        if floor_feat is None:
            toward = (1 if d > 0 else -1) * (1 if factor > 0 else -1)   # ÷-2 ends away from the face (T345)
            stop = self._parallel_face_stop(target, world_face, n * toward, abs(d) / abs(factor), to_face)
        tied_to = (getattr(floor_feat, "SSOp", "") or floor_feat.Name) if floor_feat is not None else ""
        if stop is not None:
            tied_to = stop[0].BodyId
        elif factor != 1.0:
            raise OpError(SHARE_UNTIED)     # ÷2 means nothing without the face it is half of (T345)
        if factor != 1.0:
            self._share_untied = False
        touch = self.touch_of(pl, tgt)         # H806: a drawing on the plane touching a curved face
        feat = None
        if not after_pattern and touch is None:
            feat = self._try_join_pd_run(c, world_face, fr, pl, loose, geom, d, oid, through, tied_to, local_n, cut_dir)
        if feat is None:
            sk_label = "Cut sketch" if d < 0 else "Push sketch"
            if pl is not None and geom[0] != "poly":
                kind, args = geom
                lp0, lex, ley = fr.pt(args[0]), fr.dir(args[1]), fr.dir(args[2])
                sz = unit(lex.cross(ley))
                sk_pose = App.Placement(lp0, rotation_from(unit(lex), unit(ley), sz))
                if kind == "ngon":
                    sk = pl if loose else self.polygon_feature(lp0, lex, ley, args[3], args[4], sk_label)
                    sk = self.pd_adopt_sketch(c, sk, sk_pose, sk_label)
                elif kind == "circle":
                    sk = pl if loose else self.circle_feature(lp0, lex, ley, args[3], sk_label)
                    sk = self.pd_adopt_sketch(c, sk, sk_pose, sk_label)
                else:
                    sk = self.pd_rect_sketch(
                        c, lp0, lex, ley, sk_label,
                        rect_id=tgt["rect"] if loose else "", on_body=on if loose else "",
                    )
                    if loose:
                        self._remove_loose_drawing(pl)
            else:
                local_face = fr.shape(world_face)
                sk = self.pd_profile_sketch(c, local_face, sk_label)
                sz = unit(sk.Placement.Rotation.multVec(V(0, 0, 1)))
                if loose and pl is not None:
                    add_props(sk, RectId=tgt["rect"], OnBody=on)
                    self._remove_loose_drawing(pl)
            curved = None
            if touch is not None:
                curved = self.attach_to_face(c, sk, fr.pt(touch), sk_label)
            if d < 0:
                rev = cut_dir.dot(sz) > 0
                feat = self.pd_pocket(c, sk, abs(d), "Cut", through=through and not after_pattern,
                                      reversed_dir=rev, oid=oid, tied_to=tied_to, after_pattern=after_pattern)
                if through and after_pattern:
                    self.follow_through_pocket(feat, target, n * -1, abs(d))
                if floor_feat is not None:
                    self.follow_pocket_floor(feat, sk, floor_feat, cut_dir)
                elif stop is not None:
                    self.tie_to_face(feat, on, stop, to_face, d)
                if curved is not None:
                    self.reach_surface(feat, *curved, fr.shape(world_face), local_n, fr.pt(touch), cut=True, through=through)
            else:
                rev = cut_dir.dot(sz) < 0
                feat = self.pd_pad(c, sk, abs(d), "Push", reversed_dir=rev, oid=oid, after_pattern=after_pattern)
                if stop is not None:
                    self.tie_to_face(feat, on, stop, to_face, d)
                if curved is not None:
                    self.reach_surface(feat, *curved, fr.shape(world_face), local_n, fr.pt(touch), cut=False, through=False)
        if after_pattern:
            add_props(feat, SSOutsideTarget=on)
        self.doc.recompute()
        # A scrubbed-back dress-up can temporarily fail before its edges are remapped. The new
        # source feature is already evaluated, even if the Body still shows its previous pattern.
        result = feat if on_pattern else c.Tip
        if d > 0 and (result.Shape.isNull() or not result.Shape.Solids):
            status = result.getStatusString()
            if "multiple solids" in status.lower():
                raise OpError("the new piece doesn't touch the board it was drawn on")
        self.check_result(before, result.Shape, d)
        if after_pattern and self.world_shape(target).isNull():
            raise OpError("operation removed the whole body", about=[on])
        if ("region" in tgt and "rect" not in tgt) or (loose and pl is not None and geom and geom[0] == "poly"):
            self.retire_pulled_lines(world_face, n, on, tgt, is_cut=(d < 0))
        return [on]

    def _push_outside_scope(self, bid):
        scope = self.outside_scope(self.body(bid)) if bid else None
        if scope is None:
            raise OpError("an outside push needs a row member or linked instance", about=[bid] if bid else [])
        return scope

    def _outside_frame(self, scope):
        return row_host(scope)

    @staticmethod
    def _tag_outside_scope(obj, scope):
        obj.addProperty("App::PropertyLink", "SSOutsideScope", "Napkin")
        obj.SSOutsideScope = scope

    def _outside_input(self, scope, frame):
        tip = outside_tip(scope)
        if tip is not None:
            return tip
        if not is_component(frame):
            return frame
        # A Part boolean can use a placed link to a GeoFeatureGroup. Linking
        # the App::Part directly makes FreeCAD claim the tool into that group.
        link = self.doc.addObject("App::Link", "OutsideInput")
        link.LinkedObject = frame
        link.LinkTransform = True
        set_label(link, f"{frame.Label} input")
        add_props(link, SSRole="outside-input")
        owner = frame.getParentGeoFeatureGroup()
        if owner is not None:
            owner.addObject(link)
        link.Visibility = False
        return link

    def _stack_outside_piece(self, piece, scope, frame, oid):
        base = self._outside_input(scope, frame)
        result = self.doc.addObject("Part::Compound", "OutsidePiece")
        owner = frame.getParentGeoFeatureGroup()
        if owner is not None:
            owner.addObject(result)
        set_label(result, "Row and separate piece" if is_row(scope) else "Component and separate piece")
        result.Links = [base, piece]
        add_props(result, SSRole="outside-feature", SSOp=oid)
        self._tag_outside_scope(result, scope)
        base.Visibility = piece.Visibility = False
        result.Visibility = True

    def _tie_outside_to_floor(self, tool, scope, direction, side, ref, depth):
        point = side.pt(vec(ref["point"]))
        if side.dir(vec(ref["normal"])).dot(direction) > -NORMAL_TOL:
            return
        for feature in reversed(self.outside_features(scope)):
            if feature.TypeId != "Part::Cut":
                continue
            previous = self.plain_tool(feature.Tool)
            if previous.TypeId != "Part::Extrusion" or getattr(previous, "SSThrough", False):
                continue
            shape = self._native_world_shape(previous)
            for face in shape.Faces:
                if face.Surface.__class__.__name__ != "Plane" or face.normalAt(0, 0).dot(direction) < NORMAL_TOL:
                    continue
                if face.distToShape(Part.Vertex(point))[0] <= TOL:
                    self.follow_floor(tool, previous, depth)
                    return

    def _row_cut_depth(self, row, target, face, direction, depth, reach=None):
        """Keep an outside row cut within the picked station's component."""
        from plane_fit import _projected_bounds

        component = self._cut_component_boards(target, reach=reach)
        selected = {board.BodyId for board in component}
        row_boards = self.draft_row_members(row)
        others = [board for board in row_boards if board.BodyId not in selected]
        others.extend(piece for piece in outside_pieces(row) if piece.BodyId not in selected)
        if not others:
            return depth
        origin = face.CenterOfMass
        limits = [_projected_bounds(shape, origin, direction).ZMax
                  for board in component if not (shape := self.world_shape(board)).isNull()]
        if not limits or max(limits) <= TOL:
            return depth  # The existing Pocket or Cut reports that the sweep removed nothing.
        depth = min(depth, max(limits))
        sweep = face.extrude(direction * depth)
        bounds = sweep.BoundBox
        for board in others:
            shape = self.world_shape(board)
            if not shape.isNull() and bounds.intersect(shape.BoundBox) and sweep.common(shape).Volume > 1e-3:
                raise OpError("the cut overlaps another component in the row", about=[target.BodyId, board.BodyId])
        return depth

    def _push_outside(self, op, target, world_face, normal, profile, loose):
        scope = self._push_outside_scope(target.BodyId)
        frame = self._outside_frame(scope)
        base = self._outside_input(scope, frame)
        self.doc.recompute()
        before = self._native_world_shape(base)
        distance = float(op["distance"])
        direction = normal if distance > 0 else -normal
        if distance < 0 and is_row(scope):
            distance = -self._row_cut_depth(scope, target, world_face, direction, -distance, reach=op.get("reach"))
        side = self.mirror_frame(target)             # a mirrored side's tool is made on the original's side
        site = self.mirror_site(target) or frame
        along = side.dir(direction)
        if side.steps:
            world_face = side.shape(world_face)
        pose = self._board_pose(world_face, along, None, None, {})
        sketch = self.doc.addObject("Sketcher::SketchObject", "OutsideProfile")
        set_label(sketch, "Row cut sketch" if distance < 0 else "Row pull sketch")
        sketch.Placement = pose
        self._add_face_wires_to_sketch(sketch, world_face)
        self.follow_frame(sketch, site, pose)
        tool = self.extrusion(sketch, along, distance, "Row cut tool" if distance < 0 else "Row pull tool")
        tool.DirMode = "Normal"
        if op.get("through") and distance < 0:
            self.follow_through(tool, target, direction, abs(distance))
        elif op.get("to_face") is not None:
            self._tie_outside_to_floor(tool, scope, along, side, op["to_face"], abs(distance))
        result = self._stack_outside_tool(scope, frame, base, self.reflected_tool(tool, target), distance < 0, op["id"])
        tool.Visibility = sketch.Visibility = False
        if scope == target and not self.board(target).is_link:
            self.remember_push(result, op, target, distance < 0)
        if loose and profile is not None:
            is_line_profile = getattr(profile, "SSRole", "") == "line-profile"
            self._remove_loose_drawing(profile)
        else:
            is_line_profile = False
        self.doc.recompute()
        self.check_result(before, self.world_shape(result), distance)
        if self.world_shape(target).isNull():
            raise OpError("operation removed the whole body", about=[target.BodyId])
        if ("region" in op["target"] and "rect" not in op["target"]) or is_line_profile:
            self.retire_pulled_lines(world_face, normal, target.BodyId, op["target"], is_cut=(distance < 0))
        return [target.BodyId]

    def _stack_outside_tool(self, scope, frame, base, tool, cut, oid):
        owner = frame.getParentGeoFeatureGroup()
        if owner is not None:
            owner.addObject(tool)
        result = self.doc.addObject("Part::Cut" if cut else "Part::Fuse", "OutsideFeature")
        if owner is not None:
            owner.addObject(result)
        set_label(result, "Outside cut" if cut else "Outside pull")
        result.Base, result.Tool = base, tool
        result.Refine = True
        add_props(result, SSRole="outside-feature", SSOp=oid)
        self._tag_outside_scope(result, scope)
        base.Visibility = tool.Visibility = False
        if hasattr(tool, "Base") and tool.TypeId == "Part::Extrusion":
            tool.Base.Visibility = False
        result.Visibility = True
        return result

    @staticmethod
    def post_pattern_pushes(body, pattern):
        return [feature for feature in body.Group if getattr(feature, "SSOutsideTarget", "")
                and pattern in feature.OutListRecursive]

    def take_post_pattern_pushes(self, body, pattern):
        """Detach editable sketches before removing the LinearPattern."""
        features = self.post_pattern_pushes(body, pattern)
        if any(is_outside_edit(f) for f in features):   # `outside_edits_lifted` takes these off before the action
            raise OpError("this row has a fillet, chamfer or hole on one copy that this action can't carry along")
        pushes = []
        for feature in features:
            sketch = feature.Profile[0]
            cut = feature.TypeId == "PartDesign::Pocket"
            pushes.append(dict(sketch=sketch, pose=sketch.getGlobalPlacement(), cut=cut,
                               reversed_dir=bool(feature.Reversed) != cut, depth=feature.Length.Value,
                               reverse=feature.Length2.Value if str(feature.SideType) == "Two sides" else 0,
                               through=getattr(feature, "SSThrough", False), oid=feature.SSOp,
                               floor=getattr(feature, "SSTiedTo", "")))
        if features:
            body.Tip = pattern
        for feature, push in reversed(list(zip(features, pushes))):
            name = feature.Name
            body.removeObject(feature)
            self.doc.removeObject(name)
            body.removeObject(push["sketch"])
        return pushes

    def restore_unique_pushes(self, body, placement, pushes, affected):
        """Restore only the post-pattern edits that changed the copy being made unique."""
        restored = {}
        for push in pushes:
            sketch = push["sketch"]
            if push["oid"] not in affected:
                self.doc.removeObject(sketch.Name)
                continue
            body.addObject(sketch)
            sketch.Placement = placement.inverse().multiply(push["pose"])
            if push["cut"]:
                feature = self.pd_pocket(body, sketch, push["depth"], "Outside cut", through=push["through"],
                                         reversed_dir=not push["reversed_dir"], oid=push["oid"], tied_to=push["floor"])
                if (floor := restored.get(push["floor"])) is not None:
                    direction = sketch.Placement.Rotation.multVec(V(0, 0, -1 if push["reversed_dir"] else 1))
                    self.follow_pocket_floor(feature, sketch, floor, direction)
            else:
                feature = self.pd_pad(body, sketch, push["depth"], "Outside pull",
                                      reversed_dir=push["reversed_dir"], oid=push["oid"])
            restored[push["oid"]] = feature

    def restore_post_pattern_pushes(self, row, pushes, companions):
        """On a Draft row, reuse the post-pattern profiles in editable Part booleans."""
        if not pushes and not companions:
            return
        self.doc.recompute()
        tools = {}
        for push in pushes:
            sketch = push["sketch"]
            self.follow_frame(sketch, row, push["pose"])
            direction = push["pose"].Rotation.multVec(V(0, 0, -1 if push["reversed_dir"] else 1))
            tool = self.extrusion(sketch, direction, push["depth"], "Outside tool")
            tool.DirMode = "Normal"
            tool.Reversed = push["reversed_dir"]
            tool.LengthRev = push["reverse"]
            if push["through"]:
                self.follow_through(tool, self.body(row.SSSource), direction, push["depth"], push["reverse"])
            elif (floor := tools.get(push["floor"])) is not None:
                self.follow_floor(tool, floor, push["depth"])
            tools[push["oid"]] = tool
            self._stack_outside_tool(row, row, self._outside_input(row, row), tool, push["cut"], push["oid"])
            self.doc.recompute()
        # Independent Option Bodies were outside the patterned Body, even if cut profiles crossed them.
        for piece in companions:
            if is_board(piece) and not any(
                    feature.TypeId == "Part::Compound" and piece in feature.Links for feature in companions):
                self._stack_outside_piece(piece, row, row, piece.Tip.SSOp)

    def _cut_component_boards(self, target, reach=None):
        if reach is not None:
            boards = self.bodies()
            out = [target]
            seen = {target.BodyId}
            for bid in reach:
                if bid not in seen and bid in boards:
                    seen.add(bid)
                    out.append(boards[bid])
            return out
        component = self.assembly_of(target)
        if component is not None and (is_component(component) or self.is_pulled_component(component)):
            return [target, *(board for board in self.assembly_leaf_members(component) if board.BodyId != target.BodyId)]
        return [target]

    def _component_cut_members(self, target, face, direction, *, upstream=True, reach=None):
        """A58 / I103: a finite sweep reaches only the boards in `reach` (or legacy component) that it intersects."""
        members = self._cut_component_boards(target, reach=reach)
        if len(members) == 1:
            return members
        if not all(not (mref := self.board(member)).is_mirror and self.board(mref.definition).is_body for member in members):
            return []  # The legacy reader and mirrored components retain their existing feature path.
        participants = [target]
        sweep = face.extrude(direction)
        bounds = sweep.BoundBox
        for member in members[1:]:
            # Inside edits run beneath the outside stack, even at a station with an outside cut already there.
            mref = self.board(member)
            shape = mref.upstream_shape() if upstream else mref.world_shape()
            if not shape.isNull() and bounds.intersect(shape.BoundBox) and sweep.common(shape).Volume > 1e-3:
                participants.append(member)
        return participants

    def _shared_cut_sketch(self, op, world_face, geom, drawing, loose, on):
        label = "Shared cut sketch"
        if geom is not None and geom[0] == "rect" and drawing is not None:
            master = self.pd_rect_sketch(None, *geom[1], label)
            if loose:
                self._remove_loose_drawing(drawing)
        elif geom is not None and geom[0] in ("circle", "ngon") and drawing is not None:
            kind, args = geom
            if loose:
                master = drawing
                for group in list(master.InList):
                    if is_folder(group):
                        group.removeObject(master)
                set_label(master, label)
            else:
                build = self.circle_feature if kind == "circle" else self.polygon_feature
                master = build(*args, label)
        else:
            master = self.pd_profile_sketch(None, world_face, label)
            if loose and drawing is not None:
                self._remove_loose_drawing(drawing)
        if loose and not hasattr(master, "RectId"):
            add_props(master, RectId=op["target"]["rect"], OnBody=on)
        master.Visibility = False
        return master

    def _push_shared_cut(self, op, world_face, normal, drawing, loose, geom, targets):
        """One native profile, one Pocket in each affected definition, and one journal op."""
        depth = abs(float(op["distance"]))
        master = self._shared_cut_sketch(op, world_face, geom, drawing, loose, targets[0].BodyId)
        pockets = []
        replays = []
        for target in targets:
            tref = self.board(target)
            body, frame = tref.edit_frame()
            if body.Tip is None or linear_row_of(body) is not None:
                raise OpError("a shared cut needs a solid PartDesign board", about=[target.BodyId])
            pre_tip, dressups = insertion(body)
            captured = None
            if dressups and pre_tip is not None:
                captured = self.capture_dressup_stack(dressups)
                body.Tip = pre_tip
                self.doc.recompute()
            before = body.Tip.Shape.copy()
            placement = tref.world_placement
            binder = body.newObject("PartDesign::SubShapeBinder", "CutProfile")
            binder.Label = "Shared cut profile"
            binder.Relative = False
            binder.Support = [(master, [""])]
            binder.Placement = placement.inverse().multiply(master.Placement)
            start_normal = binder.Placement.Rotation.multVec(V(0, 0, 1))
            cut_dir = unit(frame.dir(-normal))
            through = bool(op.get("through")) and target == targets[0]
            floor = None
            if to_face := op.get("to_face"):
                floor = self._find_floor_cutter(body, cut_dir, frame.dir(vec(to_face["normal"])),
                                                frame.pt(vec(to_face["point"])))
            tied_to = (getattr(floor, "SSOp", "") or floor.Name) if floor is not None else ""
            pocket = self.pd_pocket(body, binder, depth, "Cut", through=through,
                                    reversed_dir=cut_dir.dot(start_normal) > 0, oid=op["id"], tied_to=tied_to)
            if floor is not None:
                self.follow_pocket_floor(pocket, binder, floor, cut_dir)
            pockets.append((pocket, before))
            if captured:
                replays.append((body, target.BodyId, captured))
        self.doc.recompute()
        for pocket, before in pockets:
            self.check_result(before, pocket.Shape, -depth)
        for body, bid, captured in replays:
            self.replay_dressup_stack(body, bid, captured, face_shift=None)
        if ("region" in op["target"] and "rect" not in op["target"]) or (loose and geom and geom[0] == "poly"):
            self.retire_pulled_lines(world_face, normal, targets[0].BodyId, op["target"], is_cut=True)
        return [target.BodyId for target in targets]

    def _target_body_hint(self, tgt):
        if "held" in tgt:
            return tgt["held"][2]
        if "face" in tgt:
            return tgt["face"]["body"]
        if "rect" in tgt:
            pl = self.rect_obj(tgt["rect"])
            return pl.OnBody if pl is not None else ""
        return ""

    def _push_boolean(self, op):
        d = float(op["distance"])
        tgt = op["target"]
        outside = bool(op.get("outside"))
        reach = op.get("reach")
        # Unwrap trailing dress-ups (Fillet, Chamfer, ProfilePipe) before resolving face targets so a face push
        # extrudes the full un-rounded face and inserts before the dress-ups (H394, T322).
        on_hint = self._target_body_hint(tgt)
        unwrapped = None
        source_shape = None
        if on_hint and on_hint in self.bodies():
            hint_ref = self.board(on_hint)
            site = insertion_for(hint_ref, outside=outside)
            if site is not None:
                hc, hpat, hpre, hdress = site
                if hdress and hpre is not None:
                    captured = self.capture_dressup_stack(hdress)
                    saved_tip = hc.Tip
                    hc.Tip = hpre
                    self.doc.recompute()
                    unwrapped = (hc, hpat, saved_tip, captured)
                    if hpat is not None and not outside:
                        # The station still reads pattern.BaseFeature, even with the Body Tip rolled back.
                        source_shape = hpre.Shape.copy()
                        source_shape.transformShape(hint_ref.world_placement.toMatrix(), True)

        try:
            world_face, n, on, pl, loose, geom = self._resolve_push_target(tgt, source_shape)
        except OpError:
            if unwrapped is not None and "face" in tgt and "region" not in tgt:
                hc, _, saved_tip, _ = unwrapped
                hc.Tip = saved_tip
                self.doc.recompute()
                try:
                    self.resolve_face(tgt["face"])
                except OpError:
                    pass
                else:
                    raise OpError("can't push that face: a chamfer, edge profile or screw hole makes it, and those go on last. Right-click its step in Properties and Bake in first",
                                  about=[on_hint])
            raise
        if not on:
            raise OpError("use new_board to create a board")

        # draw-on-face edit: the feature lands in the target board's own frame
        target_ref = self.board(on)
        target = target_ref.obj
        if d < 0 and op["type"] == "push_pull" and not target_ref.features.before_pattern and not outside:
            targets = self._component_cut_members(target, world_face, n * d, reach=reach)
            if len(targets) > 1:
                definitions = {self.board(member).definition.Name for member in targets}
                if len(definitions) == len(targets):
                    if unwrapped is not None:
                        unwrapped[0].Tip = unwrapped[2]
                        self.doc.recompute()
                    return self._push_shared_cut(op, world_face, n, pl, loose, geom, targets)
        if outside and target_ref.outside_mode != "after_pattern":
            if unwrapped is not None:
                unwrapped[0].Tip = unwrapped[2]
                self.doc.recompute()
            if d < 0 and target_ref.outside_scope == target and "held" not in tgt:
                targets = self._component_cut_members(target, world_face, n * d, upstream=False, reach=reach)
                if len(targets) > 1 and all(self.board(member).outside_scope == member for member in targets):
                    changed = []
                    for member in targets:
                        changed.extend(self._push_outside(op, member, world_face, n, pl, loose and member == target))
                    return changed
            return self._push_outside(op, target, world_face, n, pl, loose)
        c, fr, pattern = target_ref.feature_target(outside=outside)
        face_shift = None
        if "face" in tgt and "region" not in tgt:
            local_pt = fr.pt(vec(tgt["face"]["point"]))
            local_n = unit(fr.dir(n))
            face_shift = (local_pt, local_n, local_n * d)
            self._dressup_face_shifts[c.Name] = face_shift
        if pattern is not None and outside:
            fr = Frame()
            fr.into(self._parent_placement(c).multiply(c.Placement))
            if d < 0:
                d = -self._row_cut_depth(pattern, target, world_face, -n, -d, reach=reach)
            if "face" in tgt and "region" not in tgt:
                local_pt = fr.pt(vec(tgt["face"]["point"]))
                local_n = unit(fr.dir(n))
                face_shift = (local_pt, local_n, local_n * d)
                self._dressup_face_shifts[c.Name] = face_shift
            changed = self._push_partdesign(op, target, c, fr, world_face, n, on, pl, loose, geom,
                                            after_pattern=True, distance=d)
            if unwrapped is not None:
                self.replay_dressup_stack(c, on, unwrapped[3], face_shift=face_shift)
            return changed
        if pattern is not None and (unwrapped is not None or c.Tip != pattern):
            outside_tip = unwrapped[2] if unwrapped is not None else c.Tip
            if unwrapped is None and c.Tip != pattern:
                # FreeCAD inserts new features immediately after the current Body Tip.
                c.Tip = pattern.BaseFeature
            changed = self._push_partdesign(op, target, c, fr, world_face, n, on, pl, loose, geom)
            new_base = self.replay_dressup_stack(c, on, unwrapped[3], face_shift=face_shift) if unwrapped is not None else c.Tip
            pattern.BaseFeature = new_base
            self.set_tip(c, outside_tip)
            return changed
        if c.Tip is None:
            raise OpError(f"'{on}' has no solid yet", about=[on])
        changed = self._push_partdesign(op, target, c, fr, world_face, n, on, pl, loose, geom)
        if unwrapped is not None:
            self.replay_dressup_stack(c, on, unwrapped[3], face_shift=face_shift)
        return changed
