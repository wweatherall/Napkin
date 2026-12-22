"""A member copied inside an attached, fitted row; two members of a nudged row at once; a member of a turned plain row."""
import os, sys
sys.path.insert(0, os.path.join(os.environ["H675_WORKER"], "..", "probes", "H675-array-edits"))
from lib import *
sys.path.insert(0, os.path.join(os.environ["H675_WORKER"], "scenario"))
import importlib.util
spec = importlib.util.spec_from_file_location("pec", os.path.join(os.environ["H675_WORKER"], "scenario", "99_piece_every_copy.py"))
pec = importlib.util.module_from_spec(spec); sys.modules["scenario.context"] = type(sys)("scenario.context")
for n in ("ok", "on_rect", "reopened_snapshot", "snap"): setattr(sys.modules["scenario.context"], n, None)
sys.modules["scenario.context"].on_rect = lambda *a: None
spec.loader.exec_module(pec)
cp = [{"id": "c", "type": "move", "targets": ["pe_rail2"], "vector": [0, -200, 0], "copy": True, "detach": True, "new_ids": ["k"]}]
sync(pec.BASE + cp, "attached, fitted row"); boxes()
grow = [{"id": "g", "type": "resize_stock", "distance": 50, "target": {"face": {"body": "pe_postB", "normal": [-1, 0, 0], "point": [5500, 5025, 450]}}}]
sync(pec.BASE + cp + grow, "post B thicker: the fit follows"); boxes()
row = [rect("r1", (0, 0, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
       {"id": "row", "type": "move", "targets": ["b1"], "vector": [450, 0, 0], "copy": True, "count": 3, "divide": True, "new_ids": ["b2", "b3", "b4"]},
       {"id": "n", "type": "move", "targets": ["b3"], "vector": [20, 0, 0], "detach": True, "selection": True},
       {"id": "c", "type": "move", "targets": ["b2", "b3"], "vector": [0, 90, 0], "copy": True, "detach": True, "selection": True, "new_ids": ["k2", "k3"]}]
sync(row, "two members of a nudged row"); boxes()
ring = [rect("r1", (100, -25, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "row", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0], "axis": [0, 0, 1], "angle": 90, "copy": True, "count": 3, "new_ids": ["b2", "b3", "b4"]},
        {"id": "c", "type": "move", "targets": ["b2"], "vector": [0, 0, 90], "copy": True, "detach": True, "new_ids": ["k"]}]
sync(ring, "turned plain row"); boxes()
os._exit(0)
