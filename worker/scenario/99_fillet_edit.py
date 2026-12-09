"""Editing fillets and chamfers afterwards (H393, T321):
1. Properties: PartDesign::Fillet.Radius and PartDesign::Chamfer.Size are editable via property_edit,
   listed in summary.values, update Label, and reject invalid radii leaving the feature intact (G10).
2. Tool re-pick: all-edges updates in place; partial pick splits into two Fillets (shortened edge resolves
   by midpoint); switching Fillet <-> Chamfer replaces the feature cleanly; invalid radius rejects cleanly.
3. Persistence & history: split fillets survive save & reopen; undo of split restores one Fillet; two
   Fillets on one board both stay valid after a later push_pull."""
import os
import tempfile
import object_properties as op_props
from export import fillets_of
from scenario.context import face
from session import Session

requires = ()

X, Y = 4000.0, 4000.0
PLANK = [
    {"id": "fe_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [400, 200]},
    {"id": "fe_p", "type": "new_board", "target": {"rect": "fe_r"}, "distance": 20, "body": "fe"},
]
TOP = [
    ((X, Y, 20), (X + 400, Y, 20)),
    ((X + 400, Y, 20), (X + 400, Y + 200, 20)),
    ((X, Y + 200, 20), (X + 400, Y + 200, 20)),
    ((X, Y, 20), (X, Y + 200, 20)),
]


def _edge(body, a, b):
    return {"body": body, "a": list(a), "b": list(b)}


def _dressups(model, bid):
    dfn = model.definition(model.body(bid))
    return [o for o in dfn.Group if o.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer")]


def run(ctx):
    S = ctx.S
    m = S.model
    top = [_edge("fe", a, b) for a, b in TOP]
    ops = list(ctx.FIX) + PLANK + [{"id": "fe_f1", "type": "fillet", "targets": top, "radius": 4.0}]
    S.sync(ops)

    # 1. Properties: Fillet Radius editable, invalid rejected, Label updated
    snap = op_props.inspect(m, "fe")
    val_sec = [s for s in snap["summary"].get("values", []) if s["title"] == "Fillet"]
    fil_obj = next((o for o in snap["objects"] if o["type"] == "PartDesign::Fillet"), None)
    rad_field = next((f for f in fil_obj["fields"] if f["path"] == "Radius"), None) if fil_obj else None
    ctx.check("H393: Properties lists Fillet in values and editable native Radius",
              len(val_sec) == 1 and rad_field is not None and rad_field["editable"] and rad_field["kind"] == "length",
              (val_sec, rad_field))

    ops.append({"id": "fe_pe1", "type": "property_edit", "body": "fe", "object": fil_obj["name"],
                "property": "Radius", "mode": "value", "value": "6 mm",
                "expected": {"value": rad_field["value"], "expression": rad_field["expression"]}})
    S.sync(ops)
    f_obj = S.doc.getObject(fil_obj["name"])
    ctx.check("H393: Properties property_edit updates Fillet Radius 4 -> 6 mm and Label",
              abs(f_obj.Radius.Value - 6.0) < 1e-6 and f_obj.Label == "Fillet 6 mm" and f_obj.isValid(),
              (f_obj.Radius, f_obj.Label))

    snap2 = op_props.inspect(m, "fe")
    fil_obj2 = next(o for o in snap2["objects"] if o["type"] == "PartDesign::Fillet")
    rad_field2 = next(f for f in fil_obj2["fields"] if f["path"] == "Radius")
    ops_bad = ops + [{"id": "fe_pe_bad", "type": "property_edit", "body": "fe", "object": fil_obj2["name"],
                      "property": "Radius", "mode": "value", "value": "50 mm",
                      "expected": {"value": rad_field2["value"], "expression": rad_field2["expression"]}}]
    S.sync(ops_bad)
    st_bad = {e["id"]: e for e in S.status()}
    ctx.check("H393: Properties invalid Fillet Radius rejected and old 6 mm kept",
              st_bad.get("fe_pe_bad", {}).get("status") == "failed"
              and abs(S.doc.getObject(fil_obj2["name"]).Radius.Value - 6.0) < 1e-6
              and S.doc.getObject(fil_obj2["name"]).isValid(),
              (st_bad.get("fe_pe_bad"), S.doc.getObject(fil_obj2["name"]).Radius))
    S.sync(ops)

    # 2. All-edges re-pick updates same Fillet in place (6 -> 4 mm)
    ops.append({"id": "fe_all", "type": "fillet", "targets": top, "radius": 4.0})
    S.sync(ops)
    ds = _dressups(m, "fe")
    ctx.check("H393: re-picking all 4 edges updates Fillet in place to 4 mm",
              len(ds) == 1 and abs(ds[0].Radius.Value - 4.0) < 1e-6 and ds[0].isValid(),
              [(d.Name, d.Radius.Value) for d in ds])

    # 3. Split 1 corner (front edge) out to 8 mm; check fillets_of export
    split_op = {"id": "fe_split", "type": "fillet", "targets": [top[0]], "radius": 8.0}
    ops.append(split_op)
    S.sync(ops)
    ds = _dressups(m, "fe")
    ctx.check("H393: splitting front edge to 8 mm makes two Fillets (4 mm x3, 8 mm x1)",
              len(ds) == 2
              and abs(ds[0].Radius.Value - 4.0) < 1e-6 and len(ds[0].Base[1]) == 3
              and abs(ds[1].Radius.Value - 8.0) < 1e-6 and len(ds[1].Base[1]) == 1
              and all(d.isValid() for d in ds),
              [(d.Name, d.Radius.Value, len(d.Base[1]), d.isValid()) for d in ds])
    exported = fillets_of(m, m.body("fe"))
    ctx.check("H393: fillets_of exports 4 live edges (three 4 mm, one 8 mm)",
              sorted(round(e["radius"], 1) for e in exported) == [4.0, 4.0, 4.0, 8.0],
              exported)

    # 4. Invalid radius on split/edit rejects and leaves both Fillets intact (G10)
    S.sync(ops + [{"id": "fe_rej", "type": "fillet", "targets": [top[0]], "radius": 30.0}])
    st_rej = {e["id"]: e for e in S.status()}
    ds_rej = _dressups(m, "fe")
    ctx.check("H393: invalid 30 mm re-fillet rejects and leaves 8 mm Fillet intact",
              st_rej.get("fe_rej", {}).get("status") == "failed"
              and len(ds_rej) == 2 and abs(ds_rej[1].Radius.Value - 8.0) < 1e-6
              and all(d.isValid() for d in ds_rej),
              (st_rej.get("fe_rej"), [(d.Name, d.Radius.Value) for d in ds_rej]))
    S.sync(ops)

    # 5. Undo of split restores one Fillet with all 4 edges at 4 mm
    ops.pop()
    S.sync(ops)
    ds_undo = _dressups(m, "fe")
    ctx.check("H393: undo of split restores one Fillet with 4 edges at 4 mm",
              len(ds_undo) == 1 and abs(ds_undo[0].Radius.Value - 4.0) < 1e-6 and len(ds_undo[0].Base[1]) == 4,
              [(d.Name, d.Radius.Value, len(d.Base[1])) for d in ds_undo])

    # Redo split for save/reopen, switch Fillet->Chamfer, and push_pull checks
    ops.append(split_op)
    S.sync(ops)

    # 6. Save and reopen preserves split fillets cleanly
    vol_before = m.body("fe").Shape.Volume
    with tempfile.TemporaryDirectory() as td:
        saved = os.path.join(td, "split_fillet.FCStd")
        s_tmp = Session(saved)
        s_tmp.sync(ops)
        s_tmp.save()
        s_tmp.close()
        reopened = Session(saved)
        reopened.sync(ops)
        ds_re = _dressups(reopened.model, "fe")
        ctx.check("H393: split fillet survives save and reopen",
                  len(ds_re) == 2
                  and abs(ds_re[0].Radius.Value - 4.0) < 1e-6
                  and abs(ds_re[1].Radius.Value - 8.0) < 1e-6
                  and all(d.isValid() for d in ds_re)
                  and abs(reopened.model.body("fe").Shape.Volume - vol_before) < 1e-3,
                  [(d.Name, d.Radius.Value, d.isValid()) for d in ds_re])
        reopened.close()

    # 7. Two Fillets both stay valid after pushing the board's top face +10 mm
    pp_op = {"id": "fe_pp", "type": "push_pull",
             "target": {"face": face("fe", [0, 0, 1], [X + 200, Y + 100, 20])}, "distance": 10.0}
    S.sync(ops + [pp_op])
    ds_pp = _dressups(m, "fe")
    ctx.check("H393: two Fillets stay valid after push_pull +10 mm",
              len(ds_pp) == 2
              and all(d.TypeId == "PartDesign::Fillet" and d.isValid() for d in ds_pp)
              and abs(m.body("fe").Shape.BoundBox.ZMax - 30.0) < 1e-3,
              [(d.Name, d.isValid()) for d in ds_pp])
    S.sync(ops)

    # 8. Switch all 4 top edges (across two Fillets) to a 5 mm Chamfer
    ops.append({"id": "fe_ch", "type": "chamfer", "targets": top, "size": 5.0})
    S.sync(ops)
    ds_ch = _dressups(m, "fe")
    ctx.check("H393: switching two Fillets to 5 mm Chamfer replaces them with one Chamfer",
              len(ds_ch) == 1
              and ds_ch[0].TypeId == "PartDesign::Chamfer"
              and abs(ds_ch[0].Size.Value - 5.0) < 1e-6
              and len(ds_ch[0].Base[1]) == 4
              and ds_ch[0].isValid(),
              [(d.Name, d.TypeId, d.isValid()) for d in ds_ch])

    # 9. Properties Size edit on Chamfer (5 -> 6 mm)
    snap_c = op_props.inspect(m, "fe")
    chm_obj = next(o for o in snap_c["objects"] if o["type"] == "PartDesign::Chamfer")
    sz_field = next(f for f in chm_obj["fields"] if f["path"] == "Size")
    ops.append({"id": "fe_pe_ch", "type": "property_edit", "body": "fe", "object": chm_obj["name"],
                "property": "Size", "mode": "value", "value": "6 mm",
                "expected": {"value": sz_field["value"], "expression": sz_field["expression"]}})
    S.sync(ops)
    c_obj = S.doc.getObject(chm_obj["name"])
    ctx.check("H393: Properties property_edit updates Chamfer Size 5 -> 6 mm and Label",
              abs(c_obj.Size.Value - 6.0) < 1e-6 and c_obj.Label == "Chamfer 6 mm" and c_obj.isValid(),
              (c_obj.Size, c_obj.Label))

    # 10. Switch Chamfer back to 4 mm Fillet
    ops.append({"id": "fe_back", "type": "fillet", "targets": top, "radius": 4.0})
    S.sync(ops)
    ds_back = _dressups(m, "fe")
    ctx.check("H393: switching Chamfer back to 4 mm Fillet replaces Chamfer with Fillet",
              len(ds_back) == 1 and ds_back[0].TypeId == "PartDesign::Fillet"
              and abs(ds_back[0].Radius.Value - 4.0) < 1e-6 and ds_back[0].isValid(),
              [(d.Name, d.TypeId, d.isValid()) for d in ds_back])

    # Restore clean fixture state
    S.sync(ctx.FIX)
