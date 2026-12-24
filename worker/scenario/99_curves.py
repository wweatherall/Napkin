"""H363/P21: a `curve` op saves one native cubic B-spline by control points; a loop of a line and a curve pushes to a
valid solid; undo and reopen keep it; the window's sample points (viewport/tests/curve_cases.json) are FreeCAD's."""
import json
from pathlib import Path

import FreeCAD as App
import Part
from curve import bspline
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
        c = bspline([App.Vector(*p) for p in case["poles"]])
        count = (len(case["poles"]) - 3) * case["per_span"]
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
                ("its poles are the clicked points", all((obj.Placement.multVec(p) - App.Vector(*q)).Length < 1e-6
                                                       for p, q in zip(g.getPoles(), POLES)), [tuple(p) for p in g.getPoles()]),
                ("it is a valid single edge from first to last pole", shape.isValid() and len(shape.Edges) == 1
                 and (shape.Edges[0].Vertexes[0].Point - App.Vector(*POLES[0])).Length < 1e-6
                 and (shape.Edges[-1].Vertexes[-1].Point - App.Vector(*POLES[-1])).Length < 1e-6, shape.Length)]

    ctx.step("curve: an open curve is one native B-spline", ctx.FIX + [curve], check_open)

    def refuses(name, poles, why):
        ctx.step("curve: " + name, ctx.FIX + [dict(curve, id="bad", poles=poles)],
                 lambda st, a, b: [("rejected: " + why, st[-1]["status"] != "ok" and why in st[-1].get("message", ""), st[-1])])
    refuses("three points are refused", POLES[:3], "at least four")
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
