"""T565: "Unique parts" in Properties for a row of groups: every edit on one board of it (one_board_list.py)."""
from scenario.one_board_list import each_kind
from scenario.outside_edits import PAIR, PAIR_COPY, PAIR_IDS

requires = ()


def run(ctx):
    each_kind(ctx, "row of groups", PAIR + [dict(PAIR_COPY, type="move", vector=[80, 0, 0])],
              dict(kind="row", source="rail", members=PAIR_IDS))
