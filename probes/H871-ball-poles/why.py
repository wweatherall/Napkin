"""H871: at one place where the ball's boolean answers 0, which face goes wrong, and what changes the answer?"""
import json, os, sys, tempfile, time
root = os.getcwd()
sys.path.insert(0, root + "/worker")
import FreeCAD as App, Part
from session import Session
V = App.Vector
ops = json.load(open(root + "/probes/H870-hover-freeze/ops.json"))
ops = ops["ops"] if isinstance(ops, dict) else ops
R = 6391.4
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
s.sync(ops[:2])
one = s.model.world_shape(s.model.bodies()["b1_088fa308f60a2c9c7fd24fe8c64de0d9"]).copy()
pole = V(534.0604492781274, -523.0519073901098, -632.0284507607766); c = pole + V(0, 0, R)
P = lambda *a: print("PROBE", *a, flush=True)
def say(name, ball, board=one):
    t = time.time()
    try:
        P("%-28s common %.0f  cut %.0f  fuse+ %.0f  (%.0f ms)" % (name, ball.common(board).Volume, board.Volume - board.cut(ball).Volume,
          board.fuse(ball).Volume - ball.Volume, 1000 * (time.time() - t)))
    except Exception as e: P(name, "raised", e)
def turned(axis, deg, ball=None):
    b = (ball or Part.makeSphere(R, c)).copy(); b.rotate(c, axis, deg); return b
Z = Part.makeSphere(R, c)
say("axis z", Z)
for d in (30, 90, 180): say("seam turned %d" % d, turned(V(0, 0, 1), d))
for d in (0.01, 0.1, 1, 3, 5, 10, 45, 90, 180): say("axis tilted %g" % d, turned(V(0, 1, 0), d))
for i, f in enumerate(one.Faces):
    sec = Z.Faces[0].section(f); ref = turned(V(0, 1, 0), 90).Faces[0].section(f)
    P("face", i, type(f.Surface).__name__, "section length %.1f in %d edges; on its side %.1f in %d; pole to face %.1f" % (
        sec.Length, len(sec.Edges), ref.Length, len(ref.Edges), f.distToShape(Part.Vertex(pole))[0]))
    Q = f.Surface
    if hasattr(Q, "Apex"): P("   apex", Q.Apex, "axis", Q.Axis, "half angle", Q.SemiAngle, "u,v", f.ParameterRange)
s.close()
