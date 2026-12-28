"""Scale several boards at once (H856, T610): rows, mirrored pairs, linked copies, trims, fits and joints keep fitting. Each
model is drawn again at the new size from the start and the two compared (P21's FreeCAD half); what can't be done says so
and leaves nothing behind (G10). William's whole door is measured by probes/H856-whole-door."""
import json
import os
import tempfile
from contextlib import closing
from importlib import import_module
from pathlib import Path

from scenario.context import face
from scenario.later_steps import Look, board, hole, pull
from session import Session

one_board = import_module("scenario.99_scale")
Scaled, scale = one_board.Scaled, one_board.scale
requires = ()
WAYS = ((2, 1, 1), (1, 1.5, 1), (1, 1, 1.25), (0.5, 0.5, 0.5))
TIES = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True, move_unties=True,
            property_edit_unties=True, move_snap_ties=False)


def run(ctx):
    for part in (rows, turned_rows, half_a_row, mirrored_pairs, copies_apart, copies_turned, trims, left_out_and_hidden, fits, tenons, tied_boards,
                 bookshelf, panel_in_grooves, a_round_tenon, drawings, one_copy_alone, groups, undone_and_reopened, twice):
        part(ctx)


def every_way(ctx, name, made, bids, ways=WAYS, anchor=(0, 0, 0), **more):
    """`made(kx, ky, kz)` drawn at 1, all of it scaled each way, is what it would be drawn at that size."""
    for k in ways:
        with closing(Scaled(ctx, f"{name} {k}", made(1, 1, 1))) as m:
            m.scale(*bids, targets=bids, anchor=anchor, factors=k, **more)
            m.same_as("as if drawn at that size", made(*k), *bids)


def box(bid, k, at, size):
    """A board drawn `at` x, y, z and `size` x, y, z, all stretched."""
    x, y, z = [p * f for p, f in zip(at, k)]
    return board(bid, (x, y, z), (size[0] * k[0], size[1] * k[1]), size[2] * k[2])


def move(oid, bids, by, **more):
    return dict(id=oid, type="move", targets=list(bids), vector=list(by), **more)


def copy(oid, bids, by, new, count=1, **more):
    return move(oid, bids, by, copy=True, count=count, new_ids=list(new), **more)


def rows(ctx):
    """1: a row scales whole, its spacing too, and the count stays: along the row, across it, askew, and nudged."""
    row4 = ("a", "a2", "a3", "a4")
    def straight(*k):
        return box("a", k, (10, 20, 0), (100, 50, 20)) + [copy("rw", ["a"], (0, 80 * k[1], 0), row4[1:], 3)]
    every_way(ctx, "a row", straight, row4)

    def askew(*k):
        return box("a", k, (0, 0, 0), (100, 50, 20)) + [copy("rw", ["a"], (120 * k[0], 90 * k[1], 0), row4[1:], 3)]
    every_way(ctx, "a row at a slant", askew, row4)

    def nudged(*k):
        return straight(*k) + [move("nd", ["a3"], (15 * k[0], 0, 0))]
    every_way(ctx, "a row with a copy out of line", nudged, row4)

    def pieces(*k):         # a component of two boards, repeated
        return box("a", k, (0, 0, 0), (100, 50, 20)) + box("b", k, (0, 0, 20), (30, 50, 40)) + [
            dict(id="g", type="make_assembly", targets=["a", "b"], new_id="A1"),
            copy("rw", ["a", "b"], (0, 80 * k[1], 0), ("a2", "b2", "a3", "b3"), 2)]
    every_way(ctx, "a row of a group", pieces, ("a", "b", "a2", "b2", "a3", "b3"))

    with closing(Scaled(ctx, "a row with a board beside it", straight(1, 1, 1) + box("c", (1, 1, 1), (200, 0, 0), (50, 310, 20)))) as m:
        m.scale(*row4, "c", targets=[*row4, "c"], anchor=(0, 310, 0), factors=(1, 1.5, 1))
        m.same_as("stretched from the far end, its last copy still level with the board's end",
                  row_at(-155), *row4, "c")


def row_at(y):
    return board("a", (10, 30 + y, 0), (100, 75), 20.0) + [copy("rw", ["a"], (0, 120, 0), ("a2", "a3", "a4"), 3)] \
        + board("c", (200, y, 0), (50, 465), 20.0)


def turned_rows(ctx):
    """A row round a middle scales evenly, or along what it turns about; across it each copy would need its own shape."""
    legs = ("a", "a2", "a3", "a4")
    def made(*k):
        return box("a", k, (100, -20, 0), (60, 40, 20)) + [
            dict(id="rw", type="rotate", targets=["a"], centre=[0, 0, 0], axis=[0, 0, 1], angle=90, copy=True, count=3,
                 new_ids=list(legs[1:]))]
    every_way(ctx, "a turned row", made, legs, ways=((1.5, 1.5, 1.5), (1, 1, 2), (2, 2, 1)))
    with closing(Scaled(ctx, "a turned row", made(1, 1, 1))) as m:
        before = m.facts("a2")
        m.refused("stretched across it", m.scale(*legs, targets=legs, anchor=(0, 0, 0), factors=(2, 1, 1)), before, "a2",
                  "evenly")


def half_a_row(ctx):
    """Some copies of a row with another board: the rest would have to move too, so it says to select the row whole."""
    ops = board("a", (0, 0, 0), (100, 50), 20.0) + [copy("rw", ["a"], (0, 80, 0), ("a2", "a3"), 2)] \
        + board("c", (200, 0, 0), (50, 210), 20.0)
    with closing(Scaled(ctx, "half a row", ops)) as m:
        before = m.facts("a2")
        m.refused("two copies and a board", m.scale(targets=["a", "a2", "c"], anchor=(0, 0, 0), factors=(1, 2, 1)), before,
                  "a2", "whole row")


def mirrored_pairs(ctx):
    """2: the mirror plane goes with them, and the two stay mirror images."""
    def made(*k):
        ops = box("a", k, (10, 0, 0), (100, 50, 20)) + [hole("h", "a", (0, 0, 1), (30, 20, 20 * k[2]))]
        ops[-1]["face"]["point"][0] = 10 * k[0] + 20
        return ops + [dict(id="m", type="mirror", targets=["a"], new_ids=["b"], plane=dict(point=[0, 90 * k[1], 0], normal=[0, 1, 0]))]
    every_way(ctx, "a mirrored pair", made, ("a", "b"), ways=((2, 1, 1), (1, 1.5, 1), (1, 1, 1.25)))
    def copied(*k):         # copying the pair makes links of the original
        return made(*k) + [copy("cp", ["a", "b"], (0, 0, 60 * k[2]), ["c", "d"])]
    every_way(ctx, "a mirrored pair copied", copied, ("a", "b", "c"), ways=((2, 1, 1), (1, 1, 1.25)))
    # the plane must keep facing its way: at a slant, one axis alone would skew the image
    import math
    c = math.cos(math.radians(30)), math.sin(math.radians(30))
    slant = board("a", (0, 0, 0), (100, 50), 20.0) + [dict(id="m", type="mirror", targets=["a"], new_ids=["b"],
                                                           plane=dict(point=[-60, 0, 0], normal=[c[0], c[1], 0]))]
    with closing(Scaled(ctx, "mirrored at a slant", slant)) as m:
        before = m.facts("b")
        m.refused("one axis", m.scale("a", "b", targets=["a", "b"], anchor=(0, 0, 0), factors=(2, 1, 1)), before, "b", "angle")
        m.scale("a", "b", targets=["a", "b"], anchor=(0, 0, 0), factors=(2, 2, 2))
        m.check("evenly", m.s.status()[-1]["status"] == "ok" and abs(m.facts("b")[0] - 8 * before[0]) < 0.1, m.s.status()[-1])


def copies_apart(ctx):
    """Linked copies at different places: the shape they share grows once, each place goes where the scale sends it."""
    def made(*k):
        return box("a", k, (30, 10, 0), (100, 50, 20)) + [copy("cp", ["a"], (40 * k[0], 100 * k[1], 60 * k[2]), ["a2"])] \
            + box("c", k, (0, 200, 0), (50, 60, 20))
    every_way(ctx, "linked copies apart", made, ("a", "a2", "c"))
    with closing(Scaled(ctx, "one of two linked copies, with a board", made(1, 1, 1))) as m:
        m.scale("a", "a2", "c", targets=["a", "c"], anchor=(0, 0, 0), factors=(2, 1, 1))
        a, b = m.facts("a"), m.facts("a2")
        m.check("the copy left out takes the size too, standing where it was", m.s.status()[-1]["status"] == "ok"
                and a[7] - a[4] == b[7] - b[4] == 200 and b[4] == 70, (m.s.status()[-1], a, b))


def copies_turned(ctx):
    """A copy turned a quarter would need another shape for a one-axis stretch; evenly it goes."""
    ops = board("a", (0, 0, 0), (100, 50), 20.0) + [
        copy("cp", ["a"], (0, 100, 0), ["a2"]),
        dict(id="t", type="rotate", targets=["a2"], centre=[0, 100, 0], axis=[0, 0, 1], angle=90)]
    with closing(Scaled(ctx, "linked copies turned", ops)) as m:
        before = m.facts("a2")
        m.refused("one axis", m.scale("a", "a2", targets=["a", "a2"], anchor=(0, 0, 0), factors=(2, 1, 1)), before, "a2",
                  "linked copies", "unique")
        m.scale("a", "a2", targets=["a", "a2"], anchor=(0, 0, 0), factors=(2, 2, 2))
        now = m.facts("a2")
        m.check("evenly", m.s.status()[-1]["status"] == "ok" and all(abs(p * 2 - q) < 0.03 for p, q in zip(before[1:10], now[1:10])),
                (m.s.status()[-1], before, now))


def crossing(*k):
    """A rail through a post, the post cut by it, live."""
    return box("post", k, (0, 0, 0), (60, 60, 300)) + box("rail", k, (-50, 15, 100), (200, 30, 80))


def trims(ctx):
    """A trim between two scaled boards cuts where its cutter is now; a cutter left out is named."""
    trim = [dict(id="tr", type="solid", kind="trim", targets=["rail", "post"], cutters=1, follow=True)]
    every_way(ctx, "a trimmed post", lambda *k: crossing(*k) + trim, ("post", "rail"))

    def pair(*k):           # one rail cuts a post and its linked copy, each where it crosses
        return crossing(*k) + [copy("cp", ["post"], (90 * k[0], 0, 0), ["post2"]),
                               dict(id="tr", type="solid", kind="trim", targets=["rail", "post", "post2"], cutters=1, follow=True)]
    every_way(ctx, "two linked posts trimmed", pair, ("post", "post2", "rail"))
    with closing(Scaled(ctx, "a trimmed post", crossing(1, 1, 1) + trim + board("c", (300, 0, 0), (50, 50), 20.0))) as m:
        before = m.facts("post")
        m.refused("without what cuts it", m.scale("post", "c", targets=["post", "c"], anchor=(0, 0, 0), factors=(1, 1, 2)),
                  before, "post", "with it")


def left_out_and_hidden(ctx):
    """What cuts a board is hidden, so a box round everything misses it: the refusal says to show it."""
    ops = crossing(1, 1, 1) + [dict(id="tr", type="solid", kind="trim", targets=["rail", "post"], cutters=1, follow=True),
                               dict(id="hd", type="hide", targets=["rail"], hidden=True)] + board("c", (300, 0, 0), (50, 50), 20.0)
    with closing(Scaled(ctx, "a post cut by a hidden rail", ops)) as m:
        before = m.facts("post")
        m.refused("the rail left out", m.scale("post", "c", targets=["post", "c"], anchor=(0, 0, 0), factors=(1, 1, 2)),
                  before, "post", "hidden", "show it")


def fits(ctx):
    """3: a board fitted to a face of another still reaches it, and still follows it afterwards."""
    def made(*k):
        return box("shelf", k, (0, 0, 100), (200, 100, 20)) + box("leg", k, (50, 30, 0), (40, 40, 60)) + [
            dict(id="ft", type="fit", body="leg", target_body="shelf", axis=2, fit_mode=0,
                 face=dict(normal=[0, 0, -1], point=[70 * k[0], 50 * k[1], 100 * k[2]]))]
    every_way(ctx, "a leg fitted to a shelf", made, ("shelf", "leg"))
    with closing(Scaled(ctx, "a leg fitted to a shelf", made(1, 1, 1))) as m:
        m.scale("shelf", "leg", targets=["shelf", "leg"], anchor=(0, 0, 0), factors=(1, 1, 1.5))
        ops = [e["op"] for e in m.s.applied]
        with ctx.affects("shelf", "leg"):
            m.s.sync(ops + [move("up", ["shelf"], (0, 0, 25))])
        m.check("raised after: the leg still reaches it", m.s.status()[-1]["status"] == "ok" and m.facts("leg")[9] == 175,
                (m.s.status()[-1], m.facts("leg")))


def joined(*k):
    """A stile with a mortise and a rail with its tenon in it."""
    x, y, z = k
    ops = box("stile", k, (0, 0, 0), (60, 40, 400)) + box("rail", k, (60, 0, 100), (200, 40, 80))
    ops += pull("mo", "stile", (1, 0, 0), (60 * x, 12 * y, 110 * z), (16 * y, 60 * z), -30.0 * x)
    ops += pull("te", "rail", (-1, 0, 0), (60 * x, 28 * y, 110 * z), (16 * y, 60 * z), 30.0 * x)
    return ops


def tenons(ctx):
    """3: a tenon and its mortise grow together: no gap, no overlap, the shoulder on the stile."""
    for k in WAYS:
        with closing(Scaled(ctx, f"a tenon in its mortise {k}", joined(1, 1, 1))) as m:
            m.scale("stile", "rail", targets=["stile", "rail"], anchor=(0, 0, 0), factors=k)
            m.same_as("as if drawn at that size", joined(*k), "stile", "rail")
            a, b = [m.s.model.world_shape(m.s.model.body(x)) for x in ("stile", "rail")]
            m.check("the tenon fills its mortise", a.common(b).Volume < 0.01
                    and abs(a.fuse(b).Volume - (60 * 400 + 200 * 80) * 40 * k[0] * k[1] * k[2]) < 0.1, a.common(b).Volume)


def tied(bid, k, at, size):
    x, y, z = [p * f for p, f in zip(at, k)]
    return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[size[0] * k[0], size[1] * k[1]]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=size[2] * k[2], body=bid, ties=dict(TIES))]


def frame(*k):
    return tied("sl", k, (0, 0, 0), (100, 1000, 40)) + tied("sr", k, (600, -50, 0), (100, 1000, 40)) \
        + tied("rail", k, (100, 0, 0), (500, 200, 40))


def tied_boards(ctx):
    """3: a rail tied between two stiles scales with them and stays tied; with one of them left out it is refused."""
    every_way(ctx, "a rail tied to its stiles", frame, ("sl", "sr", "rail"))
    with closing(Scaled(ctx, "a rail tied to its stiles", frame(1, 1, 1))) as m:
        m.scale("sl", "sr", "rail", targets=["sl", "sr", "rail"], anchor=(0, 0, 0), factors=(1.5, 1, 1))
        ops = [e["op"] for e in m.s.applied]
        with ctx.affects("sr", "rail"):
            m.s.sync(ops + [dict(id="pp", type="push_pull", target=dict(face=dict(body="sr", normal=[-1, 0, 0], point=[900, 300, 20])),
                                 distance=30.0)])
        f = m.facts("rail")
        m.check("a stile pulled towards it after: the rail follows", m.s.status()[-1]["status"] == "ok" and f[7] == 870,
                (m.s.status()[-1], f))
    with closing(Scaled(ctx, "a tied rail with one stile", frame(1, 1, 1))) as m:
        before = m.facts("rail")
        m.refused("the other left out", m.scale("sl", "rail", targets=["sl", "rail"], anchor=(0, 0, 0), factors=(1.5, 1, 1)),
                  before, "rail", "tied")


def bookshelf(ctx):
    """The bookshelf H853 built (F10, F11, F21): mirrored sides, a row of three shelves let into them by Trim, a back, twelve
    screw holes. All of it 24 in to 30 in wide and evenly, nothing unlinked; the dados still follow the shelves after. The
    same with the sides unlinked."""
    d = json.loads((Path(__file__).resolve().parents[2] / "tests/bookshelf/bookshelf-24-wide.json").read_text())
    full = {op["body"][:2]: op["body"] for op in d["ops"] if op["type"] == "new_board"}
    full.update({i[:2]: i for op in d["ops"] for i in op.get("new_ids", ())})
    bids = [full[b] for b in ("b1", "b2", "b3", "b5", "b6", "b7")]
    sides, shelves = bids[:2], bids[2:5]
    for name, more in (("the bookshelf", []), ("the bookshelf, its sides unlinked", [dict(id="un", type="make_unique", targets=[bids[1]])])):
        for k, features in (((1.25, 1, 1), False), ((0.8, 0.8, 0.8), False), ((1 / 12, 1 / 12, 1 / 12), True)):
            with closing(Scaled(ctx, f"{name} {k[0]:.3g}, {k[1]:.3g}, {k[2]:.3g}", d["ops"] + more)) as m:
                before = {b: m.facts(b) for b in bids}
                last = m.scale(*bids, targets=bids, anchor=(0, 0, 0), factors=k, features=features)
                now = {b: m.facts(b) for b in bids}
                m.check("every board where it belongs", last["status"] == "ok" and all(
                    abs(before[b][4 + i] * k[i % 3] - now[b][4 + i]) < 0.02 for b in bids for i in range(6)), (last, before, now))
                m.check("the shelves fill their dados", filled(m, sides, shelves, 6.35 * k[0]), last)
                if k[0] == 1.25:
                    ops = [e["op"] for e in m.s.applied]
                    with ctx.affects(*bids):
                        m.s.sync(ops + [move("up", shelves, (0, 0, 25))])
                    m.check("the shelves moved up after: the dados go with them", m.s.status()[-1]["status"] == "ok"
                            and filled(m, sides, shelves, 6.35 * k[0]), m.s.status()[-1])


def filled(m, sides, shelves, deep):
    """No side overlaps a shelf, and each shelf's end lies on a dado's floor, `deep` inside the side's face."""
    shape = {b: m.s.model.world_shape(m.s.model.body(b)) for b in (*sides, *shelves)}
    ends = [(a, b) for a in sides for b in shelves]
    if any(shape[a].common(shape[b]).Volume > 0.01 or shape[a].distToShape(shape[b])[0] > 1e-4 for a, b in ends):
        return False
    box = {b: s.BoundBox for b, s in shape.items()}
    return all(abs(abs(min(box[a].XMax, box[b].XMax) - max(box[a].XMin, box[b].XMin)) - deep) < 1e-3 for a, b in ends)


def panel_in_grooves(ctx):
    """A panel in the grooves of its two stiles: still in them to the bottom, whichever way."""
    def made(*k):
        x, y, z = k
        ops = box("l", k, (0, 0, 0), (50, 40, 300)) + box("r", k, (250, 0, 0), (50, 40, 300)) + box("p", k, (40, 15, 0), (220, 10, 300))
        ops += pull("gl", "l", (1, 0, 0), (50 * x, 15 * y, 0), (10 * y, 300 * z), -10.0 * x)
        return ops + pull("gr", "r", (-1, 0, 0), (250 * x, 25 * y, 0), (10 * y, 300 * z), -10.0 * x)
    every_way(ctx, "a panel in its grooves", made, ("l", "r", "p"))


def a_round_tenon(ctx):
    """A dowel's hole can't become an oval: it and the peg keep their size and stay one inside the other."""
    circle = lambda oid, bid, n, at: dict(id=oid, type="circle", plane={"on": dict(body=bid, normal=n, point=at)}, center=[0, 0], radius=6.0)
    def made(x):
        return board("a", (0, 0, 0), (100 * x, 60), 40.0) + board("b", (0, 0, 40), (100 * x, 60), 20.0) + [
            circle("ch", "a", [0, 0, 1], [30 * x, 30, 40]), dict(id="ho", type="push_pull", target=dict(rect="ch"), distance=-15.0),
            circle("cp", "b", [0, 0, -1], [30 * x, 30, 40]), dict(id="pe", type="push_pull", target=dict(rect="cp"), distance=15.0)]
    with closing(Scaled(ctx, "a round tenon", made(1))) as m:
        m.scale("a", "b", targets=["a", "b"], anchor=(0, 0, 0), factors=(1.5, 1, 1))
        m.same_as("as round as it was, in the same share of the length", made(1.5), "a", "b")


def drawings(ctx):
    """4: a drawing on a face goes with the face by the nearer end, its size kept; with one board, and with several."""
    def made(length, z):
        return board("a", (0, 0, 0), (length, 60), 20.0 * z) + lines("d1", (length - 40, 10, 20.0 * z), 30, 20) \
            + lines("d2", (10, 10, 20.0 * z), 20, 20)
    side = lambda z: board("c", (0, 100, 0), (50, 60), 20.0 * z)
    for which, k in ((("a",), (1.5, 1, 1)), (("a", "c"), (1.5, 1, 1)), (("a",), (1, 1, 2)), (("a", "c"), (1, 1, 2))):
        with closing(Scaled(ctx, f"drawings on a face, {len(which)} scaled {k}", made(200.0, 1) + side(1))) as m:
            m.scale(*which, targets=which, anchor=(0, 0, 0), factors=k)
            with closing(Session("")) as fresh:
                fresh.sync(made(200.0 * k[0], k[2]))
                want = {n: where(fresh, n) for n in ("d1", "d2")}
            m.check("each as far from its own end, on the face", m.s.status()[-1]["status"] == "ok"
                    and all(abs(p - q) < 1e-6 for n in want for p, q in zip(where(m.s, n), want[n])),
                    (m.s.status()[-1], want, {n: where(m.s, n) for n in want}))


def lines(oid, at, w, h):
    """A rectangle of four lines on the top of board a."""
    (x, y, z), c = at, [(0, 0), (w, 0), (w, h), (0, h)]
    return [dict(id=f"{oid}{i}", type="line", plane={"on": face("a", (0, 0, 1), (x + p[0], y + p[1], z))},
                 end=[x + q[0], y + q[1], z]) for i, (p, q) in enumerate(zip(c, c[1:] + c[:1]))]


def where(session, oid):
    import FreeCAD as App
    b = App.BoundBox()
    for sk in session.model.doc.Objects:
        if getattr(sk, "SSLineId", "").startswith(oid):
            b.add(session.model.world_shape(sk).BoundBox)
    return b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax


def one_copy_alone(ctx):
    """What was done to one copy alone goes by the board's own rule: a hole as far from its nearer end."""
    def made(length, gap):
        at = (length - 20, gap + 25, 20)
        return board("a", (0, 0, 0), (length, 50), 20.0) + [copy("cp", ["a"], (0, gap, 0), ["a2"]),
                                                            dict(hole("h", "a2", (0, 0, 1), at), outside=True)]
    with closing(Scaled(ctx, "a hole in one copy", made(200.0, 100))) as m:
        m.scale("a", "a2", targets=["a", "a2"], anchor=(0, 0, 0), factors=(1.5, 1, 1))
        m.same_as("the same hole, 20 from the end", made(300.0, 100), "a", "a2")


def groups(ctx):
    """A group that was moved, with a mirrored pair and a row in it, picked by the group."""
    bids = ("a", "b", "s", "s2", "s3")
    def made(*k):
        x, y, z = k
        return box("a", k, (0, 0, 0), (100, 50, 20)) + [
            dict(id="m", type="mirror", targets=["a"], new_ids=["b"], plane=dict(point=[0, 150 * y, 0], normal=[0, 1, 0]))] \
            + box("s", k, (0, 60, 0), (20, 20, 20)) + [
            copy("rw", ["s"], (0, 60 * y, 0), ("s2", "s3"), 2),
            dict(id="g", type="make_assembly", targets=list(bids), new_id="A1"),
            move("mv", bids, (70 * x, 30 * y, 10 * z))]
    every_way(ctx, "a moved group", made, bids)


def undone_and_reopened(ctx):
    """One step to undo, and the same boards after saving and opening."""
    bids = ("post", "post2", "rail")
    ops = crossing(1, 1, 1) + [copy("cp", ["post"], (90, 0, 0), ["post2"]),
                               dict(id="tr", type="solid", kind="trim", targets=["rail", "post", "post2"], cutters=1, follow=True)]
    with closing(Scaled(ctx, "two trimmed posts", ops)) as m:
        before = {b: m.facts(b) for b in bids}
        m.scale(*bids, targets=bids, anchor=(0, 0, 0), factors=(1.5, 1, 1))
        after = {b: m.facts(b) for b in bids}
        with ctx.affects(*bids):
            m.s.sync(ops)
        m.check("one undo puts everything back", before != after and {b: m.facts(b) for b in bids} == before, before)
    with tempfile.TemporaryDirectory() as tmp:
        path, done = os.path.join(tmp, "posts.FCStd"), ops + [scale("sc", bids, (0, 0, 0), (1.5, 1, 1))]
        with closing(Session(path, fresh=True)) as s:
            s.sync(done)
            s.save(tmp)
        with closing(Session(path)) as s:
            look = Look.__new__(Look)
            look.s = s
            ctx.check("two trimmed posts: the same boards after saving and opening", {b: look.facts(b) for b in bids} == after, after)


def twice(ctx):
    """Scaled, then back: what it was."""
    with closing(Scaled(ctx, "scaled and scaled back", frame(1, 1, 1))) as m:
        bids = ["sl", "sr", "rail"]
        before = {b: m.facts(b) for b in bids}
        m.scale(*bids, targets=bids, anchor=(0, 0, 0), factors=(1.5, 2, 1))
        ops = [e["op"] for e in m.s.applied]
        with ctx.affects(*bids):
            m.s.sync(ops + [dict(id="back", type="scale", targets=bids, anchor=[0, 0, 0], factors=[1 / 1.5, 0.5, 1])])
        now = {b: m.facts(b) for b in bids}
        m.check("as it was", m.s.status()[-1]["status"] == "ok" and all(abs(p - q) < 0.03 for b in bids for p, q in zip(before[b], now[b])),
                (m.s.status()[-1], before, now))
