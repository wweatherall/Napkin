"""T294: push/pull into a point. Which native feature gives a true apex and stays editable?"""
import time, math
from common import *
doc = new_doc("t294")
def board():
    b = doc.addObject("PartDesign::Body", "Body")
    sk = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 0), App.Rotation()), "base")
    pad = b.newObject("PartDesign::Pad", "Pad"); pad.Profile = sk; pad.Length = 20
    doc.recompute()
    return b, pad
# A. Pad with TaperAngle: apex when angle = atan(half/height)
b, pad = board()
top = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 20), App.Rotation()), "top")
p = b.newObject("PartDesign::Pad", "TaperPad"); p.Profile = top; p.Length = 40
p.TaperAngle = -math.degrees(math.atan(50 / 40)); doc.recompute()   # negative = narrows
t0 = time.time(); doc.recompute()
print("A taper exactly to apex (50/40):")
try: report("  TaperPad", p, doc, t0)
except Exception as e: print("  exact apex FAILS:", e, "state", p.State)
p.TaperAngle = -math.degrees(math.atan(50 / 41)); doc.recompute(); report("  TaperPad just short of apex (50/41)", p, doc)
p.TaperAngle = -30; doc.recompute(); report("  TaperPad -30deg (frustum)", p, doc)
# B. Loft profile -> vertex: PartDesign loft needs a vertex as last section via a datum point
b, pad = board()
top = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 20), App.Rotation()), "ptop")
pt = b.newObject("PartDesign::Point", "Apex"); pt.Placement = App.Placement(V(50, 50, 70), App.Rotation())
pt.MapMode = "Deactivated"; doc.recompute()
l = b.newObject("PartDesign::AdditiveLoft", "Loft"); l.Profile = top
try:
    l.Sections = [(pt, [""])]
except Exception as e: print("B Sections vertex via datum point error:", e)
doc.recompute(); t0 = time.time(); doc.recompute()
print("B loft profile -> datum point:"); report("  Loft", l, doc, t0)
if l.State and "Invalid" in str(l.State): print("  state", l.State)
# B2 loft to a vertex of a tiny-sketch? use a Point-only sketch
b, pad = board()
top = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 20), App.Rotation()), "ptop")
ps = b.newObject("Sketcher::SketchObject", "apexSketch"); ps.Placement = App.Placement(V(0, 0, 70), App.Rotation())
ps.addGeometry(Part.Point(V(50, 50, 0)), False); doc.recompute()
l = b.newObject("PartDesign::AdditiveLoft", "Loft2"); l.Profile = top; l.Sections = [ps]
doc.recompute(); print("B2 loft to point-only sketch:"); report("  Loft2", l, doc)
# B3 ruled
l.Ruled = True; doc.recompute(); report("  Loft2 Ruled", l, doc)
# C. Part::Loft/Pyramid fallback via sketch of small square
b, pad = board()
top = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 20), App.Rotation()), "ptop")
tiny = rect_sketch(b, 0.01, 0.01, App.Placement(V(0, 0, 70), App.Rotation()), "tiny", 49.995, 49.995)
l = b.newObject("PartDesign::AdditiveLoft", "Loft3"); l.Profile = top; l.Sections = [tiny]; l.Ruled = True
doc.recompute(); print("C loft to tiny square (not a true apex):"); report("  Loft3", l, doc)
# D. Revolution for a cone/spire: circle profile + triangle
doc2 = App.newDocument("t294rev"); b = doc2.addObject("PartDesign::Body", "Body")
sk = b.newObject("Sketcher::SketchObject", "tri"); sk.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(1, 0, 0), 90))
pts = [V(0, 0, 0), V(50, 0, 0), V(0, 70, 0)]
for a, c in zip(pts, pts[1:] + pts[:1]): sk.addGeometry(Part.LineSegment(a, c), False)
rev = b.newObject("PartDesign::Revolution", "Rev"); rev.Profile = sk; rev.ReferenceAxis = (sk, ["V_Axis"]); rev.Angle = 360
doc2.recompute(); print("D revolution of a triangle (cone):"); report("  Rev", rev, doc2)
# E. Pocket to a point (cut a pyramid notch): Pocket TaperAngle
doc3 = App.newDocument("t294pocket"); b = doc3.addObject("PartDesign::Body", "Body")
sk = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 0), App.Rotation()), "base")
pad = b.newObject("PartDesign::Pad", "Pad"); pad.Profile = sk; pad.Length = 20; doc3.recompute()
cs = rect_sketch(b, 40, 40, App.Placement(V(30, 30, 20), App.Rotation()), "cut")
pk = b.newObject("PartDesign::Pocket", "Pocket"); pk.Profile = cs; pk.Length = 20 ; pk.TaperAngle = -math.degrees(math.atan(20 / 20))
doc3.recompute(); print("E pocket with taper to a point (20 half over 20 deep):")
try: report("  Pocket", pk, doc3)
except Exception as e: print("  exact apex FAILS:", e)
pk.TaperAngle = -math.degrees(math.atan(20 / 21)); doc3.recompute(); report("  Pocket just short of apex", pk, doc3)
# F. Pull into a point as a cut: SubtractiveLoft from a profile on the top face down to a point inside the board
doc4 = App.newDocument("t294cut"); b = doc4.addObject("PartDesign::Body", "Body")
sk = rect_sketch(b, 100, 100, App.Placement(V(0, 0, 0), App.Rotation()), "base")
pad = b.newObject("PartDesign::Pad", "Pad"); pad.Profile = sk; pad.Length = 20; doc4.recompute()
cs = rect_sketch(b, 40, 40, App.Placement(V(30, 30, 20), App.Rotation()), "cut")
ps = b.newObject("Sketcher::SketchObject", "apex"); ps.Placement = App.Placement(V(0, 0, 8), App.Rotation())
ps.addGeometry(Part.Point(V(50, 50, 0)), False)
sl = b.newObject("PartDesign::SubtractiveLoft", "Dimple"); sl.Profile = cs; sl.Sections = [ps]
doc4.recompute(); print("F subtractive loft to a point (pyramid dimple 12 deep):"); report("  Dimple", sl, doc4)
# G. Editable afterwards: move the apex sketch, recompute
ps.Placement = App.Placement(V(0, 0, 4), App.Rotation()); doc4.recompute(); report("  apex moved to z=4", sl, doc4)
