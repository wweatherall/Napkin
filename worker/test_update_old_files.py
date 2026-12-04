"""Tests for worker/update_old_files.py (H199, A43, A44, G09), with the pre-A42 fold opened in a real Session.

  freecadcmd worker/test_update_old_files.py"""
import io
import json
import os
import shutil
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_old_files as uof

LEGACY_FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "legacy_one_file"
A47_FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "legacy_a47"

R = [0, 0]


def check(name, cond, detail=""):
    R[0 if cond else 1] += 1
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {detail}"), flush=True)


def _make_fcstd(path, meta_items):
    root = ET.Element("Document", SchemaVersion="4")
    props = ET.SubElement(root, "Properties", Count="1")
    meta = ET.SubElement(props, "Property", name="Meta", type="App::PropertyMap")
    mmap = ET.SubElement(meta, "Map", count=str(len(meta_items)))
    for k, v in meta_items.items():
        ET.SubElement(mmap, "Item", key=k, value=v)
    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Document.xml", xml_bytes)
        z.writestr("Dummy.bin", b"hello-fcstd")


def _board(n, w=200):
    return [{"id": f"r{n}", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, n * 300, 0]}, "size": [w, 100]},
            {"id": f"pp{n}", "type": "new_board", "target": {"rect": f"r{n}"}, "distance": 18, "body": f"b{n}"}]


def _meta(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("Document.xml"))
        names = z.namelist()
        floor = z.read("NapkinFloor.FCStd") if "NapkinFloor.FCStd" in names else None
    return {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}, floor


def run_fold(td_path):
    """The pre-A42 layout (A44): the updater folds <model>.napkin.json and <model>.floor.FCStd into the model,
    giving what Napkin's first save after opening gave; the session opens the result (checks moved from
    test_generations, which now checks that the old layout is refused)."""
    from common import OpError
    from session import Session, content_sha256, sha256_bytes

    fold_dir = td_path / "fold"
    shutil.copytree(LEGACY_FIXTURE, fold_dir)
    p = fold_dir / "model.FCStd"
    (fold_dir / "model.unmatched.FCStd").write_bytes(b"user-unmatched-bytes")
    old_j = json.loads((fold_dir / "model.napkin.json").read_text(encoding="utf-8"))
    floor_path = fold_dir / "model.floor.FCStd"
    floor_file = floor_path.read_bytes()
    floor_meta, _ = _meta(floor_path)
    changed, _ = uof.update_paths([fold_dir], out=io.StringIO(), err=io.StringIO())
    meta, floor = _meta(p)
    j = json.loads(meta.get("NapkinJournal", "null") or "null") or {}
    ok_ops = [op for op, st in zip(old_j["ops"], old_j["status"]) if st.get("status") == "ok"]
    check("a .napkin.json model is folded into its .FCStd and the side files go",
          p in changed and sorted(os.listdir(fold_dir)) == ["model.FCStd", "model.unmatched.FCStd"]
          and meta.get("NapkinRev") == str(old_j["rev"] + 1) and j.get("rev") == old_j["rev"] + 1
          and "NapkinOps" not in meta and ok_ops == j.get("ops") and meta.get("NapkinUnits") == "in-frac:1/16"
          and j.get("floor") == old_j["floor"] and j.get("dropped") == old_j["dropped"]
          and isinstance(j.get("floor_copy"), dict) and j["floor_copy"].get("ops") == old_j["floor_copy"]["ops"]
          and "file_sha256" not in j
          and "NapkinOps" in floor_meta and "NapkinJournal" not in floor_meta
          and floor is not None and sha256_bytes(floor) == j["floor_copy"]["sha256"]
          and meta.get("NapkinContentSha256") == content_sha256(str(p)),
          (changed, sorted(os.listdir(fold_dir)), meta.get("NapkinRev"), sorted(j)))
    again, _ = uof.update_paths([fold_dir], out=io.StringIO(), err=io.StringIO())
    check("folding again changes nothing", again == [], again)

    s = Session(str(p))
    res99 = "b99_" + f"{99:032x}"
    check("a folded model opens with its ops, undo floor and dropped actions, and isn't external",
          not s.external and s.undo_floor == 4 and len(s.applied) == 26 and len(s.dropped) == 2
          and res99 in s.ids.reserved and s.units == "in-frac:1/16"
          and s.doc.getObject("WorkshopCube") is not None and len(s.model.bodies()) == 13,
          (s.external, s.undo_floor, len(s.applied), len(s.dropped), res99 in s.ids.reserved, s.units))
    kept_to_floor = [e["op"] for e in s.applied[:6]]
    how, _ = s.sync(kept_to_floor)
    check("a folded model with a floor copy rebuilds past 20 undo steps from it",
          how == "rebuilt" and s.doc.getObject("WorkshopCube") is not None and len(s.model.bodies()) == 3,
          (how, len(s.model.bodies())))
    refused_below = False
    try:
        s.sync([e["op"] for e in s.applied[:2]])
    except OpError:
        refused_below = True
    check("a folded model refuses undo before its undo floor", refused_below)
    s.save()
    s.close()

    alone_dir = td_path / "fold-alone"
    alone_dir.mkdir()
    shutil.copy2(p, alone_dir / "model.FCStd")
    s = Session(str(alone_dir / "model.FCStd"))
    check("reopening a saved folded .FCStd alone keeps bodies, WorkshopCube, floor, dropped, reserved_ids, units",
          not s.external and s.undo_floor == 4 and len(s.applied) == 6 and len(s.dropped) == 2
          and res99 in s.ids.reserved and s.units == "in-frac:1/16"
          and s.doc.getObject("WorkshopCube") is not None and len(s.model.bodies()) == 3,
          (s.external, s.undo_floor, len(s.applied), len(s.dropped), res99 in s.ids.reserved, s.units))
    more = []
    for n in range(20, 32):
        more += _board(n)
    s.sync(kept_to_floor + more)
    how2, _ = s.sync(kept_to_floor)
    check("a saved folded .FCStd alone still rebuilds > 20 steps from its embedded floor copy",
          how2 == "rebuilt" and s.doc.getObject("WorkshopCube") is not None and len(s.model.bodies()) == 3,
          (how2, len(s.model.bodies())))
    s.close()

    # A journal FreeCAD's save has outdated: folded without a content hash, so it opens external as before
    mm_dir = td_path / "fold-mismatch"
    shutil.copytree(LEGACY_FIXTURE, mm_dir)
    mm_jp = mm_dir / "model.napkin.json"
    mm_j = json.loads(mm_jp.read_text(encoding="utf-8"))
    mm_j["file_sha256"] = "0" * 64
    mm_jp.write_text(json.dumps(mm_j), encoding="utf-8")
    uof.update_paths([mm_dir], out=io.StringIO(), err=io.StringIO())
    check("a folded journal that doesn't match its file leaves no side files",
          os.listdir(mm_dir) == ["model.FCStd"], os.listdir(mm_dir))
    s = Session(str(mm_dir / "model.FCStd"))
    check("... and the model opens as changed outside Napkin, every op behind the undo floor",
          s.external and s.undo_floor == 26 and len(s.applied) == 26, (s.external, s.undo_floor))
    s.close()

    # An interrupted fold leaves the model and its side files as they were
    int_dir = td_path / "fold-interrupted"
    shutil.copytree(LEGACY_FIXTURE, int_dir)
    before = {n: (int_dir / n).read_bytes() for n in sorted(os.listdir(int_dir))}
    real_replace = os.replace
    uof.os.replace = lambda src, dst: (_ for _ in ()).throw(RuntimeError("simulated crash"))
    crashed = False
    try:
        uof.fold_legacy_journal(int_dir / "model.FCStd", [])
    except RuntimeError:
        crashed = True
    finally:
        uof.os.replace = real_replace
    after = {n: (int_dir / n).read_bytes() for n in sorted(os.listdir(int_dir))}
    check("an interrupted fold leaves the model and its side files as they were", crashed and after == before,
          (crashed, sorted(after)))


def run_a47(td_path):
    """A47 placement conversion (T183, H275): Way 1 rebuild from journal, Way 2 in-place with floor/FreeCAD edits,
    and listing placement-reading expressions without guessing."""
    import FreeCAD as App
    from session import Session

    a47_dir = td_path / "a47"
    shutil.copytree(A47_FIXTURE, a47_dir)
    names = ("journal_only.FCStd", "with_floor.FCStd", "with_expr.FCStd")

    before_boxes = {}
    for name in names:
        s = Session(str(a47_dir / name))
        before_boxes[name] = uof._world_boxes(s.model)
        s.close()

    out, err = io.StringIO(), io.StringIO()
    changed, warnings = uof.update_paths([a47_dir], out=out, err=err)
    out_text = out.getvalue()
    check("A47 updates all 3 fixtures and reports which way each took",
          len(changed) == 3
          and "journal_only.FCStd (rebuilt from journal)" in out_text
          and "with_floor.FCStd (converted in place)" in out_text
          and "with_expr.FCStd (converted in place)" in out_text,
          (changed, out_text))
    check("placement-reading expression is listed in warnings and not guessed",
          len(warnings) == 1 and "ExprBox.Placement.Base.z = Board.Placement.Base.z + 300 mm" in warnings[0],
          warnings)

    for name in names:
        p = a47_dir / name
        s = Session(str(p))
        after = uof._world_boxes(s.model)
        check(f"{name}: every board's world box matches before and after",
              uof._boxes_match(before_boxes[name], after),
              (before_boxes[name], after))
        check(f"{name}: document satisfies A47 invariants",
              not uof._doc_needs_a47(s.doc, s.model), name)
        if name == "journal_only.FCStd":
            check("journal_only.FCStd opens non-external with undo_floor=0",
                  not s.external and s.undo_floor == 0 and len(s.applied) == 15,
                  (s.external, s.undo_floor, len(s.applied)))
        elif name == "with_floor.FCStd":
            check("with_floor.FCStd keeps WorkshopCube, non-external, undo_floor=4",
                  not s.external and s.undo_floor == 4 and s.doc.getObject("WorkshopCube") is not None,
                  (s.external, s.undo_floor, s.doc.getObject("WorkshopCube") is not None))
            how, _ = s.sync([e["op"] for e in s.applied[:4]])
            check("with_floor.FCStd rebuilds from converted NapkinFloor.FCStd",
                  how == "rebuilt" and s.doc.getObject("WorkshopCube") is not None and len(s.model.bodies()) == 4,
                  (how, len(s.model.bodies())))
        elif name == "with_expr.FCStd":
            box = s.doc.getObject("ExprBox")
            exprs = dict((k.lstrip("."), v) for k, v in getattr(box, "ExpressionEngine", []))
            check("with_expr.FCStd stays external and leaves placement-reading expression as is",
                  s.external and exprs.get("Placement.Base.z") == "Board.Placement.Base.z + 300 mm",
                  (s.external, exprs))
        s.close()

    mtimes_before = {n: (a47_dir / n).stat().st_mtime_ns for n in names}
    out2, err2 = io.StringIO(), io.StringIO()
    changed2, warnings2 = uof.update_paths([a47_dir], out=out2, err=err2)
    mtimes_after = {n: (a47_dir / n).stat().st_mtime_ns for n in names}
    check("A47 second run is a no-op and preserves mtimes",
          changed2 == [] and warnings2 == [] and out2.getvalue() == "" and mtimes_before == mtimes_after,
          (changed2, warnings2, out2.getvalue()))


def run():
    # 1. Pure op upgrades
    bp = {"b2": ([100.0, 0.0, 0.0], [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], [40.0, 50.0, 20.0])}
    op_fit, note = uof.upgrade_op(
        {"id": "f1", "type": "property_edit", "mode": "plane_fit", "body": "b1", "target_body": "b2", "axis": 0, "face": 1},
        board_planes=bp,
    )
    check("property_edit plane_fit -> fit with normal/point",
          op_fit == {"id": "f1", "type": "fit", "body": "b1", "target_body": "b2", "axis": 0,
                     "face": {"normal": [1.0, 0.0, 0.0], "point": [140.0, 0.0, 0.0]}} and note is None, op_fit)

    op_unfit, note = uof.upgrade_op({"id": "u1", "type": "property_edit", "mode": "replace_fit", "body": "b1", "axis": 0, "value": "100mm"})
    check("property_edit replace_fit -> unfit", op_unfit == {"id": "u1", "type": "unfit", "body": "b1", "axis": 0, "value": "100mm"} and note is None, op_unfit)

    op_nb, note = uof.upgrade_op({
        "id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "distance": 18, "body": "b1",
        "edge_fit": {"target_body": "b2", "face": 5, "fit_mode": 1},
    }, board_planes=bp)
    check("push_pull with body + edge_fit -> new_board + fit with normal/point",
          op_nb == {"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1",
                    "fit": {"target_body": "b2", "face": {"normal": [0.0, 0.0, 1.0], "point": [100.0, 0.0, 20.0]}, "fit_mode": 1}} and note is None, op_nb)

    op_fit_unknown, note_u = uof.upgrade_op({"id": "f2", "type": "fit", "body": "b1", "target_body": "missing", "axis": 0, "face": 0})
    check("fit with unknown target_body warns and leaves integer face", op_fit_unknown["face"] == 0 and note_u is not None, (op_fit_unknown, note_u))

    op_rs, note = uof.upgrade_op({"id": "pp_rs", "type": "push_pull", "target": {"face": {"body": "b1"}}, "distance": 5, "resize_stock": True})
    check("push_pull resize_stock -> resize_stock",
          op_rs == {"id": "pp_rs", "type": "resize_stock", "target": {"face": {"body": "b1"}}, "distance": 5} and note is None,
          (op_rs, note))

    op_ef, note = uof.upgrade_op({"id": "pp_ef", "type": "push_pull", "target": {"face": {"body": "b1"}}, "distance": 5, "edge_fit": {"target_body": "b2", "face": 0}})
    check("push_pull edge_fit on face left as is with note", op_ef["type"] == "push_pull" and note is not None, (op_ef, note))

    with tempfile.TemporaryDirectory(prefix="uof-test-") as td:
        td_path = Path(td)

        # 2. FCStd + companion .shopsketch.json + status.json (with ShopSketchFloor.FCStd)
        ops = [
            {"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 50]},
            {"id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
            {"id": "pp2", "type": "push_pull", "target": {"face": {"body": "b1"}}, "distance": 5},
        ]
        journal = {
            "format": "shopsketch-journal/0.1",
            "rev": 1,
            "ops": ops,
            "status": [{"id": "r1", "type": "rect", "status": "ok"},
                       {"id": "pp1", "type": "push_pull", "status": "ok"},
                       {"id": "pp2", "type": "push_pull", "status": "ok"}],
            "dropped": [{"op": {"id": "pp_d", "type": "push_pull", "target": {"rect": "r1"}, "distance": 10, "body": "bd"}}],
            "id_owners": {"pp1": "op:push_pull", "b1": "body:pp1", "pp_d": "op:push_pull"},
        }
        fcstd = td_path / "m.FCStd"
        _make_fcstd(fcstd, {
            "ShopSketchOps": json.dumps(ops),
            "ShopSketchRev": "1",
            "ShopSketchJournal": json.dumps(journal),
        })
        with zipfile.ZipFile(fcstd, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr("ShopSketchFloor.FCStd", b"floor-bytes")
        with zipfile.ZipFile(fcstd, "r") as z:
            init_entries = {n: z.read(n) for n in z.namelist()}
        _make_fcstd(fcstd, {
            "ShopSketchOps": json.dumps(ops),
            "ShopSketchRev": "1",
            "ShopSketchJournal": json.dumps(journal),
            "ShopSketchContentSha256": uof._compute_content_sha256(init_entries),
        })
        with zipfile.ZipFile(fcstd, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr("ShopSketchFloor.FCStd", b"floor-bytes")
        side_model = td_path / "s.FCStd"     # a pre-A42 model: its journal beside it, not in its Meta
        _make_fcstd(side_model, {"NapkinRev": "1"})
        old_sidecar = td_path / "s.shopsketch.json"
        sidecar = td_path / "s.napkin.json"
        old_sidecar.write_text(json.dumps({**journal, "file_sha256": uof._sha256_file(side_model)}, indent=1),
                               encoding="utf-8")

        status_file = td_path / "status.json"
        status_file.write_text(json.dumps({
            "oplog": "test",
            "ops": [
                {"id": "r1", "type": "rect", "status": "ok", "changed": []},
                {"id": "pp1", "type": "push_pull", "status": "ok", "changed": ["b1"]},
                {"id": "pp2", "type": "push_pull", "status": "ok", "changed": ["b1"]},
            ],
        }, indent=1), encoding="utf-8")

        warn_file = td_path / "warn.json"
        warn_file.write_text(json.dumps({
            "ops": [{"id": "pp_w", "type": "push_pull", "target": {"face": {"body": "b1"}}, "distance": 5,
                     "edge_fit": {"target_body": "b2", "face": 0}}],
        }), encoding="utf-8")

        out1, err1 = io.StringIO(), io.StringIO()
        changed1, warnings1 = uof.update_paths([td_path], out=out1, err=err1)
        check("first run updates 4 files and warns on 1",
              len(changed1) == 4 and len(warnings1) == 1 and "pp_w" in warnings1[0],
              (changed1, warnings1))

        with zipfile.ZipFile(side_model) as z:
            folded = json.loads({i.get("key"): i.get("value") for i in ET.fromstring(z.read("Document.xml")).findall(
                "./Properties/Property[@name='Meta']/Map/Item")}["NapkinJournal"])
        check("a .shopsketch.json sidecar is renamed, its format, ops, dropped and id_owners updated, and folded in",
              not old_sidecar.exists() and not sidecar.exists()
              and folded["format"] == "napkin-journal/0.1"
              and folded["ops"][1]["type"] == "new_board"
              and folded["ops"][2]["type"] == "push_pull"
              and folded["dropped"][0]["op"]["type"] == "new_board"
              and folded["id_owners"]["pp1"] == "op:new_board"
              and folded["id_owners"]["pp_d"] == "op:new_board",
              folded)

        st_data = json.loads(status_file.read_text(encoding="utf-8"))
        check("status.json upgrades only body-creating push_pull",
              st_data["ops"][1]["type"] == "new_board" and st_data["ops"][2]["type"] == "push_pull",
              st_data)

        # Verify FCStd journal, revision, floor, and hash after removing the duplicate list
        with zipfile.ZipFile(fcstd) as z:
            root = ET.fromstring(z.read("Document.xml"))
            entries = {n: z.read(n) for n in z.namelist()}
        meta = {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
        check("FCStd Napkin* Meta keys, NapkinFloor.FCStd, and ContentSha256 updated",
              "NapkinOps" not in meta and "ShopSketchOps" not in meta and "ShopSketchJournal" not in meta
              and "ShopSketchFloor.FCStd" not in entries and "NapkinFloor.FCStd" in entries
              and meta.get("NapkinRev") == "1"
              and json.loads(meta["NapkinJournal"])["format"] == "napkin-journal/0.1"
              and json.loads(meta["NapkinJournal"])["ops"][1]["type"] == "new_board"
              and meta["NapkinContentSha256"] == uof._compute_content_sha256(entries),
              meta)

        # 3. Idempotency
        mtimes_before = {p: p.stat().st_mtime_ns for p in (fcstd, side_model, status_file)}
        out2, err2 = io.StringIO(), io.StringIO()
        changed2, _ = uof.update_paths([td_path], out=out2, err=err2)
        mtimes_after = {p: p.stat().st_mtime_ns for p in (fcstd, side_model, status_file)}
        check("second run is a no-op and preserves mtimes",
              changed2 == [] and out2.getvalue() == "" and mtimes_before == mtimes_after,
              (changed2, out2.getvalue()))

        # 4. Atomic write / interrupted mid-write leaves original intact
        int_json = td_path / "interrupt.json"
        orig_json_bytes = json.dumps({"ops": [{"id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}]}).encode("utf-8")
        int_json.write_bytes(orig_json_bytes)

        int_fcstd = td_path / "interrupt.FCStd"
        _make_fcstd(int_fcstd, {"NapkinOps": json.dumps(ops),
                               "NapkinJournal": json.dumps({**journal, "format": "napkin-journal/0.1"})})
        orig_fcstd_bytes = int_fcstd.read_bytes()

        real_replace = os.replace

        def fail_replace(src, dst):
            raise RuntimeError("simulated crash")

        uof.os.replace = fail_replace
        try:
            for target in (int_json, int_fcstd):
                crashed = False
                try:
                    uof.update_paths([target], out=io.StringIO(), err=io.StringIO())
                except RuntimeError:
                    crashed = True
                check(f"interrupted write on {target.name} raises and leaves original intact",
                      crashed and (target.read_bytes() == (orig_json_bytes if target == int_json else orig_fcstd_bytes)))
            leftover = [p.name for p in td_path.iterdir() if ".tmp" in p.name]
            check("interrupted write leaves no temp files behind", leftover == [], leftover)
        finally:
            uof.os.replace = real_replace

        run_fold(td_path)
        run_a47(td_path)

    print(f"UPDATE OLD FILES TESTS: {R[0]} passed, {R[1]} failed", flush=True)
    return 1 if R[1] else 0


sys.exit(run())
