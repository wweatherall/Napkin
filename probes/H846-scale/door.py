"""H846: William's five-panel door (tests/door): copy one rail, stretch the copy 1.5 times along its length from its
left end, and look at its tenons. Run from worker/: freecadcmd ../probes/H846-scale/door.py"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
import test_load  # noqa
import FreeCAD as App
from session import Session
from feature_stack import board_shape_chain

door = json.loads((Path(os.getcwd()).parent / "tests/door/william-five-panel-door.json").read_text())
ops = [s["op"] for s in door["steps"]]
s = Session("")
s.units = door.get("units")
s.sync(ops)
print("replayed", len(ops), "ops;", sum(e["status"] != "ok" for e in s.status()), "failed")
m = s.model
boards = m.bodies()
for bid, obj in sorted(boards.items()):
    sh = m.world_shape(obj)
    chain = board_shape_chain(m.definition(obj))
    print(bid, obj.Label, [round(v, 1) for v in (sh.BoundBox.XLength, sh.BoundBox.YLength, sh.BoundBox.ZLength)],
          [f.TypeId.split("::")[1] for f in chain])


def report(tag, bid):
    obj = s.model.bodies()[bid]
    sh = s.model.world_shape(obj)
    bb = sh.BoundBox
    print(tag, bid[:3], "box", [round(v, 2) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
          "volume", round(sh.Volume, 1), "valid", sh.isValid())
    for f in board_shape_chain(s.model.definition(obj)):
        sk = f.Profile[0]
        sb = sk.Shape.BoundBox
        print("   ", f.Label, "length", round(f.Length.Value, 2), "drawing box (own frame)",
              [round(v, 2) for v in (sb.XMin, sb.YMin, sb.ZMin, sb.XMax, sb.YMax, sb.ZMax)])


rail = next(b for b in s.model.bodies() if b.startswith("b17"))
report("rail before", rail)
bb = s.model.world_shape(s.model.bodies()[rail]).BoundBox
for unique in (False, True):
    more = [dict(id="cp", type="move", targets=[rail], vector=[0, 0, 400], copy=True, count=1, new_ids=["bcopy"])]
    if unique:
        more.append(dict(id="un", type="make_unique", targets=["bcopy"]))
    more.append(dict(id="sc", type="scale", targets=["bcopy"], anchor=[bb.XMin, bb.YMin, bb.ZMin + 400],
                     factors=[1.5, 1, 1]))
    s.sync(ops + more)
    print("unique" if unique else "linked", [(e["id"], e["status"], e.get("message", "")) for e in s.status()[-len(more):]])
# untied first (its tenons' lengths typed in Properties): the tenons keep their size, the rail takes up the rest
more = [dict(id="cp", type="move", targets=[rail], vector=[0, 0, 400], copy=True, count=1, new_ids=["bcopy"]),
        dict(id="un", type="make_unique", targets=["bcopy"])]
s.sync(ops + more)
for f in board_shape_chain(s.model.definition(s.model.bodies()["bcopy"])):
    if getattr(f, "SSTiedBoard", ""):
        more.append(dict(id=f"ut{len(more)}", type="property_edit", body="bcopy", object=f.Name, property="Length",
                         value="127 mm", mode="value"))
more.append(dict(id="sc", type="scale", targets=["bcopy"], anchor=[bb.XMin, bb.YMin, bb.ZMin + 400], factors=[1.5, 1, 1]))
s.sync(ops + more)
print("untied", [(e["id"], e["status"], e.get("message", "")) for e in s.status()[-len(more):]])
report("copy after", "bcopy")
# the whole door stretched 1.25 times wider from its left edge
s.sync(ops)
every = sorted(s.model.bodies())
s.sync(ops + [dict(id="sc", type="scale", targets=every, anchor=[0, 0, 0], factors=[1.25, 1, 1])])
print("whole door", s.status()[-1])
report("rail in the door", rail)
s.close()
