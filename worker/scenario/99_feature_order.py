"""Feature order and Bake in (T415): in a board's Body, screw holes go last, fillets, chamfers and edge profiles
second to last, everything else before them; a baked step is an ordinary one.

A 200 x 100 x 20 board with a blind hole in its top and a 4 mm fillet on its top front edge:
1. hole then fillet: the Fillet goes in under the Hole (Pad, Fillet, Hole).
2. a push of the top face goes in under both; the blind hole's sketch rides up with the face, so it keeps its depth.
3. a chamfer on the hole's rim is refused, saying to bake the hole in first.
4. Bake in the hole: it moves under the Fillet and is marked baked (FreeCAD's Description); Properties' steps carry
   `baked` for it and `bake` for the Fillet; the rim then takes a chamfer.
5. Bake in the Fillet: a later push goes on top of it (a step), under the hole.
6. Baking twice, or baking a step that isn't kept last, is refused.
7. A blind hole on the fillet's own face follows the fillet when the face below it is pushed out (H632's hold), and
   can't be baked in under the fillet (the fillet would fill it): bake the fillet first.
Each step goes back to the fixture by undo (the framework's check), the bake's mark included."""
import math

from naming import bake_of
from scenario.context import face, ok

requires = ()

X, Y, T = 8000.0, 8000.0, 20.0
BOARD = [{"id": "fo_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [200, 100]},
         {"id": "fo_p", "type": "new_board", "target": {"rect": "fo_r"}, "distance": T, "body": "fo"}]
HOLE = {"id": "fo_h", "type": "hole", "face": face("fo", [0, 0, 1], [X + 100, Y + 50, T]), "center": [X + 100, Y + 50, T],
        "diameter": 6, "depth_type": "blind", "depth": 10, "cut_type": "plain", "preset": ""}
FILLET = {"id": "fo_f", "type": "fillet", "radius": 4,
          "targets": [{"body": "fo", "a": [X, Y, T], "b": [X + 200, Y, T]}]}
RIM = [{"body": "fo", "a": [X + 103, Y + 50, T], "b": [X + 97, Y + 50, T]}]
HOLE_CUT = math.pi * 9 * 10
FILLET_CUT = (16 - 4 * math.pi) * 200


def _chain(m):
    """The board's shape steps, bottom up, as FreeCAD type names without the PartDesign:: prefix."""
    from naming import shape_chain
    return [f.TypeId.split("::")[1] for f in shape_chain(m.definition(m.body("fo")))]


def _feat(m, kind):
    return next(f for f in m.definition(m.body("fo")).Group if f.TypeId == "PartDesign::" + kind)


def _vol(b):
    return b["boards"]["fo"]["vol"]


def run(ctx):
    m = ctx.S.model
    FIX = ctx.FIX
    base = FIX + BOARD + [HOLE, FILLET]

    ctx.step("feature order: a fillet after a hole goes in under it", base, lambda st, a, b: [
        ok(st, 4),
        ("Pad, Fillet, Hole", _chain(m) == ["Pad", "Fillet", "Hole"], _chain(m)),
        ("rounded and drilled", abs(T * 20000 - HOLE_CUT - FILLET_CUT - _vol(b)) < 0.5, _vol(b))])

    push_top = {"id": "fo_pt", "type": "push_pull", "target": {"face": face("fo", [0, 0, 1], [X + 150, Y + 80, T])},
                "distance": 10}
    ctx.step("feature order: a push goes in under the fillet and the hole, which ride with the face", base + [push_top],
             lambda st, a, b: [
                 ok(st, 5),
                 ("the Fillet then the Hole stay last", _chain(m)[-2:] == ["Fillet", "Hole"], _chain(m)),
                 ("the hole's sketch is on the new top", abs(_feat(m, "Hole").Profile[0].Placement.Base.z - 30) < 1e-6,
                  _feat(m, "Hole").Profile[0].Placement.Base),
                 ("30 thick, rounded, the hole 10 deep", abs(30 * 20000 - HOLE_CUT - FILLET_CUT - _vol(b)) < 0.5, _vol(b))])

    rim = {"id": "fo_c", "type": "chamfer", "size": 1, "targets": RIM}
    ctx.step("feature order: a chamfer on a hole's rim asks for Bake in", base + [rim], lambda st, a, b: [
        ("refused", st[-1]["status"] == "failed", st[-1]),
        ("saying to bake the hole in", "Bake in" in st[-1].get("message", ""), st[-1].get("message")),
        ("nothing changed", _chain(m) == ["Pad", "Fillet", "Hole"], _chain(m))])

    bake_hole = {"id": "fo_bh", "type": "bake", "body": "fo", "of": "fo_h"}
    ctx.step("feature order: Bake in moves the hole under the fillet", base + [bake_hole], lambda st, a, b: [
        ok(st, 5),
        ("Pad, Hole, Fillet", _chain(m) == ["Pad", "Hole", "Fillet"], _chain(m)),
        ("the hole reads baked, the fillet bakeable", bake_of(_feat(m, "Hole")) == {"baked": True}
         and bake_of(_feat(m, "Fillet")) == {"bake": "fo_f"}, (bake_of(_feat(m, "Hole")), bake_of(_feat(m, "Fillet")))),
        ("the same solid", abs(T * 20000 - HOLE_CUT - FILLET_CUT - _vol(b)) < 0.5, _vol(b))])
    ctx.step("feature order: a baked hole's rim takes a chamfer", base + [bake_hole, rim], lambda st, a, b: [
        ok(st, 6),
        ("the chamfer goes on top", _chain(m) == ["Pad", "Hole", "Fillet", "Chamfer"], _chain(m)),
        ("it cuts the rim", _vol(b) < T * 20000 - HOLE_CUT - FILLET_CUT - 5, _vol(b))])

    bake_fillet = {"id": "fo_bf", "type": "bake", "body": "fo", "of": "fo_f"}
    ctx.step("feature order: a push goes on top of a baked fillet, under the hole", base + [bake_fillet, push_top],
             lambda st, a, b: [
                 ok(st, 6),
                 ("the push is after the Fillet, the Hole last", _chain(m)[1] == "Fillet" and _chain(m)[-1] == "Hole"
                  and len(_chain(m)) == 4, _chain(m)),
                 ("the fillet stays where it was baked", _vol(b) < 30 * 20000 - HOLE_CUT - FILLET_CUT - 100, _vol(b))])

    ctx.step("feature order: baking twice is refused", base + [bake_hole, dict(bake_hole, id="fo_bh2")],
             lambda st, a, b: [("refused, saying so", st[-1]["status"] == "failed"
                                and "already baked in" in st[-1].get("message", ""), st[-1])])
    ctx.step("feature order: a pull can't be baked", base + [{"id": "fo_bp", "type": "bake", "body": "fo", "of": "fo_p"}],
             lambda st, a, b: [("refused, saying what can", st[-1]["status"] == "failed"
                                and "can be baked in" in st[-1].get("message", ""), st[-1])])

    c45 = math.cos(math.radians(45))
    on_round = [X + 50, Y + 4 - 4 * c45, 16 + 4 * c45]
    round_hole = {"id": "fo_rh", "type": "hole", "face": face("fo", [0, -c45, c45], on_round), "center": on_round,
                  "diameter": 2, "depth_type": "blind", "depth": 2, "cut_type": "plain", "preset": ""}
    push_front = {"id": "fo_pf", "type": "push_pull", "target": {"face": face("fo", [0, -1, 0], [X + 100, Y, 8])},
                  "distance": 10}

    def follows(st, a, b):
        sk = m.body("fo").Placement.multVec(_feat(m, "Hole").Profile[0].Placement.Base)   # the sketch is body-local
        return [ok(st, 5),
                ("the hole's sketch moved out with the fillet", abs(sk.y - (on_round[1] - 10)) < 1e-3 and abs(sk.z - on_round[2]) < 1e-3, sk),
                ("still drilled", _vol(b) < 20 * 22000 - FILLET_CUT - 4, _vol(b))]
    ctx.step("feature order: a hole on the fillet's face follows it when the board grows",
             FIX + BOARD + [FILLET, round_hole, push_front], follows)

    ctx.step("feature order: a hole on the fillet's face can't be baked under it", FIX + BOARD + [FILLET, round_hole,
             {"id": "fo_brh", "type": "bake", "body": "fo", "of": "fo_rh"}], lambda st, a, b: [
                 ("refused, saying to bake the fillet first", st[-1]["status"] == "failed"
                  and "bake that step in first" in st[-1].get("message", ""), st[-1]),
                 ("nothing changed", _chain(m) == ["Pad", "Fillet", "Hole"] and not _feat(m, "Hole").Label2, _chain(m))])

    hole2 = dict(HOLE, id="fo_h2", face=face("fo", [0, 0, 1], [X + 50, Y + 50, T]), center=[X + 50, Y + 50, T])
    back = {"id": "fo_sb", "type": "set_board_tip", "body": "fo", "step": 3}
    ctx.step("feature order: Bake in while scrubbed back keeps the later steps on the reordered ones",
             base + [hole2, back, bake_hole, {"id": "fo_sf", "type": "set_board_tip", "body": "fo", "step": 99}],
             lambda st, a, b: [
                 ok(st, 8),
                 ("Pad, Hole (baked), Fillet, Hole", _chain(m) == ["Pad", "Hole", "Fillet", "Hole"], _chain(m)),
                 ("rounded and drilled twice", abs(T * 20000 - 2 * HOLE_CUT - FILLET_CUT - _vol(b)) < 0.5, _vol(b))])
