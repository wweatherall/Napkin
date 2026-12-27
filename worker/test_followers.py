"""What follows what, as it is today (H825, docs/proposals/follower.md step 0): Untie on every kind of link, the name each
link goes by, and the answers of the design's cases ("Trying to break it") and of its table of edits to a followed face.
Where today's answer is wrong the check is a `known_wrong`: it passes while the app still gives the wrong answer, and
fails once it changes, so the step that puts it right changes it here on purpose. "Right" is the design's answer,
including I155 (a rip or trim that cuts the followed face away lets every follower go).

  python3 tools/freecad_probe.py worker/test_followers.py        (TESTDIR=<folder> for its files)"""
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from object_properties import inspect
from session import Session

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-followers-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)

TIES = dict(between_faces=True, corner=False, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
            move_unties=True, property_edit_unties=True, move_snap_ties=False)
X, NX, Y, NY, Z, NZ = [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]


# ---------- actions ----------
def face(bid, n, p):
    return dict(body=bid, normal=n, point=p)


def board(bid, x, y, z, w, h, t, ties=False):
    new = dict(id="n" + bid, type="new_board", target=dict(rect="r" + bid), distance=t, body=bid)
    if ties:
        new["ties"] = dict(TIES)
    return [dict(id="r" + bid, type="rect", plane=dict(normal=Z, origin=[x, y, z]), corner=[0, 0], size=[w, h]), new]


def cut(oid, bid, x, y, top, w, h, d, **more):
    return [dict(id="r" + oid, type="rect", plane=dict(on=face(bid, Z, [x, y, top])), size=[w, h]),
            dict(id=oid, type="push_pull", target=dict(rect="r" + oid), distance=d, **more)]


def push(oid, bid, n, p, d, kind="push_pull", **more):
    return dict(id=oid, type=kind, target=dict(face=face(bid, n, p)), distance=d, **more)


def resize(oid, bid, n, p, d):
    return push(oid, bid, n, p, d, "resize_stock")


def move(oid, bids, v, **more):
    return dict(id=oid, type="move", targets=[bids] if isinstance(bids, str) else bids, vector=v, **more)


def turn(oid, bids, centre):
    return dict(id=oid, type="rotate", targets=bids, centre=centre, axis=Z, angle=90)


def trim(cutter, trimmed):
    return dict(id="trim", type="solid", kind="trim", targets=[cutter, trimmed], cutters=1, follow=True)


def fit(oid, bid, target, axis, n, p, reverse=False, mode=0):
    return dict(id=oid, type="fit", body=bid, target_body=target, axis=axis, face=dict(normal=n, point=p), fit_mode=mode,
                reverse=reverse)


def tape(bid, a, b, path="Constraints.Length", along=X):
    """A tape set into one of a board's values, once the model is there to name it. `a`, `b`: (board, point)."""
    def action(s):
        name = next(o["name"] for o in inspect(s.model, bid, applied=s.applied)["objects"]
                    if any(f["path"] == path for f in o["fields"]))
        return dict(id="tape", type="property_edit", body=bid, object=name, property=path, mode="value", value="0",
                    tape=dict(a=dict(point=a[1], body=a[0]), b=dict(point=b[1], body=b[0]), along=along))
    return action


# ---------- reading the model ----------
def boxes(s):
    out = {}
    for bid, obj in s.model.bodies().items():
        b = s.model.world_shape(obj).BoundBox
        out[bid] = [round(v, 2) + 0.0 for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)]
    return out


def solids(s):
    """Where every board is, and how much wood is in it."""
    volumes = {bid: s.model.world_shape(obj).Volume for bid, obj in s.model.bodies().items()}
    return {bid: (box, round(volumes[bid], 2)) for bid, box in boxes(s).items()}


def ties_of(s, bid):
    return s._collect_ties().get(bid, [])


def refused(s):
    return [f"{e['type']}: {e.get('message', '')}" for e in s.status() if e["status"] != "ok"]


count = [0]


def start(ops, name="followers"):
    """A new model with these actions (one may be a function of the session): (session, the actions)."""
    count[0] += 1
    s, done = Session(os.path.join(tmp, f"{name}-{count[0]}.FCStd"), fresh=True), []
    for op in ops:
        if callable(op):
            s.sync(done)
            op = op(s)
        done.append(op)
    s.sync(done)
    return s, done


def play(ops, last):
    """The last action on a model, then a nudge to a board nothing follows. `late`: what only moved at the nudge."""
    s, ops = start([*ops, *board("far", 5000, 5000, 0, 10, 10, 10)])
    setup, before = refused(s), boxes(s)
    ops = ops + (last if isinstance(last, list) else [last])
    s.sync(ops)
    out = NS(setup=setup, before=before, now=boxes(s), refused=refused(s)[len(setup):],
             ties=[t["id"] for ts in s._collect_ties().values() for t in ts],
             broke=[t["id"] for ts in s._broken_ties.values() for t in ts])
    s.sync(ops + [move("nudge", "far", [0, 1, 0])])
    after = boxes(s)
    out.late = {b: after[b] for b in out.now if b != "far" and out.now[b] != after.get(b)}
    s.close()
    return out


def known_wrong(name, got, today, right):
    """Today's answer is wrong and known to be: the check holds it there until a step changes it on purpose."""
    check(f"known wrong: {name}", got == today,
          f"today it was {today}, now {got}" + (": it is right now, so make this an ordinary check" if got == right else ""))


# ---------- Untie, every kind ----------
A, B = board("A", 0, 0, 0, 100, 600, 40), board("B", 500, 0, 0, 100, 600, 40)
RAIL = board("R", 100, 200, 0, 400, 100, 40, ties=True)
P = board("P", 300, 200, 0, 100, 100, 40)
M = board("M", 0, 800, 0, 100, 50, 40)
NOTCH = cut("w", "P", 380, 200, 40, 20, 40, -40)
FIT = [fit("f", "P", "A", 0, X, [100, 250, 20], reverse=True)]
TO_A = face("A", X, [100, 250, 20])
PULL = NOTCH + [push("pp", "P", NX, [300, 250, 20], 200, to_face=TO_A)]
HALF = NOTCH + [push("pp", "P", NX, [300, 250, 20], 100, to_face=dict(TO_A, factor=0.5))]
FLOOR = cut("c1", "A", 10, 10, 40, 30, 30, -10) + [
    dict(id="rc2", type="rect", plane=dict(on=face("A", Z, [60, 60, 40])), corner=[-35, -35], size=[60, 60]),
    dict(id="c2", type="push_pull", target=dict(rect="rc2"), distance=-10, to_face=dict(normal=Z, point=[20, 20, 30]))]
RIDER = [dict(id="rq", type="rect", plane=dict(on=face("A", Z, [10, 10, 40])), size=[50, 60]),
         dict(id="nq", type="new_board", target=dict(rect="rq"), distance=15, body="Q", support="A", ties=dict(TIES))]
BALL = [dict(id="bs", type="revolve", kind="sphere", center=[50, 100, 55], diameter=30, normal=Z, body="S", support="A", ties=dict(TIES))]
CUTTER = board("K", 80, -50, -10, 60, 700, 60)
# a stile and a rail with moulding along both inside edges, mitred at the corner (H730)
FRAME = board("st", 0, 0, 0, 80, 20, 400) + board("ra", 80, 0, 340, 200, 20, 60) + [
    dict(id="m1", type="chamfer", size=10, targets=[dict(body="st", a=[80, 0, 0], b=[80, 0, 400])],
         stop_end_face=face("ra", NZ, [180, 10, 340])),
    dict(id="m2", type="chamfer", size=10, targets=[dict(body="ra", a=[80, 0, 340], b=[280, 0, 340])],
         stop_start_face=face("st", X, [80, 10, 200]))]
AWAY = move("mv", "A", [-10, 0, 0])
deeper = lambda s: dict(id="mv", type="property_edit", body="A", property="Length", value="15 mm", mode="value",
                        object=next(o.Name for o in s.doc.Objects
                                    if getattr(o, "SSOp", "") == "c1" and o.TypeId == "PartDesign::Pocket"))
# kind: (the model, the board that follows, what the thing it follows does next, the name in the menu)
UNTIE = {
    "a fit": (A + P + FIT, "P", AWAY, ["A"]),
    "a fit under a later cut": (A + P + FIT + cut("lc", "P", 380, 200, 40, 20, 40, -40), "P", AWAY, ["A"]),
    "a board tie at each end": (A + B + RAIL, "R", AWAY, ["A", "B"]),
    "a pull to a face": (A + P + PULL, "P", AWAY, ["A"]),
    "a pull half way to a face": (A + P + HALF, "P", AWAY, ["A"]),
    "a cut to another cut's floor": (A + FLOOR, "A", deeper, ["the floor of Rectangle cut"]),
    "a moulding's stop": (FRAME, "st", move("mv", "ra", [0, 0, -10]), ["ra"]),
    "a moulding's stop, the mitred corner in the other board": (FRAME, "ra", move("mv", "st", [10, 0, 0]), ["st"]),
    "a tape": (A + B + M + [tape("M", ("A", [100, 300, 0]), ("B", [500, 300, 0]))], "M", AWAY, ["the tape, A to B"]),
    "a trim": (A + CUTTER + [trim("K", "A")], "A", move("mv", "K", [-10, 0, 0]), ["K"]),
    "a piece drawn on a face": (A + RIDER, "Q", AWAY, ["A"]),
    "a ball on a board": (A + BALL, "S", AWAY, ["A"]),
}
for kind, (ops, bid, then, names) in UNTIE.items():
    s, ops = start(ops, "untie")
    path, ties, was = s.path, ties_of(s, bid), solids(s)
    ids = [t["id"] for t in ties]
    check(f"{kind}: it is tied, by name", not refused(s) and [t.get("label") for t in ties] == names,
          (refused(s), [(t["id"], t.get("label")) for t in ties]))
    if callable(then):
        then = then(s)
    s.sync(ops + [then])
    followed = solids(s)[bid] != was[bid]
    s.sync(ops)
    untied = ops + [dict(id=f"ut{i}", type="untie", body=bid, tie=tid) for i, tid in enumerate(ids)]
    s.sync(untied)
    check(f"{kind}: Untie lets go and nothing moves", ids and not refused(s) and not ties_of(s, bid) and solids(s) == was,
          (refused(s), ties_of(s, bid), was, solids(s)))
    check(f"{kind}: the window is told which let go", [t["id"] for t in s._broken_ties.get(bid, [])] == ids, s._broken_ties)
    s.sync(untied + [then])
    if kind != "a cut to another cut's floor":
        check(f"{kind}: it followed, and once untied it doesn't", followed and not refused(s) and solids(s)[bid] == was[bid],
              (followed, refused(s), was[bid], solids(s)[bid]))
    else:      # both cuts are in one board: the untied one stays 10 deep, so only the first cut's own part deepens
        depth = [o.Length.Value for o in s.doc.Objects if getattr(o, "SSOp", "") == "c2" and o.TypeId == "PartDesign::Pocket"]
        check(f"{kind}: it followed, and once untied it doesn't", followed and not refused(s) and depth == [10.0], depth)
    s.sync(ops)
    check(f"{kind}: undo ties it again", [t["id"] for t in ties_of(s, bid)] == ids and solids(s) == was, ties_of(s, bid))
    s.sync(untied)
    s.save(tempfile.mkdtemp(dir=tmp))
    s.close()
    s = Session(path)
    check(f"{kind}: still untied, and in place, when reopened", not ties_of(s, bid) and solids(s) == was,
          (ties_of(s, bid), solids(s)))
    s.close()

s, ops = start(A + B + P + NOTCH + [push("pp", "P", NX, [300, 250, 20], 200, to_face=TO_A),
                                    tape("P", ("A", [0, 0, 0]), ("A", [0, 100, 0]), "Constraints.Width", Y)])
before, kinds = solids(s), sorted(t["kind"] for t in ties_of(s, "P"))
s.sync(ops + [dict(id="ut", type="untie", body="P")])
check("Untie with no tie named takes every kind off", kinds == ["pad_face", "tape"] and not refused(s)
      and not ties_of(s, "P") and solids(s) == before, (kinds, refused(s), ties_of(s, "P"), before, solids(s)))
s.sync(ops + [dict(id="ut", type="untie", body="B")])
check("Untie on a board that follows nothing is refused, by its name", refused(s) == ["untie: B isn't tied to anything"],
      refused(s))
s.close()

long = "b7_0123456789abcdef0123456789abcdef"
s, _ = start(board(long, 0, 0, 0, 100, 600, 40) + P + [fit("f", "P", long, 0, X, [100, 250, 20], reverse=True)])
label = ties_of(s, "P")[0].get("label", "")
check("a board nobody named still has a name in the menu, not its ID", label and long not in label, label)
s.close()

# ---------- the design's cases ("Trying to break it") ----------
RIP = cut("c", "A", 70, 0, 40, 30, 600, -40)              # 30 off the followed side, end to end
HOUSING = cut("c", "A", 70, 150, 40, 30, 200, -40)        # where the rail ends, taller than the rail
ends = lambda got, bid, axis=0: got.now[bid][2 * axis:2 * axis + 2]
clean = lambda got: not got.setup and not got.refused

got = play(A + B + RAIL, [fit("f", "A", "R", 0, NX, [100, 250, 20])])
check("1. a rail tied to the stile, then the stile fitted to that rail: refused, naming both",
      got.refused == ["fit: A can't follow R: R already follows A"], got.refused)

got = play(A + P + FIT, [fit("f2", "A", "P", 0, NX, [100, 250, 20])])
check("1b. a two-board fit loop is refused, naming both",
      got.refused == ["fit: A can't follow P: P already follows A"], got.refused)

PIN = [("P1", 0, 0, 400, 100), ("P2", 400, 0, 100, 400), ("P3", 100, 400, 400, 100), ("P4", 0, 100, 100, 400)]
pinwheel = lambda ties: [o for b, x, y, w, h in PIN for o in board(b, x, y, 0, w, h, 40, ties=ties)]
PIN_FITS = [
    fit("f1", "P1", "P2", 0, NX, [400, 50, 20]), fit("f2", "P2", "P3", 1, NY, [450, 400, 20]),
    fit("f3", "P3", "P4", 0, X, [100, 450, 20], reverse=True), fit("f4", "P4", "P1", 1, Y, [50, 100, 20], reverse=True)]
got = play(pinwheel(False) + PIN_FITS[:-1], PIN_FITS[-1])
check("2. a pinwheel by four fits: the fourth is allowed, by side", clean(got) and len(got.ties) == 4, vars(got))
got = play(pinwheel(False) + PIN_FITS, move("m", "P1", [0, -30, 0]))
check("2b. moving a board in the four-fit pinwheel carries its neighbour cleanly",
      clean(got) and ends(got, "P4", 1) == [70, 500] and not got.late, vars(got))
got = play(pinwheel(True), move("m", "P2", [50, 0, 0]))
check("3. a pinwheel drawn with ties: the board moved lets go of the one it left, the others stay",
      clean(got) and got.broke == ["tie:P2:0:-1"] and got.ties == ["tie:P3:1:-1", "tie:P4:0:1", "tie:P4:1:-1"]
      and all(got.now[b] == got.before[b] for b in ("P1", "P3", "P4")), vars(got))

WIDTH = [tape("A", ("M", [0, 800, 0]), ("M", [100, 800, 0]))]
WIDER = resize("g", "M", X, [100, 825, 20], 35)
got = play(A + B + RAIL + M + WIDTH, WIDER)
check("4. a tape widens the stile: the rail tied to it follows at once", clean(got) and ends(got, "R") == [135, 500]
      and not got.late, vars(got))
got = play(A + P + FIT + M + WIDTH, WIDER)
check("4. a tape widens the stile: a board fitted to it follows at once", clean(got) and ends(got, "P") == [135, 400]
      and not got.late, vars(got))
ARM = board("T", 0, 0, 0, 100, 250, 40) + cut("tc", "T", 0, 0, 40, 40, 60, -40) + P + NOTCH + [
    push("pp", "P", NX, [300, 250, 20], 200, to_face=face("T", X, [100, 225, 20]))]
got = play(ARM + board("Q", -200, 250, 0, 300, 50, 40, ties=True), move("m", "T", [-30, 0, 0]))
check("5. a rail tied to the end of a pull that is tied to a stile follows at once",
      clean(got) and ends(got, "P") == [70, 400] and ends(got, "Q") == [-200, 70] and not got.late, vars(got))
got = play(A + B + RAIL, HOUSING)
check("6. a housing cut where a tied rail ends: it stays", clean(got) and ends(got, "R") == [100, 500]
      and len(got.ties) == 2, vars(got))
got = play(A + P + FIT, HOUSING)
check("6. a housing cut where a fitted board ends: it stays", clean(got) and ends(got, "P") == [100, 400]
      and got.ties == ["fit:P:0:1"], vars(got))
got = play(A + B + RAIL + board("S", 100, 400, 0, 400, 100, 40, ties=True) + M + [
    tape("M", ("R", [500, 300, 0]), ("S", [100, 400, 0]))], move("m", "A", [-40, 0, 0]))
check("7. a tape between two tied rails sets a third board at once", clean(got) and not got.late and ends(got, "R") == [60, 500]
      and ends(got, "S") == [60, 500] and ends(got, "M") == [0, 440], vars(got))
got = play(A + B + RAIL, move("m", "B", [-450, 0, 0]))
check("8. no room left for a tied rail: it lets go and the move goes ahead (H714, H827)",
      clean(got) and ends(got, "R") == [100, 500] and sorted(got.broke) == ["tie:R:0:-1", "tie:R:0:1"], vars(got))
got = play(A + B + RAIL, [fit("f", "A", "R", 0, NX, [100, 250, 20])])
check("12. an action that is refused changes nothing", bool(got.refused) and got.now == got.before
      and len(got.ties) == 2 and not got.broke and not got.late, vars(got))
got = play(A + P + FIT, move("m", "A", [350, 0, 0]))
check("8. no room left for a fitted board: it lets go", clean(got) and ends(got, "P") == [100, 400]
      and got.broke == ["fit:P:0:1"], vars(got))
MIRROR = [dict(id="mi", type="mirror", targets=["A"], plane=dict(point=[300, 0, 0], normal=X), new_ids=["A2"], group="G1")]
got = play(A + MIRROR + RAIL, resize("g", "A", X, [100, 300, 20], 20))
check("9. a rail between a stile and its mirrored copy follows both", clean(got) and not got.late
      and ends(got, "R") == [120, 480], vars(got))
COPIES = move("cp", "R", [0, 150, 0], copy=True, count=2, new_ids=["R2", "R3"])
ONE_COPY = move("cp", "R", [0, 150, 0], copy=True, new_ids=["R2"])
for name, copy in (("a row of two copies", COPIES), ("one linked copy", ONE_COPY)):
    got = play(A + B + RAIL, copy)
    known_wrong(f"10. {name} of a tied rail: the rail itself lets go of both stiles", (sorted(got.broke), got.ties),
                (["tie:R:0:-1", "tie:R:0:1"], []), ([], ["tie:R:0:-1", "tie:R:0:1"]))
got = play(A + B + RAIL + [ONE_COPY], resize("g", "A", X, [100, 300, 20], 20))
known_wrong("10. the stile pushed out after that: neither rail follows", (ends(got, "R"), ends(got, "R2")),
            ([100, 500], [100, 500]), ([120, 500], [120, 500]))
s, ops = start(A + B + RAIL)
was = (solids(s), [t["id"] for t in ties_of(s, "R")])
s.sync(ops + RIP)
rip_let_go = [t["id"] for t in ties_of(s, "R")] == ["tie:R:0:1"] and boxes(s)["R"][:2] == [100, 500]
s.sync(ops)
check("11. undo after a rip puts the rail and its ties back",
      rip_let_go and (solids(s), [t["id"] for t in ties_of(s, "R")]) == was, (rip_let_go, was))
s.close()
got = play(A + B + RAIL, turn("t", ["A"], [0, 0, 0]))
check("13. a stile turned a quarter on its own: the rail lets go of it, and keeps the other", clean(got)
      and ends(got, "R") == [100, 500] and got.broke == ["tie:R:0:-1"] and got.ties == ["tie:R:0:1"], vars(got))
got = play(A + P + FIT, turn("t", ["A"], [0, 0, 0]))
check("13. the same with a fitted board: the turn is refused, and says what to do (G10, probes/H370-rotate-fit)",
      len(got.refused) == 1 and "detach the fit first" in got.refused[0] and got.now == got.before, vars(got))
got = play(A + B + RAIL, turn("t", ["A", "B", "R"], [0, 0, 0]))
check("14. stiles and rail turned together stay tied", clean(got) and got.now["R"] == [-300, -200, 100, 500, 0, 40]
      and len(got.ties) == 2 and not got.broke, vars(got))
got = play(A + B + RAIL, move("m", ["A", "B"], [10, 0, 0]))
check("15. both stiles moved in one pick carry the rail", clean(got) and ends(got, "R") == [110, 510] and len(got.ties) == 2,
      vars(got))
got = play(A + B + RAIL + CUTTER, trim("K", "A"))
check("16. a trim takes 20 off the edge a rail stands on: the rail keeps its length and lets go (I155)",
      clean(got) and ends(got, "R") == [100, 500] and got.broke == ["tie:R:0:-1"], vars(got))
got = play(A + B + RAIL, cut("c", "A", 0, 240, 40, 100, 20, -20))
check("17. a groove right across the stile, through the face the rail ends on: it stays", clean(got)
      and ends(got, "R") == [100, 500] and len(got.ties) == 2, vars(got))
TWIN = A + [move("cp", "A", [500, 0, 0], copy=True, new_ids=["B"])] + RAIL
got = play(TWIN + [dict(id="mu", type="make_unique", targets=["B"])], move("m", "B", [30, 0, 0]))
check("18. a linked stile made unique: the rail tied to it still follows", clean(got) and ends(got, "R") == [100, 530]
      and len(got.ties) == 2, vars(got))
edge = lambda z: dict(body="A", a=[100, 0, z], b=[100, 600, z])
got = play(A + B + RAIL, dict(id="fl", type="fillet", radius=5, targets=[edge(40)]))
check("19. a small round on the followed edge: the rail stays", clean(got) and ends(got, "R") == [100, 500]
      and len(got.ties) == 2, vars(got))
got = play(A + B + RAIL, dict(id="ch", type="chamfer", kind="point", targets=[edge(40)]))
check("19. a chamfer that takes the followed face off whole: the rail lets go and keeps its length",
      clean(got) and ends(got, "R") == [100, 500] and got.broke == ["tie:R:0:-1"], vars(got))

# ---------- one edit to a stile, four followers of its right face ----------
# T stands at x 0..100, and four boards end on its right face (x = 100, looking +x): a drawn tie, a fit, a pull and a
# moulding's stop. Each edit is a whole action. A number is where that end is afterwards, None that it let go.
def faces_of_t():
    chamfer = dict(id="sm", type="chamfer", size=2, targets=[dict(body="S", a=[0, 250, 10], b=[500, 250, 10])],
                   stop_start_face=face("T", X, [100, 300, 20]))
    return (board("T", 0, 0, 0, 100, 600, 40) + board("R", 100, 200, 0, 400, 100, 40, ties=True)
            + board("F", 300, 200, 0, 200, 100, 40) + [fit("ff", "F", "T", 0, X, [100, 250, 20], reverse=True)]
            + board("L", 300, 200, 0, 200, 100, 40) + cut("lw", "L", 480, 200, 40, 20, 40, -40)
            + [push("lp", "L", NX, [300, 250, 20], 200, to_face=face("T", X, [100, 250, 20]))]
            + board("S", 0, 250, 10, 500, 50, 40) + [chamfer])


def answers(first, then):
    turned = any(op["type"] == "rotate" for op in then)      # a turn is refused while a fit hangs on the board (case 13)
    s, ops = start([op for op in faces_of_t() if not (turned and op["type"] == "fit")] + first)
    setup = refused(s)
    s.sync(ops + then)
    bad = setup + refused(s)
    now, live = boxes(s), {t["id"].split(":")[0] + ":" + b: t for b, ts in s._collect_ties().items() for t in ts}
    out = [now["R"][0] if any(t["id"] == "tie:R:0:-1" for t in ties_of(s, "R")) else None,
           now["F"][0] if "fit:F" in live else None, now["L"][0] if "pocket:L" in live else None,
           live["stop:S"]["point"][0] if "stop:S" in live else None]
    s.close()
    return bad, out


on_t = lambda oid, x, y, w, h, d: cut(oid, "T", x, y, 40, w, h, d)
SIDE = [100, 250, 20]
# 30 off the followed side and the far half off its length, by one L-shaped cut
corners = [[70, 0, 40], [100, 0, 40], [100, 600, 40], [0, 600, 40], [0, 300, 40], [70, 300, 40]]
L_CUT = [dict(id=f"l{i}", type="line", plane=dict(on=face("T", Z, a)), end=b)
         for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1]))]
L_CUT[-1]["outline"] = corners
L_CUT.append(dict(id="d", type="push_pull", target=dict(rect="l5"), distance=-40, through=True))
# edit: (actions before it, the edit, the right answer, today's for the tie, the fit, the pull and the stop)
EDITS = {
    "T moved 30": ([], [move("m", "T", [30, 0, 0])], 130, [130] * 4),
    "the followed face pushed 20": ([], [resize("p", "T", X, SIDE, 20)], 120, [120] * 4),
    "the far face pushed 20": ([], [resize("p", "T", NX, [0, 300, 20], 20)], 100, [100] * 4),
    "a mortise cut in it": ([], on_t("c", 90, 220, 10, 40, -10), 100, [100] * 4),
    "ripped 30 narrower with a cut": ([], on_t("c", 70, 0, 30, 600, -40), None, [None] * 4),
    "a rebate, half the thickness and 30 back": ([], on_t("c", 70, 0, 30, 600, -20), 100, [100] * 4),
    "a housing where they end": ([], on_t("c", 70, 150, 30, 200, -40), 100, [100] * 4),
    "a rebate there, T moved 30": (on_t("c", 70, 0, 30, 600, -20), [move("m", "T", [30, 0, 0])], 130, [130] * 4),
    "a groove behind it": ([], on_t("c", 40, 0, 20, 600, -20), 100, [100] * 4),
    "a groove there, the face pushed 0.5": (
        on_t("c", 40, 0, 20, 600, -20), [push("p", "T", X, SIDE, 0.5)], 100.5, [100.5] * 4),
    "a groove there, the face's strip cut away": (
        on_t("c", 40, 0, 20, 600, -20), on_t("d", 60, 0, 40, 600, -40), None, [None] * 4),
    "a notched T, the face pushed 20": (
        on_t("c", 0, 0, 50, 100, -40), [push("p", "T", X, SIDE, 20)], 120, [120] * 4),
    "a notched T, the face pushed in 15": (
        on_t("c", 0, 0, 50, 100, -40), [push("p", "T", X, SIDE, -15)], 85, [85] * 4),
    "T turned a quarter": ([], [turn("t", ["T"], [100, 0, 0])], None, [None] * 4),
    "a trim takes 20 off that side": (CUTTER, [trim("K", "T")], None, [None] * 4),
    "ripped, and half of it cut off, at once": ([], L_CUT, None, [None] * 4),
    "T deleted": ([], [dict(id="x", type="delete", targets=["T"])], None, [None] * 4),
}
for name, (first, then, right, today) in EDITS.items():
    bad, got = answers(first, then)
    check(f"{name}: the edit is made", not bad, bad)
    for kind, now, was in zip(("a tie", "a fit", "a pull", "a stop"), got, today):
        if was == right:
            check(f"{name}: {kind} " + ("lets go" if right is None else f"ends at {right}"), now == right, now)
        else:
            known_wrong(f"{name}: {kind}", now, was, right)

# A piece drawn on T's right face (a rider) uses the same finder when its face is renamed, pushed or cut away.
SIDE_RIDER = (board("T", 0, 0, 0, 100, 600, 40)
              + [dict(id="rq", type="rect", plane=dict(on=face("T", X, SIDE)), size=[50, 20]),
                 dict(id="nq", type="new_board", target=dict(rect="rq"), distance=30, body="Q", support="T",
                      ties=dict(TIES))])
for label, first, then, want_x, tied in (
    ("ripped 30 narrower", [], on_t("c", 70, 0, 30, 600, -40), [100, 130], False),
    ("chamfer takes face off", [], [dict(id="ch", type="chamfer", kind="point",
                                         targets=[dict(body="T", a=[100, 0, 40], b=[100, 600, 40])])], [100, 130], False),
    ("notched T pushed out 20", on_t("n", 0, 0, 50, 100, -40), [push("p", "T", X, SIDE, 20)], [120, 150], True),
    ("notched T pushed in 15", on_t("n", 0, 0, 50, 100, -40), [push("p", "T", X, SIDE, -15)], [85, 115], True),
):
    got = play(SIDE_RIDER + first, then)
    check(f"rider ({label})", clean(got) and ends(got, "Q") == want_x and (("attach:Q" in got.ties) == tied), vars(got))

print(f"FOLLOWERS TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.stdout.flush()
os._exit(1 if R[1] else 0)
