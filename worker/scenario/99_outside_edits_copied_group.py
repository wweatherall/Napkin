"""A fillet, chamfer or screw hole made from outside a copied group goes on the one board picked (I103 (3), A52), and stays
on it through what can happen to the groups afterwards. A loose copy has no outside: every copy changes."""
from contextlib import closing
from pathlib import Path

from scenario.context import face
from scenario.outside_edits import PAIR, RAIL, TURN, check_kind, volumes
from session import Session

requires = ()

HOLE = dict(id="e", type="hole", face=face("rail", [0, 0, -1], [120, 115, 20]), center=[120, 115, 20], diameter=4,
            outside=True)


def run(ctx):
    turn = dict(TURN, id="row", targets=["rail", "cap"], copy=True, count=1, groups={"a1": ["a2"]}, new_ids=["rail2", "cap2"])
    check_kind(ctx, "copied group", PAIR + [turn], pair=True, turned=True, row=False)
    loose = dict(id="m", type="move", targets=["rail"], vector=[80, 0, 0], copy=True, new_ids=["rail2"])
    for what, ops in (("the original of a loose copy", [loose]),):
        with closing(Session(str(Path(ctx.TESTDIR) / f"no-outside-{what.replace(' ', '-')}.FCStd"), fresh=True)) as s, \
                ctx.model(f"no outside: {what}"):
            s.sync(RAIL + ops)
            before = volumes(s)
            with ctx.affects("rail", "rail2"):
                s.sync(RAIL + ops + [HOLE])
            after = volumes(s)
            lost = [round(before[b] - after[b], 2) for b in sorted(before)]
            ctx.check(f"{what} has no outside: both change", s.status()[-1]["status"] == "ok" and len(lost) == 2
                      and lost[0] == lost[1] > 1, (lost, [r for r in s.status() if r["status"] != "ok"]))
    with closing(Session(str(Path(ctx.TESTDIR) / "copy-in-group.FCStd"), fresh=True)) as s, ctx.model("a board copied in its group"):
        s.sync(PAIR)
        place = lambda: s.model.world_shape(s.model.body("rail")).BoundBox.YMin
        there = place()
        s.sync(PAIR + [dict(loose, vector=[0, 200, 0])])
        ctx.check("copying a board in a group leaves it where it was", s.status()[-1]["status"] == "ok"
                  and abs(place() - there) < 1e-6, (there, place()))
