"""Measure a saved Napkin model, read only: freecadcmd check.py with MODEL=<file.FCStd>.
Prints each finished board's size and place in inches, its screw holes (every cylinder and cone face: axis, radius,
centre), its roundings, any surface that is no longer a true cylinder, and every pair of boards that overlaps."""
import FreeCAD, os, itertools
d = FreeCAD.openDocument(os.environ["MODEL"])
IN = 25.4
hidden = {c.Name for g in d.Objects if g.Label == "Component definitions" for c in g.Group}
inbody = {f.Name for b in d.Objects if b.TypeId == "PartDesign::Body" for f in b.Group}
last = {}
for o in d.Objects:   # what shows: the visible solids that aren't a step inside a body, named apart when labels repeat
    if "Group" in o.TypeId or o.Name in inbody or o.Name in hidden or not o.Visibility: continue
    sh = getattr(o, "Shape", None)
    if sh and sh.Solids: last["%s (%s)" % (o.Label, o.Name)] = o
for n, o in sorted(last.items()):
    s = o.Shape; b = s.optimalBoundingBox(False)
    print("%-38s %-12s vol %9.4f  x %8.4f..%8.4f  y %8.4f..%8.4f  z %8.4f..%8.4f  solids %d valid %s" % (
        n, o.TypeId.split(":")[-1], s.Volume/IN**3, b.XMin/IN, b.XMax/IN, b.YMin/IN, b.YMax/IN, b.ZMin/IN, b.ZMax/IN, len(s.Solids), s.isValid()))
    for f in s.Faces:
        t = type(f.Surface).__name__; g = f.Surface
        if t == "Cylinder":
            print("      cyl  r %.4f  axis (%.2f %.2f %.2f)  centre (%.4f %.4f %.4f)" % ((g.Radius/IN,)+tuple(g.Axis)+tuple(c/IN for c in g.Center)))
        elif t == "Cone":
            r = sorted(e.Curve.Radius/IN for e in f.Edges if type(e.Curve).__name__ == "Circle")
            print("      cone r %s  half-angle %.2f deg" % (" -> ".join("%.4f" % x for x in r), abs(g.SemiAngle)*57.29578))
        elif t != "Plane":
            bb = f.BoundBox
            print("      %s  x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % (t, bb.XMin/IN, bb.XMax/IN, bb.YMin/IN, bb.YMax/IN, bb.ZMin/IN, bb.ZMax/IN))
print("OVERLAPS (in3)")
for (a, x), (b, y) in itertools.combinations(sorted(last.items()), 2):
    if not x.Shape.BoundBox.intersect(y.Shape.BoundBox): continue
    c = x.Shape.common(y.Shape)
    if c.Volume > 1e-6 * IN**3:
        k = c.BoundBox
        print("  %s x %s  %.4f  x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (a, b, c.Volume/IN**3, k.XMin/IN, k.XMax/IN, k.YMin/IN, k.YMax/IN, k.ZMin/IN, k.ZMax/IN))
print("END", flush=True)
os._exit(0)
