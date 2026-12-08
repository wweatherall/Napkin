"""Chamfer (H356, I98): a `chamfer` op bevels edges named by geometry ({body, a, b}) with PartDesign::Chamfer.

On a 600 x 400 x 18 plank: one top edge at an equal 5 mm loses 12.5 x 600 mm^3; two distances put the first on the
reference face (the one whose outward normal has the larger z, then y, then x: the top face of a top edge, the left
or right face of a vertical one, whichever way FreeCAD's own face order falls), `flip` the other way round; distance
and angle's second distance is distance x tan(angle); the four top edges (FreeCAD wants opposite FlipDirection on
some of them) all end up with the first distance on the top; 30 mm on an 18 mm board is refused, saying why, and
leaves nothing behind."""
import math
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

    def refused(st, a, b):
        e = st[-1]
        return [("refused", e["status"] == "failed", e),
                ("saying why", "chamfer" in e.get("message", "") and "18 mm across" in e.get("message", ""), e.get("message")),
                ("nothing left behind", not _chamfers(ctx.S.model), _chamfers(ctx.S.model))]
    ctx.step("chamfer: 30 mm on an 18 mm board is refused, saying why", FIX + PLANK + [
        chamfer("chm_c", [edge(a, b) for a, b in TOP], 30)], refused)
    ctx.step("chamfer: an angle of 90 degrees is refused", FIX + PLANK + [
        chamfer("chm_c", [edge(f0, f1)], 5, angle=90)], lambda st, a, b: [
        ("refused", st[-1]["status"] == "failed" and "between 0 and 90" in st[-1].get("message", ""), st[-1])])
    ctx.step("chamfer: an edge that isn't there is refused", FIX + PLANK + [
        chamfer("chm_c", [edge((X + 50, Y + 50, 18), (X + 70, Y + 50, 18))], 5)], lambda st, a, b: [
        ("refused", st[-1]["status"] == "failed" and "isn't on" in st[-1].get("message", ""), st[-1])])
