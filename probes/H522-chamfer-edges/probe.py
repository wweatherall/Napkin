"""Replay the truncated 142205 feedback using its journal prefix, and compare FreeCAD chamfer modes."""
import json
import sys
from pathlib import Path

import FreeCAD as App
import Part

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "worker"))
from journal_file import read_journal
from session import Session

bundle = json.loads(Path(sys.argv[1]).read_text())
journal = read_journal(sys.argv[2])
saved = journal["ops"]
first = bundle["total_ops"] - len(bundle["ops"])
assert saved[first]["id"] == bundle["ops"][0]["id"], "wrong journal prefix"
ops = saved[:first] + bundle["ops"]
s = Session(None, fresh=True)
s.sync(ops)
errors = [(e["op"]["id"], e["message"]) for e in s.applied if e["status"] != "ok"]
print("REPLAY", len(ops), errors)
assert not errors
last = ops[-1]
assert last["type"] == "chamfer"
ref = last["targets"][0]
m = s.model
body, _ = m.edit_frame(m.body(ref["body"]))
shape = body.Tip.Shape


def result(build):
    try:
        cut = build()
        return cut is not None and not cut.isNull() and cut.isValid() and len(cut.Solids) == 1, round(cut.Volume, 5)
    except Exception as exc:
        return False, str(exc).splitlines()[0]


def point(p):
    return tuple(round(v, 3) for v in p)


world = body.Placement
print("BODY", body.Tip.Name, world, "volume", shape.Volume)
# The failed op was rolled back before Feedback saved; derive the same picked
# edge by matching the recorded 5.38 mm diagnostic to its geometry.
candidates = [e for e in shape.Edges if (room := m.fillet_room(shape, e)) and round(room, 2) == 5.38]
assert len(candidates) == 1
edge = candidates[0]
param = edge.FirstParameter
span = edge.LastParameter - param
points = [world.multVec(edge.valueAt(param + f * span)) for f in (0.45, 0.55)]
print("OPPOSITE", [list(p) for p in points], [f.Surface.TypeId for f in shape.ancestorsOfType(edge, Part.Face)])
sizes = (0.001, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 1, 1.1, 2, 4, 5.38)
print("SIZES", [(d, result(lambda: shape.makeChamfer(d, [edge]))[0],
                 result(lambda: shape.makeChamfer(d, d, [edge]))[0]) for d in sizes])
base = body.Tip
name = f"Edge{next(i for i, e in enumerate(shape.Edges, 1) if e.isSame(edge))}"
s.doc.openTransaction("Try native chamfer on the opposite edge")
try:
    feature = body.newObject("PartDesign::Chamfer", "ProbeChamfer")
    feature.Base = (base, [name])
    for d in (1, 0.1, 0.001):
        feature.Size = d
        s.doc.recompute()
        print("OPPOSITE_NATIVE", d, feature.isValid(), result(lambda: feature.Shape))
finally:
    s.doc.abortTransaction()

reject = {"id": "h522_opposite", "type": "chamfer", "size": 1,
          "targets": [{"body": ref["body"], "a": list(points[0]), "b": list(points[1])}]}
s.sync(ops + [reject])
print("REJECTED", s.applied[-1]["status"], s.applied[-1].get("message"))
print("RETAINED", s.applied[-2]["status"], body.Tip.Name, body.Tip.Shape.Volume)

box_doc = App.newDocument()
box_body = box_doc.addObject("PartDesign::Body", "Body")
box = box_body.newObject("PartDesign::AdditiveBox", "Box")
box.Length, box.Width, box.Height = 100, 60, 20
box_doc.recompute()
box_shape = box.Shape
edge = next(e for e in box_shape.Edges if {point(v.Point) for v in e.Vertexes} == {(0, 0, 20), (100, 0, 20)})
print("BOX", [(d, result(lambda: box_shape.makeChamfer(d, [edge]))) for d in (19.9, 19.999, 20)])
feature = box_body.newObject("PartDesign::Chamfer", "Chamfer")
feature.Base = (box, [f"Edge{next(i for i, e in enumerate(box_shape.Edges, 1) if e.isSame(edge))}"])
feature.Size = 20
box_doc.recompute()
print("BOX_NATIVE", feature.isValid(), feature.getStatusString(), result(lambda: feature.Shape))
