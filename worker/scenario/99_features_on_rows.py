"""A fillet, chamfer, screw hole or edge profile on a board in a native row goes under the row's pattern, so every copy
gets it (I103), whichever copy was picked; also under the screw holes already there (T415), and after a rebuild."""
from contextlib import closing
from pathlib import Path

from scenario.context import face
from session import Session

requires = ()

TOP = [0, 0, 1]
IDS = ["rail", "rail2", "rail3"]
RAIL = [dict(id="r", type="rect", plane=dict(normal=TOP, origin=[100, 100, 20]), size=[40, 30]),
        dict(id="p", type="new_board", target=dict(rect="r"), distance=12, body="rail")]
ROWS = {
    "linear": dict(id="row", type="move", targets=["rail"], vector=[80, 0, 0], copy=True, count=2, new_ids=IDS[1:]),
    "polar": dict(id="row", type="rotate", targets=["rail"], centre=[0, 0, 0], axis=TOP, angle=90, copy=True, count=2,
                  new_ids=IDS[1:]),
}


def features(bid, dx):
    """The same edit of the rail's top front edge (or its top), on the copy `bid`, `dx` along the row."""
    edge = dict(body=bid, a=[100 + dx, 100, 32], b=[140 + dx, 100, 32])
    top = face(bid, TOP, [120 + dx, 115, 32])
    return {
        "fillet": dict(id="e", type="fillet", radius=2, targets=[edge]),
        "chamfer": dict(id="e", type="chamfer", size=2, targets=[edge]),
        "hole": dict(id="e", type="hole", face=top, center=[120 + dx, 115, 32], diameter=4),
        "profile_cut": dict(id="e", type="profile_cut", face=top, targets=[edge], profile=dict(name="cove"), size=4),
        "profile_cut outline": dict(id="e", type="profile_cut", face=top, profile=dict(name="ogee"), size=4),
    }


def volumes(s):
    return {bid: s.model.world_shape(obj).Volume for bid, obj in s.model.bodies().items()}


def run(ctx):
    n = 0
    for kind, row in ROWS.items():
        picks = [("rail", 0), ("rail2", 80)] if kind == "linear" else [("rail", 0)]
        for bid, dx in picks:
            for name, op in features(bid, dx).items():
                for drilled in (False, True):
                    n += 1
                    drill = [dict(id="d", type="hole", face=face("rail", TOP, [110, 122, 32]), center=[110, 122, 32],
                                  diameter=3)] if drilled else []
                    base = RAIL + [row] + drill
                    title = f"{name} on {bid} of a {kind} row{' with a hole in it' if drilled else ''}"
                    path = str(Path(ctx.TESTDIR) / f"features-on-rows-{n}.FCStd")
                    with closing(Session(path, fresh=True)) as s, ctx.model(title):
                        s.sync(base)
                        before = volumes(s)
                        with ctx.affects(*IDS):
                            s.sync(base + [op])
                        done = s.applied[-1]
                        after = volumes(s)
                        lost = [round(before[b] - after.get(b, 0), 4) for b in IDS]
                        ctx.check(f"{title}: accepted", done["status"] == "ok", done.get("message"))
                        ctx.check(f"{title}: every copy loses the same", lost[0] > 1 and max(lost) - min(lost) < 1e-3, lost)
                        body = s.model.definition(s.model.body("rail"))
                        ctx.check(f"{title}: the pattern still shows, as three solids",
                                  body.Tip.TypeId.endswith("Pattern") and len(body.Tip.Shape.Solids) == 3
                                  and abs(body.Tip.Shape.Volume - sum(after.values())) < 1e-2,
                                  (body.Tip.TypeId, len(body.Tip.Shape.Solids)))
                        with ctx.affects(*IDS):
                            s.sync(base)
                        back = volumes(s)
                        ctx.check(f"{title}: undo gives every copy back",
                                  all(abs(back[b] - before[b]) < 1e-3 for b in IDS), back)
