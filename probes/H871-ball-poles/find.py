"""H871: the half-turned board of William's bundle 2026-12-25 211616 and a ball made by Napkin's own action, set DIP mm into
it at many places: where does FreeCAD's boolean answer wrongly? Checked against the same ball on a horizontal axis.
SEED, R, DIP, SECS (time budget), SNAP=1 (over the board's corners, edge middles and face middles, not at random),
NEAR=<mm> (the pole that near one of its curved faces, where it goes wrong)."""
import json, os, random, sys, tempfile, time
root = os.getcwd()
sys.path.insert(0, root + "/worker")
import FreeCAD as App, Part
from session import Session
V = App.Vector
E = lambda k, d: float(os.environ.get(k, d))
ops = json.load(open(root + "/probes/H870-hover-freeze/ops.json"))
ops = ops["ops"] if isinstance(ops, dict) else ops
R, DIP, SEED, SNAP = E("R", 6391.4), E("DIP", 330), int(E("SEED", 1)), E("SNAP", 0)
rnd = random.Random(SEED)
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
s.sync(ops[:5 if SEED % 2 else 2])
one = s.model.world_shape(s.model.bodies()["b1_088fa308f60a2c9c7fd24fe8c64de0d9"])
s.sync([dict(id="sp", type="revolve", kind="sphere", center=[0, 0, 0], diameter=2 * R, body="ball")])
ball0 = s.model.world_shape(s.model.bodies()["ball"]).copy()
b, side0 = one.BoundBox, Part.makeSphere(R, V(), V(1, 0, 0))
spots = []
if SNAP:
    spots = [v.Point for v in one.Vertexes] + [e.valueAt((e.FirstParameter + e.LastParameter) / 2) for e in one.Edges]
    spots += [f.CenterOfMass for f in one.Faces] + [e.Curve.Center for e in one.Edges if hasattr(e.Curve, "Center")]
    rnd.shuffle(spots)
t0, n, bad, i = time.time(), 0, 0, 0
while time.time() - t0 < E("SECS", 45) and (not SNAP or i < len(spots)):
    if "NEAR" in os.environ:
        f = rnd.choice([f for f in one.Faces if type(f.Surface).__name__ == "Cone"]); u0, u1, v0, v1 = f.ParameterRange
        u, v = rnd.uniform(u0, u1), rnd.uniform(v0, v1)
        c = f.valueAt(u, v) + f.normalAt(u, v) * rnd.uniform(-1, 1) * E("NEAR", 1) + V(0, 0, R)
        c = V(*(round(x, 2) for x in c))
    elif SNAP:
        p = spots[i]; i += 1
        c = V(p.x, p.y, p.z - DIP + R)
    else:
        c = V(rnd.uniform(b.XMin, b.XMax), rnd.uniform(b.YMin, b.YMax), rnd.uniform(-700, 0) + R)
    ball, side = ball0.copy(), side0.copy()
    ball.translate(c); side.translate(c)
    got, want = ball.common(one).Volume, side.common(one).Volume
    cut = one.Volume - one.cut(ball).Volume
    n += 1
    if max(abs(got - want), abs(cut - want)) > max(want, 1) * 1e-3:
        bad += 1
        print("PROBE bad pole (%r, %r, %r) in board %s: common %.0f cut %.0f, on its side %.0f leaving %d" % (
            c.x, c.y, c.z - R, one.isInside(c - V(0, 0, R), .01, False), got, cut, want, len(one.cut(side).Solids)), flush=True)
print("PROBE seed %d snap %d r %g: %d tried, %d wrong" % (SEED, SNAP, R, n, bad))
s.close()
