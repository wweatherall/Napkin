"""A repeated group is one FreeCAD array of the whole group, whatever its boards are: later edits of one board reach
every copy from the first copy, stay on one copy from another, and no edit moves a board it doesn't mean to."""
import os
from contextlib import closing

import FreeCAD as App

from assembly import AssemblyActions
from session import Session
from scenario.context import face
from scenario.outside_edits import volumes

requires = ()
Z = [0, 0, 1]


def box(bid, y, width, z=0):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(normal=Z, origin=[0, y, z]), size=[100, width]),
            dict(id=f"p_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=20, body=bid)]


GROUP = [dict(id="g", type="make_assembly", targets=["a", "b"], new_id="g")]
KINDS = {
    "boards": box("a", 0, 50) + box("b", 80, 30) + GROUP,
    "linked copies": box("a", 0, 50) + [dict(id="lk", type="move", targets=["a"], vector=[0, 60, 0], copy=True,
                                             new_ids=["b"])] + GROUP,
    "overlapping boards": box("a", 0, 50) + box("b", 40, 30, 10) + GROUP,
}
COPIES = ["a1", "a2", "a3", "b1", "b2", "b3"]
COPY = dict(id="row", targets=["a", "b"], copy=True, count=3, groups={"g": ["g1", "g2", "g3"]}, new_ids=COPIES)
ROWS = {"straight": dict(COPY, type="move", selection=True, vector=[150, 0, 0]),
        "circular": dict(COPY, type="rotate", centre=[-200, 0, 0], axis=Z, angle=40)}




def grouped(targets, aid):
    return [dict(id=f"g_{aid}", type="make_assembly", targets=targets, new_id=aid)]


def mirror(target, new, aid, y):
    return [dict(id=f"m_{new}", type="mirror", targets=[target], new_ids=[new], group=aid,
                 plane=dict(point=[0, y, 0], normal=[0, 1, 0]))]


def up(targets, groups=None):
    """Move-copy straight up twice: a row, before the row across."""
    return [dict(id="up", type="move", selection=True, targets=targets, vector=[0, 0, 80], copy=True, count=2,
                 new_ids=[t + k for t in targets for k in "xy"], groups=groups or {})]


A, B, C = box("a", 0, 50), box("b", 80, 30), box("c", 140, 40)
PIECE = [dict(id="sq", type="rect", plane=dict(on=dict(body="a", normal=Z, point=[30, 20, 20])), corner=[0, 0], size=[20, 20]),
         dict(id="pc", type="new_board", target=dict(rect="sq"), distance=15, body="piece", support="a")]
# what stands before the row, the boards copied, the groups copied {group: the group it's in}, whether one array makes it
MADE_OF = {
    "a group in a group": (A + B + C + grouped(["a", "b"], "i") + grouped(["a", "b", "c"], "g"), "abc", {"g": "", "i": "g"}, True),
    "a mirrored pair": (A + mirror("a", "b", "g", 80), "ab", {"g": ""}, True),
    "a group with a mirrored pair in it": (A + C + mirror("a", "b", "i", 80) + grouped(["a", "b", "c"], "g"), "abc",
                                           {"g": "", "i": "g"}, True),
    "a group with a piece on it that isn't in it": (A + B + PIECE + grouped(["a", "b"], "g"), "ab", {"g": ""}, True),
    "a group one of whose boards is in a mirrored pair": (A + B + grouped(["a", "b"], "g") + mirror("a", "far", "z", -80), "ab",
                                                          {"g": ""}, False),
    "a group in a group that stays": (A + B + C + grouped(["a", "b"], "i") + grouped(["a", "b", "c"], "g"), "ab", {"i": "g"}, True),
    "a group that holds a row": (A + C + up(["a"]) + grouped(["a", "ax", "ay", "c"], "g"), ["a", "ax", "ay", "c"], {"g": ""}, False),
    "a row of a board": (A + up(["a"]), ["a", "ax", "ay"], {}, False),
    "a row of a group": (A + B + grouped(["a", "b"], "g") + up(["a", "b"], {"g": ["gx", "gy"]}),
                         ["a", "ax", "ay", "b", "bx", "by"], {"g": "", "gx": "", "gy": ""}, False),
    "a row of a group in a group": (A + B + C + grouped(["a", "b"], "i") + grouped(["a", "b", "c"], "g")
                                    + up(["a", "b", "c"], {"g": ["gx", "gy"], "i": ["ix", "iy"]}),
                                    ["a", "ax", "ay", "b", "bx", "by", "c", "cx", "cy"],
                                    {"g": "", "i": "g", "gx": "", "ix": "gx", "gy": "", "iy": "gy"}, False),
}


def places(s):
    return {bid: s.model.board(o).world_placement for bid, o in s.model.bodies().items()}


def moved(before, after):
    return sorted(b for b in before if b not in after or not before[b].isSame(after[b], 1e-5))


def run(ctx):
    for kind, group in KINDS.items():
        for shape, row in ROWS.items():
            name = f"a {shape} row of a group of {kind}"
            path = os.path.join(ctx.TESTDIR, f"group-row-{shape}-{kind.replace(' ', '-')}.FCStd")
            with closing(Session(path, fresh=True)) as s, ctx.model(name):
                check_row(ctx, s, name, group + [row], shape)
    with closing(Session(os.path.join(ctx.TESTDIR, "group-row-made-of.FCStd"), fresh=True)) as s:
        for what, made_of in MADE_OF.items():
            with ctx.model(f"copies of {what}"):
                check_copies(ctx, s, f"3 copies of {what}", *made_of)
        with ctx.model("a unique copy moved in its row"):
            row = A + [dict(id="row", type="move", targets=["a"], vector=[150, 0, 0], copy=True, count=3, new_ids=COPIES[:3]),
                       dict(id="u", type="make_unique", targets=["a2"])]
            for vector in ([10, 0, 0], [0, 10, 0]):
                s.sync(row)
                start = corners(s)
                s.sync(row + [dict(id="x", type="move", targets=["a2"], detach=True, vector=vector)])
                ctx.check(f"a copy made unique, moved {vector} inside its row, moves alone",
                          s.status()[-1]["status"] == "ok" and shifts(start, corners(s)) == {"a2": tuple(vector)}, s.status()[-1])
        with ctx.model("a unique copy turned with its row"):
            pair = A + B + grouped(["a", "b"], "g")
            across = dict(type="move", id="row", vector=[150, 0, 0], copy=True, count=3)
            for what, base, one, copies in (
                    ("a board", A, ["a"], ["a1", "a2", "a3"]),
                    ("a linked board", A + [dict(id="lk", type="move", targets=["a"], vector=[0, 400, 0], copy=True, new_ids=["far"])],
                     ["a"], ["a1", "a2", "a3"]),
                    ("a group", pair, ["a", "b"], COPIES)):
                row = base + [dict(across, targets=one, new_ids=copies, selection=len(one) > 1,
                                   groups={"g": ["g1", "g2", "g3"]} if len(one) > 1 else {}),
                              dict(id="u", type="make_unique", targets=[f"{b}2" for b in one])]
                turn = dict(id="t", type="rotate", targets=one, centre=[40, 10, 0], axis=Z, angle=90)
                wide = dict(id="w", type="array_spacing", body="a", row="row")
                with ctx.affects("a", "b", *COPIES):
                    s.sync(row + [dict(wide, vector=[190, 0, 0]), turn])
                    want = places(s)
                    s.sync(row + [turn, dict(wide, vector=[0, 190, 0])])
                ctx.check(f"{what} made unique in a row turns with the row, and still follows its spacing",
                          all(r["status"] == "ok" for r in s.status()) and moved(want, places(s)) == [], moved(want, places(s)))


def corners(s):
    boxes = {bid: s.model.world_shape(o).BoundBox for bid, o in s.model.bodies().items()}
    return {bid: (b.XMin, b.YMin, b.ZMin) for bid, b in boxes.items()}


def shifts(before, after):
    moved = {b: tuple(round(q - p, 3) for p, q in zip(before[b], after[b])) for b in before}
    return {b: d for b, d in moved.items() if any(d)}


def check_copies(ctx, s, name, base, boards, groups, one_array):
    copies = {f"{b}{i}": (b, i) for b in boards for i in (1, 2, 3)}
    row = dict(id="row", type="move", selection=True, targets=list(boards), copy=True, count=3, vector=[150, 0, 0],
               new_ids=list(copies), groups={g: [f"{g}{i}" for i in (1, 2, 3)] for g in groups})
    s.sync(base)
    before = corners(s)

    def after(what, ops, gap):
        with ctx.affects(*before, *copies):
            s.sync(base + [row, *ops])
        bad, now = [r.get("message") for r in s.status() if r["status"] != "ok"], corners(s)
        off = {c: now.get(c) for c, (b, i) in copies.items() if c not in now or max(
            abs(now[c][k] - before[b][k] - (gap * i if k == 0 else 0)) for k in range(3)) > 0.001}
        ctx.check(f"{name}: {what}", not bad and not off and not shifts(before, now) and set(now) == {*before, *copies}, (bad, off))

    after("each stands one step on, and nothing else moves", [], 150)
    inside = {aid: getattr(s.model.assembly_of(g), "AssemblyId", "") for aid, g in s.model.assemblies().items()}
    want = {f"{g}{i}": f"{outer}{i}" if outer in groups else outer for g, outer in groups.items() for i in (1, 2, 3)}
    ctx.check(f"{name}: each copy's groups are in one another as the first's are",
              all(inside.get(g) == outer for g, outer in want.items()), inside)
    arrays = [o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array" and o.SSOp == "row"]
    ctx.check(f"{name}: " + ("one FreeCAD array makes them" if one_array else "linked copies, no array of arrays"),
              len(arrays) == one_array, [o.Label for o in arrays])
    if one_array:
        after("a wider spacing moves each copy and nothing else",
              [dict(id="x", type="array_spacing", body="a", row="row", vector=[170, 0, 0])], 170)




def check_row(ctx, s, name, base, shape):
    every = ["a", "b", *COPIES]
    fourth = AssemblyActions.linked_pull_id("piece", "b3", "a4")       # the second board of a fourth copy

    def sync(ops):
        with ctx.affects(*every, fourth):
            s.sync(ops)
        return [r.get("message") for r in s.status() if r["status"] != "ok"]

    bad = sync(base)
    ctx.check(f"{name}: is made", not bad and sorted(s.model.bodies()) == sorted(every), bad)
    arrays = {s.model.body(b).arr.Name for b in every}
    ctx.check(f"{name}: is one FreeCAD array of the group", len(arrays) == 1
              and s.doc.getObject(arrays.pop()).Base.TypeId == "App::Part", arrays)
    start, stock = places(s), volumes(s)

    def after(what, op, changed):
        bad = sync(base + [dict(op, id="x")])
        now = places(s)
        ctx.check(f"{name}: {what}", not bad and moved(start, now) == sorted(changed), (bad, moved(start, now)))
        return now

    move = dict(type="move", selection=True, detach=True, vector=[0, -200, 0])
    turn = dict(type="rotate", detach=True, centre=[0, 0, 0], axis=Z, angle=20)
    b_everywhere = ["b", "b1", "b2", "b3"]
    after("one board of a later copy moves alone", dict(move, targets=["a2"]), ["a2"])
    after("a later copy moves whole", dict(move, targets=["a2", "b2"]), ["a2", "b2"])
    for what, op in (("moved", move), ("turned", turn)):
        now = after(f"a board {what} in the first copy is {what} in every copy", dict(op, targets=["b"]), b_everywhere)
        apart = [now[f"a{k}"].inverse().multiply(now[f"b{k}"]) for k in ("", 1, 2, 3)]
        ctx.check(f"{name}: a board {what} in the first copy sits the same in every copy",
                  all(p.isSame(apart[0], 1e-5) for p in apart), apart)
    after("one board of a later copy turns alone", dict(turn, targets=["b2"]), ["b2"])
    after("ungrouped, no board moves", dict(type="ungroup", targets=["a", "b"]), [])
    ctx.check(f"{name}: ungrouped, no copy is a group", not s.model.assemblies(), list(s.model.assemblies()))
    after("one copy fewer", dict(type="array_number", body="a", row="row", number=3), ["a3", "b3"])
    bad = sync(base + [dict(id="x", type="array_number", body="a", row="row", number=5, new_ids=["a4"])])
    ctx.check(f"{name}: one copy more, both boards", not bad and moved(start, places(s)) == []
              and sorted(s.model.bodies()) == sorted([*every, "a4", fourth]), (bad, list(s.model.bodies())))
    at = lambda *p: list(start["a2"].multiply(start["a"].inverse()).multVec(App.Vector(*p)))
    bad = sync(base + [dict(id="x", type="hole", outside=True, face=face("a2", [0, 0, -1], at(50, 20, 0)),
                            center=at(50, 20, 0), diameter=4)])
    now = volumes(s)
    ctx.check(f"{name}: a hole from outside goes in the one board picked", not bad and now["a2"] < stock["a2"] - 1
              and all(abs(now[b] - stock[b]) < 0.01 for b in every if b != "a2"), (bad, now))
    path = s.path
    s.save(ctx.TESTDIR)
    with closing(Session(path)) as again:
        ctx.check(f"{name}: reopens the same", all(abs(v - now[b]) < 0.01 for b, v in volumes(again).items())
                  and moved(start, places(again)) == [], volumes(again))
    ctx.check(f"{name}: undone, it is as it was", not sync(base) and moved(start, places(s)) == [])
