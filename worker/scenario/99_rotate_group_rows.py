"""A row of groups made with Group turns whole, like every other row, and goes on working as a row afterwards.

Its holders are `App::Placement` objects whose copies stand by expression, so what is checked is where every solid
lands: straight after the turn, and after each later change to the row, against the same change made before it."""
from contextlib import closing
import os



from common import V
from move import _same_world_solid
from rotate import turn_placement
from scenario.context import face
from scenario.outside_edits import PAIR, PAIR_COPY, PAIR_IDS, RAIL, TOP
from session import Session

requires = ()
CENTRE, ANGLE = [37, -20, 0], 30
ROW = dict(PAIR_COPY, type="move", vector=[80, 0, 0])
SPREAD = dict(PAIR_COPY, type="move", vector=[160, 0, 0], divide=True)
NUDGE = dict(id="n", type="move", targets=["rail2", "cap2"], vector=[7, 0, 0], detach=True)

def run(ctx):
    ctx.unchecked = True          # every board is compared below; the row's edits move boards their ops don't name
    try:
        _run(ctx)
    finally:
        ctx.unchecked = False


def _run(ctx):
    turn = turn_placement(V(*CENTRE), V(*TOP), ANGLE)
    spin = lambda targets, **more: dict(id="t", type="rotate", targets=targets, centre=CENTRE, axis=TOP, angle=ANGLE, **more)
    away = lambda v: list(turn.Rotation.multVec(V(*v)))

    def solids(s):
        return {b: s.model.world_shape(o).copy() for b, o in s.model.bodies().items()}

    def compare(name, s, plain, turned):
        """Every board of `turned` stands where `plain`'s does, turned."""
        s.sync(plain)
        ctx.check(f"{name}: works without the turn", s.status()[-1]["status"] == "ok", s.status()[-1])
        want = solids(s)
        s.sync(turned)
        ctx.check(f"{name}: accepted", all(r["status"] == "ok" for r in s.status()), s.status()[-1])
        got = solids(s)
        wrong = {}
        for bid, shape in want.items():
            shape.Placement = turn.multiply(shape.Placement)
            same, why = _same_world_solid(shape, got.get(bid))
            if not same:
                wrong[bid] = why
        ctx.check(f"{name}: every board where it belongs", not wrong and set(got) == set(want), wrong)

    with closing(Session(os.path.join(ctx.TESTDIR, "turned-groups.FCStd"), fresh=True)) as s:
        for label, row in (("x2", PAIR + [ROW]), ("/2", PAIR + [SPREAD]), ("nudged", PAIR + [ROW, NUDGE])):
            compare(f"{label}, whole row", s, row, row + [spin(PAIR_IDS)])
        mirrored = RAIL + [dict(id="mi", type="mirror", targets=["rail"], new_ids=["cap"], group="a1",
                                plane=dict(point=[160, 0, 0], normal=[1, 0, 0])), dict(ROW, vector=[0, 80, 0])]
        compare("a row of mirrored pairs", s, mirrored, mirrored + [spin(PAIR_IDS)])
        gap = lambda v: dict(id="sp", type="array_spacing", body="rail", row="row", vector=v)
        compare("a row of mirrored pairs, then spaced", s, mirrored + [gap([0, 95, 0])],
                mirrored + [spin(PAIR_IDS), gap(away([0, 95, 0]))])
        row = PAIR + [ROW]
        compare("one group picked from outside", s, row, row + [spin(["rail", "cap"])])
        compare("one copied group picked", s, row, row + [spin(["rail2", "cap2"])])
        s.sync(row)
        before = solids(s)
        s.sync(row + [spin(PAIR_IDS)])
        s.sync(row)
        ctx.check("undo puts every board back", all(_same_world_solid(before[b], g)[0] for b, g in solids(s).items()), "")

        move = lambda v: dict(id="m", type="move", targets=PAIR_IDS, selection=True, vector=v)
        compare("then moved", s, row + [move([15, 25, 5])], row + [spin(PAIR_IDS), move(away([15, 25, 5]))])
        gap = lambda v: dict(id="sp", type="array_spacing", body="rail", row="row", vector=v)
        compare("then spaced", s, row + [gap([95, 0, 0])], row + [spin(PAIR_IDS), gap(away([95, 0, 0]))])
        nudge = lambda v: dict(NUDGE, vector=v)
        compare("then a copy nudged", s, row + [nudge([7, 0, 0])], row + [spin(PAIR_IDS), nudge(away([7, 0, 0]))])
        gone = dict(id="x", type="delete", targets=["rail", "cap"])
        compare("then the first group deleted", s, row + [gone], row + [spin(PAIR_IDS), gone])
        compare("the first group deleted, then turned", s, row + [gone], row + [gone, spin(PAIR_IDS[2:])])
        cut = dict(id="hole", type="hole", center=[120, 115, 20], diameter=4)
        at = lambda p: list(turn.multVec(V(*p)))
        compare("then a hole in the board", s,
                row + [dict(cut, face=face("rail", [0, 0, -1], [120, 115, 20]))],
                row + [spin(PAIR_IDS), dict(cut, center=at([120, 115, 20]), face=face("rail", [0, 0, -1], at([120, 115, 20])))])

        s.sync(row + [spin(["rail2", "cap2"], detach=True)])
        alone = solids(s)
        ctx.check("one group turned inside leaves the others alone", s.status()[-1]["status"] == "ok"
                  and all(_same_world_solid(before[b], alone[b])[0] == (b not in ("rail2", "cap2")) for b in before), s.status()[-1])

        s.sync(row + [spin(PAIR_IDS)])
        saved = solids(s)
        s.save(ctx.TESTDIR)
    with closing(Session(os.path.join(ctx.TESTDIR, "turned-groups.FCStd"))) as again:
        opened = solids(again)
        ctx.check("a saved file opens with the row turned", set(opened) == set(saved)
                  and all(_same_world_solid(saved[b], opened[b])[0] for b in saved), "")
        again.sync(row + [spin(PAIR_IDS), dict(id="sp", type="array_spacing", body="rail", row="row", vector=away([95, 0, 0]))])
        ctx.check("and its spacing still changes", again.status()[-1]["status"] == "ok"
                  and not _same_world_solid(saved["cap3"], solids(again)["cap3"])[0], again.status()[-1])
