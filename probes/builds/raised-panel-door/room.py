"""Each panel's room in its grooves, read only: how far it slides each way before it meets the frame.
MODEL=<file.FCStd> freecadcmd room.py"""
import os, FreeCAD
from FreeCAD import Vector as V
IN = 25.4
doc = FreeCAD.openDocument(os.environ["MODEL"])
top = {}
for o in doc.Objects:
    if o.Label.startswith("Board ") and hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.Solids:
        top.setdefault(o.Label, o)
def shape(o): return o.Shape
panels = [l for l, o in top.items() if o.TypeId == "App::Link"]
frame = [shape(o) for l, o in top.items() if l not in panels]
def meets(s, d):
    m = s.copy(); m.translate(d)
    return any(m.BoundBox.intersect(f.BoundBox) and m.common(f).Volume > 1e-3 for f in frame)
print("ROOM")
for l in sorted(panels):
    s = shape(top[l]); out = []
    for name, d in (("left", V(-1,0,0)), ("right", V(1,0,0)), ("bottom", V(0,-1,0)), ("top", V(0,1,0)), ("back", V(0,0,-1)), ("front", V(0,0,1))):
        lo, hi = 0.0, 1.0 * IN
        for _ in range(10):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if meets(s, d * mid) else (mid, hi)
        out.append("%s %.3f" % (name, lo / IN))
    print(l, " ".join(out))
print("END")
