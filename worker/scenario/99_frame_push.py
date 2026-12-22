"""H763 / T538: shapes drawn on a board's face split it so Push/Pull can push back the frame (tenon), pull out a
lip, or push back around a circle with an exact native circular boundary."""
import math
from common import V
from scenario.context import face, ok, snap
from session import Session


def run(ctx):
    rail_ops = [
        dict(id="fp_rail_rect", type="rect", plane={"origin": [800, 0, 0], "normal": [0, 0, 1]}, size=[100, 60]),
        dict(id="fp_rail_push", type="new_board", target={"rect": "fp_rail_rect"}, distance=200, body="fp_rail"),
        dict(id="fp_tenon_rect", type="rect",
             plane={"on": face("fp_rail", (0, 0, 1), (850, 30, 200))},
             corner=[-20, -10], size=[40, 20]),
    ]
    frame_region = dict(
        outline=[[800, 0, 200], [900, 0, 200], [900, 60, 200], [800, 60, 200]],
        holes=[[[830, 20, 200], [870, 20, 200], [870, 40, 200], [830, 40, 200]]],
        normal=[0, 0, 1],
        lines=["fp_tenon_rect"],
    )
    frame_target = dict(face=face("fp_rail", (0, 0, 1), (810, 10, 200)), region=frame_region)

    # 1. Tenon: push the frame back 1" (25.4 mm).
    tenon_op = dict(id="fp_tenon_cut", type="push_pull", target=frame_target, distance=-25.4)
    tenon_vol = 100.0 * 60.0 * 200.0 - 5200.0 * 25.4
    tenon_story = ctx.FIX + rail_ops + [tenon_op]

    def check_tenon(st, a, b):
        shape = ctx.S.model.world_shape(ctx.S.model.body("fp_rail"))
        bb = shape.BoundBox
        top_faces = [f for f in shape.Faces if f.normalAt(0, 0).z > 0.999 and abs(f.CenterOfMass.z - 200.0) < 0.01]
        shoulder_faces = [f for f in shape.Faces
                          if f.normalAt(0, 0).z > 0.999 and abs(f.CenterOfMass.z - 174.6) < 0.01]
        return [
            ok(st, 4),
            ("tenon volume matches exact calculation", abs(shape.Volume - tenon_vol) < 0.1, (shape.Volume, tenon_vol)),
            ("tenon reaches z = 200", abs(bb.ZMax - 200.0) < 0.01, bb.ZMax),
            ("tenon end face is 40x20 (800 mm^2)", len(top_faces) == 1 and abs(top_faces[0].Area - 800.0) < 0.1,
             [f.Area for f in top_faces]),
            ("shoulder face sits at z = 174.6 (5200 mm^2)",
             len(shoulder_faces) == 1 and abs(shoulder_faces[0].Area - 5200.0) < 0.1,
             [f.Area for f in shoulder_faces]),
        ]

    ctx.step("frame push back 1\" forms a tenon", tenon_story, check_tenon)

    # 2. Lip: pull the frame out 10 mm.
    lip_op = dict(id="fp_lip_pull", type="push_pull", target=frame_target, distance=10.0)
    lip_vol = 100.0 * 60.0 * 200.0 + 5200.0 * 10.0

    def check_lip(st, a, b):
        shape = ctx.S.model.world_shape(ctx.S.model.body("fp_rail"))
        bb = shape.BoundBox
        return [
            ok(st, 4),
            ("lip volume matches exact calculation", abs(shape.Volume - lip_vol) < 0.1, (shape.Volume, lip_vol)),
            ("lip reaches z = 210", abs(bb.ZMax - 210.0) < 0.01, bb.ZMax),
            ("recess floor remains at z = 200",
             any(f.normalAt(0, 0).z > 0.999 and f.isInside(V(850, 30, 200), 0.001, True) for f in shape.Faces), ""),
        ]

    ctx.step("frame pull out 10 mm forms a lip", ctx.FIX + rail_ops + [lip_op], check_lip)

    # 3. Circle drawn on a board's face: pushing the frame back keeps the exact native circular edge.
    n_seg = 64
    cx, cy, r = 850.0, 50.0, 20.0
    hole = [[cx + r * math.cos(2 * math.pi * i / n_seg), cy + r * math.sin(2 * math.pi * i / n_seg), 20.0]
            for i in range(n_seg)]
    circle_ops = [
        dict(id="fp_c_base", type="rect", plane={"origin": [800, 0, 0], "normal": [0, 0, 1]}, size=[100, 100]),
        dict(id="fp_c_push", type="new_board", target={"rect": "fp_c_base"}, distance=20, body="fp_c_board"),
        dict(id="fp_c_draw", type="circle",
             plane={"on": face("fp_c_board", (0, 0, 1), (cx, cy, 20))}, radius=r),
        dict(id="fp_c_frame", type="push_pull",
             target=dict(face=face("fp_c_board", (0, 0, 1), (810, 10, 20)),
                         region=dict(outline=[[800, 0, 20], [900, 0, 20], [900, 100, 20], [800, 100, 20]],
                                     holes=[hole], normal=[0, 0, 1], lines=["fp_c_draw"])),
             distance=-5.0),
    ]
    circle_vol = 200000.0 - (10000.0 - math.pi * r * r) * 5.0

    def check_circle(st, a, b):
        shape = ctx.S.model.world_shape(ctx.S.model.body("fp_c_board"))
        return [
            ok(st, 4),
            ("circular frame push keeps exact volume", abs(shape.Volume - circle_vol) < 0.1,
             (shape.Volume, circle_vol)),
            ("circular boss retains native Circle edge",
             any(e.Curve.__class__.__name__ == "Circle" for e in shape.Edges), ""),
        ]

    ctx.step("circle frame push keeps exact native circular boss", ctx.FIX + circle_ops, check_circle)

    # 4. Undo, redo, fresh build, save & reopen for the tenon story.
    ctx.S.sync(tenon_story)
    live = snap(ctx.S)
    ctx.S.sync(tenon_story[:-1])
    ctx.check("tenon undo leaves rectangle and full rail",
              abs(ctx.S.model.world_shape(ctx.S.model.body("fp_rail")).Volume - 1200000.0) < 0.1
              and ctx.S.model.rect_obj("fp_tenon_rect") is not None)
    ctx.S.sync(tenon_story)
    ctx.check("tenon redo restores exact tenon", snap(ctx.S) == live)
    fresh = Session(None)
    try:
        fresh.sync(tenon_story)
        ctx.check("tenon story equals fresh build", snap(fresh) == live)
    finally:
        fresh.close()
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("tenon story reopens exactly", snap(ctx.S) == live)
    ctx.S.sync(ctx.FIX)
    ctx.check("tenon undo all restores fixture", snap(ctx.S) == ctx.S0)
