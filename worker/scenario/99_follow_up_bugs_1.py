"""H731: a pull inserted before a fillet keeps its edges on the moved face."""
import math

from scenario.context import face, ok


def run(ctx):
    x, y = 9100, 9100
    body = "followup_board"
    ops = [
        dict(id="fu_rect", type="rect", plane=dict(origin=[x, y, 0], normal=[0, 0, 1]), size=[100, 60]),
        dict(id="fu_board", type="new_board", target=dict(rect="fu_rect"), distance=20, body=body),
        dict(id="fu_round", type="fillet", radius=2, targets=[
            dict(body=body, a=[x, y, 20], b=[x + 100, y, 20]),
            dict(body=body, a=[x, y + 60, 0], b=[x + 100, y + 60, 0])]),
        dict(id="fu_back", type="set_board_tip", body=body, step=1),
        dict(id="fu_pull", type="push_pull", target=dict(face=face(body, (0, 0, 1), (x + 50, y + 30, 20))), distance=10),
        dict(id="fu_forward", type="set_board_tip", body=body, step=3),
    ]

    def check(st, a, b):
        model = ctx.S.model
        tip = model.definition(model.body(body)).Tip
        heights = []
        if tip.TypeId == "PartDesign::Fillet":
            base, names = tip.Base
            for name in names:
                if not name.startswith("?"):
                    heights.append(tuple(round(v.Point.z, 5) for v in base.Shape.getElement(name).Vertexes))
        volume = model.world_shape(model.body(body)).Volume
        expected = 100 * 60 * 30 - 200 * (4 - math.pi)
        return [ok(st, len(ops)),
                ("both fillet edges survive, one moves up 10 mm", sorted(heights) == [(0., 0.), (30., 30.)], heights),
                ("forward at the same 2 mm radius and exact rounded volume",
                 tip.TypeId == "PartDesign::Fillet" and abs(tip.Radius.Value - 2) < 1e-6
                 and abs(volume - expected) < 1e-5, (tip.TypeId, volume, expected))]

    ctx.step("pull the top 10 mm while stepped back, then forward over the fillet", ctx.FIX + ops, check)
