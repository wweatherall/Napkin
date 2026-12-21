"""H751: edits on a native row preserve the shared stock and station placements."""
from contextlib import closing
from pathlib import Path

from board_kinds import linear_row_of
from feature_stack import board_shape_chain
from scenario.context import face, on_rect, ok
from session import Session

requires = ()

TOP = [0, 0, 1]
IDS = ["rail", "rail2", "rail3"]


def board(bid, origin, size, height):
    return [dict(id=bid + "r", type="rect", plane=dict(normal=TOP, origin=origin), size=size),
            dict(id=bid + "p", type="new_board", target=dict(rect=bid + "r"), distance=height, body=bid)]


STOCK = board("rail", [100, 100, 20], [40, 30], 12)
SUPPORT = board("support", [0, 0, 0], [400, 400], 20) + [
    on_rect("railr", "support", TOP, [100, 100, 20], [40, 30]),
    dict(id="railp", type="new_board", target=dict(rect="railr"), distance=12, body="rail", support="support")]
ROW = dict(id="row", type="move", targets=["rail"], vector=[80, 0, 0], copy=True, count=2, new_ids=IDS[1:])
POLAR = dict(id="row", type="rotate", targets=["rail"], centre=[0, 0, 0], axis=TOP, angle=90,
             copy=True, count=2, new_ids=IDS[1:])
FILLET = dict(id="round", type="fillet", radius=2,
              targets=[dict(body="rail", a=[100, 100, 32], b=[140, 100, 32])])
HOLE = dict(id="drill", type="hole", face=face("rail", TOP, [120, 115, 32]),
            center=[120, 115, 32], diameter=4)
PUSH = dict(id="grow", type="push_pull", target=dict(face=face("rail", TOP, [125, 120, 32])), distance=3)


def geometry(s):
    result = {}
    for bid, obj in s.model.bodies().items():
        shape = s.model.world_shape(obj)
        box = shape.BoundBox
        result[bid] = tuple(round(v, 5) for v in
                            (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax, shape.Volume))
    return result


def run(ctx):
    check = ctx.check

    def session(name):
        return closing(Session(str(Path(ctx.TESTDIR) / f"row-bugs-{name}.FCStd"), fresh=True))

    with session("supported") as s, ctx.model("H751 supported unique and off-axis move"):
        base = SUPPORT + [ROW]
        s.sync(base)
        before = geometry(s)
        unique = dict(id="unique", type="make_unique", targets=["rail2"])
        s.sync(base + [unique])
        check("supported unique accepted", *ok(s.status(), 1)[1:])
        check("supported unique at original station", geometry(s) == before, (before, geometry(s)))
        s.sync(base)
        s.sync(base + [dict(id="off", type="move", targets=["rail2"], vector=[0, 15, 0], detach=True)])
        expected = dict(before)
        x, y, z, X, Y, Z, v = before["rail2"]
        expected["rail2"] = (x, y + 15, z, X, Y + 15, Z, v)
        check("supported row off-axis move accepted", *ok(s.status(), 1)[1:])
        check("off-axis move keeps other stations and moves selected one", geometry(s) == expected, (expected, geometry(s)))

    # A rail attached to the mirrored stile and fitted to the opposite stile, as in the recorded frame.
    right = board("right", [787.4, 0, 0], [127, 50.8], 2032)
    mirror = dict(id="mirror", type="mirror", targets=["right"], new_ids=["left"],
                  plane=dict(normal=[1, 0, 0], point=[457.2, 0, 0]))
    rect = on_rect("railr", "left", [1, 0, 0], [127, 50.8, 2032], [50.8, 152.4])
    rect["corner"] = [-50.8, -152.4]
    pull = dict(id="railp", type="new_board", target=dict(rect="railr"), distance=660.4, body="rail",
                support="left", fit=dict(face=dict(normal=[-1, 0, 0], point=[787.4, 0, 2032]),
                                         fit_mode=0, target_body="right"))
    row = dict(ROW, vector=[0, 0, -1828.8], count=2, divide=True)
    with session("fitted") as s, ctx.model("H751 mirrored support and fitted row"):
        base = right + [mirror, rect, pull, row]
        s.sync(base)
        check("fitted frame accepted", *ok(s.status(), len(base))[1:])
        before = geometry(s)
        host = s.model.definition(s.model.body("rail"))
        placement = host.Placement
        check("rail has a live native fit", any(getattr(f, "SSTargetId", "") for f in host.Group))
        s.sync(base + [unique])
        check("fitted unique accepted", *ok(s.status(), 1)[1:])
        check("fitted unique at original station", geometry(s) == before, (before, geometry(s)))
        s.save()
        path = s.path
        s.close()
        with closing(Session(path)) as reopened:
            check("fitted unique reopens at original station", geometry(reopened) == before, geometry(reopened))
            reopened.sync(base)
            check("fitted unique undo after reopening", geometry(reopened) == before, geometry(reopened))
            reopened.sync(base + [unique])
            check("fitted unique redo after reopening", geometry(reopened) == before, geometry(reopened))
            reopened.sync(base)
            reopened.sync(base + [dict(id="off", type="move", targets=["rail2"], vector=[0, 15, 0], detach=True)])
            expected = dict(before)
            x, y, z, X, Y, Z, v = before["rail2"]
            expected["rail2"] = (x, y + 15, z, X, Y + 15, Z, v)
            check("fitted row off-axis move accepted", *ok(reopened.status(), 1)[1:])
            check("fitted row off-axis move keeps placements", geometry(reopened) == expected, (expected, geometry(reopened)))
            converted = reopened.model.definition(reopened.model.body("rail"))
            check("fitted row conversion keeps native Body frame", converted.Placement.isSame(placement, 1e-8),
                  (placement, converted.Placement))

    with session("fit-only") as s, ctx.model("H751 row with a fit and no attachment"):
        fit_only = {key: value for key, value in pull.items() if key != "support"}
        base = right + [mirror, rect, fit_only, row]
        s.sync(base)
        check("fit-only frame accepted", *ok(s.status(), len(base))[1:])
        before = geometry(s)
        host = s.model.definition(s.model.body("rail"))
        placement = host.Placement
        check("host has live fit and no face attachment", any(getattr(f, "SSTargetId", "") for f in host.Group)
              and not getattr(host, "AttachmentSupport", None))
        s.sync(base + [dict(id="off", type="move", targets=["rail2"], vector=[0, 15, 0], detach=True)])
        check("fit-only off-axis move accepted", *ok(s.status(), 1)[1:])
        converted = s.model.definition(s.model.body("rail"))
        check("fit-only row retains native Body frame", converted.Placement.isSame(placement, 1e-8),
              (placement, converted.Placement))
        expected = dict(before)
        x, y, z, X, Y, Z, v = before["rail2"]
        expected["rail2"] = (x, y + 15, z, X, Y + 15, Z, v)
        check("fit-only row keeps placements", geometry(s) == expected, (expected, geometry(s)))

    for name, row in [("linear", ROW), ("polar", POLAR)]:
        with session(name) as s, ctx.model(f"H751 {name} features after row"):
            base = STOCK + [row]
            s.sync(base)
            for feature in [FILLET, HOLE, PUSH]:
                with ctx.affects(*IDS):
                    s.sync(base)
                before = geometry(s)["rail"][-1]
                with ctx.affects(*IDS):
                    s.sync(base + [feature])
                volumes = [geometry(s)[bid][-1] for bid in IDS]
                check(f"{name} {feature['type']} accepted", *ok(s.status(), 1)[1:])
                check(f"{name} {feature['type']} changes every station equally",
                      volumes[0] != before and all(abs(v - volumes[0]) < 0.001 for v in volumes), volumes)
                pattern = linear_row_of(s.model.definition(s.model.body("rail")))
                check(f"{name} {feature['type']} sits below pattern",
                      getattr(pattern.BaseFeature, "SSOp", "") == feature["id"], pattern.BaseFeature.Name)

    with session("scrub") as s, ctx.model("H751 scrubbed array dress-up"):
        base = STOCK + [ROW, FILLET, dict(id="back", type="set_board_tip", body="rail", step=1)]
        with ctx.affects(*IDS):
            s.sync(base)
            s.sync(base + [PUSH])
        check("array scrub accepts a new push", *ok(s.status(), 1)[1:])
        volumes = [geometry(s)[bid][-1] for bid in IDS]
        check("scrubbed array grows in every station", volumes == [18000.0] * 3, volumes)
        with ctx.affects(*IDS):
            s.sync(base + [PUSH, dict(id="forward", type="set_board_tip", body="rail", step=99)])
        check("array scrub returns to dress-up", *ok(s.status(), 1)[1:])
        volumes = [geometry(s)[bid][-1] for bid in IDS]
        check("returned dress-up rounds all the grown stations", all(17900 < v < 18000 for v in volumes), volumes)
        chain = board_shape_chain(s.model.definition(s.model.body("rail")))
        check("array history retains push then fillet", [f.SSOp for f in chain][-2:] == ["grow", "round"],
              [f.SSOp for f in chain])
