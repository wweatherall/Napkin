"""Scale (H846, T606): each rule of the brief against the same boards drawn at the new size from the start (P21's FreeCAD
half). A rail stretched keeps its tenon, lap, groove, hole, fillet and chamfer where they belong (rules 2, 3); scaled
evenly it is thicker too (4); a board at an angle stretches along its own length (5); a group scales with its gaps (6); a
sphere and a cylinder, also across two axes (7); ties and linked copies (8); what it refuses says why and leaves nothing behind (G10)."""
from contextlib import closing

from scenario.context import face, on_rect
from scenario.later_steps import Look, board, edges, fillet, hole, pull, rail_ops

requires = ()


def scale(oid, targets, anchor, factors, axes=None, **more):
    op = dict(id=oid, type="scale", targets=list(targets), anchor=list(anchor), factors=list(factors), **more)
    if axes is not None:
        op["axes"] = [list(a) for a in axes]
    return op


class Scaled(Look):
    """A model of its own, scaled."""

    def scale(self, *bids, **op):
        with self.ctx.affects(*bids):
            self.s.sync(self.ops + [scale("sc", **op)])
        return self.s.status()[-1]


def run(ctx):
    for part in (rail_stretched, rail_from_its_far_end, rail_even, holes_in_the_middle, groove_grows, features_too,
                 at_an_angle, group, sphere_and_cylinder, linked_copies, mirrored, row, polygon, curve, ties, williams_door,
                 refusals):
        part(ctx)


def rail_stretched(ctx):
    """Rule 2 and 3: 300 long to 420 from its near end: the tenon, lap and chamfer go with the far end; the groove and
    the hole near the start stay; nothing changes size."""
    with closing(Scaled(ctx, "a rail", rail_ops(300.0))) as m:
        m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(445 / 325, 1, 1))     # 325 with its tenon, to 445
        m.same_as("stretched to 420 from its start", rail_ops(420.0), "a")


def rail_from_its_far_end(ctx):
    """The opposite side stays put: anchored at the far end, the board grows back towards its start."""
    with closing(Scaled(ctx, "a rail from its far end", rail_ops(300.0))) as m:
        m.scale("a", targets=["a"], anchor=(325, 0, 0), factors=(445 / 325, 1, 1))
        m.same_as("stretched to 420 towards its start", shifted(rail_ops(420.0), (-120, 0, 0)), "a")


def shifted(ops, by):
    """The same ops drawn `by` further along (every point in them)."""
    def move(v, key=""):
        if isinstance(v, dict):
            return {k: move(x, k) for k, x in v.items()}
        if isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v) \
                and key in ("origin", "point", "center", "a", "b"):
            return [x + d for x, d in zip(v, by)]
        if isinstance(v, list):
            return [move(x, key) for x in v]
        return v
    return [move(op) for op in ops]


def rail_even(ctx):
    """Rule 4: a corner scales evenly, thickness too; the tenon stays the middle of the end and keeps its size, so the
    rail takes up the rest of its length (325 with its tenon, 487.5 after)."""
    def made(k):
        length = 325 * k - 25
        ops = board("a", (0, 0, 0), (length, 80 * k), 20.0 * k)
        ops += pull("tenon", "a", (1, 0, 0), (length, 40 * k - 20, 10 * k - 5), (40, 10), 25.0)
        ops += [hole("hl", "a", (0, 0, 1), (30, 20, 20.0 * k))]
        return ops
    with closing(Scaled(ctx, "a rail scaled evenly", made(1.0))) as m:
        m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(1.5, 1.5, 1.5))
        m.same_as("half as big again: thicker, its tenon centred and the same size, its hole as far from its corner",
                  made(1.5), "a")


def holes_in_the_middle(ctx):
    """Rule 3: a hole in the exact middle stays in the middle; one nearer the far end keeps its distance from it."""
    def made(length):
        return board("a", (0, 0, 0), (length, 60), 18.0) + [hole("h1", "a", (0, 0, 1), (length / 2, 30, 18)),
                                                              hole("h2", "a", (0, 0, 1), (length - 25, 30, 18))]
    with closing(Scaled(ctx, "two holes", made(200.0))) as m:
        m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(0.75, 1, 1))
        m.same_as("shorter: one in the middle, one 25 from the far end", made(150.0), "a")


def groove_grows(ctx):
    """Rule 3: a cut that runs the whole length grows with the board; a mortise keeps its size."""
    def made(length):
        ops = board("a", (0, 0, 0), (length, 60), 20.0)
        ops += pull("gr", "a", (0, 0, 1), (0, 25, 20), (length, 10), -6.0)
        ops += pull("mo", "a", (0, 1, 0), (length - 60, 60, 5), (30, 10), -15.0)
        return ops
    with closing(Scaled(ctx, "a groove end to end", made(250.0))) as m:
        m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(1.2, 1, 1))
        m.same_as("the groove as long as the board, the mortise as it was by the end", made(300.0), "a")


def features_too(ctx):
    """The preference: holes and roundings scale as well, in even scaling."""
    def made(k):
        return board("a", (0, 0, 0), (100 * k, 60 * k), 20.0 * k) + [
            dict(hole("h1", "a", (0, 0, 1), (30 * k, 30 * k, 20.0 * k)), diameter=4.0 * k),
            fillet("f", "a", 3.0 * k, ((0, 0, 0), (0, 0, 20.0 * k)))]
    with closing(Scaled(ctx, "holes scaled as well", made(1.0))) as m:
        m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(2, 2, 2), features=True)
        m.same_as("twice the size, its hole and rounding too", made(2.0), "a")


def at_an_angle(ctx):
    """Rule 5: a board turned 30 degrees stretches along its own length, never skewed; across the world's axes it is
    refused."""
    import math
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    turn = dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=[0, 0, 1], angle=30.0)

    def made(length):
        return board("a", (0, 0, 0), (length, 50), 20.0) + [hole("h1", "a", (0, 0, 1), (25, 25, 20)), turn]
    with closing(Scaled(ctx, "a board at an angle", made(200.0))) as m:
        m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(1.5, 1, 1), axes=((c, s, 0), (-s, c, 0), (0, 0, 1)))
        m.same_as("half as long again along its own length", made(300.0), "a")
    with closing(Scaled(ctx, "a board at an angle, stretched along red", made(200.0))) as m:
        before = m.facts("a")
        m.refused("stretched across its own axes", m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(1.5, 1, 1)),
                  before, "a", "angle", "skewed")


def group(ctx):
    """Rule 6: two boards in a group scale together, the gap between them too."""
    def made(k):
        return board("a", (0, 0, 0), (100 * k, 50), 20.0) + board("b", (150 * k, 0, 0), (100 * k, 50), 20.0) \
            + [dict(id="g", type="make_assembly", targets=["a", "b"], new_id="A1")]
    with closing(Scaled(ctx, "a group", made(1.0))) as m:
        m.scale("a", "b", targets=["A1"], anchor=(0, 0, 0), factors=(2, 1, 1))
        m.same_as("twice as long, the gap twice too", made(2.0), "a", "b")


def sphere_and_cylinder(ctx):
    """Rule 7: a sphere scales evenly by its diameter; a cylinder also stretches along its length; across, refused."""
    sphere = lambda d, at: [dict(id="sp", type="revolve", kind="sphere", center=list(at), diameter=d, body="s")]
    with closing(Scaled(ctx, "a sphere", sphere(50.0, (0, 0, 25)))) as m:
        m.scale("s", targets=["s"], anchor=(0, 0, 0), factors=(2, 2, 2))
        m.same_as("twice as big, standing where it stood", sphere(100.0, (0, 0, 50)), "s")
    with closing(Scaled(ctx, "a sphere stretched", sphere(50.0, (0, 0, 25)))) as m:
        before = m.facts("s")
        m.refused("an egg", m.scale("s", targets=["s"], anchor=(0, 0, 0), factors=(1, 1, 2)), before, "s", "egg")

    def cylinder(r, h):
        return [dict(id="c1", type="circle", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), center=[0, 0], radius=r),
                dict(id="n_c", type="new_board", target=dict(rect="c1"), distance=h, body="c")]
    with closing(Scaled(ctx, "a cylinder", cylinder(20.0, 50.0))) as m:
        m.scale("c", targets=["c"], anchor=(0, 0, 0), factors=(1, 1, 3))
        m.same_as("three times as tall", cylinder(20.0, 150.0), "c")
    with closing(Scaled(ctx, "a cylinder evenly", cylinder(20.0, 50.0))) as m:
        m.scale("c", targets=["c"], anchor=(0, 0, 0), factors=(0.5, 0.5, 0.5))
        m.same_as("half the size", cylinder(10.0, 25.0), "c")
    with closing(Scaled(ctx, "a cylinder squashed", cylinder(20.0, 50.0))) as m:
        before = m.facts("c")
        m.refused("an oval", m.scale("c", targets=["c"], anchor=(0, 0, 0), factors=(2, 1, 1)), before, "c", "oval")
    with closing(Scaled(ctx, "a cylinder across two axes", cylinder(20.0, 50.0))) as m:
        m.scale("c", targets=["c"], anchor=(0, 0, 0), factors=(2, 2, 1))
        m.same_as("a thicker cylinder, not an oval (an edge of the box)", cylinder(40.0, 50.0), "c")
    with closing(Scaled(ctx, "a sphere across two axes", sphere(50.0, (0, 0, 25)))) as m:
        before = m.facts("s")
        m.refused("an egg", m.scale("s", targets=["s"], anchor=(0, 0, 0), factors=(2, 2, 1)), before, "s", "egg")


def linked_copies(ctx):
    """Rule 8: a linked copy scales its family, as Push/Pull does; two placed apart can't scale about one anchor."""
    def made(length):
        return board("a", (0, 0, 0), (length, 50), 20.0) + [
            dict(id="cp", type="move", targets=["a"], vector=[0, 100, 0], copy=True, count=1, new_ids=["a2"])]
    with closing(Scaled(ctx, "linked copies", made(100.0))) as m:
        m.scale("a", "a2", targets=["a2"], anchor=(0, 100, 0), factors=(1.5, 1, 1))
        m.same_as("both half as long again", made(150.0), "a", "a2")
    with closing(Scaled(ctx, "linked copies together", made(100.0))) as m:
        before = m.facts("a")
        m.refused("about one corner", m.scale("a", targets=["a", "a2"], anchor=(0, 0, 0), factors=(1, 2, 1)),
                  before, "a", "linked copies", "unique")



def mirrored(ctx):
    """A mirrored side follows its original, and scaling the mirror image scales the original the same way."""
    def made(length):
        return board("a", (0, 0, 0), (length, 50), 20.0) + [
            dict(id="m", type="mirror", targets=["a"], new_ids=["b"], plane=dict(point=[0, 100, 0], normal=[0, 1, 0]))]
    for which, anchor in (("a", (0, 0, 0)), ("b", (0, 200, 0))):
        with closing(Scaled(ctx, f"a mirrored pair, {which} scaled", made(100.0))) as m:
            m.scale("a", "b", targets=[which], anchor=anchor, factors=(1.5, 1, 1))
            m.same_as("both half as long again", made(150.0), "a", "b")


def row(ctx):
    """A copy in a row is the row's board: every copy takes the new size, in its own place (the spacing stays)."""
    def made(length):
        return board("a", (0, 0, 0), (length, 50), 20.0) + [
            dict(id="rw", type="move", targets=["a"], vector=[0, 100, 0], copy=True, count=3, new_ids=["a2", "a3", "a4"])]
    with closing(Scaled(ctx, "a row", made(100.0))) as m:
        m.scale("a", "a2", "a3", "a4", targets=["a3"], anchor=(0, 200, 0), factors=(2, 1, 1))
        m.same_as("every copy twice as long, where it was", made(200.0), "a", "a2", "a3", "a4")


def polygon(ctx):
    """A polygon scales evenly; stretched it wouldn't be regular, which is refused in plain words."""
    def made(r):
        return [dict(id="pg", type="polygon", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), radius=r, sides=6),
                dict(id="n_p", type="new_board", target=dict(rect="pg"), distance=r, body="p")]
    with closing(Scaled(ctx, "a hexagon", made(20.0))) as m:
        m.scale("p", targets=["p"], anchor=(0, 0, 0), factors=(1.5, 1.5, 1.5))
        m.same_as("half as big again", made(30.0), "p")
    with closing(Scaled(ctx, "a hexagon stretched", made(20.0))) as m:
        before = m.facts("p")
        m.refused("stretched", m.scale("p", targets=["p"], anchor=(0, 0, 0), factors=(2, 1, 1)), before, "p", "regular")


def curve(ctx):
    """An outline drawn with a curve and a line stretches: the curve's control points go with the board."""
    import FreeCAD as App
    from curve import bspline

    def made(k):
        poles = [[0, 0, 0], [30 * k, 60, 0], [70 * k, 60, 0], [100 * k, 0, 0]]
        c = bspline([App.Vector(*p) for p in poles])
        outline = [list(c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / 16)) for i in range(16)]
        region = dict(outline=outline + [poles[-1]], holes=[], normal=[0, 0, 1], lines=["cv", "ln"])
        return [dict(id="cv", type="curve", plane=dict(origin=poles[0], normal=[0, 0, 1]), poles=poles),
                dict(id="ln", type="line", plane=dict(origin=poles[-1], normal=[0, 0, 1]), end=poles[0]),
                dict(id="n_c", type="new_board", target=dict(region=region), distance=15.0, body="c")]
    with closing(Scaled(ctx, "a curved outline", made(1.0))) as m:
        m.scale("c", targets=["c"], anchor=(0, 0, 0), factors=(1.5, 1, 1))
        m.same_as("half as long again", made(1.5), "c")


def ties(ctx):
    """Rule 8: a rail drawn between two stiles is tied to them (I125): stretching it alone would pull it off one, so it is
    refused and the tie named; a stile stretched towards it, it follows."""
    on = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
              move_unties=True, property_edit_unties=True, move_snap_ties=False)

    def tied(bid, x, y, w, h):
        return [rect(f"r_{bid}", (x, y, 0), (w, h)),
                dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=40.0, body=bid, ties=dict(on))]
    frame = tied("sl", 0, 0, 100, 1000) + tied("sr", 600, -50, 100, 1000) + tied("rail", 100, 0, 500, 200)
    with closing(Scaled(ctx, "a tied rail", frame)) as m:
        before = m.facts("rail")
        m.refused("stretched off its stiles", m.scale("rail", targets=["rail"], anchor=(100, 0, 0), factors=(1.5, 1, 1)),
                  before, "rail", "tied", "Untie")
        m.scale("sr", "rail", targets=["sr"], anchor=(700, 0, 0), factors=(2, 1, 1))
        bb = m.s.model.world_shape(m.s.model.body("rail")).BoundBox
        m.check("a stile stretched towards it: the rail follows", m.s.status()[-1]["status"] == "ok"
                and abs(bb.XMin - 100) < 1e-6 and abs(bb.XMax - 500) < 1e-6, (m.s.status()[-1], bb))



def williams_door(ctx):
    """The brief's check: William's five-panel door (tests/door), a copy of its top rail stretched half as long again
    from its left end. Its tenons are tied to the stiles' faces, so that is refused and the stile named; with their
    lengths typed in Properties (untied), the tenons keep their 127 mm and the rail takes up the rest."""
    import json
    from pathlib import Path
    from feature_stack import board_shape_chain
    door = json.loads((Path(__file__).resolve().parents[2] / "tests/door/william-five-panel-door.json").read_text())
    ops = [step["op"] for step in door["steps"]]
    copy = [dict(id="cp", type="move", targets=["b17_7e20c7aca503bf0abedc3ccdd3b7f3ac"], vector=[0, 0, 400], copy=True,
                 count=1, new_ids=["b90"]), dict(id="un", type="make_unique", targets=["b90"])]
    stretch = scale("sc", ["b90"], (0, 0, 2305), (1.5, 1, 1))
    with closing(Scaled(ctx, "William's door", ops + copy)) as m:
        with ctx.affects("b90"):
            m.s.sync(m.ops + [stretch])
        said = m.s.status()[-1].get("message", "")
        m.check("a copy of its rail: refused, its tenon tied to Board 22", m.s.status()[-1]["status"] == "failed"
                and "tied to Board 22" in said and "Properties" in said, said)
        tenons = [f.Name for f in board_shape_chain(m.s.model.definition(m.s.model.body("b90"))) if getattr(f, "SSTiedBoard", "")]
        untie = [dict(id=f"ut{i}", type="property_edit", body="b90", object=name, property="Length", value="127 mm",
                      mode="value") for i, name in enumerate(tenons)]
        with ctx.affects("b90"):
            m.s.sync(m.ops + untie + [stretch])
        shape = m.s.model.world_shape(m.s.model.body("b90"))
        chain = board_shape_chain(m.s.model.definition(m.s.model.body("b90")))
        m.check("untied: 1.5 times as long, its tenons 127 mm, the rail the rest", m.s.status()[-1]["status"] == "ok"
                and abs(shape.BoundBox.XLength - 1.5 * 812.8) < 1e-6 and shape.isValid()
                and [round(f.Length.Value, 6) for f in chain] == [1219.2 - 254, 127.0, 127.0],
                (m.s.status()[-1], shape.BoundBox, [f.Length.Value for f in chain]))

def rect(oid, at, size, normal=(0, 0, 1)):
    return dict(id=oid, type="rect", plane=dict(origin=list(at), normal=list(normal)), size=list(size))


def refusals(ctx):
    """G10: what can't be scaled says so in plain words and leaves the board as it was."""
    ops = board("a", (0, 0, 0), (100, 50), 20.0)
    with closing(Scaled(ctx, "nothing to scale", ops)) as m:
        before = m.facts("a")
        m.refused("the same size", m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(1, 1, 1)), before, "a", "same size")
        m.refused("to nothing", m.scale("a", targets=["a"], anchor=(0, 0, 0), factors=(0, 1, 1)), before, "a", "above zero")
    loft = [rect("r1", (0, 0, 0), (40, 40)), rect("r2", (0, 0, 60), (20, 20)),
            dict(id="lf", type="loft", sections=[dict(rect="r1"), dict(rect="r2")], body="l")]
    with closing(Scaled(ctx, "a loft", loft)) as m:
        before = m.facts("l")
        m.refused("a loft", m.scale("l", targets=["l"], anchor=(0, 0, 0), factors=(2, 2, 2)), before, "l", "loft", "can")
