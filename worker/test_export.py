# runner: python3 (it starts freecadcmd itself)
"""3D print export (H507): the `export_3mf` request writes a 3MF in millimetres, each board its own object, from FreeCAD's
mesher and exporter, into the output folder named after the model. A model with a cut, a fillet and a linked copy
exports every board; a selection exports just those; the file reads back with as many objects as boards, each one's
volume within the mesh tolerance of its solid; the model and its saved file are untouched.
  python3 worker/test_export.py   (TESTDIR=<folder> for its files; FREECAD=<freecadcmd> to override)"""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path
import os
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_link import Checks, Window, board_ops, fresh_model, start_worker, sync

tmp = os.path.abspath(os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-export-"))
os.makedirs(tmp, exist_ok=True)
checks = Checks("EXPORT")
check = checks.check
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


def read_3mf(path):
    """(unit, [volume mm3 per object]) from the file itself, the way a slicer reads it."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    volumes = []
    for obj in root.iter(NS + "object"):
        v = [(float(e.get("x")), float(e.get("y")), float(e.get("z"))) for e in obj.iter(NS + "vertex")]
        total = 0.0
        for t in obj.iter(NS + "triangle"):
            a, b, c = (v[int(t.get(k))] for k in ("v1", "v2", "v3"))
            total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
        volumes.append(abs(total))
    return root.get("unit"), volumes


def bounds_3mf(path):
    """(min, max) over every vertex of every object, as the file places them."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    v = [(float(e.get("x")), float(e.get("y")), float(e.get("z"))) for e in root.iter(NS + "vertex")]
    return [min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]


def read_glb(path):
    """(node count, min, max) of the positions, from the file itself."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    js = json.loads(data[20:20 + n])
    lo = [min(a["min"][i] for a in js["accessors"] if "min" in a) for i in range(3)]
    hi = [max(a["max"][i] for a in js["accessors"] if "max" in a) for i in range(3)]
    return len(js["nodes"]), lo, hi


def digest(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest() if os.path.exists(path) else None


def cache_lifetimes():
    """A reused shape key must not turn the previous document's b1 into this one's."""
    import shutil
    from unittest.mock import patch
    import weakref
    import export
    import session
    from board_kinds import BoardRef

    out = os.path.join(tmp, "cache-out")
    path = os.path.join(tmp, "cache.FCStd")
    plain = board_ops(300)
    top = {"body": "b1", "normal": [0, 0, 1], "point": [150, 50, 18]}
    cut = plain + [
        {"id": "r2", "type": "rect", "plane": {"on": top}, "size": [40, 40]},
        {"id": "cut1", "type": "push_pull", "target": {"rect": "r2"}, "distance": -6},
    ]

    def snapshot(s):
        board, = s.export(out)[0]
        glb = export.mesh_of("b1", s.model.body("b1"), s.model)
        return board, Path(out, "meshes", board["mesh"]).read_bytes(), glb

    def verify(s, width, pocket=False):
        warm = snapshot(s)
        # Force a cold comparison on the same native solid, including the viewport and GLB meshes.
        for cache in (export._ENTRY_CACHE, export._MESH_CACHE, export._MESH_FILES, s.frame_cache):
            cache.clear()
        cold = snapshot(s)
        board = cold[0]
        assert board["world_bbox"] == [0, 0, 0, width, 100, 18]
        assert board["volume_mm3"] == width * 100 * 18 - (40 * 40 * 6 if pocket else 0)
        assert [c["op"] for c in board["cuts"]] == (["cut1"] if pocket else [])
        assert warm == cold, (warm[0], board, warm[1] == cold[1], warm[2] == cold[2])
        with patch.object(session, "shape_fingerprint", side_effect=AssertionError("entry miss")), \
             patch.object(export, "shape_fingerprint", side_effect=AssertionError("mesh miss")):
            assert snapshot(s) == cold

    s = session.Session(path, fresh=True)
    s.sync(plain)
    verify(s, 300)
    s.sync(cut)
    verify(s, 300, True)
    s.save()
    # Simulate the allocator returning the same handle across close, reopen and undo-by-rebuild.
    with patch.object(BoardRef, "shape_key", return_value=("B", "Body", 123)):
        verify(s, 300, True)
        old = weakref.ref(s.model)
        s.close()
        del s
        assert old() is None
        other = session.Session(os.path.join(tmp, "other.FCStd"), fresh=True)
        other.sync(board_ops(120))
        verify(other, 120)
        s = session.Session(path)
        verify(s, 300, True)
        verify(other, 120)
        other.save()
        other.close()
        verify(s, 300, True)
        assert s.sync(plain)[0] == "rebuilt"
        verify(s, 300)
        shutil.copyfile(other.path, path)
        loaded, = s.reload_outside(out)["boards"]
        assert loaded["stock_frame"]["sizes"] == [120, 100, 18]
        verify(s, 120)
        s.close()
    print("Export cache lifetimes verified")


def native_plans():
    import FreeCAD as App
    import builtins
    builtins.App = App
    from journal_file import SAVE_SHA_KEY, is_napkin_save
    from session import Session

    path = Path(tmp, "plans.FCStd")
    s = Session(str(path), fresh=True)
    first = board_ops(300)
    both = first + board_ops(120, "r2", "b2", origin=(0, 400, 0))
    s.sync(first)
    page = s.prepare_plans()
    assert not page.KeepUpdated
    assert [v.Label for v in page.NapkinViews] == ["Front", "Top", "Right", "Iso"]
    assert [v.Label for v in page.Views if "DimExtent" in v.TypeId] == ["Width", "Height", "Depth"]
    assert all(v.Scale == page.Scale for v in page.NapkinViews) and 300 * page.Scale < 200
    manual = s.doc.copyObject(s.doc.Width, False)
    manual.Label = "Carpenter's dimension"
    page.addView(manual)
    s.sync(both)
    assert all(len(v.Source) == 2 for v in page.NapkinViews)
    s.sync(first)
    page = s.prepare_plans()
    assert all(len(v.Source) == 1 for v in page.NapkinViews)
    assert len(s.doc.findObjects("TechDraw::DrawPage")) == 1 and len(page.Views) == 8
    s.save()
    assert not page.KeepUpdated and is_napkin_save(path)
    s.close()
    # Real command-line FreeCAD re-saves without stamping any fresh digest (H830):
    # nothing changed, drawing view moved, Pad changed, and board renamed.
    native = App.openDocument(str(path))
    assert native.Plans.KeepUpdated and any(v.Label == "Carpenter's dimension" for v in native.Plans.Views)
    assert len(native.Plans.Views) == 8 and "Touched" not in native.Plans.State, native.Plans.State
    untouched = Path(tmp, "untouched.FCStd")
    native.recompute()
    native.saveCopy(str(untouched))
    edited = Path(tmp, "outside.FCStd")
    native.Front.X = 111
    native.recompute()
    native.saveCopy(str(edited))
    renamed = Path(tmp, "renamed.FCStd")
    old_label = native.Board.Label
    native.Board.Label = old_label + " renamed"
    native.recompute()
    native.saveCopy(str(renamed))
    native.Board.Label = old_label
    native.Pad.Length = 27
    native.recompute()
    mixed = Path(tmp, "mixed.FCStd")
    native.saveCopy(str(mixed))
    App.closeDocument(native.Name)
    s = Session(str(path))
    assert not s.doc.Plans.KeepUpdated and not s.external
    # On the same revision: plain re-save and moved view are drawings-only; Pad edit and rename are not.
    orig_bytes = path.read_bytes()
    for probe_file, want_drawings in [(untouched, True), (edited, True), (renamed, False), (mixed, False)]:
        path.write_bytes(probe_file.read_bytes())
        assert not is_napkin_save(path)
        info = s.freecad_save_info()
        assert info is not None and info["drawings_only"] == want_drawings, (probe_file.name, info)
    path.write_bytes(orig_bytes)
    s.file_sig = s.disk_sig()
    s.sync(both)
    s.save()
    for file, page_only in [(edited, True), (mixed, False)]:
        raw = file.read_bytes()
        path.write_bytes(raw)
        assert s.is_freecad_save()
        result = s.record_freecad_save(tmp)
        assert result["plans_merged"] == page_only
        key = "freecad-" + hashlib.sha256(raw).hexdigest()
        node = next(n for n in s.tree["branches"] if n["id"] == key)
        assert node["parent"] == first[-1]["id"] and s.doc.Front.X.Value == 111
        s.close()
        s = Session(str(path))
        assert s.restore_point("freecad_save", node["op"]["snapshot"]).data == raw and len(s.model.bodies()) == 2
        s.sync(first + [node["op"]])
        assert len(s.model.bodies()) == 1 and s.doc.Front.X.Value == 111
        assert abs(s.doc.Pad.Length.Value - (18 if page_only else 27)) < 0.001
        s.sync(both)
        assert len(s.model.bodies()) == 2 and abs(s.doc.Pad.Length.Value - 18) < 0.001
        assert s.doc.Front.X.Value == 111 and len(s.doc.Plans.Views) == 8
        s.save()
    s.close()

    # H830 / A77: restamp_models.py brings an old NapkinContentSha256 file to NapkinSaveSha256 on a copy,
    # keeps the untouched original beside it, and refuses a file changed outside Napkin.
    import shutil
    sys.path.insert(0, str(Path(HERE).parent / "tools"))
    import restamp_models
    old_path = Path(tmp, "legacy_stamp.FCStd")
    shutil.copy2(path, old_path)
    with zipfile.ZipFile(old_path, "r") as zin:
        root = ET.fromstring(zin.read("Document.xml"))
        mmap = root.find("./Properties/Property[@name='Meta']/Map")
        for item in list(mmap.findall("Item")):
            if item.get("key") in (SAVE_SHA_KEY, "NapkinContentSha256", "NapkinModelSha256"):
                mmap.remove(item)
        mmap.set("count", str(len(mmap.findall("Item"))))
        stripped = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        h = hashlib.sha256()
        for name in sorted(zin.namelist()):
            if restamp_models.napkin_extra(name):
                continue
            raw_m = stripped if name == "Document.xml" else zin.read(name)
            if name == "Document.xml":
                raw_m = restamp_models._legacy_strip_xml(raw_m)
            h.update(name.encode("utf-8") + b"\0" + str(len(raw_m)).encode("ascii") + b"\0" + raw_m)
        ET.SubElement(mmap, "Item", key="NapkinContentSha256", value=h.hexdigest())
        mmap.set("count", str(len(mmap.findall("Item"))))
        legacy_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        members = [(i, zin.read(i.filename)) for i in zin.infolist() if i.filename != "Document.xml"]
    with zipfile.ZipFile(old_path, "w", zipfile.ZIP_DEFLATED) as zout:
        zout.writestr("Document.xml", legacy_xml)
        for info, raw_m in members:
            zout.writestr(info, raw_m)
    old_bytes = old_path.read_bytes()
    assert not is_napkin_save(old_path)
    tampered = Path(tmp, "legacy_tampered.FCStd")
    with zipfile.ZipFile(old_path, "r") as zin, zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            raw_m = zin.read(info.filename)
            if info.filename == "Document.xml":
                raw_m = raw_m.replace(b'value="Board"', b'value="Tampered"', 1)
            zout.writestr(info, raw_m)
    tampered_before = tampered.read_bytes()
    st_bad, _ = restamp_models.restamp_file(tampered)
    assert st_bad == "refused" and tampered.read_bytes() == tampered_before
    st_ok, _ = restamp_models.restamp_file(old_path)
    backup = Path(str(old_path) + ".before-restamp")
    assert st_ok == "restamped" and backup.read_bytes() == old_bytes and is_napkin_save(old_path)
    assert restamp_models.restamp_file(old_path)[0] == "current"
    # New byte+CRC fingerprint catches even a 1-byte XML edit or member change.
    byte_bad = Path(tmp, "new_tampered.FCStd")
    with zipfile.ZipFile(old_path, "r") as zin, zipfile.ZipFile(byte_bad, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            raw_m = zin.read(info.filename)
            if info.filename == "Document.xml":
                raw_m = raw_m + b" "
            zout.writestr(info, raw_m)
    assert not is_napkin_save(byte_bad) and restamp_models.restamp_file(byte_bad)[0] == "refused"
    s_old = Session(str(old_path))
    assert not s_old.external and s_old.undo_floor == 0 and len(s_old.model.bodies()) == 2
    s_old.sync(first)
    assert len(s_old.model.bodies()) == 1
    s_old.close()
    print("Plans and both history lines restored")


def open_index():
    """H831: open_index.json in outdir speeds up opening without re-exporting, seeds caches for follow-up edits,
    falls back cleanly on all four failure modes, and matches cold export on William's door and 200 boards."""
    import FreeCAD as App
    import shutil
    from unittest.mock import patch
    import export
    import plane_fit
    import session

    def clear_caches():
        for c in (export._ENTRY_CACHE, export._MESH_CACHE, export._MESH_FILES,
                  export._GHOST_FILES, export._GHOST_EMPTY):
            c.clear()

    def max_num_diff(a, b):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            return abs(a - b)
        if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            return max((max_num_diff(x, y) for x, y in zip(a, b)), default=0.0)
        if isinstance(a, dict) and isinstance(b, dict) and set(a) == set(b):
            return max((max_num_diff(a[k], b[k]) for k in a), default=0.0)
        return 0.0 if a == b else float("inf")

    def mesh_counts(path):
        raw = Path(path).read_bytes()
        off = 0
        counts = []
        for _ in range(4):
            _, n = struct.unpack_from("<II", raw, off)
            counts.append(n)
            off += 8 + n * 12
        runs = []
        while off < len(raw):
            _, n = struct.unpack_from("<II", raw, off)
            runs.append(list(struct.unpack_from(f"<{n}i", raw, off + 8)))
            off += 8 + n * 4
        return counts, runs

    # 1. Placement (A44), zero-tessellation hit, follow-up cache seeding, broken_ties cleared, and 4 failure modes.
    model_dir = Path(tmp, "oi_model")
    model_dir.mkdir(exist_ok=True)
    mpath = model_dir / "pair.FCStd"
    out = Path(tmp, "oi_out")
    ops = board_ops(300) + board_ops(120, "r2", "b2", origin=(0, 200, 0))
    s = session.Session(str(mpath), fresh=True)
    s.sync(ops)
    s._broken_ties = {"b1": [{"id": "stale_tie"}]}
    s.export(str(out), write_boards=False, ties=s._live_ties)
    s.save(str(out))
    s.close()

    idx_path = out / export.OPEN_INDEX
    assert idx_path.is_file() and not (model_dir / export.OPEN_INDEX).exists(), "index only in outdir (A44)"
    idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
    assert all(b["broken_ties"] == [] for b in idx_data["boards"]), "broken_ties never persisted in open index"

    # Never written beside the model even when outdir == dirname(model).
    s_beside = session.Session(str(model_dir / "beside.FCStd"), fresh=True)
    s_beside.sync(board_ops(200))
    s_beside.export(str(model_dir), write_boards=False, ties=s_beside._live_ties)
    s_beside.save(str(model_dir))
    s_beside.close()
    assert not (model_dir / export.OPEN_INDEX).exists(), "index never written beside model"

    # Hit path: zero tessellation, zero shape_fingerprint, zero plane_fit.snapshot; follow-up move only meshes b1.
    clear_caches()
    s = session.Session(str(mpath))
    s.sync(ops)
    with patch.object(export, "_mesh_bytes", side_effect=AssertionError("should not tessellate on index hit")), \
         patch.object(export, "shape_fingerprint", side_effect=AssertionError("should not fingerprint mesh on hit")), \
         patch.object(session, "shape_fingerprint", side_effect=AssertionError("should not fingerprint entry on hit")), \
         patch.object(plane_fit, "snapshot", side_effect=AssertionError("should not snapshot frame on hit")):
        b_hit, _ = s.export(str(out), write_boards=False, ties=s._live_ties)
    assert len(b_hit) == 2 and all(b["broken_ties"] == [] for b in b_hit)

    mesh_calls = []
    real_mesh_bytes = export._mesh_bytes
    with patch.object(export, "_mesh_bytes", side_effect=lambda *a, **kw: (mesh_calls.append(1), real_mesh_bytes(*a, **kw))[1]):
        moved_ops = ops + [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [50, 0, 0]}]
        s.sync(moved_ops)
        b_moved, _ = s.export(str(out), write_boards=False, ties=s._live_ties)
    assert len(mesh_calls) == 1, f"expected 1 tessellation on follow-up move, got {len(mesh_calls)}"
    assert [b["world_bbox"] for b in b_moved if b["id"] == "b1"][0] == [50, 0, 0, 350, 100, 18]
    s.close()

    # Restore clean saved state + outdir for the 4 failure modes.
    shutil.rmtree(out)
    s = session.Session(str(mpath), fresh=True)
    s.sync(ops)
    b_ref, _ = s.export(str(out), write_boards=False, ties=s._live_ties)
    s.save(str(out))
    s.close()
    orig_fcstd = mpath.read_bytes()
    orig_idx = idx_path.read_bytes()

    def reopen_expect_fallback(subdir_out, expect_ops):
        clear_caches()
        calls = []
        s2 = session.Session(str(mpath))
        if not s2.external:
            s2.sync(expect_ops)
        with patch.object(export, "_mesh_bytes", side_effect=lambda *a, **kw: (calls.append(1), real_mesh_bytes(*a, **kw))[1]):
            res, _ = s2.export(str(subdir_out), write_boards=False, ties=s2._live_ties)
        s2.close()
        assert len(calls) == len(res) and len(calls) > 0, f"expected full fallback, got {len(calls)}/{len(res)}"
        return res

    # Failure 1: index from another worker version.
    bad_ver = json.loads(orig_idx)
    bad_ver["worker"] = "0" * 32
    idx_path.write_text(json.dumps(bad_ver), encoding="utf-8")
    b_fb1 = reopen_expect_fallback(out, ops)
    assert [b["id"] for b in b_fb1] == ["b1", "b2"]

    # Failure 2: a mesh file deleted (and 0-byte truncated mesh file).
    idx_path.write_bytes(orig_idx)
    victim = out / "meshes" / b_ref[0]["mesh"]
    victim.unlink()
    b_fb2 = reopen_expect_fallback(out, ops)
    assert (out / "meshes" / b_fb2[0]["mesh"]).stat().st_size > 0
    idx_path.write_bytes(orig_idx)
    (out / "meshes" / b_ref[0]["mesh"]).write_bytes(b"")
    reopen_expect_fallback(out, ops)

    # Failure 3: index cut short by a crash (truncated JSON) and missing required field.
    idx_path.write_bytes(orig_idx[:len(orig_idx) // 2])
    reopen_expect_fallback(out, ops)
    bad_fields = json.loads(orig_idx)
    bad_fields["boards"][0].pop("color")
    idx_path.write_text(json.dumps(bad_fields), encoding="utf-8")
    reopen_expect_fallback(out, ops)

    # Failure 4: file changed in FreeCAD -> old boards are NOT shown.
    idx_path.write_bytes(orig_idx)
    fc_doc = App.openDocument(str(mpath))
    fc_doc.Pad.Length = 30.0
    fc_doc.recompute()
    fc_doc.save()
    App.closeDocument(fc_doc.Name)
    b_fc = reopen_expect_fallback(out, ops)
    b1_fc = next(b for b in b_fc if b["id"] == "b1")
    assert b1_fc["world_bbox"][5] == 30.0, b1_fc["world_bbox"]
    mpath.write_bytes(orig_fcstd)

    # 2. Exact board-entry parity with vs without the index on William's door and on 200 boards.
    repo = Path(HERE).parent
    door_ops = [step["op"] for step in json.loads((repo / "tests" / "door" / "william-five-panel-door.json").read_text(encoding="utf-8"))["steps"]]
    fix = json.loads((repo / "tests" / "scenario_fixture.json").read_text(encoding="utf-8"))["ops"]
    big_ops = []
    for i in range(40):
        dx = 700.0 * i
        sfx = "" if i == 0 else f"_{i}"
        ren = lambda name, sfx=sfx: name + sfx
        for op in json.loads(json.dumps(fix)):
            op["id"] = ren(op["id"])
            if "body" in op:
                op["body"] = ren(op["body"])
            if "target" in op and "rect" in op["target"]:
                op["target"]["rect"] = ren(op["target"]["rect"])
            if "targets" in op:
                op["targets"] = [ren(t) for t in op["targets"]]
            if "new_ids" in op:
                op["new_ids"] = [ren(t) for t in op["new_ids"]]
            if "group" in op:
                op["group"] = ren(op["group"])
            if "cut" in op:
                op["cut"] = {"body": ren(op["cut"]["body"]), "op": ren(op["cut"]["op"])}
            pl = op.get("plane")
            if pl:
                if "origin" in pl:
                    pl["origin"][0] += dx
                if "on" in pl:
                    pl["on"]["body"] = ren(pl["on"]["body"])
                    pl["on"]["point"][0] += dx
                if "point" in pl:
                    pl["point"][0] += dx
            big_ops.append(op)
        big_ops.append({"id": ren("hide_shelf2"), "type": "hide", "targets": [ren("shelf2")], "hidden": True})

    for label, model_ops, want_count in (("door", door_ops, 17), ("big200", big_ops, 200)):
        p = Path(tmp, f"oi_{label}.FCStd")
        out_idx = Path(tmp, f"oi_{label}_idx")
        out_cold = Path(tmp, f"oi_{label}_cold")
        s = session.Session(str(p), fresh=True)
        s.sync(model_ops)
        s.export(str(out_idx), write_boards=False, ties=s._live_ties)
        s.save(str(out_idx))
        s.close()

        # First reopen (from live-built save): index hit vs cold export.
        clear_caches()
        s_hit = session.Session(str(p))
        s_hit.sync(model_ops)
        with patch.object(export, "_mesh_bytes", side_effect=AssertionError(f"{label} should hit index")):
            b_with, _ = s_hit.export(str(out_idx), write_boards=False, ties=s_hit._live_ties)
        s_hit.close()

        clear_caches()
        s_cold = session.Session(str(p))
        s_cold.sync(model_ops)
        b_without, _ = s_cold.export(str(out_cold), write_boards=False, ties=s_cold._live_ties)
        s_cold.dirty = True
        s_cold.save(str(out_cold))
        s_cold.close()

        assert len(b_with) == len(b_without) == want_count, (label, len(b_with), len(b_without))
        for a, b in zip(b_with, b_without):
            other = [k for k in set(a) | set(b) if k not in ("stock_frame", "mesh") and a.get(k) != b.get(k)]
            assert not other, (label, a["id"], other)
            assert max_num_diff(a["stock_frame"], b["stock_frame"]) < 1e-9, (label, a["id"])
            assert mesh_counts(out_idx / "meshes" / a["mesh"]) == mesh_counts(out_cold / "meshes" / b["mesh"]), (label, a["id"])

        # Second reopen (from reopened & saved file): 100% exact equality including mesh names and stock_frame.
        out_cold2 = Path(tmp, f"oi_{label}_cold2")
        clear_caches()
        s_hit2 = session.Session(str(p))
        s_hit2.sync(model_ops)
        with patch.object(export, "_mesh_bytes", side_effect=AssertionError(f"{label} second open should hit index")):
            b_with2, _ = s_hit2.export(str(out_cold), write_boards=False, ties=s_hit2._live_ties)
        s_hit2.close()

        clear_caches()
        s_cold2 = session.Session(str(p))
        s_cold2.sync(model_ops)
        b_without2, _ = s_cold2.export(str(out_cold2), write_boards=False, ties=s_cold2._live_ties)
        s_cold2.close()
        assert b_with2 == b_without2, f"{label} second-reopen entries differed"

    print("Open index verified")


if "--native-plans" in sys.argv:
    native_plans()
    cache_lifetimes()
    open_index()
    sys.exit(0)

native = subprocess.run([sys.executable, os.path.join(HERE, "../tools/freecad_probe.py"), __file__, "--native-plans"],
                        env={**os.environ, "TESTDIR": tmp}, capture_output=True, text=True)
check("export caches agree with cold output after edits, key collisions, swaps, reopen and rebuild",
      native.returncode == 0 and "Export cache lifetimes verified" in native.stdout, (native.stdout + native.stderr)[-2400:])
check("native Plans survive sync, undo and reopen, and both kinds of outside save restore",
      "Plans and both history lines restored" in native.stdout,
      (native.stdout + native.stderr)[-2400:])
check("open index hits without tessellating, seeds caches, falls back on all 4 faults, and matches on door + 200 boards",
      "Open index verified" in native.stdout,
      (native.stdout + native.stderr)[-2400:])


worker = start_worker(os.path.join(tmp, "worker"))
try:
    model = fresh_model(tmp, "print_me")
    out = model + "-out"
    w = Window(worker.port)
    w.ask({"cmd": "open", "model": model, "fresh": True}, "open")
    top = {"body": "b1", "normal": [0, 0, 1], "point": [150, 50, 18]}
    ops = board_ops(300) + [
        {"id": "r2", "type": "rect", "plane": {"on": top}, "size": [40, 40]},
        {"id": "cut1", "type": "push_pull", "target": {"rect": "r2"}, "distance": -6},
        {"id": "f1", "type": "fillet", "radius": 3, "targets": [{"body": "b1", "a": [0, 0, 18], "b": [300, 0, 18]}]},
        {"id": "cp", "type": "move", "targets": ["b1"], "vector": [0, 150, 0], "copy": True, "new_ids": ["b2"]},
    ] + board_ops(120, "r3", "b3", origin=(0, 400, 0))
    reply = sync(w, model, ops, out)
    statuses = [o["status"] for o in reply["result"]["ops"]]
    check("the model builds: a cut, a fillet, a linked copy and a second board", set(statuses) == {"ok"}, statuses)
    boards = sorted(b["id"] for b in reply["result"]["boards"])
    flushed = w.ask({"cmd": "flush"}, "flush")           # settle the save, then watch nothing changes
    saved_before = digest(model)

    r = w.ask({"cmd": "export_3mf", "seq": 41, "model": model, "outdir": out}, "export_3mf")
    path = (r or {}).get("path", "")
    check("whole model: the file is written into the output folder, named after the model",
          r and r["ok"] and path == os.path.join(out, "print_me.3mf") and os.path.exists(path), r)
    ticks = [m for m in w.extra if m.get("cmd") == "export_progress" and m.get("what") == "3mf"]
    w.extra[:] = [m for m in w.extra if m not in ticks]
    check("the 3MF reports each board before it's meshed (H521): done 0, 1, 2 of 3",
          [(t["done"], t["total"]) for t in ticks] == [(0, 3), (1, 3), (2, 3)], ticks)
    check("each count and the reply carry the request's seq: the window tells two exports apart by it (H887)",
          [t["seq"] for t in ticks] + [r["seq"]] == [41] * 4, (ticks, r["seq"]))
    unit, vols = read_3mf(path) if os.path.exists(path) else (None, [])
    check("it is in millimetres", unit == "millimeter", unit)
    check("every board is its own object, the linked copy included", len(vols) == len(boards) == r["objects"] == 3, (boards, vols))
    want = sorted(b["volume_mm3"] for b in r["boards"])
    tol = [abs(a - b) <= max(0.002 * b, 1.0) for a, b in zip(sorted(vols), want)]
    check("each object's volume is within the mesh tolerance of the board's solid", tol and all(tol), (sorted(vols), want))
    check("the cut and the fillet took material off (the board is under its plain block)",
          min(want) > 0 and sorted(want)[-1] < 300 * 100 * 18, want)

    lo3, hi3 = bounds_3mf(path)
    r2 = w.ask({"cmd": "export_3mf", "model": model, "outdir": out, "targets": ["b3"]}, "export_3mf")
    unit2, vols2 = read_3mf(r2["path"])
    check("a selection exports only those boards", r2["ok"] and r2["objects"] == 1 and len(vols2) == 1
          and abs(vols2[0] - 120 * 100 * 18) < 1.0, (r2["objects"], vols2))

    check("the model sits at the bed's centre: footprint centred on X and Y, lowest point at Z = 0",
          abs(lo3[0] + hi3[0]) < 0.01 and abs(lo3[1] + hi3[1]) < 0.01 and abs(lo3[2]) < 0.01 and hi3[2] > 17, (lo3, hi3))
    check("the boards keep their relative positions (300 long; b3 ends 500 from b1's start in Y)",
          abs((hi3[0] - lo3[0]) - 300) < 0.1 and abs((hi3[1] - lo3[1]) - 500) < 0.1, (lo3, hi3))

    long_name = fresh_model(tmp, "wall mount")
    w3 = Window(worker.port)
    w3.ask({"cmd": "open", "model": long_name, "fresh": True}, "open")
    sync(w3, long_name, board_ops(120), long_name + "-out")
    shared = os.path.join(tmp, "shared-out")
    ra = w3.ask({"cmd": "export_3mf", "model": long_name, "outdir": shared}, "export_3mf")
    check("a model called 'wall mount' exports as wall_mou.3mf (underscores, 8 characters)",
          ra and ra["ok"] and os.path.basename(ra["path"]) == "wall_mou.3mf" and os.path.exists(ra["path"]), ra)
    ra2 = w3.ask({"cmd": "export_3mf", "model": long_name, "outdir": shared}, "export_3mf")
    check("the same model again overwrites its own file", ra2 and os.path.basename(ra2["path"]) == "wall_mou.3mf", ra2)
    other = fresh_model(tmp, "wall mounted")
    w4 = Window(worker.port)
    w4.ask({"cmd": "open", "model": other, "fresh": True}, "open")
    sync(w4, other, board_ops(120), other + "-out")
    rb = w4.ask({"cmd": "export_3mf", "model": other, "outdir": shared}, "export_3mf")
    check("another model with the same 8 characters gets a digit instead of overwriting",
          rb and rb["ok"] and os.path.basename(rb["path"]) == "wall_mo1.3mf" and os.path.exists(os.path.join(shared, "wall_mou.3mf")), rb)
    w3.ask({"cmd": "bye"}, "bye")
    w4.ask({"cmd": "bye"}, "bye")

    r3 = w.ask({"cmd": "export_3mf", "model": model, "outdir": out, "targets": ["nope"]}, "export_3mf")
    check("nothing to print says so and writes nothing new", r3 and not r3["ok"] and "no boards" in r3.get("error", ""), r3)

    rw = w.ask({"cmd": "export_web", "model": model, "outdir": out}, "export_web")
    folder = (rw or {}).get("folder", "")
    check("web model: a folder named after the model with model.glb and index.html",
          rw and rw["ok"] and folder == os.path.join(out, "print_me_web")
          and os.path.exists(os.path.join(folder, "model.glb")) and os.path.exists(os.path.join(folder, "index.html")), rw)
    ticks = [m for m in w.extra if m.get("cmd") == "export_progress" and m.get("what") == "web"]
    w.extra[:] = [m for m in w.extra if m not in ticks]
    check("the browser model reports each board meshed (H521): the last one is 3 of 3",
          [(t["done"], t["total"]) for t in ticks] == [(1, 3), (2, 3), (3, 3)], ticks)
    nodes, lo, hi = read_glb(os.path.join(folder, "model.glb"))
    check("the glb has one node per board", nodes == len(boards) == rw["objects"], (nodes, boards))
    # b1 300x100x18 at the origin, b2 its copy 150 mm along Y, b3 120x100x18 at y=400: metres, Y up (z -> y, y -> -z)
    want_lo, want_hi = [0, 0, -0.5], [0.3, 0.018, 0.0]
    check("the glb's bounds match the model's (metres, Y up)",
          all(abs(a - b) < 0.002 for a, b in zip(lo + hi, want_lo + want_hi)), (lo, hi))
    page = open(os.path.join(folder, "index.html"), encoding="utf-8").read()
    check("the page carries its viewer and the model inline, and fetches nothing from the web",
          "customElements.define" in page and "<model-viewer" in page and "atob(" in page
          and not re.search(r'(src|href)="https?:', page), len(page))
    check("the page says Loading… until the model appears", 'id="wait">Loading…' in page and '"load"' in page)
    check("the viewer's licence is copied in", os.path.exists(os.path.join(folder, "LICENSE-model-viewer.txt")))

    glb = os.path.join(out, "model.glb")
    check("a save does not write model.glb before a render asks", not os.path.exists(glb), glb)
    rg = w.ask({"cmd": "export_glb", "model": model, "outdir": out}, "export_glb")
    check("for a render: model.glb is written on request, one node per board",
          rg and rg["ok"] and rg["path"] == glb and os.path.exists(glb) and read_glb(glb)[0] == len(boards) == rg["objects"], rg)
    empty = fresh_model(tmp, "empty")
    w2 = Window(worker.port)
    w2.ask({"cmd": "open", "model": empty, "fresh": True}, "open")
    re_ = w2.ask({"cmd": "export_glb", "model": empty, "outdir": empty + "-out"}, "export_glb")
    check("a model with no boards says so", re_ and not re_["ok"] and "no boards to render" in re_.get("error", ""), re_)
    w2.ask({"cmd": "bye"}, "bye")

    time.sleep(0.6)
    flushed2 = w.ask({"cmd": "flush"}, "flush")
    check("exporting changes nothing: no save follows and the saved file is the same",
          not flushed2["saved"] and digest(model) == saved_before, (flushed2, saved_before, digest(model)))
    again = sync(w, model, ops, out)
    check("the same ops sync as before (history untouched)", again["result"]["how"] == "nothing", again["result"].get("how"))
    w.ask({"cmd": "bye"}, "bye")
finally:
    worker.stop()
sys.exit(checks.done())
