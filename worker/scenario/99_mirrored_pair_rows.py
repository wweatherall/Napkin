"""A repeated mirrored pair is one FreeCAD array of the pair, and every kind of edit works on either side of any copy."""
import os
from contextlib import closing

import FreeCAD as App

from move import _same_world_solid
from session import Session

requires = ()
Z = [0, 0, 1]


def box(bid, y, width):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(normal=Z, origin=[0, y, 0]), size=[100, width]),
            dict(id=f"p_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=20, body=bid)]


def pair(aid):
    """A board turned a little, and its mirror image."""
    return [*box("a", 0, 50), dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=25),
            dict(id="m", type="mirror", targets=["a"], new_ids=["b"], group=aid, plane=dict(point=[0, 100, 0], normal=[0, 1, 0]))]


def run(ctx):
    inside = [*box("c", 220, 40), *pair("i"), dict(id="g", type="make_assembly", targets=["a", "b", "c"], new_id="g")]
    with closing(Session(os.path.join(ctx.TESTDIR, "mirrored-pair-rows.FCStd"), fresh=True)) as s:
        with ctx.model("edits of repeated mirrored pairs"):
            check_mirrored_sides(ctx, s, "a row of mirrored pairs", pair("g"), "g")
            check_mirrored_sides(ctx, s, "a row of groups with a mirrored pair", inside, "i")
        with ctx.model("copies of a mirrored pair, detached or measured to"):
            check_copies(ctx, s)
        with ctx.model("lines drawn on a mirrored board retire when pushed from outside"):
            check_mirrored_lines_retired(ctx, s)


def check_copies(ctx, s):
    row = pair("g") + [dict(id="row", type="move", selection=True, targets=["a", "b"], vector=[150, 0, 0], copy=True, count=2,
                            groups={"g": ["g1", "g2"]}, new_ids=["a1", "a2", "b1", "b2"])]
    q = [dict(id="qr", type="rect", plane=dict(normal=Z, origin=[170, 300, 0]), size=[40, 40]),
         dict(id="qp", type="new_board", target=dict(rect="qr"), distance=20, body="q")]

    def sync(ops):
        with ctx.affects("a", "b", "a1", "b1", "a2", "b2", "q"):
            s.sync(ops)
        return [r.get("message") for r in s.status() if r["status"] != "ok"]

    normal = App.Rotation(App.Vector(*Z), -25).multVec(App.Vector(0, 1, 0))       # the mirrored board's long side
    point = App.Vector(150, 200, 10)
    fit = dict(id="f", type="fit", body="q", target_body="b1", axis=1, fit_mode=1, reverse=True,
               face=dict(normal=list(normal), point=list(point)))
    bad = sync(row + q)
    clear = s.model.world_shape(s.model.body("q")).distToShape(s.model.world_shape(s.model.body("b1")))[0]
    bad += sync(row + q + [fit])
    touch = s.model.world_shape(s.model.body("q")).distToShape(s.model.world_shape(s.model.body("b1")))[0]
    ctx.check("a board fits to a mirrored copy", not bad and clear > 1 and touch < 0.001, (bad, clear, touch))
    out = row + [dict(id="d", type="detach", targets=["a1", "b1"])]
    center = [150 + 70 * normal.y + 20 * normal.x, 200 - 70 * normal.x - 20 * normal.y, 20]
    bad = sync(out)
    before = {b: s.model.world_shape(o).Volume for b, o in s.model.bodies().items()}
    bad += sync(out + [dict(id="h", type="hole", face=dict(body="b1", normal=Z, point=center), center=center, diameter=8)])
    ctx.check("a hole in a mirrored copy taken out of its row is in every copy", not bad and all(
        s.model.world_shape(o).Volume < before[b] - 1 for b, o in s.model.bodies().items()), bad)
    bad = sync(row + [dict(id="u", type="make_unique", targets=["a1", "b1"])])
    kinds = [s.model.board(b).kind for b in ("a1", "b1")]
    ctx.check("both sides of one copy can be made unique together", not bad and kinds == ["body", "body"], (bad, kinds))


def check_mirrored_lines_retired(ctx, s):
    """H834: pushing a region or line-profile on a mirrored board from outside retires the drawn lines on that side."""
    base = [*box("a", 0, 50), dict(id="m", type="mirror", targets=["a"], new_ids=["b"], group="g",
                                   plane=dict(point=[0, 100, 0], normal=[0, 1, 0]))]
    row = base + [dict(id="row", type="move", selection=True, targets=["a", "b"], vector=[150, 0, 0], copy=True, count=2,
                       groups={"g": ["g1", "g2"]}, new_ids=["a1", "a2", "b1", "b2"])]

    def line_ids():
        return sorted(o.SSLineId for o in s.doc.Objects if getattr(o, "SSLineId", ""))

    def square_lines(board, x0, with_outline=False):
        pts = [[x0, 160, 20], [x0 + 20, 160, 20], [x0 + 20, 180, 20], [x0, 180, 20]]
        ops = []
        for i in range(4):
            op = dict(id=f"ml{i + 1}", type="line", plane=dict(on=dict(body=board, normal=Z, point=pts[i])),
                      end=pts[(i + 1) % 4])
            if with_outline and i == 3:
                op["outline"] = pts
            ops.append(op)
        return pts, ops

    for label, setup, board, x0, affected in (
        ("mirrored board", base, "b", 20, ("a", "b")),
        ("repeated mirrored board", row, "b2", 320, ("a", "b", "a1", "b1", "a2", "b2")),
    ):
        pts, lines = square_lines(board, x0)
        for kind, dist in (("cut", -5), ("pull", 5)):
            push = dict(id="mpp", type="push_pull", distance=dist, outside=True,
                        target=dict(face=dict(body=board, normal=Z, point=[x0 + 10, 170, 20]),
                                    region=dict(normal=Z, outline=pts, lines=["ml1", "ml2", "ml3", "ml4"])))
            with ctx.affects(*affected):
                s.sync(setup + lines)
            ctx.check(f"{label} ({kind}): lines exist before push", line_ids() == ["ml1", "ml2", "ml3", "ml4"], line_ids())
            with ctx.affects(*affected):
                s.sync(setup + lines + [push])
            bad = [r.get("message") for r in s.status() if r["status"] != "ok"]
            ctx.check(f"{label} ({kind}): outside region push retires drawn lines", not bad and line_ids() == [], (bad, line_ids()))
            with ctx.affects(*affected):
                s.sync(setup + lines)
            ctx.check(f"{label} ({kind}): undo restores drawn lines", line_ids() == ["ml1", "ml2", "ml3", "ml4"], line_ids())

        _, profile_lines = square_lines(board, x0, with_outline=True)
        push_prof = dict(id="mpp_p", type="push_pull", target=dict(rect="ml4"), distance=-5, outside=True)
        with ctx.affects(*affected):
            s.sync(setup + profile_lines + [push_prof])
        bad = [r.get("message") for r in s.status() if r["status"] != "ok"]
        ctx.check(f"{label} (line-profile): outside push retires drawn lines", not bad and line_ids() == [], (bad, line_ids()))
        with ctx.affects(*affected):
            s.sync(setup + profile_lines)
        ctx.check(f"{label} (line-profile): undo restores drawn lines", line_ids() == ["ml1", "ml2", "ml3", "ml4"], line_ids())


def check_mirrored_sides(ctx, s, name, base, aid):
    """An edit of either side of a repeated mirrored pair, in any copy, gives the solids it would have given if made
    before the row; from outside, it changes the picked board alone, and the same way."""
    turned = App.Placement(App.Vector(), App.Rotation(App.Vector(*Z), 25))
    groups = {"g": ["g1", "g2"]} if aid == "g" else {"g": ["g1", "g2"], aid: ["i1", "i2"]}
    boards = ["a", "b"] if aid == "g" else ["a", "b", "c"]
    row = [dict(id="row", type="move", selection=True, targets=boards, vector=[150, 0, 0], copy=True, count=2,
                groups=groups, new_ids=[f"{b}{i}" for b in boards for i in (1, 2)])]

    def edits(board, side, step, **more):
        def at(x, y, z):                             # a point of the first board, on the picked side and copy
            p = turned.multVec(App.Vector(x, y, z))
            return [p.x + step, 200 - p.y if side == "b" else p.y, p.z]
        up = dict(body=board, normal=Z)
        ring = dict(id="c", type="circle", plane=dict(on=dict(up, point=at(30, 15, 20))), radius=6)
        return {"a cut": [ring, dict(id="x", type="push_pull", target=dict(rect="c"), distance=-9, **more)],
                "a cut through": [ring, dict(id="x", type="push_pull", target=dict(rect="c"), distance=-20, through=True, **more)],
                "a pulled face": [dict(id="x", type="push_pull", target=dict(face=dict(up, point=at(30, 15, 20))), distance=5, **more)],
                "a hole": [dict(id="x", type="hole", face=dict(up, point=at(70, 40, 20)), center=at(70, 40, 20), diameter=8, **more)],
                "a fillet": [dict(id="x", type="fillet", targets=[dict(body=board, a=at(0, 0, 20), b=at(100, 0, 20))], radius=3, **more)]}

    def solids(ops):
        with ctx.affects(*boards, *row[0]["new_ids"]):
            s.sync(ops)
        return ([r.get("message") for r in s.status() if r["status"] != "ok"],
                {b: s.model.world_shape(o).copy() for b, o in s.model.bodies().items()})

    _, plain = solids(base + row)
    for side in "ab":
        for what, before in edits(side, side, 0).items():
            _, want = solids(base + before + row)
            for copy, step in ((side, 0), (f"{side}2", 300)):
                bad, got = solids(base + row + edits(copy, side, step)[what])
                ctx.check(f"{name}: {what} on {copy} is in every copy, on both sides", not bad and set(got) == set(want) and all(
                    _same_world_solid(want[b], got[b])[0] for b in want), bad)
                bad, got = solids(base + row + edits(copy, side, step, outside=True)[what])
                ctx.check(f"{name}: {what} on {copy} from outside is in that board alone", not bad and all(
                    _same_world_solid((want if b == copy else plain)[b], got[b])[0] for b in plain), bad)
