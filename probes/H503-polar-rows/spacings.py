"""Which properties say where a PartDesign::PolarPattern's copies go (Mode, Angle, Offset, Spacings), and what a gap of
-1 means in each mode. Run: freecadcmd -u <tmp cfg> -s <tmp cfg> probes/H503-polar-rows/spacings.py"""
import math
import FreeCAD as App
import Part

V = App.Vector
d = App.newDocument("p")
b = d.addObject("PartDesign::Body", "B")
sk = b.newObject("Sketcher::SketchObject", "S")
pts = [V(200, 0, 0), V(240, 0, 0), V(240, 20, 0), V(200, 20, 0)]
for i in range(4):
    sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]), False)
pad = b.newObject("PartDesign::Pad", "P")
pad.Profile = sk
pad.Length = 12
ax = b.newObject("PartDesign::Line", "A")
pp = b.newObject("PartDesign::PolarPattern", "PP")
pp.Originals = [pad]
pp.TransformMode = "Whole shape"
pp.Axis = (ax, [""])
b.AllowCompound = True
b.Tip = pp
for p in pp.PropertiesList:
    if pp.getGroupOfProperty(p) not in ("Base", "Part Design"):
        print("PROP", p, pp.getTypeIdOfProperty(p), getattr(pp, p), pp.getEnumerationsOfProperty(p) if p == "Mode" else "")


def show(what, **props):
    for k, v in props.items():
        setattr(pp, k, v)
    d.recompute()
    base = math.degrees(math.atan2(10, 220))
    got = sorted(round((math.degrees(math.atan2(s.CenterOfMass.y, s.CenterOfMass.x)) - base) % 360, 2) for s in pp.Shape.Solids)
    print(what, "->", got, pp.State, "Angle", float(pp.Angle), "Offset", getattr(pp, "Offset", None),
          "Spacings", list(getattr(pp, "Spacings", ())), flush=True)


show("Extent 4 over 90", Angle=90, Occurrences=4)
show("  Spacings [-1,60], 3", Occurrences=3, Spacings=[-1.0, 60.0])
show("  Spacings [30,60], 3", Spacings=[30.0, 60.0])
show("Extent 5 of 360", Angle=360, Occurrences=5, Spacings=[-1.0] * 4)
show("  4, [72,144,72]", Occurrences=4, Spacings=[72.0, 144.0, 72.0])
show("Spacing 72, 4, [-1,144,-1]", Mode="Spacing", Offset=72, Occurrences=4, Spacings=[-1.0, 144.0, -1.0])
show("Spacing 72, 5 full", Occurrences=5, Spacings=[-1.0] * 4)
show("Spacing 72, 1", Occurrences=1, Spacings=[])
show("Spacing -30, 3, [-1,-60]", Offset=-30, Occurrences=3, Spacings=[-1.0, -60.0])
show("Spacing 30 reversed, 3, [-1,60]", Offset=30, Reversed=True, Spacings=[-1.0, 60.0])
show("Extent -90, 4", Mode="Extent", Reversed=False, Angle=-90, Occurrences=4, Spacings=[-1.0] * 3)
