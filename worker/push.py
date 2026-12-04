"""Rectangles and Push/Pull: new boards, cuts and joins, through-cuts (I24), pocket-floor ties (T59).

Auto-discovered `PushActions`: handles rect, rectangle/circle/polygon/line-profile/region pushes, through-cuts
(`SSThrough`, `through_all`; does not imply arbitrary face-attachment), pocket-floor ties (`_find_floor_cutter`,
`tie_to_floor`, `SSTiedTo`, `_detach_floor_cuts`), `edge_fit`, and `resize_stock` (returning sibling `BodyId`s via
`plane_fit.family_bodies`). Consecutive cuts share `Part::Cut` with compound cutters; consecutive additions use
`Part::MultiFuse` (older per-op chains remain supported). Cutter identity follows `SSOp` (`cutter_of`/`tools_of`)."""
import math
import re
import FreeCAD as App
import Part
from common import NORMAL_TOL, Frame, OpError, TOL, V, add_props, rotation_from, unit, vec


CONTRACTS = [
    {
        "type": "push_pull",
        "fields": {
            "target": {"kind": "Target"},
            "distance": {"kind": "float-convertible", "min_abs": 0.001},
            "through": {"required": False, "kind": "bool", "default": False},
            "to_face": {"required": False, "kind": "FacePlane", "nullable": True},
            # The handler reads these only to reject obsolete modes when truthy.
            "body": {"required": False, "kind": "any"},
            "edge_fit": {"required": False, "kind": "any"},
            "resize_stock": {"required": False, "kind": "any"},
            "note": {"required": False, "kind": "string", "ignored": True},
        },
        "refers_to": ["target.region.lines", "target.rect", "target.face.body"],
        "creates": ["id"],
        "tool": "viewport/tools/push_tool.gd",
    },
    {
        "type": "rect",
        "fields": {
            "plane": {"required": True, "kind": "Plane"},
            "size": {"required": True, "kind": "[number, number]", "movement": "PlaneLocal"},
            "corner": {"required": False, "kind": "[number, number]", "movement": "PlaneLocal", "default": [0, 0]},
            "x": {"required": False, "kind": "[number, number, number]", "movement": "Direction"},
        },
        "refers_to": ["plane.on.body"],
        "creates": ["id"],
        "tool": "viewport/tools/rect_tool.gd",
    },
]


class PushActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    # ---------- helpers ----------
    @staticmethod
    def _axis_of(u):
        return next((i for i in range(3) if abs(abs(u[i]) - 1.0) < 1e-6), None)

    @staticmethod
    def _has_expr(obj, prop):
        return any(path.lstrip(".") == prop for path, _ in getattr(obj, "ExpressionEngine", []))

    @staticmethod
    def _cut_far_level(src, axis, sign):
        edge = "XYZ"[axis] + ("Max" if sign > 0 else "Min")
        return getattr(src.Base.Shape.BoundBox, edge) + sign * src.LengthFwd.Value

    # ---------- operations ----------
    @staticmethod
    def through_all(ext, plane, run_base, direction, level_pt):
        """A cut pushed to the opposite face (I24): its length follows the board instead of a number. It runs to
        the far side of the board (as it was before this run of cuts) plus 1 mm, and back past the face it was
        drawn on by as much as the board has grown on that side since. Make the board thicker or thinner in
        FreeCAD and the hole stays through. Only for axis-aligned pushes (all of them, today)."""
        u = unit(direction)
        axis = PushActions._axis_of(u)
        if axis is None:
            return
        A = "XYZ"[axis]
        bb = run_base.Shape.BoundBox
        lo, hi = getattr(bb, A + "Min"), getattr(bb, A + "Max")
        level = level_pt[axis]
        P, B = plane.Name, run_base.Name
        if u[axis] < 0:            # cutting toward the board's low side
            fwd = f"({P}.Shape.BoundBox.{A}Min - {B}.Shape.BoundBox.{A}Min) * 1mm + 1mm"
            grown = f"{B}.Shape.BoundBox.{A}Max - {P}.Shape.BoundBox.{A}Max - {hi - level!r}"
        else:
            fwd = f"({B}.Shape.BoundBox.{A}Max - {P}.Shape.BoundBox.{A}Max) * 1mm + 1mm"
            grown = f"{P}.Shape.BoundBox.{A}Min - {B}.Shape.BoundBox.{A}Min - {level - lo!r}"
        ext.setExpression("LengthFwd", fwd)
        ext.setExpression("LengthRev", f"(({grown}) > 0 ? ({grown}) : 0) * 1mm")

    @staticmethod
    def tie_to_floor(ext, plane, floor_ext, direction):
        """A cut made up to a pocket's floor (T59, I26b): its length follows the floor cutter's depth."""
        u = unit(direction)
        axis = PushActions._axis_of(u)
        if axis is None:
            return
        A = "XYZ"[axis]
        NB, FB, FE = plane.Name, floor_ext.Base.Name, floor_ext.Name
        if u[axis] < 0:
            fwd = f"({NB}.Shape.BoundBox.{A}Min - {FB}.Shape.BoundBox.{A}Min) * 1mm + {FE}.LengthFwd"
        else:
            fwd = f"({FB}.Shape.BoundBox.{A}Max - {NB}.Shape.BoundBox.{A}Max) * 1mm + {FE}.LengthFwd"
        ext.setExpression("LengthFwd", fwd)

    def _find_floor_cutter(self, container, direction, face_normal, point):
        """Find the first Part::Extrusion cutter in container whose far end is the floor at (point, face_normal)."""
        u = unit(direction)
        axis = self._axis_of(u)
        if axis is None:
            return None
        if unit(face_normal).dot(u) > -NORMAL_TOL:
            return None
        sign = 1.0 if u[axis] > 0 else -1.0
        for b in container.Group:
            if b.TypeId != "Part::Cut":
                continue
            for t in self.tools_of(b):
                src = t.Base if self.is_array(t) else t
                if src is None or src.TypeId != "Part::Extrusion" or src.Base is None:
                    continue
                if getattr(src, "SSThrough", False) or self._has_expr(src, "LengthRev"):
                    continue
                if src.Base.Shape.isNull() or t.Shape.isNull() or src.Dir.Length < 1e-12:
                    continue
                sd = unit(src.Dir)
                if self._axis_of(sd) != axis or (sd - u).Length > 1e-6:
                    continue
                if abs(self._cut_far_level(src, axis, sign) - point[axis]) <= TOL and t.Shape.isInside(point, TOL, True):
                    return src
        return None

    def _detach_floor_cuts(self, board, face_normal, point):
        """Pushing a tied pocket's floor again detaches it, keeping its current depth (I26b)."""
        c, fr = self.edit_frame(board)
        p = fr.pt(point)
        fn = unit(fr.dir(face_normal))
        for b in c.Group:
            if b.TypeId != "Part::Cut":
                continue
            for t in self.tools_of(b):
                src = t.Base if self.is_array(t) else t
                if src is None or src.TypeId != "Part::Extrusion" or src.Base is None:
                    continue
                if not getattr(src, "SSTiedTo", ""):
                    continue
                if src.Base.Shape.isNull() or t.Shape.isNull() or src.Dir.Length < 1e-12:
                    continue
                sd = unit(src.Dir)
                axis = self._axis_of(sd)
                if axis is None or fn.dot(sd) > -NORMAL_TOL:
                    continue
                sign = 1.0 if sd[axis] > 0 else -1.0
                if abs(self._cut_far_level(src, axis, sign) - p[axis]) <= TOL and t.Shape.isInside(p, TOL, True):
                    val = src.LengthFwd.Value
                    src.setExpression("LengthFwd", None)
                    src.LengthFwd = val
                    src.SSTiedTo = ""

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

    def _resolve_push_target(self, tgt):
        """Resolve a push_pull or new_board target dict into (world_face, n, on, pl, geom)."""
        if "rect" in tgt:
            pl = self.rect_obj(tgt["rect"])
            if pl is None:
                raise OpError(f"unknown rect '{tgt['rect']}'", about=[tgt["rect"]])
            polygonal = getattr(pl, "SSRole", "") == "line-profile"
            ngon = getattr(pl, "SSRole", "") == "polygon-profile"
            circular = pl.TypeId == "Sketcher::SketchObject" and not ngon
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
            loose = any(g.TypeId == "App::DocumentObjectGroup" for g in pl.InList)
        elif "face" in tgt:
            _, world_face, n = self.resolve_face(tgt["face"])
            on = tgt["face"]["body"]
            pl, loose, geom = None, False, None
        elif "region" in tgt:
            world_face, n = self.region_face(tgt["region"])
            on, pl, loose, geom = "", None, False, None
        else:
            raise OpError("push needs a profile, face or closed region")

        if "region" in tgt:
            known = {getattr(o, "SSLineId", "") for o in self.doc.Objects}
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
                drawings = [edge for obj in self.doc.Objects if getattr(obj, "SSLineId", "") in ids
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
        world_face, n, on, pl, loose, geom = self._resolve_push_target(tgt)
        group = op.get("group", "")
        if group and not on:
            raise OpError("a new component needs the board the shape was drawn on")
        near = self._component_origin(op, on) if on and (group or op.get("assembly")) else None
        if near is not None and geom and geom[0] == "rect":
            geom = self._rect_from_corner(geom, near)
        # A47: the board holds its whole pose (where the drawing started, which way it faces); the drawing sits
        # at zero inside it, so the extrusion runs along the board's own z.
        pose = self._board_pose(world_face, n, pl, geom, tgt, near)
        c = self.new_board(bid, pose)
        fr = Frame()
        fr.into(pose)
        if pl is not None and geom[0] != "poly":
            kind, args = geom
            zero, ex, ey = V(0, 0, 0), fr.dir(args[1]), fr.dir(args[2])
            if kind == "ngon":
                base = self.polygon_feature(zero, ex, ey, args[3], args[4], f"{tgt['rect']} again",
                                            existing=pl if loose else None)
            elif kind == "circle":
                base = self.circle_feature(zero, ex, ey, args[3], f"{tgt['rect']} again", existing=pl if loose else None)
            else:
                base = self.plane_feature(zero, ex, ey, "" if loose else f"{tgt['rect']} again",
                                          existing=pl if loose else None)
        else:
            label = f"{tgt['rect']} outline" if pl is not None else f"{oid} face"
            local = world_face.copy()
            where, local.Placement = local.Placement, App.Placement()   # a face read off a board carries its place
            local.transformShape(pose.inverse().multiply(where).toMatrix(), True)   # baked in: the face sits at zero
            base = self.face_feature(local, label)
        self.put_in(c, base)
        ext = self.extrusion(base, V(0, 0, d), d, f"{oid} push")     # the board faces along the drawing's normal
        add_props(ext, SSOp=oid)
        self.set_tip(c, ext)
        assembly = op.get("assembly")
        share_piece = op.get("share_piece", False)
        source = self.body(on) if share_piece and on and (group or assembly) else None
        siblings = self.linked_instances(source) if source is not None else []
        changed = [bid]
        if siblings:                             # A50: both boards keep their own shared definitions
            changed = self.attach_linked_pull(source, c, siblings, group, self.pulled_assembly_name(group), assembly)
        elif group:                              # A49: the board it came off and the piece, one component
            self.op_make_assembly({"targets": [on, bid], "new_id": group, "name": self.pulled_assembly_name(group)})
            add_props(self.assemblies()[group], SSPulledPiece=bid)   # ungroup re-bases it (A48, H293)
            changed.append(on)
        elif assembly:                           # drawn inside an entered assembly: it joins it (T20)
            asm = self.assemblies().get(assembly)
            if asm is None:
                raise OpError(f"unknown assembly '{assembly}'", about=[assembly])
            asm.addObject(c)
            self.bind_assembly_member(c, asm)
        self.doc.recompute()
        if not Part.getShape(c).Solids:
            raise OpError("the push didn't make a solid")
        if fit:
            import plane_fit
            fitted = plane_fit.apply(self, dict(body=bid, target_body=fit["target_body"], axis=2,
                                                face=fit["face"], fit_mode=fit.get("fit_mode", 0)))
            return list(dict.fromkeys(changed + fitted))
        return changed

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
        board, _, normal = self.resolve_face(tgt["face"])
        if plane_fit.resize_face(self, board, normal, d):
            return plane_fit.family_bodies(self, board)
        return self._push_boolean(op)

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
        if to_face is not None and (d >= 0 or op.get("through")):
            raise OpError("to_face is only for a cut into a board")
        if "face" in tgt and "region" not in tgt:
            import plane_fit
            board = self.body(tgt["face"]["body"])
            if plane_fit.fitted_end(board) is not None:      # pushing a tied end again detaches it (I26b, I40)
                if plane_fit.push_fitted_end(self, board, unit(vec(tgt["face"]["normal"])), vec(tgt["face"]["point"]), d):
                    if to_face is not None:
                        raise OpError("to_face is only for a cut into a board")
                    return plane_fit.family_bodies(self, board)
            self._detach_floor_cuts(board, vec(tgt["face"]["normal"]), vec(tgt["face"]["point"]))
        return self._push_boolean(op)

    def _push_boolean(self, op):
        d = float(op["distance"])
        tgt = op["target"]
        oid = op["id"]
        to_face = op.get("to_face")
        world_face, n, on, pl, loose, geom = self._resolve_push_target(tgt)
        if not on:
            raise OpError("use new_board to create a board")

        # draw-on-face edit: the extrusion lands in the target board's own frame
        target = self.body(on)
        c, fr = self.edit_frame(target)
        if c.Tip is None:
            raise OpError(f"'{on}' has no solid yet", about=[on])
        if pl is not None:
            kind, args = geom
            if kind == "poly":
                base = self.face_feature(fr.shape(world_face), f"{tgt['rect']} outline")
            else:
                if kind == "ngon":
                    p0, ex, ey, radius, sides = args
                elif kind == "circle":
                    p0, ex, ey, radius = args
                else:
                    p0, ex, ey = args
                lp0, lex, ley = fr.pt(p0), fr.dir(ex), fr.dir(ey)
                if kind == "ngon":
                    base = self.polygon_feature(lp0, lex, ley, radius, sides, f"{tgt['rect']} again",
                                                existing=pl if loose else None)
                elif kind == "circle":
                    base = self.circle_feature(lp0, lex, ley, radius, f"{tgt['rect']} again", existing=pl if loose else None)
                elif loose:
                    base = self.plane_feature(lp0, lex, ley, "", existing=pl)
                else:
                    base = self.plane_feature(lp0, lex, ley, f"{tgt['rect']} again")
        else:
            base = self.face_feature(fr.shape(world_face), f"{oid} face")
        before = c.Tip.Shape
        run_base = c.Tip.Base if (d < 0 and self.is_cut_run(c.Tip)) else c.Tip
        ext = self.extrusion(base, fr.dir(n * d), d, f"{oid} push")
        through = bool(op.get("through")) and d < 0
        floor_ext = None
        if to_face is not None:
            floor_ext = self._find_floor_cutter(
                c, fr.dir(n * d), fr.dir(vec(to_face["normal"])), fr.pt(vec(to_face["point"])))
        tied_to = (getattr(floor_ext, "SSOp", "") or floor_ext.Name) if floor_ext is not None else ""
        add_props(ext, SSOp=oid, SSTiedTo=tied_to, **({"SSThrough": True} if through else {}))
        self.put_in(c, base, ext)
        if through:
            self.through_all(ext, base, run_base, fr.dir(n * d), fr.pt(world_face.CenterOfMass))
        elif floor_ext is not None:
            self.tie_to_floor(ext, base, floor_ext, fr.dir(n * d))
        b = self.boolean(c, ext, d, oid)
        self.doc.recompute()
        self.check_result(before, b.Shape, d)
        return [on]
