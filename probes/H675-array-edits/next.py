"""What William might do next (the brief's challenger list), on a row of four with a tenon on each, and loose copies."""
from lib import *
B = ["b1", "b2", "b3", "b4"]; T = ["t1", "t2", "t3", "t4"]
base = [rect("r1", (0, 0, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "row", "type": "move", "targets": ["b1"], "vector": [450, 0, 0], "copy": True, "count": 3, "divide": True, "new_ids": B[1:]}]
ten = [on_rect("tr", "b1", (0, 0, 1), (20, 10, 18), (20, 20)),
       {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t1", "support": "b1",
        "copies": dict(zip(B[1:], T[1:]))}]
tries = {
  "delete the original rail b1": [{"id": "d", "type": "delete", "targets": ["b1", "t1"]}],
  "delete only b1 (its tenon stays?)": [{"id": "d", "type": "delete", "targets": ["b1"]}],
  "copy the whole row up 100": [{"id": "c", "type": "move", "targets": B + T, "selection": True, "vector": [0, 0, 100], "copy": True, "new_ids": [f"k{i}" for i in range(8)]}],
  "mirror the whole row": [{"id": "mi", "type": "mirror", "targets": B + T, "new_ids": [f"m{i}" for i in range(8)], "plane": {"normal": [0, 1, 0], "point": [0, 100, 0]}}],
  "row of the row (copy b1 row 2x along y)": [{"id": "rr", "type": "move", "targets": B + T, "selection": True, "vector": [0, 100, 0], "copy": True, "count": 2, "new_ids": [f"r{i}" for i in range(16)]}],
}
for name, extra in tries.items():
    sync(base + ten + extra, name); boxes()
lm = [rect("mr", (0, 500, 0), (100, 50)), {"id": "m", "type": "new_board", "target": {"rect": "mr"}, "distance": 18, "body": "m1"},
      {"id": "mc", "type": "move", "targets": ["m1"], "vector": [200, 0, 0], "copy": True, "new_ids": ["m2"]}]
lp = [on_rect("mtr", "m2", (0, 0, 1), (220, 510, 18), (20, 20)),
      {"id": "mt", "type": "new_board", "target": {"rect": "mtr"}, "distance": 12, "body": "mt2", "support": "m2", "copies": {"m1": "mt1"}}]
for name, extra in {"loose: unique m2": [{"id": "u", "type": "make_unique", "targets": ["m2"]}],
                    "loose: unique m2 then grow m1": [{"id": "u", "type": "make_unique", "targets": ["m2"]},
                        {"id": "g", "type": "resize_stock", "distance": 7, "target": {"face": {"body": "m1", "normal": [0, 0, 1], "point": [80, 540, 18]}}}],
                    "loose: delete m2": [{"id": "d", "type": "delete", "targets": ["m2"]}],
                    "loose: move m2 then copy m2": [{"id": "mv", "type": "move", "targets": ["m2"], "vector": [0, 100, 0]},
                        {"id": "c3", "type": "move", "targets": ["m2"], "vector": [200, 0, 0], "copy": True, "new_ids": ["m3"]}]}.items():
    sync(base + lm + lp + extra, name); boxes([b for b in S.model.bodies() if b.startswith("m") or "linked" in b])
os._exit(0)
