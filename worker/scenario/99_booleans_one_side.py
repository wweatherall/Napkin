"""T555: from outside a mirrored pair, Union, Subtract, Intersect and Trim change only the side picked, whichever is the
original, as they change only the copy picked in a row. Working inside the pair changes both. (William, 2026-12-23: to cut
every copy, make a row of the peg, so the parts list has as many pegs as the job needs.)"""
from contextlib import closing
import os
import tempfile

from session import Session

requires = ()
WHOLE = 100 * 500 * 40.0
PEG = 20 * 20 * 40.0                    # what the peg shares with a board: right through it


def board(bid, x, y, w, h, z=0.0, t=40.0):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[w, h]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=t, body=bid)]


PAIR = board("a", 0, 0, 100, 500) + [dict(id="mi", type="mirror", targets=["a"], group="g1", new_ids=["b"],
                                          plane=dict(point=[300, 0, 0], normal=[1, 0, 0]))]
ROW = board("a", 0, 0, 100, 500) + [dict(id="row", type="move", targets=["a"], vector=[500, 0, 0], copy=True, count=2, new_ids=["b", "c"])]
AT = {"a": 40, "b": 540}                # the peg's left, standing in each side (b spans 500 to 600 in both)


def peg(bid, side, t=60.0):
    return board(bid, AT[side], 100, 20, 20, z=-10.0, t=t)


def solid(kind, first, rest, oid="s", **more):
    op = dict(id=oid, type="solid", kind=kind, inside=False, **more)
    if kind == "trim":
        op.update(cutters=1, follow=True)
    op["targets"] = [first, *rest] if kind in ("trim", "subtract") else [*rest, first]
    return op


WANT = {"trim": WHOLE - PEG, "subtract": WHOLE - PEG, "union": WHOLE + 20 * 20 * 20.0, "intersect": PEG}


def run(ctx):
    for what, base in (("pair", PAIR), ("row", ROW)):
        for kind in WANT:
            for side, other in (("a", "b"), ("b", "a")):
                one_side(ctx, what, base, kind, side, other)
    moved_pair(ctx)
    cut_before(ctx)
    first_leaves(ctx)
    both_sides(ctx)
    inside(ctx)
    two_pegs(ctx)


def volumes(s):
    return {b: round(s.model.world_shape(o).Volume, 1) for b, o in s.model.bodies().items()}


def fine(ctx, s, what):
    bad = [x for x in s.status() if x["status"] != "ok"]
    loops = len(s.doc.Objects) - len(s.doc.TopologicalSortedObjects)
    ctx.check(what, not bad and not loops, (bad, loops))


def one_side(ctx, what, base, kind, side, other):
    name = f"{kind} on {side} of a {what}"
    with closing(Session("")) as s:
        ops = base + peg("p", side) + [solid(kind, "p", [side])]
        s.sync(ops)
        fine(ctx, s, f"{name}: made")
        v = volumes(s)
        ctx.check(f"{name}: only that one changed", v[side] == WANT[kind] and v[other] == WHOLE, v)
        ctx.check(f"{name}: the peg stays only for Trim", ("p" in v) == (kind == "trim"), v)
        left = WHOLE if kind == "trim" else WANT[kind]        # a trim follows its peg, and the peg stayed where it was
        with ctx.affects(*s.model.bodies()):
            s.sync(ops + [dict(id="mv", type="move", targets=[other], vector=[0, 0, 200])])
        v = volumes(s)
        ctx.check(f"{name}: the other moved, both keep their shapes", v[side] == left and v[other] == WHOLE, v)
        with ctx.affects(*s.model.bodies()):
            s.sync(ops[:-1])
        ctx.check(f"{name}: undone", all(volumes(s)[b] == WHOLE for b in (side, other)), volumes(s))
        with ctx.affects(*s.model.bodies()):
            s.sync(ops)
        ctx.check(f"{name}: redone", volumes(s)[side] == WANT[kind] and volumes(s)[other] == WHOLE, volumes(s))


def moved_pair(ctx):
    """The cut a Subtract left stays where it was made on its side, whatever the pair does."""
    for side in ("a", "b"):
        ops = PAIR + board("p", 70 if side == "a" else 510, 100, 20, 20, z=-10.0, t=60.0) + [solid("subtract", "p", [side])]
        for name, op in (("moved within the pair", dict(type="move", targets=["a"], vector=[30, 40, 0])),
                         ("moved together", dict(type="move", targets=["a", "b"], selection=True, vector=[30, 40, 50])),
                         ("turned together", dict(type="rotate", targets=["a", "b"], centre=[0, 0, 0], axis=[0, 0, 1], angle=30)),
                         ("the cut one made unique", dict(type="make_unique", targets=[side]))):
            with closing(Session("")) as s:
                s.sync(ops)
                before = hole(s, side)
                with ctx.affects(*s.model.bodies()):
                    s.sync(ops + [dict(op, id="then")])
                fine(ctx, s, f"subtract on {side}, {name}")
                v, after = volumes(s), hole(s, side)
                ctx.check(f"subtract on {side}, {name}: the hole is still where it was in the board", v[side] == WHOLE - PEG
                          and sum(v.values()) == 2 * WHOLE - PEG and after == before, (v, before, after))


def cut_before(ctx):
    """What a side or a copy was given before stays on it when it is joined to another board or trimmed again."""
    for what, base in (("pair", PAIR), ("row", ROW)):
        for side in ("a", "b"):
            second = board("q", AT[side], 300, 20, 20, z=-10.0, t=60.0)
            edge = [AT[side] - 40.0, 0.0, 40.0], [AT[side] - 40.0, 500.0, 40.0]
            first = {"trim": (solid("trim", "p", [side], "s1"), PEG), "subtract": (solid("subtract", "p", [side], "s1"), PEG),
                     "chamfer": (dict(id="s1", type="chamfer", size=10.0, outside=True, targets=[dict(body=side, a=edge[0], b=edge[1])]),
                                 500 * 50.0)}
            for before, (op, lost) in first.items():
                for then, more in (("union", 20 * 20 * 20.0), ("trim", -PEG), ("subtract", -PEG)):
                    name = f"{before}, then {then}, on {side} of a {what}"
                    with closing(Session("")) as s:
                        s.sync(base + peg("p", side) + second + [op, solid(then, "q", [side], "s2")])
                        fine(ctx, s, f"{name}: made")
                        v = volumes(s)
                        ctx.check(f"{name}: it has both, the others neither", abs(v[side] - (WHOLE - lost + more)) < 0.5
                                  and all(v[b] == WHOLE for b in v if b in "abc" and b != side), (v, WHOLE - lost + more))


def first_leaves(ctx):
    """The first copy of a row is cut, then leaves it: the cut doesn't pass to the next one."""
    ops = ROW + peg("p", "a") + [solid("subtract", "p", ["a"])]
    for then in ("make_unique", "delete"):
        with closing(Session("")) as s:
            s.sync(ops + [dict(id="then", type=then, targets=["a"])])
            fine(ctx, s, f"the cut first copy, {then}")
            v = volumes(s)
            ctx.check(f"the cut first copy, {then}: the others stay whole", v["b"] == v["c"] == WHOLE and v.get("a", WHOLE - PEG) == WHOLE - PEG, v)


def hole(s, bid):
    """How far the middle of the board's solid is from each of its corners: the same however the board stands."""
    shape = s.model.world_shape(s.model.body(bid))
    return sorted(round(v.Point.distanceToPoint(shape.CenterOfMass), 2) for v in shape.Vertexes)


def both_sides(ctx):
    """One beam through both: each side has a cut of its own, where the beam is in it."""
    beam = board("p", -10, 100, 620, 20, z=10.0, t=20.0)
    for kind in ("trim", "subtract"):
        with closing(Session("")) as s:
            s.sync(PAIR + beam + [solid(kind, "p", ["a", "b"])])
            fine(ctx, s, f"{kind} on both sides: made")
            v, want = volumes(s), WHOLE - 100 * 20 * 20
            ctx.check(f"{kind} on both sides: each is cut, and they stay a pair", v["a"] == v["b"] == want and s.model.board(s.model.body("b")).is_mirror, v)


def inside(ctx):
    for kind in ("trim", "subtract"):
        with closing(Session("")) as s:
            s.sync(PAIR + peg("p", "a") + [dict(solid(kind, "p", ["a"]), inside=True)])
            fine(ctx, s, f"{kind} inside the pair: made")
            v = volumes(s)
            ctx.check(f"{kind} inside the pair: both sides are cut", v["a"] == v["b"] == WHOLE - PEG, v)


def two_pegs(ctx):
    """A different peg in each side, then a face pulled, and the file saved and read again: each keeps its own cut."""
    ops = PAIR + peg("p", "a") + peg("q", "b") + [solid("trim", "p", ["a"], "s1"), solid("trim", "q", ["b"], "s2")]
    with closing(Session("")) as s:
        s.sync(ops)
        fine(ctx, s, "a peg each: made")
        v = volumes(s)
        ctx.check("a peg each: one cut each", v["a"] == v["b"] == WHOLE - PEG, v)
        with ctx.affects(*s.model.bodies()):
            s.sync(ops + [dict(id="mv", type="move", targets=["q"], vector=[0, 200, 0])])
        box = [c.BoundBox.Center.y for c in (s.model.world_shape(s.model.body(b)) for b in ("a", "b"))]
        holes = {b: [round(f.CenterOfMass.y) for f in s.model.world_shape(s.model.body(b)).Faces
                     if f.normalAt(0, 0).y > 0.99 and f.BoundBox.XLength < 30] for b in ("a", "b")}
        ctx.check("a peg each: one moved, only its own cut follows", holes == {"a": [100], "b": [300]}, (holes, box))
        path = os.path.join(tempfile.mkdtemp(dir=os.environ.get("TESTDIR")), "pair.FCStd")
        s.doc.saveCopy(path)
        import FreeCAD as App
        again = App.openDocument(path, True)
        try:
            again.recompute()
            ctx.check("a peg each: the file reopens with nothing broken", not [o.Name for o in again.Objects if "Invalid" in o.State],
                      [o.Name for o in again.Objects if "Invalid" in o.State])
        finally:
            App.closeDocument(again.Name)
