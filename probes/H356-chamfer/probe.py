"""Which face does PartDesign::Chamfer measure Size from, and what do FlipDirection and Angle do? (H356)"""
import FreeCAD as App, Part

doc = App.newDocument("p")
body = doc.addObject("PartDesign::Body", "Body")
box = body.newObject("PartDesign::AdditiveBox", "Box")
box.Length, box.Width, box.Height = 100, 60, 20
doc.recompute()
shape = box.Shape
print("types", box.getEnumerationsOfProperty("Size") if False else "")
def find(a, b):
    for i, e in enumerate(shape.Edges):
        p, q = e.Vertexes[0].Point, e.Vertexes[-1].Point
        if {tuple(round(x, 3) for x in p), tuple(round(x, 3) for x in q)} == {a, b}:
            return f"Edge{i+1}"
top_front = find((0, 0, 20), (100, 0, 20))     # between the top (+z) and front (-y) faces
vert = find((0, 0, 0), (0, 0, 20))              # between front (-y) and left (-x) faces
print("edges", top_front, vert)

def run(edge, ctype, size, size2=None, angle=None, flip=False):
    c = body.newObject("PartDesign::Chamfer", "Ch")
    c.Base = (box, [edge])
    c.ChamferType = ctype
    c.Size = size
    if size2 is not None: c.Size2 = size2
    if angle is not None: c.Angle = angle
    c.FlipDirection = flip
    doc.recompute()
    s = c.Shape
    pts = sorted({tuple(round(x, 2) for x in v.Point) for v in s.Vertexes} - {tuple(round(x, 2) for x in v.Point) for v in shape.Vertexes})
    print(edge, ctype, size, size2, angle, "flip", flip, "valid", c.isValid(), "vol", round(s.Volume, 2), "new vertices", pts)
    body.removeObject(c); doc.removeObject(c.Name)
    body.Tip = box
    doc.recompute()

print("ChamferType values:", end=" ")
c = body.newObject("PartDesign::Chamfer", "Tmp"); print(c.getEnumerationsOfProperty("ChamferType")); body.removeObject(c); doc.removeObject(c.Name); body.Tip = box; doc.recompute()
for e in (top_front, vert):
    run(e, "Equal distance", 5)
    run(e, "Two distances", 5, 10, flip=False)
    run(e, "Two distances", 5, 10, flip=True)
    run(e, "Distance and Angle", 10, angle=30, flip=False)
    run(e, "Distance and Angle", 10, angle=30, flip=True)
