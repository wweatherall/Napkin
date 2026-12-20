"""A separate piece on a loose linked copy (I103 (3)): on every copy."""
from lib import *
base = [rect("r1", (0, 0, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "cp", "type": "move", "targets": ["b1"], "vector": [200, 0, 0], "copy": True, "new_ids": ["b2"]},
        {"id": "cp2", "type": "move", "targets": ["b1"], "vector": [0, 200, 0], "copy": True, "new_ids": ["b3"]}]
sync(base, "three linked"); boxes()
m = S.model
for o in m.doc.Objects:
    if o.TypeId in ("App::Part", "App::Link", "PartDesign::Body"):
        say(" ", o.Name, o.TypeId, o.Label, getattr(o, "BodyId", ""), getattr(o, "LinkedObject", None) and o.LinkedObject.Name, o.Placement.Base, getattr(o,"SSRole",""))
for on, cps in (("b2", {"b1": "t1", "b3": "t3"}), ("b1", {"b2": "t2", "b3": "t3"})):
    x = 200 if on == "b2" else 0
    ten = [on_rect("tr", on, (0, 0, 1), (x + 20, 10, 18), (20, 20)),
           {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t" + on[1], "support": on, "copies": cps}]
    sync(base + ten, f"piece on {on}"); boxes()
    rs = [{"id": "rs", "type": "resize_stock", "distance": 10, "target": {"face": {"body": "t" + on[1], "normal": [0, 0, 1], "point": [x + 30, 20, 30]}}}]
    sync(base + ten + rs, "resized"); boxes()
    mv = [{"id": "mv", "type": "move", "targets": ["b3"], "vector": [0, 0, 100]}]
    sync(base + ten + rs + mv, "b3 moved up"); boxes(["b3", "t3"])
    gr = [{"id": "gr", "type": "resize_stock", "distance": 7, "target": {"face": {"body": "b3", "normal": [0, 0, 1], "point": [80, 240, 118]}}}]
    sync(base + ten + rs + mv + gr, "b3 thicker by 7: every piece rides up"); boxes()
for t in (["b2"], ["t2"]):
    uq = [{"id": "uq", "type": "make_unique", "targets": t}]
    sync(base + ten + uq, f"piece on b1, then unique {t}"); boxes()
    gr = [{"id": "gr", "type": "resize_stock", "distance": 7, "target": {"face": {"body": "b2", "normal": [0, 0, 1], "point": [280, 40, 18]}}}]
    sync(base + ten + uq + gr, "b2 grows by 7"); boxes()
    mv = [{"id": "mv", "type": "move", "targets": ["b2"], "vector": [0, 300, 0]}]
    sync(base + ten + uq + gr + mv, "b2 moves y 300"); boxes(["b2", "t2"])
os._exit(0)
