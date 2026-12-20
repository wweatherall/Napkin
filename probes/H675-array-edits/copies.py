"""Move's Copy and Rotate's copy made inside a row (op detach): on every copy of the row."""
from lib import *
B = ["b1", "b2", "b3", "b4"]; T = ["t1", "t2", "t3", "t4"]
base = [rect("r1", (0, 0, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "row", "type": "move", "targets": ["b1"], "vector": [450, 0, 0], "copy": True, "count": 3, "divide": True, "new_ids": B[1:]}]
ten = [on_rect("tr", "b1", (0, 0, 1), (20, 10, 18), (20, 20)),
       {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t1", "support": "b1",
        "copies": dict(zip(B[1:], T[1:]))}]
cp = [{"id": "cp", "type": "move", "targets": ["t2"], "vector": [50, 0, 0], "copy": True, "count": 1, "detach": True, "new_ids": ["c2"]}]
sync(base + ten + cp, "tenon t2 copied +50 inside the row"); boxes()
rs = [{"id": "rs", "type": "resize_stock", "distance": 10, "target": {"face": {"body": "t4", "normal": [0, 0, 1], "point": [480, 20, 30]}}}]
sync(base + ten + cp + rs, "t4 resized: copies too"); boxes()
cnt = [{"id": "cnt", "type": "array_number", "body": "b1", "row": "row", "number": 5, "new_ids": ["b5"]}]
sync(base + ten + cp + cnt, "five"); boxes()
rot = [{"id": "rot", "type": "rotate", "targets": ["t3"], "centre": [340, 30, 18], "axis": [0, 0, 1], "angle": 90, "copy": True, "detach": True, "new_ids": ["q3"]}]
sync(base + ten + rot, "t3 rotate-copied 90 about a corner inside the row"); boxes()
cpb = [{"id": "cpb", "type": "move", "targets": ["b2"], "vector": [0, 0, 18], "copy": True, "count": 1, "detach": True, "new_ids": ["s2"]}]
sync(base + cpb, "plain row: rail b2 copied up inside the row"); boxes()
sync(base + ten + cpb, "Part row: rail b2 copied up inside the row"); boxes()
os._exit(0)
