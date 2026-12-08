"""Connect (Loft): PartDesign::AdditiveLoft between two or more drawings or board faces (H373, T295).

Auto-discovered `LoftActions`: `op_loft` builds a `PartDesign::AdditiveLoft` inside the first section's
`PartDesign::Body` when the first section is a board's face, or in a new `PartDesign::Body` otherwise.
Drawing sections stay live `Sketcher::SketchObject`s inside the Body (retaining `RectId`) so editing a
drawing updates the loft. Entry points: op_loft."""
import FreeCAD as App
import Part

from board_kinds import row_kind
from common import Frame, NORMAL_TOL, OpError, PICK_TOL, TOL, V, add_props, rotation_from, unit, vec
from naming import set_label


CONTRACTS = [{
    "type": "loft",
    "fields": {
        "sections": {
            "required": True, "kind": "any",
            "description": "Two or more sections in order, each {rect: RectId} or {face: FaceRef}.",
        },
        "ruled": {"required": False, "kind": "bool", "default": False},
        "body": {
            "required": False, "kind": "string",
            "description": "New BodyId when the first section is not a board's face.",
        },
    },
    "refers_to": [],
    "creates": ["id", "body"],
    "tool": "viewport/tools/push_tool.gd",
}]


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
        """Create a PartDesign::AdditiveLoft connecting two or more drawings or faces (H373, T295)."""
        sections = op["sections"]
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

        oid = op["id"]
        ruled = bool(op.get("ruled", False))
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
            bid = op.get("body", "")
            if not bid:
                raise OpError("loft needs a body id")
            if bid in self.bodies():
                raise OpError(f"body '{bid}' already exists", about=[bid])
            wf0, n0, _on0, pl0, _loose0, geom0 = resolved[0]
            pose = self._board_pose(wf0, n0, pl0, geom0, first, None)
            c = self.new_board(bid, pose)
            fr = Frame()
            fr.into(pose)
            section_refs = [self._loft_section_sketch(c, fr, first, resolved[0], "Section 1")]
            changed = [bid]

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
