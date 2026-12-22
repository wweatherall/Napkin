"""A fillet, chamfer or screw hole made from outside a row with a copy off its line goes on the one copy picked (I103 (3), A52, A57) and
stays on that copy through what can happen to the row afterwards (worker/outside.py). The row itself still follows its
spacing after a copy was taken out of it and that was undone."""
from contextlib import closing
from pathlib import Path

from scenario.outside_edits import IDS, LINE, RAIL, check_kind
from session import Session

requires = ()


def run(ctx):
    off = dict(id="off", type="move", targets=["rail3"], vector=[0, 50, 0], detach=True)
    check_kind(ctx, "row with a copy off the line", RAIL + [LINE, off])
    with closing(Session(str(Path(ctx.TESTDIR) / "spacing-after-undo.FCStd"), fresh=True)) as s, \
            ctx.model("spacing after an undone detach"), ctx.affects(*IDS):
        base = RAIL + [LINE, off]
        for ops in (base, base + [dict(id="x", type="detach", targets=["rail2"])], base,
                    base + [dict(id="y", type="array_spacing", body="rail", row="row", vector=[95, 0, 0])]):
            s.sync(ops)
        left = s.model.world_shape(s.model.body("rail2")).BoundBox.XMin
        ctx.check("a copy taken out of the row and put back by Undo follows the row's new spacing", abs(left - 195) < 0.01, left)
