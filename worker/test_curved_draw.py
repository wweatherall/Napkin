"""H806 (T575): drawing on a curved face. A circle and a rectangle on a cylinder and in its bore, pulled in and out,
volumes against the exact integral; the attached sketch follows the board's radius; undo and reopen; refusals."""
import math
import os
import sys
import tempfile

import FreeCAD as App

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401  configures the FreeCAD test runtime
from session import Session

V = App.Vector
passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print("FAIL", name, detail, flush=True)


def gap(radius, r):
    """The volume between a circle of radius r on a tangent plane and a cylinder of `radius` under it."""
    n, total = 2000, 0.0
    for k in range(n):
        y = -r + (k + 0.5) * 2 * r / n
        total += (radius - math.sqrt(radius * radius - y * y)) * 2 * math.sqrt(r * r - y * y) * 2 * r / n
    return total


R, H = 200.0, 300.0
BOARD = [{"id": "c1", "type": "circle", "radius": R, "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}},
         {"id": "n1", "type": "new_board", "body": "b", "distance": H, "target": {"rect": "c1"}}]
A = math.radians(30)
ON = {"on": {"body": "b", "normal": [math.cos(A), math.sin(A), 0], "point": [R * math.cos(A), R * math.sin(A), 150]}}

tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "d.FCStd"), fresh=True)
ops = list(BOARD)


def add(*more):
    ops.extend(more)
    s.sync(ops)
    st = s.status()[-1]
    if st["status"] != "ok":
        ops.pop()
    return st


def shape():
    return s.model.body("b").Shape


def fresh(base=BOARD):
    ops[:] = list(base)
    s.sync(ops)


s.sync(ops)
start = shape().Volume
circle = {"id": "d", "type": "circle", "radius": 30, "plane": ON}
area = math.pi * 30 * 30
for name, distance, want in (("cut", -20, -(area * 20 - gap(R, 30))), ("pull", 25, area * 25 + gap(R, 30))):
    fresh()
    st = add(circle)
    check(f"circle on the cylinder is drawn ({name})", st["status"] == "ok", st)
    drawing = s.model.rect_obj("d")
    normal = drawing.Placement.Rotation.multVec(V(0, 0, 1))
    check("its plane touches the face there", (drawing.Placement.Base - V(R * math.cos(A), R * math.sin(A), 150)).Length < 1e-6
          and (normal - V(math.cos(A), math.sin(A), 0)).Length < 1e-6, (drawing.Placement.Base, normal))
    st = add({"id": "p", "type": "push_pull", "target": {"rect": "d"}, "distance": distance})
    got = shape().Volume - start
    check(f"{name}: ok and the exact volume", st["status"] == "ok" and abs(got - want) < 2.0 and len(shape().Solids) == 1,
          (st, got, want))
    feat = s.model.body("b").Tip
    sketch = feat.Profile[0]
    check(f"{name}: the sketch is attached to the face", sketch.MapMode == "TangentPlane"
          and sketch.AttachmentSupport[1][0].TypeId == "PartDesign::Point", sketch.AttachmentSupport)

v = shape().Volume
s.sync(ops[:-1])
check("undo takes the pull back", abs(shape().Volume - start) < 1e-3, shape().Volume - start)
s.sync(ops)
check("redo puts it back", abs(shape().Volume - v) < 1e-3)
s.save(tmp)
again = Session(os.path.join(tmp, "d.FCStd"))
check("reopened, the same solid", abs(again.model.body("b").Shape.Volume - v) < 1e-3
      and again.model.body("b").Tip.Profile[0].MapMode == "TangentPlane")

# the board grows: FreeCAD itself keeps the sketch on the face and the pull joined to it
grown = 260.0
base_sketch = again.model.body("b").Group[0]
base_sketch.setDatum(next(i for i, c in enumerate(base_sketch.Constraints) if c.Type == "Radius"), grown)
again.doc.recompute()
sketch = again.model.body("b").Tip.Profile[0]
moved = sketch.Placement.Base
check("after a new radius the sketch is on the face again",
      abs(math.hypot(moved.x, moved.y) - grown) < 1e-6 and abs(moved.z - 150) < 1e-6, moved)
got = again.model.body("b").Shape.Volume - math.pi * grown * grown * H
want = area * (25 - (grown - R)) + gap(grown, 30)
check("and the pull still reaches the face with no gap", again.model.body("b").Tip.isValid() and len(again.model.body("b").Shape.Solids) == 1, (got, want))
# deleting the board takes the touch point with it; a copy of the board keeps its own on the face
fresh()
add(circle)
add({"id": "p", "type": "push_pull", "target": {"rect": "d"}, "distance": -20})
st = add({"id": "m", "type": "move", "targets": ["b"], "vector": [1000, 0, 0], "copy": True, "new_ids": ["b2"]})
check("a copy of the board is made", st["status"] == "ok", st)
st = add({"id": "u", "type": "make_unique", "targets": ["b2"]})
copy = s.model.body("b2")
check("made unique, the copy has the same solid", abs(copy.Shape.Volume - shape().Volume) < 1e-3, (st, copy.Shape.Volume))
add({"id": "x", "type": "delete", "targets": ["b", "b2"]})
left = [o.TypeId for o in s.doc.Objects if o.TypeId in ("PartDesign::Point", "Sketcher::SketchObject", "PartDesign::Body")]
check("delete leaves nothing of them behind", s.status()[-1]["status"] == "ok" and not left, (s.status()[-1], left))

# a mirrored copy made unique keeps both the cut and the pull on its own face
for distance in (-20, 25):
    fresh()
    add(circle)
    add({"id": "p", "type": "push_pull", "target": {"rect": "d"}, "distance": distance})
    st = add({"id": "m", "type": "mirror", "targets": ["b"], "plane": {"point": [500, 0, 0], "normal": [1, 0, 0]}, "new_ids": ["b2"]})
    before = shape().Volume
    st2 = add({"id": "u", "type": "make_unique", "targets": ["b2"]})
    copy = s.model.body("b2")
    check(f"a mirrored copy of a curved {distance} made unique has the same volume", st["status"] == st2["status"] == "ok"
          and abs(copy.Shape.Volume - before) < 1e-2 and len(copy.Shape.Solids) == 1, (st, st2, copy.Shape.Volume, before))

# a rectangle, from its corner on the face
fresh()
add({"id": "q", "type": "rect", "size": [40, 30], "plane": ON})
st = add({"id": "p", "type": "push_pull", "target": {"rect": "q"}, "distance": -15})
check("a rectangle cuts in", st["status"] == "ok" and shape().Volume < start - 10000, (st, shape().Volume - start))

# inside a bore: the surface rises above the plane, and the cut leaves nothing standing above it
bore = 120.0
TUBE = BOARD + [{"id": "c2", "type": "circle", "radius": bore, "plane": {"on": {"body": "b", "normal": [0, 0, 1], "point": [0, 0, H]}}},
                {"id": "h", "type": "push_pull", "target": {"rect": "c2"}, "distance": -H, "through": True}]
fresh(TUBE)
tube = shape().Volume
inside = {"on": {"body": "b", "normal": [-1, 0, 0], "point": [bore, 0, 150]}}
st = add({"id": "d", "type": "circle", "radius": 30, "plane": inside})
check("a circle inside the bore is drawn", st["status"] == "ok", st)
st = add({"id": "p", "type": "push_pull", "target": {"rect": "d"}, "distance": -10})
want = -(area * 10 + gap(bore, 30))
check("cut in the bore removes everything above the plane too", st["status"] == "ok" and abs(shape().Volume - tube - want) < 2.0,
      (st, shape().Volume - tube, want))
fresh(TUBE)
add({"id": "d", "type": "circle", "radius": 30, "plane": inside})
st = add({"id": "p", "type": "push_pull", "target": {"rect": "d"}, "distance": 10})
want = area * 10 - gap(bore, 30)
check("pull in the bore joins with no gap", st["status"] == "ok" and abs(shape().Volume - tube - want) < 2.0 and len(shape().Solids) == 1,
      (st, shape().Volume - tube, want))

# refusals: a separate piece, a drawing wider than the curve, a tight curve
fresh()
add(circle)
st = add({"id": "n", "type": "new_board", "body": "c", "distance": 10, "target": {"rect": "d"}})
check("no separate piece on a curve", st["status"] == "failed" and "curved face" in st["message"], st)
fresh()
add({"id": "d", "type": "circle", "radius": R + 20, "plane": ON})
st = add({"id": "p", "type": "push_pull", "target": {"rect": "d"}, "distance": 10})
check("a drawing hanging past the curve isn't pulled", st["status"] == "failed", st)
SMALL = [{"id": "c1", "type": "circle", "radius": 2, "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}},
         {"id": "n1", "type": "new_board", "body": "b", "distance": 40, "target": {"rect": "c1"}}]
fresh(SMALL)
st = add({"id": "d", "type": "circle", "radius": 0.5, "plane": {"on": {"body": "b", "normal": [1, 0, 0], "point": [2, 0, 20]}}})
check("a curve too tight is refused in plain words", st["status"] == "failed" and "too tightly" in st["message"], st)

print(f"CURVED DRAW TESTS: {passed} passed, {failed} failed", flush=True)
sys.exit(1 if failed else 0)
