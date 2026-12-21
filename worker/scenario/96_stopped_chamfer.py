"""Stopped chamfer and stopped fillet (H717, T497): a chamfer or fillet along one straight outside edge can stop
at points along the edge — snapped to another board's face (e.g. a rail meeting a stile) or given as points — built as
an editable native PartDesign::Pocket."""
import math
from scenario.context import face, ok, only

requires = ()

X, Y = 4200.0, 4200.0           # away from the fixture
# A vertical stile (80 x 20 x 400) with a lower rail (z=40..100) and upper rail (z=300..360) meeting x = X + 80.
FRAME = [
    {"id": "sc_sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [80, 20]},
    {"id": "sc_sp", "type": "new_board", "target": {"rect": "sc_sr"}, "distance": 400, "body": "stile"},
    {"id": "sc_lrr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X + 80, Y, 40]}, "size": [200, 20]},
    {"id": "sc_lrp", "type": "new_board", "target": {"rect": "sc_lrr"}, "distance": 60, "body": "rail_lo"},
    {"id": "sc_urr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X + 80, Y, 300]}, "size": [200, 20]},
    {"id": "sc_urp", "type": "new_board", "target": {"rect": "sc_urr"}, "distance": 60, "body": "rail_hi"},
]
EDGE = {"body": "stile", "a": [X + 80, Y, 0], "b": [X + 80, Y, 400]}
LO_TOP = face("rail_lo", [0, 0, 1], [X + 120, Y + 10, 100])
HI_BOT = face("rail_hi", [0, 0, -1], [X + 120, Y + 10, 300])
STILE_VOL = 80 * 20 * 400.0


def _stopped_pockets(model, bid):
    dfn = model.definition(model.body(bid))
    return [o for o in dfn.Group if o.TypeId == "PartDesign::Pocket" and getattr(o, "SSStopped", False)]


def run(ctx):
    FIX = ctx.FIX
    base = FIX + FRAME

    def between_rails(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "stile")
        lost = STILE_VOL - b["boards"]["stile"]["vol"]
        want = 0.5 * 6 * 6 * 200.0
        return [
            ok(st, len(FRAME) + 1),
            only(a, b, {"stile", "rail_lo", "rail_hi"}),
            ("one native stopped Pocket of length 200 mm",
             len(ps) == 1 and ps[0].SSStopKind == "chamfer"
             and abs(ps[0].Length.Value - 200.0) < 1e-4
             and abs(ps[0].SSStopStart - 100.0) < 1e-4
             and abs(ps[0].SSStopEnd - 300.0) < 1e-4,
             [(p.Name, p.Length.Value, p.SSStopStart, p.SSStopEnd) for p in ps]),
            ("volume drop matches 0.5 * 6 * 6 * 200",
             abs(lost - want) <= 0.1, (round(lost, 3), round(want, 3))),
        ]

    ctx.step("stopped chamfer: face-tied between lower and upper rails (square stop)",
             base + [{"id": "sc_c1", "type": "chamfer", "targets": [EDGE], "size": 6,
                      "stop_start_face": LO_TOP, "stop_end_face": HI_BOT}],
             between_rails)

    def one_end(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "stile")
        lost = STILE_VOL - b["boards"]["stile"]["vol"]
        want = 0.5 * 6 * 6 * 300.0
        return [
            ok(st, len(FRAME) + 1),
            only(a, b, {"stile", "rail_lo", "rail_hi"}),
            ("one-end stopped Pocket of length 300 mm",
             len(ps) == 1 and abs(ps[0].Length.Value - 300.0) < 1e-4,
             [(p.Name, p.Length.Value) for p in ps]),
            ("volume drop matches 0.5 * 6 * 6 * 300",
             abs(lost - want) <= 0.1, (round(lost, 3), round(want, 3))),
        ]

    ctx.step("stopped chamfer: one end stopped at z=100",
             base + [{"id": "sc_c2", "type": "chamfer", "targets": [EDGE], "size": 6,
                      "stop_start": [X + 80, Y, 100]}],
             one_end)

    def stopped_fillet(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "stile")
        lost = STILE_VOL - b["boards"]["stile"]["vol"]
        want = (6 * 6 - math.pi * 6 * 6 / 4.0) * 200.0
        return [
            ok(st, len(FRAME) + 1),
            only(a, b, {"stile", "rail_lo", "rail_hi"}),
            ("one native stopped fillet Pocket of length 200 mm",
             len(ps) == 1 and ps[0].SSStopKind == "fillet" and abs(ps[0].Length.Value - 200.0) < 1e-4,
             [(p.Name, p.SSStopKind, p.Length.Value) for p in ps]),
            ("volume drop matches (r^2 - pi*r^2/4) * 200",
             abs(lost - want) <= 0.5, (round(lost, 3), round(want, 3))),
        ]

    ctx.step("stopped fillet: radius 6 mm between z=100 and z=300",
             base + [{"id": "sc_f1", "type": "fillet", "targets": [EDGE], "radius": 6,
                      "stop_start": [X + 80, Y, 100], "stop_end": [X + 80, Y, 300]}],
             stopped_fillet)

    def off_edge(st, a, b):
        e = st[-1]
        return [
            ("refused", e["status"] == "failed" and "isn't on that edge" in e.get("message", ""), e),
            ("nothing left behind", not _stopped_pockets(ctx.S.model, "stile"), _stopped_pockets(ctx.S.model, "stile")),
        ]

    ctx.step("stopped chamfer: stop point off the edge is refused",
             base + [{"id": "sc_bad", "type": "chamfer", "targets": [EDGE], "size": 6,
                      "stop_start": [X + 40, Y + 10, 100]}],
             off_edge)

    def rail_moved_rebuild(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "stile")
        lost = STILE_VOL - b["boards"]["stile"]["vol"]
        want = 0.5 * 6 * 6 * 160.0
        return [
            ok(st, len(FRAME) + 2),
            ("stopped chamfer follows moved rail bottom face on rebuild (length 160)",
             len(ps) == 1 and abs(ps[0].Length.Value - 160.0) < 1e-4 and abs(ps[0].SSStopEnd - 260.0) < 1e-4,
             [(p.Name, p.Length.Value, p.SSStopStart, p.SSStopEnd) for p in ps]),
            ("volume drop matches 0.5 * 6 * 6 * 160",
             abs(lost - want) <= 0.1, (round(lost, 3), round(want, 3))),
        ]

    tied_cut = {"id": "sc_c4", "type": "chamfer", "targets": [EDGE], "size": 6,
                "stop_start_face": LO_TOP, "stop_end_face": HI_BOT}
    move_rail = {"id": "sc_mhi", "type": "move", "targets": ["rail_hi"], "vector": [0, 0, -40]}
    ctx.step("stopped chamfer: follows rail moved after the cut",
             base + [tied_cut, move_rail], rail_moved_rebuild)
    ctx.step("stopped chamfer: undo rail movement restores the cut", base + [tied_cut], between_rails)

    def broken_tie(st, a, b):
        ps = _stopped_pockets(ctx.S.model, "stile")
        return [ok(st, len(FRAME) + 2),
                ("stop lets go and retains its length", len(ps) == 1 and not ps[0].SSStopEndFace
                 and abs(ps[0].Length.Value - 200) < 1e-4, [(p.SSStopEndFace, p.Length.Value) for p in ps])]

    ctx.step("stopped chamfer: rail moved sideways loses the tie",
             base + [tied_cut, {"id": "sc_side", "type": "move", "targets": ["rail_hi"],
                                "vector": [100, 0, 0]}], broken_tie)

    def off_face(st, a, b):
        return [("stop face must actually touch the edge", st[-1]["status"] == "failed"
                 and "doesn't meet" in st[-1].get("message", ""), st[-1]),
                ("nothing left behind", not _stopped_pockets(ctx.S.model, "stile"), None)]

    ctx.step("stopped chamfer: a remote face on the same plane is refused",
             base + [{"id": "sc_side", "type": "move", "targets": ["rail_hi"], "vector": [100, 0, 0]},
                     dict(tied_cut, stop_end_face=face("rail_hi", [0, 0, -1], [X + 220, Y + 10, 300]))], off_face)

    reversed_edge = dict(EDGE, a=EDGE["b"], b=EDGE["a"])
    ctx.step("stopped chamfer: one end with reversed edge direction",
             base + [{"id": "sc_reverse", "type": "chamfer", "targets": [reversed_edge], "size": 6,
                      "stop_end": [X + 80, Y, 100]}], one_end)

    # Native Properties edit: changing Pocket.Length directly updates the solid volume.
    s = ctx.S
    s.sync(base + [{"id": "sc_edit", "type": "chamfer", "targets": [EDGE], "size": 6,
                    "stop_start": [X + 80, Y, 100], "stop_end": [X + 80, Y, 300]}])
    ps = _stopped_pockets(s.model, "stile")
    ok_len = False
    if ps:
        ps[0].Length = 150.0
        s.model.doc.recompute()
        lost = STILE_VOL - s.model.body("stile").Tip.Shape.Volume
        ok_len = abs(lost - 0.5 * 6 * 6 * 150.0) <= 0.1
    ctx.check("stopped chamfer: Pocket.Length is directly editable in FreeCAD", ok_len,
              ps[0].Length.Value if ps else None)
    s.sync(FIX)

    # ---------------- corners (H725, T502) ----------------
    import FreeCAD as App
    import Part

    CX, CY = 4700.0, 4200.0         # one board: 200 x 100 x 20
    TOP_VOL = 200 * 100 * 20.0
    BOARD = [
        {"id": "sc_br", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [CX, CY, 0]}, "size": [200, 100]},
        {"id": "sc_bp", "type": "new_board", "target": {"rect": "sc_br"}, "distance": 20, "body": "top"},
    ]
    CORNER_FRONT = {"body": "top", "a": [CX, CY, 20], "b": [CX + 200, CY, 20]}
    CORNER_RIGHT = {"body": "top", "a": [CX + 200, CY, 20], "b": [CX + 200, CY + 100, 20]}
    corner_base = FIX + BOARD

    c_eq1 = {"id": "sc_cb1", "type": "chamfer", "size": 10, "targets": [CORNER_FRONT],
             "stop_start": [CX + 50, CY, 20], "stop_end": [CX + 200, CY, 20]}
    c_eq2 = {"id": "sc_cb2", "type": "chamfer", "size": 10, "targets": [CORNER_RIGHT],
             "stop_start": [CX + 200, CY, 20], "stop_end": [CX + 200, CY + 50, 20]}

    def corner_chamfer_eq(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "top")
        tip_shape = m.world_shape(m.body("top"))
        lost = TOP_VOL - b["boards"]["top"]["vol"]
        want = 0.5 * 10 * 10 * (150.0 + 50.0) - (10.0 ** 3) / 3.0
        # Compare the corner cube against FreeCAD's own Chamfer on both edges.
        box = Part.makeBox(200, 100, 20, App.Vector(CX, CY, 0))
        ef = [e for e in box.Edges if abs(e.CenterOfMass.y - CY) < 1e-3 and abs(e.CenterOfMass.z - 20) < 1e-3][0]
        er = [e for e in box.Edges if abs(e.CenterOfMass.x - (CX + 200)) < 1e-3 and abs(e.CenterOfMass.z - 20) < 1e-3][0]
        fc = box.makeChamfer(10, [ef, er])
        cube = Part.makeBox(10, 10, 10, App.Vector(CX + 190, CY, 10))
        diff = fc.common(cube).cut(tip_shape.common(cube)).Volume + tip_shape.common(cube).cut(fc.common(cube)).Volume
        return [
            ok(st, len(BOARD) + 2),
            only(a, b, {"top"}),
            ("two native stopped chamfer Pockets",
             len(ps) == 2 and all(p.SSStopKind == "chamfer" for p in ps),
             [(p.Name, p.Length.Value) for p in ps]),
            ("volume drop matches 0.5*s^2*(150+50) - s^3/3",
             abs(lost - want) <= 0.1, (round(lost, 3), round(want, 3))),
            ("corner matches FreeCAD's own Chamfer mitre",
             diff <= 0.05, round(diff, 6)),
        ]

    ctx.step("stopped chamfer: one-board outside corner (equal sizes, mitred)",
             corner_base + [c_eq1, c_eq2], corner_chamfer_eq)

    def corner_undo_first(st, a, b):
        ps = _stopped_pockets(ctx.S.model, "top")
        lost = TOP_VOL - b["boards"]["top"]["vol"]
        want = 0.5 * 10 * 10 * 150.0
        return [
            ok(st, len(BOARD) + 1),
            ("undo leaves the first stopped Pocket intact",
             len(ps) == 1 and abs(lost - want) <= 0.1, (len(ps), round(lost, 3), round(want, 3))),
        ]

    ctx.step("stopped chamfer: undo second corner cut keeps first intact",
             corner_base + [c_eq1], corner_undo_first)

    # Native edit of either cut's stop length after both cuts are made.
    s.sync(corner_base + [c_eq1, c_eq2])
    ps = _stopped_pockets(s.model, "top")
    ok_edit1 = ok_edit2 = False
    if len(ps) == 2:
        ps[0].Length = 120.0
        s.model.doc.recompute()
        lost1 = TOP_VOL - s.model.body("top").Tip.Shape.Volume
        ok_edit1 = abs(lost1 - 0.5 * 10 * 10 * (120.0 + 50.0)) <= 0.1
        ps[0].Length = 150.0
        ps[1].Length = 40.0
        s.model.doc.recompute()
        lost2 = TOP_VOL - s.model.body("top").Tip.Shape.Volume
        ok_edit2 = abs(lost2 - (0.5 * 10 * 10 * (150.0 + 40.0) - (10.0 ** 3) / 3.0)) <= 0.1
    ctx.check("stopped chamfer: editing first cut's stop away from corner updates cleanly", ok_edit1,
              ps[0].Length.Value if ps else None)
    ctx.check("stopped chamfer: editing second cut's stop preserves corner mitre", ok_edit2,
              ps[1].Length.Value if len(ps) > 1 else None)
    s.sync(FIX)

    def corner_fillet_eq(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "top")
        tip_shape = m.world_shape(m.body("top"))
        box = Part.makeBox(200, 100, 20, App.Vector(CX, CY, 0))
        ef = [e for e in box.Edges if abs(e.CenterOfMass.y - CY) < 1e-3 and abs(e.CenterOfMass.z - 20) < 1e-3][0]
        er = [e for e in box.Edges if abs(e.CenterOfMass.x - (CX + 200)) < 1e-3 and abs(e.CenterOfMass.z - 20) < 1e-3][0]
        ff = box.makeFillet(10, [ef, er])
        cube = Part.makeBox(10, 10, 10, App.Vector(CX + 190, CY, 10))
        lost_corner = 1000.0 - tip_shape.common(cube).Volume
        diff = ff.common(cube).cut(tip_shape.common(cube)).Volume + tip_shape.common(cube).cut(ff.common(cube)).Volume
        return [
            ok(st, len(BOARD) + 2),
            only(a, b, {"top"}),
            ("two native stopped fillet Pockets",
             len(ps) == 2 and all(p.SSStopKind == "fillet" for p in ps),
             [(p.Name, p.Length.Value) for p in ps]),
            ("corner cube volume lost matches r^3/3",
             abs(lost_corner - (10.0 ** 3) / 3.0) <= 0.1, round(lost_corner, 3)),
            ("corner matches FreeCAD's own Fillet",
             diff <= 0.05, round(diff, 6)),
        ]

    ctx.step("stopped fillet: one-board outside corner (equal radii)",
             corner_base + [
                 {"id": "sc_fb1", "type": "fillet", "radius": 10, "targets": [CORNER_FRONT],
                  "stop_start": [CX + 50, CY, 20], "stop_end": [CX + 200, CY, 20]},
                 {"id": "sc_fb2", "type": "fillet", "radius": 10, "targets": [CORNER_RIGHT],
                  "stop_start": [CX + 200, CY, 20], "stop_end": [CX + 200, CY + 50, 20]},
             ], corner_fillet_eq)

    def corner_chamfer_diff(st, a, b):
        m = ctx.S.model
        ps = _stopped_pockets(m, "top")
        lost = TOP_VOL - b["boards"]["top"]["vol"]
        # Larger chamfer (10) runs to the outer face; smaller (6) meets its slope. Overlap = 0.5*s_min^2*(s_max - s_min) + s_min^3/3.
        want = 0.5 * 10 * 10 * 150.0 + 0.5 * 6 * 6 * 50.0 - (0.5 * 6 * 6 * (10.0 - 6.0) + (6.0 ** 3) / 3.0)
        return [
            ok(st, len(BOARD) + 2),
            only(a, b, {"top"}),
            ("two native stopped chamfer Pockets (10 mm and 6 mm)",
             len(ps) == 2 and all(p.SSStopKind == "chamfer" for p in ps),
             [(p.Name, p.Length.Value) for p in ps]),
            ("volume drop matches both cuts minus overlap (144 mm^3)",
             abs(lost - want) <= 0.1, (round(lost, 3), round(want, 3))),
        ]

    ctx.step("stopped chamfer: one-board outside corner (different sizes 10 and 6)",
             corner_base + [
                 c_eq1,
                 {"id": "sc_cb2s", "type": "chamfer", "size": 6, "targets": [CORNER_RIGHT],
                  "stop_start": [CX + 200, CY, 20], "stop_end": [CX + 200, CY + 50, 20]},
             ], corner_chamfer_diff)

    # Frame corner (two boards): stile runs past rail bottom face z=340; rail butts at x=FX+80. The stile carries the common volume.
    FX, FY = 5100.0, 4200.0
    FC_FRAME = [
        {"id": "sc_fsr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [FX, FY, 0]}, "size": [80, 20]},
        {"id": "sc_fsp", "type": "new_board", "target": {"rect": "sc_fsr"}, "distance": 400, "body": "fstile"},
        {"id": "sc_frr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [FX + 80, FY, 340]}, "size": [200, 20]},
        {"id": "sc_frp", "type": "new_board", "target": {"rect": "sc_frr"}, "distance": 60, "body": "frail"},
    ]

    frame = FIX + FC_FRAME
    stile = {"id": "sc_fc1", "type": "chamfer", "size": 10,
             "targets": [{"body": "fstile", "a": [FX + 80, FY, 0], "b": [FX + 80, FY, 400]}],
             "stop_end_face": face("frail", [0, 0, -1], [FX + 180, FY + 10, 340])}
    rail = {"id": "sc_fc2", "type": "chamfer", "size": 10,
            "targets": [{"body": "frail", "a": [FX + 80, FY, 340], "b": [FX + 280, FY, 340]}],
            "stop_start_face": face("fstile", [1, 0, 0], [FX + 80, FY + 10, 200])}
    move = {"id": "sc_fm", "type": "move", "targets": ["frail"], "vector": [0, 0, -40]}

    def frame_check(extra, z=340, sa=50, ra=50, count=2):
        def expect(st, a, b):
            lost = 80 * 20 * 400 - b["boards"]["fstile"]["vol"]
            other = 200 * 20 * 60 - b["boards"]["frail"]["vol"]
            return [ok(st, len(FC_FRAME) + count), only(a, b, {"fstile", "frail"}),
                    ("stile carries the joint", abs(lost - sa * z - extra) < 0.1, (lost, sa * z + extra)),
                    ("rail ends flush", abs(other - ra * 200) < 0.1, (other, ra * 200))]
        return expect

    # At depth y the corner section is (10-y)(b-y), down to the shallower cut.
    ctx.step("frame mitre: equal chamfers", frame + [stile, rail], frame_check(1000 / 3))
    ctx.step("frame mitre: rail first", frame + [rail, stile], frame_check(1000 / 3))
    ctx.step("frame mitre: unequal chamfers", frame + [stile, dict(rail, size=6)], frame_check(144, ra=18))
    ctx.step("frame mitre: moved rail", frame + [stile, rail, move], frame_check(1000 / 3, z=300, count=3))
    rounded = [dict(op, type="fillet", radius=10) for op in (stile, rail)]
    for op in rounded:
        del op["size"]
    area = 100 * (1 - math.pi / 4)
    ctx.step("frame mitre: two fillets", frame + rounded,
             frame_check(1000 * (5 / 3 - math.pi / 2), sa=area, ra=area))
    ctx.step("frame mitre: mixed profiles", frame + [stile, rounded[1]], frame_check(1000 / 6, ra=area))
    s.sync(frame + [stile, rail])
    with ctx.affects("fstile"):
        s.sync(frame + [stile, dict(rail, size=6)])
        ctx.check("frame mitre: editing rail size changes stile cut",
                  abs(s.model.body("fstile").Tip.Shape.Volume - (623000 - 144)) < 0.1)
        s.sync(frame + [stile, rounded[1]])
        ctx.check("frame mitre: changing rail to fillet updates stile",
                  abs(s.model.body("fstile").Tip.Shape.Volume - (623000 - 1000 / 6)) < 0.1)
        s.sync(frame + [stile])
    ctx.check("frame mitre: deleting rail cut restores square stop",
              abs(s.model.body("fstile").Tip.Shape.Volume - (640000 - 17000)) < 0.1)
    with ctx.affects("fstile"):
        s.sync(frame + [stile, rail])
        s.sync(frame + [stile, rail, dict(move, vector=[50, 0, 0])])
        ctx.check("frame mitre: separating boards restores square stop",
                  abs(s.model.body("fstile").Tip.Shape.Volume - 623000) < 0.1)
        s.sync(frame + [stile, rail])
        ctx.check("frame mitre: undo separation restores mitre",
                  abs(s.model.body("fstile").Tip.Shape.Volume - (623000 - 1000 / 3)) < 0.1)
        profile_name = _stopped_pockets(s.model, "frail")[0].Profile[0].Name
        s.sync(frame + [stile, rail, {"id": "sc_drop", "type": "delete", "targets": ["frail"]}])
        ctx.check("frame mitre: deleting rail restores square stop",
                  abs(s.model.body("fstile").Tip.Shape.Volume - 623000) < 0.1 and "frail" not in s.model.bodies())
        ctx.check("H730 KF5: rail profile leaves with rail", s.doc.getObject(profile_name) is None)
        s.sync(frame + [stile, rail])
        ctx.check("H730 KF5: undo restores rail profile and joint",
                  s.doc.getObject(profile_name) is not None and abs(s.model.body("fstile").Tip.Shape.Volume
                                                                  - (623000 - 1000 / 3)) < 0.1)
    s.sync(FIX)

    # H730. Exercise the joint under later features, including actually
    # removing it beneath a dress-up and restoring it through undo.
    hole = {"id": "sc_bore", "type": "hole", "face": face("fstile", [0, -1, 0], [FX + 40, FY, 200]),
            "center": [FX + 40, FY, 200], "diameter": 8, "depth_type": "through"}
    outer = {"id": "sc_outer", "type": "fillet", "radius": 3,
             "targets": [{"body": "fstile", "a": [FX, FY, 0], "b": [FX, FY, 400]}]}
    extend = {"id": "sc_extend", "type": "push_pull", "distance": 20,
              "target": {"face": face("fstile", [0, 0, 1], [FX + 40, FY + 10, 400])}}

    def check_joint(label, ops, expected, tip=None):
        with ctx.affects("fstile", "frail"):
            s.sync(ops)
        result = s.model.body("fstile").Tip
        failed = [st for st in s.status()[len(FIX):] if st["status"] != "ok"]
        ctx.check(label, not failed and abs(result.Shape.Volume - expected) < 0.1
                  and (not tip or result.TypeId == tip), (failed, result.TypeId, result.Shape.Volume, expected))

    joint = frame + [stile, rail]
    volume = 623000 - 1000 / 3
    bored = volume - math.pi * 16 * 20
    rounded_volume = volume - 400 * 9 * (1 - math.pi / 4)
    check_joint("H730 KF1: push above mitre", joint + [extend], volume + 32000)
    check_joint("H730 KF1: bore above mitre", joint + [hole], bored)
    rail_round = dict(outer, targets=[{"body": "frail", "a": [FX + 80, FY, 400], "b": [FX + 280, FY, 400]}])
    check_joint("H730 KF1: round rail then move it", joint + [rail_round, move], volume + 2000)
    check_joint("H730 KF2: fillet above mitre", joint + [outer], rounded_volume, "PartDesign::Fillet")
    check_joint("H730 KF2: fillet survives separation", joint + [outer, dict(move, vector=[50, 0, 0])],
                rounded_volume + 1000 / 3, "PartDesign::Fillet")
    check_joint("H730 KF2: undo separation under fillet", joint + [outer], rounded_volume, "PartDesign::Fillet")
    first_hole = frame + [stile, hole, rail]
    check_joint("H730 KF4: hole stays last", first_hole, bored, "PartDesign::Hole")
    check_joint("H730 KF4: bake hole", first_hole + [
        {"id": "sc_bake", "type": "bake", "body": "fstile", "of": hole["id"]}], bored)
    s.sync(FIX)

    # Keep the far end fixed and fit the near end of two different blanks.
    for length in (160, 240):
        blank = dict(FC_FRAME[2], size=[length, 20],
                     plane={"normal": [0, 0, 1], "origin": [FX + 280 - length, FY, 340]})
        fit = {"id": "sc_fit", "type": "fit", "body": "frail", "target_body": "fstile",
               "axis": 0, "reverse": True, "fit_mode": 0,
               "face": {"normal": [1, 0, 0], "point": [FX + 80, FY + 10, 370]}}
        fitted = frame[:-2] + [blank, frame[-1], fit, stile, rail]
        check_joint(f"H730 KF3: fitted {length} mm blank", fitted, volume)
        check_joint("H730 KF3: fitted joint follows moved stile", fitted + [
            dict(move, targets=["fstile"], vector=[-20, 0, 0])], volume)
        rail_volume = s.model.world_shape(s.model.body("frail")).Volume
        ctx.check("H730 KF3: rail cut extends to the new fit", abs(rail_volume - 220 * (1200 - 50)) < 0.1, rail_volume)
        s.sync(FIX)

    copy = dict(move, copy=True, new_ids=["rail_copy"], vector=[0, 0, -180])
    copy_stop = dict(stile, stop_end_face=face("rail_copy", [0, 0, -1], [FX + 180, FY + 10, 160]))
    copied = frame + [copy, copy_stop, rail]
    check_joint("H730 KF6: mitre on linked rail", copied, volume + 9000)
    check_joint("H730 KF6: move linked rail independently", copied + [
        dict(move, id="sc_copy_move", targets=["rail_copy"])], volume + 11000)
    s.sync(FIX)

    # Both ends of one stopped edge. Raising the lower rail's top by editing
    # its Pad moves the lower joint without disturbing the upper one.
    def rail_cut(bid, z):
        return {"id": "sc_" + bid, "type": "chamfer", "size": 6,
                "targets": [{"body": bid, "a": [X + 80, Y, z], "b": [X + 280, Y, z]}],
                "stop_start_face": face("stile", [1, 0, 0], [X + 80, Y + 10, 200])}

    pair = base + [tied_cut, rail_cut("rail_lo", 100), rail_cut("rail_hi", 300)]
    s.sync(pair)
    def check_pair(name, length):
        tip = s.model.body("stile").Tip
        lost = STILE_VOL - tip.Shape.Volume
        ctx.check(name, abs(lost - 18 * length - 144) < 0.1, lost)

    check_pair("frame mitre: two joints on one stile", 200)
    pad = next(o for o in s.doc.Objects if getattr(o, "SSOp", "") == "sc_lrp" and o.TypeId == "PartDesign::Pad")
    with ctx.affects("stile"):
        s.sync(pair + [{"id": "sc_height", "type": "property_edit", "body": "rail_lo", "object": pad.Name,
                        "property": "Length", "value": "70mm", "mode": "value"}])
        check_pair("frame mitre: lower rail resized", 190)
        s.sync(pair)
        check_pair("frame mitre: undo resize", 200)
    s.sync(FIX)
