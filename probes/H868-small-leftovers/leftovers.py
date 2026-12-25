"""H868: the FreeCAD half of its four leftovers, each as William would meet it. Prints what happens; run before and after."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "worker"))
import test_load  # noqa
from session import Session
from scale_base import scale_step
from sitting import tie_text

UP = [0, 0, 1]
TIES = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
            move_unties=True, property_edit_unties=True, move_snap_ties=True)


def ball(bid, x, y, z, d, centred=False):
    op = dict(id="s_" + bid, type="revolve", kind="sphere", center=[x, y, z + d / 2], diameter=d, body=bid)
    return op if centred else dict(op, normal=UP)


def move(oid, bid, *v, **more):
    return dict(id=oid, type="move", targets=[bid], vector=list(v), ties=TIES, **more)


def say(s):
    return [e.get("message", "ok") for e in s.status()][-1]


def box(s, bid):
    b = s.model.world_shape(s.model.body(bid)).BoundBox
    return [round(v, 3) for v in (b.Center.x, b.Center.y, b.ZMin, b.ZMax)]


def rect(rid, x, y, w, d, z):
    return dict(id=rid, type="rect", plane=dict(origin=[x, y, z], normal=UP), size=[w, d])


print("== 2 fillet", flush=True)
for what, first in (("new ball", [ball("a", 0, 0, 0, 40)]), ("centred", [ball("a", 0, 0, 0, 40, True)]),
                    ("copy", [ball("a", 0, 0, 0, 40), move("c", "a", 100, 0, 0, copy=True, count=1, new_ids=["b"])]),
                    ("row", [ball("a", 0, 0, 0, 40), move("c", "a", 100, 0, 0, copy=True, count=3, new_ids=["b", "c", "d"])]),
                    ("egg", [ball("a", 0, 0, 0, 40), dict(id="e", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[1, 1, 2])])):
    for kind in ("fillet", "chamfer"):
        for more in ({}, dict(outside=True), dict(stop_start=[20, 0, 21], stop_end=[19, 0, 25])):
            for a, b in (([20, 0, 20], [19, 0, 26]),):
                s = Session(None)
                op = dict(id="f", type=kind, targets=[dict(body="a", a=a, b=b)], **({"radius": 3} if kind == "fillet" else {"size": 3}), **more)
                s.sync(first + [op])
                print(what, kind, more, a, "->", say(s), flush=True)

print("== 3 balls", flush=True)
for what, centred, old in (("new", False, False), ("centred", True, False), ("before H861", False, True), ("before H861, centred", True, True)):
    path = os.path.join(tempfile.mkdtemp(), "m.FCStd")
    s = Session(path, fresh=True)
    ops = [ball("low", 0, 0, 0, 60), ball("top", 200, 0, 0, 40, centred)]
    s.sync(ops)
    if old:
        for b in ("low", "top"):
            for p in ("SSSits", "Sunk"):
                s.model.body(b).removeProperty(p)
        s.save(); s = Session(path)
        s.sync(ops)
        print("   has the property after opening:", hasattr(s.model.body("top"), "SSSits"))
    ops.append(move("m", "top", -200, 0, 60))
    s.sync(ops)
    print(what, say(s), "tied:", bool(tie_text(s.model.body("top"))), box(s, "top"), flush=True)
    s.sync(ops[:2]); print("   undone:", box(s, "top"), "tied:", bool(tie_text(s.model.body("top"))), flush=True)
    s.sync(ops)
    s.sync(ops + [move("m2", "low", 0, 0, 7)])
    print("   lower moved up 7:", box(s, "top"), flush=True)

print("== 4 lofts", flush=True)
for what, secs in (("two rects", [rect("r1", -20, -20, 40, 40, 0), rect("r2", -10, -10, 20, 20, 60)]),
                   ("three rects", [rect("r1", -20, -20, 40, 40, 0), rect("r2", -5, -10, 20, 20, 30), rect("r3", -15, -15, 30, 30, 80)])):
    for f in ((1, 1, 2), (2, 1, 1), (2, 1, 1.5)):
        for ruled in (False, True):
            s = Session(None)
            ops = secs + [dict(id="n", type="loft", sections=[dict(rect=r["id"]) for r in secs], ruled=ruled, body="a")]
            s.sync(ops)
            was = s.model.world_shape(s.model.body("a")).copy()
            s.sync(ops + [dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=list(f))])
            now = s.model.world_shape(s.model.body("a"))
            print(what, "ruled" if ruled else "smooth", f, say(s), "types", sorted({type(x.Surface).__name__ for x in was.Faces}),
                  "Scale step:", any(o.TypeId == "Part::Scale" for o in s.doc.Objects), "volume ratio", now.Volume / was.Volume, flush=True)
