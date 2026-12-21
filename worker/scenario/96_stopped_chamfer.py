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

    # Frame corner (two boards): stile runs past rail bottom face z=340; rail butts at x=FX+80. Square stops.
    FX, FY = 5100.0, 4200.0
    FC_FRAME = [
        {"id": "sc_fsr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [FX, FY, 0]}, "size": [80, 20]},
        {"id": "sc_fsp", "type": "new_board", "target": {"rect": "sc_fsr"}, "distance": 400, "body": "fstile"},
        {"id": "sc_frr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [FX + 80, FY, 340]}, "size": [200, 20]},
        {"id": "sc_frp", "type": "new_board", "target": {"rect": "sc_frr"}, "distance": 60, "body": "frail"},
    ]

    def frame_corner_square(st, a, b):
        stile_lost = 80 * 20 * 400.0 - b["boards"]["fstile"]["vol"]
        rail_lost = 200 * 20 * 60.0 - b["boards"]["frail"]["vol"]
        return [
            ok(st, len(FC_FRAME) + 2),
            only(a, b, {"fstile", "frail"}),
            ("stile stopped chamfer (square stop at rail bottom z=340)",
             abs(stile_lost - 0.5 * 10 * 10 * 340.0) <= 0.1, round(stile_lost, 3)),
            ("rail stopped chamfer (square stop at stile face x=80)",
             abs(rail_lost - 0.5 * 10 * 10 * 200.0) <= 0.1, round(rail_lost, 3)),
        ]

    ctx.step("stopped chamfer: frame corner (two boards, square stops)",
             FIX + FC_FRAME + [
                 {"id": "sc_fc1", "type": "chamfer", "size": 10,
                  "targets": [{"body": "fstile", "a": [FX + 80, FY, 0], "b": [FX + 80, FY, 400]}],
                  "stop_end_face": face("frail", [0, 0, -1], [FX + 180, FY + 10, 340])},
                 {"id": "sc_fc2", "type": "chamfer", "size": 10,
                  "targets": [{"body": "frail", "a": [FX + 80, FY, 340], "b": [FX + 280, FY, 340]}],
                  "stop_start_face": face("fstile", [1, 0, 0], [FX + 80, FY + 10, 200])},
             ], frame_corner_square)
