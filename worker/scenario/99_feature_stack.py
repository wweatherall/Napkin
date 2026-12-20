"""H667: feature ownership and order through plain, dressed, patterned and mirrored boards."""
from contextlib import closing
from pathlib import Path

from feature_stack import board_shape_chain, kind, shape_chain
from scenario.context import face, on_rect, snap, reopened_snapshot
from session import Session

requires = ()
X, Y = 9100, 9100


def board(bid, x, z, width):
    return [
        dict(id=bid + "r", type="rect", plane=dict(origin=[x, Y, z], normal=[0, 0, 1]), size=[width, 100]),
        dict(id=bid + "p", type="new_board", target=dict(rect=bid + "r"), body=bid, distance=20),
    ]


STOCK = board("stock", X, 0, 200) + board("stop", X, 60, 800)


def fillet(bid, point, oid="round", z=20):
    return dict(id=oid, type="fillet", radius=4, targets=[
        dict(body=bid, a=point(0, 0, z), b=point(200, 0, z))])


def run(ctx):
    for name in ("plain", "dressed", "row", "mirror"):
        bid = "stock" if name in ("plain", "dressed") else "copy"
        if name == "row":
            point = lambda x, y, z: [X + 300 + x, Y + y, z]
            base = STOCK + [dict(id="row", type="move", targets=["stock"], vector=[300, 0, 0],
                                 copy=True, count=2, new_ids=["copy", "copy2"])]
        elif name == "mirror":
            point = lambda x, y, z: [X + 600 - x, Y + y, z]
            base = STOCK + [dict(id="mirror", type="mirror", targets=["stock"], new_ids=["copy"],
                                 plane=dict(point=[X + 300, Y, 0], normal=[1, 0, 0]))]
        else:
            point = lambda x, y, z: [X + x, Y + y, z]
            base = STOCK + ([fillet(bid, point, "bottom_round", 0)] if name == "dressed" else [])
        with closing(Session(str(Path(ctx.TESTDIR) / (name + "-stack.FCStd")), fresh=True)) as s:
            affected = {"stock", "copy", "copy2"} - {bid}
            with ctx.affects(*affected):
                s.sync(base)
                before = snap(s)
                before_types = [f.TypeId for f in board_shape_chain(s.model.body(bid))]
                hole = dict(id="drill", type="hole", face=face(bid, [0, 0, 1], point(100, 50, 20)),
                            center=point(100, 50, 20), diameter=6, depth_type="through", cut_type="plain")
                pull = dict(id="pull", type="push_pull",
                            target={"face": face(bid, [0, 0, 1], point(150, 80, 20))}, distance=10)
                ops = base + [hole, fillet(bid, point), pull]
                for i in range(len(base) + 1, len(ops) + 1):
                    s.sync(ops[:i])
                    ctx.check(f"{name}: {ops[i-1]['id']} accepted", s.status()[-1]["status"] == "ok", s.status()[-1])
                chain = board_shape_chain(s.model.body(bid))
                body = s.model.definition(s.model.body("stock"))
                types = [kind(f) for f in chain]
                want = ["base", "additive/subtractive"] + ["dress-up"] * (2 if name == "dressed" else 1) + ["hole"]
                ctx.check(f"{name}: pull, fillet, hole in source order", types == want and chain[-1].TypeId == "PartDesign::Hole",
                          types)
                if name == "row":
                    ctx.check(f"{name}: pattern runs after the source hole", kind(shape_chain(body)[-1]) == "pattern"
                              and body.Tip.BaseFeature == chain[-1], shape_chain(body))
                after = snap(s)
                for member in affected | {bid}:
                    if member in after["boards"]:
                        ctx.check(f"{name}: {member} follows the source", abs(after["boards"][member]["box"][5] - 30) < 0.01
                                  and abs(after["boards"][member]["vol"] - after["boards"][bid]["vol"]) < 0.01,
                                  after["boards"][member])
                reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
                ctx.check(f"{name}: ordered features reopen with the same geometry", reopened == after)
                how, _ = s.sync(base)
                ctx.check(f"{name}: undo restores the prior solid and history", how != "rebuilt" and snap(s) == before
                          and [f.TypeId for f in board_shape_chain(s.model.body(bid))] == before_types)
                fit = dict(id="fit", type="fit", body=bid, target_body="stop", axis=2,
                           face=dict(normal=[0, 0, -1], point=[X + 100, Y + 50, 60]), fit_mode=0)
                s.sync(base + [fit])
                if name == "row":
                    ctx.check(f"{name}: fit requires making a station unique", s.status()[-1]["status"] == "failed"
                              and "unique" in s.status()[-1]["message"], s.status()[-1])
                else:
                    ctx.check(f"{name}: fit reaches target", s.status()[-1]["status"] == "ok"
                              and abs(s.model.world_shape(s.model.body(bid)).BoundBox.ZMax - 60) < 0.01,
                              s.status()[-1])
                fitted = snap(s)
                reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
                ctx.check(f"{name}: fit decision survives reopen", reopened == fitted)
                how, _ = s.sync(base)
                ctx.check(f"{name}: undo fit restores prior board", how != "rebuilt" and snap(s) == before)

                if name == "row":
                    outside = [on_rect("outside_rect", "copy2", [0, 0, 1], [X + 640, Y + 20, 20], [20, 20]),
                               dict(id="outside", type="push_pull", target=dict(rect="outside_rect"), distance=5, outside=True)]
                    s.sync(base + outside)
                    ctx.check("row: outside pad accepted", s.status()[-1]["status"] == "ok", s.status()[-1])
                    before_hole = snap(s)
                    s.sync(base + outside + [hole, fillet(bid, point)])
                    chain = shape_chain(body)
                    ctx.check("row: source edits stay under the pattern and outside pad",
                              [kind(f) for f in chain] == ["base", "dress-up", "hole", "pattern", "additive/subtractive"], chain)
                    after_hole = snap(s)
                    volumes = [before_hole["boards"][b]["vol"] - after_hole["boards"][b]["vol"]
                               for b in ("stock", "copy", "copy2")]
                    ctx.check("row: source edits remove the same volume on every station",
                              min(volumes) > 0 and max(volumes) - min(volumes) < 0.01, volumes)
                    ctx.check("row: outside pad stays on its chosen copy", after_hole["boards"]["copy2"]["box"][5] == 25
                              and after_hole["boards"]["stock"]["box"][5] == 20)
                    reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
                    ctx.check("row: source and outside edits reopen together", reopened == after_hole)
                    how, _ = s.sync(base + outside)
                    ctx.check("row: undo source edits keeps the outside feature", how != "rebuilt" and snap(s) == before_hole)
