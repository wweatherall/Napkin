"""Shared by the 99_outside_edits_*.py scenarios: every edit that can go on one copy from outside its row or group, and
everything that can happen to the row afterwards."""
from contextlib import closing
from pathlib import Path

import FreeCAD as App

from assembly import AssemblyActions
from export import fillets_of
from scenario.context import face
from session import Session

TOP = [0, 0, 1]
IDS = ["rail", "rail2", "rail3"]


def board(name, x, z, size=(40, 30), thick=12):
    return [dict(id=f"r_{name}", type="rect", plane=dict(normal=TOP, origin=[x, 100, z]), size=list(size)),
            dict(id=f"p_{name}", type="new_board", target=dict(rect=f"r_{name}"), distance=thick, body=name)]


RAIL = board("rail", 100, 20)
PAIR = RAIL + board("cap", 100, 32) + [dict(id="g", type="make_assembly", targets=["rail", "cap"], new_id="a1")]
PAIR_IDS = ["rail", "cap", "rail2", "cap2", "rail3", "cap3"]
PAIR_COPY = dict(id="row", targets=["rail", "cap"], selection=True, copy=True, count=2, groups={"a1": ["a2", "a3"]},
                 new_ids=["rail2", "rail3", "cap2", "cap3"])
LINE = dict(id="row", type="move", targets=["rail"], vector=[80, 0, 0], copy=True, count=2, new_ids=IDS[1:])
TURN = dict(type="rotate", centre=[120, 300, 0], axis=TOP, angle=90)

def edits(bid, at):
    """Each edit on copy `bid`, whose place is `at` (a point of the first board, taken to this copy)."""
    edge = dict(body=bid, a=at(100, 100, 20), b=at(140, 100, 20))      # a bottom edge: nothing touches it
    under = face(bid, [0, 0, -1], at(120, 115, 20))
    stops = dict(stop_start=at(108, 100, 20), stop_end=at(130, 100, 20))
    return {
        "fillet": dict(type="fillet", radius=2, targets=[edge]),
        "chamfer": dict(type="chamfer", size=2, targets=[edge]),
        "uneven chamfer": dict(type="chamfer", kind="distances", size=2, size2=5, targets=[edge]),
        "angled chamfer": dict(type="chamfer", kind="angle", size=2, size2=30, flip=True, targets=[edge]),
        "profile": dict(type="profile_cut", profile=dict(name="ogee"), width=5, depth=3, targets=[edge], face=under),
        "stopped chamfer": dict(type="chamfer", kind="distances", size=2, size2=5, targets=[edge], **stops),
        "stopped profile": dict(type="profile_cut", profile=dict(name="cove"), size=4, targets=[edge], face=under, **stops),
        "hole": dict(type="hole", face=under, center=at(120, 115, 20), diameter=4),
        "blind countersunk hole": dict(type="hole", face=under, center=at(120, 115, 20), diameter=4, depth_type="blind",
                                       depth=9, cut_type="countersink", cut_diameter=8, cut_angle=82),
        "counterbored hole": dict(type="hole", face=under, center=at(120, 115, 20), diameter=4,
                                  cut_type="counterbore", cut_diameter=8, cut_depth=3),
    }


def afterwards(pair, turned, row=True):
    """What can happen to the row: (name, ops, whether the picked copy survives)."""
    second, third = (["rail2", "cap2"], ["rail3", "cap3"] if row else ["rail", "cap"]) if pair else (["rail2"], ["rail3"])
    whole = PAIR_IDS if pair else IDS
    move = lambda targets, vector: [dict(id="x", type="move", targets=targets, vector=vector, detach=True)]
    out = [
        ("another copy deleted", [dict(id="x", type="delete", targets=third)], True),
        ("the first copy deleted", [dict(id="x", type="delete", targets=["rail", "cap"] if pair else ["rail"])], True),
        ("the picked copy deleted", [dict(id="x", type="delete", targets=second)], False),
        ("another copy moved off the line", move(third, [0, 40, 0]), True),
        ("the picked copy moved off the line", move(second, [0, 40, 0]), True),
        ("the picked copy moved along the line", move(second, [7, 0, 0]), True),
        ("the picked copy made unique", [dict(id="x", type="make_unique", targets=["rail2"])], True),
        ("the picked copy taken out of the row", [dict(id="x", type="detach", targets=second)], True),
        ("the whole row moved", [dict(id="x", type="move", targets=whole, vector=[15, 25, 5],
                                    **(dict(selection=True) if pair else {}))], True),
        ("the row given 4 boards", [dict(id="x", type="array_number", body="rail", row="row", number=4,
                                         new_ids=["rail4"])], True),
        ("the shared board made thicker from inside", [dict(id="x", type="push_pull", distance=-3,
            target=dict(face=face("rail", [0, -1, 0], [120, 100, 26])))] if pair else [dict(id="x", type="push_pull",
            distance=6, target=dict(face=face("rail", TOP, [120, 115, 32])))], True),
        ("every copy drilled from inside", [dict(id="x", type="hole", diameter=3, center=[108, 122, 20],
            face=face("rail", [0, 0, -1], [108, 122, 20]))], True),
    ]
    if not row:             # copied groups: no row to count or space, and each group moves by itself
        out = [c for c in out if "row" not in c[0]]
    elif not turned:
        out.append(("the row spread out",
                    [dict(id="x", type="array_spacing", body="rail", row="row", vector=[95, 0, 0])], True))
    return out


def volumes(s):
    return {bid: s.model.world_shape(obj).Volume for bid, obj in s.model.bodies().items()}


def check_kind(ctx, kind, base, *, pair=False, turned=False, row=True, mirror_x=None, more_edits=None, more_after=()):
    """Each edit on `rail2` from outside, against the same edit from inside; then each change of the row. `mirror_x`: the
    two boards mirror each other across that x, and either may be the original."""
    ids = PAIR_IDS if pair else IDS
    ids = ids if row else ids[:4 if pair else 2]
    family = [*ids, "rail4", AssemblyActions.linked_pull_id("piece", "cap3", "rail4")]

    def sync(s, ops):
        with ctx.affects(*family):
            s.sync(ops)
        return [(r["id"], r.get("message")) for r in s.status() if r["status"] != "ok"]

    slug = kind.replace(" ", "-")
    changes = []
    with closing(Session(str(Path(ctx.TESTDIR) / f"{slug}-plain.FCStd"), fresh=True)) as s, ctx.model(f"a {kind}"):
        bad = sync(s, base)
        ctx.check(f"the {kind} is made", not bad and sorted(s.model.bodies()) == sorted(ids), bad)
        if bad:
            return
        for what, more, stays in [*afterwards(pair, turned, row), *more_after]:
            bad = sync(s, base + more)
            if bad:
                print(f"NOTE a {kind}, {what}: refused even without an outside edit: {bad}", flush=True)
            else:
                changes.append((what, more, stays, volumes(s)))
        sync(s, base)
        if mirror_x is not None:
            at = lambda x, y, z: [2 * mirror_x - x, y, z]
        else:
            first, copy = (s.model.board(s.model.body(b)).world_placement for b in ("rail", "rail2"))
            there = copy.multiply(first.inverse())
            at = lambda *p: [round(c, 9) for c in there.multVec(App.Vector(*p))]
    for name, edit in {**edits("rail2", at), **(more_edits("rail2", at) if more_edits else {})}.items():
        edit = dict(edit, id="e", outside=True)
        title = f"{name} on one copy of a {kind}"
        with closing(Session(str(Path(ctx.TESTDIR) / f"{slug}-{name.replace(' ', '-')}.FCStd"), fresh=True)) as s, \
                ctx.model(title):
            sync(s, base)
            before = volumes(s)
            bad = sync(s, base + [dict(edit, outside=False)])
            inside, shared = before["rail2"] - volumes(s)["rail2"], s.model.world_shape(s.model.body("rail2")).copy()
            sync(s, base)
            bad = bad or sync(s, base + [edit])
            after = volumes(s)
            lost = {b: round(before[b] - after.get(b, 0), 3) for b in ids}
            ctx.check(f"{title}: accepted", not bad, bad)
            if bad:
                continue
            ctx.check(f"{title}: the picked copy alone changes",
                      abs(inside) > 1 and lost["rail2"] * inside > 0 and all(abs(v) < 1e-3 for b, v in lost.items() if b != "rail2"), lost)
            one = s.model.world_shape(s.model.body("rail2"))
            ctx.check(f"{title}: exactly as the same edit from inside", one.cut(shared).Volume + shared.cut(one).Volume < 0.05,
                      (one.cut(shared).Volume, shared.cut(one).Volume))
            if name in ("fillet", "chamfer", "profile", "stopped chamfer", "stopped profile"):       # picked again, the same edge takes the new size, on this copy alone
                shown = [f for f in fillets_of(s.model, s.model.body("rail2")) if f.get("outside")]
                ends = sorted([list(map(round, shown[0]["a"])), list(map(round, shown[0]["b"]))]) if len(shown) == 1 else []
                ctx.check(f"{title}: the window is told where it is", ends == sorted(list(map(round, edit.get(stop) or edit["targets"][0][k])) for k, stop in (("a", "stop_start"), ("b", "stop_end")))
                          and not any(f.get("outside") for f in fillets_of(s.model, s.model.body("rail"))), shown)
                larger = {"fillet": dict(radius=4), "chamfer": dict(size=4), "profile": dict(width=10, depth=6),
                          "stopped chamfer": dict(size=4, size2=10), "stopped profile": dict(size=8)}[name]
                if name.startswith("stopped"):          # it is picked by the stretch it covers, and keeps its stops
                    larger.update(targets=[dict(body="rail2", a=edit["stop_start"], b=edit["stop_end"])])
                bad = sync(s, base + [edit, {k: v for k, v in dict(edit, id="e2", **larger).items() if not k.startswith("stop_")}])
                again = {b: round(before[b] - v, 3) for b, v in volumes(s).items()}
                ctx.check(f"{title}: picked again it takes the new size, the others untouched", not bad
                          and abs(again["rail2"] - 4 * inside) < 0.05 and sum(map(abs, again.values())) < again["rail2"] + 0.01,
                          (bad, again))
            if name in ("angled chamfer", "profile", "blind countersunk hole"):        # a fresh build and a reopened file agree
                bad = sync(s, base + [edit])
                path = Path(ctx.TESTDIR) / f"{slug}-{name.replace(' ', '-')}.FCStd"
                s.save(ctx.TESTDIR)
                with closing(Session(str(path))) as again:
                    back = volumes(again)
                    ctx.check(f"{title}: the saved file reopens the same", not bad
                              and all(abs(back[b] - after[b]) < 1e-2 for b in after), (bad, back))
            bad = sync(s, base)
            ctx.check(f"{title}: undo gives it back", not bad and all(abs(volumes(s)[b] - before[b]) < 1e-3 for b in ids))
            for what, more, stays, plain in changes:
                bad = sync(s, base + [edit] + more)
                now = volumes(s)
                lost = {b: round(plain[b] - now.get(b, 0), 3) for b in plain}
                ok = abs(lost.get("rail2", 0) - (inside if stays else 0)) < 0.05
                if "thicker" in what and name in ("hole", "counterbored hole") and not pair:
                    ok = lost["rail2"] > inside + 50        # still through: 6 mm more of a 4 mm bore
                ctx.check(f"{title}, then {what}: still on that copy alone", not bad and ok and sorted(now) == sorted(plain)
                          and all(abs(v) < 1e-2 for b, v in lost.items() if b != "rail2"), (bad, lost, round(inside, 3)))
