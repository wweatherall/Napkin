"""H785: what `later_steps.hold` and an untouched `settle` add to every action, on 200 boards of three steps each (process CPU).
Run: probes/H785-lengths-under-later-steps/run.sh cost.py x"""
import resource
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
import later_steps
from session import Session


def cpu():
    return resource.getrusage(resource.RUSAGE_SELF).ru_utime


ops = []
for i in range(200):
    x = i * 150
    ops += [dict(id=f"r{i}", type="rect", plane=dict(origin=[x, 0, 0], normal=[0, 0, 1]), size=[100, 60]),
            dict(id=f"n{i}", type="new_board", target=dict(rect=f"r{i}"), distance=20.0, body=f"b{i}")]
s = Session("")
s.sync(ops)
bodies = s.doc.findObjects(Type="PartDesign::Body")
for b in bodies:        # three steps, without 400 more actions: each made as Napkin makes them
    for n, z in ((1, 20), (2, 30)):
        sk = b.newObject("Sketcher::SketchObject", "Sketch")
        import FreeCAD as App, Part
        sk.Placement = App.Placement(App.Vector(10, 10, z), App.Rotation())
        c = [App.Vector(*p, 0) for p in ((0, 0), (20, 0), (20, 20), (0, 20))]
        for p, q in zip(c, c[1:] + c[:1]):
            sk.addGeometry(Part.LineSegment(p, q), False)
        s.model.pd_pad(b, sk, 10, "Push", oid=f"x{n}")
s.doc.recompute()
for what, run in (("hold", lambda: later_steps.hold(s.model)),
                  ("settle, nothing changed", lambda held=later_steps.hold(s.model): later_steps.settle(s.model, held))):
    t = cpu()
    for _ in range(20):
        run()
    print(f"\n  {what}: {(cpu() - t) / 20 * 1000:.1f} ms CPU on {len(bodies)} boards of 3 steps", flush=True)
