"""H405 (T312) probe: PartDesign::Body features, Tip rollback/forward, saving with Tip moved, and journal-to-feature mapping."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "worker"))

import FreeCAD as App
from object_properties import inspect
from scenario.context import face
from session import Session


def shape_info(shape):
    if shape is None or shape.isNull():
        return "NULL"
    bb = shape.BoundBox
    return (
        f"vol={shape.Volume:.1f}mm3 faces={len(shape.Faces)} edges={len(shape.Edges)} "
        f"valid={shape.isValid()} bb=({bb.XMin:.1f}..{bb.XMax:.1f}, {bb.YMin:.1f}..{bb.YMax:.1f}, {bb.ZMin:.1f}..{bb.ZMax:.1f})"
    )


def dump_body(body, label):
    print(f"\n=== {label} ===")
    print(f"body.Tip = {body.Tip.Name if body.Tip else None} ({body.Tip.Label if body.Tip else None})")
    print(f"body.Shape = {shape_info(body.Shape)}")
    for i, obj in enumerate(body.Group):
        base = getattr(obj, "BaseFeature", None)
        ssop = getattr(obj, "SSOp", "")
        ssops = getattr(obj, "SSOps", "")
        sh = shape_info(getattr(obj, "Shape", None)) if hasattr(obj, "Shape") else "no-shape"
        print(
            f"  [{i}] {obj.Name} ({obj.TypeId}) label={obj.Label!r} "
            f"SSOp={ssop!r} SSOps={ssops!r} BaseFeature={base.Name if base else None} | {sh}"
        )


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "history-probe.FCStd")
        s = Session(path, fresh=True)

        ops = [
            dict(id="op1_rect", type="rect", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 60]),
            dict(id="op2_pad", type="new_board", target=dict(rect="op1_rect"), distance=20, body="b1"),
            dict(id="op3_circle", type="circle",
                 plane=dict(on=face("b1", [0, 0, 1], [50, 30, 20])),
                 radius=12),
            dict(id="op4_pocket", type="push_pull", target=dict(rect="op3_circle"), distance=-10),
            dict(id="op5_fillet", type="fillet", radius=2.0,
                 targets=[dict(body="b1", a=[0, 0, 20], b=[100, 0, 20])]),
            dict(id="op6_paint", type="set_material", targets=["b1"], material="white oak"),
            dict(id="op7_move", type="move", targets=["b1"], vector=[25, 0, 0]),
        ]
        s.sync(ops)
        print("Statuses:", s.status())

        body = s.model.body("b1")
        summary = inspect(s.model, "b1", applied=s.applied)["summary"]
        print("ModelNames summary:", summary)
        print("Applied ops:")
        for entry in s.applied:
            print(f"  {entry['op']['id']} ({entry['op']['type']}): status={entry['status']} changed={entry.get('changed')}")

        dump_body(body, "Initial built board (Tip at end)")

        features = [o for o in body.Group if o.isDerivedFrom("PartDesign::Feature")]
        print("\nPartDesign::Feature list in Group order:", [(f.Name, f.TypeId, f.Label) for f in features])

        pad, pocket, fillet = features[0], features[1], features[2]
        pad_name, pocket_name, fillet_name = pad.Name, pocket.Name, fillet.Name

        # 1. Move Tip back WITHOUT recompute, then WITH recompute
        print("\n--- Moving Tip to Pocket ---")
        body.Tip = pocket
        print("Without recompute: body.Shape =", shape_info(body.Shape))
        s.doc.recompute()
        print("After recompute:   body.Shape =", shape_info(body.Shape))
        print("  Fillet.Shape still =", shape_info(fillet.Shape))

        print("\n--- Moving Tip to Pad ---")
        body.Tip = pad
        s.doc.recompute()
        print("After recompute:   body.Shape =", shape_info(body.Shape))
        print("  Pocket.Shape still =", shape_info(pocket.Shape))
        print("  Fillet.Shape still =", shape_info(fillet.Shape))

        print("\n--- Moving Tip to None ---")
        body.Tip = None
        s.doc.recompute()
        print("After recompute:   body.Shape =", shape_info(body.Shape))

        print("\n--- Moving Tip forward to Pocket, then Fillet ---")
        body.Tip = pocket
        s.doc.recompute()
        print("At Pocket: body.Shape =", shape_info(body.Shape))
        body.Tip = fillet
        s.doc.recompute()
        print("At Fillet: body.Shape =", shape_info(body.Shape))

        # 2. Save with Tip moved back to Pocket, then reopen
        print("\n--- Save with Tip at Pocket, then reopen ---")
        body.Tip = pocket
        s.doc.recompute()
        s.save()
        s.close()

        doc2 = App.openDocument(path)
        body2 = next(o for o in doc2.Objects if getattr(o, "BodyId", "") == "b1")
        dump_body(body2, "Reopened raw FreeCAD doc with Tip saved at Pocket")
        fillet2 = next(o for o in body2.Group if o.Name == fillet_name)
        body2.Tip = fillet2
        doc2.recompute()
        print("After moving Tip forward to Fillet on reopened doc: body2.Shape =", shape_info(body2.Shape))
        App.closeDocument(doc2.Name)

        # 3. Reopen in Session with Tip saved at Pocket
        s2 = Session(path)
        body_s2 = s2.model.body("b1")
        print("\n--- Reopened in Napkin Session with Tip saved at Pocket ---")
        print("body_s2.Tip =", body_s2.Tip.Name if body_s2.Tip else None)
        print("body_s2.Shape =", shape_info(body_s2.Shape))
        print("inspect summary =", inspect(s2.model, "b1", applied=s2.applied)["summary"])

        # 4. What happens when editing an earlier feature or inserting a new feature while Tip is moved back?
        print("\n--- Editing Pad.Length while Tip is at Pad ---")
        pad_s2 = next(o for o in body_s2.Group if o.Name == pad_name)
        pocket_s2 = next(o for o in body_s2.Group if o.Name == pocket_name)
        fillet_s2 = next(o for o in body_s2.Group if o.Name == fillet_name)
        body_s2.Tip = pad_s2
        s2.doc.recompute()
        pad_s2.Length = 30.0
        s2.doc.recompute()
        print("Pad edited to 30mm (Tip=Pad): body.Shape =", shape_info(body_s2.Shape))
        body_s2.Tip = fillet_s2
        s2.doc.recompute()
        print("Tip moved back to Fillet: body.Shape =", shape_info(body_s2.Shape), "fillet.isValid=", fillet_s2.isValid())

        # 5. Inserting a new feature while Tip is moved back to Pad
        print("\n--- Inserting a new Sketch+Pocket while Tip is at Pad ---")
        body_s2.Tip = pad_s2
        s2.doc.recompute()
        new_sk = body_s2.newObject("Sketcher::SketchObject", "EarlySketch")
        import Part
        new_sk.addGeometry(Part.Circle(App.Vector(20, 15, 0), App.Vector(0, 0, 1), 5.0), False)
        new_pock = body_s2.newObject("PartDesign::Pocket", "EarlyPocket")
        new_pock.Profile = new_sk
        new_pock.Length = 10.0
        new_pock.Type = "Length"
        body_s2.Tip = new_pock
        s2.doc.recompute()
        dump_body(body_s2, "After inserting EarlyPocket while Tip was at Pad")
        s2.close()


if __name__ == "__main__":
    main()
