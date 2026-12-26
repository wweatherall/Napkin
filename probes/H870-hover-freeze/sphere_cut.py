"""H870: why does the big sphere's Subtract say "doesn't overlap"? (bundle 2026-12-25 211616)
freecadcmd probes/H870-hover-freeze/sphere_cut.py, from the worktree root."""
import json, os, sys, tempfile, time
root = os.getcwd()
sys.path.insert(0, root + "/worker")
from session import Session

ops = [o for o in json.load(open(root + "/scratch/b616/ops.json"))["ops"] if not o["id"].startswith("sbX")]
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
for i in range(1, len(ops) + 1):
    t = time.time(); s.sync(ops[:i])
    print("H870", ops[i - 1]["type"], s.status()[-1].get("status"), "%.0f ms" % (1000 * (time.time() - t)))
m = s.model
boards = m.bodies()
ball = m.world_shape(boards["b4_21bf9dbcfcaf53201ad038d964aa26ef"])
one = m.world_shape(boards["b1_088fa308f60a2c9c7fd24fe8c64de0d9"])
for name, x in (("ball", ball), ("board1", one)):
    print("H870", name, x.ShapeType, "valid", x.isValid(), "solids", len(x.Solids), "vol", x.Volume,
          "faces", [f.Surface.__class__.__name__ for f in x.Faces][:12], "box", x.BoundBox)
for label, call in (("common", lambda: ball.common(one)), ("common swapped", lambda: one.common(ball)),
                    ("cut", lambda: one.cut(ball)), ("distance", lambda: ball.distToShape(one)[0])):
    t = time.time()
    r = call()
    out = r if isinstance(r, float) else (r.Volume, len(r.Solids), r.isValid())
    print("H870", label, out, "%.0f ms" % (1000 * (time.time() - t)))
import Part, FreeCAD as App
V = App.Vector
c = ball.BoundBox.Center; r = ball.BoundBox.XLength / 2
face = ball.Faces[0]; print("H870 sphere axis", face.Surface.Axis, "centre", face.Surface.Center, "r", face.Surface.Radius)
r = face.Surface.Radius; c = face.Surface.Center
for label, axis in (("axis z", V(0, 0, 1)), ("axis x", V(1, 0, 0)), ("axis y", V(0, 1, 0)), ("axis slant", V(1, 1, 1))):
    other = Part.makeSphere(r, c, axis)
    t = time.time(); got = other.common(one).Volume; got2 = one.cut(other).Volume
    print("H870 makeSphere", label, "common", got, "cut leaves", got2, "%.0f ms" % (1000 * (time.time() - t)))
t = time.time(); got = ball.common(one, 0.001).Volume; print("H870 fuzzy common", got, "%.0f ms" % (1000 * (time.time() - t)))
for tol in (0.01, 0.1):
    print("H870 fuzzy", tol, ball.common(one, tol).Volume, one.cut(ball, tol).Volume)
import tempfile as tf
for f in one.Faces:
    pass
inside = sum(1 for v in one.Vertexes if ball.isInside(v.Point, 0.001, True))
print("H870 board1 corners inside ball", inside, "of", len(one.Vertexes))
s.close()

from serve import run_sync
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
for i in range(1, len(ops) + 1):
    t = time.time()
    res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops[:i]}, "outdir": tempfile.mkdtemp(), "drawing": False, "name": "h870"})
    print("H870 full sync", ops[i - 1]["type"], "%.0f ms" % (1000 * (time.time() - t)), "export", res.get("export_ms"))
s.close()
