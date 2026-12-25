"""H868: which lofts between straight-sided drawings come out the same when their drawings are stretched as when the solid is.
For each: how far (mm) the loft of the stretched drawings lies off the stretched loft, at worst, and the volume's ratio to it."""
import math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "worker"))
import test_load  # noqa
import FreeCAD as App, Part, Sketcher
from FreeCAD import Vector as V


def ngon(n, r, z, turn=0.0, cx=0.0, cy=0.0):
    return [V(cx + r * math.cos(turn + 2 * math.pi * i / n), cy + r * math.sin(turn + 2 * math.pi * i / n), z) for i in range(n)]


def rect(x, y, w, d, z):
    return [V(x, y, z), V(x + w, y, z), V(x + w, y + d, z), V(x, y + d, z)]


def turned(pts, a):
    c = sum(pts, V()) * (1 / len(pts)); r = App.Rotation(V(0, 0, 1), a)
    return [r.multVec(p - c) + c for p in pts]


def loft(sections, ruled):
    doc = App.newDocument("t", temp=True, hidden=True)
    body = doc.addObject("PartDesign::Body", "B"); sks = []
    for pts in sections:
        sk = body.newObject("Sketcher::SketchObject", "S"); sk.Placement.Base = V(0, 0, pts[0].z)
        q = [V(p.x, p.y, 0) for p in pts]
        if len(q) == 1:
            sk.Placement.Base = pts[0]; sk.addGeometry(Part.Point(V()), False)
        else:
            for a, b in zip(q, q[1:] + q[:1]):
                sk.addGeometry(Part.LineSegment(a, b), False)
        sks.append(sk)
    f = body.newObject("PartDesign::AdditiveLoft", "L"); f.Profile = sks[0]; f.Sections = sks[1:]; f.Ruled = ruled; f.Refine = True
    doc.recompute()
    s = f.Shape.copy(); App.closeDocument(doc.Name)
    return s


A = rect(-20, -20, 40, 40, 0)
CASES = {
    "rect, rect": [A, rect(-10, -10, 20, 20, 60)], "rect, rect off centre": [A, rect(15, 5, 30, 10, 60)],
    "rect, long rect": [A, rect(-40, -3, 80, 6, 60)], "far apart": [A, rect(200, 50, 30, 30, 60)],
    "rect, turned 30": [A, turned(rect(-10, -10, 20, 20, 60), 30)], "rect, turned 44": [A, turned(rect(-10, -10, 20, 20, 60), 44)],
    "hexagon, hexagon": [ngon(6, 30, 0), ngon(6, 12, 60)], "hexagon, turned 25": [ngon(6, 30, 0), ngon(6, 12, 60, math.radians(25))],
    "rect, hexagon": [A, ngon(6, 12, 60)], "triangle, rect": [ngon(3, 30, 0), rect(-10, -10, 20, 20, 60)],
    "rect, point": [A, [V(5, 3, 70)]], "hexagon, point": [ngon(6, 30, 0), [V(0, 0, 70)]],
    "three rects": [A, rect(-5, -10, 20, 20, 30), rect(-15, -15, 30, 30, 80)],
    "four rects": [A, rect(-5, -10, 20, 20, 30), rect(-15, -15, 30, 30, 80), rect(-5, -5, 10, 10, 90)],
    "rect, rect, point": [A, rect(-15, -15, 30, 30, 30), [V(0, 0, 50)]],
}
for name, secs in CASES.items():
    for ruled in (False, True):
        out = []
        for k in ((1, 1, 2), (3, 1, 1), (1, 2.5, 1), (4, 1, .5)):
            m = App.Matrix(); m.A11, m.A22, m.A33 = k
            try:
                want = loft(secs, ruled).transformGeometry(m)
                got = loft([[V(p.x * k[0], p.y * k[1], p.z * k[2]) for p in s] for s in secs], ruled)
                skin = Part.Compound(want.Faces)
                off = max(skin.distToShape(Part.Vertex(p))[0] for f in got.Faces for p in f.tessellate(1.0)[0])
                out.append(f"{k} {off:.4f} x{got.Volume / want.Volume:.5f}")
            except Exception as e:
                out.append(f"{k} {type(e).__name__} {e}")
        print("ruled " if ruled else "smooth", name, "|", " | ".join(out), flush=True)
