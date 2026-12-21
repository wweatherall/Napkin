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
