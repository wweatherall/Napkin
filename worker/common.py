"""Shared by every worker module: FreeCAD, units and tolerances, OpError, Frame, the wood cards.

Worker modules import the shared names they use explicitly (T50).
Entry points: material_card, Frame, vec, unit, add_props."""
import math
import os
import re

import sys

import FreeCAD as App
import Part
from shared_facts import shared_fact

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import materials as wood                      # the wood library (T15): cards for FreeCAD, materials.json for the viewport

_MATERIALS = {"installed": False, "outdirs": set()}


def material_card(key):
    """FreeCAD's material for a library key (installing the cards the first time), or None."""
    import Materials
    if key not in wood.SPECIES:
        return None
    mm = Materials.MaterialManager()
    if not _MATERIALS["installed"]:
        _MATERIALS["installed"] = True
        try:
            if wood.install(os.path.join(App.getUserAppDataDir(), "Material"),
                            os.path.join(HERE, "..", "materials", "textures")):
                mm.refresh()
        except OSError as e:
            print(f"WORKER could not install the wood cards: {e}", flush=True)
    try:
        return mm.getMaterial(wood.material_uuid(key))
    except Exception:
        mm.refresh()
        try:
            return mm.getMaterial(wood.material_uuid(key))
        except Exception:
            return None

V = App.Vector
TOL = shared_fact("geometry_tolerance_mm")
SNAP_GAP = shared_fact("region_snap_gap_mm")
NORMAL_TOL = 0.999  # cosine
PICK_TOL = 0.01  # mm: how far a window's picked point may sit from its face's exact plane (H350)

MESH_SAG = 0.1             # tunable [common.MESH_SAG]: mm the window's mesh may lie inside a curved face, at the finest (H855)
EDGE_SIDES = 20            # tunable [common.EDGE_SIDES]: the fewest sides a drawn circle has, however small; FreeCAD's mesh has 126 (H880)
MESH_SAG_MAX = 0.5         # tunable [common.MESH_SAG_MAX]: mm the same, at the coarsest: a ball over 0.75 m (H855; selection_view.gd COARSE_TOL)
MESH_SAG_SHARE = 1 / 3000  # tunable [common.MESH_SAG_SHARE]: the sag as a share of the face's width between the two (H855)
RULED = ("Plane", "Cylinder", "Cone", "SurfaceOfExtrusion")


def exact_box(shape):
    """A solid's exact box. `BoundBox` is loose round a curve (a B-spline's control points); `optimalBoundingBox` is right,
    except that on an egg FreeCAD now and then stops short, by up to 0.5 mm: there, ask how far a plane beyond each side is."""
    try:
        box = shape.optimalBoundingBox(False, False)
    except (RuntimeError, Part.OCCError):
        return shape.BoundBox
    if not any(type(f.Surface).__name__ == "BSplineSurface" and any(e.Degenerated for e in f.Edges) and not is_flat(f)
               for f in shape.Faces):
        return box
    reach, mid = box.DiagonalLength + 10, box.Center
    ends = []
    for side in (-1, 1):
        for n in (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)):
            u, w = V(n.y, n.z, n.x), V(n.z, n.x, n.y)
            at = mid + n * (side * reach)
            plane = Part.Face(Part.makePolygon([at + u * (a * reach) + w * (b * reach)
                                                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]))
            ends.append(at.dot(n) - side * shape.distToShape(plane)[0])
    return App.BoundBox(*ends)


def mesh_sag(face):
    """How far the window's mesh of this face may lie inside it, mm; so also how far off the face a pick on it can be.

    A face that is straight one way is one row of strips, cheap at any size, and stays at MESH_SAG. A ball, a turned or
    a lofted face needs triangles both ways, so its sag follows its width (twice its area over the length of its edges,
    which doesn't change as the board turns, and is a fillet's own width however long it runs)."""
    if face.Surface.__class__.__name__ in RULED or face.Length <= 0 or is_flat(face):
        return MESH_SAG
    return round(min(max(2 * face.Area / face.Length * MESH_SAG_SHARE, MESH_SAG), MESH_SAG_MAX), 2)


def edge_sag(edge):
    """How far a curved edge's drawn line may lie inside it, mm: MESH_SAG, less on a curve so small that MESH_SAG would
    draw it with under EDGE_SIDES sides (H880: a 1/64" hole was a triangle). Its faces need no such rule: FreeCAD turns
    their mesh by a small angle at any size."""
    try:
        curve = edge.Curve
    except TypeError:                   # as in `is_line`
        curve = None
    radius = curve.Radius if isinstance(curve, Part.Circle) else edge.Length / (2 * math.pi)
    return min(MESH_SAG, radius * (1 - math.cos(math.pi / EDGE_SIDES)))


# FreeCAD keeps 20 undo steps per document. Only its GUI applies the MaxUndoSize preference, and there is no
# Python call to change it, so in freecadcmd it stays 20 (checked on 1.1.3 and 1.1.4). Undoing further back
# rebuilds the document from the journal (Session.sync: "rebuilt"); the viewport shows the remembered state
# meanwhile, so you can keep undoing (T10).


class OpError(Exception):
    def __init__(self, message, about=(), *, blocked_targets=()):
        super().__init__(message)
        self.about = tuple(about)
        self.blocked_targets = tuple(blocked_targets)


def is_line(edge):
    """Whether an edge is straight. Where three fillets meet at a corner FreeCAD makes a curve Python can't name:
    reading its .Curve raises TypeError ("undefined curve type"); such an edge is curved."""
    try:
        curve = edge.Curve
    except TypeError:
        return False
    # FreeCAD's Scale rewrites a straight line as a B-spline between two points (H858); it is still straight.
    return isinstance(curve, Part.Line) or isinstance(curve, Part.BSplineCurve) and curve.Degree == 1 and curve.NbPoles == 2


def plane_of(face):
    """The Part.Plane a flat face lies in, or None for a curved face. FreeCAD's Scale (and a loft between straight
    sides) keeps a flat face as a B-spline patch: ask here whether a face is flat, never the type of its Surface."""
    surface = face.Surface
    if isinstance(surface, Part.Plane):
        return surface
    if isinstance(surface, Part.BSplineSurface) and surface.UDegree == surface.VDegree == 1:
        return face.findPlane()
    return None


def is_flat(face):
    return plane_of(face) is not None


def vec(a):
    return V(float(a[0]), float(a[1]), float(a[2]))


def unit(v):
    if v.Length < 1e-12:
        raise OpError("zero-length vector")
    return V(v).normalize()


def rotation_from(x, y, z):
    return App.Rotation(x, y, z, "ZXY")


def _mm(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def board_label(bid):
    """Readable per-document Board numbers (I42); the random suffix is internal identity, never a name."""
    match = re.fullmatch(r"b([0-9]+)(?:_[0-9a-f]{32})?", bid)
    return f"Board {match[1]}" if match else bid


def add_props(obj, **props):
    """All Napkin properties are added when an object is created (adding them later
    inside an undo transaction is not reliably undone)."""
    kinds = {str: "App::PropertyString", bool: "App::PropertyBool", int: "App::PropertyInteger",
             float: "App::PropertyFloat", App.Vector: "App::PropertyVector"}
    for name, value in props.items():
        if name == "Tip":
            obj.addProperty("App::PropertyLinkChild", "Tip", "Napkin", "the feature that is this board's current solid")
            obj.Tip = value
            continue
        obj.addProperty(kinds[type(value)], name, "Napkin", "")
        setattr(obj, name, value)
    return obj


class Frame:
    """World -> a board's own (container) frame, possibly through mirrors and component links.
    Kept as steps so it can map points, directions and whole shapes (mirrors flip handedness)."""

    def __init__(self):
        self.steps = []

    def mirror(self, base, normal):
        self.steps.append(("mirror", V(base), unit(V(normal))))

    def into(self, placement):
        self.steps.append(("into", placement.inverse()))

    @property
    def mirrored(self):
        return sum(s[0] == "mirror" for s in self.steps) % 2 == 1

    def pt(self, p):
        p = V(p)
        for s in self.steps:
            if s[0] == "mirror":
                p = p - s[2] * (2 * (p - s[1]).dot(s[2]))
            else:
                p = s[1].multVec(p)
        return p

    def dir(self, d):
        d = V(d)
        for s in self.steps:
            if s[0] == "mirror":
                d = d - s[2] * (2 * d.dot(s[2]))
            else:
                d = s[1].Rotation.multVec(d)
        return d

    def back(self):
        """The same steps undone: a board's own frame -> world."""
        out = Frame()
        out.steps = [s if s[0] == "mirror" else ("into", s[1].inverse()) for s in reversed(self.steps)]
        return out

    def shape(self, sh):
        sh = sh.copy()
        for s in self.steps:
            if s[0] == "mirror":
                sh = sh.mirror(s[1], s[2])
            else:
                sh.transformShape(s[1].toMatrix())
        return sh
