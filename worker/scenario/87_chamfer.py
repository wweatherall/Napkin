"""Chamfer (H356, I98): a `chamfer` op bevels edges named by geometry ({body, a, b}) with PartDesign::Chamfer.

On a 600 x 400 x 18 plank: one top edge at an equal 5 mm loses 12.5 x 600 mm^3; two distances put the first on the
reference face (the one whose outward normal has the larger z, then y, then x: the top face of a top edge, the left
or right face of a vertical one, whichever way FreeCAD's own face order falls), `flip` the other way round; distance
and angle's second distance is distance x tan(angle); the four top edges (FreeCAD wants opposite FlipDirection on
some of them) all end up with the first distance on the top; 30 mm on an 18 mm board is refused, saying why, and
leaves nothing behind."""
import math
from naming import step_of
from scenario.context import ok, only

requires = ()

X, Y = 3000.0, 4000.0           # away from the fixture
PLANK = [{"id": "chm_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [600, 400]},
         {"id": "chm_p", "type": "new_board", "target": {"rect": "chm_r"}, "distance": 18, "body": "chm"}]
FRONT = ((X, Y, 18), (X + 600, Y, 18))             # top edge on the front face (-y)
TOP = [FRONT, ((X + 600, Y, 18), (X + 600, Y + 400, 18)),
       ((X, Y + 400, 18), (X + 600, Y + 400, 18)), ((X, Y, 18), (X, Y + 400, 18))]
LEFT_POST = ((X, Y, 0), (X, Y, 18))                # vertical, front-left
RIGHT_POST = ((X + 600, Y, 0), (X + 600, Y, 18))   # vertical, front-right


def edge(a, b):
    return {"body": "chm", "a": list(a), "b": list(b)}


def chamfer(oid, targets, size, size2=None, angle=None, flip=None):
    op = {"id": oid, "type": "chamfer", "targets": targets, "size": size}
    if size2 is not None:
        op.update(kind="distances", size2=size2)
    if angle is not None:
        op.update(kind="angle", size2=angle)
    if flip is not None:
        op["flip"] = flip
    return op


def _chamfers(model):
    return [o for o in model.definition(model.body("chm")).Group if o.TypeId == "PartDesign::Chamfer"]


def has_vertex(model, pt, tol=0.01):
    shape = model.body("chm").Shape
    return any(math.dist(v.Point, pt) < tol for v in shape.Vertexes)


def run(ctx):
    FIX = ctx.FIX
    base = 600 * 400 * 18.0

    def lost(b):
        return base - b["boards"]["chm"]["vol"]

    def one(label, ops, size_pts, want_drop):
        """A step: accepted, the volume lost, and vertices that must be there (model points)."""
        def check(st, a, b):
            m = ctx.S.model
            return [ok(st, 3), only(a, b, {"chm"}),
                    ("volume lost", abs(lost(b) - want_drop) <= 0.5, (round(lost(b), 2), round(want_drop, 2))),
                    ("one PartDesign::Chamfer", len(_chamfers(m)) == 1, [o.Name for o in _chamfers(m)])] + [
                (f"a vertex at {tuple(round(x, 2) for x in p)}", has_vertex(m, p),
                 sorted({tuple(round(x, 2) for x in v.Point) for v in m.body("chm").Shape.Vertexes})) for p in size_pts]
        ctx.step(label, FIX + PLANK + ops, check)

    f0, f1 = FRONT
    one("chamfer: a top edge at an equal 5 mm", [chamfer("chm_c", [edge(f0, f1)], 5)],
        [(X, Y + 5, 18), (X, Y, 13)], 12.5 * 600)
    one("chamfer: two distances, the first on the top face", [chamfer("chm_c", [edge(f0, f1)], 5, size2=10)],
        [(X, Y + 5, 18), (X, Y, 8)], 25 * 600)
    one("chamfer: flip puts the first distance on the front face", [chamfer("chm_c", [edge(f0, f1)], 5, size2=10, flip=True)],
        [(X, Y + 10, 18), (X, Y, 13)], 25 * 600)
    d2 = 10 * math.tan(math.radians(30))
    one("chamfer: distance and angle, 10 mm on the top at 30 degrees", [chamfer("chm_c", [edge(f0, f1)], 10, angle=30)],
        [(X, Y + 10, 18), (X, Y, 18 - d2)], 0.5 * 10 * d2 * 600)
    one("chamfer: a vertical edge on the left, the first distance on the left face",
        [chamfer("chm_c", [edge(*LEFT_POST)], 5, size2=10)], [(X, Y + 5, 0), (X + 10, Y, 0)], 25 * 18)
    one("chamfer: a vertical edge on the right, the first distance on the right face",
        [chamfer("chm_c", [edge(*RIGHT_POST)], 5, size2=10)], [(X + 600, Y + 5, 0), (X + 590, Y, 0)], 25 * 18)

    def four(st, a, b):
        m = ctx.S.model
        top = [v for v in m.body("chm").Shape.Vertexes if abs(v.Point.z - 18) < 0.01]
        xs = [v.Point.x for v in top]
        ys = [v.Point.y for v in top]
        return [ok(st, 3), ("the top face shrinks by 5 mm on every side",
                            abs(min(xs) - (X + 5)) < 0.01 and abs(max(xs) - (X + 595)) < 0.01
                            and abs(min(ys) - (Y + 5)) < 0.01 and abs(max(ys) - (Y + 395)) < 0.01, (min(xs), max(xs), min(ys), max(ys))),
                ("the sides drop 10 mm", any(abs(v.Point.z - 8) < 0.01 and abs(v.Point.x - X) < 0.01 for v in m.body("chm").Shape.Vertexes), ""),
                ("no more than two chamfers", 1 <= len(_chamfers(m)) <= 2, len(_chamfers(m)))]
    ctx.step("chamfer: the four top edges, 5 on the top and 10 down the sides", FIX + PLANK + [
        chamfer("chm_c", [edge(a, b) for a, b in TOP], 5, size2=10)], four)

    # H842: beside a notch only one way round fits, whichever order FreeCAD's own faces fall in on that edge (the
    # front and back top edges differ): 3 on the top fits, 10 on the top runs into the notch and is refused.
    back = ((X, Y + 400, 18), (X + 600, Y + 400, 18))
    for where, (e0, e1), at, y0, inward in (("front", FRONT, Y + 6, Y, 1), ("back", back, Y + 374, Y + 400, -1)):
        notch = [{"id": "chm_nr", "type": "rect", "size": [40, 20],
                  "plane": {"on": {"body": "chm", "normal": [0, 0, 1], "point": [X + 280, at, 18]}}},
                 {"id": "chm_np", "type": "push_pull", "target": {"rect": "chm_nr"}, "distance": -6}]
        bevel = lambda flip: chamfer("chm_c", [edge(e0, e1)], 3, size2=10, flip=flip)
        ctx.step(f"chamfer: 3 x 10 on the {where} top edge beside a notch, 3 on the top, fits", FIX + PLANK + notch + [
            bevel(False)], lambda st, a, b, y0=y0, inward=inward: [
            ok(st, 3), ("3 on the top, 10 down the side", has_vertex(ctx.S.model, (X, y0 + 3 * inward, 18))
                        and has_vertex(ctx.S.model, (X, y0, 8)), len(_chamfers(ctx.S.model)))])
        ctx.step(f"chamfer: 3 x 10 on the {where} top edge beside a notch, 10 on the top, is refused", FIX + PLANK + notch + [
            bevel(True)], lambda st, a, b: [
            ("refused, saying why", st[-1]["status"] == "failed" and "Can't chamfer this edge" in st[-1].get("message", ""),
             st[-1]), ("nothing left behind", not _chamfers(ctx.S.model), _chamfers(ctx.S.model))])
        # a size typed in Properties that doesn't fit: the largest that does is worked out the way round FreeCAD
        # measures this edge (the feature's own FlipDirection), so 10 -> 20 down the 18 mm side suggests 2.69 x 17.93
        ctx.S.sync(FIX + PLANK + notch + [bevel(False)])
        typed = {"id": "chm_t", "type": "property_edit", "body": "chm", "object": _chamfers(ctx.S.model)[0].Name,
                 "property": "Size2", "value": "20mm", "mode": "value"}
        ctx.step(f"chamfer: 3 x 20 typed on the {where} edge is refused with the largest that fits", FIX + PLANK + notch + [
            bevel(False), typed], lambda st, a, b: [
            ("refused, with the size that fits", st[-1]["status"] == "failed"
             and "fits is 2.69 mm and 17.93 mm" in st[-1].get("message", ""), st[-1].get("message"))])
        ctx.S.sync(FIX)
    # made flipped (10 on the top, 3 down the front), then 3 -> 20 typed: the 20 runs down the 18 mm front, so the
    # largest that fits keeps it under 18; read as if unflipped it would land on the top and seem to fit
    flipped = chamfer("chm_c", [edge(*FRONT)], 3, size2=10, flip=True)
    ctx.S.sync(FIX + PLANK + [flipped])
    typed = {"id": "chm_t", "type": "property_edit", "body": "chm", "object": _chamfers(ctx.S.model)[0].Name,
             "property": "Size", "value": "20mm", "mode": "value"}
    ctx.step("chamfer: 20 typed down the side of a flipped chamfer is refused with the largest that fits",
             FIX + PLANK + [flipped, typed], lambda st, a, b: [
                 ("refused, with the size that fits", st[-1]["status"] == "failed"
                  and "fits is 17.99 mm and 8.995 mm" in st[-1].get("message", ""), st[-1].get("message"))])
    ctx.S.sync(FIX)

    def refused(st, a, b):
        e = st[-1]
        return [("refused", e["status"] == "failed", e),
                ("saying why", "chamfer" in e.get("message", "") and "17.99 mm" in e.get("message", ""), e.get("message")),
                ("nothing left behind", not _chamfers(ctx.S.model), _chamfers(ctx.S.model))]
    top_edges = [edge(a, b) for a, b in TOP]
    ctx.step("chamfer: 30 mm on an 18 mm board is refused with the largest verified cut", FIX + PLANK + [
        chamfer("chm_c", top_edges, 30)], refused)
    ctx.step("chamfer: the suggested 17.99 mm cut fits", FIX + PLANK + [chamfer("chm_c", top_edges, 17.99)],
             lambda st, a, b: [ok(st, 3), ("native chamfer created", len(_chamfers(ctx.S.model)) == 1, lost(b))])

    def point(st, a, b):
        m = ctx.S.model
        board = m.body("chm")
        tip = m.definition(board).Tip
        pocket = tip.TypeId == "PartDesign::Pocket"
        ridge = ((X, Y, 0), (X + 600, Y, 0))
        return [ok(st, 3), only(a, b, {"chm"}),
                ("the triangle takes the full 18 mm", abs(lost(b) - 0.5 * 18**2 * 600) < 0.5, lost(b)),
                ("the former corner is gone", not any(has_vertex(m, pt) for pt in FRONT), FRONT),
                ("the bevel reaches the bottom ridge", all(has_vertex(m, pt) for pt in ridge), ridge),
                ("named as a chamfer in Properties", step_of(tip, 1)["label"] == "Chamfer to a point", tip.Label),
                ("one native editable triangular Pocket", pocket and tip.Profile[0].TypeId == "Sketcher::SketchObject"
                 and tip.Profile[0].GeometryCount == 3 and abs(tip.Length.Value - 600) < 0.01, tip.TypeId)]

    point_op = {"id": "chm_c", "type": "chamfer", "kind": "point", "targets": [edge(f0, f1)]}
    ctx.step("chamfer: cut the top edge across the full front face to a point", FIX + PLANK + [point_op], point)
    ctx.step("chamfer: a typed chamfer without a distance is refused",
             FIX + PLANK + [{**point_op, "kind": "equal"}], lambda st, a, b: [
                 ("refused", st[-1]["status"] == "failed" and "needs a distance" in st[-1].get("message", ""), st[-1])])
    ctx.step("chamfer: an angle of 90 degrees is refused", FIX + PLANK + [
        chamfer("chm_c", [edge(f0, f1)], 5, angle=90)], lambda st, a, b: [
        ("refused", st[-1]["status"] == "failed" and "between 0 and 90" in st[-1].get("message", ""), st[-1])])
    ctx.step("chamfer: an edge that isn't there is refused", FIX + PLANK + [
        chamfer("chm_c", [edge((X + 50, Y + 50, 18), (X + 70, Y + 50, 18))], 5)], lambda st, a, b: [
        ("refused", st[-1]["status"] == "failed" and "isn't on" in st[-1].get("message", ""), st[-1])])
