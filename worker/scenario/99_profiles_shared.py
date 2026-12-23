"""A profile is an edge tool like fillet and chamfer (T552): the same edges once more resize it in place, it stops between
boards, and two that meet at a frame's corner mitre. (One copy from outside: the 99_outside_edits_*.py scenarios.)"""
import math

from common import V
from export import fillets_of
from scenario.context import face, ok, only

requires = ()

X, Y = 3000.0, 6000.0
L, W, H = 600.0, 100.0, 40.0
PLANK = [{"id": "ps_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [L, W]},
         {"id": "ps_p", "type": "new_board", "target": {"rect": "ps_r"}, "distance": H, "body": "ps"}]
TOP = face("ps", [0, 0, 1], [X + 300, Y + 50, H])
EDGE = {"body": "ps", "a": [X, Y, H], "b": [X + L, Y, H]}
OWN = {"name": "my own", "segments": [{"line": [[1, 0], [1, 0.25]]},
                                      {"spline": {"poles": [[1, 0.25], [0.4, 0.2], [0.6, 0.8], [0, 1]]}}]}
FX, FY = 5100.0, 6000.0
FRAME = [{"id": "ps_sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [FX, FY, 0]}, "size": [80, 20]},
         {"id": "ps_sp", "type": "new_board", "target": {"rect": "ps_sr"}, "distance": 400, "body": "pstile"},
         {"id": "ps_rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [FX + 80, FY, 340]}, "size": [200, 20]},
         {"id": "ps_rp", "type": "new_board", "target": {"rect": "ps_rr"}, "distance": 60, "body": "prail"}]


def cut(oid, name="cove", **kw):
    profile = name if isinstance(name, dict) else {"name": name}
    return {"id": oid, "type": "profile_cut", "face": TOP, "targets": [EDGE], "profile": profile, **kw}


def area(name, width, depth):
    """The section a profile takes away, measured by FreeCAD from the same curve."""
    import Part
    from profiles import Drawn
    drawn = Drawn({"type": "profile_cut", "face": TOP, "profile": name if isinstance(name, dict) else {"name": name},
                   "width": width, "depth": depth})
    wide, deep = V(width, 0, 0), V(0, depth, 0)
    lines = [Part.LineSegment(V(), wide), *drawn.curve(wide, deep), Part.LineSegment(deep, V())]
    return Part.Face(Part.Wire(Part.__sortEdges__([g.toShape() for g in lines]))).Area


def run(ctx):
    FIX = ctx.FIX

    def steps(bid="ps"):
        return [o for o in ctx.S.model.definition(ctx.S.model.body(bid)).Group
                if o.TypeId in ("PartDesign::SubtractivePipe", "PartDesign::Pocket")]

    def check(section, length=L, kind="PartDesign::SubtractivePipe", n=2):
        def expect(st, a, b):
            lost = L * W * H - b["boards"]["ps"]["vol"]
            return [ok(st, n + 1), only(a, b, {"ps"}), ("one step", [o.TypeId for o in steps()] == [kind], [o.TypeId for o in steps()]),
                    ("its size", abs(lost - section * length) < 0.05, (lost, section * length))]
        return expect

    base = FIX + PLANK
    first = cut("ps_1", size=8)

    def one_edge(st, a, b):
        shown = fillets_of(ctx.S.model, ctx.S.model.body("ps"))
        return check(16 * math.pi)(st, a, b) + [
            ("the window is told its edge, size and face", len(shown) == 1 and shown[0]["kind"] == "profile"
             and (shown[0]["name"], shown[0]["width"], shown[0]["depth"]) == ("cove", 8, 8) and shown[0]["ride"] == [0, 0, 1], shown)]

    ctx.step("profile: one edge", base + [first], one_edge)
    ctx.step("profile: the same edge again resizes it", base + [first, cut("ps_2", size=12)], check(36 * math.pi, n=3))
    ctx.step("profile: again with another curve and two sizes", base + [first, cut("ps_2", "ogee", width=12, depth=6)],
             check(area("ogee", 12, 6), n=3))

    def other_face(st, a, b):
        near = ctx.S.model.world_shape(ctx.S.model.body("ps"))
        return check(area("roman ogee", 12, 6), n=3)(st, a, b) + [
            ("12 mm down the side, 6 mm in", near.isInside(V(X + 300, Y + 7, H - 1), 1e-6, True)
             and not near.isInside(V(X + 300, Y + 0.2, H - 9), 1e-6, True), near.Volume)]

    ctx.step("profile: again riding the other face", base + [cut("ps_1", "roman ogee", width=12, depth=6),
             cut("ps_2", "roman ogee", width=12, depth=6, flip=True)], other_face)
    ctx.step("profile: resized under a fillet on another edge", base + [first,
             {"id": "ps_f", "type": "fillet", "radius": 5, "targets": [{"body": "ps", "a": [X, Y + W, H], "b": [X + L, Y + W, H]}]},
             cut("ps_2", size=12)], lambda st, a, b: [ok(st, 5), only(a, b, {"ps"}),
             ("both sizes", abs(L * W * H - b["boards"]["ps"]["vol"] - L * (36 * math.pi + 25 * (1 - math.pi / 4))) < 0.1, b["boards"]["ps"]["vol"])])

    stops = dict(stop_start=[X + 100, Y, H], stop_end=[X + 350, Y, H])
    for name, width, depth in (("cove", 8, 8), ("ogee", 12, 6), ("roman ogee", 6, 12), ("bead", 9, 9), ("roundover", 5, 8), (OWN, 12, 8)):
        for flip in (False, True):
            title = name if isinstance(name, str) else name["name"]
            ctx.step(f"profile: {title} stopped at both ends{', other face' if flip else ''}",
                     base + [cut("ps_1", name, width=width, depth=depth, flip=flip, **stops)],
                     check(area(name, width, depth), 250, "PartDesign::Pocket"))
            half = area(name, width, depth)
            ctx.step(f"profile: the same whole{', other face' if flip else ''} ({title})",
                     base + [cut("ps_1", name, width=width, depth=depth, flip=flip)], check(half))

    frame = FIX + FRAME
    front = face("pstile", [0, -1, 0], [FX + 40, FY, 200])
    stile = {"id": "ps_c1", "type": "profile_cut", "profile": {"name": "cove"}, "size": 10, "face": front,
             "targets": [{"body": "pstile", "a": [FX + 80, FY, 0], "b": [FX + 80, FY, 400]}],
             "stop_end_face": face("prail", [0, 0, -1], [FX + 180, FY + 10, 340])}
    rail = {"id": "ps_c2", "type": "profile_cut", "profile": {"name": "cove"}, "size": 10,
            "face": face("prail", [0, -1, 0], [FX + 180, FY, 370]),
            "targets": [{"body": "prail", "a": [FX + 80, FY, 340], "b": [FX + 280, FY, 340]}],
            "stop_start_face": face("pstile", [1, 0, 0], [FX + 80, FY + 10, 200])}

    def joint(section, corner, z=340, count=2):
        def expect(st, a, b):
            lost = 80 * 20 * 400 - b["boards"]["pstile"]["vol"]
            other = 200 * 20 * 60 - b["boards"]["prail"]["vol"]
            return [ok(st, len(FRAME) + count), only(a, b, {"pstile", "prail"}),
                    ("the stile carries the mitre", abs(lost - section * z - corner) < 0.1, (lost, section * z + corner)),
                    ("the rail ends flush", abs(other - section * 200) < 0.1, (other, section * 200))]
        return expect

    # y mm in, a 10 mm cove is sqrt(100 - y^2) wide on both boards: the corner is the integral of its square.
    ctx.step("profile: a frame's inside corner mitres", frame + [stile, rail], joint(25 * math.pi, 2000 / 3))
    ctx.step("profile: the mitre follows the rail", frame + [stile, rail, {"id": "ps_m", "type": "move", "targets": ["prail"],
             "vector": [0, 0, -40]}], joint(25 * math.pi, 2000 / 3, 300, 3))
    own = [dict(o, profile=OWN) for o in (stile, rail)]
    ctx.step("profile: a drawn one mitres too", frame + own, lambda st, a, b: [ok(st, len(FRAME) + 2),
             ("more than the straight cut", 80 * 20 * 400 - b["boards"]["pstile"]["vol"] > area(OWN, 10, 10) * 340 + 100, b["boards"]["pstile"]["vol"])])

    # A stopped cut picked again, by the stretch it covers: the same stops and ties, another size, curve or shape.
    stretch = {"body": "ps", "a": stops["stop_start"], "b": stops["stop_end"]}
    slim = {"id": "ps_1", "type": "chamfer", "size": 4, "targets": [EDGE], **stops}

    def shown(kind, **sizes):
        def expect(st, a, b):
            told = fillets_of(ctx.S.model, ctx.S.model.body("ps"))
            return [("the window is told what it is now", len(told) == 1 and told[0]["kind"] == kind and told[0]["stopped"]
                     and {k: told[0][k] for k in sizes} == sizes and sorted([told[0]["a"], told[0]["b"]]) == sorted([stretch["a"], stretch["b"]]), told)]
        return expect

    for title, one, two, section, told in (
            ("chamfer: larger", slim, {"type": "chamfer", "size": 8}, 32, shown("chamfer", size=8.0)),
            ("chamfer: uneven", slim, {"type": "chamfer", "kind": "distances", "size": 8, "size2": 5}, 20, shown("chamfer", size=8.0, size2=5.0)),
            ("chamfer to fillet", slim, {"type": "fillet", "radius": 8}, 64 * (1 - math.pi / 4), shown("fillet", radius=8.0)),
            ("fillet: larger", {"id": "ps_1", "type": "fillet", "radius": 4, "targets": [EDGE], **stops}, {"type": "fillet", "radius": 8}, 64 * (1 - math.pi / 4), shown("fillet", radius=8.0)),
            ("profile: other curve", cut("ps_1", size=8, **stops), {k: v for k, v in cut("", "ogee", width=12, depth=6).items() if k != "id"},
             area("ogee", 12, 6), shown("profile", name="ogee", width=12.0, depth=6.0))):
        ctx.step(f"stopped cut picked again, {title}", base + [one, {**two, "id": "ps_2", "targets": [stretch]}],
                 lambda st, a, b, section=section, told=told: check(section, 250, "PartDesign::Pocket", 3)(st, a, b) + told(st, a, b))
    ctx.step("a tied, mitred profile picked again keeps its tie and its mitre", frame + [stile, rail,
             {"id": "ps_c3", "type": "profile_cut", "profile": {"name": "cove"}, "size": 6, "face": rail["face"], "targets": rail["targets"]},
             {"id": "ps_c4", "type": "profile_cut", "profile": {"name": "cove"}, "size": 6, "face": front,
              "targets": [{"body": "pstile", "a": [FX + 80, FY, 0], "b": [FX + 80, FY, 340]}]},
             {"id": "ps_m", "type": "move", "targets": ["prail"], "vector": [0, 0, -40]}], joint(9 * math.pi, 144, 300, 5))
