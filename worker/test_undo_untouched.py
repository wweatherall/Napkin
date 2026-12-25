"""Check that every read-only worker path leaves FreeCAD's undo history and object state untouched."""
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import FreeCAD as App
import object_properties
from session import Session, _build_gui_document
from test_link import Checks

checks = Checks("UNDO UNTOUCHED")
check = checks.check


def undo_snapshot(doc):
    return {
        "undo_names": list(doc.UndoNames),
        "undo_count": doc.UndoCount,
        "redo_count": doc.RedoCount,
        "redo_names": list(doc.RedoNames),
        "objects": {o.Name: (tuple(o.State), bool(o.MustExecute)) for o in doc.Objects},
    }


def board_snapshot(session):
    m = session.model
    out = {}
    for bid, obj in sorted(m.bodies().items()):
        shape = m.world_shape(obj)
        bb = shape.BoundBox
        out[bid] = (
            round(shape.Volume, 1),
            tuple(round(v, 2) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)),
            bool(getattr(obj, "SSHidden", False)),
            bool(obj.Visibility),
        )
    return out


OPS = [
    {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
    {"id": "b1_new", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
    {"id": "r_cut", "type": "rect",
     "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [100, 50, 20]}},
     "size": [40, 20]},
    {"id": "cut1", "type": "push_pull", "target": {"rect": "r_cut"}, "distance": -10},
    {"id": "copy1", "type": "move", "targets": ["b1"], "vector": [300, 0, 0], "copy": True, "new_ids": ["b2"]},
    {"id": "row1", "type": "move", "targets": ["b2"], "vector": [0, 150, 0], "copy": True, "count": 2,
     "divide": False, "new_ids": ["b3", "b4"]},
    {"id": "hide1", "type": "hide", "targets": ["b2"], "hidden": True},
    {"id": "move_last", "type": "move", "targets": ["b1"], "vector": [50, 0, 0]},
    {"id": "bad_hide", "type": "hide", "targets": ["nope"], "hidden": True},
]

with tempfile.TemporaryDirectory(prefix="napkin-undo-untouched-", dir=os.environ.get("TESTDIR")) as tmp:
    model_path = os.path.join(tmp, "model.FCStd")
    outdir = os.path.join(tmp, "out")
    os.makedirs(outdir, exist_ok=True)

    fresh = Session(None)
    try:
        how_ref, _ = fresh.sync(OPS[:-2])
        check("reference base model built", how_ref == "undid 0, applied 7", how_ref)
        expected_before = board_snapshot(fresh)
    finally:
        fresh.close()

    s = Session(model_path, fresh=True)
    try:
        how2, _ = s.sync(OPS)
        check("model + rejected op synced", how2 == "undid 0, applied 9", how2)

        before_ro = undo_snapshot(s.doc)
        check("undo history is non-empty before read-only paths", before_ro["undo_count"] > 0, before_ro["undo_count"])

        # 1. save (includes model.glb, finalize_fcstd, _build_gui_document)
        s.save(outdir)
        check("save wrote model.FCStd", os.path.isfile(model_path))
        check("save leaves undo state untouched", undo_snapshot(s.doc) == before_ro,
              (undo_snapshot(s.doc), before_ro))

        # 2. export of meshes and bodies.json
        bodies, _ = s.export(outdir, write_boards=True)
        check("export wrote bodies.json and meshes",
              len(bodies) == 4 and os.path.isfile(os.path.join(outdir, "bodies.json")),
              len(bodies))
        check("export leaves undo state untouched", undo_snapshot(s.doc) == before_ro,
              (undo_snapshot(s.doc), before_ro))

        # 3. direct _build_gui_document
        with zipfile.ZipFile(model_path, "r") as zf:
            doc_xml = zf.read("Document.xml")
        gui_xml = _build_gui_document(doc_xml, previous=model_path)
        check("gui document built", b"ViewProviderData" in gui_xml)
        check("_build_gui_document leaves undo state untouched", undo_snapshot(s.doc) == before_ro,
              (undo_snapshot(s.doc), before_ro))

        # 4. write_views
        s.write_views(outdir)
        check("write_views wrote views.json", os.path.isfile(os.path.join(outdir, "views.json")))
        check("write_views leaves undo state untouched", undo_snapshot(s.doc) == before_ro,
              (undo_snapshot(s.doc), before_ro))

        # 5. properties reads
        for bid in sorted(s.model.bodies()):
            info = object_properties.inspect(s.model, bid, applied=s.applied)
            check(f"properties inspect {bid} succeeded", info.get("body") == bid)
        check("properties reads leave undo state untouched", undo_snapshot(s.doc) == before_ro,
              (undo_snapshot(s.doc), before_ro))

        # 6. undo afterwards restores exactly the previous action
        how_undo, _ = s.sync(OPS[:-2])
        check("undo after read-only paths uses FreeCAD undo", how_undo == "undid 1, applied 0", how_undo)
        check("undo after read-only paths restores exact board state",
              board_snapshot(s) == expected_before,
              (board_snapshot(s), expected_before))
    finally:
        s.close()

# A61: a native attachment is restored by a FreeCAD transaction undo.
profile = OPS[:3]
pull = dict(id="pulled", type="new_board", target=dict(rect="r_cut"), distance=15, body="piece", support="b1")
move = dict(id="shifted", type="move", targets=["b1"], vector=[30, 10, 5])
s = Session(None)
try:
    s.sync(profile + [pull, move])
    for label, ops in [("source move", profile + [pull]), ("face pull", profile)]:
        how, _ = s.sync(ops)
        reference = Session(None)
        try:
            reference.sync(ops)
            check(f"undo {label} matches a fresh model", how == "undid 1, applied 0"
                  and board_snapshot(s) == board_snapshot(reference), (how, board_snapshot(s)))
            if label == "source move":
                check("undo source move preserves the native face attachment",
                      s.model.face_support(s.model.body("piece")) == s.model.body("b1"))
            else:
                check("undo face pull restores the source drawing", s.model.rect_obj("r_cut") is not None)
        finally:
            reference.close()
finally:
    s.close()

# H828: undo puts a board's steps back without building them again, and nothing is left where the undone action had it.
class Built:
    def __init__(self):
        self.steps = []

    def slotRecomputedObject(self, obj):
        if obj.isDerivedFrom("PartDesign::Feature") or obj.TypeId == "Sketcher::SketchObject":
            self.steps.append(obj.Name)


def object_facts(doc):
    out = {}
    for o in doc.Objects:
        shape, place = getattr(o, "Shape", None), getattr(o, "Placement", None)
        facts = [o.isValid()]
        if shape is not None and not shape.isNull():
            bb = shape.BoundBox
            facts += [len(shape.Faces), len(shape.Edges)] + [round(v, 3) + 0.0 for v in (
                shape.Volume, shape.Area, bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)]
        if place is not None:
            facts += [round(v, 6) + 0.0 for v in place.toMatrix().A]
        out[o.Name] = facts
    return out


def edge(a, b):
    return [{"body": "b1", "a": a, "b": b}]


def on_top(x, y):
    return {"body": "b1", "normal": [0, 0, 1], "point": [x, y, 20]}


STACK = OPS[:4] + [
    {"id": "round", "type": "fillet", "radius": 3, "targets": edge([0, 0, 20], [200, 0, 20])},
    {"id": "bevel", "type": "chamfer", "size": 2, "targets": edge([0, 100, 20], [200, 100, 20])},
    {"id": "facing", "type": "mirror", "targets": ["b1"], "new_ids": ["b1m"],
     "plane": {"point": [400, 0, 0], "normal": [1, 0, 0]}},
    {"id": "r_late", "type": "rect", "plane": {"on": on_top(20, 20)}, "size": [30, 30]},
    {"id": "late", "type": "push_pull", "target": {"rect": "r_late"}, "distance": -6},
    {"id": "thick", "type": "resize_stock", "distance": 5, "target": {"face": on_top(180, 80)}},
    {"id": "shift", "type": "move", "targets": ["b1"], "vector": [30, 10, 5]},
]
s = Session(None)
try:
    states = []
    for i in range(len(STACK) + 1):
        s.sync(STACK[:i])
        states.append(object_facts(s.doc))
    check("every step of the stack is accepted", all(e["status"] == "ok" for e in s.applied), s.status())
    for back in (1, 3):
        for i in range(len(STACK), back - 1, -1):
            s.sync(STACK[:i])
            built = Built()
            App.addDocumentObserver(built)
            try:
                how, _ = s.sync(STACK[:i - back])
            finally:
                App.removeDocumentObserver(built)
            name = f"undo {back} back from {STACK[i - 1]['id']}"
            check(f"{name}: every object as it was", object_facts(s.doc) == states[i - back], how)
            check(f"{name}: no step built again", how.startswith("undid") and not built.steps, (how, built.steps))
            s.sync(STACK[:i])
            check(f"{name}, and forward again: every object as it was", object_facts(s.doc) == states[i])

    # A step the undone action left with an error is built again: undo puts its shape back, not its error.
    s.sync(STACK[:6])
    fillet = next(o for o in s.doc.Objects if o.TypeId == "PartDesign::Fillet")
    apply = s.model.apply

    def breaking(op):
        changed = apply(op)
        fillet.Radius = 500
        s.doc.recompute()
        return changed
    s.model.apply = breaking
    s.sync(STACK[:6] + STACK[7:8])
    s.model.apply = apply
    check("the planted error is there", not fillet.isValid())
    how, _ = s.sync(STACK[:6])
    check("undo clears a step's error", how == "undid 1, applied 0" and object_facts(s.doc) == states[6], how)
finally:
    s.close()

sys.exit(checks.done())
