"""H363/P21: a `curve` op saves one native cubic B-spline by control points; a loop of a line and a curve pushes to a
valid solid; undo and reopen keep it; the window's sample points (viewport/tests/curve_cases.json) are FreeCAD's."""
import json
import struct
from pathlib import Path

import FreeCAD as App
import Part
from curve import bspline, periodic_bspline
from scenario.context import face, ok, only, snap
from session import Session

requires = ()

POLES = [[1200, 0, 0], [1230, 60, 0], [1270, 60, 0], [1300, 0, 0]]


def _sketch(ctx, oid):
    return next(o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "") == oid)


def run(ctx):
    # P21: the sample points the window's quick test compares against are what FreeCAD returns now.
    cases = json.loads((Path(__file__).resolve().parents[2] / "viewport" / "tests" / "curve_cases.json").read_text())
    worst = 0.0
    for case in cases:
        closed = case.get("closed", False)
        c = (periodic_bspline if closed else bspline)([App.Vector(*p) for p in case["poles"]])
        count = (len(case["poles"]) if closed else max(1, len(case["poles"]) - 3)) * case["per_span"]
        for i, want in enumerate(case["points"]):
            t = c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / count
            worst = max(worst, (c.value(t) - App.Vector(*want)).Length)
    ctx.check("curve: the window's sample points are FreeCAD's (largest difference %.2e mm)" % worst, worst < 1e-9, worst)

    plane = {"origin": POLES[0], "normal": [0, 0, 1]}
    curve = dict(id="c1", type="curve", plane=plane, poles=POLES)

    def check_open(st, a, b):
        obj = _sketch(ctx, "c1")
        g = obj.Geometry[0]
        shape = Part.getShape(obj)
        return [ok(st, 1), only(a, b, set()),
                ("one B-spline of degree 3 with its four poles", g.TypeId == "Part::GeomBSplineCurve" and g.Degree == 3
                 and len(g.getPoles()) == 4, (g.TypeId, g.Degree)),
                ("its poles stay exposed at DoF 0 with no unstable knot points",
                 sum(geo.TypeId == "Part::GeomCircle" for geo in obj.Geometry[1:]) == 4
                 and not any(geo.TypeId == "Part::GeomPoint" for geo in obj.Geometry[1:])
                 and obj.solve() == 0 and obj.DoF == 0,
                 ([geo.TypeId for geo in obj.Geometry], obj.solve(), obj.DoF)),
                ("its poles are the clicked points", all((obj.Placement.multVec(p) - App.Vector(*q)).Length < 1e-6
                                                       for p, q in zip(g.getPoles(), POLES)), [tuple(p) for p in g.getPoles()]),
                ("it is a valid single edge from first to last pole", shape.isValid() and len(shape.Edges) == 1
                 and (shape.Edges[0].Vertexes[0].Point - App.Vector(*POLES[0])).Length < 1e-6
                 and (shape.Edges[-1].Vertexes[-1].Point - App.Vector(*POLES[-1])).Length < 1e-6, shape.Length)]

    ctx.step("curve: an open curve is one native B-spline", ctx.FIX + [curve], check_open)

    # H826: FreeCAD's solver refused about one open curve in 25, at random; these are William's poles (bundle 005356).
    his = [[-8229.6, -7315.2, 0], [-7924.8, -7010.4, 0], [-7620, -7315.2, 0], [-7924.8, -7620, 0], [-8229.6, -7620, 0],
           [-8229.6, -7315.2, 0]]
    for go in range(5):          # fifteen at a time: FreeCAD keeps 20 undo steps
        ctx.step(f"curve: the same curve solves every time ({go + 1} of 5)",
                 ctx.FIX + [dict(curve, id=f"same{i}", plane=dict(plane, origin=his[0]), poles=his) for i in range(15)],
                 lambda st, a, b: [("none refused", all(s["status"] == "ok" for s in st),
                                    [s.get("message") for s in st if s["status"] != "ok"][:3])])

    def refuses(name, poles, why):
        ctx.step("curve: " + name, ctx.FIX + [dict(curve, id="bad", poles=poles)],
                 lambda st, a, b: [("rejected: " + why, st[-1]["status"] != "ok" and why in st[-1].get("message", ""), st[-1])])
    refuses("two points are refused", POLES[:2], "at least three")
    refuses("out and back to the start is refused", [POLES[0], POLES[1], POLES[0]], "three distinct")

    def three(st, a, b):
        obj = _sketch(ctx, "c3")
        g = obj.Geometry[0]
        return [ok(st, 1), ("three points make one bend through the first and last", g.Degree == 2 and len(g.getPoles()) == 3
                            and Part.getShape(obj).isValid() and obj.solve() == 0 and obj.DoF == 0, (g.Degree, obj.solve(), obj.DoF))]
    ctx.step("curve: three points make a curve", ctx.FIX + [dict(curve, id="c3", poles=POLES[:3])], three)
    refuses("a point off the plane is refused", POLES[:3] + [[1300, 0, 5]], "drawing plane")
    refuses("a repeated point is refused", [POLES[0], POLES[1], POLES[1], POLES[3]], "must not repeat")

    # Mesh points on a board face can be slightly off its exact plane.
    stock = [
        dict(id="curve_stock_rect", type="rect", plane=plane, size=[100, 100]),
        dict(id="curve_stock_pad", type="new_board", target={"rect": "curve_stock_rect"},
             distance=20, body="curve_stock"),
    ]
    on_face = dict(curve, plane={"on": face("curve_stock", (0, 0, 1), (1200, 0, 20.005))},
                   poles=[[x, y, 20 + offset] for (x, y, _), offset in zip(POLES, [0.005, -0.005, 0.005, -0.005])])

    def projected(st, _before, _after):
        sketch = _sketch(ctx, "c1") if st[-1]["status"] == "ok" else None
        poles = [sketch.Placement.multVec(p) for p in sketch.Geometry[0].getPoles()] if sketch else []
        return [("face curve projects all four mesh poles onto its exact plane",
                 len(poles) == 4 and all((p - App.Vector(x, y, 20)).Length < 1e-6
                                         for p, (x, y, _) in zip(poles, POLES)), st[-1])]

    ctx.step("curve: mesh pick tolerance on a board face", ctx.FIX + stock + [on_face], projected)

    # A loop of the curve and a closing line, pushed to a board; the window's outline is the curve's samples.
    c = bspline([App.Vector(*p) for p in POLES])
    count = 16
    outline = [list(c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / count)) for i in range(count)]
    line = dict(id="l1", type="line", plane={"origin": POLES[-1], "normal": [0, 0, 1]}, end=POLES[0])
    region = dict(outline=outline + [POLES[-1]], holes=[], normal=[0, 0, 1], lines=["c1", "l1"])
    push = dict(id="p1", type="new_board", target={"region": region}, distance=20, body="cb")
    story = ctx.FIX + [curve, line, push]
    wire = Part.Wire([c.toShape(), Part.makeLine(App.Vector(*POLES[-1]), App.Vector(*POLES[0]))])
    area = Part.Face(wire).Area

    def check_loop(st, a, b):
        shape = ctx.S.model.world_shape(ctx.S.model.body("cb"))
        return [ok(st, 3), only(a, b, {"cb"}),
                ("one valid solid", shape.isValid() and len(shape.Solids) == 1, ""),
                ("its volume is the exact area times 20", abs(shape.Volume - area * 20) < 0.02 * area, (shape.Volume, area * 20)),
                ("the wall is a B-spline surface, not facets", any("BSpline" in type(f.Surface).__name__ or "Extrusion" in type(f.Surface).__name__
                                                                  for f in shape.Faces), [type(f.Surface).__name__ for f in shape.Faces])]

    ctx.step("curve: a line and a curve make a face that pushes to a solid", story, check_loop)
    ctx.S.sync(story)
    live = snap(ctx.S)
    ctx.S.sync(story[:-1])
    ctx.check("curve: undo removes the board and keeps the drawings",
              "cb" not in ctx.S.model.bodies() and _sketch(ctx, "c1") is not None)
    ctx.S.sync(story)
    ctx.check("curve: redo restores the exact state", snap(ctx.S) == live)
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("curve: reopened, the board keeps its native B-spline sketch with no loose curve left behind",
              snap(ctx.S) == live
              and not [o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")]
              and any(g.TypeId == "Part::GeomBSplineCurve" for g in ctx.S.model.body("cb").Tip.Profile[0].Geometry))
    ctx.S.sync(ctx.FIX)

    # H807: a closed curve is one periodic B-spline, smooth all the way round; it pushes to a valid solid, and undo and
    # reopen keep it. The poles are the ones a click on the start made in the window's quick test.
    ring = [[43.3, 27.1, 0], [100.0, 19.0, 0], [90.0, 81.0, 0]]
    loop = dict(id="c2", type="curve", plane={"origin": ring[0], "normal": [0, 0, 1]}, poles=ring, closed=True)

    def check_closed(st, a, b):
        obj = _sketch(ctx, "c2")
        g = obj.Geometry[0]
        shape = Part.getShape(obj)
        return [ok(st, 1), only(a, b, set()),
                ("one periodic B-spline of degree 3 with the three poles", g.TypeId == "Part::GeomBSplineCurve"
                 and g.isPeriodic() and g.Degree == 3 and len(g.getPoles()) == 3, (g.TypeId, g.Degree)),
                ("its poles are the clicked points", all((obj.Placement.multVec(p) - App.Vector(*q)).Length < 1e-6
                                                       for p, q in zip(g.getPoles(), ring)), [tuple(p) for p in g.getPoles()]),
                ("the sketch solves and is one closed edge", obj.solve() == 0 and shape.isValid() and len(shape.Edges) == 1
                 and shape.Edges[0].isClosed(), (obj.solve(), len(shape.Edges)))]

    ctx.step("curve: a closed curve is one periodic B-spline", ctx.FIX + [loop], check_closed)

    def refuses_closed(name, poles, why):
        ctx.step("curve: " + name, ctx.FIX + [dict(loop, id="bad2", poles=poles)],
                 lambda st, a, b: [("rejected: " + why, st[-1]["status"] != "ok" and why in st[-1].get("message", ""), st[-1])])
    refuses_closed("two points can't close", ring[:2], "at least three")
    refuses_closed("a last point on the first is refused", ring + [ring[0]], "must not repeat")

    region_c = periodic_bspline([App.Vector(*p) for p in ring])
    count = 16 * len(ring)
    outline2 = [list(region_c.value(region_c.FirstParameter + (region_c.LastParameter - region_c.FirstParameter) * i / count)) for i in range(count)]
    # The window's outline is in single precision, a few micrometres off the exact curve (H807: that once emptied a boolean).
    outline2 = [[struct.unpack("f", struct.pack("f", v))[0] for v in pt] for pt in outline2]
    region2 = dict(outline=outline2, holes=[], normal=[0, 0, 1], lines=["c2"])
    push2 = dict(id="p2", type="new_board", target={"region": region2}, distance=20, body="cc")
    story2 = ctx.FIX + [loop, push2]
    area2 = Part.Face(Part.Wire([region_c.toShape()])).Area

    def check_closed_push(st, a, b):
        shape = ctx.S.model.world_shape(ctx.S.model.body("cc"))
        return [ok(st, 2), only(a, b, {"cc"}),
                ("one valid solid", shape.isValid() and len(shape.Solids) == 1, ""),
                ("its volume is the exact area times 20", abs(shape.Volume - area2 * 20) < 0.02 * area2, (shape.Volume, area2 * 20))]

    ctx.step("curve: a closed curve pushes to a solid", story2, check_closed_push)
    ctx.S.sync(story2)
    live2 = snap(ctx.S)
    ctx.S.sync(story2[:-1])
    ctx.check("curve: undo takes the closed curve's board away and keeps the drawing",
              "cc" not in ctx.S.model.bodies() and _sketch(ctx, "c2") is not None)
    ctx.S.sync(story2)
    ctx.check("curve: redo restores the closed curve's exact state", snap(ctx.S) == live2)
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("curve: reopened, the closed curve's board keeps its periodic B-spline sketch",
              snap(ctx.S) == live2
              and any(g.TypeId == "Part::GeomBSplineCurve" and g.isPeriodic() for g in ctx.S.model.body("cc").Tip.Profile[0].Geometry))
    ctx.S.sync(ctx.FIX)
