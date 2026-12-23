"""A fillet, chamfer or screw hole made from outside a row of boards goes on the one copy picked (I103 (3), A52, A57) and
stays on that copy through what can happen to the row afterwards (worker/outside.py). A stopped cut and a chamfer to a
point go on one copy of a row or of a row of groups too."""
from contextlib import closing
from pathlib import Path

from scenario.outside_edits import LINE, PAIR, PAIR_COPY, PAIR_IDS, RAIL, check_kind, volumes
from session import Session

requires = ()


def run(ctx):
    check_kind(ctx, "row", RAIL + [LINE])
    edge = dict(body="rail2", a=[180, 100, 20], b=[220, 100, 20])
    stops = dict(stop_start=[190, 100, 20], stop_end=[210, 100, 20])
    cuts = {"stopped fillet": dict(id="e", type="fillet", radius=2, targets=[edge], outside=True, **stops),
            "stopped chamfer": dict(id="e", type="chamfer", size=2, targets=[edge], outside=True, **stops),
            "chamfer to a point": dict(id="e", type="chamfer", kind="point", targets=[edge], outside=True)}
    pairs = PAIR + [dict(PAIR_COPY, type="move", vector=[80, 0, 0])]
    for what, base in (("row", RAIL + [LINE]), ("row of pairs", pairs)):
        with closing(Session(str(Path(ctx.TESTDIR) / f"stopped-{what.replace(' ', '-')}.FCStd"), fresh=True)) as s, \
                ctx.model(f"stopped cuts on a {what}"):
            s.sync(base)
            before = volumes(s)
            for name, op in cuts.items():
                with ctx.affects(*PAIR_IDS):
                    s.sync(base + [op])
                done, after = s.status()[-1], volumes(s)
                lost = {b: round(before[b] - after[b], 3) for b in before}
                ctx.check(f"{name}: on the picked copy alone", done["status"] == "ok" and lost["rail2"] > 1
                          and not any(v for b, v in lost.items() if b != "rail2"), (done, lost))
                with ctx.affects(*PAIR_IDS):
                    s.sync(base)
