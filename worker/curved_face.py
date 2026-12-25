"""Drawing on a curved face (H806, T575): a circle or any flat drawing lies on the plane touching the face where the
first click was, and pulls in or out.

The drawing is a flat sketch placed on that tangent plane, holding `SSTouch` (the touching point, in the sketch's own
frame, so it goes where the drawing is moved). Once pulled, the sketch in the board's Body is attached natively
(`MapMode = TangentPlane`, on the face and a `PartDesign::Point` at the touching point), with `AttachmentOffset`
holding the frame the window drew in, so FreeCAD itself keeps it on the face when the board's curve or size changes
(probes/H806-tangent-sketch). A loose drawing isn't attached: FreeCAD reads a link from outside the Body in the
Body's own coordinates, so it would not follow a moved board.

A pull outward on a round face gets a second side up to the face, so no gap is left under it; a cut inward on a
hollow one gets a second side reaching the highest point of the surface above the plane, so no sliver is left
standing."""
import Part

from common import App, OpError, PICK_TOL, TOL, V, add_props, board_label, mesh_sag, unit
from face_grid import why_not
from naming import set_label

TOUCH_PROP = "SSTouch"
SEAM = 0.05             # mm: how far past the highest point a hollow face's cut reaches


class CurvedActions:
    def tangent_plane(self, spec):
        """A `plane.on` over a curved face -> (point, normal, touch, body id): the plane touching the face at `touch`
        (on the true surface), with `point` put on it. `spec` is a FaceRef; a `touch` in it is the first click of a run
        of drawings on one plane, so `point` (a later click, off the surface) is only projected."""
        ref = dict(spec, point=spec.get("touch", spec["point"]))
        obj, face, wanted = self.resolve_drill_face(ref, surfaces=None)
        board = board_label(ref["body"])
        from hole import drill_frame
        touch, n = drill_frame(face, V(*ref["point"]), wanted)
        u, v = face.Surface.parameter(touch)
        reason = why_not(face, u, v, board)
        if reason:
            raise OpError(reason, about=[ref["body"]])
        p = V(*spec["point"])
        return p - n * (p - touch).dot(n), n, touch, ref["body"]

    def mark_touch(self, names_before, touch):
        """The drawings an op just made on a curved face remember where it touches, in their own frame."""
        for obj in self.doc.Objects:
            if obj.Name in names_before or not getattr(obj, "OnBody", ""):
                continue
            local = obj.Placement.inverse().multVec(touch)
            add_props(obj, **{TOUCH_PROP: local})

    def touch_of(self, pl, target):
        """The touching point (world) of the drawing(s) a push takes, or None when they lie on a flat face or none."""
        drawn = [pl] if pl is not None else []
        ids = set(target.get("region", {}).get("lines", []))
        if ids:
            drawn += [o for o in self.doc.Objects if getattr(o, "SSLineId", "") in ids or getattr(o, "RectId", "") in ids]
        for obj in drawn:
            if hasattr(obj, TOUCH_PROP):
                return obj.getGlobalPlacement().multVec(getattr(obj, TOUCH_PROP))
        return None

    def attach_to_face(self, c, sk, touch, label):
        """Attach `sk` (in Body `c`, already placed on the tangent plane) to the face of the Tip it touches at `touch`
        (Body coordinates) -> (feature, face name, face). A point at the touching point goes with it."""
        base = c.Tip
        here = Part.Vertex(touch)
        normal = sk.Placement.Rotation.multVec(V(0, 0, 1))
        best = None
        for i, face in enumerate(base.Shape.Faces, 1):
            if face.Surface.__class__.__name__ == "Plane" or face.distToShape(here)[0] > PICK_TOL + mesh_sag(face) + 0.01:
                continue
            u, v = face.Surface.parameter(touch)
            if unit(face.normalAt(u, v)).dot(normal) > 0.99:
                best = (i, face)
        if best is None:
            raise OpError(f"the drawing's curved face is no longer on {board_label(c.BodyId)}; draw it again",
                          about=[c.BodyId])
        name = f"Face{best[0]}"
        wanted = App.Placement(sk.Placement)
        at = c.newObject("PartDesign::Point", "Point")
        set_label(at, f"{label} touches here")
        at.Placement = App.Placement(touch, App.Rotation())
        at.Visibility = False
        sk.AttachmentSupport = [(base, name), (at, "")]
        sk.MapMode = "TangentPlane"
        sk.AttachmentOffset = App.Placement()
        self.doc.recompute()
        sk.AttachmentOffset = sk.Placement.inverse().multiply(wanted)
        self.doc.recompute()
        return base, name, best[1]

    @staticmethod
    def surface_heights(face, outline, normal, origin):
        """(lowest, highest, missed): how far along `normal` the curved `face` sits from the plane through `origin`,
        over the flat `outline` face; `missed` counts outline points with no surface under or over them."""
        points = [outline.CenterOfMass]
        for wire in outline.Wires:
            for edge in wire.Edges:
                points += edge.discretize(Number=17)
        reach = face.BoundBox.DiagonalLength + outline.BoundBox.DiagonalLength + 1
        heights, missed = [0.0], 0
        for p in points:
            p = p - normal * (p - origin).dot(normal)
            hits = Part.makeLine(p - normal * reach, p + normal * reach).section(face).Vertexes
            if not hits:
                missed += 1
                continue
            heights.append(min(((v.Point - p).dot(normal) for v in hits), key=abs))
        return min(heights), max(heights), missed

    def reach_surface(self, feat, base, name, face, outline, normal, origin, *, cut, through):
        """The second side that takes a pull or a cut onto the curved face (see the module docstring)."""
        low, high, missed = self.surface_heights(face, outline, normal, origin)
        if cut:
            if through or high <= TOL:
                return
            feat.SideType = "Two sides"
            feat.Type2 = "Length"
            feat.Length2 = high + SEAM
            return
        if missed:
            raise OpError("part of that drawing hangs past the curve of the face; draw it smaller")
        if low >= -TOL:
            return
        feat.SideType = "Two sides"
        feat.Type2 = "UpToFace"
        feat.UpToFace2 = (base, [name])
