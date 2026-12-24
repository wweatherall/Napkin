"""H811: time a save with a Plans page, a save as an Assembly, and Properties on a row of 8, on William's door.
  ROOT=$PWD OUT=<folder> freecadcmd probes/H811-save-and-properties/measure.py"""
import json
import os
import resource
import sys
import time

ROOT, OUT = os.environ["ROOT"], os.environ["OUT"]
sys.path.insert(0, os.path.join(ROOT, "worker"))
os.makedirs(OUT, exist_ok=True)
import FreeCAD as App  # noqa: E402
import object_properties  # noqa: E402
import project_files  # noqa: E402
from session import Session  # noqa: E402

door = json.load(open(os.path.join(ROOT, "tests/door/william-five-panel-door.json")))
ops = [s["op"] for s in door["steps"]]
path = os.path.join(OUT, "door.FCStd")
s = Session(path, fresh=True)
for i in range(1, len(ops) + 1):
    s.sync(ops[:i])


def cpu():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def timed(label, fn, n=3):
    out = []
    for _ in range(n):
        c, w = cpu(), time.perf_counter()
        fn()
        out.append((round(time.perf_counter() - w, 3), round(cpu() - c, 3)))
    print(f"H811 {label}: (wall, cpu) {out}", flush=True)


def save():
    s.save(OUT)


bodies = s.model.bodies()
print(f"H811 boards {len(bodies)}", flush=True)
timed("save, no plans page", save)
s.prepare_plans()
timed("save, plans page", save)

rows = {}
sources = s.model.row_sources()
for bid, obj in bodies.items():
    row = getattr(obj, "arr", None)
    if row is not None:
        rows.setdefault(row.Name, []).append(bid)
print("H811 rows", {k: len(v) for k, v in rows.items()}, flush=True)
big = max(rows.values(), key=len)
timed(f"inspect a board in a row of {len(big)}",
      lambda: object_properties.inspect(s.model, big[0], applied=s.applied))
for name, members in rows.items():
    group = dict(kind="row", source=bodies[members[0]].arr.SSSource, members=members)
    timed(f"inspect the {name} row of {len(members)}",
          lambda: object_properties.inspect(s.model, members[0], group, applied=s.applied))
timed("world_shape of the row", lambda: [s.model.world_shape(bodies[b]) for b in big])

asm = os.path.join(OUT, "Door", ".napkin")
os.makedirs(asm, exist_ok=True)
s.path, s.file_sig, s.file_sha = os.path.join(asm, "Door.FCStd"), None, None
timed("assembly: save", save)
timed("assembly: project files", lambda: project_files.write_project(s))

# every kept answer against a fresh one, on every board, then again after asking a second time
from board_kinds import BoardRef  # noqa: E402
def same(a, b):
    if a.isNull() or b.isNull():
        return a.isNull() and b.isNull()
    return (abs(a.Volume - b.Volume) < 1e-6 and len(a.Faces) == len(b.Faces) and len(a.Edges) == len(b.Edges)
            and a.BoundBox.Center.distanceToPoint(b.BoundBox.Center) < 1e-6)
bad = [bid for bid, o in s.model.bodies().items() if not same(s.model.world_shape(o), BoardRef(None, o).world_shape())]
print(f"H811 kept {len(s.model.overlaps)} answers, {len(bad)} differ from fresh {bad}", flush=True)

# the door's largest board as Properties gets it, for panel_time.gd
big_board = max(s.model.bodies(), key=lambda b: len(json.dumps(object_properties.inspect(s.model, b))))
json.dump(object_properties.inspect(s.model, big_board, applied=s.applied),
          open(os.path.join(OUT, "snapshot.json"), "w"), default=str)

# Properties with the session's kept snapshots, after an export has filled them
import inspect as _i  # noqa: E402
if "frames" in _i.signature(object_properties.inspect).parameters:
    s.export(OUT)
    for bid in s.model.bodies():
        kept = object_properties.inspect(s.model, bid, applied=s.applied, frames=s.frame_cache)
        new = object_properties.inspect(s.model, bid, applied=s.applied)
        assert kept["boards"] == new["boards"] and kept["summary"] == new["summary"], bid
    print("H811 inspect with kept snapshots equals a fresh one on every board", flush=True)
    for name, cache in (("fresh", None), ("kept", s.frame_cache)):
        timed(f"inspect every board, {name} snapshots",
              lambda: [object_properties.inspect(s.model, b, applied=s.applied, frames=cache) for b in s.model.bodies()])
