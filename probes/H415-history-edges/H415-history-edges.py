"""H415 probe: a cut inserted at an earlier step; what happens to a later fillet's Base (object and edge names)."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker"))

from scenario.context import face
from session import Session

X, Y = 0.0, 0.0
BOARD = [{"id": "r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [100, 60]},
         {"id": "p", "type": "new_board", "target": {"rect": "r"}, "distance": 20, "body": "b"}]
FIL = [{"id": "f", "type": "fillet", "radius": 2, "targets": [{"body": "b", "a": [X + 100, Y, 20], "b": [X + 100, Y + 60, 20]}]}]
# a notch through the front-left corner, top to bottom: new edges, renumbered
SQ = [{"id": "sq", "type": "rect", "size": [10, 10], "plane": {"on": face("b", (0, 0, 1), (X + 5, Y + 5, 20))}},
      {"id": "sqp", "type": "push_pull", "target": {"rect": "sq"}, "distance": -20, "through": True}]
TIP = lambda oid, s: {"id": oid, "type": "set_board_tip", "body": "b", "step": s}


def show(s, what):
    body = s.model.definition(s.model.body("b"))
    print(f"--- {what}: Tip={body.Tip.Name}", flush=True)
    for o in body.Group:
        if o.TypeId == "PartDesign::Fillet":
            base = o.Base
            sh = base[0].Shape
            edges = []
            for n in base[1]:
                try:
                    e = sh.getElement(n.lstrip("?"))
                except Exception:
                    edges.append((n, "gone")); continue
                edges.append((n, tuple(round(c, 1) for c in e.Vertexes[0].Point), tuple(round(c, 1) for c in e.Vertexes[-1].Point)))
            print(f"  {o.Name} Base[0]={base[0].Name} BaseFeature={o.BaseFeature.Name if o.BaseFeature else None} "
                  f"edges={edges} valid={o.isValid()} vol={o.Shape.Volume:.1f}", flush=True)


path = os.path.join(tempfile.mkdtemp(), "h415.FCStd")
s = Session(path, fresh=True)
ops = BOARD + FIL
s.sync(ops); show(s, "made")
ops += [TIP("t", 1)]
s.sync(ops); show(s, "back to step 1")
ops += SQ
s.sync(ops); show(s, "cut at step 1"); print(s.status()[-1], flush=True)
ops += [TIP("t2", 3)]
s.sync(ops); show(s, "forward"); print(s.status()[-1], flush=True)
