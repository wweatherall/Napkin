#!/usr/bin/env python3
"""Stamp Napkin's new save fingerprint (`NapkinSaveSha256`) on models saved by the old format (A77, H830).

Works on copies and keeps the untouched original beside each file (`<file>.before-restamp`). Refuses any file
that is not an exact, unmodified save from the old Napkin (`NapkinContentSha256` must exist and match).

Usage:
    python3 tools/restamp_models.py <file-or-folder> [...]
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
from journal_file import SAVE_SHA_KEY, is_napkin_save, napkin_extra, read_meta, stamp_document_xml

SKIP_DIRS = {"set aside", "old-layout-backup"}


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _legacy_strip_xml(doc_xml_bytes):
    root = ET.fromstring(doc_xml_bytes)
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    if meta_map is not None:
        for item in list(meta_map.findall("Item")):
            if item.get("key") in ("NapkinContentSha256", "NapkinModelSha256", "NapkinDrawingSha256"):
                meta_map.remove(item)
        meta_map.set("count", str(len(meta_map.findall("Item"))))
    return ET.canonicalize(ET.tostring(root, encoding="unicode")).encode("utf-8")


def _legacy_content_sha256(archive):
    h = hashlib.sha256()
    for name in sorted(archive.namelist()):
        if napkin_extra(name):
            continue
        data = archive.read(name)
        if name == "Document.xml":
            data = _legacy_strip_xml(data)
        h.update(name.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0" + data)
    return h.hexdigest()


def _backup_path(path):
    cand = Path(str(path) + ".before-restamp")
    n = 2
    while cand.exists():
        cand = Path(f"{path}.before-restamp-{n}")
        n += 1
    return cand


def _update_assembly_manifest(path, old_sha, new_sha):
    """If `path` is a part or Assembly listed in `.napkin/files.json`, update its recorded sha256."""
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


def restamp_file(path):
    """Restamp one .FCStd file. Returns (status, detail) where status is 'restamped', 'current', or 'refused'."""
    path = Path(path)
    try:
        with zipfile.ZipFile(path, "r") as zin:
            if "Document.xml" not in zin.namelist():
                return "refused", "not a FreeCAD model (missing Document.xml)"
            doc_bytes = zin.read("Document.xml")
            root = ET.fromstring(doc_bytes)
            meta = read_meta(zin, root=root)
            if SAVE_SHA_KEY in meta:
                if is_napkin_save(zin, meta=meta):
                    return "current", "already has the new fingerprint"
                return "refused", "file changed since Napkin saved it"
            old_stamp = meta.get("NapkinContentSha256")
            if not old_stamp:
                return "refused", "missing NapkinContentSha256 (not an unmodified Napkin save)"
            if old_stamp != _legacy_content_sha256(zin):
                return "refused", "does not match NapkinContentSha256 (changed outside Napkin)"
            new_doc_bytes = stamp_document_xml(zin, root)
            fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.restamp-", suffix=".tmp")
            os.close(fd)
            try:
                with zipfile.ZipFile(tmp_name, "w", zipfile.ZIP_DEFLATED) as zout:
                    zout.writestr("Document.xml", new_doc_bytes)
                    for item in zin.infolist():
                        if item.filename == "Document.xml":
                            continue
                        zout.writestr(item, zin.read(item.filename))
                if not is_napkin_save(tmp_name):
                    raise RuntimeError("restamped copy failed verification")
                old_sha = _sha256_file(path)
                backup = _backup_path(path)
                shutil.copy2(path, backup)
                if _sha256_file(backup) != old_sha:
                    os.unlink(backup)
                    raise RuntimeError("original backup verification failed")
                os.replace(tmp_name, path)
                _update_assembly_manifest(path, old_sha, _sha256_file(path))
                return "restamped", f"original kept at {backup.name}"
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
        print("usage: python3 tools/restamp_models.py <file-or-folder> [...]", file=sys.stderr)
        return 2
    refused = 0
    for path in iter_models(args):
        status, detail = restamp_file(path)
        stream = sys.stderr if status == "refused" else sys.stdout
        print(f"{status}: {path} ({detail})", file=stream)
        if status == "refused":
            refused += 1
    return 1 if refused else 0


if __name__ == "__main__":
    raise SystemExit(main())
