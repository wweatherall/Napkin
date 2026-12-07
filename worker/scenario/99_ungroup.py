"""T238, A48 (H293): Ungroup takes boards out of an assembly without moving them.

`ungroup` with targets: those boards leave their assembly; a board in a row takes its row (the holder stops
following the assembly). An assembly left with one member or none goes, and that member leaves too. A pulled piece
that leaves starts at its drawing's corner nearest the model's origin, where it stays in the world. A mirror group
is refused. Each step goes back to the fixture by undo, and one checks the undo itself."""
from common import V
from scenario.context import ok, only

requires = ()

# A face pull's component (A49) away from the origin on the negative side, so the piece's corner nearest the
# component's origin (-2900, -900, 18) is not its corner nearest the model's origin (-2800, -850, 18).
BASE = [{"id": "ug_br", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [-3000, -1000, 0]}, "size": [300, 200]},
        {"id": "ug_bp", "type": "new_board", "target": {"rect": "ug_br"}, "distance": 18, "body": "ug_base"}]
DRAWN = [{"id": "ug_r", "type": "rect", "size": [100, 50],
          "plane": {"on": {"body": "ug_base", "normal": [0, 0, 1], "point": [-2900, -900, 18]}}}]
PULL = [{"id": "ug_p", "type": "new_board", "target": {"rect": "ug_r"}, "distance": 25, "body": "ug_piece",
         "group": "ug_asm"}]
COMPONENT = BASE + DRAWN + PULL


def _board(rid, bid, origin, size=(200, 100)):
    return [{"id": f"{rid}_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": list(origin)}, "size": list(size)},
            {"id": f"{rid}_p", "type": "new_board", "target": {"rect": f"{rid}_r"}, "distance": 18, "body": bid}]


THREE = (_board("ug1", "ug_one", (5000, 0, 0)) + _board("ug2", "ug_two", (5000, 300, 0))
         + _board("ug3", "ug_three", (5000, 600, 0))
         + [{"id": "ug_g3", "type": "make_assembly", "targets": ["ug_one", "ug_two", "ug_three"], "new_id": "ug_trio"}])


def _close(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _follows(model, bid):
    obj = model.body(bid)
    return any(path.lstrip(".").startswith(("Placement.Base.", "Base.")) for path, _ in obj.ExpressionEngine)


def _ungroup(oid, *targets):
    return {"id": oid, "type": "ungroup", "targets": list(targets)}


def run(ctx):
    FIX = ctx.FIX
    m = lambda: ctx.S.model

    # 1. The component of a face pull, ungrouped whole: two loose boards where they were.
    whole = COMPONENT + [_ungroup("ug_u", "ug_base", "ug_piece")]

    def whole_then_undo(st, a, b):
        model = m()
        piece = model.body("ug_piece")
        tip = model.definition(piece).Tip
        drawing = tip.Profile[0] if getattr(tip, "Profile", None) else tip.Base
        checks = [
            ok(st, len(whole)), only(a, b, {"ug_base", "ug_piece"}),
            ("the assembly is gone", "ug_asm" not in b["groups"] and "ug_asm" not in model.assemblies(), b["groups"]),
            ("its position object went with it", sum(getattr(o, "SSRole", "") == "assembly-placement"
                                                     for o in model.doc.Objects)
             == sum(model.assembly_pose(g) is not None for g in model.assemblies().values()), ""),
            ("the board stays where it was", b["boards"]["ug_base"]["box"] == (-3000, -1000, 0, -2700, -800, 18)
             and _close(model.body("ug_base").Placement.Base, (-3000, -1000, 0)), b["boards"]["ug_base"]),
            ("the piece stays where it was", b["boards"]["ug_piece"]["box"] == (-2900, -900, 18, -2800, -850, 43),
             b["boards"]["ug_piece"]),
            ("the volumes are the same", b["boards"]["ug_base"]["vol"] == 300 * 200 * 18
             and b["boards"]["ug_piece"]["vol"] == 100 * 50 * 25, (b["boards"]["ug_base"], b["boards"]["ug_piece"])),
            # A48: separated, the piece starts at its corner nearest the model's origin; the normal stays +z
            ("the piece starts at its corner nearest the origin", _close(piece.Placement.Base, (-2800, -850, 18)),
             tuple(piece.Placement.Base)),
            ("its normal still points up", _close(piece.Placement.Rotation.multVec(V(0, 0, 1)), (0, 0, 1)),
             tuple(piece.Placement.Rotation.multVec(V(0, 0, 1)))),
            ("its drawing sits at zero, redrawn from that corner", drawing.Placement.isIdentity()
             and any(v.Point.Length < 1e-6 for v in drawing.Shape.Vertexes), tuple(drawing.Placement.Base)),
            ("neither follows anything", not _follows(model, "ug_base") and not _follows(model, "ug_piece"), ""),
            ("the piece is no longer pulled from the board", getattr(piece, "SSPulledFrom", "") == "", "")]
        ctx.S.sync(FIX + COMPONENT)
        model = m()
        back = ctx.S.model.body("ug_piece")
        return checks + [
            ("undo brings the component back", sorted(o.BodyId for o in model.assemblies()["ug_asm"].Group)
             == ["ug_base", "ug_piece"] if "ug_asm" in model.assemblies() else False, list(model.assemblies())),
            ("undo puts the piece's start back", _close(back.Placement.Base, (-2900, -900, 18)), tuple(back.Placement.Base)),
            ("the piece follows the component again", _follows(model, "ug_piece"), back.ExpressionEngine)]
    ctx.step("ungroup: a face pull's component, whole", FIX + whole, whole_then_undo)

    # The piece alone: the board is left by itself, so it leaves too and the component goes.
    alone = COMPONENT + [_ungroup("ug_u", "ug_piece")]
    ctx.step("ungroup: one of two members takes the component apart", FIX + alone, lambda st, a, b: [
        ok(st, len(alone)), only(a, b, {"ug_base", "ug_piece"}),
        ("no assembly is left", "ug_asm" not in b["groups"], b["groups"]),
        ("both stay where they were", b["boards"]["ug_piece"]["box"] == (-2900, -900, 18, -2800, -850, 43)
         and b["boards"]["ug_base"]["box"] == (-3000, -1000, 0, -2700, -800, 18), b["boards"])])

    # 2. One of three members inside an entered assembly; the anchor leaves, so another takes the frame.
    one = THREE + [_ungroup("ug_u", "ug_one")]

    def one_of_three(st, a, b):
        model = m()
        trio = model.assemblies().get("ug_trio")
        pose = model.assembly_pose(trio) if trio is not None else None
        checks = [
            ok(st, len(one)), only(a, b, {"ug_one", "ug_two", "ug_three"}),
            ("two stay in the assembly", b["groups"].get("ug_trio") == ["ug_three", "ug_two"], b["groups"]),
            ("nothing moved", all(b["boards"][k]["box"][:2] == (5000, y) for k, y in
                                  (("ug_one", 0), ("ug_two", 300), ("ug_three", 600))), b["boards"]),
            ("the one that left follows nothing", not _follows(model, "ug_one"), model.body("ug_one").ExpressionEngine),
            ("a member that stays holds the frame", pose is not None and trio.SSAnchor in ("ug_two", "ug_three")
             and _close(pose.Placement.Base, model.body(trio.SSAnchor).Placement.Base), trio and trio.SSAnchor)]
        # The assembly still moves its two together, and not the one that left.
        ctx.S.sync(FIX + one + [{"id": "ug_mv", "type": "move", "targets": ["ug_two", "ug_three"], "selection": True,
                                 "vector": [0, 0, 100]}])
        boards = {k: m().world_shape(m().body(k)).BoundBox.ZMin for k in ("ug_one", "ug_two", "ug_three")}
        checks.append(("the assembly moves its two, not the one that left",
                       _close([boards["ug_one"], boards["ug_two"], boards["ug_three"]], [0, 100, 100]), boards))
        ctx.S.sync(FIX + THREE)
        checks.append(("undo puts it back in", sorted(o.BodyId for o in m().assemblies()["ug_trio"].Group)
                       == ["ug_one", "ug_three", "ug_two"], ""))
        return checks
    ctx.step("ungroup: one of three inside an entered assembly", FIX + one, one_of_three,
             affects={"ug_two", "ug_three"})

    # 3. A mirror group stays together.
    mirror = (_board("ugm", "ug_left", (7000, 0, 0))
              + [{"id": "ug_m", "type": "mirror", "targets": ["ug_left"], "new_ids": ["ug_right"], "group": "ug_pair",
                  "plane": {"point": [7500, 0, 0], "normal": [1, 0, 0]}}, _ungroup("ug_u", "ug_left", "ug_right")])
    ctx.step("ungroup: a mirror group is refused", FIX + mirror, lambda st, a, b: [
        ok(st[:-1], len(mirror) - 1),
        ("refused, saying why", st[-1]["status"] != "ok"
         and "a mirror group stays together: delete the mirror instead" in (st[-1].get("message") or ""), st[-1]),
        ("the pair stays a group", b["groups"].get("ug_pair") == ["ug_left", "ug_right"], b["groups"])])

    # A board outside any assembly is refused too.
    loose = _board("ugl", "ug_loose", (9000, 0, 0)) + [_ungroup("ug_u", "ug_loose")]
    ctx.step("ungroup: a loose board is refused", FIX + loose, lambda st, a, b: [
        ("refused, saying why", st[-1]["status"] != "ok" and "isn't in an assembly" in (st[-1].get("message") or ""),
         st[-1])])

    # 4. A row inside an assembly leaves with its row intact.
    row = (_board("ugr", "ug_rail", (11000, 0, 0)) + _board("ugs", "ug_stile", (11000, 500, 0))
           + [{"id": "ug_g2", "type": "make_assembly", "targets": ["ug_stile", "ug_rail"], "new_id": "ug_frame"},
              {"id": "ug_row", "type": "move", "targets": ["ug_rail"], "copy": True, "vector": [0, 100, 0], "count": 2,
               "new_ids": ["ug_rail2", "ug_rail3"], "detach": False}])

    def row_leaves(st, a, b):
        model = m()
        rail = model.body("ug_rail")
        holder = model.arrays_of(rail)[0] if model.arrays_of(rail) else None
        checks = [ok(st, len(row) + 1)]
        checks += [
            ("the assembly is gone (one member was left)", "ug_frame" not in b["groups"], b["groups"]),
            ("nothing moved", [b["boards"][k]["box"][:3] for k in ("ug_rail", "ug_rail2", "ug_rail3", "ug_stile")]
             == [(11000, 0, 0), (11000, 100, 0), (11000, 200, 0), (11000, 500, 0)], b["boards"]),
            ("still a row", holder is not None and model.row_total_count(holder) == 3
             and all(getattr(model.body(k), "SSArray", "") == holder.Name for k in ("ug_rail2", "ug_rail3")),
             holder and model.row_total_count(holder))]
        # The row still works: moving the rail moves its copies.
        with ctx.affects("ug_rail2", "ug_rail3"):
            ctx.S.sync(FIX + row + [_ungroup("ug_u", "ug_rail"),
                                    {"id": "ug_mv", "type": "move", "targets": ["ug_rail"], "vector": [0, 0, 50]}])
        z = [m().world_shape(m().body(k)).BoundBox.ZMin for k in ("ug_rail", "ug_rail2", "ug_rail3", "ug_stile")]
        checks.append(("moving the rail moves its row, and not the stile", _close(z, [50, 50, 50, 0]), z))
        return checks

    ctx.step("ungroup: before, the row's copies sit in the assembly", FIX + row, lambda st, a, b: [
        ok(st, len(row)),
        ("all four in the assembly", b["groups"].get("ug_frame") == ["ug_rail", "ug_rail2", "ug_rail3", "ug_stile"],
         b["groups"])])
    ctx.step("ungroup: a row inside an assembly leaves whole", FIX + row + [_ungroup("ug_u", "ug_rail")], row_leaves)
