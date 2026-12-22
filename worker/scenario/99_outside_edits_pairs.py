"""A fillet, chamfer or screw hole made from outside a row of groups goes on the one copy picked (I103 (3), A52, A57) and
stays on that copy through what can happen to the row afterwards (worker/outside.py)."""
from scenario.outside_edits import PAIR, PAIR_COPY, check_kind

requires = ()


def run(ctx):
    check_kind(ctx, "row of pairs", PAIR + [dict(PAIR_COPY, type="move", vector=[80, 0, 0])], pair=True)
