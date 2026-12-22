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
        raw_stock = next(o for o in s.model.definition(s.model.body("frail")).Group
                         if o.TypeId == "PartDesign::Pad" and getattr(o, "SSRole", "") != "fit")
        raw_len = max(raw_stock.Shape.BoundBox.XLength, raw_stock.Shape.BoundBox.YLength)
        ctx.check("H730 KF3: original stock dimension kept distinct from fitted 220 mm",
                  abs(raw_len - length) < 0.1, (raw_len, length))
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
    def check_pair(name, length, rail_lo_h=60, stile_h=400):
        stile_vol = 80 * 20 * stile_h
        tip = s.model.body("stile").Tip
        lost = stile_vol - tip.Shape.Volume
        lo_vol = s.model.world_shape(s.model.body("rail_lo")).Volume
        hi_vol = s.model.world_shape(s.model.body("rail_hi")).Volume
        want_lo = 200 * 20 * rail_lo_h - 18 * 200
        want_hi = 200 * 20 * 60 - 18 * 200
        ctx.check(name, abs(lost - 18 * length - 144) < 0.1
                  and abs(lo_vol - want_lo) < 0.1
                  and abs(hi_vol - want_hi) < 0.1,
                  (round(lost, 2), round(lo_vol, 2), round(hi_vol, 2)))

    check_pair("frame mitre: two joints on one stile", 200)
    pad = next(o for o in s.doc.Objects if getattr(o, "SSOp", "") == "sc_lrp" and o.TypeId == "PartDesign::Pad")
    spad = next(o for o in s.doc.Objects if getattr(o, "SSOp", "") == "sc_sp" and o.TypeId == "PartDesign::Pad")
    with ctx.affects("stile"):
        s.sync(pair + [{"id": "sc_height", "type": "property_edit", "body": "rail_lo", "object": pad.Name,
                        "property": "Length", "value": "70mm", "mode": "value"}])
        check_pair("frame mitre: lower rail resized (rail sketch follows)", 190, rail_lo_h=70)
        s.sync(pair + [{"id": "sc_stile_h", "type": "property_edit", "body": "stile", "object": spad.Name,
                        "property": "Length", "value": "440mm", "mode": "value"}])
        check_pair("frame mitre: stile stock resized keeps both joints", 200, stile_h=440)
        s.sync(pair)
        check_pair("frame mitre: undo resize", 200)
    s.sync(FIX)

    # ---------------- H730 challenge (T508): stress cases, G02/G09, exact CSG & known failures ----------------
    import os
    import subprocess
    import tempfile
    import zipfile
    import xml.etree.ElementTree as ET
    import Sketcher
    from session import Session

    def _mitres(doc):
        return [o for o in doc.Objects if o.TypeId == "PartDesign::Boolean" and getattr(o, "SSMitre", "")]

    def _known_failure(label, reason, passed, detail=""):
        # H730 found these six; H729 fixed them, so they are strict checks now (reason kept for the failure message).
        ctx.check(label, passed, f"{detail} (was: {reason})")

    # 1. Two rails on one stile (top and bottom joints), both mitred, then move bottom rail (up and sideways + undo).
    with ctx.affects("stile"):
        s.sync(pair + [{"id": "sc_mv_lo_z", "type": "move", "targets": ["rail_lo"], "vector": [0, 0, 20]}])
        check_pair("H730 two rails: moving bottom rail up keeps both mitres", 180)
        s.sync(pair + [{"id": "sc_mv_lo_x", "type": "move", "targets": ["rail_lo"], "vector": [50, 0, 0]}])
        lost_one = STILE_VOL - s.model.body("stile").Tip.Shape.Volume
        ctx.check("H730 two rails: moving bottom rail sideways drops only bottom mitre",
                  abs(lost_one - 18 * 200 - 72) < 0.1 and len(_mitres(s.doc)) == 1,
                  (round(lost_one, 2), len(_mitres(s.doc))))
        s.sync(pair)
        check_pair("H730 two rails: undo sideways move restores both mitres", 200)
    s.sync(FIX)

    # 2. Different thicknesses (stile 20, rail 30, front flush / back stepped) & rail set back from stile face.
    TX, TY = 5600.0, 4200.0
    thick_frame = FIX + [
        {"id": "h730_tsr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [TX, TY, 0]}, "size": [80, 20]},
        {"id": "h730_tsp", "type": "new_board", "target": {"rect": "h730_tsr"}, "distance": 400, "body": "tstile"},
        {"id": "h730_trr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [TX + 80, TY, 340]}, "size": [200, 30]},
        {"id": "h730_trp", "type": "new_board", "target": {"rect": "h730_trr"}, "distance": 60, "body": "trail"},
    ]
    t_sf = {"id": "h730_tsf", "type": "chamfer", "size": 10,
            "targets": [{"body": "tstile", "a": [TX + 80, TY, 0], "b": [TX + 80, TY, 400]}],
            "stop_end_face": face("trail", [0, 0, -1], [TX + 180, TY + 15, 340])}
    t_rf = {"id": "h730_trf", "type": "chamfer", "size": 10,
            "targets": [{"body": "trail", "a": [TX + 80, TY, 340], "b": [TX + 280, TY, 340]}],
            "stop_start_face": face("tstile", [1, 0, 0], [TX + 80, TY + 10, 200])}
    t_sb = {"id": "h730_tsb", "type": "chamfer", "size": 6,
            "targets": [{"body": "tstile", "a": [TX + 80, TY + 20, 0], "b": [TX + 80, TY + 20, 400]}],
            "stop_end_face": face("trail", [0, 0, -1], [TX + 180, TY + 15, 340])}

    def diff_thick_check(st, a, b):
        sv = b["boards"]["tstile"]["vol"]
        rv = b["boards"]["trail"]["vol"]
        want_s = 80 * 20 * 400 - 50 * 340 - 1000 / 3 - 18 * 340
        want_r = 200 * 30 * 60 - 50 * 200
        return [
            ok(st, 7),
            only(a, b, {"tstile", "trail"}),
            ("front flush mitred, stepped back edge stays square",
             abs(sv - want_s) < 0.1 and abs(rv - want_r) < 0.1 and len(_mitres(ctx.S.doc)) == 1,
             (round(sv, 2), round(want_s, 2), len(_mitres(ctx.S.doc)))),
        ]

    ctx.step("H730 different thicknesses: stile 20 mm, rail 30 mm (flush front mitred, stepped back square)",
             thick_frame + [t_sf, t_rf, t_sb], diff_thick_check)

    # Rail set back 4 mm from stile front face (rail y=TY+4..TY+20, flush at back y=TY+20).
    setback_frame = FIX + [
        {"id": "h730_ssr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [TX, TY, 0]}, "size": [80, 20]},
        {"id": "h730_ssp", "type": "new_board", "target": {"rect": "h730_ssr"}, "distance": 400, "body": "sstile"},
        {"id": "h730_srr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [TX + 80, TY + 4, 340]}, "size": [200, 16]},
        {"id": "h730_srp", "type": "new_board", "target": {"rect": "h730_srr"}, "distance": 60, "body": "srail"},
    ]
    s_rf = {"id": "h730_srf", "type": "chamfer", "size": 6,
            "targets": [{"body": "srail", "a": [TX + 80, TY + 4, 340], "b": [TX + 280, TY + 4, 340]}],
            "stop_start_face": face("sstile", [1, 0, 0], [TX + 80, TY + 10, 200])}
    s_sf_bad = {"id": "h730_ssf", "type": "chamfer", "size": 6,
                "targets": [{"body": "sstile", "a": [TX + 80, TY, 0], "b": [TX + 80, TY, 400]}],
                "stop_end_face": face("srail", [0, 0, -1], [TX + 180, TY + 12, 340])}
    s_sb = {"id": "h730_ssb", "type": "chamfer", "size": 6,
            "targets": [{"body": "sstile", "a": [TX + 80, TY + 20, 0], "b": [TX + 80, TY + 20, 400]}],
            "stop_end_face": face("srail", [0, 0, -1], [TX + 180, TY + 12, 340])}
    s_rb = {"id": "h730_srb", "type": "chamfer", "size": 6,
            "targets": [{"body": "srail", "a": [TX + 80, TY + 20, 340], "b": [TX + 280, TY + 20, 340]}],
            "stop_start_face": face("sstile", [1, 0, 0], [TX + 80, TY + 10, 200])}
    s.sync(setback_frame + [s_rf, s_sf_bad])
    ctx.check("H730 setback rail: stile front face-tie refused when rail is set back 4 mm",
              s.status()[-1]["status"] == "failed", s.status()[-1])
    s.sync(setback_frame + [s_rf, s_sb, s_rb])
    sv_sb = s.model.world_shape(s.model.body("sstile")).Volume
    ctx.check("H730 setback rail: flush back face mitred, set-back front rail stays square",
              abs(sv_sb - (80 * 20 * 400 - 18 * 340 - 72)) < 0.1 and len(_mitres(s.doc)) == 1,
              (round(sv_sb, 2), len(_mitres(s.doc))))
    # Start flush and mitred, then move rail in Y (+4 set back, -4 proud) and undo.
    with ctx.affects("fstile"):
        s.sync(frame + [stile, rail])
        s.sync(frame + [stile, rail, {"id": "h730_my_back", "type": "move", "targets": ["frail"], "vector": [0, 4, 0]}])
        ctx.check("H730 setback move: moving rail +4 mm in Y reverts mitre to square stop",
                  abs(s.model.body("fstile").Tip.Shape.Volume - 623000) < 0.1 and not _mitres(s.doc))
        s.sync(frame + [stile, rail, {"id": "h730_my_proud", "type": "move", "targets": ["frail"], "vector": [0, -4, 0]}])
        ctx.check("H730 proud move: moving rail -4 mm in Y reverts mitre to square stop",
                  abs(s.model.body("fstile").Tip.Shape.Volume - 623000) < 0.1 and not _mitres(s.doc))
        s.sync(frame + [stile, rail])
        ctx.check("H730 setback undo: undo Y move restores mitre",
                  abs(s.model.body("fstile").Tip.Shape.Volume - (623000 - 1000 / 3)) < 0.1 and len(_mitres(s.doc)) == 1)
    s.sync(FIX)

    # 3. Unpaired stops (only one board face-tied, or opposite sides) must stay square.
    rail_pt = {"id": "h730_rpt", "type": "chamfer", "size": 10,
               "targets": [{"body": "frail", "a": [FX + 80, FY, 340], "b": [FX + 280, FY, 340]}],
               "stop_start": [FX + 80, FY, 340], "stop_end": [FX + 280, FY, 340]}
    stile_pt = {"id": "h730_spt", "type": "chamfer", "size": 10,
                "targets": [{"body": "fstile", "a": [FX + 80, FY, 0], "b": [FX + 80, FY, 400]}],
                "stop_end": [FX + 80, FY, 340]}
    rail_opp = {"id": "h730_ropp", "type": "chamfer", "size": 10,
                "targets": [{"body": "frail", "a": [FX + 80, FY + 20, 340], "b": [FX + 280, FY + 20, 340]}],
                "stop_start_face": face("fstile", [1, 0, 0], [FX + 80, FY + 10, 200])}

    def square_only(st, a, b):
        return [
            ok(st, len(FC_FRAME) + 2),
            only(a, b, {"fstile", "frail"}),
            ("unpaired stop stays square with no mitre",
             abs(b["boards"]["fstile"]["vol"] - 623000) < 0.1 and not _mitres(ctx.S.doc),
             (b["boards"]["fstile"]["vol"], len(_mitres(ctx.S.doc)))),
        ]

    ctx.step("H730 unpaired: stile face-tied + rail point-stopped stays square",
             frame + [stile, rail_pt], square_only)
    ctx.step("H730 unpaired: stile point-stopped + rail face-tied stays square",
             frame + [stile_pt, rail], square_only)
    ctx.step("H730 unpaired: opposite sides (front stile + back rail) stays square",
             frame + [stile, rail_opp], square_only)

    # 4 & 5. Save, close, reopen (G09) + live edits after reopen + plain FreeCAD recompute (G02) + GuiDocument visibility.
    with tempfile.TemporaryDirectory(prefix="h730_save_") as tmp:
        fcstd = os.path.join(tmp, "mitre.FCStd")
        save_ops = FC_FRAME + [stile, dict(rail, size=6)]
        s_save = Session(fcstd, fresh=True)
        try:
            with ctx.not_checking():
                s_save.sync(save_ops)
                v_saved = s_save.model.world_shape(s_save.model.body("fstile")).Volume
                s_save.save(tmp)
        finally:
            s_save.close()
            App.setActiveDocument(s.doc.Name)

        with zipfile.ZipFile(fcstd) as zf:
            gui_xml = ET.fromstring(zf.read("GuiDocument.xml"))
            gui_vis = [vp.get("name") for vp in gui_xml.iter("ViewProvider")
                       if any(p.get("value") == "true" for p in vp.findall("./Properties/Property[@name='Visibility']/Bool"))]
        leaked_vis = [n for n in gui_vis if any(k in n for k in ("MitreProfile", "MitreExtension", "MitreIntersection", "MitreTool", "Extrusion"))]
        ctx.check("H730 save (G09): GuiDocument hides all Mitre helper objects", not leaked_vis, leaked_vis)

        s_open = Session(fcstd)
        try:
            with ctx.not_checking():
                v_open = s_open.model.world_shape(s_open.model.body("fstile")).Volume
                s_open.sync(save_ops + [move])
                v_mv = s_open.model.world_shape(s_open.model.body("fstile")).Volume
                s_open.sync(save_ops)
                v_undo_mv = s_open.model.world_shape(s_open.model.body("fstile")).Volume
                s_open.sync(save_ops + [{"id": "h730_del", "type": "delete", "targets": ["frail"]}])
                v_del = s_open.model.world_shape(s_open.model.body("fstile")).Volume
                s_open.sync(save_ops)
                v_undo_del = s_open.model.world_shape(s_open.model.body("fstile")).Volume
            ctx.check("H730 reopen (G09): mitre reopens identical and stays live for move/delete/undo",
                      abs(v_open - v_saved) < 0.01
                      and abs(v_mv - (640000 - 50 * 300 - 144)) < 0.1
                      and abs(v_undo_mv - v_saved) < 0.01
                      and abs(v_del - 623000) < 0.1
                      and abs(v_undo_del - v_saved) < 0.01,
                      (round(v_saved, 2), round(v_open, 2), round(v_mv, 2), round(v_del, 2), round(v_undo_del, 2)))
        finally:
            s_open.close()
            App.setActiveDocument(s.doc.Name)

        # Plain FreeCAD (separate freecadcmd process, no Napkin imports) recomputes every feature without error (G02).
        plain_py = os.path.join(tmp, "plain_recompute.py")
        with open(plain_py, "w", encoding="utf-8") as fh:
            fh.write(f"""import FreeCAD as App
doc = App.openDocument({fcstd!r})
for o in doc.Objects:
    o.touch()
doc.recompute()
bad = [(o.Name, list(o.State), o.getStatusString()) for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
stile = [o for o in doc.Objects if getattr(o, "BodyId", "") == "fstile"][0]
print("H730_PLAIN", round(stile.Tip.Shape.Volume, 3), len(bad), bad, flush=True)
""")
        proc = subprocess.run(
            ["/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd",
             "-u", os.path.join(tmp, "u.cfg"), "-s", os.path.join(tmp, "s.cfg"), plain_py],
            capture_output=True, text=True, timeout=60,
        )
        plain_lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("H730_PLAIN ")]
        ctx.check("H730 plain FreeCAD (G02): touch+recompute succeeds with 0 errors and exact volume",
                  proc.returncode == 0 and bool(plain_lines) and f" {round(v_saved, 3)} 0 []" in plain_lines[0],
                  (proc.returncode, plain_lines, proc.stderr[-300:]))

    # 6. Undo & redo through every step, including deleting rail and undoing that, then moving rail to prove liveness.
    seq = frame + [stile, rail, move, {"id": "h730_del2", "type": "delete", "targets": ["frail"]}]
    with ctx.affects("fstile", "frail"):
        for n in range(len(frame) + 1, len(seq) + 1):
            s.sync(seq[:n])
        for n in range(len(seq) - 1, len(frame), -1):
            s.sync(seq[:n])
        s.sync(seq)
        s.sync(seq[:-1])
        v_undone = s.model.world_shape(s.model.body("fstile")).Volume
        s.sync(seq[:-1] + [{"id": "h730_mv2", "type": "move", "targets": ["frail"], "vector": [0, 0, -20]}])
        v_live = s.model.world_shape(s.model.body("fstile")).Volume
        ctx.check("H730 undo/redo: full step-by-step cycle through delete rail and undo keeps mitre live",
                  abs(v_undone - (640000 - 50 * 300 - 1000 / 3)) < 0.1
                  and abs(v_live - (640000 - 50 * 280 - 1000 / 3)) < 0.1,
                  (round(v_undone, 2), round(v_live, 2)))
    s.sync(FIX)

    # 7. Exact 3D CSG solid comparison (symmetric difference volume == 0) for equal, mixed, reversed mixed, and mixed fillet+chamfer.
    def _csg_stile(s_kind, s_val, r_kind, r_val):
        box = Part.makeBox(80, 20, 400, App.Vector(FX, FY, 0))
        if s_kind == "chamfer":
            ws = Part.makePolygon([App.Vector(FX + 80, FY, 0), App.Vector(FX + 80 - s_val, FY, 0),
                                   App.Vector(FX + 80, FY + s_val, 0), App.Vector(FX + 80, FY, 0)])
        else:
            c = App.Vector(FX + 80 - s_val, FY + s_val, 0)
            ws = Part.Wire([
                Part.makeLine(App.Vector(FX + 80, FY, 0), App.Vector(FX + 80 - s_val, FY, 0)),
                Part.ArcOfCircle(Part.Circle(c, App.Vector(0, 0, 1), s_val), -math.pi / 2, 0).toShape(),
                Part.makeLine(App.Vector(FX + 80, FY + s_val, 0), App.Vector(FX + 80, FY, 0)),
            ])
        ps = Part.Face(ws).extrude(App.Vector(0, 0, 400))
        if r_kind == "chamfer":
            wr = Part.makePolygon([App.Vector(FX + 80, FY, 340), App.Vector(FX + 80, FY, 340 + r_val),
                                   App.Vector(FX + 80, FY + r_val, 340), App.Vector(FX + 80, FY, 340)])
        else:
            c = App.Vector(FX + 80, FY + r_val, 340 + r_val)
            mid = c + App.Vector(0, -r_val / math.sqrt(2), -r_val / math.sqrt(2))
            wr = Part.Wire([
                Part.makeLine(App.Vector(FX + 80, FY, 340), App.Vector(FX + 80, FY, 340 + r_val)),
                Part.Arc(App.Vector(FX + 80, FY, 340 + r_val), mid, App.Vector(FX + 80, FY + r_val, 340)).toShape(),
                Part.makeLine(App.Vector(FX + 80, FY + r_val, 340), App.Vector(FX + 80, FY, 340)),
            ])
        pr = Part.Face(wr).extrude(App.Vector(-80, 0, 0))
        return box.cut(ps.common(Part.makeBox(80, 20, 340, App.Vector(FX, FY, 0)))).cut(ps.common(pr))

    with ctx.affects("fstile"):
        for tag, sk, sv, rk, rv in (
            ("equal 10+10 chamfer", "chamfer", 10, "chamfer", 10),
            ("mixed 10+6 chamfer", "chamfer", 10, "chamfer", 6),
            ("reversed 6+10 chamfer", "chamfer", 6, "chamfer", 10),
            ("mixed fillet 10 + chamfer 10", "fillet", 10, "chamfer", 10),
        ):
            sop = {"id": "h730_csg_s", "type": sk, ("size" if sk == "chamfer" else "radius"): sv,
                   "targets": stile["targets"], "stop_end_face": stile["stop_end_face"]}
            rop = {"id": "h730_csg_r", "type": rk, ("size" if rk == "chamfer" else "radius"): rv,
                   "targets": rail["targets"], "stop_start_face": rail["stop_start_face"]}
            s.sync(frame + [sop, rop])
            actual = s.model.world_shape(s.model.body("fstile"))
            ref = _csg_stile(sk, sv, rk, rv)
            symdiff = actual.cut(ref).Volume + ref.cut(actual).Volume
            ctx.check(f"H730 exact 3D CSG match: {tag}", symdiff <= 0.05, round(symdiff, 5))
    s.sync(FIX)

    # 8. Native FreeCAD edit of rail chamfer sketch (10 -> 6 mm) live-updates Mitre.
    s.sync(frame + [stile, rail])
    rail_p = next(o for o in s.doc.Objects if getattr(o, "SSStopped", False) and o.SSStopSource == "frail")
    rsk = rail_p.Profile[0]
    p1, p2 = rsk.Geometry[0].EndPoint * 0.6, rsk.Geometry[2].StartPoint * 0.6
    rsk.delGeometries([2, 1, 0])
    pts = [App.Vector(0, 0, 0), p1, p2]
    rsk.addGeometry([Part.LineSegment(pts[i], pts[(i + 1) % 3]) for i in range(3)], False)
    rsk.addConstraint([Sketcher.Constraint("Coincident", i, 2, (i + 1) % 3, 1) for i in range(3)])
    s.doc.recompute()
    ctx.check("H730 native FreeCAD sketch edit (10->6 mm) live-updates Mitre",
              abs(s.model.world_shape(s.model.body("fstile")).Volume - (623000 - 144)) < 0.2,
              round(s.model.world_shape(s.model.body("fstile")).Volume, 2))
    s.sync(FIX)

    # 9. The six failures H730 found, fixed in H729; strict checks (isolated Session so invariant checks stay clean).
    def _run_kf(fn):
        ks = Session(None)
        try:
            with ctx.not_checking():
                return fn(ks)
        finally:
            ks.close()
            App.setActiveDocument(s.doc.Name)

    kf_frame = [
        {"id": "kf_sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [80, 20]},
        {"id": "kf_sp", "type": "new_board", "target": {"rect": "kf_sr"}, "distance": 400, "body": "fstile"},
        {"id": "kf_rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [80, 0, 340]}, "size": [200, 20]},
        {"id": "kf_rp", "type": "new_board", "target": {"rect": "kf_rr"}, "distance": 60, "body": "frail"},
    ]
    kf_sc = {"id": "kf_sc", "type": "chamfer", "size": 10,
             "targets": [{"body": "fstile", "a": [80, 0, 0], "b": [80, 0, 400]}],
             "stop_end_face": face("frail", [0, 0, -1], [180, 10, 340])}
    kf_rc = {"id": "kf_rc", "type": "chamfer", "size": 10,
             "targets": [{"body": "frail", "a": [80, 0, 340], "b": [280, 0, 340]}],
             "stop_start_face": face("fstile", [1, 0, 0], [80, 10, 200])}

    # KF1: Any later feature on stile or rail (push_pull, hole, rail fillet) silently drops tie and deletes Mitre.
    def _kf1(ks):
        base_m = kf_frame + [kf_sc, kf_rc]
        ks.sync(base_m + [{"id": "kf_ext", "type": "push_pull",
                           "target": {"face": face("fstile", [0, 0, 1], [40, 10, 400])}, "distance": 20}])
        m_push = len(_mitres(ks.doc))
        ks.sync(base_m + [{"id": "kf_hl", "type": "hole", "face": face("fstile", [0, -1, 0], [40, 0, 100]),
                           "center": [40, 0, 100], "diameter": 6, "depth_type": "through"}])
        m_hole = len(_mitres(ks.doc))
        ks.sync(base_m + [{"id": "kf_rfl", "type": "fillet", "radius": 3,
                           "targets": [{"body": "frail", "a": [80, 0, 400], "b": [280, 0, 400]}]}])
        m_rfl = len(_mitres(ks.doc))
        return (m_push == 1 and m_hole == 1 and m_rfl == 1), f"mitres after push_stile={m_push}, hole_stile={m_hole}, fillet_rail={m_rfl}"

    ok1, det1 = _run_kf(_kf1)
    _known_failure("H730 KF1: later feature on stile or rail preserves mitre",
                   "_pre_stopped_feature(Tip) returns None once another feature becomes Tip, dropping the partner tie and deleting Mitre",
                   ok1, det1)

    # KF2: Adding a normal Fillet on the stile's outer edge after a mitre fails with Invalid edge link.
    def _kf2(ks):
        ks.sync(kf_frame + [kf_sc, kf_rc, {"id": "kf_fl", "type": "fillet", "radius": 3,
                                           "targets": [{"body": "fstile", "a": [0, 0, 0], "b": [0, 0, 400]}]}])
        st_fl = ks.status()[-1]
        return st_fl["status"] == "ok" and len(_mitres(ks.doc)) == 1, (st_fl.get("status"), st_fl.get("message"), len(_mitres(ks.doc)))

    ok2, det2 = _run_kf(_kf2)
    _known_failure("H730 KF2: normal Fillet on unrelated stile edge after mitre succeeds",
                   "deleting Mitre out from under Fillet without rewiring Fillet.Base causes FeatureDressUp Invalid edge link",
                   ok2, det2)

    # KF3: Fitted rail (type: fit butt to stile) never gets a mitre (stretched or shrunk fit).
    def _kf3(ks):
        def try_fit(init_len):
            ops_f = [
                {"id": "kff_sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [200, 0, 0]}, "size": [80, 20]},
                {"id": "kff_sp", "type": "new_board", "target": {"rect": "kff_sr"}, "distance": 400, "body": "fstile"},
                {"id": "kff_rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 340]}, "size": [init_len, 20]},
                {"id": "kff_rp", "type": "new_board", "target": {"rect": "kff_rr"}, "distance": 60, "body": "frail"},
                {"id": "kff_ft", "type": "fit", "body": "frail", "target_body": "fstile", "axis": 0,
                 "face": {"normal": [-1, 0, 0], "point": [200, 10, 370]}, "fit_mode": 0},
                {"id": "kff_sc", "type": "chamfer", "size": 10,
                 "targets": [{"body": "fstile", "a": [200, 0, 0], "b": [200, 0, 400]}],
                 "stop_end_face": face("frail", [0, 0, -1], [100, 10, 340])},
                {"id": "kff_rc", "type": "chamfer", "size": 10,
                 "targets": [{"body": "frail", "a": [0, 0, 340], "b": [200, 0, 340]}],
                 "stop_end_face": face("fstile", [-1, 0, 0], [200, 10, 200])},
            ]
            ks.sync(ops_f)
            return len(_mitres(ks.doc))
        m_stretch, m_shrink = try_fit(160), try_fit(240)
        return m_stretch == 1 and m_shrink == 1, f"mitres stretched(160->200)={m_stretch}, shrunk(240->200)={m_shrink}"

    ok3, det3 = _run_kf(_kf3)
    _known_failure("H730 KF3: fitted rail (live butt fit to stile) gets mitre",
                   "_resize_stopped_edge overwrites SSStopEdgeLength from un-fitted plane_fit.stock",
                   ok3, det3)

    # KF4: Screw hole on stile before mitre violates T415 (holes last) and breaks Bake in.
    def _kf4(ks):
        ops_h = kf_frame + [
            kf_sc,
            {"id": "kf_h0", "type": "hole", "face": face("fstile", [0, -1, 0], [40, 0, 200]),
             "center": [40, 0, 200], "diameter": 8, "depth_type": "through"},
            kf_rc,
        ]
        ks.sync(ops_h)
        tip_type = ks.model.body("fstile").Tip.TypeId
        ks.sync(ops_h + [{"id": "kf_bk", "type": "bake", "body": "fstile", "of": "kf_h0"}])
        st_bk = ks.status()[-1]
        return tip_type == "PartDesign::Hole" and st_bk["status"] == "ok", f"tip={tip_type}, bake={st_bk.get('status')}({st_bk.get('message','')})"

    ok4, det4 = _run_kf(_kf4)
    _known_failure("H730 KF4: screw hole before mitre stays Tip (T415) and can be baked in",
                   "_make_mitre appends Mitre above Hole without holes_off/holes_on",
                   ok4, det4)

    # KF5: Deleting the rail leaves an orphaned stopped-chamfer Sketch at document top level.
    def _kf5(ks):
        ks.sync(kf_frame + [kf_sc, kf_rc])
        rsk_name = next(o.Name for o in ks.doc.Objects if o.TypeId == "Sketcher::SketchObject"
                        and o.getParentGeoFeatureGroup() is ks.model.body("frail") and "Stopped" in o.Label)
        ks.sync(kf_frame + [kf_sc, kf_rc, {"id": "kf_del", "type": "delete", "targets": ["frail"]}])
        orphan = ks.doc.getObject(rsk_name)
        return orphan is None, f"orphaned {rsk_name} ({orphan.Label})" if orphan else "clean"

    ok5, det5 = _run_kf(_kf5)
    _known_failure("H730 KF5: deleting rail leaves no orphaned stopped-chamfer Sketch",
                   "op_delete runs remove_unneeded before refresh_stopped_edges frees MitreProfile's link to rail's Sketch",
                   ok5, det5)

    # KF6: Linked copy of a rail gets no mitre when the chamfer lives on the source rail.
    def _kf6(ks):
        ops_rc = [
            {"id": "kfc_sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [80, 20]},
            {"id": "kfc_sp", "type": "new_board", "target": {"rect": "kfc_sr"}, "distance": 400, "body": "stile_x"},
            {"id": "kfc_rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [80, 0, 340]}, "size": [200, 20]},
            {"id": "kfc_rp", "type": "new_board", "target": {"rect": "kfc_rr"}, "distance": 60, "body": "rail_1"},
            {"id": "kfc_cp", "type": "move", "targets": ["rail_1"], "vector": [0, 0, -180], "copy": True, "new_ids": ["rail_2"]},
            {"id": "kfc_cs", "type": "chamfer", "size": 10,
             "targets": [{"body": "stile_x", "a": [80, 0, 0], "b": [80, 0, 400]}],
             "stop_end_face": face("rail_2", [0, 0, -1], [180, 10, 160])},
            {"id": "kfc_cr", "type": "chamfer", "size": 10,
             "targets": [{"body": "rail_1", "a": [80, 0, 340], "b": [280, 0, 340]}],
             "stop_start_face": face("stile_x", [1, 0, 0], [80, 10, 200])},
        ]
        ks.sync(ops_rc)
        m_cnt = len(_mitres(ks.doc))
        vx = ks.model.world_shape(ks.model.body("stile_x")).Volume
        return m_cnt == 1 and abs(vx - (640000 - 50 * 160 - 1000 / 3)) < 0.1, f"mitres={m_cnt}, vol={vx:.2f} (want {640000 - 50*160 - 1000/3:.2f})"

    ok6, det6 = _run_kf(_kf6)
    _known_failure("H730 KF6: linked copy of rail gets mitre at stile joint",
                   "_refresh_mitres only indexes pockets by SSStopSource, ignoring linked copies sharing the definition",
                   ok6, det6)

    # ---------------- tangent run (H727, I131) ----------------
    RX, RY = 5200.0, 4200.0         # one board 200 x 100 x 18 with a 15 mm rounded corner at its origin
    ROUND = [
        {"id": "sc_rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [RX, RY, 0]}, "size": [200, 100]},
        {"id": "sc_rp", "type": "new_board", "target": {"rect": "sc_rr"}, "distance": 18, "body": "round"},
        {"id": "sc_rf", "type": "fillet", "radius": 15.0, "targets": [{"body": "round", "a": [RX, RY, 0], "b": [RX, RY, 18]}]},
    ]
    RUN = [
        {"body": "round", "a": [RX + 15, RY, 18], "b": [RX + 200, RY, 18]},
        {"body": "round", "a": [RX + 15, RY, 18], "b": [RX, RY + 15, 18]},       # the rounding's arc (its two ends)
        {"body": "round", "a": [RX, RY + 15, 18], "b": [RX, RY + 100, 18]},
    ]

    def tangent_run(st, a, b):
        before_vol = 200 * 100 * 18.0 - (15 * 15 - math.pi * 15 * 15 / 4.0) * 18.0
        lost = before_vol - b["boards"]["round"]["vol"]
        want = 0.5 * 3 * 3 * ((200 - 15) + (100 - 15) + (15 - 1.0) * math.pi / 2)
        return [
            ok(st, 1),
            only(a, b, {"round"}),
            ("the straight edges and the rounding between them are all chamfered",
             abs(lost - want) <= 20.0, (round(lost, 2), round(want, 2))),
        ]

    ctx.step("chamfer: a tangent run (edge, rounding, edge) in one op",
             FIX + ROUND + [{"id": "sc_tr", "type": "chamfer", "targets": RUN, "size": 3}], tangent_run)
