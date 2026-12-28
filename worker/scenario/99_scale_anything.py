"""Scale anything (H858, T611): an egg, an oval column, a loft, a sweep, a stretched polygon, a turned ring and a joined
board, each stretched one way, two ways and evenly. Every point of the shape before must lie on the shape after where
the stretch sends it (P21's FreeCAD half). Then each is drilled, rounded, copied, mirrored, scaled again, undone, saved
and reopened; sizes that can be typed are typed."""
from contextlib import closing
import os
import tempfile

import FreeCAD as App
import Part

from common import exact_box
from edit_drawing import drawing_at
from export import centre_line_of
from object_properties import inspect
from scenario.context import face
from scenario.later_steps import Look, board, fillet, hole, rect
from session import Session

requires = ()
UP = [0, 0, 1]
WAYS = ((1, 1, 2), (1.5, 0.8, 1), (1.5, 1.5, 1.5))


def circle(oid, at, r):
    return dict(id=oid, type="circle", plane=dict(origin=list(at), normal=UP), radius=r)


COVE = dict(id="cv", type="revolve", kind="profile", cut=True, into="a", axis=dict(point=[0, 0, 0], direction=UP),
            profile=dict(region=dict(outline=[[16, 0, 20], [24, 0, 20], [24, 0, 30], [16, 0, 30]], holes=[], normal=[0, -1, 0], lines=[])))


def shapes():
    """name -> (ops, how each of WAYS is made, the middle of a flat face to drill, a point on an edge to round)."""
    return {
        "a ball": ([dict(id="n", type="revolve", kind="sphere", center=[0, 0, 25], diameter=50.0, normal=UP, body="a")],
                   ("egg", "egg", "numbers"), None, None),
        "a column": ([circle("r", (0, 0, 0), 20), dict(id="n", type="new_board", target=dict(rect="r"), distance=60, body="a")],
                     ("numbers", "oval", "numbers"), (0, 0, 60), (0, 20, 60)),
        "a loft": ([rect("r1", (-20, -20, 0), (40, 40)), circle("r2", (0, 0, 60), 12),
                    dict(id="n", type="loft", sections=[dict(rect="r1"), dict(rect="r2")], body="a")],
                   ("step", "step", "numbers"), (0, 0, 60), None),      # (FreeCAD rounds no edge of a loft, scaled or not)
        "a square loft": ([rect("r1", (-20, -20, 0), (40, 40)), rect("r2", (-5, -12, 60), (20, 24)),
                           dict(id="n", type="loft", sections=[dict(rect="r1"), dict(rect="r2")], body="a")],
                          ("numbers", "numbers", "numbers"), (0, 0, 60), None),
        "a sweep": ([rect("r", (-10, -5, 0), (20, 10)),
                     dict(id="l1", type="line", plane=dict(origin=[0, 0, 0], normal=[0, 1, 0]), end=[0, 0, 40]),
                     dict(id="l2", type="arc", plane=dict(origin=[0, 0, 40], normal=[0, 1, 0]), mid=[17.573593, 0, 82.426407], end=[60, 0, 100]),
                     dict(id="n", type="sweep", profile=dict(rect="r"), path=["l1", "l2"], body="a")],
                    ("step", "step", "numbers"), None, (0, -5, 0)),
        "a hexagon": ([dict(id="r", type="polygon", plane=dict(origin=[0, 0, 0], normal=UP), radius=30, sides=6),
                       dict(id="n", type="new_board", target=dict(rect="r"), distance=20, body="a")],
                      ("numbers", "numbers", "numbers"), (0, 0, 20), (0, -25.980762, 20)),
        "a turned ring": ([dict(rect("r", (15, 0, 0), (10, 30), (0, -1, 0))),
                           dict(id="n", type="revolve", kind="profile", profile=dict(rect="r"), axis=dict(point=[0, 0, 0], direction=UP), body="a")],
                          ("numbers", "step", "numbers"), None, None),
        "a joined board": (board("a", (0, 0, 0), (60, 40), 20.0) + board("b", (40, 10, 10), (60, 20), 30.0)
                           + [dict(id="un", type="solid", kind="union", targets=["a", "b"])],
                           ("step", "step", "step"), (10, 20, 20), (0, 20, 20)),
        "a leg with a cove": ([circle("r", (0, 0, 0), 20), dict(id="n", type="new_board", target=dict(rect="r"), distance=60, body="a"),
                               COVE], ("step", "step", "numbers"), (0, 0, 60), (0, 20, 60)),
    }


class Any(Look):
    def solid(self, bid="a"):
        return self.s.model.world_shape(self.s.model.body(bid)).copy()

    def then(self, what, *ops, affects=("a",)):
        """More ops on top of this model's; says whether they all went in."""
        with self.ctx.affects(*affects):
            self.s.sync(self.ops + list(ops))
        bad = [e.get("message") for e in self.s.status() if e["status"] != "ok"]
        self.check(what, not bad and self.solid().isValid(), bad)
        return not bad

    def undone(self, was):
        with self.ctx.affects("a"):
            self.s.sync(self.ops)
        now = self.solid()
        self.check("undone exactly", abs(now.Volume - was.Volume) < 1e-6 and on(was, now, (1, 1, 1)) < 1e-4, now.Volume - was.Volume)

    def kind(self):
        """What the board is made from now: `way_of`'s words."""
        base = self.step("a", 1)
        return {"PartDesign::AdditiveEllipsoid": "egg", "PartDesign::FeatureBase": "step"}.get(
            base.TypeId, "oval" if getattr(base, "Profile", None) and any(
                g.TypeId == "Part::GeomEllipse" for g in base.Profile[0].Geometry) else "numbers")


def scale(oid, f, anchor=(0, 0, 0), **more):
    return dict(id=oid, type="scale", targets=["a"], anchor=list(anchor), factors=list(f), **more)


def on(was, now, f, anchor=(0, 0, 0)):
    """How far the farthest point of `was`, stretched, lies off `now`'s surface."""
    skin = Part.Compound(now.Faces)
    points = [p for fc in was.Faces for p in fc.tessellate(3.0)[0]]
    return max(skin.distToShape(Part.Vertex(*(a + k * (x - a) for x, k, a in zip(p, f, anchor))))[0]
               for p in points[::max(1, len(points) // 40)])


def run(ctx):
    for name, made in shapes().items():
        stretched(ctx, name, *made)
        life(ctx, name, *made)
    for part in (turned_sweep, typed_sizes, drilled_side, loft_on_a_board, joined_after, stands_on_it, outlines, refusals, tells_the_window):
        part(ctx)


def stretched(ctx, name, ops, ways, _flat, _edge):
    with closing(Any(ctx, name, ops)) as m:
        was = m.solid()
        for f, way in zip(WAYS, ways):
            anchor = (was.BoundBox.XMin, 0, 0)
            if not m.then(f"scaled {f}", scale("sc", f, anchor)):
                continue
            now = m.solid()
            m.check(f"{f}: every point where the stretch sends it", on(was, now, f, anchor) < 0.01, on(was, now, f, anchor))
            m.check(f"{f}: its size", abs(now.Volume / was.Volume / (f[0] * f[1] * f[2]) - 1) < 0.01, now.Volume)
            m.check(f"{f}: made by {way}", m.kind() == way, m.kind())
            reads(m, now, f)
            m.then(f"{f}, then again", scale("sc", f, anchor), scale("sc2", (2, 1, 1), anchor))
            both = [f[0] * 2, f[1], f[2]]
            m.check(f"{f}, then again: where both send it", on(was, m.solid(), both, anchor) < 0.01, on(was, m.solid(), both, anchor))
            m.check(f"{f}, then again: one Scale step at most",
                    len([o for o in m.s.model.doc.Objects if o.TypeId == "Part::Scale"]) == (1 if m.kind() == "step" else 0))
        m.undone(was)


def reads(m, now, f):
    """The size William reads is the finished one: bodies.json's (the cut list's), Properties', the stock frame's."""
    b = exact_box(now)
    size = sorted((b.XLength, b.YLength, b.ZLength))
    near = lambda got: len(got) == 3 and all(abs(p - q) < 0.02 for p, q in zip(sorted(got), size))
    entry = m.s.export(tempfile.mkdtemp(prefix="scale-size-", dir=m.ctx.TESTDIR))[0][0]
    m.check(f"{f}: the cut list's size", near(entry["size"]), (entry["size"], size))
    shown = [d["value_mm"] for d in inspect(m.s.model, "a")["summary"]["dimensions"]]
    m.check(f"{f}: Properties' size", near(shown), (shown, size))
    if (entry["stock_frame"] or {}).get("sizes"):
        m.check(f"{f}: the stock frame's size", near(entry["stock_frame"]["sizes"]), (entry["stock_frame"]["sizes"], size))


def edge_at(shape, near):
    """The straight or round edge of `shape` through `near`: two points of it, as the window names an edge."""
    e = min((e for e in shape.Edges if not e.Degenerated), key=lambda e: e.distToShape(Part.Vertex(*near))[0])
    if len(e.Vertexes) == 2:
        return [list(v.Point) for v in e.Vertexes]
    return [list(e.valueAt(e.FirstParameter)), list(e.valueAt((e.FirstParameter + e.LastParameter) / 2))]


def life(ctx, name, ops, ways, flat, edge):
    """Stretched, then drilled and rounded; drilled and rounded, then stretched; copied, mirrored, saved, reopened."""
    f = (1.5, 0.8, 1)
    with closing(Any(ctx, f"{name}'s life", ops)) as m:
        was, sc = m.solid(), scale("sc", f)
        m.then("scaled", sc)
        plain, late = m.solid(), []
        go = lambda p: [a * k for a, k in zip(p, f)]
        if flat:
            late.append(hole("h", "a", UP, go(flat)))
        if edge:
            late.append(fillet("fl", "a", 1.0, edge_at(plain, go(edge))))
        if late and m.then("then drilled and rounded", sc, *late):
            m.check("both took something off", m.solid().Volume < plain.Volume - 1, (plain.Volume, m.solid().Volume))
            after = m.solid()
            m.then("and scaled once more", sc, *late, scale("sc2", (1, 1, 1.25)))
            grown = m.solid()
            m.check("the hole and the rounding came along", abs(grown.BoundBox.ZMax - 1.25 * after.BoundBox.ZMax) < 0.01
                    and len(grown.Faces) == len(after.Faces), (len(grown.Faces), len(after.Faces)))
        early = ([hole("h", "a", UP, flat)] if flat else []) + ([fillet("fl", "a", 1.0, edge_at(was, edge))] if edge else [])
        if early and m.then("drilled and rounded first, then scaled", *early, sc):
            m.check("its hole is still round, its rounding there", len(m.solid().Faces) == len(was.Faces) + len(early)
                    and (not flat or any(isinstance(x.Surface, Part.Cylinder) and abs(x.Surface.Radius - 2) < 1e-6 for x in m.solid().Faces)),
                    [type(x.Surface).__name__ for x in m.solid().Faces])
        copy = dict(id="cp", type="move", targets=["a"], vector=[0, 300, 0], copy=True, count=1, new_ids=["b"])
        own = dict(id="u", type="make_unique", targets=["b"])
        if m.then("copied and made unique", sc, copy, own, affects=("a", "b")):
            m.check("the copy is the same shape", on(plain.translated(App.Vector(0, 300, 0)), m.solid("b"), (1, 1, 1)) < 0.01)
            m.then("the original scaled on its own", sc, copy, own, scale("sc2", (1, 1, 2)), affects=("a", "b"))
            m.check("the copy keeps its size", abs(m.solid("b").BoundBox.ZMax - plain.BoundBox.ZMax) < 0.01, m.solid("b").BoundBox)
        mirror = dict(id="mi", type="mirror", targets=["a"], new_ids=["b"], plane=dict(point=[0, 200, 0], normal=[0, 1, 0]))
        if m.then("mirrored, and the image made unique", sc, mirror, own, affects=("a", "b")):
            image = plain.mirror(App.Vector(0, 200, 0), App.Vector(0, 1, 0))
            m.check("the image is the mirror image", on(image, m.solid("b"), (1, 1, 1)) < 0.01, on(image, m.solid("b"), (1, 1, 1)))
        m.then("turned", sc, dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=UP, angle=30.0))
        turned = plain.copy()
        turned.rotate(App.Vector(), App.Vector(0, 0, 1), 30)
        m.check("turned as it was", on(turned, m.solid(), (1, 1, 1)) < 0.01, on(turned, m.solid(), (1, 1, 1)))
        m.undone(was)
        reopened(ctx, name, ops + [sc] + late, scale("sc3", (1, 2, 1)))


def reopened(ctx, name, ops, more):
    path = os.path.join(tempfile.mkdtemp(prefix="scaled-", dir=ctx.TESTDIR), "scaled.FCStd")
    with ctx.not_checking():
        with closing(Session(path, fresh=True)) as s:
            s.sync(ops)
            was = s.model.world_shape(s.model.body("a")).copy()
            s.save()
        with closing(Session(path)) as s:
            s.sync(ops)
            now = s.model.world_shape(s.model.body("a")).copy()
            ctx.check(f"{name}: reopened as saved", on(was, now, (1, 1, 1)) < 1e-4, on(was, now, (1, 1, 1)))
            s.model.doc.recompute(None, True)
            again = s.model.world_shape(s.model.body("a")).copy()
            ctx.check(f"{name}: and FreeCAD builds it again the same", on(was, again, (1, 1, 1)) < 1e-4, on(was, again, (1, 1, 1)))
            s.sync(ops + [more])
            last, grown = s.status()[-1], s.model.world_shape(s.model.body("a"))
            ctx.check(f"{name}: scaled after reopening", last["status"] == "ok"
                      and abs(grown.Volume / was.Volume / 2 - 1) < 0.03, last)


def typed_sizes(ctx):
    """An egg's and an oval's sizes and a Scale step's factors take a typed value; zero is refused in words."""
    made = shapes()
    for name, f, obj_of, prop, value, size in (
            ("a ball", (1, 1, 2), lambda b: b, "Radius1", "30", (50, 50, 60)),
            ("a ball", (1, 1, 2), lambda b: b, "Radius2", "60", (120, 50, 100)),
            ("a column", (2, 1, 1), lambda b: b.Profile[0], "Constraints.AcrossX", "30", (30, 40, 60)),
            ("a column", (2, 1, 1), lambda b: b.Profile[0], "Constraints.AcrossY", "80", (80, 80, 60)),
            ("a loft", (1, 1, 2), lambda b: b.BaseFeature, "XScale", "1.5", (60, 40, 120))):
        with closing(Any(ctx, f"{name}, {prop} typed", made[name][0])) as m:
            m.then("scaled", scale("sc", f))
            edit = lambda v: dict(id="e", type="property_edit", body="a", object=obj_of(m.step("a", 1)).Name, property=prop,
                                  value=v, mode="value", default_unit="mm")
            m.then("typed", scale("sc", f), edit(value))
            b = exact_box(m.solid())
            m.check("the size typed", all(abs(p - q) < 0.01 for p, q in zip((b.XLength, b.YLength, b.ZLength), size)) and abs(b.ZMin) < 0.01, b)
            m.then("scaled again", scale("sc", f))
            before = m.facts("a")
            with ctx.affects("a"):
                m.s.sync(m.ops + [scale("sc", f), edit("0")])
            m.refused("zero", m.s.status()[-1], before, "a", "above zero")


def drilled_side(ctx):
    """A column with a round cut drawn on its curved side: the cut goes with the side it is on, and stays round."""
    spot = dict(body="a", normal=[1, 0, 0], point=[20, 0, 25])
    ops = shapes()["a column"][0] + [dict(id="c", type="circle", plane=dict(on=spot), radius=5),
                                     dict(id="cut", type="push_pull", target=dict(rect="c"), distance=-10)]
    with closing(Any(ctx, "a column cut in its side", ops)) as m:
        was = m.solid()
        for f in ((2, 1, 1), (1, 1, 2), (2, 2, 2)):
            if m.then(f"scaled {f}", scale("sc", f)):
                bores = [x.Surface for x in m.solid().Faces if isinstance(x.Surface, Part.Cylinder) and abs(x.Surface.Radius - 5) < 1e-6]
                m.check(f"{f}: one round bore, square to the side", len(bores) == 1 and abs(abs(bores[0].Axis.x) - 1) < 1e-6
                        and abs(bores[0].Center.z - 25 * f[2]) < 1e-3, bores)
                floor = max(x.CenterOfMass.x for x in m.solid().Faces if isinstance(x.Surface, Part.Plane) and abs(x.Surface.Axis.x) > 0.999)
                m.check(f"{f}: as deep as it was", abs(floor - (20 * f[0] - 10)) < 1e-3, floor)
        m.undone(was)


def loft_on_a_board(ctx):
    """A loft standing on a board is a later step: it keeps its size and stays in the middle of the board."""
    def made(length):
        return board("a", (0, 0, 0), (length, 60), 20.0) + [
            dict(circle("top", (length / 2, 30, 50), 8)),
            dict(id="lf", type="loft", sections=[dict(face=face("a", UP, (length / 2, 30, 20))), dict(rect="top")])]
    with closing(Any(ctx, "a loft on a board", made(100.0))) as m:
        m.then("stretched", scale("sc", (1.5, 1, 1)))
        m.check("its top still in the middle, as wide", abs(m.solid().Volume - fresh(made(150.0)).Volume) < 1, m.solid().Volume)


def joined_after(ctx):
    """A loft stretched, joined to a board, and stretched again: it all grows."""
    ops = shapes()["a loft"][0] + board("b", (0, -10, 10), (60, 20), 20.0)
    with closing(Any(ctx, "a stretched loft joined to a board", ops)) as m:
        more = [scale("sc", (1.5, 1, 1)), dict(id="un", type="solid", kind="union", targets=["a", "b"])]
        m.then("stretched and joined", *more, affects=("a", "b"))
        was = m.solid()
        for f in ((1, 1, 2), (2, 2, 2)):
            m.then(f"scaled {f}", *more, scale("sc2", f), affects=("a", "b"))
            m.check(f"{f}: every point where the stretch sends it", on(was, m.solid(), f) < 0.01, on(was, m.solid(), f))
            m.then(f"{f}, then again", *more, scale("sc2", f), scale("sc3", (1, 2, 1)), affects=("a", "b"))
            both = (f[0], f[1] * 2, f[2])
            m.check(f"{f}, then again: where both send it", on(was, m.solid(), both) < 0.01, on(was, m.solid(), both))
        with ctx.affects("a", "b"):
            m.s.sync(m.ops)
        reopened(ctx, "a stretched loft joined and stretched", ops + more + [scale("sc2", (1, 1, 2))], scale("sc3", (1, 2, 1)))


def stands_on_it(ctx):
    """What stands on a stretched shape goes with its face, and a second stretch too: a ball, and a board pulled off it."""
    made, up = shapes(), lambda z: dict(on=dict(body="a", normal=UP, point=[0, 0, z]))
    ball = lambda bid, at, d, on="a": dict(id="s_" + bid, type="revolve", kind="sphere", center=list(at), diameter=d, normal=UP, body=bid,
                                           support=on, ties=dict(move_snap_ties=True, move_unties=True))
    rider = [dict(id="t", type="circle", plane=up(60), radius=5),
             dict(id="nt", type="new_board", target=dict(rect="t"), distance=15, body="b", support="a")]
    for name, top, on_top in (("a ball", 50, [ball("b", (0, 0, 60), 20)]), ("a loft", 60, [ball("b", (0, 0, 70), 20)]),
                              ("a loft", 60, rider), ("a turned ring", 30, [ball("b", (20, 0, 40), 20)]), ("a column", 60, rider)):
        with closing(Any(ctx, f"{on_top[0]['type']} on {name}", made[name][0] + on_top)) as m:
            for f in WAYS:
                for again in ([], [scale("sc2", (1, 1, 2))]):
                    m.then(f"scaled {f}{', then again' * bool(again)}", scale("sc", f), *again, affects=("a", "b"))
                    low = m.s.model.world_shape(m.s.model.body("b")).BoundBox.ZMin
                    m.check(f"{f}{', then again' * bool(again)}: still standing on it", abs(low - top * f[2] * (2 if again else 1)) < 0.01, low)
    with closing(Any(ctx, "a stack of balls", made["a ball"][0] + [ball("b", (0, 0, 65), 30), ball("c", (0, 0, 90), 20, "b")])) as m:
        for f in WAYS:
            m.then(f"all scaled {f}", dict(scale("sc", f), targets=["a", "b", "c"]), affects=("a", "b", "c"))
            got = [[round(v, 2) for v in (b.XLength, b.YLength, b.ZMin, b.ZMax)] for b in (exact_box(m.solid(x)) for x in "abc")]
            want = [[d * f[0], d * f[1], lo * f[2], (lo + d) * f[2]] for d, lo in ((50, 0), (30, 50), (20, 80))]
            m.check(f"{f}: each on the one below, as if one shape", all(abs(p - q) < 0.011 for g, w in zip(got, want) for p, q in zip(g, w)), (got, want))
        m.then("the middle one alone, from a corner", dict(scale("sc", (2, 2, 2), (-15, -15, 50)), targets=["b"]), affects=("b", "c"))
        b, c = exact_box(m.solid("b")), exact_box(m.solid("c"))
        m.check("it grows from its seat, and the top one rides up", abs(b.ZMin - 50) < 0.01 and abs(b.Center.x) < 0.01 and abs(c.ZMin - 110) < 0.01, (b, c))


def redrawn(d, change, oid="ed"):
    """An edit of the outline `d` (drawing_at's): `change` moves its points."""
    geometry = [{**g, **{k: change(*g[k]) for k in ("a", "b", "mid") if k in g}} for g in d["geometry"]]
    return dict(id=oid, type="edit_drawing", body="a", object=d["object"], plane=d["plane"], geometry=geometry)


def outlines(ctx):
    """Edit the outline (H864) and Scale, either one first. The outline of a turned piece's drawing opens where the piece is
    after a scale that changed its numbers; under FreeCAD's Scale, and for an egg or an oval, it says what to do instead."""
    made = shapes()
    opened = lambda m, **at: drawing_at(m.s.model, "a", **at)
    middle = lambda m: centre_line_of(m.s.model, m.s.model.body("a"))
    with closing(Any(ctx, "a turned ring's outline", made["a turned ring"][0])) as m:
        d = opened(m)["drawing"]
        long = max(abs(p[0]) for g in d["geometry"] for p in (g["a"], g["b"]))
        taller = redrawn(d, lambda u, v: [u * 1.5 if abs(abs(u) - long) < 1e-6 else u, v])
        if m.then("its outline 15 mm taller", taller):
            was = m.solid()
            m.check("it is taller", abs(exact_box(was).ZLength - 45) < 0.01, exact_box(was))
            for f in WAYS:
                m.then(f"then scaled {f}", taller, scale("sc", f))
                m.check(f"then scaled {f}: where the stretch sends it", on(was, m.solid(), f) < 0.01, on(was, m.solid(), f))
        for f, anchor in (((1, 1, 2), (0, 0, 0)), ((1.5, 1.5, 1.5), (-25, 0, 0)), ((1.5, 0.8, 1), (-25, 0, 0)), ((1.5, 0.8, 2), (-25, 10, 5))):
            m.then(f"scaled {f}", scale("sc", f, anchor))
            box, line = exact_box(m.solid()), middle(m)
            a, b = App.Vector(*line["a"]), App.Vector(*line["b"])
            low, high = sorted((a, b), key=lambda p: p.z)
            m.check(f"{f}: the centre line runs up its middle, a little past both ends", all(
                abs(p.x - box.Center.x) < 0.01 and abs(p.y - box.Center.y) < 0.01 for p in (a, b))
                and 1 < box.ZMin - low.z < 12 and 1 < high.z - box.ZMax < 12, (line, box))
            got = opened(m, name=line["object"])
            if m.kind() == "step":
                m.check(f"{f}: its outline says why it stays shut", got["drawing"] is None and "stretched by Scale" in got["reason"], got)
                at = m.solid().Faces[0]
                p, n = at.valueAt(*[sum(at.ParameterRange[i:i + 2]) / 2 for i in (0, 2)]), at.normalAt(*[sum(at.ParameterRange[i:i + 2]) / 2 for i in (0, 2)])
                face_says = opened(m, ref=dict(body="a", point=list(p), normal=list(n)))
                m.check(f"{f}: so does a face of it", face_says["reason"] == got["reason"], face_says)
            else:
                m.then(f"{f}, then its outline half as tall again", scale("sc", f, anchor), redrawn(got["drawing"], lambda u, v: [u * 1.5, v]))
                now = exact_box(m.solid())
                m.check(f"{f}, then its outline: only that changed", abs(now.ZLength - 1.5 * box.ZLength) < 0.01
                        and abs(now.XLength - box.XLength) < 0.01, (now, box))
    for name, f in (("a ball", (1, 1, 2)), ("a column", (1.5, 0.8, 1))):
        with closing(Any(ctx, f"{name}'s outline", made[name][0])) as m:
            m.then(f"scaled {f}", scale("sc", f))
            got = opened(m)
            sizes = [x["edit"]["object"] for sec in inspect(m.s.model, "a")["summary"]["values"] for x in sec["fields"] if x.get("edit")]
            m.check("opening it asks for its sizes in Properties", got["drawing"] is None and got["step"]["kind"] == "sized"
                    and got["step"]["object"] in sizes, (got, sizes))
    with closing(Any(ctx, "a cut in a stretched loft", made["a loft"][0])) as m:
        cut = [scale("sc", (1.5, 0.8, 1)), dict(id="r9", type="circle", plane=dict(on=dict(body="a", normal=UP, point=[0, 0, 60])), radius=5),
               dict(id="c9", type="push_pull", target=dict(rect="r9"), distance=-10)]
        m.then("a cut in its top", *cut)
        was, name = m.solid(), m.step("a", 2).Name
        d = opened(m, name=name)["drawing"]
        small = redrawn(d, None)
        small["geometry"][0]["radius"] = 2.5
        m.then("the cut's outline half the size", *cut, small)
        m.check("only the cut changed", abs(m.solid().Volume - was.Volume - 589.049) < 0.1, m.solid().Volume - was.Volume)
    for name, ops, top in (("a rectangle", board("a", (0, 0, 0), (60, 40), 20.0), 20), ("a hexagon", made["a hexagon"][0], 20)):
        with closing(Any(ctx, f"{name} with its outline edited", ops)) as m:
            d = opened(m)["drawing"]
            corner = max((g["a"] for g in d["geometry"]), key=lambda p: p[0] + p[1])
            sides = redrawn(d, lambda u, v: [u + 12, v + 5] if abs(u - corner[0]) + abs(v - corner[1]) < 1e-4 else [u, v])
            g = next(g for g in sides["geometry"] if g["a"] != g["b"])                 # and one side in two: a new line, listed last
            mid = [(p + q) / 2 + r for p, q, r in zip(g["a"], g["b"], (3, -4))]
            sides["geometry"].append(dict(kind="line", a=mid, b=g["b"], of=g["was"]))
            g["b"] = mid
            if not m.then("one corner out, one side in two", sides):
                continue
            was = m.solid()
            m.check("the window is told its shape", (m.s.export(tempfile.mkdtemp(prefix="scale-out-", dir=ctx.TESTDIR))[0][0]).get("scale"))
            for f in WAYS:
                m.then(f"then scaled {f}", sides, scale("sc", f))
                m.check(f"then scaled {f}: where the stretch sends it", on(was, m.solid(), f) < 0.01
                        and abs(m.solid().Volume / was.Volume / (f[0] * f[1] * f[2]) - 1) < 1e-6, (on(was, m.solid(), f), m.solid().Volume))


def fresh(ops):
    with closing(Session("")) as s:
        s.sync(ops)
        return s.model.world_shape(s.model.body("a")).copy()


def refusals(ctx):
    """What still refuses: a skew, and a board fitted to another."""
    turn = dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=UP, angle=30.0)
    for name in ("a loft", "a column"):
        with closing(Any(ctx, f"{name} at an angle", shapes()[name][0] + [turn])) as m:
            before = m.facts("a")
            with ctx.affects("a"):
                m.s.sync(m.ops + [scale("sc", (2, 1, 1))])
            m.refused("skewed", m.s.status()[-1], before, "a", "angle", "skewed")


def tells_the_window(ctx):
    """bodies.json says beforehand which stretches FreeCAD's Scale will do, and nothing for a rectangular board."""
    made, want = shapes(), {"a ball": [], "a column": [], "a hexagon": [], "a loft": ["x", "y", "z", "xy", "xz", "yz"], "a square loft": [],
                            "a turned ring": ["x", "y", "xz", "yz"], "a joined board": ["x", "y", "z", "xy", "xz", "yz", "xyz"]}
    for name, steps in want.items():
        with closing(Any(ctx, f"{name} in bodies.json", made[name][0])) as m:
            out = tempfile.mkdtemp(prefix="scale-facts-", dir=ctx.TESTDIR)
            facts = m.s.export(out)[0][0]["scale"]
            m.check("its Scale steps", facts and facts["steps"] == steps, facts)
    with closing(Any(ctx, "a plain board in bodies.json", board("a", (0, 0, 0), (100, 50), 20.0))) as m:
        m.check("nothing", m.s.export(tempfile.mkdtemp(prefix="scale-facts-", dir=ctx.TESTDIR))[0][0]["scale"] is None)


def turned_sweep(ctx):
    ops = shapes()["a sweep"][0]
    turn = dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=UP, angle=30.0)
    with closing(Any(ctx, "a sweep turned before scaling", ops)) as m:
        expected = m.solid().copy()
        expected.rotate(App.Vector(), App.Vector(0, 0, 1), 30)
        if m.then("turned", turn):
            m.check("its path turned too", on(expected, m.solid(), (1, 1, 1)) < 0.01, m.solid().BoundBox)
        if m.then("then doubled", turn, scale("sc", (2, 2, 2))):
            m.check("its turn survived", on(expected, m.solid(), (2, 2, 2)) < 0.01, m.solid().BoundBox)
