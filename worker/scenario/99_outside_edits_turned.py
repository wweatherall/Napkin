"""A fillet, chamfer or screw hole made from outside a turned row goes on the one copy picked (I103 (3), A52, A57) and
stays on that copy through what can happen to the row afterwards (worker/outside.py)."""
from scenario.outside_edits import IDS, RAIL, TURN, check_kind

requires = ()


def run(ctx):
    turn = dict(TURN, id="row", targets=["rail"], copy=True, count=2, new_ids=IDS[1:])
    check_kind(ctx, "turned row", RAIL + [turn], turned=True)
