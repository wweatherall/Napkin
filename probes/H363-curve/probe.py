import FreeCAD as App, Part, Sketcher
doc = App.newDocument("p")
sk = doc.addObject("Sketcher::SketchObject", "Curve")
poles = [App.Vector(0,0,0), App.Vector(10,20,0), App.Vector(30,20,0), App.Vector(40,0,0), App.Vector(60,-10,0)]
n = len(poles); p = 3
knots = [i / (n - p) for i in range(n - p + 1)]
mults = [p + 1] + [1] * (len(knots) - 2) + [p + 1]
c = Part.BSplineCurve(); c.buildFromPolesMultsKnots(poles, mults, knots, False, p)
i = sk.addGeometry(c, False)
print("geo", i, sk.Geometry[0].TypeId)
try:
    sk.exposeInternalGeometry(i); print("exposed", sk.GeometryCount)
except Exception as e: print("expose failed", e)
try:
    sk.addConstraint(Sketcher.Constraint("Block", i)); print("block ok")
except Exception as e: print("block failed", e)
doc.recompute()
print(sk.Shape.isValid(), sk.Shape.Length, len(sk.Shape.Edges), sk.solve())
e = sk.Shape.Edges[0]
print(e.Curve.TypeId, [tuple(round(x,6) for x in e.Curve.value(t)) for t in (0, .5, 1)] if False else "")
print(c.getPoles()[1], c.value(c.FirstParameter), c.value(c.LastParameter))
