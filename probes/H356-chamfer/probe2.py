"""Does Part's makeChamfer(d1, d2, [edge]) use the same reference face as PartDesign::Chamfer at flip False? (H356)"""
import FreeCAD as App, Part
s = Part.makeBox(100, 60, 20)
base = {tuple(round(x, 2) for x in v.Point) for v in s.Vertexes}
for i, e in enumerate(s.Edges):
    r = s.makeChamfer(5, 10, [e])
    new = sorted({tuple(round(x, 2) for x in v.Point) for v in r.Vertexes} - base)
    print("EDGE", i + 1, [tuple(round(x, 1) for x in v.Point) for v in e.Vertexes], new[:2])
