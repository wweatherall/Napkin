"""Inside a row Rotate turns one copy alone, the first one too (`each` False: it leaves the row), or every copy in its own
place by the same amount (`each` True), whatever the row is made of."""
from contextlib import closing

import FreeCAD as App

from common import V
from move import _same_world_solid
from rotate import turn_placement
from session import Session

requires = ()
Z = [0, 0, 1]


def box(bid, x, y, w, d, h=20):
    return [dict(id="r" + bid, type="rect", plane=dict(normal=Z, origin=[x, y, 0]), size=[w, d]),
            dict(id="p" + bid, type="new_board", target=dict(rect="r" + bid), distance=h, body=bid)]


def step(x, y):
    return App.Placement(V(x, y, 0), App.Rotation())


A = box("a", 0, 0, 80, 30)
LINE = A + [dict(id="rw", type="move", targets=["a"], vector=[0, 150, 0], copy=True, count=2, new_ids=["a1", "a2"])]
BY_150 = [step(0, 150 * i) for i in range(3)]


def polar(centre):
    return A + [dict(id="rw", type="rotate", targets=["a"], centre=centre, axis=Z, angle=60, copy=True, count=2,
                     new_ids=["a1", "a2"])], [turn_placement(V(*centre), V(*Z), 60 * i) for i in range(3)]


def groups(first, group_ids, by):
    return first + [dict(id="rw", type="move", targets=["a", "b"], vector=[0, by, 0], copy=True, count=2, selection=True,
                         groups=group_ids, new_ids=["a1", "a2", "b1", "b2"])]


GROUP = groups(A + box("b", 0, 40, 80, 20) + [dict(id="g", type="make_assembly", targets=["a", "b"], new_id="g")],
               {"g": ["g1", "g2"]}, 150)
PAIR = groups(A + [dict(id="mi", type="mirror", targets=["a"], new_ids=["b"], group="g",
                        plane=dict(point=[0, -20, 0], normal=[0, 1, 0]))], {"g": ["g1", "g2"]}, 250)
UNIQUE = [dict(id="un", type="make_unique", targets=["a1"])]
# the row, where each copy stands from the first, and what is picked
ROWS = {
    "a straight row": (LINE, BY_150, [["a"], ["a1"]]),
    "a row with a copy off its line": (LINE + [dict(id="of", type="move", targets=["a1"], vector=[25, 0, 0], detach=True,
                                                    selection=True)], [step(0, 0), step(25, 150), step(0, 300)], [["a"], ["a1"]]),
    "a circular row": (*polar([-200, 0, 0]), [["a"], ["a1"]]),
    "a circular row whose copies overlap": (*polar([40, 15, 0]), [["a"], ["a1"]]),
    "a row with a copy made unique": (LINE + UNIQUE, BY_150, [["a"], ["a1"]]),
    "a row with a fillet on one copy": (LINE + [dict(id="fi", type="fillet", radius=5, outside=True, targets=[
        dict(body="a1", a=[0, 150, 20], b=[80, 150, 20])])], BY_150, [["a"], ["a1"]]),
    "a row of groups": (GROUP, BY_150, [["a"], ["b1"], ["a1", "b1"]]),
    "a row of groups with a board made unique": (GROUP + UNIQUE, BY_150, [["a"], ["a1", "b1"]]),
    "a row of mirrored pairs": (PAIR, [step(0, 250 * i) for i in range(3)], [["a", "b"], ["a1", "b1"]]),
}


def run(ctx):
    with closing(Session("")) as s:
        def sync(ops):
            with ctx.affects("a", "a1", "a2", "b", "b1", "b2"):
                s.sync(ops)
            return ([x.get("message") for x in s.status() if x["status"] != "ok"],
                    {b: s.model.world_shape(o).copy() for b, o in s.model.bodies().items()})

        def wrong(shapes, now, turns):
            """The boards that don't stand as `turns` {id: placement} puts them (any other: where it was)."""
            out = {}
            for b, shape in shapes.items():
                want = shape.copy()
                want.Placement = turns.get(b, App.Placement()).multiply(want.Placement)
                same, why = _same_world_solid(want, now.get(b))
                if not same:
                    out[b] = why
            return out

        for name, (row, stands, picks) in ROWS.items():
            for picked in picks:
                bad, before = sync(row)
                centre = before[picked[0]].BoundBox.Center
                turn = turn_placement(centre, V(*Z), 30)
                op = dict(id="tu", type="rotate", targets=picked, centre=list(centre), axis=Z, angle=30, detach=True)
                home = stands[int(picked[0][1:] or 0)].inverse()
                every = {}
                for b in before:
                    if b[0] in {p[0] for p in picked}:
                        there = stands[int(b[1:] or 0)].multiply(home)
                        every[b] = there.multiply(turn).multiply(there.inverse())
                what = f"{name}, {' and '.join(picked)} picked"
                for each, turns in ((True, every), (False, {p: turn for p in picked})):
                    bad2, after = sync(row + [dict(op, each=each)])
                    ctx.check(f"{what}: {'every copy turns in place' if each else 'only it turns'}",
                              not bad and not bad2 and not wrong(before, after, turns), (bad, bad2, wrong(before, after, turns)))
                    if each:        # the row places a copy made unique, or one that leaves, where the turned copy stood
                        for leave in ("make_unique", "detach"):
                            bad2, later = sync(row + [dict(op, each=True), dict(id="lv", type=leave, targets=["a2"])])
                            ctx.check(f"{what}: then {leave} moves nothing", not bad2 and not wrong(after, later, {}),
                                      (bad2, wrong(after, later, {})))
                _, back = sync(row)
                ctx.check(f"{what}: undone", not wrong(before, back, {}), wrong(before, back, {}))
        bad, _ = sync(A + [dict(id="tu", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=30, each=True)])
        ctx.check("a board in no row can't turn every copy", len(bad) == 1 and "isn't in a row" in bad[0], bad)
