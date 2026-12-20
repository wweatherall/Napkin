"""The challenger's case (H665): four boards divided over 450, tenons on all, Make Unique b3, resize t2 +10, recount 5.
Expected b3 225..325 with t3 at 245..; H665 left t3 at 320."""
from lib import *
B = ["b1", "b2", "b3", "b4"]; T = ["t1", "t2", "t3", "t4"]
base = [rect("r1", (0, 0, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "row", "type": "move", "targets": ["b1"], "vector": [450, 0, 0], "copy": True, "count": 3, "divide": True, "new_ids": B[1:]}]
ten = [on_rect("tr", "b1", (0, 0, 1), (20, 10, 18), (20, 20)),
       {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t1", "support": "b1",
        "copies": dict(zip(B[1:], T[1:]))}]
sync(base + ten, "tenons"); boxes()
uq = [{"id": "uq", "type": "make_unique", "targets": ["b3"]}]
sync(base + ten + uq, "unique b3"); boxes()
rs = [{"id": "rs", "type": "resize_stock", "distance": 10, "target": {"face": {"body": "t2", "normal": [0, 0, 1], "point": [180, 20, 30]}}}]
sync(base + ten + uq + rs, "resize t2"); boxes()
cnt = [{"id": "cnt", "type": "array_number", "body": "b1", "row": "row", "number": 5, "new_ids": ["b5"]}]
sync(base + ten + uq + rs + cnt, "five"); boxes()
sync(base + ten + uq + cnt, "five, no resize"); boxes()
mv = [{"id": "mv", "type": "move", "targets": ["b2"], "vector": [0, 100, 0]}]
sync(base + ten + uq + rs + cnt + mv, "b2 moved off-axis (row converts)"); boxes()
mv3 = [{"id": "mv3", "type": "move", "targets": ["b3"], "vector": [0, 0, 50]}]
sync(base + ten + uq + rs + cnt + mv3, "unique b3 moved up"); boxes(["b3", "t3"])
uqt = [{"id": "uqt", "type": "make_unique", "targets": ["t3"]}]
sync(base + ten + uqt + cnt, "only t3 unique, then five"); boxes()
import FreeCAD as App
for o in S.model.doc.Objects:
    if o.TypeId in ("App::Part", "App::Link", "PartDesign::Body") or "Array" in o.TypeId or o.TypeId=="Part::FeaturePython":
        say(" ", o.Name, o.TypeId, o.Label, getattr(o, "BodyId", ""), getattr(o, "LinkedObject", None) and o.LinkedObject.Name, o.Placement.Base, o.ExpressionEngine[:3])
os._exit(0)
