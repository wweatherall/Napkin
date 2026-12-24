"""A loose sketch (in a group) attached to a Body face; Pocket/Pad two sides on a concave face; renumbering; reopen."""
import math, tempfile, os
import FreeCAD as App
import Part
V = App.Vector
doc = App.newDocument("p")
body = doc.addObject("PartDesign::Body", "Body")
base = body.newObject("Sketcher::SketchObject", "Base")
base.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 100), False)
base.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 60), False)
pad = body.newObject("PartDesign::Pad", "Pad")
pad.Profile = base
pad.Length = 300
doc.recompute()
def face_at(feat, r):
    return next(i for i, f in enumerate(feat.Shape.Faces, 1) if f.Surface.__class__.__name__ == "Cylinder" and abs(f.Surface.Radius - r) < 1e-6)
group = doc.addObject("App::DocumentObjectGroup", "Rectangles")
def make(name, r, outward_sign, owner):
    fname = "Face%d" % face_at(pad, r)
    P = V(r, 0, 150)
    pt = body.newObject("PartDesign::Point", name + "Point")
    pt.Placement.Base = P
    sk = (owner or doc).newObject("Sketcher::SketchObject", name) if owner is body else doc.addObject("Sketcher::SketchObject", name)
    if owner is not body:
        group.addObject(sk)
    sk.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 20), False)
    sk.AttachmentSupport = [(pad, fname), (pt, "")]
    sk.MapMode = "TangentPlane"
    doc.recompute()
    print(name, sk.Placement.Base, sk.Placement.Rotation.multVec(V(0, 0, 1)), sk.State, flush=True)
    return sk, fname
loose, _ = make("Loose", 100, 1, None)
body.Placement.Base = V(0, 0, 50)
doc.recompute()
print("moved body", loose.Placement.Base, flush=True)
body.Placement.Base = V()
doc.recompute()
# concave: the bore, normal points to the axis
inner, fname = make("Inner", 60, -1, body)
for kind, d2 in (("Pocket", True), ("Pocket", "L"), ("Pocket", "R")):
    body.Tip = pad
    f = body.newObject("PartDesign::" + kind, kind + str(d2))
    f.Profile = inner
    f.Length = 10
    if d2 == "L":
        f.SideType = "Two sides"
        f.Type2 = "Length"
        f.Length2 = 5
    elif d2 == "R":
        f.SideType = "Two sides"
        f.Type = "Length"
        f.Type2 = "UpToFace"
        f.UpToFace2 = (pad, [fname])
        f.Reversed = True
        f.Length = 10
    else:
        f.SideType = "Two sides"
        f.Type2 = "UpToFace"
        f.UpToFace2 = (pad, [fname])
    doc.recompute()
    print(kind, d2, f.isValid(), round(f.Shape.Volume - pad.Shape.Volume, 3), flush=True)
    body.removeObject(f); doc.removeObject(f.Name); doc.recompute()
# expected numbers for r20 over r60: gap between tangent plane and bore
print("circle area", math.pi * 400, "sag", 60 - math.sqrt(3600 - 400), flush=True)
path = os.path.join(tempfile.mkdtemp(), "a.FCStd")
doc.saveAs(path); App.closeDocument(doc.Name)
doc = App.openDocument(path)
s = doc.getObject("Loose")
s.touch(); doc.recompute()
print("reopen", s.Placement.Base, s.State, s.AttachmentSupport, flush=True)
