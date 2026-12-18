"""The edits a person makes in FreeCAD to the probe cabinet's files, each as FreeCAD's GUI would leave the file:
a feature's own property set, a sketch's datum set, a sketch attached to a picked face (FlatFace, 'FaceN') with a
feature on it, a dress-up on picked edges, a Link's placement, a label, a feature deleted.

Each edit is (name, what a person did, [(file relative to the project, function(doc))]). A function edits the open
document; the probe saves it."""
import FreeCAD as App
import Part
import Sketcher

V = App.Vector


def body(doc):
    return [o for o in doc.Objects if o.TypeId == "PartDesign::Body"][0]


def face_named(obj, normal, near=None):
    """The face a person would click: the biggest face with this outward normal (or the one nearest `near`)."""
    n = V(*normal)
    best = None
    for i, f in enumerate(obj.Shape.Faces, 1):
        try:
            if f.normalAt(*f.Surface.parameter(f.CenterOfMass)).getAngle(n) > 1e-6:
                continue
        except Exception:
            continue
        key = -f.Area if near is None else f.CenterOfMass.distanceToPoint(V(*near))
        if best is None or key < best[0]:
            best = (key, f"Face{i}", f)
    return best[1], best[2]


def edge_named(obj, a, b):
    for i, e in enumerate(obj.Shape.Edges, 1):
        ends = {tuple(round(c, 4) for c in v.Point) for v in e.Vertexes}
        if ends == {tuple(round(c, 4) for c in a), tuple(round(c, 4) for c in b)}:
            return f"Edge{i}"
    raise LookupError(f"no edge {a}-{b}")


def sketch_on(doc, feat, face):
    b = body(doc)
    sk = b.newObject("Sketcher::SketchObject", "Sketch")
    sk.AttachmentSupport = [(feat, face)]
    sk.MapMode = "FlatFace"
    doc.recompute()
    return sk


def rect_in(sk, corner, x, y, w, h):
    """A constrained rectangle drawn on the sketch at a point in the part's coordinates."""
    inv = sk.getGlobalPlacement().inverse()
    p = [corner, corner + x * w, corner + x * w + y * h, corner + y * h]
    q = [inv.multVec(v) for v in p]
    q = [V(v.x, v.y, 0) for v in q]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(q[i], q[(i + 1) % 4]))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))


def circle_in(sk, centre, r):
    c = sk.getGlobalPlacement().inverse().multVec(centre)
    sk.addGeometry(Part.Circle(V(c.x, c.y, 0), V(0, 0, 1), r))
    sk.addConstraint(Sketcher.Constraint("Diameter", 0, 2 * r))


# ---------------- the edits ----------------
def pad_length(doc):                       # the left side made taller: its Pad's Length typed in
    doc.getObject("Pad").Length = 760


def bottom_depth(doc):                     # the bottom's sketch: its Width datum (the board's depth) typed in
    sk = doc.getObject("Sketch002")
    sk.setDatum("Width", App.Units.Quantity("380 mm"))


def door_pocket(doc):                      # a finger pull: a rectangle on the door's front face, pocketed 6 mm
    pad = doc.getObject("Pad006")
    name, f = face_named(pad, (0, -1, 0))
    sk = sketch_on(doc, pad, name)
    bb = f.BoundBox
    rect_in(sk, V(bb.XMin + 100, bb.YMin, bb.ZMin + 600), V(1, 0, 0), V(0, 0, 1), 100, 30)
    pocket = body(doc).newObject("PartDesign::Pocket", "Pocket")
    pocket.Profile = sk
    pocket.Length = 6


def shelf_pin_hole(doc):                   # a 5 mm shelf-pin hole, 12 deep, in the left side's inner face
    pad = doc.getObject("Pad")
    name, f = face_named(pad, (1, 0, 0))
    sk = sketch_on(doc, pad, name)
    bb = f.BoundBox
    circle_in(sk, V(bb.XMax, bb.YMin + 50, bb.ZMin + 300), 2.5)
    hole = body(doc).newObject("PartDesign::Hole", "Hole")
    hole.Profile = (sk, [""])
    hole.Diameter = 5
    hole.DepthType = "Dimension"
    hole.Depth = 12
    hole.Threaded = False
    hole.DrillPoint = "Flat"


def top_fillet(doc):                       # the top's front upper edge rounded, 3 mm
    tip = body(doc).Tip
    bb = tip.Shape.BoundBox
    edge = edge_named(tip, (bb.XMin, bb.YMin, bb.ZMax), (bb.XMax, bb.YMin, bb.ZMax))
    fil = body(doc).newObject("PartDesign::Fillet", "Fillet")
    fil.Base = (tip, [edge])
    fil.Radius = 3


def move_right(doc):                       # the right side slid 100 mm outward in the Assembly
    link = [o for o in doc.Objects if getattr(o, "NapkinBoard", "") == "right"][0]
    link.Placement.Base = link.Placement.Base + V(100, 0, 0)


def wider_board(name):
    def edit(doc):                         # the board's sketch Length datum 100 mm longer
        sk = doc.getObject(name)
        sk.setDatum("Length", App.Units.Quantity(f"{sk.getDatum('Length').Value + 100} mm"))
    return edit


def rename_shelf(doc):
    body(doc).Label = "Shelf 1"


def delete_notch(doc):                     # the notch deleted from the top's tree (its sketch with it)
    b = body(doc)
    for name in ("Pocket", "Sketch006"):
        obj = doc.getObject(name)
        b.removeObject(obj)
        doc.removeObject(name)
    b.Tip = doc.getObject("Pad003")


def shelf_length(doc):                     # the shelf's own Length typed in (in Napkin it's tied to the side)
    doc.getObject("Pad005").Length = 500


def bottom_thickness(doc):                 # a feature Napkin has no action for: Thickness (hollows the bottom)
    tip = body(doc).Tip
    name, _ = face_named(tip, (0, 0, 1))
    th = body(doc).newObject("PartDesign::Thickness", "Thickness")
    th.Base = (tip, [name])
    th.Value = 6


EDITS = [
    ("pad_length", "the left side's Pad Length 720 -> 760", [("parts/left.FCStd", pad_length)]),
    ("sketch_datum", "the bottom's sketch Width datum 400 -> 380", [("parts/bottom.FCStd", bottom_depth)]),
    ("pocket", "a 100 x 30 pocket, 6 deep, on the door's front face (a component: both doors)",
     [("parts/Door.FCStd", door_pocket)]),
    ("hole", "a 5 mm hole, 12 deep, in the left side's inner face", [("parts/left.FCStd", shelf_pin_hole)]),
    ("fillet", "a 3 mm fillet on the top's front upper edge", [("parts/top.FCStd", top_fillet)]),
    ("move", "the right side moved 100 mm outward in the Assembly", [("Cabinet.FCStd", move_right)]),
    ("wider", "the carcass 100 mm wider: right side moved, top and bottom sketch Length +100",
     [("Cabinet.FCStd", move_right), ("parts/bottom.FCStd", wider_board("Sketch002")),
      ("parts/top.FCStd", wider_board("Sketch003"))]),
    ("rename", "the shelf's Body renamed 'Shelf 1'", [("parts/shelf.FCStd", rename_shelf)]),
    ("delete", "the notch's Pocket (and its sketch) deleted from the top", [("parts/top.FCStd", delete_notch)]),
    ("tied_length", "the shelf's Length (tied to the right side in Napkin) typed as 500",
     [("parts/shelf.FCStd", shelf_length)]),
    ("thickness", "a Thickness (shell) on the bottom: a feature Napkin has no action for",
     [("parts/bottom.FCStd", bottom_thickness)]),
]
