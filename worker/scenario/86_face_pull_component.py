"""A49, A48 (H286): pulling a shape off a board's face makes, by default, a component of two simple solids.

`new_board` with `group` puts the board the shape was drawn on and the new piece into a new assembly in one op;
each stays a simple solid (its drawing at zero, one extrusion, no boolean), and together they hold the volume the
joined pull (today's `push_pull`) gives. Inside an assembly (`assembly`) the piece joins it. The piece starts at
its drawing's corner nearest the component's origin (A48). The two options still give today's results: the
joined pull one fused board, B a separate board at the drawing's start corner (H273). Undo returns to one board."""
from common import V
from scenario.context import ok, only

requires = ()

BASE = [{"id": "fp_br", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [3000, 1000, 0]}, "size": [300, 200]},
        {"id": "fp_bp", "type": "new_board", "target": {"rect": "fp_br"}, "distance": 18, "body": "fp_base"}]
OTHER = [{"id": "fp_or", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [3000, 1500, 0]}, "size": [300, 200]},
         {"id": "fp_op", "type": "new_board", "target": {"rect": "fp_or"}, "distance": 18, "body": "fp_other"}]
# drawn from its far corner (3200, 1150) toward -x and -y, so its start is not the corner nearest the board's origin
DRAWN = [{"id": "fp_r", "type": "rect", "x": [-1, 0, 0], "size": [100, 50],
          "plane": {"on": {"body": "fp_base", "normal": [0, 0, 1], "point": [3200, 1150, 18]}}}]
BASE_VOL, PIECE_VOL = 300 * 200 * 18, 100 * 50 * 25


def _pull(**extra):
    return dict({"id": "fp_p", "type": "new_board", "target": {"rect": "fp_r"}, "distance": 25, "body": "fp_piece"},
                **extra)


def _close(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _simple(model, bid):
    """A simple solid: one solid, its current step a plain extrusion of a drawing that sits at zero."""
    board = model.body(bid)
    ext = model.definition(board).Tip
    drawing = ext.Profile[0] if getattr(ext, "Profile", None) else ext.Base
    at_zero = drawing.Placement.isIdentity() and any(v.Point.Length < 1e-6 for v in drawing.Shape.Vertexes)
    return (f"{bid} is a simple solid with its drawing at zero",
            ext.TypeId in ("PartDesign::Pad", "Part::Extrusion") and at_zero and len(model.world_shape(board).Solids) == 1,
            (ext.TypeId, drawing.Placement, [tuple(v.Point) for v in drawing.Shape.Vertexes]))


def _start(model, bid, base, xaxis):
    pl = model.body(bid).Placement
    return [(f"{bid} starts at {base}", _close(pl.Base, base), tuple(pl.Base)),
            (f"{bid}'s x runs along {xaxis}", _close(pl.Rotation.multVec(V(1, 0, 0)), xaxis),
             tuple(pl.Rotation.multVec(V(1, 0, 0))))]


def run(ctx):
    FIX = ctx.FIX
    m = lambda: ctx.S.model

    default = BASE + DRAWN + [_pull(group="fp_asm")]
    ctx.step("face pull: by default a component of the board and the piece", FIX + default, lambda st, a, b: [
        ok(st, len(default)), only(a, b, {"fp_base", "fp_piece"}),
        ("one new component holds the two", b["groups"].get("fp_asm") == ["fp_base", "fp_piece"], b["groups"]),
        ("the component is named like Cmd+G's", m().assemblies()["fp_asm"].Label == "fp_asm", m().assemblies()["fp_asm"].Label),
        _simple(m(), "fp_base"), _simple(m(), "fp_piece"),
        ("the board keeps its own volume and box", b["boards"]["fp_base"]["vol"] == BASE_VOL
         and b["boards"]["fp_base"]["box"] == (3000, 1000, 0, 3300, 1200, 18), b["boards"]["fp_base"]),
        ("the piece is the pulled shape", b["boards"]["fp_piece"]["vol"] == PIECE_VOL
         and b["boards"]["fp_piece"]["box"] == (3100, 1100, 18, 3200, 1150, 43), b["boards"]["fp_piece"]),
        # A48: the drawing's corner nearest the component's origin (the board's start, 3000, 1000, 0)
        *_start(m(), "fp_piece", (3100, 1100, 18), (1, 0, 0)),
        ("held in the component's frame", _close(m().body("fp_piece").SSAssemblyOffset, (100, 100, 18)),
         tuple(m().body("fp_piece").SSAssemblyOffset)),
        ("the board stays where it was", _close(m().body("fp_base").Placement.Base, (3000, 1000, 0)),
         tuple(m().body("fp_base").Placement.Base))], affects={"fp_base"})

    joined = BASE + DRAWN + [{"id": "fp_j", "type": "push_pull", "target": {"rect": "fp_r"}, "distance": 25}]
    ctx.step("face pull: joined (the option) is today's one fused board, the same volume", FIX + joined,
             lambda st, a, b: [
        ok(st, len(joined)), only(a, b, {"fp_base"}),
        ("one board, no component", "fp_piece" not in b["boards"] and not any("fp_base" in g for g in b["groups"].values()),
         b["groups"]),
        ("its volume is the component's two together", b["boards"]["fp_base"]["vol"] == BASE_VOL + PIECE_VOL,
         b["boards"]["fp_base"]["vol"])])

    separate = BASE + DRAWN + [_pull()]
    ctx.step("face pull: B (the option) is today's separate board", FIX + separate, lambda st, a, b: [
        ok(st, len(separate)), only(a, b, {"fp_base", "fp_piece"}),
        ("no component", not any("fp_piece" in g for g in b["groups"].values()), b["groups"]),
        ("the piece is the pulled shape", b["boards"]["fp_piece"]["vol"] == PIECE_VOL, b["boards"]["fp_piece"]),
        *_start(m(), "fp_piece", (3200, 1150, 18), (-1, 0, 0))])

    # Inside an assembly the piece joins it, starting from the corner nearest the assembly's own origin: here the
    # other board (3000, 1500, 0), the assembly's anchor.
    inside = BASE + OTHER + [{"id": "fp_g", "type": "make_assembly", "targets": ["fp_other", "fp_base"],
                              "new_id": "fp_grp"}] + DRAWN + [_pull(assembly="fp_grp")]
    ctx.step("face pull: inside an assembly the piece joins it", FIX + inside, lambda st, a, b: [
        ok(st, len(inside)), only(a, b, {"fp_base", "fp_other", "fp_piece"}),
        ("the assembly holds all three", b["groups"].get("fp_grp") == ["fp_base", "fp_other", "fp_piece"], b["groups"]),
        _simple(m(), "fp_piece"),
        *_start(m(), "fp_piece", (3100, 1150, 18), (0, -1, 0)),
        ("held in the assembly's frame", _close(m().body("fp_piece").SSAssemblyOffset, (100, -350, 18)),
         tuple(m().body("fp_piece").SSAssemblyOffset))])

    # Moving the component moves the piece with it; undo goes back to one board, no component.
    moved = default + [{"id": "fp_mv", "type": "move", "targets": ["fp_base", "fp_piece"], "selection": True,
                         "vector": [0, 0, 100]}]
    def move_then_undo(st, a, b):
        checks = [ok(st, len(moved)),
                  ("the piece moved with its board", b["boards"]["fp_piece"]["box"] == (3100, 1100, 118, 3200, 1150, 143)
                   and b["boards"]["fp_base"]["box"][2] == 100, (b["boards"]["fp_piece"], b["boards"]["fp_base"]))]
        ctx.S.sync(FIX + BASE + DRAWN)
        st2 = ctx.S.status()
        groups = {k: sorted(getattr(o, "BodyId", "") for o in g.Group) for k, g in m().assemblies().items()}
        return checks + [
            ("undo returns to one board", "fp_piece" not in m().bodies() and "fp_asm" not in groups
             and all(e["status"] == "ok" for e in st2), groups),
            _simple(m(), "fp_base")]
    ctx.step("face pull: the component moves whole; undo leaves one board", FIX + moved, move_then_undo,
             affects={"fp_base"})

    # A linked board: it and the piece make the component; its copies keep their shape (they don't gain the piece).
    linked = BASE + [{"id": "fp_cp", "type": "move", "targets": ["fp_base"], "vector": [0, 300, 0], "copy": True,
                      "new_ids": ["fp_copy"]}] + DRAWN + [_pull(group="fp_asm")]
    ctx.step("face pull: off a linked board, its copies keep their shape", FIX + linked, lambda st, a, b: [
        ok(st, len(linked)), only(a, b, {"fp_base", "fp_copy", "fp_piece"}),
        ("the board and the piece make the component", b["groups"].get("fp_asm") == ["fp_base", "fp_piece"], b["groups"]),
        ("the copy is unchanged", b["boards"]["fp_copy"]["vol"] == BASE_VOL, b["boards"]["fp_copy"])],
        affects={"fp_base"})

    # A board already in an assembly takes the piece into that one: a new group there is refused, leaving nothing.
    refused = BASE + OTHER + [{"id": "fp_g", "type": "make_assembly", "targets": ["fp_other", "fp_base"],
                               "new_id": "fp_grp"}] + DRAWN + [_pull(group="fp_asm")]
    ctx.step("face pull: a second component for a board in one is refused", FIX + refused, lambda st, a, b: [
        ok(st[:-1], len(refused) - 1),
        ("refused, saying why", st[-1]["status"] != "ok" and "already in an assembly" in (st[-1].get("message") or ""),
         st[-1]),
        ("nothing left behind", "fp_piece" not in b["boards"] and "fp_asm" not in b["groups"], b["groups"])])
