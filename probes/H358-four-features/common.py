"""Shared helpers for the H358 probes: a Napkin-style board (Body + placed Sketch + Pad)."""
import time
import FreeCAD as App, Part, Sketcher
V = App.Vector

def new_doc(name="p"):
    return App.newDocument(name)

def rect_sketch(body, w, h, placement, label="Sketch", cx=0, cy=0):
    sk = body.newObject("Sketcher::SketchObject", label)
    sk.Placement = placement                       # placed, no support (MapMode Deactivated)
    p = [V(cx, cy, 0), V(cx + w, cy, 0), V(cx + w, cy + h, 0), V(cx, cy + h, 0)]
    for a, b in zip(p, p[1:] + p[:1]):
        sk.addGeometry(Part.LineSegment(a, b), False)
    return sk

def circle_sketch(body, r, placement, label="Sketch"):
    sk = body.newObject("Sketcher::SketchObject", label)
    sk.Placement = placement
    sk.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), r), False)
    return sk

def report(tag, feat, doc, t0=None):
    t = (time.time() - t0) * 1000 if t0 else -1
    s = feat.Shape
    bb = s.BoundBox
    print(f"{tag}: valid={feat.isValid()} solid={s.isValid() and s.ShapeType} vol={s.Volume:.1f} "
          f"faces={len(s.Faces)} verts={len(s.Vertexes)} bbox=({bb.XMin:.1f},{bb.YMin:.1f},{bb.ZMin:.1f})-"
          f"({bb.XMax:.1f},{bb.YMax:.1f},{bb.ZMax:.1f}) ms={t:.0f}")
    return s
