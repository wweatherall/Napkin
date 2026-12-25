"""Four small leftovers (H868, T619), the FreeCAD side. A ball drawn centred on its click, or before balls had ties (H861),
is tied where Move leaves it, unmoved, and then follows like any ball; a loft between straight-sided drawings is stretched
by its drawings, whose sizes still take a typed number, and only where that makes the stretched shape; Fillet on a ball
says it has no edges."""
from contextlib import closing
import math
import os
import runpy
import tempfile

from common import exact_box
from scale_base import loft_drawings
from session import Session

requires = ()
HERE = os.path.dirname(os.path.abspath(__file__))
balls = runpy.run_path(os.path.join(HERE, "99_ball_on_ball.py"))
lofts = runpy.run_path(os.path.join(HERE, "99_scale_anything.py"))
Stack, ball, move, plank = (balls[n] for n in ("Stack", "ball", "move", "plank"))
Any, on, scale, rect, circle = (lofts[n] for n in ("Any", "on", "scale", "rect", "circle"))
UP = [0, 0, 1]


class Stood(Stack):
    def bottom(self, bid):
        """An egg's too: FreeCAD's own BoundBox is loose there."""
        b = exact_box(self.s.model.world_shape(self.s.model.body(bid)))
        return [round(v, 3) + 0.0 for v in (b.Center.x, b.Center.y, b.ZMin)]


def centred(bid, *a):
    """As Sphere draws it with "sit on the surface" off: its origin is its centre."""
    return {k: v for k, v in ball(bid, *a).items() if k != "normal"}


def run(ctx):
    for name, make, old in (("centred", centred, False), ("from before H861", ball, True), ("centred, from before H861", centred, True)):
        ties_when_moved(ctx, name, make, old)
    copies_of_a_centred_ball(ctx)
    lofts_by_their_drawings(ctx)
    no_edges(ctx)


def ties_when_moved(ctx, name, make, old):
    m = Stood(ctx, f"a ball {name}", [ball("low", 0, 0, 0, 60), make("top", 200, 0, 0, 40)] + plank("shelf", z=200))
    if old:                                     # a file from then: no ball has anywhere to keep a tie
        for bid in ("low", "top"):
            for prop in ("SSSits", "Sunk"):
                m.s.model.body(bid).removeProperty(prop)
        m.s.save()
        m.s = Session(m.path)
        m.check("the file has no ties in it", not hasattr(m.s.model.body("top"), "SSSits"))
    n = len(m.ops)
    m.do(dict(move("m0", "top", -200, 0, 60), ties=dict(balls["TIES"], move_snap_ties=False)))
    m.check("the preference off: no tie", m.ties() == {}, m.ties())
    m.back_to(n)
    m.do(move("m1", "top", -200, 0, 60))
    m.at("stands where Move left it", top=[0, 0, 60])
    m.check("tied", m.ties() == {"top": "low"} and m.label("top") == [("Sunk into low", 0.0)], (m.ties(), m.label("top")))
    m.back_to(n)
    m.at("undone, back beside it", top=[200, 0, 0])
    m.check("undone, not tied", m.ties() == {}, m.ties())
    m.do(move("m1", "top", -200, 0, 60))
    m.size("low", "Diameter", 70)
    m.at("the lower one grows, it goes up", top=[0, 0, 70])
    m.size("top", "Diameter", 50)
    m.at("it grows from its seat", top=[0, 0, 70])
    m.size("top", "Sunk", 5)
    m.at("typed 5 deep", top=[0, 0, 65])
    m.do(move("m2", "top", 0, 0, -3))
    m.check("pushed down 3 more, 8 deep", m.label("top") == [("Sunk into low", 8.0)], m.label("top"))
    m.do(dict(id="s1", type="scale", targets=["top"], anchor=[0, 0, 62], factors=[1, 1, 1.5]))
    m.at("stretched into an egg, its foot stays", top=[0, 0, 62])
    m.s.save()
    m.s = Session(m.path)
    m.size("low", "Diameter", 80)
    m.at("saved, opened, it still follows", top=[0, 0, 72])
    m.do(move("m3", "top", 0, 0, 148))
    m.check("lifted onto a board, tied to that", m.ties() == {"top": "shelf"}, m.ties())
    m.at("standing on it", top=[0, 0, 220])
    m.do(move("m4", "shelf", 0, 0, 10))
    m.at("and goes with it", top=[0, 0, 230])


def copies_of_a_centred_ball(ctx):
    m = Stack(ctx, "a copy of a centred ball", [ball("low", 0, 0, 0, 60), centred("top", 200, 0, 0, 40),
                                               move("c", "top", 0, 100, 0, copy=True, count=1, new_ids=["two"])])
    m.do(move("m1", "two", -200, -100, 60))
    m.at("the copy on the lower ball, the first where it was", two=[0, 0, 60], top=[200, 0, 0])
    m.check("only the copy is tied", m.ties() == {"two": "low"}, m.ties())
    m.size("low", "Diameter", 70)
    m.at("the copy goes up alone", two=[0, 0, 70], top=[200, 0, 0])


def six(oid, z, r, sides=6):
    return dict(id=oid, type="polygon", plane=dict(origin=[0, 0, z], normal=UP), radius=r, sides=sides)


def lofts_by_their_drawings(ctx):
    base = rect("r1", (-20, -20, 0), (40, 40))
    turned = [rect("r2", (-10, -10, 60), (20, 20)), dict(id="t", type="rotate", targets=["r2"], centre=[0, 0, 60], axis=UP, angle=30)]
    three = [base, rect("r2", (-5, -10, 30), (20, 20)), rect("r3", (-15, -15, 80), (30, 30))]
    # name: drawings, more of the loft's op, then for a stretch up, across and both: by its drawings?
    for name, drawn, more, by_drawings in (
            ("two rectangles", [base, rect("r2", (-5, -12, 60), (20, 24))], {}, (1, 1, 1)),
            ("a rectangle to a point", [base], dict(apex=[5, 3, 70]), (1, 1, 1)),
            ("two hexagons", [six("r1", 0, 30), six("r2", 60, 12)], {}, (1, 1, 1)),
            ("three rectangles, straight between", three, dict(ruled=True), (1, 1, 1)),
            ("three rectangles, smooth", three, {}, (0, 0, 0)),
            ("a triangle to a rectangle", [six("r1", 0, 30, 3), rect("r2", (-10, -10, 60), (20, 20))], {}, (1, 0, 0)),
            ("a rectangle to a turned one", [base] + turned, {}, (1, 0, 0)),
            ("a rectangle to a circle", [base, circle("r2", (0, 0, 60), 12)], {}, (0, 0, 0))):
        ops = drawn + [dict(id="n", type="loft", sections=[dict(rect=d["id"]) for d in drawn if d["type"] != "rotate"], body="a", **more)]
        with closing(Any(ctx, name, ops)) as m:
            was = m.solid()
            for f, ours in zip(((1, 1, 2), (2.5, 1, 1), (1.5, 0.8, 1.2)), by_drawings):
                if not m.then(f"stretched {f}", scale("sc", f)):
                    continue
                now = m.solid()
                m.check(f"{f}: where the stretch sends it", on(was, now, f) < 0.01 and
                        abs(now.Volume / was.Volume / math.prod(f) - 1) < 1e-4, (on(was, now, f), now.Volume / was.Volume))
                m.check(f"{f}: {'by its drawings' if ours else 'by a Scale step'}", (m.kind() == "numbers") == bool(ours), m.kind())
            m.undone(was)
    with closing(Any(ctx, "a stretched loft's size", [base, rect("r2", (-5, -12, 60), (20, 24)),
                                                      dict(id="n", type="loft", sections=[dict(rect="r1"), dict(rect="r2")], body="a")])) as m:
        m.then("stretched", scale("sc", (2, 1, 1)))
        first = loft_drawings(m.step("a", 1))[0]
        m.check("its drawing has the new length", abs(first.getDatum("Length").Value - 80) < 1e-6, first.getDatum("Length"))
        m.then("typed", scale("sc", (2, 1, 1)), dict(id="e", type="property_edit", body="a", object=first.Name, property="Constraints.Length",
                                                      value="100", mode="value", default_unit="mm"))
        m.check("the length typed", abs(exact_box(m.solid()).XLength - 100) < 0.01, exact_box(m.solid()))


def no_edges(ctx):
    for name, make in (("a ball", ball), ("a centred ball", centred)):
        for kind, size in (("fillet", dict(radius=3)), ("chamfer", dict(size=3))):
            m = Stack(ctx, f"{kind} on {name}", [make("a", 0, 0, 0, 40)])
            st = m.do(dict(id="f", type=kind, targets=[dict(body="a", a=[20, 0, 20], b=[19, 0, 26])], **size))
            m.check("says it has no edges", st["status"] != "ok" and "has no edges to round" in st.get("message", ""), st)
