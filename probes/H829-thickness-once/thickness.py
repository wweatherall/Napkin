"""H829: every thickness change on a model, thicker and thinner, from Properties and by pushing either face, each undone after.
Runs in freecadcmd (run.sh): WORKER_DIR is the worker to run, CASE one of CASES, OUT where the documents go.
Each line of OUT is {"what", "status", "cpu", "builds", "objects"}; compare.py puts two of them side by side."""
import json
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["WORKER_DIR"])
HERE = Path(__file__).resolve().parent
NAPKIN = Path(os.environ.get("NAPKIN_ROOT") or HERE.parents[1])

import FreeCAD as App  # noqa: E402
from session import Session  # noqa: E402

os.environ.setdefault("COMPARE_ROOT", os.environ["WORKER_DIR"])
source = (NAPKIN / "probes/H495-compare-commits/dump.py").read_text().split("def wrap(")[0]
exec(compile(source, "dump.py", "exec"))        # value(), document()

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
DOWN = (0, 0, -1)


def rect(oid, at, size, normal=Z):
    return dict(id=oid, type="rect", plane=dict(origin=list(at), normal=list(normal)), size=list(size))


def face(bid, normal, point):
    return dict(body=bid, normal=list(normal), point=list(point))


def board(bid, at, size, thick):
    return [rect(f"r_{bid}", at, size), dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=thick, body=bid)]


def pull(oid, bid, normal, point, size, by, **more):
    return [dict(id=f"r_{oid}", type="rect", plane=dict(on=face(bid, normal, point)), size=list(size)),
            dict(id=oid, type="push_pull", target=dict(rect=f"r_{oid}"), distance=by, **more)]


def edge_cut(kind, oid, bid, size, *pairs):
    return dict({"radius": size} if kind == "fillet" else {"size": size}, id=oid, type=kind,
                targets=[dict(body=bid, a=list(a), b=list(b)) for a, b in pairs])


def hole(oid, bid, normal, at, depth=None):
    op = dict(id=oid, type="hole", face=face(bid, normal, at), center=list(at), diameter=4.0, cut_type="plain",
              depth_type="blind" if depth else "through")
    return dict(op, depth=depth) if depth else op


def stack():
    """The review's worst case: 20 pockets of their own (two depths by turns, so they don't share a sketch), 3 dress-ups."""
    ops = board("a", (0, 0, 0), (600, 300), 20.0)
    for i in range(20):
        ops += pull(f"p{i}", "a", Z, (20 + (i % 10) * 57, 40 + (i // 10) * 120, 20), (30, 60), -5.0 - i % 2)
    return ops + [edge_cut("fillet", "f1", "a", 3.0, ((0, 0, 20), (600, 0, 20))),
                  edge_cut("chamfer", "c1", "a", 3.0, ((0, 300, 20), (600, 300, 20))),
                  edge_cut("fillet", "f2", "a", 4.0, ((0, 0, 0), (0, 300, 0)))]


def both(dressed=True, piece=False):
    """A hole, a groove and a rounded edge on both faces, a drawing not yet pulled; `piece`: one pulled on top, with a pocket in it
    (pushing the board's face then adds a pull, H788)."""
    ops = board("a", (0, 0, 0), (300, 100), 20.0)
    ops += pull("g1", "a", Z, (0, 30, 20), (300, 8), -6.0) + pull("g2", "a", DOWN, (0, 60, 0), (300, 8), -5.0)
    if piece:
        ops += pull("k1", "a", Z, (200, 60, 20), (40, 30), 12.0) + pull("k2", "a", Z, (210, 65, 32), (20, 20), -4.0)
    ops += pull("q1", "a", DOWN, (30, 10, 0), (20, 15), -4.0) + pull("t1", "a", Z, (100, 60, 20), (20, 20), -20.0, through=True)
    if dressed:
        ops += [edge_cut("fillet", "f1", "a", 3.0, ((0, 0, 20), (300, 0, 20))),
                edge_cut("fillet", "f2", "a", 3.0, ((0, 100, 0), (300, 100, 0))),
                *([edge_cut("chamfer", "c1", "a", 2.0, ((200, 60, 32), (240, 60, 32)))] if piece else []),
                hole("h1", "a", Z, (60, 80, 20), 7.0), hole("h2", "a", DOWN, (60, 15, 0), 7.0), hole("h3", "a", Z, (160, 80, 20))]
    return ops + [dict(id="loose", type="rect", plane=dict(on=face("a", Z, (20, 50, 20))), size=[15, 8])]


def door():
    return [s["op"] for s in json.loads((NAPKIN / "tests/door/william-five-panel-door.json").read_text())["steps"]]


CASES = dict(stack=stack, both=both, plain=lambda: both(False), piece=lambda: both(piece=True), door=door)
rows = open(os.environ["OUT"], "w")
builds = [0]


class Watch:
    """Counts the steps FreeCAD builds."""

    def slotRecomputedObject(self, obj):
        builds[0] += obj.isDerivedFrom("PartDesign::Feature") and obj.TypeId != "PartDesign::Body"


def say(what, s, cpu, *, keep=True):
    last = s.status()[-1]
    rows.write(json.dumps(dict(what=what, status=[last["status"], last.get("message", "")], cpu=round(cpu, 1), builds=builds[0],
                               objects=document(s.doc) if keep else {})) + "\n")
    rows.flush()


def do(what, s, ops):
    builds[0], t0 = 0, time.process_time()
    s.sync(ops)
    say(what, s, (time.process_time() - t0) * 1000)


def faces_of(s, bid):
    """(normal, point) of each end of the board's first pull."""
    from feature_stack import board_shape_chain
    m = s.model
    body = m.definition(m.body(bid))
    pad = board_shape_chain(body)[0]
    n = m.board(m.body(bid)).definition_frame()[1].back().dir(pad.Profile[0].Placement.Rotation.multVec(App.Vector(0, 0, 1)))
    shape = m.world_shape(m.body(bid))
    found = []
    for way in (n, n * -1):
        flat = [f for f in shape.Faces if type(f.Surface).__name__ == "Plane" and f.normalAt(0, 0).dot(way) > 0.9999]
        far = max((f.Surface.Position.dot(way) for f in flat), default=0)
        for f in sorted((f for f in flat if CASE != "door" or abs(f.Surface.Position.dot(way) - far) < 1e-6), key=lambda f: -f.Area)[:1]:
            u0, u1, v0, v1 = f.ParameterRange
            spots = (f.valueAt(u0 + (u1 - u0) * i / 17, v0 + (v1 - v0) * j / 17) for i in range(1, 17) for j in range(1, 17))
            if p := next((p for p in spots if f.isInside(p, 1e-6, False)), None):
                found.append((list(way), list(p)))
    return pad, found


CASE = os.environ["CASE"]
ops = CASES[CASE]()
s = Session(None)
watch = Watch()
App.addDocumentObserver(watch)
if CASE == "door":
    for i in range(1, len(ops) + 1):
        do(f"step {i} {ops[i - 1]['type']}", s, ops[:i])
else:
    do("made", s, ops)
bad = [(e["id"], e.get("message")) for e in s.status() if e["status"] != "ok"]
print("CASE", CASE, len(ops), "actions, refused:", bad, flush=True)
from feature_stack import board_shape_chain  # noqa: E402
bids = [b for b, o in s.model.bodies().items() if getattr(o, "TypeId", "") == "PartDesign::Body" and board_shape_chain(s.model.definition(o))]
if os.environ.get("BIDS"):
    k, n = map(int, os.environ["BIDS"].split("/"))
    bids = bids[k::n]
for bid in bids:
    pad, ends = faces_of(s, bid)
    changes = [(f"Length {by:+g}", dict(type="property_edit", body=bid, object=pad.Name, property="Length", mode="value",
                                        value=str(pad.Length.Value + by), default_unit="mm")) for by in (4, -2)]
    changes += [(f"push {'top' if i == 0 else 'bottom'} {by:+g}", dict(type="resize_stock", distance=by, target=dict(face=face(bid, n, p))))
                for i, (n, p) in enumerate(ends) for by in (4, -2)]
    if os.environ.get("CHANGES"):
        k, n = map(int, os.environ["CHANGES"].split("/"))
        changes = changes[k::n]
    for name, op in changes:
        do(f"{bid[:4]} {name}", s, ops + [dict(op, id="change")])
        do(f"{bid[:4]} {name}, undone", s, ops)
rows.close()
os._exit(0)
