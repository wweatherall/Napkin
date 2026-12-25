"""H848: a sphere through the plans (views, TechDraw page) and the cut list: run with tools/freecad_probe.py, then
drawing.py on the printed outdir (the probe prints the command)."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa
from session import Session

tmp = tempfile.mkdtemp(prefix="h848-plans-")
model = os.path.join(tmp, "ball.FCStd")
out = os.path.join(tmp, "out")
os.makedirs(out)
s = Session(model, fresh=True)
ops = [dict(id="r1", type="rect", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[300, 100]),
       dict(id="n1", type="new_board", target=dict(rect="r1"), distance=18, body="b1"),
       dict(id="rv1", type="revolve", kind="sphere", center=[400, 50, 25], diameter=50.0, normal=[0, 0, 1], body="b2")]
s.sync(ops)
print("PROBE statuses", [a.get("status") for a in s.applied], flush=True)
try:
    s.write_views(out)
    print("PROBE views", sorted(os.listdir(out)), flush=True)
    pv = json.load(open(os.path.join(out, "part_views.json")))
    print("PROBE part views", {k: sorted(v) if isinstance(v, dict) else type(v).__name__ for k, v in pv.items()}, flush=True)
except Exception as e:
    import traceback; traceback.print_exc()
    print("PROBE views failed", repr(e), flush=True)
s.export(out)
s.save(out)
print(f"PROBE run: /Applications/FreeCAD.app/Contents/Resources/bin/python worker/drawing.py {out} {model}", flush=True)
