"""Can a sketch attached to a curved face at a point follow it, and can a Pad/Pocket off it reach the surface?"""
import math
import FreeCAD as App
import Part
import Sketcher
V = App.Vector
print(App.Version()[:3], flush=True)
doc = App.newDocument("p")
body = doc.addObject("PartDesign::Body", "Body")
base = body.newObject("Sketcher::SketchObject", "Base")
base.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 100), False)
rad = base.addConstraint(Sketcher.Constraint("Radius", 0, 100))
pad = body.newObject("PartDesign::Pad", "Pad")
pad.Profile = base
pad.Length = 300
doc.recompute()
side = next(i for i, f in enumerate(pad.Shape.Faces, 1) if f.Surface.__class__.__name__ == "Cylinder")
a = math.radians(30)
P = V(100 * math.cos(a), 100 * math.sin(a), 150)
pt = body.newObject("PartDesign::Point", "At")
pt.Placement.Base = P
doc.recompute()
sk = body.newObject("Sketcher::SketchObject", "Hole")
sk.AttachmentSupport = [(pad, "Face%d" % side), (pt, "")]
sk.MapMode = "TangentPlane"
sk.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 20), False)
doc.recompute()
def show(tag):
    n = sk.Placement.Rotation.multVec(V(0, 0, 1))
    print(tag, "base", tuple(round(c, 4) for c in sk.Placement.Base), "n", tuple(round(c, 4) for c in n),
          "xdir", tuple(round(c, 4) for c in sk.Placement.Rotation.multVec(V(1, 0, 0))), sk.State, sk.AttachmentSupport, flush=True)
show("first")
for kind in ("Pad", "Pocket"):
    body.Tip = pad
    for second in ("UpToFirst", "UpToLast", "UpToFace"):
        f = body.newObject("PartDesign::" + kind, kind + second)
        try:
            f.Profile = sk
            f.Length = 10
            print("types", f.getEnumerationsOfProperty("Type2") if hasattr(f, "Type2") else None,
                  f.getEnumerationsOfProperty("SideType") if hasattr(f, "SideType") else None, flush=True)
            f.SideType = "Two sides"
            f.Type2 = second
            if second == "UpToFace":
                f.UpToFace2 = (pad, ["Face%d" % side])
            doc.recompute()
            vol = f.Shape.Volume - pad.Shape.Volume
            print(kind, second, "valid", f.isValid(), "dV", round(vol, 3), "solids", len(f.Shape.Solids), flush=True)
        except Exception as e:
            print(kind, second, "ERR", e, flush=True)
        body.removeObject(f)
        doc.removeObject(f.Name)
        doc.recompute()
base.setDatum(rad, 160)
doc.recompute()
show("radius160")
base.setDatum(rad, 60)
doc.recompute()
show("radius60")
