"""Copy of a row of a Part from outside, as the window sends it (one station's assembly, with groups)."""
from lib import *
B = ["b1", "b2", "b3", "b4"]; T = ["t1", "t2", "t3", "t4"]
base = [rect("r1", (0, 0, 0), (100, 50)), {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        {"id": "row", "type": "move", "targets": ["b1"], "vector": [450, 0, 0], "copy": True, "count": 3, "divide": True, "new_ids": B[1:]}]
ten = [on_rect("tr", "b1", (0, 0, 1), (20, 10, 18), (20, 20)),
       {"id": "nt", "type": "new_board", "target": {"rect": "tr"}, "distance": 12, "body": "t1", "support": "b1",
        "copies": dict(zip(B[1:], T[1:]))}]
sync(base + ten, "row")
m = S.model
say("assemblies", sorted(m.assemblies()))
aid = m.linked_pull_id("assembly", "t1", "b2")
cp = [{"id": "c", "type": "move", "targets": ["b2", "t2"], "selection": True, "vector": [0, 100, 0], "copy": True, "count": 1, "new_ids": ["k1", "k2"], "groups": {aid: "a9"}}]
sync(base + ten + cp, "copy station b2's assembly"); boxes(["k1", "k2"])
cp2 = [{"id": "c", "type": "move", "targets": ["b2", "t2"], "selection": True, "vector": [0, 100, 0], "copy": True, "count": 1, "new_ids": ["k1", "k2"]}]
sync(base + ten + cp2, "copy b2+t2 without groups"); boxes(["k1", "k2"])
mi = [{"id": "mi", "type": "mirror", "targets": B + T, "new_ids": [f"m{i}" for i in range(8)], "plane": {"normal": [0, 1, 0], "point": [0, 100, 0]}}]
sync(base + ten + mi, "mirror whole row"); say(sorted(m.bodies()))
os._exit(0)
