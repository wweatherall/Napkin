"""Do fine and coarse faces of one board meet without gaps (export.tessellated)? Prints open edges, which must be 0, and
the triangles against one pass at 0.1 mm. Run: python3 tools/freecad_probe.py probes/H855-round-things/mixed.py
Findings: a face meshed first keeps its mesh when the whole shape is meshed coarser. Meshed one face at a time, each at
its own sag, two halves of a ball left 376 open edges; the fine faces together and then the whole: none."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import Part
from FreeCAD import Vector as V
from export import _mesh_bytes, tessellated
import struct


def opened(tris):
    edges = {}
    for t in tris:
        for i in range(3):
            k = tuple(sorted((t[i], t[(i + 1) % 3])))
            edges[k] = edges.get(k, 0) + 1
    return sum(1 for n in edges.values() if n != 2)


soft = Part.makeBox(1400, 1400, 60)
soft = soft.makeFillet(15, soft.Edges)
ball = Part.makeSphere(500, V(700, 700, 60))
sunk = soft.cut(Part.makeSphere(700, V(700, 700, 740)))
shapes = {"half ball on a board": Part.makeBox(1400, 1400, 40).fuse(ball), "half ball on a rounded board": soft.fuse(ball),
          "rounded board hollowed by a ball": sunk, "ball with a rounded flat": None,
          "lens of two balls": Part.makeSphere(500).common(Part.makeSphere(500, V(300, 0, 0))),
          "ball drilled through": Part.makeSphere(500).cut(Part.makeCylinder(20, 1200, V(100, 0, -600))),
          "ring": Part.makeTorus(500, 200), "turned ball, cut": Part.makeSphere(500, V(), V(1, 2, 3)).cut(Part.makeBox(600, 600, 600))}
cut = Part.makeSphere(500).cut(Part.makeBox(1200, 1200, 400, V(-600, -600, 200)))
shapes["ball with a rounded flat"] = cut.makeFillet(30, [e for e in cut.Edges if not e.Degenerated and abs(e.BoundBox.ZMin - 200) < 1 and e.BoundBox.ZLength < 1])
bad = 0
for name, shape in shapes.items():
    meshed, _, tris = tessellated(shape)
    data, at = _mesh_bytes(shape), 0
    for _ in range(4):
        at += 8 + 12 * struct.unpack_from("<I", data, at + 4)[0]
    runs = struct.unpack_from(f"<{struct.unpack_from('<I', data, at + 4)[0]}i", data, at + 8)
    gaps = opened(tris)
    bad += gaps > 0 or sum(runs) != len(tris)
    print(f"{name:34} {len(tris):6d} triangles (one pass at 0.1: {len(shape.copy().tessellate(0.1)[1]):6d})  open {gaps}  runs {'ok' if sum(runs) == len(tris) else 'differ'}", flush=True)
print("BAD" if bad else "all closed", bad)
