"""Deletes boards from every kind of row (and linked copies, and a mirrored row), alone and in an assembly: the first,
a middle and the last copy, several in one go, and one after another. Run by compare.py; prints what is left."""
import os
import tempfile

from session import Session

BOARDS = ["b", "b2", "b3", "b4"]


def board(bid, x):
    return [{"id": bid + "_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x, 0, 0]}, "size": [40, 20]},
            {"id": bid + "_p", "type": "new_board", "target": {"rect": bid + "_r"}, "distance": 12, "body": bid}]


def move(oid, target, vector, **extra):
    return {"id": oid, "type": "move", "targets": [target], "vector": vector, **extra}


B = board("b", 200)
COMPONENT = B + [{"id": "mc", "type": "make_component", "body": "b", "name": "C"}]
ROW = [move("row", "b", [50, 0, 0], copy=True, count=3, new_ids=BOARDS[1:])]
TURN = [{"id": "row", "type": "rotate", "targets": ["b"], "centre": [0, 0, 0], "axis": [0, 0, 1], "angle": 90,
         "copy": True, "count": 3, "divide": True, "new_ids": BOARDS[1:]}]
OFF_AXIS = [move("off", "b3", [0, 70, 0])]
OFF_AXIS_ALONE = [move("off", "b3", [0, 70, 0], detach=True)]
ALONG_ALONE = [move("along", "b3", [7, 0, 0], detach=True)]
TWO_BOARDS = board("b", 0) + [
    {"id": "c_r", "type": "rect", "plane": {"on": {"body": "b", "normal": [0, 0, 1], "point": [10, 5, 12]}}, "size": [10, 8]},
    {"id": "c_p", "type": "new_board", "target": {"rect": "c_r"}, "distance": 10, "body": "c", "group": "g1"},
    {"id": "row", "type": "move", "targets": ["b", "c"], "vector": [150, 0, 0], "copy": True, "count": 3,
     "groups": {"g1": ["g2", "g3", "g4"]}, "new_ids": ["b2", "b3", "b4", "c2", "c3", "c4"]}]
MIRROR = [{"id": "mi", "type": "mirror", "targets": ["b"], "plane": {"normal": [0, 1, 0], "point": [0, -50, 0]},
           "new_ids": ["m"]}]

ROWS = {"linear": B + ROW, "linear, b3 off axis": B + ROW + OFF_AXIS, "linear, b3 off axis alone": B + ROW + OFF_AXIS_ALONE,
        "linear, b3 along": B + ROW + ALONG_ALONE, "linear, mirrored": B + ROW + MIRROR,
        "ortho": COMPONENT + ROW, "ortho, b3 off axis alone": COMPONENT + ROW + OFF_AXIS_ALONE,
        "ortho, b3 along": COMPONENT + ROW + ALONG_ALONE, "polar": B + TURN, "polar_link": COMPONENT + TURN,
        "two-board component": TWO_BOARDS,
        "links": COMPONENT + [move(f"k{i}", "b", [0, 100 * i, 0], copy=True, new_ids=[bid])
                              for i, bid in enumerate(BOARDS[1:], 1)]}
# Each case is a list of delete ops, each a list of targets.
CASES = {"first": [["b"]], "second": [["b2"]], "third": [["b3"]], "last": [["b4"]], "first two": [["b", "b2"]],
         "all": [BOARDS], "all, backwards": [BOARDS[::-1]], "first, then next": [["b"], ["b2"]],
         "third, then first": [["b3"], ["b"]], "one by one": [[b] for b in BOARDS]}
COMPONENT_CASES = {"second board": [["c"]], "a part, then the first": [["c2"], ["b"]], "first copy whole": [["b", "c"]],
                   "every board": [BOARDS + ["c", "c2", "c3", "c4"]]}


def main():
    folder = tempfile.mkdtemp()
    n = 0
    for row, ops in ROWS.items():
        for grouped in (False, True):
            if grouped and row == "two-board component":
                continue   # its boards are in an assembly already
            setup = ops + (board("z", 2000) + [{"id": "as", "type": "make_assembly", "targets": ["z", *BOARDS],
                                                "new_id": "A"}] if grouped else [])
            for case, deletes in {**CASES, **(COMPONENT_CASES if row == "two-board component" else {})}.items():
                n += 1
                s = Session(os.path.join(folder, f"{n}.FCStd"), fresh=True)
                s.sync(setup + [{"id": f"d{i}", "type": "delete", "targets": t} for i, t in enumerate(deletes)])
                failed = [(st["id"], st.get("reason") or st) for st in s.status() if st["status"] != "ok"]
                print(f"CASE {row}{' in an assembly' if grouped else ''}: delete {case}: left {sorted(s.model.bodies())}"
                      f" failed {failed}", flush=True)
                s.sync(setup)
                s.close()


main()
