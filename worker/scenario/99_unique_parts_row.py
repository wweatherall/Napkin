"""T565: "Unique parts" in Properties for a row: every edit on one board of it (one_board_list.py)."""
from scenario.one_board_list import each_kind
from scenario.outside_edits import IDS, LINE, RAIL

requires = ()


def run(ctx):
    each_kind(ctx, "row", RAIL + [LINE],
              dict(kind="row", source="rail", members=IDS))
