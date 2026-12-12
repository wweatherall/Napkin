"""A61. A separate Body rides its support face through edits, undo and reopen."""
from scenario.context import face, ok, on_rect, snap
from session import Session

requires = ()


def run(ctx):
    base = ctx.FIX + [
        dict(id="stock_rect", type="rect", plane=dict(origin=[20000, 0, 0], normal=[0, 0, 1]), size=[100, 60]),
        dict(id="stock_pad", type="new_board", target=dict(rect="stock_rect"), distance=20, body="stock"),
        on_rect("footprint", "stock", [0, 0, 1], [20030, 20, 20], [20, 10]),
        dict(id="pull", type="new_board", target=dict(rect="footprint"), distance=8, body="piece", support="stock")]
    shift = dict(id="shift", type="move", targets=["stock"], vector=[10, 20, 3])
    slide = dict(id="slide", type="move", targets=["piece"], vector=[3, 5, 0])
    both = dict(id="both", type="move", targets=["stock", "piece"], vector=[10, 0, 0])
    turn = dict(id="turn", type="rotate", targets=["stock"], centre=[20000, 0, 0], axis=[0, 0, 1], angle=90)
    grow = dict(id="grow", type="resize_stock", target=dict(face=face("stock", [0, 0, 1], [20010, 10, 20])), distance=10)

    def check_position(expected, group=None):
        def check(st, before, after):
            model = ctx.S.model
            piece = model.body("piece")
            box = after["boards"]["piece"]["box"]
            memberships = {aid for aid, members in after["groups"].items()
                           if "piece" in members or "stock" in members}
            return [ok(st, 1), ("native attached Pad", model.face_support(piece) == model.body("stock")
                                and piece.Tip.TypeId == "PartDesign::Pad", piece.Tip.TypeId),
                    ("group membership", memberships == ({group} if group else set())
                     and (not group or {"piece", "stock"} <= set(after["groups"][group])), memberships),
                    ("piece world bounds", box == expected, (box, expected))]
        return check

    for name, tail, bounds in [
            ("pulled", [], (20030, 20, 20, 20050, 30, 28)),
            ("source rotates", [turn], (19970, 30, 20, 19980, 50, 28)),
            ("slide on rotated source", [turn, slide], (19973, 35, 20, 19983, 55, 28)),
            ("source tips upright", [dict(turn, axis=[0, 1, 0])], (20020, 20, -50, 20028, 30, -30)),
            ("source face rises", [grow], (20030, 20, 30, 20050, 30, 38)),
            ("move piece then its source", [slide, shift], (20043, 45, 23, 20063, 55, 31)),
            ("move both once", [both], (20040, 20, 20, 20060, 30, 28))]:
        ctx.step("attached pull: " + name, base + tail, check_position(bounds), affects=("piece",))

    cut = [on_rect("hole", "stock", [0, 0, 1], [20005, 5, 20], [10, 10]),
           dict(id="cut", type="push_pull", target=dict(rect="hole"), distance=-20, through=True)]
    ctx.step("attached pull after a through-cut", base + cut + [shift],
             check_position((20040, 40, 23, 20060, 50, 31)), affects=("piece",))

    group = dict(id="group", type="make_assembly", targets=["bottom", "stock"], new_id="assembly")
    grouped = base[:-2] + [group, base[-2], dict(base[-1], assembly="assembly")]
    ctx.step("attached pull inside an entered group", grouped + [shift],
             check_position((20040, 40, 23, 20060, 50, 31), "assembly"), affects=("piece",))

    ctx.S.sync(base + [slide])
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    with ctx.affects("piece"):
        ctx.S.sync(base + [slide, shift])
    for name, passed, detail in check_position((20043, 45, 23, 20063, 55, 31))(ctx.S.status(), None, snap(ctx.S)):
        ctx.check("attached pull after reopen: " + name, passed, detail)
    ctx.S.sync(ctx.FIX)
