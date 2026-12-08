"""Connect (Loft) and Sweep: PartDesign::AdditiveLoft and AdditivePipe (H373, H374, T295).

Auto-discovered `LoftActions`:
- `op_loft` builds a `PartDesign::AdditiveLoft` inside the first section's `PartDesign::Body`
  when the first section is a board's face, or in a new `PartDesign::Body` otherwise.
- `op_sweep` builds a `PartDesign::AdditivePipe` sweeping a profile `{rect: id}` along a live
  chain of `line`, `arc`, and `curve` drawings (`path`), inside the profile's board when on a
  face, or in a new `PartDesign::Body` otherwise.
Entry points: op_loft, op_sweep."""
import FreeCAD as App
import Part

from board_kinds import row_kind
from common import Frame, NORMAL_TOL, OpError, PICK_TOL, TOL, V, add_props, rotation_from, unit, vec
from naming import set_label


CONTRACTS = [
    {
        "type": "loft",
        "fields": {
            "sections": {
                "required": True, "kind": "any",
                "description": "Two or more sections in order, or one section when apex is given; each {rect: RectId} or {face: FaceRef}.",
            },
            "apex": {
                "required": False, "kind": "Point",
                "description": "World-space apex point for a single-section loft to a point (T294).",
            },
            "cut": {
                "required": False, "kind": "bool", "default": False,
                "description": "Cut into the board the drawing is on (SubtractiveLoft) instead of adding.",
            },
            "ruled": {"required": False, "kind": "bool", "default": False},
            "body": {
                "required": False, "kind": "string",
                "description": "New BodyId when the first section is not on a board.",
            },
        },
        "refers_to": [],
        "creates": ["id", "body"],
        "tool": "viewport/tools/push_tool.gd",
    },
    {
        "type": "sweep",
        "fields": {
            "profile": {
                "required": True, "kind": "any",
                "description": "Profile to sweep: {rect: RectId}.",
            },
            "path": {
                "required": True, "kind": "[string]",
                "description": "Line, arc, and curve drawing IDs joining end to end.",
            },
            "body": {
                "required": False, "kind": "string",
                "description": "New BodyId when the profile is not on a board's face.",
            },
        },
        "refers_to": ["profile.rect", "path"],
        "creates": ["id", "body"],
        "tool": "viewport/tools/push_tool.gd",
    },
]


class JoinedPathProxy:
    """Live wire joining path drawings whose snapped endpoints are within TOL (H374)."""

    def execute(self, obj):
        edges = []
        for link in obj.Sources:
            for e in link.Shape.Edges:
                ec = e.copy()
                for v in ec.Vertexes:
                    v.Tolerance = max(v.Tolerance, TOL * 2.0)
                edges.append(ec)
        if edges:
            obj.Shape = Part.Wire(edges)

    def dumps(self):
        return None

    def loads(self, _state):
        return None


def _validate_section(sec, index):
    if not isinstance(sec, dict):
        raise OpError(f"loft section {index + 1} must be an object")
    keys = set(sec.keys())
    if keys == {"rect"}:
        if not isinstance(sec["rect"], str) or not sec["rect"]:
            raise OpError(f"loft section {index + 1} rect must be a nonempty string")
        return "rect"
    if keys == {"face"}:
        face = sec["face"]
        if not isinstance(face, dict):
            raise OpError(f"loft section {index + 1} face must be an object")
        for k in ("body", "normal", "point"):
            if k not in face:
                raise OpError(f"loft section {index + 1} face.{k} is required")
        if not isinstance(face["body"], str) or not face["body"]:
            raise OpError(f"loft section {index + 1} face.body must be a nonempty string")
        return "face"
    raise OpError(f"loft section {index + 1} must specify either rect or face")


class LoftActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    @staticmethod
    def _loft_face_name(shape, local_pt, local_n):
        """Return 1-based FaceN on `shape` matching planar normal `local_n` and containing `local_pt`."""
        vtx = Part.Vertex(local_pt)
        matches = []
        for idx, face in enumerate(shape.Faces, 1):
            if not isinstance(face.Surface, Part.Plane):
                continue
            if face.normalAt(0, 0).dot(local_n) < NORMAL_TOL:
                continue
            dist = face.distToShape(vtx)[0]
            if dist <= PICK_TOL:
                matches.append((dist, f"Face{idx}"))
        if not matches:
            return None
        matches.sort(key=lambda item: item[0])
        return matches[0][1]

    def _loft_section_sketch(self, body, fr, sec, resolved, label):
        """Convert or adopt a section into a live Sketcher::SketchObject inside `body`."""
        world_face, _n, on, pl, loose, geom = resolved
        if "rect" in sec:
            rid = sec["rect"]
            if pl is not None and geom is not None and geom[0] != "poly":
                kind, args = geom
                p0, ex, ey = fr.pt(args[0]), fr.dir(args[1]), fr.dir(args[2])
                sk_pose = App.Placement(p0, rotation_from(unit(ex), unit(ey), unit(ex.cross(ey))))
                if kind == "ngon":
                    if loose:
                        return self.pd_adopt_sketch(body, pl, sk_pose, pl.Label or label)
                    if pl in body.Group and pl.TypeId == "Sketcher::SketchObject":
                        return pl
                    sk = self.polygon_feature(V(0, 0, 0), ex, ey, args[3], args[4], label)
                    return self.pd_adopt_sketch(body, sk, sk_pose, label)
                if kind == "circle":
                    if loose:
                        return self.pd_adopt_sketch(body, pl, sk_pose, pl.Label or label)
                    if pl in body.Group and pl.TypeId == "Sketcher::SketchObject":
                        return pl
                    sk = self.circle_feature(V(0, 0, 0), ex, ey, args[3], label)
                    return self.pd_adopt_sketch(body, sk, sk_pose, label)
                # kind == "rect": Part::Plane or rect-profile sketch
                if not loose and pl in body.Group and pl.TypeId == "Sketcher::SketchObject":
                    return pl
                sk = self.pd_rect_sketch(
                    body, p0, ex, ey, pl.Label or label,
                    rect_id=rid if loose else "", on_body=on if loose else "",
                )
                if loose:
                    self._remove_loose_drawing(pl)
                return sk
            # Closed line-profile (or arbitrary planar drawing): project into body-local sketch
            local = fr.shape(world_face)
            sk = self.pd_profile_sketch(body, local, (pl.Label if pl is not None else "") or label)
            if loose and pl is not None:
                add_props(sk, RectId=rid, OnBody=on)
                self._remove_loose_drawing(pl)
            return sk
        # Secondary section is a board face: project it into a body-local sketch
        local = fr.shape(world_face)
        return self.pd_profile_sketch(body, local, label)

    def op_loft(self, op):
        """Create a PartDesign::AdditiveLoft (or SubtractiveLoft with apex+cut) (H373, H375, T294, T295)."""
        sections = op["sections"]
        ruled = bool(op.get("ruled", False))
        apex_raw = op.get("apex")
        cut = bool(op.get("cut", False))
        bid_opt = op.get("body", "")
        oid = op["id"]

        if apex_raw is not None:
            if not isinstance(sections, list) or len(sections) != 1:
                raise OpError("loft with apex needs exactly one section")
            apex_w = vec(apex_raw)
            kinds = [_validate_section(sections[0], 0)]
            resolved = [self._resolve_push_target(sections[0])]
            wf0, n0, on0, pl0, _loose0, geom0 = resolved[0]
            prof_n = unit(n0)
            prof_pt = wf0.CenterOfMass
            d_plane = (apex_w - prof_pt).dot(prof_n)
            first = sections[0]
            about_id = first["face"]["body"] if kinds[0] == "face" else first["rect"]
            if abs(d_plane) <= TOL:
                raise OpError("apex lies on the drawing's plane", about=[about_id])
            use_existing = kinds[0] == "face" or (bool(on0) and not bid_opt)
            if cut and not use_existing:
                raise OpError("cannot cut a loose drawing that is not on a board", about=[about_id])
            if cut and d_plane > TOL:
                raise OpError("cut apex must be inside the board, not in front of the drawing", about=[about_id])

            base_vol = None
            if use_existing:
                bid = first["face"]["body"] if kinds[0] == "face" else on0
                board = self.body(bid)
                if board is None:
                    raise OpError(f"unknown board '{bid}'", about=[bid])
                c, fr = self.edit_frame(board)
                if getattr(c, "TypeId", "") != "PartDesign::Body":
                    raise OpError(f"cannot loft from '{bid}': not a PartDesign body", about=[bid])
                if row_kind(getattr(c, "Tip", None)) in ("linear", "polar"):
                    raise OpError("cannot loft from a face of a row; detach or make unique first", about=[bid])
                base_tip = c.Tip
                if base_tip is None:
                    raise OpError(f"board '{bid}' has no solid to loft from", about=[bid])
                apex_local = fr.pt(apex_w)
                if cut:
                    if not base_tip.Shape.isInside(apex_local, TOL, True):
                        raise OpError("cut goes through the board", about=[bid])
                    base_vol = base_tip.Shape.Volume
                if kinds[0] == "face":
                    local_pt = fr.pt(vec(first["face"]["point"]))
                    local_n = unit(fr.dir(vec(first["face"]["normal"])))
                    face_name = self._loft_face_name(base_tip.Shape, local_pt, local_n)
                    if face_name is None:
                        raise OpError("could not match face on board for loft", about=[bid])
                    section_refs = [(base_tip, [face_name])]
                else:
                    section_refs = [self._loft_section_sketch(c, fr, first, resolved[0], "Section 1")]
                import plane_fit
                changed = plane_fit.family_bodies(self, board)
            else:
                if not bid_opt:
                    raise OpError("loft needs a body id")
                if bid_opt in self.bodies():
                    raise OpError(f"body '{bid_opt}' already exists", about=[bid_opt])
                pose = self._board_pose(wf0, n0, pl0, geom0, first, None)
                c = self.new_board(bid_opt, pose)
                fr = Frame()
                fr.into(pose)
                apex_local = fr.pt(apex_w)
                section_refs = [self._loft_section_sketch(c, fr, first, resolved[0], "Section 1")]
                changed = [bid_opt]

            apex_sk = c.newObject("Sketcher::SketchObject", "Apex")
            set_label(apex_sk, "Apex")
            apex_sk.MapMode = "Deactivated"
            apex_sk.Placement = App.Placement(apex_local, App.Rotation())
            apex_sk.addGeometry(Part.Point(V(0, 0, 0)), False)
            section_refs.append(apex_sk)

            feat_type = "PartDesign::SubtractiveLoft" if cut else "PartDesign::AdditiveLoft"
            feat_name = "Dimple" if cut else "Loft"
            loft = c.newObject(feat_type, feat_name)
            set_label(loft, feat_name)
            loft.Profile = section_refs[0]
            loft.Sections = section_refs[1:]
            loft.Ruled = ruled
            loft.Refine = True
            add_props(loft, SSOp=oid, SSOps=oid)
            self.set_tip(c, loft)
            for ref in section_refs:
                if hasattr(ref, "Visibility"):
                    ref.Visibility = False
            self.doc.recompute()

            if "Invalid" in loft.State or "Error" in loft.State or loft.Shape is None or loft.Shape.isNull():
                raise OpError("FreeCAD couldn't compute a valid loft to this apex")
            if not loft.Shape.isValid():
                raise OpError("loft produced an invalid solid")
            if len(loft.Shape.Solids) != 1:
                raise OpError("loft did not form a single valid solid")
            if loft.Shape.Volume < TOL:
                raise OpError("loft has zero volume")
            if cut and base_vol is not None and loft.Shape.Volume >= base_vol - TOL:
                raise OpError("cut did not remove material from the board", about=[about_id])
            return changed

        if cut:
            raise OpError("loft cut is only supported with apex")
        if not isinstance(sections, list) or len(sections) < 2:
            raise OpError("loft needs at least two sections")
        kinds = [_validate_section(sec, i) for i, sec in enumerate(sections)]
        resolved = [self._resolve_push_target(sec) for sec in sections]

        # Reject duplicate sections
        seen_rects = set()
        seen_faces = []
        for sec, kind, res in zip(sections, kinds, resolved):
            if kind == "rect":
                rid = sec["rect"]
                if rid in seen_rects:
                    raise OpError("loft sections must be distinct", about=[rid])
                seen_rects.add(rid)
            else:
                face, n = res[0], unit(res[1])
                pt = face.CenterOfMass
                bid_f = sec["face"]["body"]
                for obid, on_f, opt in seen_faces:
                    if obid == bid_f and on_f.dot(n) >= NORMAL_TOL and abs((pt - opt).dot(n)) <= TOL:
                        raise OpError("loft sections must be distinct", about=[bid_f])
                seen_faces.append((bid_f, n, pt))

        # Reject coplanar or crossing consecutive sections
        for i in range(len(resolved) - 1):
            fa, na = resolved[i][0], unit(resolved[i][1])
            fb, nb = resolved[i + 1][0], unit(resolved[i + 1][1])
            pa, pb = fa.CenterOfMass, fb.CenterOfMass
            if abs(na.dot(nb)) >= NORMAL_TOL and abs((pb - pa).dot(na)) <= TOL:
                raise OpError("loft section lies on the same plane as the previous section")
            if fa.distToShape(fb)[0] <= TOL:
                raise OpError("loft sections cross each other")

        first = sections[0]
        if kinds[0] == "face":
            bid = first["face"]["body"]
            board = self.body(bid)
            if board is None:
                raise OpError(f"unknown board '{bid}'", about=[bid])
            c, fr = self.edit_frame(board)
            if getattr(c, "TypeId", "") != "PartDesign::Body":
                raise OpError(f"cannot loft from '{bid}': not a PartDesign body", about=[bid])
            if row_kind(getattr(c, "Tip", None)) in ("linear", "polar"):
                raise OpError("cannot loft from a face of a row; detach or make unique first", about=[bid])
            base_tip = c.Tip
            if base_tip is None:
                raise OpError(f"board '{bid}' has no solid to loft from", about=[bid])
            local_pt = fr.pt(vec(first["face"]["point"]))
            local_n = unit(fr.dir(vec(first["face"]["normal"])))
            face_name = self._loft_face_name(base_tip.Shape, local_pt, local_n)
            if face_name is None:
                raise OpError("could not match face on board for loft", about=[bid])
            section_refs = [(base_tip, [face_name])]
            import plane_fit
            changed = plane_fit.family_bodies(self, board)
        else:
            if not bid_opt:
                raise OpError("loft needs a body id")
            if bid_opt in self.bodies():
                raise OpError(f"body '{bid_opt}' already exists", about=[bid_opt])
            wf0, n0, _on0, pl0, _loose0, geom0 = resolved[0]
            pose = self._board_pose(wf0, n0, pl0, geom0, first, None)
            c = self.new_board(bid_opt, pose)
            fr = Frame()
            fr.into(pose)
            section_refs = [self._loft_section_sketch(c, fr, first, resolved[0], "Section 1")]
            changed = [bid_opt]

        for i in range(1, len(sections)):
            section_refs.append(self._loft_section_sketch(c, fr, sections[i], resolved[i], f"Section {i + 1}"))

        loft = c.newObject("PartDesign::AdditiveLoft", "Loft")
        set_label(loft, "Loft")
        loft.Profile = section_refs[0]
        loft.Sections = section_refs[1:]
        loft.Ruled = ruled
        loft.Refine = True
        add_props(loft, SSOp=oid, SSOps=oid)
        self.set_tip(c, loft)
        for ref in section_refs:
            if hasattr(ref, "Visibility"):
                ref.Visibility = False
        self.doc.recompute()

        if "Invalid" in loft.State or "Error" in loft.State or loft.Shape is None or loft.Shape.isNull():
            raise OpError("FreeCAD couldn't compute a valid loft between these sections")
        if not loft.Shape.isValid():
            raise OpError("loft produced an invalid solid")
        if len(loft.Shape.Solids) != 1:
            raise OpError("loft did not form a single valid solid")
        if loft.Shape.Volume < TOL:
            raise OpError("loft has zero volume")
        return changed

    @staticmethod
    def _edge_endpoints(edge):
        return edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)

    def _validate_sweep_path(self, path_ids, prof_pt, prof_n, prof_id):
        if not path_ids:
            raise OpError("sweep needs at least one path drawing")
        if len(set(path_ids)) != len(path_ids):
            raise OpError("sweep path drawings must be distinct")
        objs = []
        edges = []
        for pid in path_ids:
            obj = self.drawing(pid)
            if obj is None or getattr(obj, "SSLineId", "") != pid:
                raise OpError(f"sweep path '{pid}' is not a line, arc, or curve drawing", about=[pid])
            sh = self.world_shape(obj)
            if not sh.Edges:
                raise OpError(f"sweep path '{pid}' has no edges", about=[pid])
            objs.append(obj)
            edges.append(sh.Edges[0])

        pts = [self._edge_endpoints(e) for e in edges]
        if len(pts) == 1:
            d0 = abs((pts[0][0] - prof_pt).dot(prof_n))
            d1 = abs((pts[0][1] - prof_pt).dot(prof_n))
            if min(d0, d1) > TOL:
                raise OpError(
                    f"sweep path does not start on the profile's plane (offset {min(d0, d1):.3f} mm)",
                    about=[prof_id, path_ids[0]],
                )
        else:
            # Determine which end of edge 0 joins edge 1; the other end is the path start.
            best = None
            for i0 in (0, 1):
                for i1 in (0, 1):
                    g = pts[0][i0].distanceToPoint(pts[1][i1])
                    if best is None or g < best[0]:
                        best = (g, i0, i1)
            gap, join0, join1 = best
            if gap > TOL:
                raise OpError(
                    f"sweep path pieces '{path_ids[0]}' and '{path_ids[1]}' do not join (gap {gap:.3f} mm)",
                    about=[path_ids[0], path_ids[1]],
                )
            path_start = pts[0][1 - join0]
            cur_end = pts[1][1 - join1]
            for idx in range(2, len(pts)):
                d0 = cur_end.distanceToPoint(pts[idx][0])
                d1 = cur_end.distanceToPoint(pts[idx][1])
                if d0 <= d1:
                    gap_i, next_end = d0, pts[idx][1]
                else:
                    gap_i, next_end = d1, pts[idx][0]
                if gap_i > TOL:
                    raise OpError(
                        f"sweep path pieces '{path_ids[idx - 1]}' and '{path_ids[idx]}' do not join (gap {gap_i:.3f} mm)",
                        about=[path_ids[idx - 1], path_ids[idx]],
                    )
                cur_end = next_end
            d_plane = abs((path_start - prof_pt).dot(prof_n))
            if d_plane > TOL:
                raise OpError(
                    f"sweep path does not start on the profile's plane (offset {d_plane:.3f} mm)",
                    about=[prof_id, path_ids[0]],
                )
        return objs, edges

    def op_sweep(self, op):
        """Create a PartDesign::AdditivePipe sweeping a profile along live path drawings (H374, T295)."""
        profile = op["profile"]
        if not isinstance(profile, dict) or set(profile.keys()) != {"rect"} or not isinstance(profile["rect"], str) or not profile["rect"]:
            raise OpError("sweep profile must be {rect: id}")
        rid = profile["rect"]
        resolved_prof = self._resolve_push_target(profile)
        wf0, n0, on0, pl0, _loose0, geom0 = resolved_prof
        prof_n = unit(n0)
        prof_pt = wf0.CenterOfMass

        path_ids = op["path"]
        path_objs, path_edges = self._validate_sweep_path(path_ids, prof_pt, prof_n, rid)

        oid = op["id"]
        if on0:
            board = self.body(on0)
            if board is None:
                raise OpError(f"unknown board '{on0}'", about=[on0])
            c, fr = self.edit_frame(board)
            if getattr(c, "TypeId", "") != "PartDesign::Body":
                raise OpError(f"cannot sweep from '{on0}': not a PartDesign body", about=[on0])
            if row_kind(getattr(c, "Tip", None)) in ("linear", "polar"):
                raise OpError("cannot sweep from a face of a row; detach or make unique first", about=[on0])
            import plane_fit
            changed = plane_fit.family_bodies(self, board)
        else:
            bid = op.get("body", "")
            if not bid:
                raise OpError("sweep needs a body id")
            if bid in self.bodies():
                raise OpError(f"body '{bid}' already exists", about=[bid])
            pose = self._board_pose(wf0, n0, pl0, geom0, profile, None)
            c = self.new_board(bid, pose)
            fr = Frame()
            fr.into(pose)
            changed = [bid]

        prof_sk = self._loft_section_sketch(c, fr, profile, resolved_prof, "Profile")

        sb = c.newObject("PartDesign::SubShapeBinder", "SweepSpine")
        sb.Support = [(obj, ("Edge1",)) for obj in path_objs]
        self.doc.recompute()
        if len(sb.Shape.Wires) != 1 or len(sb.Shape.Edges) != len(path_objs):
            # Tolerance-bridge tiny snapping gaps (<= TOL) via a live Part::FeaturePython in Lines
            jp = self.doc.addObject("Part::FeaturePython", "SweepPath")
            jp.addProperty("App::PropertyLinkList", "Sources", "Napkin")
            jp.Sources = path_objs
            jp.Proxy = JoinedPathProxy()
            lines_grp = self.lines_group() if hasattr(self, "lines_group") else self.doc.getObject("Lines")
            if lines_grp is not None:
                lines_grp.addObject(jp)
            jp.Visibility = False
            self.doc.recompute()
            sb.Support = [(jp, tuple(f"Edge{i + 1}" for i in range(len(path_objs))))]
            self.doc.recompute()

        edge_names = [f"Edge{i + 1}" for i in range(len(path_objs))]
        pipe = c.newObject("PartDesign::AdditivePipe", "Sweep")
        set_label(pipe, "Sweep")
        pipe.Profile = prof_sk
        pipe.Spine = (sb, edge_names)
        pipe.Transition = "Right corner"
        pipe.Refine = True
        add_props(pipe, SSOp=oid, SSOps=oid)
        self.set_tip(c, pipe)
        for ref in (prof_sk, sb):
            if hasattr(ref, "Visibility"):
                ref.Visibility = False
        self.doc.recompute()

        if "Invalid" in pipe.State or "Error" in pipe.State or pipe.Shape is None or pipe.Shape.isNull():
            bb = wf0.BoundBox
            half_ext = 0.5 * max(bb.XLength, bb.YLength, bb.ZLength)
            for e in path_edges:
                if isinstance(e.Curve, Part.Circle) and e.Curve.Radius < half_ext - TOL:
                    raise OpError(
                        f"sweep bend (radius {e.Curve.Radius:.1f} mm) is tighter than the profile",
                        about=[rid, *path_ids],
                    )
            raise OpError("FreeCAD couldn't sweep this profile along the path", about=[rid, *path_ids])
        if not pipe.Shape.isValid() or len(pipe.Shape.Solids) != 1:
            raise OpError("sweep did not form a single valid solid", about=[rid, *path_ids])
        if pipe.Shape.Volume < TOL:
            raise OpError("sweep has zero volume", about=[rid, *path_ids])
        return changed
