"""Chains, loops and lost faces through whole actions, on today's code: what follows, what lags, what jumps.
"late": something still moves when an unrelated board is nudged afterwards, so the action itself left it behind.
Run: python3 tools/freecad_probe.py probes/H818-follower/awkward.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa: F401
from session import Session
from object_properties import inspect

TIES = dict(between_faces=True, corner=False, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
            move_unties=True, property_edit_unties=True, move_snap_ties=False)
X, NX, Z = [1, 0, 0], [-1, 0, 0], [0, 0, 1]


def board(bid, x, y, z, w, h, t, ties=False):
    new = dict(id="n" + bid, type="new_board", target=dict(rect="r" + bid), distance=t, body=bid)
    if ties:
        new["ties"] = dict(TIES)
    return [dict(id="r" + bid, type="rect", plane=dict(normal=Z, origin=[x, y, z]), corner=[0, 0], size=[w, h]), new]


def cut(oid, bid, x, y, top, w, h, d):
    return [dict(id="r" + oid, type="rect", plane=dict(on=dict(body=bid, normal=Z, point=[x, y, top])), size=[w, h]),
            dict(id=oid, type="push_pull", target=dict(rect="r" + oid), distance=d)]


def push(oid, bid, n, p, d, **more):
    return dict(id=oid, type="push_pull", target=dict(face=dict(body=bid, normal=n, point=p)), distance=d, **more)


def resize(oid, bid, n, p, d):
    return dict(id=oid, type="resize_stock", target=dict(face=dict(body=bid, normal=n, point=p)), distance=d)


def move(oid, bid, v):
    return dict(id=oid, type="move", targets=[bid], vector=v)


def fit(oid, bid, target, axis, n, p, reverse=False, mode=0):
    return dict(id=oid, type="fit", body=bid, target_body=target, axis=axis, face=dict(normal=n, point=p), fit_mode=mode,
                reverse=reverse)


def boxes(s):
    out = {}
    for bid, obj in s.model.bodies().items():
        b = s.model.world_shape(obj).BoundBox
        out[bid] = [round(v, 2) + 0.0 for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)]
    return out


def cell(s, bid, path):
    for obj in inspect(s.model, bid, applied=s.applied)["objects"]:
        for f in obj["fields"]:
            if f["path"] == path:
                return obj["name"], f
    raise SystemExit(f"{bid} has no {path}: " + str([(o['name'], f['path']) for o in inspect(s.model, bid)['objects'] for f in o['fields']]))


def tape(s, oid, bid, path, a, b, along=X):
    name, _ = cell(s, bid, path)
    return dict(id=oid, type="property_edit", body=bid, object=name, property=path, mode="value", value="0",
                tape=dict(a=a, b=b, along=along))


import functools
print = functools.partial(print, flush=True)


ONLY = os.environ.get("CASES", "").split()      # CASES="23 24": only these


def run(title, ops, act, show=(), late=True):
    if ONLY and title.split()[0] not in ONLY:
        return None, ops
    s = Session(os.path.join(tempfile.mkdtemp(), "a.FCStd"), fresh=True)
    ops = list(ops) + board("far", 5000, 5000, 0, 10, 10, 10)
    s.sync(ops)
    for step in act[:-1]:                 # setup that needs names from the model
        ops.append(step(s) if callable(step) else step)
        s.sync(ops)
    bad = [f"{e['type']}: {e.get('message', '')}" for e in s.status() if e["status"] != "ok"]
    before = boxes(s)
    last = act[-1](s) if callable(act[-1]) else act[-1]
    ops += last if isinstance(last, list) else [last]
    s.sync(ops)
    st = s.status()[-1]
    now = boxes(s)
    print(f"\n## {title}", flush=True)
    if bad:
        print("  setup refused:", bad)
    print(f"  action: {st['status']} {st.get('message', '')}")
    for bid in show:
        print(f"  {bid}: {before.get(bid)} -> {now.get(bid)}")
    print("  ties:", [t["id"] for ts in s._collect_ties().values() for t in ts], "| broke:", [t["id"] for ts in s._broken_ties.values() for t in ts])
    if late:
        s.sync(ops + [move("nudge", "far", [0, 1, 0])])
        after = boxes(s)
        moved = {b: (now[b], after[b]) for b in now if b != "far" and now[b] != after.get(b)}
        print("  LATE:" if moved else "  settled:", moved or "nothing more moved")
    return s, ops


A = board("A", 0, 0, 0, 100, 600, 40)
B = board("B", 500, 0, 0, 100, 600, 40)
RAIL = board("R", 100, 200, 0, 400, 100, 40, ties=True)
run("1 rail between two stiles; the left stile's face cut away 30 back", A + B + RAIL, [cut("c", "A", 70, 0, 40, 30, 600, -40)], ["R"])
P = board("P", 300, 200, 0, 100, 100, 40)
PULL = [push("pp", "P", NX, [300, 250, 20], 200, to_face=dict(body="A", normal=X, point=[100, 250, 20]))]
notch = cut("w", "P", 380, 200, 40, 20, 40, -40)
run("2 a pull ending on the stile; that face cut away 30 back", A + P + notch + PULL, [cut("c", "A", 70, 0, 40, 30, 600, -40)], ["P"])
FIT = [fit("f", "P", "A", 0, X, [100, 250, 20], reverse=True)]
run("3 a fit on the stile; that face cut away 30 back", A + P + FIT, [cut("c", "A", 70, 0, 40, 30, 600, -40)], ["P"])
s, ops = run("4 Untie on a fit, as the right-click menu sends it", A + P + FIT, [dict(id="u", type="untie", body="P", tie="fit:P:0:1")], ["P"], late=False)
s, ops = run("5 Untie on a tied pull, as the menu sends it", A + P + notch + PULL, [dict(id="u", type="untie", body="P", tie="pocket:P:pp")], ["P"], late=False)
run("6 a loop: the rail is tied to the stile, now fit the stile to the rail", A + B + RAIL,
    [fit("f", "A", "R", 0, NX, [100, 250, 20]), move("m", "B", [50, 0, 0])], ["A", "R", "B"])
W = board("W", -300, 0, 0, 50, 600, 40) + cut("wc", "W", -300, 0, 40, 20, 100, -40)
run("8 a tape sets the stile's Width; a rail is tied to that stile", A + B + RAIL + board("M", 0, 800, 0, 100, 50, 40),
    [lambda s: tape(s, "t", "A", "Constraints.Length", dict(point=[0, 800, 0], body="M"), dict(point=[100, 800, 0], body="M")),
     resize("g", "M", X, [100, 825, 20], 35)], ["A", "R"])
run("9 a tape sets the stile's Width; a fit follows that stile", A + P + FIT + board("M", 0, 800, 0, 100, 50, 40),
    [lambda s: tape(s, "t", "A", "Constraints.Length", dict(point=[0, 800, 0], body="M"), dict(point=[100, 800, 0], body="M")),
     resize("g", "M", X, [100, 825, 20], 35)], ["A", "P"])
T2 = board("T", 0, 0, 0, 100, 250, 40) + cut("tc", "T", 0, 0, 40, 40, 60, -40)
ARM = [push("pp", "P", NX, [300, 250, 20], 200, to_face=dict(body="T", normal=X, point=[100, 225, 20]))]
run("10 a chain of kinds: rail tied to the end of a pull, the pull tied to a notched stile; the stile moves",
    T2 + P + notch + ARM + board("Q", -200, 250, 0, 300, 50, 40, ties=True), [move("m", "T", [-30, 0, 0])], ["T", "P", "Q"])
run("11 a housing cut in the stile just where the tied rail ends (30 deep, taller than the rail)", A + B + RAIL,
    [cut("c", "A", 70, 150, 40, 30, 200, -40)], ["R"])
run("12 the same housing, but a fit", A + P + FIT, [cut("c", "A", 70, 150, 40, 30, 200, -40)], ["P"])
run("13 no room: the right stile moved past the left one", A + B + RAIL, [move("m", "B", [-450, 0, 0])], ["R", "B"])
run("14 no room, but a fit", A + P + FIT, [move("m", "A", [350, 0, 0])], ["A", "P"])
MIR = [dict(id="mi", type="mirror", targets=["A"], plane=dict(point=[300, 0, 0], normal=X), new_ids=["A2"], group="G1")]
run("15 a rail between a stile and its mirrored copy; the stile's inner face pushed 20", A + MIR + RAIL,
    [resize("g", "A", X, [100, 300, 20], 20)], ["A", "A2", "R"])
COPY = [dict(id="cp", type="move", targets=["R"], vector=[0, 150, 0], copy=True, count=2, new_ids=["R2", "R3"])]
run("16 the tied rail copied twice up the stile; the stile moves", A + B + RAIL + COPY, [move("m", "A", [-20, 0, 0])], ["R", "R2", "R3"])
s, ops = run("17 undo: back one step after case 1", A + B + RAIL, [cut("c", "A", 70, 0, 40, 30, 600, -40)], ["R"], late=False)
if s is not None:
    s.sync(A + B + RAIL)
    print("  after undo:", boxes(s)["R"], [t["id"] for ts in s._collect_ties().values() for t in ts])
run("18 a stile turned a quarter about its own corner", A + B + RAIL, [dict(id="t", type="rotate", targets=["A"], centre=[0, 0, 0], axis=Z, angle=90)], ["R"])
run("19 stile and rail turned together", A + B + RAIL, [dict(id="t", type="rotate", targets=["A", "B", "R"], centre=[0, 0, 0], axis=Z, angle=90)], ["R"])
run("20 a trim takes the end of the stile the rail stands on", board("A", 0, 0, 0, 100, 600, 40) + B + RAIL + board("K", 80, -50, -10, 60, 700, 60),
    [dict(id="tr", type="solid", kind="trim", targets=["K", "A"], cutters=1, follow=True)], ["A", "R"])
run("21 both moved by the same amount, one pick", A + B + RAIL, [dict(id="m", type="move", targets=["A", "B"], vector=[10, 0, 0])], ["R"])
run("22 a tape between two tied rails sets a third board; the stile moves", A + B + RAIL + board("S", 100, 400, 0, 400, 100, 40, ties=True) + board("M", 0, 800, 0, 100, 50, 40),
    [lambda s: tape(s, "t", "M", "Constraints.Length", dict(point=[500, 300, 0], body="R"), dict(point=[100, 400, 0], body="S")),
     move("m", "A", [-40, 0, 0])], ["R", "S", "M"])
PIN = [("P1", 0, 0, 400, 100), ("P2", 400, 0, 100, 400), ("P3", 100, 400, 400, 100), ("P4", 0, 100, 100, 400)]
def pin(ties):
    return [o for b, x, y, w, h in PIN for o in board(b, x, y, 0, w, h, 40, ties=ties)]
run("23 a pinwheel frame, each end tied to the next board as drawn; P2 moves 50 out", pin(True), [move("m", "P2", [50, 0, 0])], ["P1", "P2", "P3", "P4"])
Y, NY = [0, 1, 0], [0, -1, 0]
run("24 the same pinwheel by four fits; P2 moves 50 out", pin(False),
    [fit("f1", "P1", "P2", 0, NX, [400, 50, 20]), fit("f2", "P2", "P3", 1, NY, [450, 400, 20]),
     fit("f3", "P3", "P4", 0, X, [100, 450, 20], reverse=True), fit("f4", "P4", "P1", 1, Y, [50, 100, 20], reverse=True),
     move("m", "P2", [50, 0, 0])], ["P1", "P2", "P3", "P4"])
run("25 a groove right across the stile, through the face the rail ends on", A + B + RAIL, [cut("c", "A", 0, 240, 40, 100, 20, -20)], ["R"])
run("26 Untie on a tape, as the menu sends it", A + B + board("M", 0, 800, 0, 100, 50, 40),
    [lambda s: tape(s, "t", "M", "Constraints.Length", dict(point=[100, 300, 0], body="A"), dict(point=[500, 300, 0], body="B")),
     lambda s: dict(id="u", type="untie", body="M", tie=[t["id"] for t in s._collect_ties()["M"]][0])], ["M"])
run("27 copying a tied rail twice: do its ties go, and is it said?", A + B + RAIL, COPY, ["R", "R2", "R3"])
run("28 copying it once, linked", A + B + RAIL, [dict(id="cp", type="move", targets=["R"], vector=[0, 150, 0], copy=True, new_ids=["R2"])], ["R", "R2"])
run("29 that linked copy there; the stile's face pushed 20", A + B + RAIL + [dict(id="cp", type="move", targets=["R"], vector=[0, 150, 0], copy=True, new_ids=["R2"])],
    [resize("g", "A", X, [100, 300, 20], 20)], ["R", "R2"])
sys.stdout.flush()
os._exit(0)
