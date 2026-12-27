import sys, os
import FreeCAD, Part
from FreeCAD import Vector as V
from BOPTools.SplitAPI import slice
doc = FreeCAD.openDocument(os.environ["PROBE"])
want = os.environ["IDS"].split(",")
edges = [e for o in doc.Objects if getattr(o, "SSLineId", "").split("_")[0] in want for e in o.Shape.Edges]
ay = float(os.environ["AY"])
bb = Part.Compound(edges).BoundBox
sheet = Part.makePlane(bb.XLength+200, bb.YLength+200, V(bb.XMin-100, bb.YMin-100, 0))
cuts = edges + [Part.makeLine(V(bb.XMin-50, ay, 0), V(bb.XMax+50, ay, 0))]
print("PROBE edges", len(edges))
def ends(e):
    a, b = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter)
    return (a, b) if e.Orientation == "Forward" else (b, a)
f = min((f for f in slice(sheet, cuts, "Split", 1e-4).Faces if f.isInside(V(*eval(os.environ["AT"])), 1e-4, True)), key=lambda f: f.Area)
print("PROBE face area %.2f edges %d valid %s outer wire closed %s" % (f.Area, len(f.Edges), f.isValid(), f.OuterWire.isClosed()))
print("PROBE vertex tolerances", ["%.1e" % v.Tolerance for v in f.Vertexes])
for name, es in (("as sliced", f.Edges),):
    ch = Part.sortEdges(es)
    for c in ch:
        w = Part.Wire(c)
        j = [(ends(c[i])[1] - ends(c[(i+1) % len(c)])[0]).Length for i in range(len(c))]
        print("PROBE chain of %d: Wire.isClosed %s, edges in wire %d; joint gaps %s" % (len(c), w.isClosed(), len(w.Edges), ["%.1e" % g for g in j]))
        print("PROBE   types", [type(e.Curve).__name__[:4] for e in c], "starts at", tuple(round(x, 3) for x in ends(c[0])[0]))
try:
    g = Part.makeFace([f.OuterWire], "Part::FaceMakerBullseye"); print("PROBE face from the piece's own outer wire: faces %d area %.2f valid %s" % (len(g.Faces), g.Area, g.isValid()))
except Exception as x: print("PROBE own wire failed", x)
sys.stdout.flush(); os._exit(0)
