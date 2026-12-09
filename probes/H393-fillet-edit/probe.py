"""H393 probe: PartDesign::Fillet vs Part::Fillet, property_edit, split, switch, undo, push after two fillets."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "worker"))

import FreeCAD as App
import Part
from session import Session
import object_properties as op_props


def run():
    print("=== 1. PartDesign::Fillet & PartDesign::Chamfer properties vs Part::Fillet ===")
    doc = App.newDocument("Probe1")
    body = doc.addObject("PartDesign::Body", "Body")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    box.Length, box.Width, box.Height = 200, 100, 20
    body.addObject(box)
    doc.recompute()

    fil = body.newObject("PartDesign::Fillet", "Fillet")
    fil.Base = (box, ["Edge1", "Edge2", "Edge3", "Edge4"])
    fil.Radius = 4.0
    doc.recompute()
    print("PartDesign::Fillet props:", [(p, fil.getTypeIdOfProperty(p)) for p in ("Base", "Radius", "UseAllEdges", "Refine")])
    print("PartDesign::Fillet Base:", fil.Base, "Radius:", fil.Radius)

    chm = body.newObject("PartDesign::Chamfer", "Chamfer")
    chm.Base = (fil, ["Edge5"])
    chm.ChamferType = "Equal distance"
    chm.Size = 3.0
    doc.recompute()
    print("PartDesign::Chamfer props:", [(p, chm.getTypeIdOfProperty(p)) for p in ("Base", "ChamferType", "Size", "Size2", "Angle", "FlipDirection")])

    # Try Part::Fillet inside PartDesign::Body
    pf = doc.addObject("Part::Fillet", "PartFillet")
    print("Part::Fillet Edges prop type:", pf.getTypeIdOfProperty("Edges"))
    try:
        body.addObject(pf)
        print("Part::Fillet inside Body: ALLOWED (unexpected)")
    except Exception as e:
        print("Part::Fillet inside Body: REFUSED ->", type(e).__name__, e)
    App.closeDocument(doc.Name)

    print("\n=== 2. Properties panel inspect() and property_edit on Fillet & Chamfer ===")
    scratch = os.path.join(ROOT, "scratch", "h393_probe")
    os.makedirs(scratch, exist_ok=True)
    for fn in os.listdir(scratch):
        os.remove(os.path.join(scratch, fn))
    s = Session(os.path.join(scratch, "p1.FCStd"))
    ops = [
        {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
        {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
        {"id": "fl1", "type": "fillet", "radius": 4.0, "targets": [
            {"body": "b1", "a": [0, 0, 20], "b": [200, 0, 20]},
            {"body": "b1", "a": [0, 100, 20], "b": [200, 100, 20]},
        ]},
    ]
    print("sync 1:", s.sync(ops))
    snap = op_props.inspect(s.model, "b1")
    print("summary.values sections:", [(sec["key"], sec["title"], [f["label"] for f in sec["fields"]]) for sec in snap["summary"].get("values", [])])
    print("native objects:", [(o["name"], o["type"]) for o in snap["objects"]])
    fil_obj = next((o for o in snap["objects"] if o["type"] == "PartDesign::Fillet"), None)
    if fil_obj:
        rad_field = next((f for f in fil_obj["fields"] if f["path"] == "Radius"), None)
        print("native Fillet Radius field:", rad_field)
        ops.append({"id": "pe1", "type": "property_edit", "body": "b1", "object": fil_obj["name"],
                    "property": "Radius", "mode": "value", "value": "6 mm",
                    "expected": {"value": rad_field["value"], "expression": rad_field["expression"]}})
        print("sync pe1 (6 mm):", s.sync(ops))
        f_fc = s.doc.getObject(fil_obj["name"])
        print("after property_edit 6 mm: Radius=", f_fc.Radius, "Label=", f_fc.Label, "valid=", f_fc.isValid(), "vol=", round(s.model.body("b1").Shape.Volume, 2))
        snap2 = op_props.inspect(s.model, "b1")
        fil_obj2 = next(o for o in snap2["objects"] if o["type"] == "PartDesign::Fillet")
        rad_field2 = next(f for f in fil_obj2["fields"] if f["path"] == "Radius")
        ops_bad = ops + [{"id": "pe2", "type": "property_edit", "body": "b1", "object": fil_obj2["name"],
                          "property": "Radius", "mode": "value", "value": "50 mm",
                          "expected": {"value": rad_field2["value"], "expression": rad_field2["expression"]}}]
        res_bad = s.sync(ops_bad)
        print("sync pe2 (50 mm):", res_bad)
        print("after property_edit 50 mm: Radius=", f_fc.Radius, "valid=", f_fc.isValid(), "Shape.isNull=", f_fc.Shape.isNull())

    # Check Chamfer native fields
    s2 = Session(os.path.join(scratch, "p2.FCStd"))
    ops2 = [
        {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
        {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
        {"id": "ch1", "type": "chamfer", "size": 4.0, "targets": [
            {"body": "b1", "a": [0, 0, 20], "b": [200, 0, 20]},
        ]},
    ]
    s2.sync(ops2)
    snap_c = op_props.inspect(s2.model, "b1")
    chm_obj = next((o for o in snap_c["objects"] if o["type"] == "PartDesign::Chamfer"), None)
    if chm_obj:
        print("native Chamfer key fields:", [(f["path"], f["value"], f["editable"]) for f in chm_obj["fields"] if f["path"] in ("Size", "Size2", "Angle", "ChamferType", "FlipDirection")])
        sz_field = next(f for f in chm_obj["fields"] if f["path"] == "Size")
        ops2.append({"id": "pe_c1", "type": "property_edit", "body": "b1", "object": chm_obj["name"],
                     "property": "Size", "mode": "value", "value": "6 mm",
                     "expected": {"value": sz_field["value"], "expression": sz_field["expression"]}})
        print("sync pe_c1 (Chamfer Size 6 mm):", s2.sync(ops2))
        c_fc = s2.doc.getObject(chm_obj["name"])
        print("after Chamfer property_edit 6 mm: Size=", c_fc.Size, "Label=", c_fc.Label, "valid=", c_fc.isValid())

    print("\n=== 3. Two Fillets on one board + Push/Pull + Undo of split ===")
    s3 = Session(os.path.join(scratch, "p3.FCStd"))
    ops3 = [
        {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
        {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
        {"id": "fl1", "type": "fillet", "radius": 4.0, "targets": [
            {"body": "b1", "a": [0, 0, 20], "b": [200, 0, 20]},
            {"body": "b1", "a": [0, 100, 20], "b": [200, 100, 20]},
        ]},
    ]
    s3.sync(ops3)
    body3 = s3.model.body("b1")
    f1 = [o for o in body3.Group if o.TypeId == "PartDesign::Fillet"][0]
    print("Before split: f1.Base=", f1.Base, "Radius=", f1.Radius, "vol=", round(body3.Shape.Volume, 2))
    # Simulate split inside one undo transaction
    s3.doc.openTransaction("split")
    base_obj, base_edges = f1.Base
    moved = base_edges[0]
    kept = base_edges[1:]
    f1.Base = (base_obj, kept)
    s3.doc.recompute()
    moved_in_f1 = s3.model.fillet_edges(f1.Shape, [{"body": "b1", "a": [0, 0, 20], "b": [200, 0, 20]}], s3.model.edit_frame(body3)[1])
    f2 = body3.newObject("PartDesign::Fillet", "Fillet")
    f2.Base = (f1, moved_in_f1)
    f2.Radius = 8.0
    s3.model.set_tip(body3, f2)
    s3.doc.recompute()
    s3.doc.commitTransaction()
    print("After split: f1.Base=", f1.Base, "f1.R=", f1.Radius, "f2.Base=", f2.Base, "f2.R=", f2.Radius,
          "valid=", f1.isValid() and f2.isValid(), "vol=", round(body3.Shape.Volume, 2))

    # Undo the split
    s3.doc.undo()
    s3.doc.recompute()
    fs_after_undo = [o for o in body3.Group if o.TypeId == "PartDesign::Fillet"]
    print("After undo of split: count=", len(fs_after_undo), "Base=", fs_after_undo[0].Base,
          "R=", fs_after_undo[0].Radius, "Tip=", body3.Tip.Name, "vol=", round(body3.Shape.Volume, 2))

    # Redo split and push the top face
    s3.doc.redo()
    s3.doc.recompute()
    s3.model.apply({"id": "pp1", "type": "push_pull", "target": {"face": {"body": "b1", "normal": [0, 0, 1], "point": [100, 50, 20]}}, "distance": 10.0})
    fs_after_push = [o for o in body3.Group if o.TypeId == "PartDesign::Fillet"]
    print("After push_pull +10 on top face: fillets=", [(f.Name, f.Radius.Value, f.isValid()) for f in fs_after_push],
          "Tip=", body3.Tip.Name, "BBox Z=", round(body3.Shape.BoundBox.ZMax, 2))

    print("\n=== 4. Split 1 edge out of a 4-edge top-face fillet + switch Fillet->Chamfer + undo ===")
    s4 = Session(os.path.join(scratch, "p4.FCStd"))
    top4 = [
        {"body": "b1", "a": [0, 0, 20], "b": [200, 0, 20]},
        {"body": "b1", "a": [200, 0, 20], "b": [200, 100, 20]},
        {"body": "b1", "a": [0, 100, 20], "b": [200, 100, 20]},
        {"body": "b1", "a": [0, 0, 20], "b": [0, 100, 20]},
    ]
    s4.sync([
        {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
        {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
        {"id": "fl1", "type": "fillet", "radius": 4.0, "targets": top4},
    ])
    body4 = s4.model.body("b1")
    f4 = [o for o in body4.Group if o.TypeId == "PartDesign::Fillet"][0]
    print("4-edge fillet Base:", f4.Base)
    # Remove front edge ([0,0,20]->[200,0,20]) from f4
    s4.doc.openTransaction("split4")
    base_obj, old_edges = f4.Base
    # Find which edge in base_obj is front
    front_name = s4.model.fillet_edges(base_obj.Shape, [top4[0]], s4.model.edit_frame(body4)[1])[0]
    kept = [e for e in old_edges if e != front_name]
    f4.Base = (base_obj, kept)
    s4.doc.recompute()
    # Check if fillet_edges fails on shortened front edge, while chamfer_by_middle succeeds
    try:
        s4.model.fillet_edges(f4.Shape, [top4[0]], s4.model.edit_frame(body4)[1])
        print("fillet_edges on shortened front: SUCCEEDED")
    except Exception as e:
        print("fillet_edges on shortened front: FAILED as predicted ->", e)
    mid_names = s4.model.chamfer_by_middle(f4.Shape, [top4[0]], s4.model.edit_frame(body4)[1])
    print("chamfer_by_middle on shortened front:", mid_names)
    f4_new = body4.newObject("PartDesign::Fillet", "Fillet")
    f4_new.Base = (f4, mid_names)
    f4_new.Radius = 8.0
    s4.model.set_tip(body4, f4_new)
    s4.doc.recompute()
    s4.doc.commitTransaction()
    print("After 4-edge split: f4 valid=", f4.isValid(), "f4_new valid=", f4_new.isValid(), "vol=", round(body4.Shape.Volume, 2))

    # Now switch f4_new (1 edge) from Fillet to Chamfer by removing f4_new and adding Chamfer, then undo!
    s4.doc.openTransaction("switch_to_chamfer")
    prev_base = f4_new.Base[0]
    s4.model.set_tip(body4, prev_base)
    s4.doc.removeObject(f4_new.Name)
    s4.doc.recompute()
    mid_names2 = s4.model.chamfer_by_middle(body4.Tip.Shape, [top4[0]], s4.model.edit_frame(body4)[1])
    c4 = body4.newObject("PartDesign::Chamfer", "Chamfer")
    c4.Base = (body4.Tip, mid_names2)
    c4.ChamferType = "Equal distance"
    c4.Size = 6.0
    s4.model.set_tip(body4, c4)
    s4.doc.recompute()
    s4.doc.commitTransaction()
    print("After switch Fillet->Chamfer: valid=", c4.isValid(), "features=", [(o.Name, o.TypeId) for o in body4.Group if o.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer")])
    s4.doc.undo()
    s4.doc.recompute()
    print("After undo of switch: Tip=", body4.Tip.Name, "features=", [(o.Name, o.TypeId, getattr(o, 'Radius', None)) for o in body4.Group if o.TypeId in ("PartDesign::Fillet", "PartDesign::Chamfer")])


if __name__ == "__main__":
    run()
