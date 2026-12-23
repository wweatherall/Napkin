"""Make unique on a mirrored copy (I28): a board with the original's features mirrored takes its place, nothing moves, and
the two sides stop following each other."""
import json
import os
from contextlib import closing

import FreeCAD as App
import Part

from move import _same_world_solid
from object_properties import inspect
from session import Session

requires = ()
Z = [0, 0, 1]
PLANE = dict(point=[-37, -20, 3], normal=[0.6, 0.8, 0])
DOOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests", "door", "william-five-panel-door.json")


def box(bid, x, y, w, d, h=20, z=0):
    return [dict(id="r" + bid, type="rect", plane=dict(normal=Z, origin=[x, y, z]), size=[w, d]),
            dict(id="p" + bid, type="new_board", target=dict(rect="r" + bid), distance=h, body=bid)]


def top(x, y, body="a"):
    return dict(body=body, normal=Z, point=[x, y, 20])


def cut(name, face, size, distance, **more):
    return [dict(id="s" + name, type="rect", plane=dict(on=face), size=size),
            dict(id=name, type="push_pull", target=dict(rect="s" + name), distance=distance, **more)]


def edge(a, b):
    return dict(body="a", a=a, b=b)


A = box("a", 0, 0, 100, 50)
MIRROR = [dict(id="mi", type="mirror", targets=["a"], new_ids=["m"], group="g", plane=PLANE)]
ROW = [dict(id="rw", type="move", targets=["a"], vector=[150, 0, 0], copy=True, count=2, new_ids=["a1", "a2"])]
BOARDS = {
    "cut, drilled and shaped": A + cut("c", top(11, 11), [30, 15], -8) + cut("t", top(50, 5), [10, 10], -20, through=True) + [
        dict(id="h", type="hole", face=top(80, 30), center=[80, 30, 20], diameter=6),
        dict(id="k", type="hole", face=top(70, 15), center=[70, 15, 20], diameter=4.4, depth_type="blind", depth=12,
             cut_type="countersink", cut_diameter=8.1, cut_depth=3, cut_angle=82),
        dict(id="f", type="fillet", radius=5, targets=[edge([0, 0, 20], [0, 50, 20])]),
        dict(id="u", type="chamfer", kind="distances", size=3, size2=9, targets=[edge([100, 0, 20], [100, 50, 20])]),
        dict(id="o", type="profile_cut", face=dict(body="a", normal=[0, 0, -1], point=[30, 40, 0]),
             profile=dict(name="ogee"), size=4, targets=[edge([0, 50, 0], [100, 50, 0])])],
    "trimmed by another board": A + box("w", 60, 10, 20, 20, 60, -10) + [
        dict(id="tr", type="solid", kind="trim", targets=["w", "a"])] + cut("c", top(11, 11), [30, 15], -8),
    "fitted to another board": A + box("w", 130, 0, 20, 50, 60) + [
        dict(id="ft", type="fit", body="a", target_body="w", axis=0, fit_mode=0, reverse=False,
             face=dict(normal=[-1, 0, 0], point=[130, 25, 10]))],
    "with a pull that ends on another board": A + box("w", 0, 0, 20, 20, 20, 60) + cut(
        "c", top(20, 30), [10, 10], 40, to_face=dict(body="w", normal=[0, 0, -1], point=[10, 10, 60])),
    "lofted": [dict(id="r1", type="rect", plane=dict(normal=Z, origin=[0, 0, 0]), size=[40, 30]),
               dict(id="r2", type="rect", plane=dict(normal=Z, origin=[5, 12, 60]), size=[20, 10]),
               dict(id="lo", type="loft", sections=[dict(rect="r1"), dict(rect="r2")], body="a")],
}


class Probe:
    def __init__(self, ctx, s):
        self.ctx, self.s = ctx, s

    def sync(self, ops):
        """The refusals, and every board's world solid."""
        with self.ctx.affects(*self.s.model.bodies(), "a", "m", "w", "a1", "a2", "m1", "m2"):
            self.s.sync(ops)
        return ([r.get("message") for r in self.s.status() if r["status"] != "ok"],
                {b: self.s.model.world_shape(o).copy() for b, o in self.s.model.bodies().items()})

    def hole(self, body, shape):
        """A small hole in the middle of a board's largest flat top."""
        face = max((f for f in shape.Faces if type(f.Surface).__name__ == "Plane" and f.normalAt(0, 0).z > 1 - 1e-6),
                   key=lambda f: f.Area)
        box = face.BoundBox
        spots = [App.Vector(box.XMin + box.XLength * i / 8, box.YMin + box.YLength * j / 8, box.ZMax)
                 for i in (4, 3, 5, 2, 6) for j in (4, 3, 5, 2, 6)]
        at = list(next(p for p in spots if face.isInside(p, 1e-3, False) and face.OuterWire.distToShape(Part.Vertex(p))[0] > 2))
        return [dict(id="z", type="hole", face=dict(body=body, normal=Z, point=at), center=at, diameter=2, depth_type="blind", depth=2)]

    def changed(self, a, b):
        return sorted(x for x in {*a, *b} if x not in a or x not in b or not _same_world_solid(a[x], b[x])[0])

    def unique(self, name, base, targets, edits, own):
        """Making `targets` unique moves nothing; then a hole in each board of `edits` changes just those listed."""
        bad, before = self.sync(base)
        self.ctx.check(f"{name}: drawn", not bad, bad)
        ops = base + [dict(id="mu", type="make_unique", targets=targets)]
        bad, after = self.sync(ops)
        self.ctx.check(f"{name}: made unique, nothing moves", not bad and self.changed(before, after) == [],
                       (bad, self.changed(before, after)))
        kinds = {b: self.s.model.board(b).kind for b in own}
        self.ctx.check(f"{name}: it is a board of its own", set(kinds.values()) == {"body"}, kinds)
        for body, want in edits.items():
            bad, cut_ = self.sync(ops + self.hole(body, after[body]))
            self.ctx.check(f"{name}: a hole in {body} is in {', '.join(want)} only", not bad and self.changed(after, cut_) == want,
                           (bad, self.changed(after, cut_)))
        _, back = self.sync(base)
        self.ctx.check(f"{name}: undone", self.changed(before, back) == [], self.changed(before, back))
        return ops


def run(ctx):
    with closing(Session(os.path.join(ctx.TESTDIR, "unique-mirror.FCStd"), fresh=True)) as s:
        p = Probe(ctx, s)
        with ctx.model("a mirrored copy made unique"):
            for name, board in BOARDS.items():
                p.unique(f"a mirrored board {name}", board + MIRROR, ["m"], {"m": ["m"], "a": ["a"]}, ["m"])
            p.unique("the original of a mirrored pair", A + MIRROR, ["a"], {"m": ["m"], "a": ["a"]}, ["a", "m"])
            check_ties_and_sizes(ctx, p)
        with ctx.model("rows and mirrored copies made unique"):
            check_rows(ctx, p)
        with ctx.model("the door's boards made unique"):
            with open(DOOR) as f:
                door = [step["op"] for step in json.load(f)["steps"]]
            for start in ("b5_", "b22_", "b10_"):           # both stiles, and a rail in a row a trim cuts whole
                board = next(b for b in p.sync(door)[1] if b.startswith(start))
                p.unique(f"the door's {start[:-1]}", door, [board], {}, [board])


def check_ties_and_sizes(ctx, p):
    ops = BOARDS["with a pull that ends on another board"] + MIRROR + [dict(id="mu", type="make_unique", targets=["m"])]
    _, before = p.sync(ops)
    bad, after = p.sync(ops + [dict(id="mv", type="move", targets=["w"], vector=[0, 0, 10])])
    ctx.check("a unique mirrored board doesn't follow what its original is tied to",
              not bad and p.changed(before, after) == ["a", "w"], (bad, p.changed(before, after)))
    ops = BOARDS["cut, drilled and shaped"] + MIRROR + [dict(id="mu", type="make_unique", targets=["m"])]
    p.sync(ops)
    sketch = next(o for o in p.s.model.definition(p.s.model.body("m")).Group if getattr(o, "SSRole", "") == "rect-profile")
    names = [c.Name for c in sketch.Constraints if c.Name]
    ctx.check("its drawings keep their dimensions", {"Length", "Width"} <= set(names), names)
    ctx.check("Properties lists its steps", inspect(p.s.model, "m")["summary"], "")
    cut_on_m = [dict(id="sx", type="rect", plane=dict(on=dict(body="m", normal=Z, point=[-90, -140, 20])), size=[4, 4]),
                dict(id="x", type="push_pull", target=dict(rect="sx"), distance=-3, outside=True)]
    base = A + MIRROR
    _, plain = p.sync(base)
    middle = plain["m"].CenterOfMass
    cut_on_m[0]["plane"]["on"]["point"] = [middle.x, middle.y, 20]
    p.unique("a mirrored board with a cut on its side alone", base + cut_on_m, ["m"], {"a": ["a"]}, ["m"])


def check_rows(ctx, p):
    whole = [dict(id="mi", type="mirror", targets=["a"], new_ids=["m"], group="g", plane=dict(point=[0, 80, 0], normal=[0, 1, 0])),
             dict(id="rw", type="move", selection=True, targets=["a", "m"], vector=[150, 0, 0], copy=True, count=2,
                  groups={"g": ["g1", "g2"]}, new_ids=["a1", "a2", "m1", "m2"])]
    base = A + cut("c", top(11, 11), [30, 15], -8) + whole
    p.unique("one mirrored copy in a row of pairs", base, ["m1"], {"m1": ["m1"], "m": ["a", "a1", "a2", "m", "m2"]}, ["m1"])
    p.unique("the first mirrored copy in a row of pairs", base, ["m"], {"m": ["m"]}, ["m"])
    p.unique("the mirror image of a board in a row", A + ROW + MIRROR, ["m"], {"m": ["m"], "a": ["a", "a1", "a2"]}, ["m"])
    p.unique("a row's first board, which has a mirror image", A + ROW + MIRROR, ["a"], {"a": ["a", "m"], "a1": ["a1", "a2"]}, ["a"])
    near = dict(id="rs", type="resize_stock", target=dict(face=dict(body="a", normal=[-1, 0, 0], point=[0, 25, 10])), distance=12)
    bad, after = p.sync(A + ROW + MIRROR + cut("c", top(11, 11), [30, 15], -8) + [near])
    _, alone = p.sync(A + MIRROR + cut("c", top(11, 11), [30, 15], -8) + [near])
    same = _same_world_solid(alone["m"], after["m"])
    ctx.check("the mirror image of a board in a row follows its later cuts and sizes", not bad and same[0], (bad, same))
