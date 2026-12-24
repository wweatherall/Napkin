"""Probe: can a periodic cubic B-spline (closed curve, no corner) live in a Sketcher sketch, pad to one valid solid,
and keep its poles after save + reopen? Run: python3 tools/freecad_probe.py probes/H807-periodic-curve/probe.py"""
import os, tempfile
import FreeCAD as App, Part, Sketcher
doc = App.newDocument("p")
V = App.Vector
poles = [V(0,0,0), V(60,0,0), V(80,50,0), V(30,80,0), V(-20,40,0)]
n = len(poles)
c = Part.BSplineCurve()
# periodic: n poles, n+1 knots uniform, all mult 1
c.buildFromPolesMultsKnots(poles, [1]*(n+1), [i/ n for i in range(n+1)], True, 3)
print("periodic", c.isPeriodic(), "closed", c.isClosed(), "poles", len(c.getPoles()), flush=True)
body = doc.addObject("PartDesign::Body", "Body")
sk = body.newObject("Sketcher::SketchObject", "Sk")
sk.addGeometry(c, False)
sk.exposeInternalGeometry(0)
print("geo count", sk.GeometryCount, flush=True)
# Block on the spline plus its exposed pole geometry fails to solve (-3); blocking only the exposed pole circles and
# weight lines works (probes/H807 finding)
for g in range(1, sk.GeometryCount): sk.addConstraint(Sketcher.Constraint("Block", g))
doc.recompute()
print("solve", sk.solve(), "state", sk.State, flush=True)
print("sketch valid", sk.isValid(), "shape wires", len(sk.Shape.Wires), "closed", sk.Shape.Wires[0].isClosed() if sk.Shape.Wires else None, flush=True)
pad = body.newObject("PartDesign::Pad", "Pad")
pad.Profile = sk; pad.Length = 20
doc.recompute()
print("pad state", pad.State, flush=True)
print("pad valid", pad.isValid(), "solid", pad.Shape.isValid(), pad.Shape.ShapeType, len(pad.Shape.Solids), "vol", pad.Shape.Volume, flush=True)
path = os.path.join(tempfile.mkdtemp(), "p.FCStd")
doc.saveAs(path)
App.closeDocument("p")
d2 = App.openDocument(path)
g = d2.getObject("Sk").Geometry[0]
print("reopened", type(g).__name__, "periodic", g.isPeriodic(), "poles", len(g.getPoles()), [tuple(round(x,3) for x in p) for p in g.getPoles()][:2], flush=True)
d2.recompute()
print("reopen pad valid", d2.getObject("Pad").Shape.isValid(), d2.getObject("Pad").Shape.Volume, flush=True)
os._exit(0)
