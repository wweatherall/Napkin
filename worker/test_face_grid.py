"""H627 (T400): the frame a screw grid on a curved face is measured in (worker/face_grid.py).
A 300 x 200 x 40 board whose top front edge is rounded at 30 mm has a quarter-cylinder face: its frame starts at the
profile end lower in (x, y, z) order, the profile lies on the true face to 1e-6 mm, the cumulative lengths end at the
arc length (pi/2 x 30), t runs along the board's 300 mm, and each point (s, t) is on the face. A flat face has no
frame, a whole cylinder's side has none and says why (it has no edge to count from).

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
check("a whole cylinder's side has no frame and says why", whole["frame"] is None and "closed" in whole["reason"], whole)
s.close()
print(f"FACE GRID TESTS: {R[0]} passed, {R[1]} failed", flush=True)
