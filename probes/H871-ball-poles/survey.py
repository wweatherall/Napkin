"""H871: how often is a boolean of a ball and a half-turned board wrong, by where the ball's poles are, and does leaning
the poles away mend it? Every answer is judged by worker/boolean_check.took, and that by the ball's volume with other poles.
SEED, R, SECS (time budget), NEAR (mm the pole is from a curved face; NEAR=any: anywhere in the board)."""
import json, os, random, statistics, sys, tempfile, time
root = os.getcwd()
sys.path.insert(0, root + "/worker")
import FreeCAD as App, Part
from session import Session
from boolean_check import TILTS, took
V = App.Vector
ops = json.load(open(root + "/probes/H870-hover-freeze/ops.json"))
ops = ops["ops"] if isinstance(ops, dict) else ops
R, SEED, NEAR = float(os.environ.get("R", 6391.4)), int(os.environ.get("SEED", 1)), os.environ.get("NEAR", "1")
rnd = random.Random(SEED)
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
s.sync(ops[:2])
one = s.model.world_shape(s.model.bodies()["b1_088fa308f60a2c9c7fd24fe8c64de0d9"]).copy()
one.Placement = App.Placement()  if one.Placement.isIdentity() else one.Placement
b, cones = one.BoundBox, [f for f in one.Faces if type(f.Surface).__name__ == "Cone"]
n = wrong = alarms = missed = unmended = 0
first, checks, valid = {}, [], [0]
t0 = time.time()
while time.time() - t0 < float(os.environ.get("SECS", 40)):
    if NEAR == "any":
        pole = V(rnd.uniform(b.XMin, b.XMax), rnd.uniform(b.YMin, b.YMax), rnd.uniform(b.ZMin, b.ZMax))
    else:
        f = rnd.choice(cones); u0, u1, v0, v1 = f.ParameterRange
        u, v = rnd.uniform(u0, u1), rnd.uniform(v0, v1)
        pole = f.valueAt(u, v) + f.normalAt(u, v) * rnd.uniform(-1, 1) * float(NEAR)
    c = pole + V(0, 0, R)
    def answer(tilt):
        ball = Part.makeSphere(R, c); ball.rotate(c, V(0, 1, 0), tilt)
        out = [("cut", [one, ball], one.cut(ball)), ("fuse", [ball, one], ball.fuse(one)), ("common", [ball, one], ball.common(one))]
        t = time.time(); good = [m.isValid() and took(k, i, m) for k, i, m in out]; valid[0] += not all(m.isValid() for _, _, m in out); checks.append((time.time() - t) / 3)
        return good, out[2][2].Volume, one.Volume - out[0][2].Volume, ball.Volume + one.Volume - out[1][2].Volume, len(out[0][2].Solids)
    before = valid[0]
    good, common, cut, joined, pieces = answer(0)
    invalid = valid[0] > before
    n += 1
    ref = sorted(answer(t)[2] for t in (90, 45, 135))[1]
    sizes = [abs(common - ref) < .02 * ref + 1e3, abs(cut - ref) < .02 * ref + 1e3, abs(joined - ref) < .02 * ref + 1e3 + 1e-6 * R ** 3]
    if not all(good):
        wrong += 1
        alarms += all(sizes)
        print("PROBE", "check only" if all(sizes) else "wrong", "(invalid)" if invalid else "", dict(zip(("cut", "fuse", "common"), good)), tuple(pole),
              "common %.0f cut %.0f fuse %.0f; others %.0f, leaving %d" % (common, cut, joined, ref, answer(90)[4]), flush=True)
        mended = next((t for t in TILTS if all(answer(t)[0])), None)
        first[mended] = first.get(mended, 0) + 1
        if mended is None: print("PROBE unmended", tuple(pole), [answer(t)[0] for t in TILTS], flush=True)
    elif not all(sizes):
        missed += 1; print("PROBE missed", tuple(pole), "common %.0f cut %.0f others %.0f" % (common, cut, ref), flush=True)
print("PROBE r %g pole near %s seed %d: %d tried, %d wrong (%d by the check alone), %d missed; mended by tilt %s; check %.1f ms" % (
    R, NEAR, SEED, n, wrong, alarms, missed, first, 1000 * statistics.median(checks)))
s.close()
