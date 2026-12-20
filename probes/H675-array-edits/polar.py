"""A separate piece inside a turned (polar) row: on every copy."""
from lib import *
B = ["b1", "b2", "b3", "b4"]
base = [rect("r1", (100, -25, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "row", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0], "axis": [0, 0, 1], "angle": 90, "copy": True, "count": 3, "new_ids": B[1:]}]
sync(base, "polar"); boxes()
m = S.model
say("kinds", {b: m.board(m.body(b)).kind for b in B})
ten = [on_rect("tr", "b1", (0, 0, 1), (150, 0, 18), (20, 20)),
       {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t1", "support": "b1",
        "copies": {"b2": "t2", "b3": "t3", "b4": "t4"}}]
sync(base + ten, "piece on b1"); boxes()
say("kinds", {b: m.board(m.body(b)).kind for b in B})
ten2 = [on_rect("tr", "b2", (0, 0, 1), (0, 150, 18), (20, 20)),
       {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t2", "support": "b2",
        "copies": {"b1": "t1", "b3": "t3", "b4": "t4"}}]
sync(base + ten2, "piece on b2"); boxes()
rs = [{"id": "rs", "type": "resize_stock", "distance": 10, "target": {"face": {"body": "t3", "normal": [0, 0, 1], "point": [-150, 0, 30]}}}]
sync(base + ten2 + rs, "t3 resized"); boxes()
cnt = [{"id": "cnt", "type": "array_number", "body": "b1", "row": "row", "number": 5, "new_ids": ["b5"]}]
sync(base + ten2 + cnt, "five"); boxes()
os._exit(0)
