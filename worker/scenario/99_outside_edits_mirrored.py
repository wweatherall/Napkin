"""An edit from outside on the mirrored board of a pair stays off its original, and on each of four boards mirrored twice a
drawn cut, a through cut and a pull change that board alone (scenario/mirrored_edits.py)."""
from contextlib import closing
import os

from scenario.context import face
from scenario.mirrored_edits import check
from scenario.outside_edits import RAIL, TOP, volumes
from session import Session

requires = ()


def run(ctx):
    check(ctx, "mirrored board", "rail")
    four = RAIL + [dict(id="m", type="mirror", targets=["rail"], new_ids=["right"], group="mg",
                        plane=dict(point=[300, 0, 0], normal=[1, 0, 0])),
                   dict(id="m2", type="mirror", targets=["rail", "right"], new_ids=["back", "far"], group="mg2",
                        plane=dict(point=[0, 500, 0], normal=[0, 1, 0]))]
    place = {"rail": (118, 114), "right": (482, 114), "back": (118, 886), "far": (482, 886)}
    with closing(Session(os.path.join(ctx.TESTDIR, "four.FCStd"), fresh=True)) as s, ctx.model("a board mirrored twice"):
        for bid, (x, y) in place.items():
            for name, push, lost in (("cut", dict(distance=-5), 500), ("through cut", dict(distance=-12, through=True), 1200),
                                     ("pull", dict(distance=5), -500)):
                s.sync(four)
                before = volumes(s)
                s.sync(four + [dict(id="q", type="rect", plane=dict(on=face(bid, TOP, [x, y, 32])), size=[10, 10]),
                               dict(push, id="e", type="push_pull", target=dict(rect="q"), outside=True)])
                change = {b: round(before[b] - v, 2) for b, v in volumes(s).items()}
                ctx.check(f"a {name} on '{bid}' alone", s.status()[-1]["status"] == "ok"
                          and change == {b: lost if b == bid else 0 for b in place}, (change, s.status()[-1]))
