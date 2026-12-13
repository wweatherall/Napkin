"""Check that every read-only worker path leaves FreeCAD's undo history and object state untouched."""
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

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

# T351: Every row kind's default label reads "Array of N <member name>" until renamed.
def _row_panel_label(session, bid):
    return object_properties.inspect(session.model, bid,
                                     group={"source": bid, "kind": "row", "members": sorted(session.model.bodies())},
                                     applied=session.applied)["summary"]["label"]


base_board = [
    {"id": "r_kind", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
    {"id": "b_kind_new", "type": "new_board", "target": {"rect": "r_kind"}, "distance": 20, "body": "b1"},
]
kind_cases = [
    ("linear", base_board + [
        {"id": "row_op", "type": "move", "targets": ["b1"], "vector": [300, 0, 0], "copy": True, "count": 2,
         "divide": False, "new_ids": ["b2", "b3"]},
    ], "Array of 3 Rectangular board"),
    ("ortho", base_board + [
        {"id": "asm_op", "type": "make_assembly", "targets": ["b1"], "new_id": "a1"},
        {"id": "row_op", "type": "move", "targets": ["b1"], "vector": [300, 0, 0], "copy": True, "count": 2,
         "divide": False, "new_ids": ["b2", "b3"]},
    ], "Array of 3 Rectangular board"),
    ("point", base_board + [
        {"id": "row_op", "type": "move", "targets": ["b1"], "vector": [300, 0, 0], "copy": True, "count": 2,
         "divide": False, "new_ids": ["b2", "b3"]},
        {"id": "off_axis", "type": "move", "targets": ["b2"], "vector": [0, 80, 0]},
    ], "Array of 3 Rectangular board"),
    ("polar", base_board + [
        {"id": "row_op", "type": "rotate", "targets": ["b1"], "angle": 60, "axis": [0, 0, 1],
         "centre": [400, 0, 0], "copy": True, "count": 2, "divide": False, "new_ids": ["b2", "b3"]},
    ], "Array of 3 Rectangular board"),
    ("polar_link", base_board + [
        {"id": "comp_op", "type": "make_component", "body": "b1"},
        {"id": "row_op", "type": "rotate", "targets": ["b1"], "angle": 60, "axis": [0, 0, 1],
         "centre": [400, 0, 0], "copy": True, "count": 2, "divide": False, "new_ids": ["b2", "b3"]},
    ], "Array of 3 Rectangular board"),
    ("component", base_board + [
        {"id": "r_sep", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 50]}, "size": [40, 20]},
        {"id": "sep_op", "type": "new_board", "target": {"rect": "r_sep"}, "distance": 15, "body": "piece"},
        {"id": "c1", "type": "group", "targets": ["b1", "piece"]},
        {"id": "row_op", "type": "move", "targets": ["b1", "piece"], "vector": [300, 0, 0], "copy": True,
         "count": 2, "divide": False, "new_ids": ["b2", "p2", "b3", "p3"], "groups": {"b1": ["a2", "a3"]}},
    ], "Array of 3 Rectangular board"),
]
for kind_name, ops, expected_default in kind_cases:
    s = Session(None)
    try:
        s.sync(ops)
        got_default = _row_panel_label(s, "b1")
        check(f"{kind_name} row unrenamed reads {expected_default!r}", got_default == expected_default, got_default)
        s.sync(ops + [{"id": "ren_row", "type": "rename", "kind": "row", "object_id": "b1", "label": "Given row"}])
        got_renamed = _row_panel_label(s, "b1")
        check(f"{kind_name} row renamed keeps given name", got_renamed == "Given row", got_renamed)
    finally:
        s.close()

# Legacy row (App::Placement holder from older files).
import FreeCAD as App
s = Session(None)
try:
    s.sync(base_board)
    s.model.new_array(s.model.body("b1"), App.Vector(300, 0, 0), 2, False, "legacy_op")
    got_legacy = _row_panel_label(s, "b1")
    check("legacy row unrenamed reads 'Array of 3 Rectangular board'",
          got_legacy == "Array of 3 Rectangular board", got_legacy)
    s.sync(base_board + [{"id": "ren_legacy", "type": "rename", "kind": "row", "object_id": "b1", "label": "Given legacy"}])
    got_legacy_ren = _row_panel_label(s, "b1")
    check("legacy row renamed keeps given name", got_legacy_ren == "Given legacy", got_legacy_ren)
finally:
    s.close()

sys.exit(checks.done())
