"""Where do the boards stand after Delete and Make Unique? Every kind of row, loose and in an assembly: each case must
leave exactly the expected boards, each where it was (centre of mass and bounds), after the op, after undo (the row as
it was) and after save and reopen. compare.py says whether two commits agree; this says whether either is right.
Run: freecadcmd -u <tmp cfg> -s <tmp cfg> probes/H503-polar-rows/row_positions.py   (ROWS=polar,linear picks rows)"""
import os
import sys
import tempfile

ROOT = os.environ.get("COMPARE_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "worker"))
import test_load  # noqa: F401  (sets FreeCAD up for tests)
from session import Session

IDS = ["b", "b2", "b3", "b4"]


def board(bid, x, y=0):
    return [{"id": bid + "_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x, y, 0]}, "size": [40, 20]},
            {"id": bid + "_p", "type": "new_board", "target": {"rect": bid + "_r"}, "distance": 12, "body": bid}]


B = board("b", 200)
COMPONENT = B + [{"id": "mc", "type": "make_component", "body": "b", "name": "C"}]
TWO = B + [{"id": "c_r", "type": "rect", "plane": {"on": {"body": "b", "normal": [0, 0, 1], "point": [210, 5, 12]}}, "size": [10, 8]},
           {"id": "c_p", "type": "new_board", "target": {"rect": "c_r"}, "distance": 10, "body": "c", "group": "g1"}]


def move(**extra):
    return {"id": "row", "type": "move", "targets": ["b"], "vector": [50, 0, 0], "copy": True, "count": 3, "new_ids": IDS[1:], **extra}


def turn(**extra):
    return {"id": "row", "type": "rotate", "targets": ["b"], "centre": [0, 0, 0], "axis": [0, 0, 1], "angle": 90,
            "copy": True, "count": 3, "divide": True, "new_ids": IDS[1:], **extra}


ROWS = {"polar": B + [turn()],
        "polar x3": B + [turn(angle=-30, divide=False)],
        "polar full circle": B + [turn(angle=360, count=4)],
        "polar tilted": B + [turn(centre=[0, 50, 0], axis=[0, 0.6, 0.8])],
        "polar turned first": B + [{"id": "t0", "type": "rotate", "targets": ["b"], "centre": [0, 0, 0],
                                    "axis": [0, 0, 1], "angle": 20}, turn()],
        "polar_link": COMPONENT + [turn()],
        "polar_link x3": COMPONENT + [turn(angle=-30, divide=False)],
        "polar_link full circle": COMPONENT + [turn(angle=360, count=4)],
        "two-board polar": TWO + [turn(targets=["b", "c"], groups={"g1": ["g2", "g3", "g4"]},
                                       new_ids=IDS[1:] + ["c2", "c3", "c4"])],
        "linear": B + [move()], "linear /3": B + [move(vector=[150, 0, 0], divide=True)],
        "ortho": COMPONENT + [move()],
        "two-board ortho": TWO + [move(targets=["b", "c"], groups={"g1": ["g2", "g3", "g4"]}, new_ids=IDS[1:] + ["c2", "c3", "c4"])]}
D, U = "delete", "make_unique"
CASES = {"delete first": [(D, ["b"])], "delete second": [(D, ["b2"])], "delete third": [(D, ["b3"])],
         "delete last": [(D, ["b4"])], "delete first two": [(D, ["b", "b2"])], "delete middle two": [(D, ["b2", "b3"])],
         "delete all": [(D, IDS)], "delete one by one": [(D, [b]) for b in IDS],
         "delete third, then first": [(D, ["b3"]), (D, ["b"])],
         "unique first": [(U, ["b"])], "unique second": [(U, ["b2"])], "unique third": [(U, ["b3"])],
         "unique last": [(U, ["b4"])], "unique all": [(U, IDS)], "unique one by one": [(U, [b]) for b in IDS],
         "unique second, then delete first": [(U, ["b2"]), (D, ["b"])],
         "unique third, then delete first": [(U, ["b3"]), (D, ["b"])],
         "unique first, then delete second": [(U, ["b"]), (D, ["b2"])],
         "unique second, then delete it": [(U, ["b2"]), (D, ["b2"])]}
TWO_CASES = {"delete second board": [(D, ["c"])], "delete first station": [(D, ["b", "c"])],
             "delete a later part": [(D, ["c3"])], "unique second board": [(U, ["c"])]}


def where(model):
    out = {}
    for bid, obj in model.bodies().items():
        s = model.world_shape(obj)
        b = s.BoundBox
        out[bid] = tuple(round(v, 3) + 0.0 for v in (s.Volume, b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax))
    return out


def wrong(got, want):
    bad = {b: (want[b], got[b]) for b in want if b in got and any(abs(p - q) > 0.01 for p, q in zip(want[b], got[b]))}
    return "; ".join(filter(None, [f"missing {sorted(set(want) - set(got))}" if set(want) - set(got) else "",
                                   f"extra {sorted(set(got) - set(want))}" if set(got) - set(want) else "",
                                   f"moved {sorted(bad)}" if bad else ""]))


def run():
    picked = os.environ.get("ROWS", "")
    folder = tempfile.mkdtemp()
    totals = {}
    for row, ops in ROWS.items():
        if picked and row.split()[0] not in picked.split(","):
            continue
        for grouped in (False, True):
            if grouped and row.startswith("two"):
                continue
            setup = ops + (board("z", 2000) + [{"id": "as", "type": "make_assembly", "targets": ["z", *IDS], "new_id": "A"}]
                           if grouped else [])
            for case, steps in {**CASES, **(TWO_CASES if row.startswith("two") else {})}.items():
                path = os.path.join(folder, "m.FCStd")
                s = Session(path, fresh=True)
                said = []
                try:
                    s.sync(setup)
                    failed = [(st["id"], st.get("message")) for st in s.status() if st["status"] != "ok"]
                    start = where(s.model)
                    edits = [{"id": f"e{i}", "type": t, "targets": ids} for i, (t, ids) in enumerate(steps)]
                    s.sync(setup + edits)
                    failed += [(st["id"], st.get("message")) for st in s.status() if st["status"] != "ok"]
                    gone = {b for t, ids in steps if t == D for b in ids}
                    want = {b: v for b, v in start.items() if b not in gone}
                    said += [f"refused {failed}"] if failed else []
                    said += [w for w in [wrong(where(s.model), want)] if w]
                    how, _ = s.sync(setup)
                    if how == "rebuilt" or wrong(where(s.model), start):
                        said.append(f"undo: {how} {wrong(where(s.model), start)}")
                    s.sync(setup + edits)
                    s.save()
                    s.close()
                    s = Session(path)
                    if w := wrong(where(s.model), want):
                        said.append(f"reopened: {w}")
                    if broken := [o.Name for o in s.doc.Objects if "Invalid" in o.State]:
                        said.append(f"invalid {broken}")
                except Exception as e:  # a crash is this case's answer
                    said.append(f"raised {type(e).__name__}: {e}")
                finally:
                    s.close()
                ok = totals.setdefault(row, [0, 0])
                ok[bool(said)] += 1
                if said:
                    print(f"WRONG {row}{' in an assembly' if grouped else ''}: {case}: {' | '.join(said)}", flush=True)
    for row, (good, bad) in totals.items():
        print(f"ROW {row}: {good} right, {bad} wrong", flush=True)


if os.environ.get("ROWS") != "none":
    run()
