"""Tests for worker/update_old_files.py (H199, A43, A44, A59, G09): updater, PartDesign converter, and old-layout refusal.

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

REPO_ROOT = Path(__file__).resolve().parents[1]
OLD_HOLED_PANEL = REPO_ROOT / "examples" / "old-layout-backup" / "holed_panel.FCStd"
OLD_ARRAY_EXAMPLE = REPO_ROOT / "04_Napkin_Drawings" / "old-layout-backup" / "Array example.FCStd"
OLD_GROUP_ROW = REPO_ROOT / "04_Napkin_Drawings" / "old-layout-backup" / "Old group row.FCStd"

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


def run_partdesign_and_refusal(td_path):
    """A59: Session refuses old-layout App::Part files (with or without sidecars) naming --partdesign;
    update_old_files --partdesign converts them so Session opens them cleanly."""
    from common import OpError
    from session import OLD_FILE_MSG, Session

    check("OLD_FILE_MSG names tools/UPDATE_OLD_FILES.py --partdesign",
          "tools/UPDATE_OLD_FILES.py --partdesign" in OLD_FILE_MSG, OLD_FILE_MSG)

    # 1. Unconverted holed_panel.FCStd alone (no sidecar) is refused on open.
    hp_alone = td_path / "holed_panel_alone.FCStd"
    shutil.copy2(OLD_HOLED_PANEL, hp_alone)
    err_alone = None
    try:
        Session(str(hp_alone))
    except OpError as e:
        err_alone = str(e)
    check("opening unconverted holed_panel.FCStd alone is refused with OLD_FILE_MSG",
          err_alone == OLD_FILE_MSG, err_alone)

    # 2. Unconverted holed_panel.FCStd with sidecar is refused on open.
    hp_side_dir = td_path / "hp_sidecar"
    hp_side_dir.mkdir()
    hp_side = hp_side_dir / "holed_panel.FCStd"
    shutil.copy2(OLD_HOLED_PANEL, hp_side)
    shutil.copy2(OLD_HOLED_PANEL.with_suffix(".napkin.json"), hp_side.with_suffix(".napkin.json"))
    err_side = None
    try:
        Session(str(hp_side))
    except OpError as e:
        err_side = str(e)
    check("opening unconverted holed_panel.FCStd with sidecar is refused with OLD_FILE_MSG",
          err_side == OLD_FILE_MSG, err_side)

    # 3. Unconverted Array example.FCStd is refused before conversion, then opens cleanly after --partdesign.
    arr_copy = td_path / "Array example.FCStd"
    shutil.copy2(OLD_ARRAY_EXAMPLE, arr_copy)
    err_arr = None
    try:
        Session(str(arr_copy))
    except OpError as e:
        err_arr = str(e)
    check("opening unconverted Array example.FCStd is refused with OLD_FILE_MSG",
          err_arr == OLD_FILE_MSG, err_arr)

    changed, warnings = uof.update_paths([arr_copy], out=io.StringIO(), err=io.StringIO(), partdesign=True)
    check("update_paths(--partdesign) converts Array example.FCStd without warnings",
          arr_copy in changed and not warnings, (changed, warnings))
    s = Session(str(arr_copy))
    try:
        bodies = s.model.bodies()
        defs = {s.model.definition(o).TypeId for o in bodies.values()}
        check("converted Array example.FCStd opens cleanly as PartDesign Bodies",
              len(bodies) == 14 and defs == {"PartDesign::Body"}, (len(bodies), defs))
    finally:
        s.close()

    # 3b. A row of groups kept in one App::Placement holder per board: refused, then converted with every board in place.
    row_copy = td_path / "Old group row.FCStd"
    shutil.copy2(OLD_GROUP_ROW, row_copy)
    err_row = None
    try:
        Session(str(row_copy))
    except OpError as e:
        err_row = str(e)
    check("opening an old group row is refused with OLD_FILE_MSG", err_row == OLD_FILE_MSG, err_row)
    changed, warnings = uof.update_paths([row_copy], out=io.StringIO(), err=io.StringIO(), partdesign=True)
    s = Session(str(row_copy))
    try:
        corners = {b: round(s.model.world_shape(o).BoundBox.YMin) for b, o in s.model.bodies().items()}
        check("the updater turns it into today's row, every board in place", row_copy in changed and not warnings
              and corners == {"a": 60, "a1": 240, "a2": 420, "b": 100, "b1": 280, "b2": 460}, (warnings, corners))
    finally:
        s.close()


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
        check("first run updates 3 files and warns on 1",
              len(changed1) == 3 and len(warnings1) == 1 and "pp_w" in warnings1[0],
              (changed1, warnings1))

        renamed = json.loads(sidecar.read_text(encoding="utf-8"))
        check("a .shopsketch.json sidecar is renamed and its format, ops, dropped and id_owners updated",
              not old_sidecar.exists() and sidecar.exists()
              and renamed["format"] == "napkin-journal/0.1"
              and renamed["ops"][1]["type"] == "new_board"
              and renamed["ops"][2]["type"] == "push_pull"
              and renamed["dropped"][0]["op"]["type"] == "new_board"
              and renamed["id_owners"]["pp1"] == "op:new_board"
              and renamed["id_owners"]["pp_d"] == "op:new_board",
              renamed)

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

        run_partdesign_and_refusal(td_path)

        # 5. H345: update_paths() requires explicit paths; CLI refuses default paths under test
        import subprocess
        for label, call_args in [("no args", ()), ("empty list", ([],))]:
            raised = False
            try:
                uof.update_paths(*call_args)
            except ValueError:
                raised = True
            check(f"update_paths({label}) raises ValueError", raised)

        cli_path = REPO_ROOT / "tools" / "UPDATE_OLD_FILES.py"
        py_bin = shutil.which("python3") or "python3"
        for marker in ("NAPKIN_TEST", "NAPKIN_TEST_LANE"):
            env = {k: v for k, v in os.environ.items() if not k.startswith("NAPKIN_")}
            env[marker] = "1"
            res = subprocess.run([py_bin, str(cli_path)], capture_output=True, text=True, env=env)
            check(f"UPDATE_OLD_FILES.py with no paths refuses when {marker}=1",
                  res.returncode != 0 and "refusing default paths" in res.stderr,
                  (res.returncode, res.stdout, res.stderr))

        cli_copy = td_path / "cli_copy.FCStd"
        _make_fcstd(cli_copy, {"ShopSketchRev": "1"})
        env = dict(os.environ, NAPKIN_TEST="1")
        res = subprocess.run([py_bin, str(cli_path), str(cli_copy)], capture_output=True, text=True, env=env)
        meta_cli, _ = _meta(cli_copy)
        check("UPDATE_OLD_FILES.py with explicit temp path succeeds under NAPKIN_TEST=1",
              res.returncode == 0 and "NapkinRev" in meta_cli and "ShopSketchRev" not in meta_cli,
              (res.returncode, res.stderr, meta_cli))

    print(f"UPDATE OLD FILES TESTS: {R[0]} passed, {R[1]} failed", flush=True)
    return 1 if R[1] else 0


sys.exit(run())
