"""H785: sizes typed on a tabletop with every edge rounded, a rail with a tenon and a lap at its far end, a post moved on its
face, and an arm tied to a wall that moves (99_later_steps.py has the rest)."""
from contextlib import closing

from scenario.context import face
from scenario.later_steps import board, pull, fillet, Look, round_all, rail_ops

requires = ()


def run(ctx):
    for part in (tabletop, far_end, hole_run, moved_on_its_face, tied_pull):
        part(ctx)


def tabletop(ctx):
    """All twelve edges rounded, as a click on the top does."""
    top = lambda l, w, t: board("t", (0, 0, 0), (l, w), t) + [round_all("f", "t", l, w, t, 6.35)]
    with closing(Look(ctx, "a rounded tabletop", top(914.4, 508.0, 19.05))) as m:
        for what, n, prop, value, size in (("40 in long", 1, "Constraints.Length", "40", (1016.0, 508.0, 19.05)),
                                           ("30 in long", 1, "Constraints.Length", "30", (762.0, 508.0, 19.05)),
                                           ("24 in wide", 1, "Constraints.Width", "24", (914.4, 609.6, 19.05)),
                                           ("1 in thick", 1, "Length", "1", (914.4, 508.0, 25.4))):
            m.type("t", n, prop, value, unit="in")
            m.same_as(what, top(*size), "t")


def far_end(ctx):
    with closing(Look(ctx, "a rail", rail_ops(300.0))) as m:
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length)
            m.same_as(f"{length:g} long: its tenon and lap at the end, the rest where it was", rail_ops(length), "a")


def hole_run(ctx):
    """Two pockets that share one drawing (Hole run), with a peg on the floor of each: deeper, both floors go."""
    def made(depth):
        ops = board("a", (0, 0, 0), (200, 100), 30.0)
        for i, x in enumerate((20, 120)):
            ops += pull(f"c{i}", "a", (0, 0, 1), (x, 20, 30), (50, 50), -depth)
        for i, x in enumerate((30, 130)):
            ops += pull(f"p{i}", "a", (0, 0, 1), (x, 30, 30 - depth), (10, 10), 5.0)
        return ops
    with closing(Look(ctx, "two pockets in one step", made(10.0))) as m:
        m.type("a", 2, "Length", 16.0)
        m.same_as("16 deep: both pegs on their floors", made(16.0), "a")


def moved_on_its_face(ctx):
    """A drawing's own place typed: what was made from it takes along what stands on it, and its fillet."""
    def made(y):
        return board("a", (0, 0, 0), (200, 200), 10.0) + pull("post", "a", (0, 0, 1), (50, y, 10), (30, 30), 40.0) \
            + pull("peg", "a", (0, 0, 1), (60, y + 5, 50), (10, 10), 12.0) + pull("arm", "a", (1, 0, 0), (80, y + 5, 20), (10, 10), 25.0) \
            + [fillet("f", "a", 2.0, ((50, y, 10), (50, y, 50)), ((60, y + 5, 62), (70, y + 5, 62)), ((50, y, 10), (80, y, 10)))]
    with closing(Look(ctx, "a post on a base", made(40.0))) as m:
        m.type("a", 2, "Placement.Base.y", 90.0)
        m.same_as("moved along", made(90.0), "a")


def tied_pull(ctx):
    """The pull's length comes from another board: move that board and the end goes, with what is on it."""
    def made(far, reach):
        ops = board("a", (0, 0, 0), (100, 100), 20.0) + board("wall", (far, -50, 0), (20, 200), 20.0)
        ops += pull("arm", "a", (1, 0, 0), (100, 30, 5), (40, 10), reach)
        ops[-1]["to_face"] = face("wall", (-1, 0, 0), (far, 0, 10))
        return ops + pull("up", "a", (0, 0, 1), (reach + 80, 30, 15), (20, 40), 12.0) + [
            fillet("f", "a", 2.0, ((100, 30, 15), (reach + 80, 30, 15)), ((reach + 100, 30, 27), (reach + 100, 70, 27)))]
    with closing(Look(ctx, "an arm tied to a wall", made(300.0, 200.0))) as m:
        for by in (60.0, -50.0):
            with ctx.affects("a"):
                m.s.sync(m.ops + [dict(id="mv", type="move", targets=["wall"], vector=[by, 0, 0])])
            m.same_as(f"the wall moved {by:g}", made(300.0 + by, 200.0 + by), "a")
