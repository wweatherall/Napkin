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


def update_paths(paths=None, out=None, err=None):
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

    for w in warnings:
        print(f"warning: {w}", file=err)

    return changed_files, warnings


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    update_paths(args or None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
