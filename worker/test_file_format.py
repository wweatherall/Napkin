"""Tests for Napkin's single file-format check (`NapkinFormat`, A77, H841) and `tools/stamp_format.py`.

Covers:
- Current-format Napkin files open cleanly and write `NapkinFormat == str(FILE_FORMAT)`.
- Older Napkin files (missing `NapkinFormat` with Napkin/ShopSketch Meta, older `NapkinFormat`, or legacy
  sidecar) are refused with `OLD_FILE_MSG` and left byte-for-byte untouched.
- Newer Napkin files (`NapkinFormat > FILE_FORMAT`) are refused with `NEW_FILE_MSG` and left untouched.
- Hand-made FreeCAD files (no Napkin Meta, H834) still open cleanly.
- FreeCAD-edited current-format Napkin files (H837) still open as external with FreeCAD changes noticed.
- Damaged files raise an invalid/damaged project error, not `OLD_FILE_MSG`.
- `tools/stamp_format.py` stamps unmodified Napkin saves (keeping `is_napkin_save == True`) and FreeCAD-edited
  Napkin saves (keeping `is_napkin_save == False`), backs up originals, and refuses old layouts / plain FreeCAD.

Run:
  freecadcmd worker/test_file_format.py
"""
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = Path(HERE).parent
sys.path.insert(0, HERE)
sys.path.insert(0, str(REPO / "tools"))
import test_load  # noqa: F401
import FreeCAD as App
import Part

from common import OpError
from journal_file import FILE_FORMAT, FORMAT_KEY, NEW_FILE_MSG, OLD_FILE_MSG, is_napkin_save, read_meta
from session import Session
from test_link import board_ops, freecad_save
import stamp_format

passed = 0
failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print(f"FAIL {name}  {detail}", flush=True)


def try_open(path):
    try:
        s = Session(str(path))
        info = (True, len(s.model.bodies()), len(s.applied), s.undo_floor, s.external)
        s.close()
        return info
    except Exception as e:
        return (False, type(e).__name__, str(e))


def main():
    with tempfile.TemporaryDirectory(prefix="napkin-format-") as td:
        td = Path(td)

        # 1. Fresh save writes NapkinFormat and opens cleanly.
        cur = td / "current.FCStd"
        s = Session(str(cur), fresh=True)
        s.sync(board_ops(100))
        s.save()
        s.close()
        meta = read_meta(str(cur))
        check("saved file carries NapkinFormat == str(FILE_FORMAT)",
              meta.get(FORMAT_KEY) == str(FILE_FORMAT), meta)
        check("saved file reopens cleanly as Napkin's own",
              try_open(cur) == (True, 1, 2, 0, False), try_open(cur))

        # 2. Missing NapkinFormat (older Napkin file) -> refused with OLD_FILE_MSG, untouched on disk.
        old = td / "old_missing.FCStd"
        shutil.copy2(cur, old)
        freecad_save(str(old), NapkinFormat=None)
        old_bytes = old.read_bytes()
        res = try_open(old)
        check("older Napkin file without NapkinFormat is refused with OLD_FILE_MSG and untouched",
              res == (False, "OpError", OLD_FILE_MSG) and old.read_bytes() == old_bytes, res)

        # 3. Older integer format (NapkinFormat=0) -> refused with OLD_FILE_MSG, untouched.
        old0 = td / "old_zero.FCStd"
        shutil.copy2(cur, old0)
        freecad_save(str(old0), NapkinFormat="0")
        old0_bytes = old0.read_bytes()
        res = try_open(old0)
        check("older NapkinFormat=0 is refused with OLD_FILE_MSG and untouched",
              res == (False, "OpError", OLD_FILE_MSG) and old0.read_bytes() == old0_bytes, res)

        # 4. Newer integer format (NapkinFormat=99) -> refused with NEW_FILE_MSG, untouched.
        newer = td / "newer.FCStd"
        shutil.copy2(cur, newer)
        freecad_save(str(newer), NapkinFormat="99")
        newer_bytes = newer.read_bytes()
        res = try_open(newer)
        check("newer NapkinFormat=99 is refused with NEW_FILE_MSG and untouched",
              res == (False, "OpError", NEW_FILE_MSG) and newer.read_bytes() == newer_bytes, res)

        # 5. Legacy sidecar beside a file -> refused with OLD_FILE_MSG, neither file touched.
        side_dir = td / "sidecar"
        side_dir.mkdir()
        side_fc = side_dir / "m.FCStd"
        shutil.copy2(cur, side_fc)
        side_json = side_dir / "m.napkin.json"
        side_json.write_text('{"format":"napkin-journal/0.1","ops":[]}')
        fc_before, j_before = side_fc.read_bytes(), side_json.read_bytes()
        res = try_open(side_fc)
        check("legacy .napkin.json sidecar is refused with OLD_FILE_MSG and nothing touched",
              res == (False, "OpError", OLD_FILE_MSG)
              and side_fc.read_bytes() == fc_before and side_json.read_bytes() == j_before, res)

        # 6. Hand-made FreeCAD file (no Napkin Meta, H834) still opens cleanly.
        fc_path = td / "freecad_made.FCStd"
        doc = App.newDocument("HandMade")
        box = doc.addObject("Part::Box", "Box")
        box.Length, box.Width, box.Height = 50, 40, 20
        doc.recompute()
        doc.saveAs(str(fc_path))
        App.closeDocument(doc.Name)
        check("hand-made FreeCAD file still opens cleanly (H834)",
              try_open(fc_path) == (True, 0, 0, 0, True), try_open(fc_path))

        # 7. FreeCAD edit on a current-format Napkin file still opens as external (H837).
        fc_ed = td / "freecad_edited.FCStd"
        shutil.copy2(cur, fc_ed)
        freecad_save(str(fc_ed))
        check("FreeCAD-saved current Napkin file opens as external with undo floor (H837)",
              try_open(fc_ed) == (True, 1, 2, 2, True), try_open(fc_ed))

        # 8. Damaged file is NOT misclassified as OLD_FILE_MSG.
        bad = td / "damaged.FCStd"
        bad.write_bytes(b"not a zip at all")
        res = try_open(bad)
        check("damaged file fails as damaged, not OLD_FILE_MSG",
              not res[0] and res[2] != OLD_FILE_MSG, res)

        # 9. tools/stamp_format.py on unmodified old-format Napkin save -> stays unmodified (external=False).
        unmod = td / "unmod_pre_format.FCStd"
        shutil.copy2(cur, unmod)
        # Strip NapkinFormat and re-stamp NapkinSaveSha256 (how H830 main wrote files).
        import xml.etree.ElementTree as ET
        from journal_file import stamp_document_xml
        with zipfile.ZipFile(unmod, "r") as zin:
            root = ET.fromstring(zin.read("Document.xml"))
            mmap = root.find("./Properties/Property[@name='Meta']/Map")
            for it in list(mmap.findall("Item")):
                if it.get("key") == FORMAT_KEY:
                    mmap.remove(it)
            mmap.set("count", str(len(mmap.findall("Item"))))
            new_xml = stamp_document_xml(zin, root)
            others = [(i, zin.read(i.filename)) for i in zin.infolist() if i.filename != "Document.xml"]
        with zipfile.ZipFile(unmod, "w", zipfile.ZIP_DEFLATED) as zout:
            zout.writestr("Document.xml", new_xml)
            for i, d in others:
                zout.writestr(i, d)
        check("pre-format unmodified file is refused before stamping",
              try_open(unmod) == (False, "OpError", OLD_FILE_MSG))
        unmod_before = unmod.read_bytes()
        st, detail = stamp_format.stamp_file(unmod)
        bak = Path(str(unmod) + ".before-format-stamp")
        check("stamp_format stamps unmodified file, keeps backup, and preserves Napkin save state",
              st == "stamped" and bak.read_bytes() == unmod_before
              and is_napkin_save(unmod) and try_open(unmod) == (True, 1, 2, 0, False),
              (st, detail, try_open(unmod)))
        check("stamp_format reports current on an already-stamped file",
              stamp_format.stamp_file(unmod)[0] == "current")

        # 10. tools/stamp_format.py on FreeCAD-edited pre-format Napkin file (like wall mount.FCStd) -> stays external!
        wm = td / "wall_mount_like.FCStd"
        shutil.copy2(old, wm)   # freecad_save stripped NapkinFormat and changed Document.xml
        check("FreeCAD-edited pre-format file is not a Napkin save before stamping", not is_napkin_save(wm))
        st_wm, detail_wm = stamp_format.stamp_file(wm)
        check("stamp_format stamps FreeCAD-edited Napkin file without making it look Napkin-saved",
              st_wm == "stamped" and not is_napkin_save(wm) and try_open(wm) == (True, 1, 2, 2, True),
              (st_wm, detail_wm, is_napkin_save(wm), try_open(wm)))

        # 11. tools/stamp_format.py refuses plain FreeCAD files and old-layout backups in plain words.
        st_fc, det_fc = stamp_format.stamp_file(fc_path)
        check("stamp_format refuses plain FreeCAD file in words",
              st_fc == "refused" and "FreeCAD" in det_fc, (st_fc, det_fc))
        old_arr = REPO / "04_Napkin_Drawings" / "old-layout-backup" / "Old group row.FCStd"
        arr_copy = td / "old_group_row.FCStd"
        shutil.copy2(old_arr, arr_copy)
        arr_before = arr_copy.read_bytes()
        st_old, det_old = stamp_format.stamp_file(arr_copy)
        check("stamp_format refuses old App::Placement layout and leaves bytes untouched",
              st_old == "refused" and "old layout" in det_old and arr_copy.read_bytes() == arr_before,
              (st_old, det_old))

    print(f"\nFILE FORMAT TESTS: {passed} passed, {failed} failed", flush=True)
    os._exit(1 if failed else 0)


main()
