"""Measures the finished toy: freecadcmd check.py (H849). Reads stacking-toy.FCStd beside it, changes nothing."""
import os, FreeCAD as App
here = os.path.dirname(os.path.abspath(__file__))
doc = App.openDocument(os.path.join(here, "stacking-toy.FCStd"), True)
parts = []
for o in doc.Objects:
    if o.TypeId != "PartDesign::Body" or o.Shape.isNull(): continue
    s = o.Shape.copy(); s.Placement = o.getGlobalPlacement()
    b = s.optimalBoundingBox(False)
    parts.append((o.Label, s))
    print("%-10s solids %d valid %s  size %.3f x %.3f x %.3f  from (%.3f, %.3f, %.3f)  volume %.1f  steps %s" % (
        o.Label, len(s.Solids), s.isValid(), b.XLength, b.YLength, b.ZLength, b.XMin, b.YMin, b.ZMin, s.Volume,
        ", ".join(f.TypeId.split("::")[1] for f in o.Group if "Sketch" not in f.TypeId and "Origin" not in f.TypeId)))
for i, (n, s) in enumerate(parts):
    for m, t in parts[i + 1:]:
        v = s.common(t).Volume
        if v > 1e-6: print("overlap %s / %s: %.2f mm3" % (n, m, v))
        elif s.distToShape(t)[0] < 1e-6: print("touching %s / %s" % (n, m))
