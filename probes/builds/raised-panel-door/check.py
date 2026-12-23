"""Measure every board and joint of a saved Napkin model: freecadcmd check.py with MODEL=<file.FCStd>. Read only.
Prints each finished board's size and place in inches, then every pair that overlaps (a joint not cut)."""
import FreeCAD, os, sys, itertools
d = FreeCAD.openDocument(os.environ["MODEL"])
IN = 25.4
last = {}
KINDS = ("PartDesign::Body", "Part::Mirroring", "App::Link")   # a linked copy is a Link to a body among the hidden definitions
hidden = {c.Name for g in d.Objects if g.Label == "Component definitions" for c in g.Group}
for o in d.Objects:   # a trimmed board is a newer body with the same label; the newest one is what shows
    if o.TypeId in KINDS and o.Name not in hidden and not o.Label.startswith("TrimCutter") and getattr(o, "Shape", None) and o.Shape.Solids:
        last[o.Label] = o
print("ORDER", [(o.Name, o.Label) for o in d.Objects if o.TypeId in ("PartDesign::Body", "Part::Mirroring")] if os.environ.get("ALL") else "")
def shape(o):
    return o.Shape
for n, o in sorted(last.items()):
    s = shape(o); b = s.BoundBox
    print("%-10s %-14s vol %9.4f in3  x %7.3f..%7.3f  y %7.3f..%7.3f  z %6.3f..%6.3f  solids %d valid %s" % (
        n, o.Name, s.Volume / IN**3, b.XMin/IN, b.XMax/IN, b.YMin/IN, b.YMax/IN, b.ZMin/IN, b.ZMax/IN, len(s.Solids), s.isValid()))
print("OVERLAPS (in3)")
for (a, x), (b, y) in itertools.combinations(sorted(last.items()), 2):
    if not shape(x).BoundBox.intersect(shape(y).BoundBox): continue
    c = shape(x).common(shape(y))
    if c.Volume > 1e-3 * IN**3:
        k = c.BoundBox
        print("  %s x %s  %.4f  x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (a, b, c.Volume/IN**3, k.XMin/IN, k.XMax/IN, k.YMin/IN, k.YMax/IN, k.ZMin/IN, k.ZMax/IN))
print("END", flush=True)
os._exit(0)
