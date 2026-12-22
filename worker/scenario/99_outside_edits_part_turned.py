"""A fillet, chamfer or screw hole made from outside a turned row of groups held in one App::Part (a piece pulled off a board
makes one) goes on the one board picked, and stays on it through what can happen to the row (worker/outside.py)."""
from scenario.context import face
from scenario.outside_edits import PAIR_COPY, RAIL, TOP, TURN, check_kind

requires = ()

PULLED = RAIL + [dict(id="cr", type="rect", plane=dict(on=face("rail", TOP, [120, 115, 32])), size=[20, 15]),
                 dict(id="cp", type="new_board", target=dict(rect="cr"), distance=10, body="cap", group="a1")]


def run(ctx):
    turn = {**{k: v for k, v in PAIR_COPY.items() if k != "selection"}, **TURN}
    check_kind(ctx, "turned row of part groups", PULLED + [turn], pair=True, turned=True)
