"""H791: a Trim whose targets include an array member (a station of a LinearPattern row) is cut, not refused with
an AttributeError. The first two boards of a rail row cut the row's third board (a station of the same row), and a
plain board between them takes the individual-target path.

H796 (T564): one board of a row that has cuts across it is trimmed, or trims another. It is read as its own stock with the
row's cuts, so a board standing right against it isn't taken for a piece of it, and a straight row turned to points by the
same Trim still gives it. The other copies stay as they were; undo, reopening and later edits agree.

  freecadcmd worker/test_trim_array_member.py        (TESTDIR=<folder> for its files)"""
import os
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
from session import Session


def _box(bid, x, y, z, w, d, h):
    rect = f"{bid}_rect"
    return [
        {"id": rect, "type": "rect", "plane": {"origin": [x, y, z], "normal": [0, 0, 1]}, "size": [w, d]},
        {"id": f"{bid}_pad", "type": "new_board", "target": {"rect": rect}, "distance": h, "body": bid},
    ]


def _ops():
    ops = []
    # Rail row: three rails along y, 40 mm apart on 50 mm rails, so each overlaps the next (a LinearPattern).
    ops += _box("h791_rail0", 40, 340, 10, 240, 50, 20)
    ops += [dict(id="h791_rail_row", type="move", targets=["h791_rail0"], vector=[0, 40, 0],
                 copy=True, count=2, new_ids=["h791_rail1", "h791_rail2"])]
    # A plain board overlapping rail0 (y 330..350), between the cutters and the row's third board.
    ops += _box("h791_plain", 40, 330, 10, 240, 20, 20)
    return ops


def _volume(s, bid):
    return s.model.world_shape(s.model.body(bid)).Volume


base = _ops()
targets = ["h791_rail0", "h791_rail1", "h791_plain", "h791_rail2"]
with_trim = dict(id="h791_trim", type="solid", kind="trim", targets=targets, follow=True)

s = Session("")
s.sync(base)
before = {bid: _volume(s, bid) for bid in ["h791_rail0", "h791_rail1", "h791_rail2", "h791_plain"]}
s.sync(base + [with_trim])
status = s.status()[-1]
check("trim with an array member among its targets is not refused", status.get("status") == "ok", status)
check("the array member (rail2) is cut",
      status.get("status") == "ok" and _volume(s, "h791_rail2") < before["h791_rail2"] - 1e-3,
      (before["h791_rail2"], _volume(s, "h791_rail2")))
check("the cut member is one valid solid",
      len(s.model.world_shape(s.model.body("h791_rail2")).Solids) == 1, "")
check("the cutters are untouched",
      abs(_volume(s, "h791_rail0") - before["h791_rail0"]) < 1e-3
      and abs(_volume(s, "h791_rail1") - before["h791_rail1"]) < 1e-3,
      (before["h791_rail0"], _volume(s, "h791_rail0"), before["h791_rail1"], _volume(s, "h791_rail1")))

# Undo: a sync without the Trim takes the cut back.
s.sync(base)
check("undo restores the array member", abs(_volume(s, "h791_rail2") - before["h791_rail2"]) < 1e-3,
      (before["h791_rail2"], _volume(s, "h791_rail2")))
s.close()


# ---------- H796: a row cut across all its boards' ends, then one board of it trimmed or cutting ----------
WHOLE, END, LAP = 300 * 50 * 20.0, 20 * 50 * 10.0, 20 * 40 * 10.0      # a rail; what the end cut takes; what k takes


def _row(step):
    return (_box("a", 100, 0, 0, 300, 50, 20)
            + [dict(id="row", type="move", targets=["a"], vector=[0, step, 0], copy=True, count=2, new_ids=["b", "c"])])


# a stub on every rail's end: it touches the rail, 60 long, 30 x 10
STUBS = [dict(id="stub_rect", type="rect", plane=dict(on=dict(body="a", normal=[-1, 0, 0], point=[100, 25, 10])), size=[30, 10]),
         dict(id="stub", type="new_board", target=dict(rect="stub_rect"), distance=60, body="ta", support="a",
              copies={"b": "tb", "c": "tc"})]
PULL = [dict(id="pull_rect", type="rect", plane=dict(on=dict(body="b", normal=[0, 0, 1], point=[300, 110, 20])), size=[30, 30]),
        dict(id="pull", type="push_pull", target=dict(rect="pull_rect"), distance=10, outside=True)]


def _trim(oid, *ids, **more):
    return dict(id=oid, type="solid", kind="trim", targets=list(ids), follow=True, **more)


def _ends():
    return _box("e", 380, -10, -5, 60, 300, 15) + [_trim("ends", "e", "a", "b", "c")]


def _volumes(s):
    return {b: round(s.model.world_shape(o).Volume, 1) for b, o in s.model.bodies().items()}


def _solids(s, bid):
    return len(s.model.world_shape(s.model.body(bid)).Solids)


def _ok(s, what):
    check(f"{what}: done", all(x["status"] == "ok" for x in s.status()), [x for x in s.status() if x["status"] != "ok"])


def trimmed_one(what, ops, step, pulled=0.0, straight=False, end=END, lap=LAP, **more):
    """k laps b and the next rail; only b is picked."""
    ops = ops + _box("k", 200, step + 10, 10, 20, 100, 30)
    trim = _trim("t", "k", "b", **more)
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, "m.FCStd")
    s = Session(path)
    s.sync(ops)
    _ok(s, f"{what}, before")
    check(f"{what}: the row is {'straight' if straight else 'on points'} before the Trim",
          s.model.board(s.model.body("b")).kind == ("linear_station" if straight else "point_station"))
    was, stood = _volumes(s), {b: s.model.world_shape(o).BoundBox.Center for b, o in s.model.bodies().items()}
    s.sync(ops + [trim])
    _ok(s, what)
    now = _volumes(s)
    check(f"{what}: b loses what k takes, keeps the row's cut, and is one solid",
          now["b"] == WHOLE - end - lap + pulled and _solids(s, "b") == 1, (now["b"], _solids(s, "b")))
    others = [b for b in was if b != "b"]
    check(f"{what}: the other boards are as they were, where they were",
          all(now.get(b) == was[b] and (s.model.world_shape(s.model.body(b)).BoundBox.Center - stood[b]).Length < 1e-6
              for b in others), (was, now))
    check(f"{what}: a and c are still copies in one row",
          all(s.model.board(s.model.body(b)).is_station for b in "ac") and s.model.body("a").arr == s.model.body("c").arr)
    s.sync(ops)
    check(f"{what}: undone", _volumes(s) == was, (was, _volumes(s)))
    s.sync(ops + [trim])
    check(f"{what}: redone", _volumes(s) == now, (now, _volumes(s)))
    s.save(folder)
    s.close()
    s = Session(path)
    check(f"{what}: reopened", _volumes(s) == now, (now, _volumes(s)))
    s.doc.recompute(None, True)
    check(f"{what}: reopened and all worked out again", _volumes(s) == now, (now, _volumes(s)))
    then = ops + [trim, dict(id="mv", type="move", targets=["c"], vector=[10, 0, 0])]     # the row slides under k
    s.sync(then)
    _ok(s, f"{what}, then the row moved")
    check(f"{what}: then the row moved, every board keeps its shape", _volumes(s) == now, (now, _volumes(s)))
    s.close()


for more in ({}, {"cutters": 1}):
    how = "cutters" if more else "as before H784"
    trimmed_one(f"a stub against each rail ({how})", _row(100) + STUBS + _ends(), 100, **more)
    trimmed_one(f"a straight row, turned to points by the Trim ({how})", _row(80) + _ends(), 80, straight=True, **more)
# Not an even row: b 5 nearer to c (so 5 more of it under k), then b off the line (so 5 more of it in the end cut).
UNEVEN = [dict(id="off", type="move", targets=["b"], vector=[0, 5, 0], detach=True)]
OFF_LINE = [dict(id="off", type="move", targets=["b"], vector=[5, 0, 0], detach=True)]
trimmed_one("an uneven straight row", _row(80) + UNEVEN + _ends(), 80, straight=True, lap=20 * 45 * 10.0)
trimmed_one("an uneven row with stubs", _row(100) + STUBS + UNEVEN + _ends(), 100, lap=20 * 45 * 10.0, cutters=1)
trimmed_one("a rail off the line", _row(80) + OFF_LINE + _ends(), 80, end=25 * 50 * 10.0)
trimmed_one("a rail pulled on from outside", _row(100) + STUBS + _ends() + PULL, 100, pulled=30 * 30 * 10.0)

# The rail cuts a plain board that laps its stub too: only the rail's share goes, and later cuts on the rail follow.
for more in ({}, {"cutters": 1}):
    how = "cutters" if more else "as before H784"
    ops = _row(100) + STUBS + _ends() + _box("k", 50, 110, 5, 200, 20, 40) + [_trim("t", "b", "k", **more)]
    s = Session("")
    s.sync(ops)
    _ok(s, f"a rail cuts ({how})")
    left = 200 * 20 * 40.0 - 150 * 20 * 15.0
    check(f"a rail cuts ({how}): by itself, not with the stub against it", _volumes(s)["k"] == left, (_volumes(s)["k"], left))
    if more:
        notch = [dict(id="n_rect", type="rect", plane=dict(on=dict(body="b", normal=[0, 0, 1], point=[200, 110, 20])), size=[30, 30]),
                 dict(id="notch", type="push_pull", target=dict(rect="n_rect"), distance=-5, outside=True)]
        s.sync(ops + notch)
        _ok(s, "the rail notched later")
        check("the rail notched later: the board it cuts has that back", _volumes(s)["k"] == left + 30 * 20 * 5.0,
              (_volumes(s)["k"], left + 30 * 20 * 5.0))
    s.close()

print(f"\nTRIM ARRAY MEMBER TESTS: {R[0]} passed, {R[1]} failed", flush=True)   # flush: sys.exit in freecadcmd drops buffered output
sys.exit(1 if R[1] else 0)
