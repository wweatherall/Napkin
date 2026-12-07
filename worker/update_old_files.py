"""One-time updater for pre-H199/H204 saved files (.FCStd and .json) (T159, T139, A43, G09); session.py reads its old-name tables to refuse a file not yet updated.

Rewrites:
- `property_edit` with `mode` in (`plane_fit`, `replace_fit`) -> `fit` / `unfit` (T162)
- `push_pull` with `body` (or free rect/region without `body`) -> `new_board` (`edge_fit` -> `fit`)
- `push_pull` with `resize_stock: true` on a face -> `resize_stock` (T159, I74)
- `status.json` `push_pull` entries that created a body -> `new_board`
- `ShopSketch*` Meta keys, `ShopSketchFloor.FCStd`, `shopsketch-journal/0.1`, and `.shopsketch.json` sidecars -> Napkin (T139)
- a pre-A42 `<model>.napkin.json` (and `<model>.floor.FCStd`) beside a model -> folded into the .FCStd as Napkin's
  first save after opening would (`fold_legacy_journal`, A44); then the side files (`legacy_sidecars`) go

Reports and leaves untouched:
- `push_pull` with `edge_fit` on a face (H198's old shape)

Pure Python (no FreeCAD import required). Writes atomically via temp file + os.replace."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from journal_file import JOURNAL_FORMAT, validate_journal

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATHS = ("examples", "tests/reference", "04_Napkin_Drawings", "models")   # not tests/legacy_one_file: a fixture

META_KEY_RENAMES = {
    "ShopSketchOps": "NapkinOps",
    "ShopSketchRev": "NapkinRev",
    "ShopSketchJournal": "NapkinJournal",
    "ShopSketchUnits": "NapkinUnits",
    "ShopSketchContentSha256": "NapkinContentSha256",
}
ZIP_ENTRY_RENAMES = {
    "ShopSketchFloor.FCStd": "NapkinFloor.FCStd",
}
OLD_SIDECAR_SUFFIX = ".shopsketch.json"


def legacy_sidecars(model_path):
    """Side files of the pre-A42 file-and-journal layout: session.py refuses a model with any of them (A44)."""
    base, ext = os.path.splitext(str(model_path))
    return {
        "journal": base + ".napkin.json",
        "saving_journal": base + ".napkin.saving.json",
        "prev_file": base + ".prev" + ext,
        "prev_journal": base + ".napkin.prev.json",
        "floor_file": base + ".floor" + ext,
    }


def _v_sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _v_add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def _v_scale(v, s):
    return [v[0] * s, v[1] * s, v[2] * s]


def _v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _v_unit(v):
    import math
    n = math.sqrt(_v_dot(v, v))
    return [v[0] / n, v[1] / n, v[2] / n] if n > 1e-12 else [0.0, 0.0, 1.0]


def _rect_frame(op):
    pl = op.get("plane") or {}
    n = _v_unit(pl.get("normal") or [0.0, 0.0, 1.0])
    x_raw = pl.get("x")
    if not x_raw:
        x_raw = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    x = _v_unit(_v_sub(x_raw, _v_scale(n, _v_dot(x_raw, n))))
    y = _v_unit(_v_cross(n, x))
    return list(pl.get("origin") or [0.0, 0.0, 0.0]), [x, y, n], list(op.get("size") or [0.0, 0.0])


def _face_ref_for_int(frame, face):
    if frame is None or not isinstance(face, int) or isinstance(face, bool) or not (0 <= face <= 5):
        return None
    origin, axes, sizes = frame
    idx, pos = divmod(face, 2)
    n = axes[idx]
    pt = _v_add(origin, _v_scale(n, sizes[idx])) if pos else list(origin)
    outward = list(n) if pos else _v_scale(n, -1.0)
    return {"normal": outward, "point": pt}


def upgrade_op(op, free_rects=None, board_planes=None):
    """Upgrade a single op dict. Returns (new_op, note_or_None)."""
    if not isinstance(op, dict):
        return op, None
    t = op.get("type")
    upgraded = op
    if t == "property_edit":
        mode = op.get("mode")
        if mode in ("plane_fit", "replace_fit"):
            upgraded = {k: v for k, v in op.items() if k != "mode"}
            upgraded["type"] = "fit" if mode == "plane_fit" else "unfit"
        else:
            return op, None
    elif t == "push_pull":
        tgt = op.get("target") if isinstance(op.get("target"), dict) else {}
        if op.get("resize_stock") and "face" in tgt and "region" not in tgt and not op.get("body"):
            upgraded = {k: v for k, v in op.items() if k != "resize_stock"}
            upgraded["type"] = "resize_stock"
            return upgraded, None
        if op.get("edge_fit") and "face" in tgt and "region" not in tgt and not op.get("body"):
            return op, "push_pull with edge_fit on face left as is"
        is_free_rect = "rect" in tgt and "region" not in tgt and free_rects is not None and tgt["rect"] in free_rects
        is_free_region = "region" in tgt and "face" not in tgt and "rect" not in tgt
        if op.get("body") or is_free_rect or is_free_region:
            upgraded = {}
            for k, v in op.items():
                if k == "edge_fit":
                    upgraded["fit"] = v
                else:
                    upgraded[k] = v
            upgraded["type"] = "new_board"
            if not upgraded.get("body"):
                upgraded["body"] = f"{op.get('id', 'nb')}_body"

    ut = upgraded.get("type")
    if ut == "fit" and isinstance(upgraded.get("face"), int):
        fref = _face_ref_for_int((board_planes or {}).get(upgraded.get("target_body")), upgraded["face"])
        if fref is None:
            return upgraded, "fit with integer face left as is"
        upgraded = {**upgraded, "face": fref}
        return upgraded, None
    if ut == "new_board" and isinstance(upgraded.get("fit"), dict) and isinstance(upgraded["fit"].get("face"), int):
        fit = upgraded["fit"]
        fref = _face_ref_for_int((board_planes or {}).get(fit.get("target_body")), fit["face"])
        if fref is None:
            return upgraded, "new_board fit with integer face left as is"
        upgraded = {**upgraded, "fit": {**fit, "face": fref}}
        return upgraded, None
    return upgraded, None


def _free_rects_in(ops):
    free = set()
    for op in ops:
        if isinstance(op, dict) and op.get("type") in ("rect", "circle", "polygon", "line", "arc"):
            pl = op.get("plane")
            if isinstance(pl, dict) and not pl.get("on"):
                if op.get("id"):
                    free.add(op["id"])
    return free


def _upgrade_op_list(ops, path_str, warnings):
    free_rects = _free_rects_in(ops)
    rects = {}
    board_planes = {}
    out = []
    changed = False
    for op in ops:
        new_op, note = upgrade_op(op, free_rects=free_rects, board_planes=board_planes)
        if note:
            oid = op.get("id", "?") if isinstance(op, dict) else "?"
            warnings.append(f"{path_str}: {oid}: {note}")
        if new_op != op:
            changed = True
        if isinstance(new_op, dict):
            nt = new_op.get("type")
            if nt == "rect" and new_op.get("id"):
                rects[new_op["id"]] = _rect_frame(new_op)
            elif nt == "new_board" and new_op.get("body"):
                tgt = new_op.get("target") or {}
                rid = tgt.get("rect")
                if rid in rects:
                    ro, rax, rsz = rects[rid]
                    d = float(new_op.get("distance", 0.0))
                    org = _v_add(ro, _v_scale(rax[2], d)) if d < 0 else list(ro)
                    board_planes[new_op["body"]] = (org, rax, [rsz[0], rsz[1], abs(d)])
            elif nt == "move" and not new_op.get("copy") and isinstance(new_op.get("vector"), list):
                vec = new_op["vector"]
                for bid in new_op.get("targets") or []:
                    if bid in board_planes:
                        bo, bax, bsz = board_planes[bid]
                        board_planes[bid] = (_v_add(bo, vec), bax, bsz)
        out.append(new_op)
    return out, changed


def _upgrade_journal_obj(data, path_str, warnings):
    """Upgrade a journal/oplog dict in place of a copy. Returns (new_data, changed)."""
    if not isinstance(data, dict) or not isinstance(data.get("ops"), list):
        return data, False

    # status.json format: ops are OpStatus dicts with "status" and "changed"
    if "oplog" in data and all(isinstance(o, dict) and "status" in o for o in data["ops"]):
        seen_bodies = set()
        new_ops = []
        changed = False
        for entry in data["ops"]:
            new_entry = dict(entry)
            if entry.get("type") == "push_pull":
                ch = entry.get("changed") or []
                if any(b not in seen_bodies for b in ch):
                    new_entry["type"] = "new_board"
                    changed = True
                seen_bodies.update(ch)
            elif entry.get("type") in ("new_board", "move", "mirror"):
                seen_bodies.update(entry.get("changed") or [])
            new_ops.append(new_entry)
        if not changed:
            return data, False
        out = dict(data)
        out["ops"] = new_ops
        return out, True

    new_ops, ops_changed = _upgrade_op_list(data["ops"], path_str, warnings)
    changed = ops_changed
    out = dict(data)
    out["ops"] = new_ops
    if out.get("format") == "shopsketch-journal/0.1":
        out["format"] = "napkin-journal/0.1"
        changed = True

    if isinstance(data.get("dropped"), list):
        free_rects = _free_rects_in(data["ops"])
        new_dropped = []
        for entry in data["dropped"]:
            if isinstance(entry, dict) and isinstance(entry.get("op"), dict):
                nop, note = upgrade_op(entry["op"], free_rects=free_rects)
                if note:
                    warnings.append(f"{path_str}: {entry['op'].get('id', '?')}: {note}")
                if nop != entry["op"]:
                    changed = True
                    new_dropped.append({**entry, "op": nop})
                else:
                    new_dropped.append(entry)
            else:
                nop, note = upgrade_op(entry, free_rects=free_rects)
                if note:
                    oid = entry.get("id", "?") if isinstance(entry, dict) else "?"
                    warnings.append(f"{path_str}: {oid}: {note}")
                if nop != entry:
                    changed = True
                new_dropped.append(nop)
        out["dropped"] = new_dropped

    if isinstance(data.get("status"), list) and len(data["status"]) == len(new_ops):
        new_status = []
        for st, op in zip(data["status"], new_ops):
            if isinstance(st, dict) and isinstance(op, dict) and "type" in st and st["type"] != op.get("type"):
                changed = True
                new_status.append({**st, "type": op["type"]})
            else:
                new_status.append(st)
        out["status"] = new_status

    if isinstance(data.get("id_owners"), dict):
        owners = dict(data["id_owners"])
        all_ops = list(new_ops)
        for d in out.get("dropped", []):
            all_ops.append(d["op"] if isinstance(d, dict) and isinstance(d.get("op"), dict) else d)
        for op in all_ops:
            if isinstance(op, dict) and op.get("id") and op.get("type"):
                oid = op["id"]
                want = "op:" + op["type"]
                if oid in owners and owners[oid] != want:
                    owners[oid] = want
                    changed = True
        out["id_owners"] = owners

    return (out, True) if changed else (data, False)


def _atomic_write_bytes(path, data_bytes):
    path = Path(path)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _strip_content_sha_from_xml(doc_xml_bytes):
    root = ET.fromstring(doc_xml_bytes)
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    if meta_map is not None:
        for item in list(meta_map.findall("Item")):
            if item.get("key") in ("ShopSketchContentSha256", "NapkinContentSha256"):
                meta_map.remove(item)
        meta_map.set("count", str(len(meta_map.findall("Item"))))
    return ET.canonicalize(ET.tostring(root, encoding="unicode")).encode("utf-8")


def _compute_content_sha256(entries):
    h = hashlib.sha256()
    for name in sorted(entries):
        if name in ("GuiDocument.xml", "ShopSketchFloor.FCStd", "NapkinFloor.FCStd"):
            continue
        data = entries[name]
        if name == "Document.xml":
            data = _strip_content_sha_from_xml(data)
        h.update(name.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0" + data)
    return h.hexdigest()


def update_fcstd(path, warnings):
    """Update Napkin/ShopSketch Meta, journal, and floor entry inside a .FCStd. Returns True if changed."""
    path = Path(path)
    try:
        with zipfile.ZipFile(path, "r") as zin:
            infolist = zin.infolist()
            if "Document.xml" not in zin.namelist():
                return False
            entries = {item.filename: zin.read(item.filename) for item in infolist}
    except zipfile.BadZipFile:
        warnings.append(f"{path}: not a FreeCAD file (not a zip); left as is")
        return False

    old_sha_matched = False
    root = ET.fromstring(entries["Document.xml"])
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    if meta_map is None:
        return False

    changed = False
    old_content_sha = None
    for item in meta_map.findall("Item"):
        key = item.get("key")
        if key in ("ShopSketchContentSha256", "NapkinContentSha256"):
            old_content_sha = item.get("value")
    if old_content_sha is not None and old_content_sha == _compute_content_sha256(entries):
        old_sha_matched = True

    new_entries = {}
    for name, data in entries.items():
        if name in ZIP_ENTRY_RENAMES:
            new_entries[ZIP_ENTRY_RENAMES[name]] = data
            changed = True
        else:
            new_entries[name] = data

    has_journal = False
    for item in meta_map.findall("Item"):
        key = item.get("key")
        if key in META_KEY_RENAMES:
            key = META_KEY_RENAMES[key]
            item.set("key", key)
            changed = True
        if key == "NapkinJournal" and item.get("value"):
            try:
                j = json.loads(item.get("value"))
            except ValueError:
                continue
            new_j, j_changed = _upgrade_journal_obj(j, str(path), warnings)
            if j_changed:
                item.set("value", json.dumps(new_j, separators=(",", ":")))
                changed = True
            has_journal = bool(validate_journal(new_j) and isinstance(new_j.get("ops"), list)
                               and isinstance(new_j.get("status"), list)
                               and len(new_j["ops"]) == len(new_j["status"]))

    # Old undo-floor snapshots can have only the op list. Preserve it when there is no journal.
    if has_journal:
        for item in meta_map.findall("Item[@key='NapkinOps']"):
            meta_map.remove(item)
            changed = True

    if not changed:
        return False

    meta_map.set("count", str(len(meta_map.findall("Item"))))
    new_doc_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    if old_sha_matched:
        new_entries["Document.xml"] = new_doc_bytes
        csha = _compute_content_sha256(new_entries)
        for item in list(meta_map.findall("Item")):
            if item.get("key") == "NapkinContentSha256":
                item.set("value", csha)
                break
        new_doc_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_name, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in infolist:
                if item.filename == "Document.xml":
                    zout.writestr("Document.xml", new_doc_bytes)
                elif item.filename in ZIP_ENTRY_RENAMES:
                    zout.writestr(ZIP_ENTRY_RENAMES[item.filename], new_entries[ZIP_ENTRY_RENAMES[item.filename]])
                else:
                    zout.writestr(item, new_entries[item.filename])
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return True


def _folded_journal(j, ok_rev, file_ok):
    """The NapkinJournal a first save after opening writes (Session._journal): only ops that succeeded."""
    kept = [(op, st) for op, st in zip(j.get("ops", []), j.get("status", []))
            if isinstance(st, dict) and st.get("status") == "ok"]
    out = {"format": JOURNAL_FORMAT, "rev": ok_rev,
           "ops": [op for op, _ in kept],
           "status": [{k: st[k] for k in ("status", "changed", "message", "ms") if k in st} for _, st in kept],
           "floor": min(int(j.get("floor", 0) or 0), len(kept)) if file_ok else len(kept),
           "dropped": list(j.get("dropped", [])),
           "reserved_ids": sorted(j.get("reserved_ids", [])), "id_owners": dict(j.get("id_owners", {}))}
    if isinstance(j.get("floor_copy"), dict):
        out["floor_copy"] = dict(j["floor_copy"])
    return out


def fold_legacy_journal(path, warnings):
    """Fold a pre-A42 `<model>.napkin.json` (and its `.floor.FCStd`) into the model (A44), then remove the side
    files. A journal that matches the file gives what a first save gives: the next revision,
    NapkinJournal, NapkinFloor.FCStd inside the zip and NapkinContentSha256. One that doesn't (FreeCAD saved the
    file since) is folded without a content hash, so the model opens as changed outside Napkin, as it did before;
    an unreadable one is only removed. Returns True if anything changed."""
    path = Path(path)
    sidecars = legacy_sidecars(path)
    present = [Path(p) for p in sidecars.values() if os.path.exists(p)]
    if not present or not path.exists() or not zipfile.is_zipfile(path):
        return False
    try:
        j = json.loads(Path(sidecars["journal"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        j = None
    if not (isinstance(j, dict) and j.get("format") == JOURNAL_FORMAT and isinstance(j.get("ops"), list)):
        if os.path.exists(sidecars["journal"]):
            warnings.append(f"{path}: its .napkin.json isn't a Napkin journal; removed, the model opens as changed outside Napkin")
        j = None
    if j is not None:
        with zipfile.ZipFile(path, "r") as zin:
            entries = {item.filename: zin.read(item.filename) for item in zin.infolist()}
        root = ET.fromstring(entries["Document.xml"])
        meta_map = root.find("./Properties/Property[@name='Meta']/Map")
        meta = {i.get("key"): i for i in meta_map.findall("Item")}
        meta_rev = int(meta["NapkinRev"].get("value") or 0) if "NapkinRev" in meta else 0
        file_ok = int(j.get("rev", -1)) == meta_rev and j.get("file_sha256") == _sha256_file(path)
        rev = meta_rev + 1 if file_ok else meta_rev
        new_j = _folded_journal(j, rev, file_ok)
        floor_bytes = None
        fc = new_j.get("floor_copy")
        if file_ok and new_j["floor"] > 0 and isinstance(fc, dict) and os.path.exists(sidecars["floor_file"]):
            data = Path(sidecars["floor_file"]).read_bytes()
            if hashlib.sha256(data).hexdigest() == fc.get("sha256"):
                floor_bytes = data
        values = {"NapkinJournal": json.dumps(new_j, separators=(",", ":"))}
        if file_ok:
            values["NapkinRev"] = str(rev)
        for item in list(meta_map.findall("Item")):
            if item.get("key") in values or item.get("key") in ("NapkinOps", "ShopSketchOps", "NapkinContentSha256"):
                meta_map.remove(item)
        for k, v in values.items():
            ET.SubElement(meta_map, "Item", key=k, value=v)
        new_entries = {n: d for n, d in entries.items() if n != "NapkinFloor.FCStd" or not file_ok}
        if floor_bytes is not None:
            new_entries["NapkinFloor.FCStd"] = floor_bytes
        if file_ok:
            meta_map.set("count", str(len(meta_map.findall("Item"))))
            new_entries["Document.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            ET.SubElement(meta_map, "Item", key="NapkinContentSha256", value=_compute_content_sha256(new_entries))
        meta_map.set("count", str(len(meta_map.findall("Item"))))
        new_entries["Document.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
        os.close(fd)
        try:
            with zipfile.ZipFile(tmp_name, "w", zipfile.ZIP_DEFLATED) as zout:
                for name, data in new_entries.items():
                    zout.writestr(name, data)
            os.replace(tmp_name, path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    for p in present:
        try:
            os.remove(p)
        except OSError:
            pass
    return True


def update_json(path, warnings, fcstd_sha_map=None):
    """Update a journal or status .json file. Returns True if changed."""
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError):
        return False

    new_data, changed = _upgrade_journal_obj(data, str(path), warnings)
    dest_path = path
    for old_suf, new_suf in (
        (".shopsketch.json", ".napkin.json"),
        (".shopsketch.prev.json", ".napkin.prev.json"),
        (".shopsketch.saving.json", ".napkin.saving.json"),
    ):
        if path.name.endswith(old_suf):
            dest_path = path.with_name(path.name[:-len(old_suf)] + new_suf)
            changed = True
            break

    if fcstd_sha_map and isinstance(new_data, dict) and "file_sha256" in new_data:
        stem = str(dest_path)
        if stem.endswith(".napkin.json"):
            fcstd_path = Path(stem[:-len(".napkin.json")] + ".FCStd")
            if fcstd_path in fcstd_sha_map:
                old_sha, new_sha = fcstd_sha_map[fcstd_path]
                if new_data.get("file_sha256") == old_sha and new_sha != old_sha:
                    new_data = dict(new_data)
                    new_data["file_sha256"] = new_sha
                    changed = True
            floor_path = Path(stem[:-len(".napkin.json")] + ".floor.FCStd")
            if floor_path in fcstd_sha_map and isinstance(new_data.get("floor_copy"), dict):
                old_fsha, new_fsha = fcstd_sha_map[floor_path]
                if new_data["floor_copy"].get("sha256") == old_fsha and new_fsha != old_fsha:
                    new_data = dict(new_data)
                    new_data["floor_copy"] = {**new_data["floor_copy"], "sha256": new_fsha}
                    changed = True

    if not changed:
        return False

    indent = 1 if "\n " in raw else None
    text = json.dumps(new_data, indent=indent) + ("\n" if raw.endswith("\n") else "")
    _atomic_write_bytes(dest_path, text.encode("utf-8"))
    if dest_path != path:
        try:
            os.unlink(path)
        except OSError:
            pass
    return True


def iter_target_files(paths):
    """Yield sorted .FCStd and .json files under the given paths."""
    seen = set()
    fcstds = []
    jsons = []
    for p in paths:
        p = Path(p)
        if not p.exists():
            continue
        if p.is_file():
            candidates = [p]
        else:
            candidates = sorted(p.rglob("*"))
        for c in candidates:
            if not c.is_file():
                continue
            rc = c.resolve()
            if rc in seen:
                continue
            seen.add(rc)
            if c.name.lower().endswith(".fcstd"):
                fcstds.append(c)
            elif c.name.lower().endswith(".json"):
                jsons.append(c)
    return fcstds + jsons


def update_paths(paths=None, out=None, err=None, *, partdesign=False):
    """Update all .FCStd and .json files in paths. Returns (changed_files, warnings)."""
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    if not paths:
        paths = [ROOT / p for p in DEFAULT_PATHS]
    files = iter_target_files(paths)
    fcstds = [f for f in files if f.name.lower().endswith(".fcstd")]
    jsons = [f for f in files if f.name.lower().endswith(".json")]

    changed_files = []
    warnings = []
    fcstd_sha_map = {}

    for f in fcstds:
        old_sha = _sha256_file(f)
        if update_fcstd(f, warnings):
            new_sha = _sha256_file(f)
            fcstd_sha_map[f] = (old_sha, new_sha)
            changed_files.append(f)
            print(f"updated {f}", file=out)

    for f in jsons:
        if update_json(f, warnings, fcstd_sha_map=fcstd_sha_map):
            changed_files.append(f)
            print(f"updated {f}", file=out)

    for f in fcstds:      # after the .json pass: a .shopsketch.json is a .napkin.json by now (and its hashes current)
        if fold_legacy_journal(f, warnings):
            if f not in changed_files:
                changed_files.append(f)
            print(f"folded {f}", file=out)

    _update_a47_fcstds(fcstds, changed_files, warnings, out, partdesign=partdesign)

    for w in warnings:
        print(f"warning: {w}", file=err)

    return changed_files, warnings


_FREECAD_BIN = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
_SKIP_A47_TYPES = ("App::Origin", "App::Line", "App::Plane", "App::Point")
_NON_SHAPE_TYPES = ("Part::Cut", "Part::MultiFuse", "Part::Compound")


def _fcstd_has_napkin_objects(path):
    """Fast pure-Python check: skip dummy/empty .FCStd files with no Napkin objects."""
    try:
        with zipfile.ZipFile(path, "r") as z:
            if "Document.xml" not in z.namelist():
                return False
            xml_bytes = z.read("Document.xml")
        return b"<Objects" in xml_bytes and (b"SSRole" in xml_bytes or b"BodyId" in xml_bytes)
    except (OSError, zipfile.BadZipFile):
        return False


def _world_boxes(model):
    out = {}
    for bid, obj in model.bodies().items():
        bb = model.world_shape(obj).BoundBox
        out[bid] = tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))
    return out


def _boxes_match(before, after, tol=0.05):
    if set(before) != set(after):
        return False
    return all(max(abs(a - b) for a, b in zip(before[k], after[k])) <= tol for k in before)


def _is_napkin_placement_expr(obj, prop, expr, model):
    """True for Napkin's own array/assembly placement expressions (not user-written ones)."""
    prop = prop.lstrip(".")
    if not prop.startswith(("Placement.Base.", "Base.")):
        return False
    arr_name = getattr(obj, "SSArray", "")
    if arr_name and (expr.startswith(arr_name + ".Origin.") or expr.startswith(f"({arr_name}.Placement.Base.")):
        return True
    if getattr(obj, "SSRole", "") == "array" and (".Placement.Base." in expr or ".Origin." in expr or ".Base." in expr):
        return True
    if getattr(obj, "SSRole", "") == "assembly-placement" and (".Placement.Base." in expr or ".Base." in expr):
        return True
    asm = model.assembly_of(obj) if getattr(obj, "SSRole", "") in ("body", "array") else None
    if asm is not None:
        pose = getattr(asm, "SSPose", None)
        if pose is not None and pose.Name + ".Placement.Base." in expr:
            return True
    return False


def _find_placement_exprs(doc, model):
    """Return [(obj_name, prop, expr), ...] for expressions reading Placement as a number."""
    found = []
    for o in doc.Objects:
        for prop, expr in getattr(o, "ExpressionEngine", []):
            if re.search(r"\bPlacement\b", expr) and not _is_napkin_placement_expr(o, prop, expr, model):
                found.append((o.Name, prop.lstrip("."), expr))
    return found


def _base_extrusion_and_drawing(part):
    """Walk from part.Tip down to the root Part::Extrusion and its base drawing."""
    cur = getattr(part, "Tip", None)
    seen = set()
    while cur is not None and cur.Name not in seen:
        seen.add(cur.Name)
        if cur.TypeId == "Part::Extrusion":
            return cur, getattr(cur, "Base", None)
        if cur.TypeId == "Part::MultiFuse" and getattr(cur, "Shapes", None):
            cur = cur.Shapes[0]
        elif hasattr(cur, "SSStock") and cur.SSStock is not None:
            cur = cur.SSStock
        elif hasattr(cur, "Base") and cur.Base is not None:
            cur = cur.Base
        else:
            break
    return None, None


def _face_base_pose(base, ext):
    """Compute the A47 local pose of a Part::Feature base face/outline inside its board."""
    import FreeCAD as App
    from common import V, rotation_from, unit

    shp = base.Shape
    if shp is None or shp.isNull() or not shp.Faces:
        return App.Placement()
    face = shp.Faces[0]
    n = unit(ext.Dir) if ext is not None and ext.Dir.Length > 1e-6 else None
    if n is None:
        u0, u1, v0, v1 = face.ParameterRange
        n = unit(face.normalAt((u0 + u1) / 2, (v0 + v1) / 2))
    # Already in the z=0 plane with extrusion along +-z and a corner/first vertex at origin
    pts = [v.Point for v in shp.Vertexes] or [face.CenterOfMass]
    x = V(1, 0, 0) if abs(n.z) > 0.9 else unit(V(0, 0, 1).cross(n))
    x = unit(x - n * x.dot(n))
    y = n.cross(x)
    start = x * min(p.dot(x) for p in pts) + y * min(p.dot(y) for p in pts) + n * pts[0].dot(n)
    if abs(abs(n.z) - 1.0) < 1e-5 and abs(pts[0].z) < 1e-4:
        if pts[0].Length < 1e-4 or start.Length < 1e-4:
            return App.Placement()
    return App.Placement(start, rotation_from(x, y, n))


def _part_delta(part):
    """The local pose that moves `part`'s base drawing to zero under `part.Placement`."""
    import FreeCAD as App

    ext, base = _base_extrusion_and_drawing(part)
    if base is None:
        return App.Placement(), None, None
    if base.TypeId == "Part::Feature":
        if not base.Placement.isIdentity(1e-6):
            return App.Placement(base.Placement), ext, base
        return _face_base_pose(base, ext), ext, base
    if hasattr(base, "Placement"):
        return App.Placement(base.Placement), ext, base
    return App.Placement(), ext, base


def _doc_needs_a47(doc, model):
    """True when `doc` has any pre-A47 board, definition, array, or assembly layout."""
    for o in doc.Objects:
        if getattr(o, "SSRole", "") == "array" and hasattr(o, "Origin"):
            return True
        if getattr(o, "SSRole", "") == "assembly":
            if model.assembly_members(o) and not getattr(o, "SSPose", None):
                return True
    defs_grp = doc.getObject("ComponentDefinitions")
    if defs_grp is not None:
        for o in getattr(defs_grp, "Group", []):
            if o.TypeId == "App::Part":
                if not o.Placement.isIdentity(1e-6):
                    return True
                delta, _, _ = _part_delta(o)
                if not delta.isIdentity(1e-6):
                    return True
    for o in model.bodies().values():
        if o.TypeId == "App::Part":
            delta, _, _ = _part_delta(o)
            if not delta.isIdentity(1e-6):
                return True
    return False


def _convert_doc_in_place(doc, model):
    """Convert `doc` in place from pre-A47 to A47 layout (T183)."""
    import FreeCAD as App
    import plane_fit
    from common import V, unit

    # 1. Capture PlaneFit world corners and target planes before moving anything.
    fit_records = []
    bodies = model.bodies()
    for o in doc.Objects:
        if o.TypeId == "Part::Feature" and hasattr(o, "SSFitCorners") and hasattr(o, "SSTargetId"):
            board = o.getParentGeoFeatureGroup()
            if board is None:
                continue
            world_corners = [board.Placement.multVec(p) for p in o.SSFitCorners]
            target = bodies.get(o.SSTargetId)
            world_pt = world_n = None
            if target is not None:
                n_loc = getattr(o, "SSTargetNormal", None)
                pt_loc = getattr(o, "SSTargetPoint", None)
                if n_loc is not None and n_loc.Length > 1e-6 and pt_loc is not None:
                    fr_old = plane_fit._target_frame(target)
                    world_pt, world_n = plane_fit._frame_to_world(fr_old, pt_loc, n_loc)
            fit_records.append((o, board, world_corners, target, world_pt, world_n))

    # 2. Convert hidden definitions (at zero) and regular boards (drawing to zero under Placement).
    defs_grp = doc.getObject("ComponentDefinitions")
    def_parts = [o for o in getattr(defs_grp, "Group", []) if o.TypeId == "App::Part"] if defs_grp else []
    body_parts = [o for o in bodies.values() if o.TypeId == "App::Part"]
    seen_parts = set()

    def _transform_part_internals(part, delta, base):
        if delta.isIdentity(1e-6):
            return
        delta_inv = delta.inverse()
        for feat in getattr(part, "Group", []):
            if feat.TypeId in _SKIP_A47_TYPES:
                continue
            if feat.TypeId in _NON_SHAPE_TYPES:
                feat.touch()
            elif feat.TypeId == "Part::Extrusion":
                feat.Dir = delta_inv.Rotation.multVec(feat.Dir)
            elif feat.TypeId == "Part::Feature" and hasattr(feat, "SSFitCorners"):
                shp = feat.Shape.copy()
                shp.transformShape(delta_inv.toMatrix(), True)
                feat.Shape = shp
                feat.Placement = App.Placement()
            elif feat is base and feat.TypeId == "Part::Feature":
                where = feat.Placement
                feat.Placement = App.Placement()
                shp = feat.Shape.copy()
                shp.transformShape(delta_inv.multiply(where).toMatrix(), True)
                feat.Shape = shp
            elif hasattr(feat, "Placement"):
                feat.Placement = delta_inv.multiply(feat.Placement)

    for dfn in def_parts:
        seen_parts.add(dfn.Name)
        delta, _, base = _part_delta(dfn)
        _transform_part_internals(dfn, delta, base)
        dfn.Placement = App.Placement()
        if not delta.isIdentity(1e-6):
            for o in doc.Objects:
                if o.TypeId == "App::Link" and o.LinkedObject is dfn:
                    o.Placement = o.Placement.multiply(delta)

    for board in body_parts:
        if board.Name in seen_parts:
            continue
        seen_parts.add(board.Name)
        delta, _, base = _part_delta(board)
        if not delta.isIdentity(1e-6):
            _transform_part_internals(board, delta, base)
            board.Placement = board.Placement.multiply(delta)

    # 3. Rewrite PlaneFit corners and target points into the new frames.
    for tip, board, world_corners, target, world_pt, world_n in fit_records:
        inv = board.Placement.inverse()
        tip.SSFitCorners = [inv.multVec(p) for p in world_corners]
        if target is not None and world_pt is not None:
            fr_new = plane_fit._target_frame(target)
            tip.SSTargetPoint = fr_new.pt(world_pt)
            tip.SSTargetNormal = fr_new.dir(world_n)

    # 4. Move each array's start onto its position and drop Origin.
    arrays = [o for o in doc.Objects if getattr(o, "SSRole", "") == "array"]
    for arr in arrays:
        if not hasattr(arr, "Origin"):
            continue
        source = bodies.get(getattr(arr, "SSSource", ""))
        new_pos = model.board_position(source) if source is not None else arr.Origin
        for c in "xyz":
            arr.setExpression(f"Placement.Base.{c}", None)
        arr.Placement = App.Placement(new_pos, arr.Placement.Rotation)
        arr.removeProperty("Origin")
        members = [o for o in bodies.values() if getattr(o, "SSArray", "") == arr.Name]
        # Bind source at index 0 if it doesn't already follow another array.
        if source is not None and not model.is_mirror(source) and not getattr(source, "SSArray", ""):
            has_arr_expr = any(arr.Name + "." in expr for _, expr in getattr(source, "ExpressionEngine", []))
            if not has_arr_expr:
                model.array_follow(source, arr, 0)
        step_dir = unit(arr.Step) if arr.Step.Length > 1e-12 else V()
        for m in members:
            idx = int(getattr(m, "SSArrayIndex", 0))
            nudge = float(getattr(m, "SSArrayNudge", 0.0) or 0.0)
            offsets = []
            for target_obj, path in model.row_motion(m):
                cur_val = model.motion_value(target_obj, path)
                expected = new_pos + arr.Step * idx + (step_dir * nudge if idx and arr.Step.Length > 1e-12 else V())
                off = cur_val - expected
                offsets.append(V() if off.Length < 1e-6 else off)
            model.array_follow(m, arr, idx, offsets=offsets, nudge=nudge)

    # 5. Move assemblies onto their zero member.
    for g in model.assemblies().values():
        members = model.assembly_members(g)
        if members and not getattr(g, "SSPose", None):
            model.place_assembly(g)
            # If every member has a matching array holder from the same op, tie them in a row.
            member_arrays = [a for m in members for a in model.arrays_of(m) if a.SSSource == m.BodyId]
            if len(member_arrays) == len(members):
                ops = {getattr(a, "SSOp", "") for a in member_arrays}
                if len(ops) == 1 and "" not in ops:
                    model.place_assembly_in_row(g, member_arrays)


def _save_converted_fcstd(doc, path, floor_bytes, gui_xml_bytes, had_valid_sha, new_journal_str=None):
    """Save `doc` atomically to `path`, preserving GuiDocument.xml, NapkinFloor.FCStd, and sha validity."""
    import FreeCAD as App
    from session import no_backups

    path = Path(path)
    if new_journal_str is not None:
        meta = dict(doc.Meta)
        meta["NapkinJournal"] = new_journal_str
        doc.Meta = meta
    fd_save, tmp_save = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.save.", suffix=".FCStd")
    os.close(fd_save)
    try:
        with no_backups():
            doc.saveAs(tmp_save)
        App.closeDocument(doc.Name)
        with zipfile.ZipFile(tmp_save, "r") as zin:
            entries = {item.filename: zin.read(item.filename) for item in zin.infolist()}
        if floor_bytes is not None:
            entries["NapkinFloor.FCStd"] = floor_bytes
        if gui_xml_bytes is not None and "GuiDocument.xml" not in entries:
            entries["GuiDocument.xml"] = gui_xml_bytes
        root = ET.fromstring(entries["Document.xml"])
        meta_map = root.find("./Properties/Property[@name='Meta']/Map")
        if meta_map is not None:
            for item in list(meta_map.findall("Item")):
                if item.get("key") == "NapkinContentSha256":
                    meta_map.remove(item)
            if had_valid_sha:
                meta_map.set("count", str(len(meta_map.findall("Item"))))
                entries["Document.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                csha = _compute_content_sha256(entries)
                ET.SubElement(meta_map, "Item", key="NapkinContentSha256", value=csha)
            meta_map.set("count", str(len(meta_map.findall("Item"))))
            entries["Document.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        fd_out, tmp_out = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
        os.close(fd_out)
        try:
            with zipfile.ZipFile(tmp_out, "w", zipfile.ZIP_DEFLATED) as zout:
                for name, data in entries.items():
                    zout.writestr(name, data)
            os.replace(tmp_out, path)
        except BaseException:
            try:
                os.unlink(tmp_out)
            except OSError:
                pass
            raise
    finally:
        try:
            os.unlink(tmp_save)
        except OSError:
            pass


def _convert_floor_bytes(floor_bytes, parent_dir):
    """Convert embedded NapkinFloor.FCStd bytes to A47 if needed. Returns (bytes, changed)."""
    import FreeCAD as App
    from model import Model
    from session import no_backups

    fd, tmp_fl = tempfile.mkstemp(dir=str(parent_dir), prefix=".napkin-floor.", suffix=".FCStd")
    os.close(fd)
    try:
        Path(tmp_fl).write_bytes(floor_bytes)
        doc = App.openDocument(tmp_fl)
        model = Model(doc)
        if not _doc_needs_a47(doc, model):
            App.closeDocument(doc.Name)
            return floor_bytes, False
        _convert_doc_in_place(doc, model)
        doc.recompute()
        with no_backups():
            doc.saveAs(tmp_fl)
        App.closeDocument(doc.Name)
        return Path(tmp_fl).read_bytes(), True
    finally:
        try:
            os.unlink(tmp_fl)
        except OSError:
            pass


def update_a47_fcstd(path, warnings, out=None):
    """Convert a .FCStd file to the A47 placement layout (T183, H275). Returns True if changed."""
    import FreeCAD as App
    from model import Model
    from session import Session, content_sha256

    out = sys.stdout if out is None else out
    path = Path(path)
    if not _fcstd_has_napkin_objects(path):
        return False

    with zipfile.ZipFile(path, "r") as zin:
        names = zin.namelist()
        floor_bytes = zin.read("NapkinFloor.FCStd") if "NapkinFloor.FCStd" in names else None
        gui_xml_bytes = zin.read("GuiDocument.xml") if "GuiDocument.xml" in names else None
        root = ET.fromstring(zin.read("Document.xml"))
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    meta = {i.get("key"): i.get("value") for i in meta_map.findall("Item")} if meta_map is not None else {}
    csha = meta.get("NapkinContentSha256")
    had_valid_sha = bool(csha and csha == content_sha256(str(path)))
    has_journal = bool(validate_journal(json.loads(meta["NapkinJournal"]))) if meta.get("NapkinJournal") else False

    # Inspect the document with FreeCAD.
    doc = App.openDocument(str(path))
    model = Model(doc)
    placement_exprs = _find_placement_exprs(doc, model)
    needs_a47 = _doc_needs_a47(doc, model)
    App.closeDocument(doc.Name)

    floor_needs_a47 = False
    new_floor_bytes = floor_bytes
    if floor_bytes is not None:
        new_floor_bytes, floor_needs_a47 = _convert_floor_bytes(floor_bytes, path.parent)

    if not needs_a47 and not floor_needs_a47:
        return False

    for obj_name, prop, expr in placement_exprs:
        warnings.append(f"{path}: {obj_name}.{prop} = {expr} (reads placement; left as is)")

    # Way 1: Rebuild from the journal when it is the whole model (no floor copy, no kept FreeCAD edits, no extra exprs).
    if has_journal and had_valid_sha and floor_bytes is None and not placement_exprs:
        s_old = Session(str(path))
        can_rebuild = not s_old.external and s_old.undo_floor == 0 and s_old._floor_bytes is None
        if can_rebuild:
            before_boxes = _world_boxes(s_old.model)
            ops = [e["op"] for e in s_old.applied]
            old_rev = s_old.rev
            old_units = s_old.units
            old_dropped = list(s_old.dropped)
            old_reserved = sorted(s_old.ids.reserved)
            old_owners = dict(s_old.ids.owners)
            s_old.close()

            s_new = Session(None)
            s_new.units = old_units
            s_new.sync(ops)
            ok = all(st.get("status") == "ok" for st in s_new.status())
            after_boxes = _world_boxes(s_new.model)
            if ok and _boxes_match(before_boxes, after_boxes):
                s_new.path = str(path)
                s_new.rev = old_rev
                s_new.dropped = old_dropped
                s_new.ids.reserved.update(old_reserved)
                s_new.ids.owners.update(old_owners)
                s_new.save()
                s_new.close()
                print(f"updated {path} (rebuilt from journal)", file=out)
                return True
            s_new.close()
        else:
            s_old.close()

    # Way 2: Convert in place (file has a floor copy, kept FreeCAD edits, or placement-reading expressions).
    doc = App.openDocument(str(path))
    model = Model(doc)
    before_boxes = _world_boxes(model)
    if needs_a47:
        _convert_doc_in_place(doc, model)
        doc.recompute()
    after_boxes = _world_boxes(model)
    if not _boxes_match(before_boxes, after_boxes) and not placement_exprs:
        warnings.append(f"{path}: world boxes differed after in-place conversion")

    new_journal_str = None
    if floor_needs_a47 and meta.get("NapkinJournal"):
        j = json.loads(meta["NapkinJournal"])
        if isinstance(j.get("floor_copy"), dict):
            j["floor_copy"]["sha256"] = hashlib.sha256(new_floor_bytes).hexdigest()
            new_journal_str = json.dumps(j, separators=(",", ":"))

    _save_converted_fcstd(doc, path, new_floor_bytes, gui_xml_bytes, had_valid_sha, new_journal_str)
    print(f"updated {path} (converted in place)", file=out)
    return True


def _doc_needs_partdesign(doc, model):
    """True when `doc` has any legacy App::Part board/definition (pre-A54) or legacy App::Placement array (pre-H317)."""
    for o in model.bodies().values():
        if o.TypeId == "App::Part":
            return True
    for o in doc.Objects:
        if getattr(o, "SSRole", "") == "definition" and o.TypeId == "App::Part":
            return True
        if getattr(o, "SSRole", "") == "array" and o.TypeId == "App::Placement":
            return True
    return False


def _shapes_equivalent(old_shape, new_shape, tol=1e-2):
    """Compare world-space solid occupancy in both directions."""
    if new_shape is None or new_shape.isNull() or not new_shape.Solids or not new_shape.isValid():
        return False, "invalid or empty solid"
    scale_tol = max(tol, old_shape.Volume * 1e-4)
    if abs(old_shape.Volume - new_shape.Volume) > scale_tol:
        return False, f"volume {old_shape.Volume:.2f} -> {new_shape.Volume:.2f}"
    residual = max(old_shape.cut(new_shape).Volume, new_shape.cut(old_shape).Volume)
    if residual > scale_tol:
        return False, f"occupancy residual {residual:.4f} mm^3"
    return True, ""


def convert_to_partdesign(path, warnings, out=None):
    """Replay a legacy App::Part .FCStd file's journal into a sibling temp file as PartDesign Bodies (A54),
    compare solid occupancy and board IDs after save/reopen, and replace atomically only when they match.
    Files with no journal or an outside-edit floor are left as they are, saying so."""
    import FreeCAD as App
    from model import Model
    from session import Session, content_sha256

    out = sys.stdout if out is None else out
    path = Path(path)
    if not _fcstd_has_napkin_objects(path):
        return False

    with zipfile.ZipFile(path, "r") as zin:
        names = zin.namelist()
        has_floor_file = "NapkinFloor.FCStd" in names
        root = ET.fromstring(zin.read("Document.xml"))
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    meta = {i.get("key"): i.get("value") for i in meta_map.findall("Item")} if meta_map is not None else {}

    doc = App.openDocument(str(path))
    model = Model(doc)
    needs_pd = _doc_needs_partdesign(doc, model)
    App.closeDocument(doc.Name)
    if not needs_pd:
        return False

    raw_j = meta.get("NapkinJournal")
    j = None
    if raw_j:
        try:
            j = validate_journal(json.loads(raw_j))
        except ValueError:
            j = None
    if not j or not j.get("ops"):
        warnings.append(f"{path}: no Napkin journal; left as is")
        return False

    csha = meta.get("NapkinContentSha256")
    meta_rev = int(meta.get("NapkinRev", "0") or 0)
    content_ok = bool(csha and csha == content_sha256(str(path)))
    is_external = not (content_ok and int(j.get("rev", -1)) == meta_rev)
    floor = int(j.get("floor", 0) or 0)
    if floor > 0 or has_floor_file or is_external:
        warnings.append(f"{path}: has an outside-edit floor or external FreeCAD edits; left as is")
        return False

    s_old = Session(str(path))
    try:
        old_ids = set(s_old.model.bodies().keys())
        old_shapes = {bid: s_old.model.world_shape(obj).copy() for bid, obj in s_old.model.bodies().items()}
        ops = [e["op"] for e in s_old.applied]
        old_rev = s_old.rev
        old_units = s_old.units
        old_dropped = list(s_old.dropped)
        old_reserved = sorted(s_old.ids.reserved)
        old_owners = dict(s_old.ids.owners)
    finally:
        s_old.close()

    fd, sibling_tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.stem}.pd-", suffix=".FCStd")
    os.close(fd)
    os.unlink(sibling_tmp)
    try:
        s_new = Session(sibling_tmp, fresh=True)
        try:
            s_new.units = old_units
            s_new.rev = old_rev
            s_new.dropped = old_dropped
            s_new.ids.reserved.update(old_reserved)
            s_new.ids.owners.update(old_owners)
            s_new.sync(ops, reserved_ids=old_reserved)
            failed = [st for st in s_new.status() if st.get("status") != "ok"]
            if failed:
                warnings.append(f"{path}: replay failed on {failed[0].get('id')}: {failed[0].get('message')}; left as is")
                return False
            s_new.save()
        finally:
            s_new.close()

        # Reopen the sibling file to verify save/reopen round-trip and compare solid occupancy and IDs.
        s_check = Session(sibling_tmp)
        try:
            new_bodies = s_check.model.bodies()
            new_ids = set(new_bodies.keys())
            if new_ids != old_ids:
                warnings.append(f"{path}: body IDs differed after replay ({sorted(old_ids)} vs {sorted(new_ids)}); left as is")
                return False
            for bid in sorted(old_ids):
                ok_shape, reason = _shapes_equivalent(old_shapes[bid], s_check.model.world_shape(new_bodies[bid]))
                if not ok_shape:
                    warnings.append(f"{path}: board '{bid}' differed after replay ({reason}); left as is")
                    return False
        finally:
            s_check.close()

        os.replace(sibling_tmp, path)
        print(f"updated {path} (converted to PartDesign)", file=out)
        return True
    finally:
        if os.path.exists(sibling_tmp):
            try:
                os.unlink(sibling_tmp)
            except OSError:
                pass


def _update_a47_fcstds(fcstds, changed_files, warnings, out, *, partdesign=False):
    candidates = [f for f in fcstds if _fcstd_has_napkin_objects(f)]
    if not candidates:
        return
    worker_dir = str(Path(__file__).resolve().parent)
    if worker_dir not in sys.path:
        sys.path.insert(0, worker_dir)
    if "FreeCAD" in sys.modules:
        for f in candidates:
            if partdesign and convert_to_partdesign(f, warnings, out=out):
                if f not in changed_files:
                    changed_files.append(f)
            elif not partdesign and update_a47_fcstd(f, warnings, out=out) and f not in changed_files:
                changed_files.append(f)
        return
    try:
        import FreeCAD  # noqa: F401
        for f in candidates:
            if partdesign and convert_to_partdesign(f, warnings, out=out):
                if f not in changed_files:
                    changed_files.append(f)
            elif not partdesign and update_a47_fcstd(f, warnings, out=out) and f not in changed_files:
                changed_files.append(f)
        return
    except ImportError:
        pass

    fc_bin = _FREECAD_BIN if os.path.exists(_FREECAD_BIN) else shutil.which("freecadcmd")
    if not fc_bin:
        warnings.append("freecadcmd not found; skipped A47/PartDesign conversion")
        return
    env = dict(os.environ, NAPKIN_A47_ONLY="1", NAPKIN_PD_ONLY="1" if partdesign else "0",
               NAPKIN_A47_FILES=json.dumps([str(f) for f in candidates]))
    res = subprocess.run(
        [fc_bin, str(Path(__file__).resolve())],
        capture_output=True, text=True, env=env,
    )
    for line in res.stdout.splitlines():
        if line.startswith("A47_CHANGED "):
            p = Path(line[len("A47_CHANGED "):])
            if p not in changed_files:
                changed_files.append(p)
        elif line.startswith("A47_WARN "):
            warnings.append(line[len("A47_WARN "):])
        elif line.startswith("updated "):
            print(line, file=out)
    if res.returncode != 0 and res.stderr:
        warnings.append(f"A47/PartDesign conversion failed: {res.stderr.strip().splitlines()[-1]}")


def main(argv=None):
    if os.environ.get("NAPKIN_A47_ONLY") == "1":
        worker_dir = str(Path(__file__).resolve().parent)
        if worker_dir not in sys.path:
            sys.path.insert(0, worker_dir)
        warnings = []
        pd_only = os.environ.get("NAPKIN_PD_ONLY") == "1"
        for raw in json.loads(os.environ.get("NAPKIN_A47_FILES", "[]")):
            p = Path(raw)
            changed = convert_to_partdesign(p, warnings, out=sys.stdout) if pd_only else update_a47_fcstd(p, warnings, out=sys.stdout)
            if changed:
                print(f"A47_CHANGED {p}", flush=True)
        for w in warnings:
            print(f"A47_WARN {w}", flush=True)
        return 0
    args = list(sys.argv[1:] if argv is None else argv)
    partdesign = False
    if "--partdesign" in args:
        partdesign = True
        args = [a for a in args if a != "--partdesign"]
    update_paths(args or None, partdesign=partdesign)
    return 0


if __name__ == "__main__" or os.environ.get("NAPKIN_A47_ONLY") == "1":
    raise SystemExit(main())
