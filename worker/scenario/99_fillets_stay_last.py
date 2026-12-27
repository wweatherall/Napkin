"""Push/Pull before fillets so dress-ups stay last (H394, T322):
1. push_pull (+X face) on a filleted board inserts its Pad before the Fillet (Fillet stays Tip, full rounding).
2. resize_stock on a filleted board resizes the base stock Pad directly while keeping the Fillet as Tip.
3. Pocket cut and to_face cut go in before the Fillet; Fillet stays Tip.
4. A pocket removing one filleted edge drops that edge with an ok status note naming it (not a rejection).
5. Stacked dress-ups (Fillet + Chamfer + profile_cut) all stay on top after a push.
6. A push that makes a surviving Fillet no longer fit rejects with a clear reason and leaves nothing behind (G10).
7. Pushing a chamfered face directly is rejected cleanly.
8. Undo restores the exact earlier feature order and solid volume.
9. Reopening a pre-H394 old-order file (Pad -> Fillet -> PushPad, Tip = PushPad) preserves its saved order (P42)."""
import os
import FreeCAD as App
import Part
from scenario.context import face
from session import Session

requires = ()

X, Y = 4500.0, 4500.0
BOARD = [
    {"id": "fl_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [100, 60]},
    {"id": "fl_p", "type": "new_board", "target": {"rect": "fl_r"}, "distance": 20, "body": "fl"},
]
TOP = [
    ((X, Y, 20), (X + 100, Y, 20)),
    ((X + 100, Y, 20), (X + 100, Y + 60, 20)),
    ((X, Y + 60, 20), (X + 100, Y + 60, 20)),
    ((X, Y, 20), (X, Y + 60, 20)),
]


def _edge(body, a, b):
    return {"body": body, "a": list(a), "b": list(b)}


def _group_types(model, bid):
    dfn = model.definition(model.body(bid))
    return [o.TypeId for o in dfn.Group if o.TypeId != "Sketcher::SketchObject"]


def run(ctx):
    S = ctx.S
    m = S.model
    top = [_edge("fl", a, b) for a, b in TOP]
    base_ops = list(ctx.FIX) + BOARD + [{"id": "fl_f1", "type": "fillet", "targets": top, "radius": 4.0}]
    ops = list(base_ops)
    S.sync(ops)
    vol_before = m.world_shape(m.body("fl")).Volume
    group_before = [o.Name for o in m.definition(m.body("fl")).Group]
    tip_before = m.definition(m.body("fl")).Tip.Name

    # 1. push_pull on +X face goes in before Fillet; Fillet stays Tip with full 120x60x20 rounding
    ops.append({
        "id": "fl_push1", "type": "push_pull",
        "target": {"face": face("fl", (1, 0, 0), (X + 100, Y + 30, 8))},
        "distance": 20.0,
    })
    S.sync(ops)
    dfn = m.definition(m.body("fl"))
    bb = m.world_shape(m.body("fl")).BoundBox
    types = _group_types(m, "fl")
    ctx.check("H394: push_pull on +X face inserts Pad before Fillet and keeps Fillet as Tip",
              dfn.Tip.TypeId == "PartDesign::Fillet"
              and types == ["PartDesign::Pad", "PartDesign::Pad", "PartDesign::Fillet"]
              and len(dfn.Tip.Base[1]) == 4
              and abs(bb.XLength - 120.0) < 0.05 and abs(bb.ZLength - 20.0) < 0.05
              and m.world_shape(m.body("fl")).Volume > vol_before + 23000.0,
              (types, dfn.Tip.Name, len(dfn.Tip.Base[1]), bb.XLength, m.world_shape(m.body("fl")).Volume))

    # 2. Undo restores exact earlier order and volume
    ops.pop()
    S.sync(ops)
    dfn = m.definition(m.body("fl"))
    ctx.check("H394: undo of push_pull restores earlier Group order, Tip, and volume",
              [o.Name for o in dfn.Group] == group_before
              and dfn.Tip.Name == tip_before
              and abs(m.world_shape(m.body("fl")).Volume - vol_before) < 1e-3,
              ([o.Name for o in dfn.Group], dfn.Tip.Name, m.world_shape(m.body("fl")).Volume))

    # 3. resize_stock on filleted board resizes base Pad directly while keeping Fillet as Tip
    ops.append({
        "id": "fl_rs1", "type": "resize_stock",
        "target": {"face": face("fl", (0, 0, 1), (X + 50, Y + 30, 20))},
        "distance": 10.0,
    })
    S.sync(ops)
    dfn = m.definition(m.body("fl"))
    bb = m.world_shape(m.body("fl")).BoundBox
    types = _group_types(m, "fl")
    ctx.check("H394: resize_stock resizes base Pad directly and keeps Fillet as Tip (Z=30)",
              dfn.Tip.TypeId == "PartDesign::Fillet"
              and types == ["PartDesign::Pad", "PartDesign::Fillet"]
              and abs(bb.ZLength - 30.0) < 0.05
              and abs(m.world_shape(m.body("fl")).Volume - (vol_before + 60000.0)) < 1.0,
              (types, bb.ZLength, m.world_shape(m.body("fl")).Volume))
    ops.pop()
    S.sync(ops)

    # 4. Pocket cut + to_face cut go in before Fillet
    ops.extend([
        {"id": "fl_r1", "type": "rect",
         "plane": {"on": face("fl", (0, 0, 1), (X + 50, Y + 30, 20))},
         "corner": [-30, -10], "size": [20, 20]},
        {"id": "fl_cut1", "type": "push_pull", "target": {"rect": "fl_r1"}, "distance": -8.0},
        {"id": "fl_r2", "type": "rect",
         "plane": {"on": face("fl", (0, 0, 1), (X + 50, Y + 30, 20))},
         "corner": [5, -10], "size": [20, 20]},
        {"id": "fl_cut2", "type": "push_pull", "target": {"rect": "fl_r2"}, "distance": -8.0,
         "to_face": {"normal": [0, 0, 1], "point": [X + 30, Y + 30, 12]}},
    ])
    S.sync(ops)
    dfn = m.definition(m.body("fl"))
    types = _group_types(m, "fl")
    ctx.check("H394: pocket and to_face cut go in before Fillet; Fillet stays Tip",
              dfn.Tip.TypeId == "PartDesign::Fillet"
              and types[-1] == "PartDesign::Fillet"
              and types.count("PartDesign::Pocket") >= 2
              and dfn.Tip.isValid(),
              (types, dfn.Tip.Name, dfn.Tip.isValid()))
    ops = list(base_ops)
    S.sync(ops)

    # 5. Pocket removing one filleted edge drops that edge with an ok status note naming it
    ops.extend([
        {"id": "fl_rm_r", "type": "rect",
         "plane": {"on": face("fl", (0, 0, 1), (X + 50, Y + 30, 20))},
         "corner": [30, -30], "size": [20, 60]},
        {"id": "fl_rm_cut", "type": "push_pull", "target": {"rect": "fl_rm_r"}, "distance": -20.0},
    ])
    S.sync(ops)
    st = {e["id"]: e for e in S.status()}
    dfn = m.definition(m.body("fl"))
    note = st.get("fl_rm_cut", {}).get("message", "")
    ctx.check("H394: pocket removing one filleted edge succeeds with status note and keeps 3 edges",
              st.get("fl_rm_cut", {}).get("status") == "ok"
              and "dropped" in note.lower() and "round edges" in note.lower()
              and dfn.Tip.TypeId == "PartDesign::Fillet"
              and len(dfn.Tip.Base[1]) == 3 and dfn.Tip.isValid(),
              (st.get("fl_rm_cut"), len(dfn.Tip.Base[1]) if dfn.Tip.TypeId == "PartDesign::Fillet" else None))
    ops = list(base_ops)
    S.sync(ops)

    # 6. Push making Fillet no longer fit (thinning board from 20 mm to 3 mm with R=4) rejects cleanly (G10)
    bad_ops = ops + [{
        "id": "fl_thin", "type": "push_pull",
        "target": {"face": face("fl", (0, 0, -1), (X + 50, Y + 30, 0))},
        "distance": -17.0,
    }]
    S.sync(bad_ops)
    st_bad = {e["id"]: e for e in S.status()}
    dfn = m.definition(m.body("fl"))
    ctx.check("H394: push making Fillet too big rejects with reason and leaves board intact (G10)",
              st_bad.get("fl_thin", {}).get("status") == "failed"
              and bool(st_bad.get("fl_thin", {}).get("message"))
              and [o.Name for o in dfn.Group] == group_before
              and abs(m.world_shape(m.body("fl")).Volume - vol_before) < 1e-3,
              (st_bad.get("fl_thin"), [o.Name for o in dfn.Group], m.world_shape(m.body("fl")).Volume))
    S.sync(ops)

    # 7. Stacked dress-ups (Fillet + Chamfer + profile_cut) stay last after a push; pushing chamfer face rejects
    X2, Y2 = 4800.0, 4500.0
    ops2 = list(ctx.FIX) + [
        {"id": "fl2_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X2, Y2, 0]}, "size": [100, 60]},
        {"id": "fl2_p", "type": "new_board", "target": {"rect": "fl2_r"}, "distance": 20, "body": "fl2"},
        {"id": "fl2_f", "type": "fillet",
         "targets": [_edge("fl2", (X2, Y2, 20), (X2 + 100, Y2, 20))], "radius": 3.0},
        {"id": "fl2_c", "type": "chamfer",
         "targets": [_edge("fl2", (X2, Y2 + 60, 20), (X2 + 100, Y2 + 60, 20))], "size": 3.0},
        {"id": "fl2_pr", "type": "profile_cut",
         "face": face("fl2", (0, 0, 1), (X2 + 50, Y2 + 30, 20)),
         "targets": [_edge("fl2", (X2 + 100, Y2 + 3, 20), (X2 + 100, Y2 + 57, 20))],
         "profile": {"name": "cove"}, "size": 3.0},
    ]
    S.sync(ops2)
    # Pushing the 45-deg chamfer face directly is rejected
    chamfer_bad = ops2 + [{
        "id": "fl2_ch_push", "type": "push_pull",
        "target": {"face": face("fl2", (0, 0.707107, 0.707107), (X2 + 50, Y2 + 58.5, 18.5))},
        "distance": 5.0,
    }]
    S.sync(chamfer_bad)
    st_ch = {e["id"]: e for e in S.status()}
    ctx.check("H394: pushing a chamfered face directly is rejected",
              st_ch.get("fl2_ch_push", {}).get("status") == "failed",
              st_ch.get("fl2_ch_push"))
    S.sync(ops2)

    # Pushing +X face by +20 mm keeps Fillet -> Chamfer -> ProfilePipe all valid on top
    ops2.append({
        "id": "fl2_push", "type": "push_pull",
        "target": {"face": face("fl2", (1, 0, 0), (X2 + 100, Y2 + 30, 8))},
        "distance": 20.0,
    })
    S.sync(ops2)
    dfn2 = m.definition(m.body("fl2"))
    types2 = _group_types(m, "fl2")
    bb2 = m.world_shape(m.body("fl2")).BoundBox
    ctx.check("H394: stacked Fillet + Chamfer + profile_cut all stay on top after +X push",
              types2 == ["PartDesign::Pad", "PartDesign::Pad", "PartDesign::Fillet",
                         "PartDesign::Chamfer", "PartDesign::SubtractivePipe"]
              and dfn2.Tip.TypeId == "PartDesign::SubtractivePipe"
              and dfn2.Tip.isValid() and abs(bb2.XLength - 120.0) < 0.05,
              (types2, dfn2.Tip.Name, dfn2.Tip.isValid(), bb2.XLength))

    # 8. Reopening a pre-H394 old-order file (Pad -> Fillet -> PushPad, Tip = PushPad) preserves its order (P42)
    old_path = os.path.join(ctx.TESTDIR, "old-fillet-order.FCStd")
    old_s = Session(old_path, fresh=True)
    try:
        old_s.sync([
            {"id": "o_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 60]},
            {"id": "o_p", "type": "new_board", "target": {"rect": "o_r"}, "distance": 20, "body": "b1"},
            {"id": "o_f", "type": "fillet",
             "targets": [_edge("b1", (0, 0, 20), (100, 0, 20))], "radius": 4.0},
        ])
        # Manually append a Pad AFTER Fillet (how pre-H394 files were saved) and save
        body = old_s.model.body("b1")
        sk = old_s.model.pd_rect_sketch(body, App.Vector(20, 20, 20), App.Vector(20, 0, 0), App.Vector(0, 20, 0), "Old push")
        old_pad = old_s.model.pd_pad(body, sk, 10.0, "Old push", oid="o_old_push")
        old_s.doc.recompute()
        old_s.dirty = True
        old_s.save()
        saved_types = _group_types(old_s.model, "b1")
        saved_tip = body.Tip.Name
    finally:
        old_s.close()

    reopened = Session(old_path)
    try:
        re_body = reopened.model.body("b1")
        re_types = _group_types(reopened.model, "b1")
        ctx.check("H394: reopening an old-order file (Pad -> Fillet -> Pad) preserves its saved order (P42)",
                  re_types == saved_types == ["PartDesign::Pad", "PartDesign::Fillet", "PartDesign::Pad"]
                  and re_body.Tip.Name == saved_tip and re_body.Tip.isValid(),
                  (re_types, saved_types, re_body.Tip.Name, saved_tip))
    finally:
        reopened.close()
