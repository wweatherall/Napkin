#!/usr/bin/env python3
"""Stamp Napkin's file format number (`NapkinFormat`) on models that today's Napkin opens (A77, H841).

Refuses any file that is not a current-layout Napkin model or that uses anything H841 removes (old layouts,
pre-split ops, `Placement.Turn`, missing `SSHidden`/`SSTargetNormal`/`SSTargetPoint`/`SSTiePoint`/`SSProfile`,
`SweepPath`, `dropped` journal entries, `ShopSketch*` or `NapkinOps` Meta, or legacy sidecars). Keeps the
untouched original beside each stamped file (`<file>.before-format-stamp`) and changes nothing except the stamp:
unmodified Napkin saves refresh `NapkinSaveSha256` so they stay unmodified; FreeCAD-edited Napkin saves keep
their FreeCAD-edited state so their FreeCAD changes are still noticed identically on open.

Usage:
    python3 tools/stamp_format.py <file-or-folder> [...]
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "worker"))
from journal_file import (  # noqa: E402
    FILE_FORMAT,
    FORMAT_KEY,
    LEGACY_SIDECAR_SUFFIXES,
    file_format_problem,
    is_napkin_save,
    read_meta,
    stamp_document_xml,
)

SKIP_DIRS = {"set aside", "old-layout-backup"}


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _backup_path(path):
    cand = Path(str(path) + ".before-format-stamp")
    n = 2
    while cand.exists():
        cand = Path(f"{path}.before-format-stamp-{n}")
        n += 1
    return cand


def _update_assembly_manifest(path, old_sha, new_sha):
    """If `path` is listed in `.napkin/files.json`, update its recorded sha256."""
    for base in (path.parent, path.parent.parent):
        manifest_path = base / ".napkin" / "files.json"
        if not manifest_path.is_file():
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        files = data.get("files") if isinstance(data, dict) else None
        if not isinstance(files, dict):
            continue
        rel = os.path.relpath(path, base).replace(os.sep, "/")
        if files.get(rel) != old_sha:
            continue
        files[rel] = new_sha
        fd, tmp = tempfile.mkstemp(dir=str(manifest_path.parent), prefix=".files.json.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, sort_keys=True)
            os.replace(tmp, manifest_path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return


def _prop_str(obj_el, name):
    prop = obj_el.find(f"./Properties/Property[@name='{name}']/String")
    return prop.get("value", "") if prop is not None else ""


def _is_legacy_op(op):
    if not isinstance(op, dict):
        return False
    t = op.get("type")
    if t == "property_edit" and (op.get("mode") in ("plane_fit", "replace_fit")
                                 or op.get("property") == "Placement.Turn"):
        return True
    if t == "push_pull" and (op.get("body") or op.get("edge_fit") or op.get("resize_stock")):
        return True
    if t == "fit" and isinstance(op.get("face"), int):
        return True
    if t == "new_board" and isinstance(op.get("fit"), dict) and isinstance(op["fit"].get("face"), int):
        return True
    return False


def _compat_problem(path, root, meta):
    """Return a plain reason to refuse stamping, or None if the file opens cleanly under the new format."""
    base, ext = os.path.splitext(str(path))
    sidecars = [*(base + suf for suf in LEGACY_SIDECAR_SUFFIXES), base + ".prev" + ext, base + ".floor" + ext]
    if any(os.path.exists(p) for p in sidecars):
        return "has legacy sidecar files beside it"
    if any(k.startswith("ShopSketch") for k in meta) or "NapkinOps" in meta:
        return "has legacy ShopSketch or NapkinOps metadata"
    raw_j = meta.get("NapkinJournal")
    if not raw_j:
        return "missing NapkinJournal"
    try:
        j = json.loads(raw_j)
    except ValueError:
        return "unreadable NapkinJournal JSON"
    if not isinstance(j, dict) or j.get("format") not in ("napkin-journal/0.1", "napkin-journal/0.2"):
        return f"unsupported journal format {j.get('format')!r}" if isinstance(j, dict) else "invalid NapkinJournal"
    ops = j.get("ops")
    if not isinstance(ops, list):
        return "NapkinJournal has no ops list"
    if j.get("dropped"):
        return "has a legacy dropped op list in NapkinJournal"
    statuses = j.get("status") if isinstance(j.get("status"), list) else None
    for i, op in enumerate(ops):
        if _is_legacy_op(op) and (statuses is None or i >= len(statuses) or statuses[i].get("status") == "ok"):
            return f"contains legacy op {op.get('type')!r} ({op.get('id', '')})"

    kinds = {o.get("name"): o.get("type", "") for o in root.findall("./Objects/Object")}
    for od in root.findall("./ObjectData/Object"):
        oname = od.get("name", "")
        otype = kinds.get(oname, "")
        pnames = {p.get("name") for p in od.findall("./Properties/Property")}
        role = _prop_str(od, "SSRole")
        if role in ("body", "definition") and otype == "App::Part":
            return f"uses old App::Part layout ({oname})"
        if role in ("cutters", "merge-run") or (role == "array" and otype == "App::Placement"):
            return f"uses old layout object ({oname}: {role}/{otype})"
        if "SweepPath" in oname:
            return f"uses legacy SweepPath object ({oname})"
        if _prop_str(od, "BodyId") and "SSHidden" not in pnames:
            return f"board {oname} lacks SSHidden (pre-T28)"
        if "SSStock" in pnames:
            need = ("SSTargetNormal", "SSTargetPoint", "SSTargetSign", "SSReverse", "SSFitPaused", "SSSourceBodyId")
            missing = [p for p in need if p not in pnames]
            if missing:
                return f"fit {oname} lacks {', '.join(missing)}"
        if "SSTiedBoard" in pnames and "SSTiePoint" not in pnames:
            return f"face tie {oname} lacks SSTiePoint (pre-H600)"
        if "SSStopped" in pnames and "SSProfile" not in pnames:
            return f"stopped cut {oname} lacks SSProfile"
    return None


def stamp_file(path, *, keep_backup=True):
    """Stamp `NapkinFormat` onto one `.FCStd` file. Returns (status, detail): 'stamped', 'current', or 'refused'."""
    path = Path(path)
    try:
        with zipfile.ZipFile(path, "r") as zin:
            if "Document.xml" not in zin.namelist():
                return "refused", "not a FreeCAD model (missing Document.xml)"
            root = ET.fromstring(zin.read("Document.xml"))
            meta = read_meta(zin, root=root)
            if FORMAT_KEY in meta:
                if meta[FORMAT_KEY] == str(FILE_FORMAT):
                    return "current", f"already at format {FILE_FORMAT}"
                return "refused", f"unexpected {FORMAT_KEY}={meta[FORMAT_KEY]!r}"
            if not any(k.startswith(("Napkin", "ShopSketch")) for k in meta):
                return "refused", "not a Napkin file (plain FreeCAD model)"
            if (why := _compat_problem(path, root, meta)) is not None:
                return "refused", why

            was_napkin_save = is_napkin_save(zin, meta=meta)
            meta_map = root.find("./Properties/Property[@name='Meta']/Map")
            if meta_map is None:
                return "refused", "Document.xml has no Meta map"
            ET.SubElement(meta_map, "Item", key=FORMAT_KEY, value=str(FILE_FORMAT))
            meta_map.set("count", str(len(meta_map.findall("Item"))))
            if was_napkin_save:
                new_doc_bytes = stamp_document_xml(zin, root)
            else:
                new_doc_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.stamp-", suffix=".tmp")
            os.close(fd)
            try:
                with zipfile.ZipFile(tmp_name, "w", zipfile.ZIP_DEFLATED) as zout:
                    zout.writestr("Document.xml", new_doc_bytes)
                    for item in zin.infolist():
                        if item.filename == "Document.xml":
                            continue
                        zout.writestr(item, zin.read(item.filename))
                if file_format_problem(tmp_name) is not None:
                    raise RuntimeError("stamped copy failed format check")
                if is_napkin_save(tmp_name) != was_napkin_save:
                    raise RuntimeError("stamped copy changed Napkin/FreeCAD save state")
                old_sha = _sha256_file(path)
                backup = None
                if keep_backup:
                    backup = _backup_path(path)
                    shutil.copy2(path, backup)
                    if _sha256_file(backup) != old_sha:
                        os.unlink(backup)
                        raise RuntimeError("original backup verification failed")
                os.replace(tmp_name, path)
                _update_assembly_manifest(path, old_sha, _sha256_file(path))
                kind = "Napkin save" if was_napkin_save else "FreeCAD-edited Napkin save (kept external)"
                note = f"{kind}; original kept at {backup.name}" if backup is not None else kind
                return "stamped", note
            except BaseException:
                if os.path.exists(tmp_name):
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
                raise
    except (OSError, zipfile.BadZipFile, ET.ParseError) as exc:
        return "refused", str(exc)


def iter_models(paths):
    seen, out = set(), []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            out.append(p)
            continue
        if p.is_file():
            cands = [p]
        else:
            cands = sorted(c for c in p.rglob("*")
                           if c.is_file() and c.name.lower().endswith(".fcstd")
                           and not any(part in SKIP_DIRS for part in c.parts))
        for c in cands:
            rc = c.resolve()
            if rc not in seen:
                seen.add(rc)
                out.append(c)
    return out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: python3 tools/stamp_format.py <file-or-folder> [...]", file=sys.stderr)
        return 2
    refused = 0
    for path in iter_models(args):
        status, detail = stamp_file(path)
        stream = sys.stderr if status == "refused" else sys.stdout
        print(f"{status}: {path} ({detail})", file=stream)
        if status == "refused":
            refused += 1
    return 1 if refused else 0


if __name__ == "__main__":
    raise SystemExit(main())
