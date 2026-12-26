"""H852. Run with tools/freecad_probe.py. Print the turn, the cut list sizes and the scale outcomes."""
from pathlib import Path
from importlib import import_module
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
import test_load
import FreeCAD as App
from session import Session
from scenario.later_steps import board, hole
from scale_base import scaled_chain
from common import exact_box

any_board = import_module("scenario.99_scale_anything")
up = [0, 0, 1]


def report(name, s, bid="a"):
    obj = s.model.body(bid)
    shape = s.model.world_shape(obj)
    status = [op.get("message") for op in s.status() if op["status"] != "ok"]
    print("H852", name, status, exact_box(shape), round(shape.Volume, 4), scaled_chain(s.model.definition(obj))[0].TypeId, flush=True)


for relative in [True, False]:
    s = Session(None)
    s.sync(any_board.shapes()["a sweep"][0])
    body = s.model.body("a")
    binder = body.Tip.Spine[0]
    binder.Relative = relative
    binder.Placement = App.Placement() if relative else body.getGlobalPlacement().inverse()
    s.doc.recompute()
    report("as drawn", s)
    body.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(*up), 30)).multiply(body.Placement)
    s.doc.recompute()
    report("turned, relative " + str(relative), s)
    print("H852 binder", binder.Placement, binder.Shape.BoundBox, flush=True)

for factor in [0.0001, 10000, 0.25]:
    s = Session(None)
    ops = board("a", (0, 0, 0), (200, 60), 18.0)
    if factor == 0.25:
        ops += [hole("h", "a", up, (70, 30, 18))]
    s.sync(ops + [any_board.scale("sc", (factor, 1, 1))])
    report(str(factor), s)

s = Session(None)
ops = any_board.shapes()["a loft"][0] + [any_board.scale("sc", (2, 1, 1))]
s.sync(ops)
report("loft", s)
with tempfile.TemporaryDirectory() as out:
    print("H852 cut list", s.export(out)[0][0]["size"], flush=True)

s = Session(None)
ops = board("a", (-30, -30, 0), (60, 60), 60.0) + [any_board.COVE]
s.sync(ops + [any_board.scale("sc", (1, 1, 2))])
report("spun cut", s)
