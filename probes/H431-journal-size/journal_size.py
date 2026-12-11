"""H431: the journal's size and the open time for 500 actions with 3 branches left behind, tree vs no tree.

Run from the worktree: python3 tools/job.py run -- /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd \
    -u scratch/fc-user.cfg -s scratch/fc-system.cfg probes/H431-journal-size/journal_size.py
(PROBE_DIR=<folder> picks where the models go; default scratch/H431-journal-size.)"""
import json
import os
import sys
import time
from contextlib import closing

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "worker"))
import test_load  # noqa: F401,E402  (FreeCAD test runtime)
from session import Session, read_journal, write_meta_journal  # noqa: E402

OUT = os.environ.get("PROBE_DIR", os.path.join(ROOT, "scratch", "H431-journal-size"))
os.makedirs(OUT, exist_ok=True)
WOODS = ["black-walnut", "white-oak", "red-oak", "hard-maple"]


def actions(n, tag, boards=30):
    """n ops: `boards` boards (a drawing and its pull each), then moves and paints on them in turn."""
    ops = []
    for i in range(boards):
        rid, bid = f"{tag}r{i}", f"{tag}b{i}"
        ops.append({"id": rid, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [i * 400.0, 0, 0]},
                    "size": [300, 100]})
        ops.append({"id": f"{tag}p{i}", "type": "new_board", "target": {"rect": rid}, "distance": 18, "body": bid})
    i = 0
    while len(ops) < n:
        bid = f"{tag}b{i % boards}"
        if i % 2:
            ops.append({"id": f"{tag}m{i}", "type": "move", "targets": [bid], "vector": [0, 5.0, 0]})
        else:
            ops.append({"id": f"{tag}s{i}", "type": "set_material", "targets": [bid], "material": WOODS[i % 4]})
        i += 1
    return ops[:n]


def main():
    path = os.path.join(OUT, "five-hundred.FCStd")
    main_ops = actions(500, "x")
    t0 = time.perf_counter()
    with closing(Session(path, fresh=True)) as s:
        for at, tag in ((120, "u"), (260, "v"), (400, "w")):
            left = [dict(op, id=f"{tag}{op['id']}") for op in main_ops[at:at + 30]]   # 30 actions, then undone
            s.sync(main_ops[:at] + left)
            s.sync(main_ops[:at])
        s.sync(main_ops)
        s.save()
        branches = len(s.tree["branches"])
    build = time.perf_counter() - t0
    j = read_journal(path)
    whole = len(json.dumps(j, separators=(",", ":")))
    tree = len(json.dumps(j["tree"], separators=(",", ":")))
    timings = {}
    for label in ("with tree", "without tree"):
        if label == "without tree":
            j2 = dict(j)
            j2.pop("tree")
            j2["format"] = "napkin-journal/0.1"
            write_meta_journal(path, j2)
        runs = []
        for _ in range(3):
            t = time.perf_counter()
            with closing(Session(path)) as s:
                runs.append(time.perf_counter() - t)
        timings[label] = round(min(runs) * 1000, 1)
    result = {"actions on the path": len(j["ops"]), "branch nodes": branches,
              "journal bytes": whole, "tree bytes": tree, "path-only journal bytes": whole - tree,
              "file bytes": os.path.getsize(path), "open ms (best of 3)": timings, "build s": round(build, 1)}
    print("H431 RESULT " + json.dumps(result), flush=True)
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(result, f, indent=1)


main()
