"""T565: "Unique parts" in Properties for a mirrored pair: every edit on one board of it (one_board_list.py)."""
from scenario.one_board_list import X, each_kind
from scenario.outside_edits import IDS, RAIL

requires = ()
MIRROR = dict(id="m", type="mirror", targets=["rail"], new_ids=["rail2"], group="mg",
              plane=dict(point=[X, 0, 0], normal=[1, 0, 0]))


def run(ctx):
    each_kind(ctx, "mirrored pair", RAIL + [MIRROR],
              dict(kind="assembly", source="mg", members=IDS[:2]))
