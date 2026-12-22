"""An edit from outside on the original of a mirrored pair stays off its mirror (scenario/mirrored_edits.py)."""
from scenario.mirrored_edits import check

requires = ()


def run(ctx):
    check(ctx, "mirrored board's original", "rail2")
