"""Replay the frame, then compare the recorded tenon with a joined one at the same rectangle."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
import test_load  # noqa: F401
from session import Session


def bundle(time):
    path = Path.home() / "Documents/Napkin/Feedback" / ("2026-12-19 " + time)
    return json.loads((path / "ops.json").read_text())["ops"]


def snapshot(s):
    result = {}
    for bid, obj in s.model.bodies().items():
        shape = s.model.world_shape(obj)
        box = shape.BoundBox
        result[bid.split("_")[0]] = tuple(round(v, 3) for v in
            (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax, shape.Volume))
    return result


def apply(s, ops):
    s.sync(ops)
    failed = [st for st in s.status() if st["status"] != "ok"]
    assert not failed, failed
    return snapshot(s)


def check(folder, name, base, steps):
    path = str(Path(folder) / (name + ".FCStd"))
    s = Session(path, fresh=True)
    try:
        before = apply(s, base)
        after = apply(s, base + steps)
        print("H658", name, {b: v for b, v in after.items() if before.get(b) != v}, flush=True)
        assert apply(s, base) == before, "undo"
        assert apply(s, base + steps) == after, "redo"
        s.save()
        s.close()
        s = Session(path)
        assert snapshot(s) == after, "reopen"
        assert s.undo_floor == 0 and len(s.applied) == len(base + steps), "reopen journal"
        assert apply(s, base) == before, "undo across sessions"
        assert apply(s, base + steps) == after, "redo across sessions"
        s.reload_outside()
        assert snapshot(s) == after, "reload"
        assert not [o.Name for o in s.doc.Objects if "Invalid" in o.State]
        return before, after
    finally:
        s.close()


with tempfile.TemporaryDirectory() as folder:
    frame = bundle("201422")
    rail = frame[-2]["support"]
    move = dict(type="move", id="moveRail", targets=[rail], vector=[0, 0, 25])
    start, moved = check(folder, "frame", frame, [move])
    for bid in ("b2", "b3", "b4"):
        assert moved[bid][2] == start[bid][2] + 25

    ops = bundle("203000")
    base, pull = ops[:-1], ops[-1]
    start, separate = check(folder, "separate", base, [pull])
    assert set(separate) - set(start) == {"b15"}
    assert all(separate[b] == start[b] for b in start)
    join = dict(type="push_pull", id="joinRail", target=pull["target"], distance=pull["distance"])
    unique = dict(type="make_unique", id="uniqueRail", targets=[ops[19]["new_ids"][0]])
    start, detached = check(folder, "unique_only", base, [unique])
    print("H658 b7 before and after Make unique", start["b7"], detached["b7"], flush=True)
    # Isolate the unexpected change of slot on explicit Make unique from the Join question.
    for omit in ((), ("fit",), ("support",), ("fit", "support")):
        subset = ops[:20]
        subset[18] = {key: value for key, value in subset[18].items() if key not in omit}
        s = Session(str(Path(folder) / "slot.FCStd"), fresh=True)
        try:
            before = apply(s, subset)
            method = s.model.board(unique["targets"][0]).unique_plan
            after = apply(s, subset + [unique])
            print("H658 slot", method, "omitting", omit, "Z shift", round(after["b7"][2] - before["b7"][2], 3), flush=True)
        finally:
            s.close()
    for name, steps in [("join", [join]), ("unique", [unique, join])]:
        start, end = check(folder, name, base, steps)
        assert set(end) == set(start)
        for bid in ("b5", "b7", "b8", "b9", "b10"):
            growth = 0 if name == "unique" and bid == "b7" else pull["distance"]
            assert abs(end[bid][3] - start[bid][3] - growth) < 0.001, bid
print("H658 replay, undo, redo and reload PASS", flush=True)
