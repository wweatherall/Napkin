"""A board's mesh file draws only edges that are on the board (H647). A box with all twelve edges filleted has a
round corner at each of its eight corners, and each corner's patch has a degenerated edge (a point, no 3D curve):
FreeCAD's discretize() made up points for it up to 1.5 m off the board, which the window drew as stray dots on the
grid. Every edge segment in the file lies within the board's box, none is zero length, and the edge runs still
count one run per FreeCAD edge, in order, so picking an edge by its run stays right.

  freecadcmd worker/test_mesh_edges.py"""
import os
import math
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export import _mesh_bytes
from session import Session
from test_native_common import R, check, ground_rect, push, statuses


def read_pv3(data, at):
    kind, n = struct.unpack_from("<II", data, at)
    assert kind == 36, kind
    flat = struct.unpack_from(f"<{n * 3}f", data, at + 8)
    return [flat[i:i + 3] for i in range(0, len(flat), 3)], at + 8 + n * 12


def read_pi32(data, at):
    kind, n = struct.unpack_from("<II", data, at)
    assert kind == 30, kind
    return list(struct.unpack_from(f"<{n}i", data, at + 8)), at + 8 + n * 4


X, Y, Z = 300.0, 200.0, 100.0
corners = [(x, y, z) for x in (0, X) for y in (0, Y) for z in (0, Z)]
box_edges = [(a, b) for i, a in enumerate(corners) for b in corners[i + 1:]
             if sum(1 for p, q in zip(a, b) if p != q) == 1]
s = Session(None)
s.sync([ground_rect("r1", [0, 0, 0], [X, Y]), push("p1", "r1", Z, "b1"),
        {"id": "f1", "type": "fillet", "radius": 20,
         "targets": [{"body": "b1", "a": list(a), "b": list(b)} for a, b in box_edges]}])
check("twelve edges to fillet", len(box_edges) == 12, len(box_edges))
check("the fillet applied", dict(statuses(s)).get("f1") == "ok", statuses(s))
ws = s.model.world_shape(s.model.body("b1"))
degenerate = [e for e in ws.Edges if e.Degenerated]
check("a rounded corner has degenerated edges (the case this covers)", len(degenerate) >= 8, len(degenerate))

data = _mesh_bytes(ws)
_, at = read_pv3(data, 0)             # triangles
_, at = read_pv3(data, at)            # normals
edges, at = read_pv3(data, at)
_, at = read_pv3(data, at)            # corners
_, at = read_pi32(data, at)           # face runs
runs, at = read_pi32(data, at)
bb = ws.BoundBox
pad = 0.5
off = [p for p in edges
       if not (bb.XMin - pad <= p[0] <= bb.XMax + pad and bb.YMin - pad <= p[1] <= bb.YMax + pad
               and bb.ZMin - pad <= p[2] <= bb.ZMax + pad)]
check("every edge point lies on the board's box", not off, off[:4])
zero = [i for i in range(0, len(edges), 2)
        if sum((edges[i][k] - edges[i + 1][k]) ** 2 for k in range(3)) < 1e-12]
check("no edge segment is zero length (a dot)", not zero, len(zero))
check("one edge run per FreeCAD edge", len(runs) == len(ws.Edges), (len(runs), len(ws.Edges)))
check("the runs count every segment", sum(runs) * 2 == len(edges), (sum(runs), len(edges)))
check("a degenerated edge's run is empty", all(runs[i] == 0 for i, e in enumerate(ws.Edges) if e.Degenerated))
check("every other edge draws", all(runs[i] > 0 for i, e in enumerate(ws.Edges) if not e.Degenerated))

# H855: a big ball's mesh is coarser, everything straight one way stays at 0.1 mm to the byte.
import Part
from common import MESH_SAG, MESH_SAG_MAX, V, mesh_sag
from export import tessellated

flat = Part.makeBox(600, 300, 18).cut(Part.makeCylinder(10, 18, V(300, 150, 0)))
top = Part.makeCylinder(500, 25)
for name, shape in (("a board with a hole", flat), ("a 1 m round top", top), ("the rounded box", ws)):
    _, verts, tris = tessellated(shape.copy())
    verts0, tris0 = shape.copy().tessellate(0.1)
    check(f"{name}: the mesh is what 0.1 mm gives", tris == tris0 and verts == verts0, (len(tris), len(tris0)))
rail = Part.makeBox(3000, 1000, 1000)
rail = rail.makeFillet(20, rail.Edges)
check("a fillet's own width counts, not its length", all(mesh_sag(f) == MESH_SAG for f in rail.Faces), [mesh_sag(f) for f in rail.Faces])
for turn in (0, 33):
    ball = Part.makeSphere(500, V(700, 700, 40), V(math.sin(turn), 0, math.cos(turn)))
    check(f"a 1 m ball turned {turn}: under 12,000 triangles", len(tessellated(ball)[2]) < 12000, len(tessellated(ball)[2]))
check("a mirrored 1 m ball meshes as fine", abs(mesh_sag(ball.mirror(V(), V(1, 0, 0)).Faces[0]) - mesh_sag(ball.Faces[0])) < 1e-9)
half = Part.makeBox(1400, 1400, 40).fuse(Part.makeSphere(500, V(700, 700, 40)))
meshed, verts, tris = tessellated(half)
sides = {}
for t in tris:
    for i in range(3):
        key = tuple(sorted((t[i], t[(i + 1) % 3])))
        sides[key] = sides.get(key, 0) + 1
check("half a ball on a board: fine and coarse faces meet, no gaps", all(n == 2 for n in sides.values()), len(sides))
data = _mesh_bytes(half)
pos, at = read_pv3(data, 0)
for _ in range(3):
    _, at = read_pv3(data, at)            # normals, edges, corners
runs, at = read_pi32(data, at)
check("its file has a run per face, counting every triangle", len(runs) == len(half.Faces) and sum(runs) * 3 == len(pos), (runs, len(pos)))
far = max(abs((V(sum(verts[i].x for i in t), sum(verts[i].y for i in t), sum(verts[i].z for i in t)) / 3 - V(700, 700, 40)).Length - 500)
          for t in tris if all(verts[i].z > 41 for i in t))
check("no facet is further inside than the sag allows", far <= MESH_SAG_MAX + 0.01, far)
check("the board's own shape isn't left with the coarse mesh", abs(half.BoundBox.ZMax - 540) < 0.11, half.BoundBox.ZMax)

print(f"\nMESH EDGES TESTS: {R[0]} passed, {R[1]} failed", flush=True)   # flush: sys.exit in freecadcmd drops buffered output
