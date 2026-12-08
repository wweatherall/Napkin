"""T296: a drawing plane that is on no face: tilted about an axis/edge, or through three points. Stored as a placed sketch."""
import math
from common import *
d = App.newDocument("t296"); b = d.addObject("PartDesign::Body", "Body")
base = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 0), App.Rotation()), "base")
pad = b.newObject("PartDesign::Pad", "Pad"); pad.Profile = base; pad.Length = 40; d.recompute()
def frame_from_points(p0, p1, p2):
    x = (p1 - p0); x.normalize()
    n = x.cross(p2 - p0); n.normalize()
    y = n.cross(x)
    return App.Placement(p0, App.Rotation(x, y, n, "ZXY"))
# A. About an edge: the board's top-front edge (y=0,z=40) tilted up 30 degrees: x axis along the edge
edge_pt, edge_dir, ang = V(0, 0, 40), V(1, 0, 0), 30
rot = App.Rotation(edge_dir, ang)            # rotate the ground-parallel plane about the edge
pla = App.Placement(edge_pt, rot)
print("A tilt about edge, 30deg: placement", pla)
sk = rect_sketch(b, 100, 30, pla, "slant"); d.recompute()
n = sk.Placement.Rotation.multVec(V(0, 0, 1)); print("   normal", [round(c, 4) for c in n], "MapMode", sk.MapMode, "Support", sk.AttachmentSupport)
# pocket from the slanted sketch, 5 mm deep: cut a sloped groove
pk = b.newObject("PartDesign::Pocket", "SlantCut"); pk.Profile = sk; pk.Length = 5; d.recompute()
report("   pocket from slanted sketch", pk, d)
# B. Through three points (clicked on the model): a right-angle-free plane
p0, p1, p2 = V(0, 0, 40), V(100, 0, 40), V(100, 100, 25)
pla3 = frame_from_points(p0, p1, p2)
sk3 = rect_sketch(b, 60, 40, pla3, "3pt", 10, 10); d.recompute()
n3 = pla3.Rotation.multVec(V(0, 0, 1)); print("B three points: normal", [round(c, 4) for c in n3],
      "planar check", abs((p2 - p0).dot(n3)) < 1e-9)
# is the sketch's placement all that stores it? save + reopen
d.saveAs("/tmp/h358_t296.FCStd"); App.closeDocument(d.Name)
d2 = App.openDocument("/tmp/h358_t296.FCStd")
for o in d2.Objects:
    if o.TypeId == "Sketcher::SketchObject":
        print("   reopened", o.Label, "MapMode", o.MapMode, "Placement", o.Placement.Base, [round(c, 3) for c in o.Placement.Rotation.Axis], round(math.degrees(o.Placement.Rotation.Angle), 2))
# C. Face-less datum plane alternative: PartDesign::Plane placed (kept as an editable feature)
dp = d2.getObjectsByLabel("Body")[0].newObject("PartDesign::Plane", "Slant plane"); dp.MapMode = "Deactivated"
dp.Placement = pla; d2.recompute(); print("C PartDesign::Plane placed, MapMode", dp.MapMode, "valid", dp.isValid())
# D. Pad a slanted drawing (the plane's own normal) - extrusion perpendicular to the slant
bd = d2.getObjectsByLabel("Body")[0]
sk4 = rect_sketch(bd, 40, 20, App.Placement(V(10, 10, 40), App.Rotation(V(1, 0, 0), -20)), "slantPad"); d2.recompute()
pd = bd.newObject("PartDesign::Pad", "SlantPad"); pd.Profile = sk4; pd.Length = 15; d2.recompute()
report("D pad off a slanted drawing, 15 mm", pd, d2)
