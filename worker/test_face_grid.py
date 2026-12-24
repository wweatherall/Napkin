"""H627 (T400): the frame a screw grid on a curved face is measured in (worker/face_grid.py).
A 300 x 200 x 40 board whose top front edge is rounded at 30 mm has a quarter-cylinder face: its frame starts at the
profile end lower in (x, y, z) order, the profile lies on the true face to 1e-6 mm, the cumulative lengths end at the
arc length (pi/2 x 30), t runs along the board's 300 mm, and each point (s, t) is on the face. A flat face has no
frame, a whole cylinder's side has none and says why (it has no edge to count from).
H629 (T404): blind holes into the rounded edge at four angles, into it under a later chamfer, into the chamfer's own
face and into a cylinder's side remove what the same drill takes from the board and stop the depth below the pick on
the surface normal; a hole that leaves the finished board unchanged is refused, leaving nothing.

  freecadcmd worker/test_face_grid.py        (TESTDIR=<folder> for its files)"""
import math
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session
from face_grid import face_grid
import Part
import FreeCAD as App

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-face-grid-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)

ops = [dict(id="r1", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), corner=[0, 0], size=[300, 200]),
       dict(id="p1", type="new_board", target=dict(rect="r1"), distance=40, body="b1"),
       dict(id="f1", type="fillet", targets=[dict(body="b1", a=[0, 0, 40], b=[300, 0, 40])], radius=30),
       dict(id="c1", type="circle", plane=dict(normal=[0, 0, 1], origin=[1000, 0, 0]), center=[0, 0], radius=50),
       dict(id="p2", type="new_board", target=dict(rect="c1"), distance=60, body="b2")]
s = Session(os.path.join(tmp, "grid.FCStd"), fresh=True)
s.sync(ops)
st = {e["id"]: e["status"] for e in s.status()}
check("the fixture builds", all(v == "ok" for v in st.values()), st)

side = math.sqrt(0.5)
got = face_grid(s.model, dict(body="b1", normal=[0, -side, side], point=[150, 30 - 30 * side, 10 + 30 * side]))
fr = got["frame"]
check("a rounded edge's face has a ruled frame", fr is not None and fr["kind"] == "ruled", got)
if fr:
    arc = math.pi / 2 * 30
    check("length_s is the arc, length_t the board", abs(fr["length_s"] - arc) < 1e-6 and abs(fr["length_t"] - 300) < 1e-6, (fr["length_s"], fr["length_t"]))
    check("t runs along +x from the x = 0 profile", fr["t_dir"] == [1.0, 0.0, 0.0] or max(abs(a - b) for a, b in zip(fr["t_dir"], [1, 0, 0])) < 1e-9, fr["t_dir"])
    prof, cum = fr["profile"], fr["cum"]
    check("the profile starts at x = 0 and the lower end in (x, y, z) order", abs(prof[0][0]) < 1e-9 and tuple(prof[0]) < tuple(prof[-1]), (prof[0], prof[-1]))
    check("cumulative lengths rise to the arc length", abs(cum[-1] - arc) < 1e-9 and all(b > a for a, b in zip(cum, cum[1:])) and cum[0] == 0.0)
    face = [f for f in s.model.world_shape(s.model.body("b1")).Faces if f.Surface.__class__.__name__ == "Cylinder"][0]
    worst = max(face.distToShape(Part.Vertex(App.Vector(*p)))[0] for p in prof)
    check("the profile's points lie on the true face", worst < 1e-6, worst)
    mid = [(a + b) / 2 for a, b in zip(prof[len(prof) // 2], prof[len(prof) // 2 + 1])]
    inside = App.Vector(*mid) + App.Vector(*fr["t_dir"]) * 123.4
    check("a point moved along t stays on the face", face.distToShape(Part.Vertex(inside))[0] < 0.01, face.distToShape(Part.Vertex(inside))[0])
    chords = [math.dist(a, b) for a, b in zip(prof, prof[1:])]
    check("the polyline is dense enough that its chords hug the arc (sag under 0.01 mm)", max(chords) ** 2 / (8 * 30) < 0.0105, max(chords))

top = face_grid(s.model, dict(body="b1", normal=[0, 0, 1], point=[150, 150, 40]))
check("a flat face has no frame", top["frame"] is None and "flat" in top["reason"], top)
whole = face_grid(s.model, dict(body="b2", normal=[1, 0, 0], point=[1050, 0, 30]))
wf = whole["frame"]
check("a whole cylinder's side has a closed, round frame", wf is not None and wf["closed"] and wf["round"], whole)
if wf:
    r = 50
    check("it goes all the way round", abs(wf["length_s"] - 2 * math.pi * r) < 1e-6 and abs(wf["cum"][-1] - wf["length_s"]) < 1e-9, wf["length_s"])
    prof = wf["profile"]
    check("it starts at +X from the axis and ends where it started", math.dist(prof[0], (1050, 0, prof[0][2])) < 1e-9 and math.dist(prof[0], prof[-1]) < 1e-9, (prof[0], prof[-1]))
    q = len(prof) // 4
    up = 1 if wf["t_dir"][2] > 0 else -1
    check("its quarters are on the Y and X axes, right-handed about t", math.dist(prof[q], (1000, up * r, prof[q][2])) < 1e-9
          and math.dist(prof[2 * q], (950, 0, prof[2 * q][2])) < 1e-9, (prof[q], prof[2 * q]))

# H805: a cylinder lying along X counts from +Y, and one with a hole already in its side keeps its frame.
lying = [dict(id="c3", type="circle", plane=dict(normal=[1, 0, 0], origin=[2000, 0, 0]), center=[0, 0], radius=12.5),
         dict(id="p3", type="new_board", target=dict(rect="c3"), distance=90, body="b3")]
bore = dict(id="h7", type="hole", face=dict(body="b2", normal=[0, 1, 0], point=[1000, 50, 30]), center=[1000, 50, 30],
            diameter=6, depth_type="blind", depth=5)
s.sync(ops + lying + [bore])
side_of = face_grid(s.model, dict(body="b3", normal=[0, 0, 1], point=[2045, 0, 12.5]))["frame"]
check("a cylinder along X starts at +Y", side_of is not None and abs(side_of["profile"][0][1] - 12.5) < 1e-9 and abs(side_of["profile"][0][2]) < 1e-9, side_of and side_of["profile"][0])
drilled = face_grid(s.model, dict(body="b2", normal=[1, 0, 0], point=[1050, 0, 30]))["frame"]
check("a drilled cylinder's side keeps its frame", drilled is not None and drilled["closed"], drilled)
s.sync(ops)

# H629 (T404): blind holes the grid now places on curved faces. Each is held to the same drill taken from the board
# as it stood (a 6 mm cylinder from the pick along minus the surface normal), and its flat bottom must lie the depth
# below the pick, square to the surface there.
import hole as hole_module
V = App.Vector
CHAMFER = dict(id="ch1", type="chamfer", targets=[dict(body="b1", a=[0, 200, 40], b=[300, 200, 40])], size=10)


def drill(s, bid, p, n, depth, extra=(), oid="h1"):
    """Sync the fixture plus `extra` and one blind hole at p into n's face -> (status, lost volume, want, bottom off)."""
    s.sync(ops + list(extra))
    before = s.model.world_shape(s.model.body(bid))
    P, N = V(*p), V(*n)
    want = before.common(Part.makeCylinder(3, depth + 1, P + N, N * -1)).Volume
    s.sync(ops + list(extra) + [dict(id=oid, type="hole", face=dict(body=bid, normal=list(n), point=list(p)),
                                     center=list(p), diameter=6, depth_type="blind", depth=depth)])
    st = {e["id"]: e for e in s.status()}[oid]
    after = s.model.world_shape(s.model.body(bid))
    bottoms = [f for f in after.Faces if f.Surface.__class__.__name__ == "Plane" and abs(abs(f.normalAt(0, 0).dot(N)) - 1) < 1e-6
               and abs(f.Area - math.pi * 9) < 1e-3]
    off = min((abs((f.CenterOfMass - P).dot(N) + depth) + ((f.CenterOfMass - P) - N * (f.CenterOfMass - P).dot(N)).Length
               for f in bottoms), default=None)
    return st, before.Volume - after.Volume, want, off


def blind_ok(what, got):
    st, lost, want, off = got
    check(f"{what}: ok", st["status"] == "ok", st)
    # Two round faces meet along curves OCC approximates, so two exact-looking booleans differ (0.15% on the 50 mm
    # cylinder at 200 degrees); a hole drilled before the fillet removes nothing, and a tilted one fails the bottom check.
    check(f"{what}: removes what the drill takes from the board, within 0.3%", want > 1 and abs(lost - want) < 3e-3 * want,
          (round(lost, 4), round(want, 4)))
    check(f"{what}: its bottom lies the depth below the pick, on the surface normal", off is not None and off < 1e-4, off)


for deg in (10, 40, 45, 80):       # round the 30 mm fillet from the front face (0) to the top (90)
    a = math.radians(deg)
    n = (0.0, -math.cos(a), math.sin(a))
    p = (150.0, 30 + 30 * n[1], 10 + 30 * n[2])
    blind_ok(f"a blind 10 mm hole {deg} degrees round the rounded edge", drill(s, "b1", p, n, 10))
n = (0.0, -side, side)
blind_ok("a blind hole on the rounded edge with a chamfer after it",
         drill(s, "b1", (150.0, 30 - 30 * side, 10 + 30 * side), n, 10, [CHAMFER]))
n = (0.0, side, side)
blind_ok("a blind hole on the chamfer's own face", drill(s, "b1", (150.0, 195.0, 35.0), n, 8, [CHAMFER]))
for deg in (30, 200):
    a = math.radians(deg)
    n = (math.cos(a), math.sin(a), 0.0)
    blind_ok(f"a blind 15 mm hole in a cylinder's side at {deg} degrees",
             drill(s, "b2", (1000 + 50 * n[0], 50 * n[1], 30.0), n, 15))

# The refusal (G10): a Hole that cuts nothing (here suppressed as it is seated) leaves the finished board's volume
# unchanged, and that must be refused, leaving nothing behind. (Before T415 this test put the hole back under the
# fillet, where the fillet's face isn't there yet; holes now always go last, so that can't happen.)
Model = type(s.model)
real = Model.set_tip
def set_suppressed(self, container, feat):
    if feat.TypeId == "PartDesign::Hole":
        feat.Suppressed = True
    return real(self, container, feat)
Model.set_tip = set_suppressed
try:
    n = (0.0, -side, side)
    st, lost, _, _ = drill(s, "b1", (150.0, 30 - 30 * side, 10 + 30 * side), n, 10, oid="h2")
finally:
    Model.set_tip = real
holes = [o for o in s.doc.Objects if o.TypeId == "PartDesign::Hole"]
check("a hole that leaves the finished board's volume unchanged is refused saying why",
      st["status"] == "failed" and "remove nothing" in st.get("message", ""), st)
check("the refused hole leaves nothing behind", abs(lost) < 1e-6 and not holes, (lost, [o.Name for o in holes]))

# H632 (T405): a blind hole on a fillet's or chamfer's own face follows the dress-up when its size changes: same angle
# round the curve (same share across a chamfer), same depth from the surface, square to it; undo puts it back.
def hole_state(s):
    h = [o for o in s.doc.Objects if o.TypeId == "PartDesign::Hole"][0]
    sk = h.Profile[0]
    return sk.Placement.Base, sk.Placement.Rotation.multVec(V(0, 0, 1)), h


def follows(what, s, base_ops, hole_op, edit, field, sizes, expect, depth):
    """Sync base_ops + the hole drilled at the board's own size, then an op `edit` of the dress-up at each size of
    `field`: the hole's sketch sits where expect(size) says, and removes what the same drill takes from the board."""
    for size in sizes:
        new_ops = base_ops + [hole_op, dict(edit, **{field: size})]
        s.sync(new_ops)
        st = {e["id"]: e for e in s.status()}
        check(f"{what} at {size}: every op ok", all(e["status"] == "ok" for e in st.values()), st)
        P, N, h = hole_state(s)
        want = V(*expect(size))
        check(f"{what} at {size}: the sketch is where the surface now is", (P - want).Length < 1e-3, (tuple(P), tuple(want)))
        full = s.model.world_shape(s.model.body("b1"))
        s.sync(base_ops + [dict(edit, **{field: size})])
        bare = s.model.world_shape(s.model.body("b1"))
        cut = bare.common(Part.makeCylinder(3, depth + 1, P + N, N * -1)).Volume
        check(f"{what} at {size}: removes the {depth} mm drill from the new surface",
              cut > 1 and abs(bare.Volume - full.Volume - cut) < 3e-3 * cut, (bare.Volume - full.Volume, cut))


for deg in (20, 65):
    a = math.radians(deg)
    n = (0.0, -math.cos(a), math.sin(a))
    p = (150.0, 30 + 30 * n[1], 10 + 30 * n[2])
    hole_op = dict(id="h9", type="hole", face=dict(body="b1", normal=list(n), point=list(p)), center=list(p),
                   diameter=6, depth_type="blind", depth=10)
    follows(f"a blind hole {deg} degrees round the fillet", s, ops, hole_op, dict(id="f2", type="fillet", targets=ops[2]["targets"], radius=30.0), "radius", [20.0, 38.0, 30.0],
            lambda r, n=n: (150.0, r + r * n[1], 40 - r + r * n[2]), 10)

ch_ops = ops + [CHAMFER]
n = (0.0, side, side)
hole_op = dict(id="h9", type="hole", face=dict(body="b1", normal=list(n), point=[150.0, 195.0, 35.0]),
               center=[150.0, 195.0, 35.0], diameter=6, depth_type="blind", depth=8)
follows("a blind hole mid-way across the chamfer", s, ch_ops, hole_op, dict(id="c2", type="chamfer", targets=CHAMFER["targets"], size=10.0), "size", [14.0, 6.0, 10.0],
        lambda z: (150.0, 200 - z / 2, 40 - z / 2), 8)
s.close()
print(f"FACE GRID TESTS: {R[0]} passed, {R[1]} failed", flush=True)
