"""H414: what PartDesign::Hole does with custom cut values (countersink, counterbore), Flat blind, ThroughAll.
Run: python3 tools/freecad_probe.py probes/H414-hole-cuts/cuts.py"""
import math
import FreeCAD as App
import Part
import Sketcher

def board(doc, t=20.0):
    b = doc.addObject("PartDesign::Body", "B")
    sk = b.newObject("Sketcher::SketchObject", "S")
    pts = [App.Vector(0, 0, 0), App.Vector(100, 0, 0), App.Vector(100, 60, 0), App.Vector(0, 60, 0)]
    for a, c in zip(pts, pts[1:] + pts[:1]):
        sk.addGeometry(Part.LineSegment(a, c), False)
    pad = b.newObject("PartDesign::Pad", "P"); pad.Profile = sk; pad.Length = t
    doc.recompute(); return b, pad

def hole(cut, depth_type="ThroughAll", depth=10.0, d=4.4, cd=8.1, cdepth=3.0, angle=82.0):
    doc = App.newDocument("H")
    b, pad = board(doc)
    sk = b.newObject("Sketcher::SketchObject", "HS")
    sk.addGeometry(Part.Point(App.Vector(0, 0, 0)), False)
    sk.Placement = App.Placement(App.Vector(50, 30, 20), App.Rotation())
    h = b.newObject("PartDesign::Hole", "Hole")
    h.Profile = sk
    h.ThreadType = "None"
    h.ModelThread = False
    h.Diameter = d
    h.DepthType = depth_type
    if depth_type == "Dimension":
        h.Depth = depth
        h.DrillPoint = "Flat"
    h.HoleCutType = cut
    h.HoleCutCustomValues = True
    if cut != "None":
        h.HoleCutDiameter = cd
        h.HoleCutDepth = cdepth
        h.HoleCutCountersinkAngle = angle
    doc.recompute()
    removed = 100 * 60 * 20 - h.Shape.Volume
    bb = None
    print(f"{cut:12} {depth_type:10} valid={h.isValid()} removed={removed:.3f} cutD={h.HoleCutDiameter.Value} cutDepth={h.HoleCutDepth.Value} angle={h.HoleCutCountersinkAngle.Value} state={h.State}")
    return doc, h, removed

r = d = 4.4 / 2
_, _, v = hole("None"); print("  expected", math.pi * r * r * 20)
_, _, v = hole("None", "Dimension", 10); print("  expected", math.pi * r * r * 10)
_, h, v = hole("Countersink")
R = 8.1 / 2; dep = (R - r) / math.tan(math.radians(41))
print("  expected countersink depth", dep, "volume", math.pi * r * r * (20 - dep) + math.pi * dep / 3 * (R * R + R * r + r * r))
_, h, v = hole("Countersink", angle=90.0)
_, h, v = hole("Counterbore", cd=9.0, cdepth=5.0)
R = 4.5; print("  expected", math.pi * R * R * 5 + math.pi * r * r * 15)
# tilt: the hole drills along -sketch normal
doc = App.newDocument("T"); b, pad = board(doc)
pad.Length = 30; doc.recompute()
_, _, v = hole("Countersink", "Dimension", 10.0)
print("  ", h.Shape.BoundBox)
