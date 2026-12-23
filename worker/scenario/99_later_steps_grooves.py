"""H797, T566: a groove drawn the whole length of a board grows and shrinks with it. A typed size on the board moves the end
the groove reaches, so the groove's own sketch changes with it (I147). Each board is edited to a new size and must equal the
same board drawn at that size from the start (99_later_steps.py has the rest)."""
from contextlib import closing
import os
import tempfile

from scenario.later_steps import board, pull, copies, Look
from session import Session

requires = ()


def run(ctx):
    for part in (full_length, width, short_of_ends, row, saved):
        part(ctx)


def groove_ops(length, width=80.0, cut=6.0):
    """A rail with a groove along its top, from one end to the other."""
    return board("a", (0, 0, 0), (length, width), 20.0) + pull("g", "a", (0, 0, 1), (0, width / 2 - 4, 20), (length, 8), -cut)


def dado_ops(width, length=300.0, cut=6.0):
    """A rail with a dado across its top, from one edge to the other."""
    return board("a", (0, 0, 0), (length, width), 20.0) + pull("d", "a", (0, 0, 1), (100, 0, 20), (10, width), -cut)


def full_length(ctx):
    with closing(Look(ctx, "a rail with a groove its whole length", groove_ops(300.0))) as m:
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length, "a")
            m.same_as(f"{length:g} long, the groove too", groove_ops(length), "a")


def width(ctx):
    with closing(Look(ctx, "a rail with a dado across its width", dado_ops(80.0))) as m:
        for w in (100.0, 60.0):
            m.type("a", 1, "Constraints.Width", w, "a")
            m.same_as(f"{w:g} wide, the dado too", dado_ops(w), "a")


def short_of_ends(ctx):
    """A groove that stops a set distance short of both ends has nothing on them: it stays where it was drawn."""
    def made(l):
        """The rail at `l`, the groove where it was drawn on a 300 rail: 280 long, 10 in from the left end."""
        return board("a", (0, 0, 0), (l, 80), 20.0) + pull("g", "a", (0, 0, 1), (10, 36, 20), (280.0, 8), -6.0)
    with closing(Look(ctx, "a groove stopping short of both ends", made(300.0))) as m:
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length, "a")
            m.same_as(f"{length:g} long, the groove where it was drawn", made(length), "a")


def row(ctx):
    """A row of rails: each copy's groove follows the length typed on the row."""
    made = lambda l: groove_ops(l) + [copies("row", "a", (0, 150, 0), ["b", "c"])]
    with closing(Look(ctx, "a row of grooved rails", made(300.0))) as m:
        for length in (420.0, 200.0):
            m.type("a", 1, "Constraints.Length", length, "a", "b", "c")
            m.same_as(f"{length:g} long, every copy", made(length), "a", "b", "c")


def saved(ctx):
    """Saved after the change and reopened: the groove is still the length of its rail, and it goes on following."""
    path = os.path.join(tempfile.mkdtemp(dir=ctx.TESTDIR), "groove.FCStd")
    with closing(Look(ctx, "a groove saved after the change", groove_ops(300.0))) as m:
        m.type("a", 1, "Constraints.Length", 420.0, "a")
        ops, now = [e["op"] for e in m.s.applied], m.facts("a")
        m.s.path = path
        m.s.save()
        m.s.close()
        m.s = Session(path)
        m.check("reopens as it was", m.facts("a") == now, (now, m.facts("a")))
        m.ops = ops
        m.type("a", 1, "Constraints.Length", 200.0, "a")
        m.same_as("and the groove still follows", groove_ops(200.0), "a")
