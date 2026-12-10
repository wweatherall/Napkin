"""H415 probe: after undoing a forward step (no cut, no H415 code path), which of a board's solids FreeCAD shows."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker"))
from session import Session

BOARD = [{"id": "r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 60]},
         {"id": "p", "type": "new_board", "target": {"rect": "r"}, "distance": 20, "body": "b"},
         {"id": "f", "type": "fillet", "radius": 2, "targets": [{"body": "b", "a": [100, 0, 20], "b": [100, 60, 20]}]}]
TIP = lambda oid, s: {"id": oid, "type": "set_board_tip", "body": "b", "step": s}
s = Session(os.path.join(tempfile.mkdtemp(), "v.FCStd"), fresh=True)
for ops in (BOARD + [TIP("t", 1)], BOARD + [TIP("t", 1), TIP("t2", 2)], BOARD + [TIP("t", 1)]):
    s.sync(ops)
    body = s.model.definition(s.model.body("b"))
    print("RESULT", ops[-1]["id"], "Tip", body.Tip.Name, "visible", [o.Name for o in body.Group if o.isDerivedFrom("Part::Feature") and o.Visibility], flush=True)
