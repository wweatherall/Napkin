"""H446 probe: which ops made each shape step (SSOp/SSOps, the profile's RectId), on 99_board_history's board."""
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker"))
from scenario.context import face
from session import Session
from naming import shape_chain
from guide import JOURNAL_ONLY_OPS
X = Y = 0.0
BOARD = [{"id": "bh_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [100, 60]},
         {"id": "bh_p", "type": "new_board", "target": {"rect": "bh_r"}, "distance": 20, "body": "bh"}]
CUT = [{"id": "bh_c", "type": "circle", "plane": {"on": face("bh", (0, 0, 1), (X + 50, Y + 30, 20))}, "radius": 12},
       {"id": "bh_cp", "type": "push_pull", "target": {"rect": "bh_c"}, "distance": -10}]
SQ = [{"id": "bh_sq", "type": "rect", "size": [10, 10], "plane": {"on": face("bh", (0, 0, 1), (X + 5, Y + 5, 20))}},
      {"id": "bh_sqp", "type": "push_pull", "target": {"rect": "bh_sq"}, "distance": -5}]
print("journal only:", sorted(JOURNAL_ONLY_OPS))
s = Session(tempfile.mkdtemp() + "/m.FCStd", fresh=True)
s.sync(BOARD + CUT + SQ)
body = s.model.definition(s.model.body("bh"))
for o in body.Group:
    prof = getattr(o, "Profile", None)
    print(o.Name, o.TypeId, "SSOp", getattr(o, "SSOp", None), "SSOps", getattr(o, "SSOps", None),
          "RectId", getattr(o, "RectId", None), "Profile", prof[0].Name if prof else None,
          "ProfRect", getattr(prof[0], "RectId", None) if prof else None)
for o in s.doc.Objects:
    if o not in body.Group and o is not body:
        print("outside:", o.Name, o.TypeId, getattr(o, "RectId", None), getattr(o, "SSOp", None))
print([f.Name for f in shape_chain(body)])
