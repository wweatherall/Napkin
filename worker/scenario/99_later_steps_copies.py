"""H785: a size typed in Properties on a board that repeats (a row, one copy of it, a mirrored pair, a linked copy): the steps
after it follow on every copy (99_later_steps.py has the rest)."""
from contextlib import closing

from scenario.later_steps import board, fillet, Look, rail_ops, copies

requires = ()


def run(ctx):
    for part in (row, one_copy, mirrored_pair, linked_copies):
        part(ctx)


def row(ctx):
    made = lambda l: rail_ops(l) + [copies("row", "a", (0, 150, 0), ["b", "c"])]
    with closing(Look(ctx, "a row of rails", made(300.0))) as m:
        m.check("is a row", m.s.model.board("b").kind == "linear_station", m.s.model.board("b").kind)
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length, "b", "c")
            m.same_as(f"{length:g} long, every copy", made(length), "a", "b", "c")


def one_copy(ctx):
    """A fillet put on one copy from outside the row: it stays on that copy, at the end that moved."""
    def made(l):
        return board("a", (0, 0, 0), (l, 80), 20.0) + [
            copies("row", "a", (0, 150, 0), ["b", "c"]),
            fillet("f", "b", 5.0, ((l, 150, 0), (l, 150, 20)), ((0, 150, 20), (l, 150, 20)), outside=True)]
    with closing(Look(ctx, "one copy of a row rounded", made(300.0))) as m:
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length, "b", "c")
            m.same_as(f"the row {length:g} long", made(length), "a", "b", "c")


def mirrored_pair(ctx):
    made = lambda l: rail_ops(l) + [dict(id="mi", type="mirror", targets=["a"], new_ids=["b"], group="g",
                                        plane=dict(point=[600, 0, 0], normal=[1, 0, 0]))]
    with closing(Look(ctx, "a mirrored pair", made(300.0))) as m:
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length, "b")
            m.same_as(f"{length:g} long, both", made(length), "a", "b")


def linked_copies(ctx):
    made = lambda l: rail_ops(l) + [copies("cp", "a", (0, 0, 200), ["b"])]
    with closing(Look(ctx, "a linked copy", made(300.0))) as m:
        m.type("b", 1, "Constraints.Length", 420.0, "a")
        m.same_as("typed on the copy", made(420.0), "a", "b")
