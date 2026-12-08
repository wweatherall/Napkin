"""Edge profiles (T293, I98, H360): `profile_cut` and `profile_add` sweep a router profile along edges with one
PartDesign::SubtractivePipe / AdditivePipe per Body, exact, editable, found again from geometry at every rebuild.

H357's cases on a 600 x 400 x 18 plank: (a) one straight edge, a cove of 8 mm removes pi 8^2 / 4 x 600 mm^3;
(b) the top face's whole outline (no targets) mitres four corners, each short by 2 r^3 / 3; (c) a disc board's
curved edge (Pappus) and an obtuse bevel's edge, where the cutter reaches past the side face so no lip is left;
(d) an asymmetric 12 x 6 profile rides the top or, flipped, the front face; (e) an inside corner (a wall on the
plank): profile_add fills it with a cove moulding, profile_cut is a router bit with a bottom bearing that rides the
wall and cuts the floor up to it, leaving the wall untouched (probes/H360-bottom-bearing). Also the five presets,
refusals that say why and leave nothing behind, and a changed size. Every step is undone and reopened by the
scenario runner."""
import math
from scenario.context import face, ok, only

requires = ()

X, Y = 3000.0, 5000.0           # away from the fixture
L, W, H = 600.0, 400.0, 18.0
BASE = L * W * H
PLANK = [{"id": "prf_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [L, W]},
         {"id": "prf_p", "type": "new_board", "target": {"rect": "prf_r"}, "distance": H, "body": "prf"}]
TOP = face("prf", [0, 0, 1], [X + 300, Y + 100, H])
FRONT_EDGE = {"body": "prf", "a": [X, Y, H], "b": [X + L, Y, H]}
WALL = [{"id": "prf_wr", "type": "rect", "plane": {"on": face("prf", [0, 0, 1], [X, Y + 376, H])}, "size": [L, 24]},
        {"id": "prf_wp", "type": "push_pull", "target": {"rect": "prf_wr"}, "distance": 40}]
INSIDE = {"body": "prf", "a": [X, Y + 376, H], "b": [X + L, Y + 376, H]}
CIRCLE_AT = (X, Y - 500)


def cove(r):
    return math.pi * r * r / 4


def op(oid, kind, ref, targets=None, name="cove", **kw):
    o = {"id": oid, "type": kind, "face": ref, "profile": {"name": name}}
    if targets is not None:
        o["targets"] = targets
    o.update(kw)
    return o


def _pipes(model, bid):
    return [o for o in model.definition(model.body(bid)).Group if o.TypeId in
            ("PartDesign::SubtractivePipe", "PartDesign::AdditivePipe")]


def run(ctx):
    FIX = ctx.FIX

    def solid(bid, p):
        shape = ctx.S.model.body(bid).Shape
        import FreeCAD as App
        return shape.isInside(App.Vector(*p), 1e-6, True)

    def drop(b, bid="prf", base=BASE):
        return base - b["boards"][bid]["vol"]

    def a_edge(st, a, b):
        return [ok(st, 3), only(a, b, {"prf"}),
                ("one SubtractivePipe, the tip", len(_pipes(ctx.S.model, "prf")) == 1
                 and ctx.S.model.body("prf").Tip == _pipes(ctx.S.model, "prf")[0], ""),
                ("volume lost is pi r^2 / 4 x the edge", abs(drop(b) - cove(8) * L) < 0.5, (round(drop(b), 2), round(cove(8) * L, 2))),
                ("inside the cove: empty", not solid("prf", (X + 300, Y + 1, H - 1)), ""),
                ("beyond the cove: solid", solid("prf", (X + 300, Y + 7, H - 11)), "")]
    ctx.step("profile_cut: a cove of 8 mm on one straight edge", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], size=8)], a_edge)

    corners = 4 * 2 * 8 ** 3 / 3
    P = 2 * (L + W)

    def outline(st, a, b):
        want = cove(8) * P - corners
        return [ok(st, 3), ("the whole outline: pi r^2/4 x perimeter less 2r^3/3 per mitred corner",
                            abs(drop(b) - want) < 1, (round(drop(b), 2), round(want, 2))),
                ("one pipe in the one transaction", len(_pipes(ctx.S.model, "prf")) == 1, "")]
    ctx.step("profile_cut: the top face's whole outline, mitred corners", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, size=8)], outline)

    # (c) curved: a disc board, the ring by Pappus
    R = 100.0
    disc = [{"id": "prf_cr", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [CIRCLE_AT[0], CIRCLE_AT[1], 0]}, "radius": R},
            {"id": "prf_cp", "type": "new_board", "target": {"rect": "prf_cr"}, "distance": H, "body": "prf_disc"}]
    disc_top = face("prf_disc", [0, 0, 1], [CIRCLE_AT[0] + 10, CIRCLE_AT[1], H])

    def ring(st, a, b):
        want = cove(8) * 2 * math.pi * (R - 4 * 8 / (3 * math.pi))
        got = math.pi * R * R * H - b["boards"]["prf_disc"]["vol"]
        return [ok(st, 3), ("a circle's outline: Pappus", abs(got - want) < 2, (round(got, 2), round(want, 2)))]
    ctx.step("profile_cut: a disc board's curved edge", FIX + disc + [op("prf_d", "profile_cut", disc_top, size=8)], ring)

    # (c) obtuse: a 10 mm chamfer's top edge meets the bevel at 135 degrees; the cutter reaches past it
    bevel = [{"id": "prf_ch", "type": "chamfer", "targets": [FRONT_EDGE], "size": 10}]
    bevel_edge = {"body": "prf", "a": [X, Y + 10, H], "b": [X + L, Y + 10, H]}

    def obtuse(st, a, b):
        shape = ctx.S.model.body("prf").Shape
        return [ok(st, 4), ("one valid solid", shape.isValid() and len(shape.Solids) == 1, ""),
                ("no lip under the bevel where the cutter reaches (x -1, 2 mm down)", not solid("prf", (X + 300, Y + 9, H - 2)), ""),
                ("below the cutter's depth the bevel's material is still there", solid("prf", (X + 300, Y + 9, H - 7)), "")]
    ctx.step("profile_cut: an obtuse bevel edge leaves no lip", FIX + PLANK + bevel + [
        op("prf_c", "profile_cut", TOP, [bevel_edge], size=4)], obtuse)

    # (d) asymmetric: width 12 along the face it rides, depth 6 into the board
    area = math.pi * 12 * 6 / 4

    def has_vertex(pt):
        return any(math.dist(v.Point, pt) < 0.01 for v in ctx.S.model.body("prf").Shape.Vertexes)

    def asym(top):
        pts = [(X, Y + 12, H), (X, Y, H - 6)] if top else [(X, Y + 6, H), (X, Y, H - 12)]

        def check(st, a, b):
            return [ok(st, 3), ("volume lost is pi w d / 4 x the edge", abs(drop(b) - area * L) < 1, (round(drop(b), 2), round(area * L, 2)))] + [
                (f"a vertex at {p}", has_vertex(p), "") for p in pts]
        return check
    ctx.step("profile_cut: 12 x 6 rides the top face", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], width=12, depth=6)], asym(True))
    ctx.step("profile_cut: flip rides the front face, 12 down and 6 across", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], width=12, depth=6, flip=True)], asym(False))

    # (e) an inside corner
    def added(st, a, b):
        gain = b["boards"]["prf"]["vol"] - (BASE + 24 * L * 40)
        want = (64 - cove(8)) * L
        return [ok(st, 5), ("a cove moulding fills (r^2 - pi r^2/4) x the corner", abs(gain - want) < 1, (round(gain, 2), round(want, 2))),
                ("one AdditivePipe", [o.TypeId for o in _pipes(ctx.S.model, "prf")] == ["PartDesign::AdditivePipe"], ""),
                ("the moulding curve faces the room: 6 mm out and up is empty", not solid("prf", (X + 300, Y + 376 - 6, H + 6)), ""),
                ("the corner itself is filled", solid("prf", (X + 300, Y + 376 - 0.5, H + 0.5)), "")]
    ctx.step("profile_add: a cove moulding in an inside corner", FIX + PLANK + WALL + [
        op("prf_a", "profile_add", TOP, [INSIDE], size=8)], added)

    def bearing(st, a, b):
        full = BASE + 24 * L * 40
        shape = ctx.S.model.body("prf").Shape
        wall_area = sum(f.Area for f in shape.Faces if abs(f.normalAt(0, 0).y + 1) < 1e-6 and abs(f.CenterOfMass.y - (Y + 376)) < 1e-6)
        return [ok(st, 5), ("the bearing cut takes pi r^2 / 4 x the edge from the floor", abs(full - b["boards"]["prf"]["vol"] - cove(8) * L) < 1,
                            (round(full - b["boards"]["prf"]["vol"], 2), round(cove(8) * L, 2))),
                ("the wall is untouched: its face is 40 + 8 (the groove's side) tall", abs(wall_area - L * 48) < 0.5, round(wall_area, 2)),
                ("the groove is in the floor beside the wall", not solid("prf", (X + 300, Y + 375, H - 1)) and solid("prf", (X + 300, Y + 370, H - 7)), ""),
                ("the wall stands", solid("prf", (X + 300, Y + 380, H + 20)), ""),
                ("one valid solid", shape.isValid() and len(shape.Solids) == 1, "")]
    ctx.step("profile_cut: a bottom-bearing cut in an inside corner rides the wall", FIX + PLANK + WALL + [
        op("prf_c", "profile_cut", TOP, [INSIDE], size=8)], bearing)

    # the five presets on one edge: the region each takes out of the section (measured, probes/H357-profiles)
    for name, sect in (("cove", cove(8)), ("ogee", 32.0), ("roman ogee", 43.52), ("bead", 31.83), ("roundover", 64 - cove(8))):
        ctx.step(f"profile_cut: the {name} preset on one edge", FIX + PLANK + [
            op("prf_c", "profile_cut", TOP, [FRONT_EDGE], name=name, size=8)],
            lambda st, a, b, sect=sect: [ok(st, 3), ("its section", abs(drop(b) - sect * L) < 1, (round(drop(b), 2), round(sect * L, 2)))])

    # a profile embedded in the op (its own segments) works without the preset
    own = {"name": "mine", "segments": [{"arc": {"c": [0, 0], "r": 1, "a0": 0, "a1": 90}}]}
    ctx.step("profile_cut: a profile's own segments, no preset", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], size=8) | {"profile": own}],
        lambda st, a, b: [ok(st, 3), ("same as the cove", abs(drop(b) - cove(8) * L) < 0.5, round(drop(b), 2))])

    # a cubic B-spline segment by its poles: the section's area from the sampled curve (shoelace, corner to curve)
    poles = [[1, 0], [0.7, 0.05], [0.45, 0.2], [0.2, 0.55], [0.05, 0.8], [0, 1]]
    curve_prof = {"name": "curve", "segments": [{"spline": {"poles": poles}}]}

    def spline(st, a, b):
        import FreeCAD as App
        import Part
        c = Part.BSplineCurve()
        c.buildFromPolesMultsKnots([App.Vector(x * 8, y * 8, 0) for x, y in poles], [4, 1, 1, 4], [0, 1 / 3, 2 / 3, 1], False, 3)
        pts = [(0.0, 0.0)] + [(c.value(t / 2000.0).x, c.value(t / 2000.0).y) for t in range(2001)]
        area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2
        return [ok(st, 3), ("the section is the area between the corner and the curve", abs(drop(b) - area * L) < 0.001 * area * L,
                            (round(drop(b), 2), round(area * L, 2)))]
    ctx.step("profile_cut: a cubic B-spline segment by its poles", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], size=8) | {"profile": curve_prof}], spline)
    ctx.step("profile_cut: a B-spline profile around the whole outline is one valid solid", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, size=8) | {"profile": curve_prof}], lambda st, a, b: [
        ok(st, 3), ("valid, one solid", ctx.S.model.body("prf").Shape.isValid() and len(ctx.S.model.body("prf").Shape.Solids) == 1, ""),
        ("a little under the section x perimeter (the corners are mitred)", 18.0 * P < drop(b) < 18.8 * P, round(drop(b), 2))])

    # editability: the same op with a new size is a new build, equal to a fresh one
    ctx.step("profile_cut: a changed size is a new, exact cut", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], size=10)],
        lambda st, a, b: [ok(st, 3), ("volume lost for 10 mm", abs(drop(b) - cove(10) * L) < 0.5, round(drop(b), 2))])

    # refusals say why and leave nothing behind
    def refused(*words):
        def check(st, a, b):
            e = st[-1]
            return [("refused", e["status"] == "failed", e), ("saying why", all(w in e.get("message", "") for w in words), e.get("message")),
                    ("nothing left behind", not _pipes(ctx.S.model, "prf"), "")]
        return check
    ctx.step("profile_add: an outside edge is refused", FIX + PLANK + [
        op("prf_a", "profile_add", TOP, [FRONT_EDGE], size=8)], refused("inside corner", "outside"))
    ctx.step("profile_cut: 30 mm on an 18 mm board is refused, saying why", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], size=30)], refused("30 mm deep", "18 mm thick"))
    ctx.step("profile_cut: no such preset is refused", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [FRONT_EDGE], name="gothic", size=8)], refused("no profile called"))
    ctx.step("profile_cut: an edge that isn't on the face is refused", FIX + PLANK + [
        op("prf_c", "profile_cut", TOP, [{"body": "prf", "a": [X, Y, 0], "b": [X + L, Y, 0]}], size=8)], refused("isn't on the face"))
    tight = [{"id": "prf_tr", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [X + 1000, Y - 500, 0]}, "radius": 6.0},
             {"id": "prf_tp", "type": "new_board", "target": {"rect": "prf_tr"}, "distance": H, "body": "prf_tight"}]
    ctx.step("profile_cut: a curve tighter than the profile is wide is refused", FIX + tight + [
        op("prf_c", "profile_cut", face("prf_tight", [0, 0, 1], [X + 1000 + 2, Y - 500, H]), size=8)],
        lambda st, a, b: [("refused", st[-1]["status"] == "failed" and "tighter" in st[-1].get("message", ""), st[-1])])
