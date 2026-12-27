"""H856: William's door scaled whole: 1.5 times as wide, 1.25 as tall, evenly by half; with MODEL=shelf the H853
bookshelf, 24 in to 30 in wide and evenly by half and by a twelfth (run from worker/). Each board is
compared with its own solid stretched as a plain shape; then every pair's overlap, and every joint's gap. Writes the solids for shots.py when OUT is set."""
import json, os, sys, time
from itertools import combinations
from pathlib import Path
sys.path.insert(0, os.getcwd())
import test_load  # noqa
import FreeCAD as App
from session import Session

DOOR = Path(os.getcwd()).parent / "tests/door/william-five-panel-door.json"
SHELF = Path(os.getcwd()).parent / "tests/bookshelf/bookshelf-24-wide.json"
CASES = {"30in": (1.25, 1, 1), "half": (0.5, 0.5, 0.5), "twelfth": (1 / 12, 1 / 12, 1 / 12)} if os.environ.get("MODEL") == "shelf" else {"wide": (1.5, 1, 1), "tall": (1, 1, 1.25), "half": (0.5, 0.5, 0.5)}


def boards(s):
    return {b: s.model.world_shape(o).copy() for b, o in s.model.bodies().items()}


def stretched(shape, k):
    return shape.transformGeometry(App.Matrix(k[0], 0, 0, 0, 0, k[1], 0, 0, 0, 0, k[2], 0, 0, 0, 0, 1))


def overlaps(shapes):
    out = {}
    for (a, p), (b, q) in combinations(sorted(shapes.items()), 2):
        if p.BoundBox.intersect(q.BoundBox) and (v := p.common(q).Volume) > 0.01:
            out[a[:3], b[:3]] = round(v, 2)
    return out


def apart(shapes):
    """{pair: how far apart they are} for the pairs within 20 mm: a joint that opened would show."""
    out = {}
    for (a, p), (b, q) in combinations(sorted(shapes.items()), 2):
        near = p.BoundBox
        near.enlarge(20)
        if near.intersect(q.BoundBox) and (d := p.distToShape(q)[0]) < 20:
            out[a[:3], b[:3]] = d
    return out


if __name__ != "door_again":
    door = json.loads((SHELF if os.environ.get("MODEL") == "shelf" else DOOR).read_text())
    ops = door["ops"] if "ops" in door else [x["op"] for x in door["steps"]]
    s = Session("")
    s.units = door.get("units")
    s.sync(ops)
    was = boards(s)
    print("before: overlaps", overlaps(was))
    for name, k in CASES.items():
        if os.environ.get("CASE", name) != name:       # one case each, side by side: CASE=wide|tall|half
            continue
        t = time.time()
        s.sync(ops + [dict(id="sc", type="scale", targets=sorted(was), anchor=[0, 0, 0], factors=list(k), features=bool(os.environ.get("FEATURES")))])
        last = s.status()[-1]
        print(f"\n== {name} {k}: {last['status']} {last.get('message', '')} ({time.time() - t:.1f} s)")
        if last["status"] != "ok":
            continue
        now = boards(s)
        want = {b: stretched(q, k) for b, q in was.items()}
        for b in sorted(now):
            p, q = now[b], want[b]
            bb = p.BoundBox
            print("  ", b[:3], [round(v, 2) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)], "valid", p.isValid(),
                  "off by mm3", round(p.cut(q).Volume + q.cut(p).Volume, 1), "of", round(q.Volume))
        print("   overlaps", overlaps(now))
        c0, c1 = apart(want), apart(now)
        print("   pairs near each other", len(c1), "of", len(c0), "; most a gap differs from the stretch's",
              f"{max(abs(c0.get(p, 99) - c1.get(p, 99)) for p in {*c0, *c1}):.6f} mm; pairs touching", sum(d < 1e-4 for d in c1.values()))
        if os.environ.get("OUT"):
            for b, p in now.items():
                p.exportBrep(f"{os.environ['OUT']}/{name}-{b[:3]}.brep")
    s.close()
