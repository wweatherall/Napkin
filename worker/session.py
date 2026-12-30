"""Session: one live document bound to one .FCStd file; sync, undo, journal, saving (A23, A44).

Owns `IdRegistry` (`accept`, `seed_native` from BodyId/RectId/SSOp/AssemblyId/SSLineId), display units (`set_units`,
`NapkinUnits` Meta), atomic single-file saves (`save()`: disables `CreateBackupFiles`,
`<model>.saving.FCStd` -> atomic rename, `NapkinJournal` and `NapkinContentSha256` in Meta, `NapkinFloor.FCStd`
and up to two checkpoints as deltas in `NapkinCheckpoint.FCStd`, inside the zip), the drawing's views.json from a throwaway copy (`write_views`, H249), and outside-save reload
(`reload_outside()` with `validate_project` snapshot; `copy_outside_aside`, `aside_name`).
Entry points: sync, _apply, _open_existing, export, save, write_views, reload_outside, copy_outside_aside."""
import FreeCAD as App
import Part
from contextlib import contextmanager
from copy import copy, deepcopy
from dataclasses import dataclass, field, replace
import base64
import hashlib
import io
import json
import math
import os
import re
import secrets
import shutil
import tempfile
import zipfile
import xml.etree.ElementTree as ET
import time
import weakref
import materials as wood
from board_kinds import single_board_tip
from common import OpError, exact_box, unit
from shared_facts import shared_fact
from export import (
    _mesh_bytes,
    _remove,
    _write_mesh,
    add_drawing_page,
    add_part_views,
    board_mesh_file,
    ghost_mesh_file,
    component_of,
    cuts_of,
    drawing_sources,
    fillets_of,
    centre_line_of,
    material_color,
    material_of,
    drawing_content,
    drawing_pages,
    refresh_plan_sources,
    restore_drawings,
    export_key,
    load_open_index,
    shape_fingerprint,
    shape_key,
    write_open_index,
)
from common import _MATERIALS
from export import _ENTRY_CACHE
from scale_base import window_facts as scale_facts
from model import Model
from drawing_sheets import format_length
from naming import ModelNames, _and
from op_contracts import op_refs, untag
from quantity import UnitMismatch
from guide import JOURNAL_ONLY_OPS
from line import divided_pull_rect

# Ops that change no board's name or place in the tree (level_paths) and no tie (sync), H478: the diff between two op
# lists made only of these reuses what the last sync computed. PATH_LOCAL ones change names of the boards they list.
PATH_NEUTRAL = frozenset({"set_material", "turn_grain", "hide"})
PATH_LOCAL = frozenset({"push_pull", "rect", "rename"})
TIE_NEUTRAL_OPS = frozenset({"set_material", "turn_grain", "hide", "rename"})
from plane_fit import cached_snapshot
from journal_file import (
    CHECKPOINT_MEMBER,
    FILE_FORMAT,
    FLOOR_MEMBER,
    FORMAT_KEY,
    JOURNAL_FORMAT,
    NEW_FILE_MSG,
    OLD_FILE_MSG,
    SAVE_SHA_KEY,
    add_branch,
    archive_tree,
    clean_tree,
    empty_tree,
    file_format_problem,
    freecad_changes,
    has_save_stamp,
    is_napkin_save,
    napkin_extra,
    opened_tree,
    read_journal,
    record_sync,
    stamp_document_xml,
    tree_ops,
    validate_journal as _validate_journal_dict,
)  # noqa: F401 (read_journal, OLD_FILE_MSG, NEW_FILE_MSG: tests import them from here)


_OP_ID_SCALARS = ("id", "body", "target_body", "new_id", "group", "assembly", "row", "object_id", "into")
_OP_ID_LISTS = ("targets", "new_ids")


def _op_id_strings(op, out):
    if not isinstance(op, dict):
        return
    if "op" in op and isinstance(op["op"], dict):
        op = op["op"]
    for k in _OP_ID_SCALARS:
        v = op.get(k)
        if isinstance(v, str) and v:
            out.add(v)
    for k in _OP_ID_LISTS:
        v = op.get(k)
        if isinstance(v, (list, tuple)):
            for item in v:
                if isinstance(item, str) and item:
                    out.add(item)
    groups = op.get("groups")
    if isinstance(groups, dict):
        for k, v in groups.items():
            if isinstance(k, str) and k:
                out.add(k)
            if isinstance(v, str) and v:
                out.add(v)
            elif isinstance(v, (list, tuple)):
                for item in v:
                    if isinstance(item, str) and item:
                        out.add(item)
    target = op.get("target")
    if isinstance(target, dict):
        rect = target.get("rect")
        if isinstance(rect, str) and rect:
            out.add(rect)
        face = target.get("face")
        if isinstance(face, dict):
            b = face.get("body")
            if isinstance(b, str) and b:
                out.add(b)
        region = target.get("region")
        if isinstance(region, dict):
            lines = region.get("lines")
            if isinstance(lines, (list, tuple)):
                for item in lines:
                    if isinstance(item, str) and item:
                        out.add(item)
    profile = op.get("profile")
    if isinstance(profile, dict):               # a sweep's or a revolve's drawings
        drawing = profile.get("drawing")
        out.update(item for item in [profile.get("rect"), *(drawing if isinstance(drawing, list) else [])]
                   if isinstance(item, str) and item)
    plane = op.get("plane")
    if isinstance(plane, dict):
        on = plane.get("on")
        if isinstance(on, dict):
            b = on.get("body")
            if isinstance(b, str) and b:
                out.add(b)
    fit = op.get("fit")
    if isinstance(fit, dict):
        tb = fit.get("target_body")
        if isinstance(tb, str) and tb:
            out.add(tb)
    cut = op.get("cut")
    if isinstance(cut, dict):
        for k in ("body", "op"):
            v = cut.get(k)
            if isinstance(v, str) and v:
                out.add(v)
    to_face = op.get("to_face")
    if isinstance(to_face, dict):
        b = to_face.get("body")
        if isinstance(b, str) and b:
            out.add(b)


def id_strings(value):
    """Extract only identifier fields from ops / dropped entries (never op types, keys, or material names; H351)."""
    out = set()
    if isinstance(value, str):
        if value:
            out.add(value)
    elif isinstance(value, dict):
        _op_id_strings(value, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, str):
                if item:
                    out.add(item)
            elif isinstance(item, dict):
                _op_id_strings(item, out)
    return out


def creations(op):
    """Stable ownership across typed amendments: payload changes do not create another entity."""
    oid = op.get("id", "")
    yield oid, "op:" + str(op.get("type", ""))
    if op.get("type") in ("new_board", "loft", "sweep", "revolve") and op.get("body"):
        yield op["body"], "body:" + oid
    for i, bid in enumerate(op.get("new_ids", [])):
        yield bid, f"body:{oid}:{i}"
    if op.get("type") == "make_assembly":
        yield op.get("new_id", ""), "assembly:" + oid
    if op.get("group"):
        yield op["group"], "group:" + oid
    for source, groups in op.get("groups", {}).items():
        for i, aid in enumerate(groups if isinstance(groups, list) else [groups]):
            yield aid, f"group:{oid}:{source}:{i}"


class IdRegistry:
    """Document-wide reservations, independent of the selected op path and FreeCAD's undo stack."""
    def __init__(self):
        self.reserved = set()
        self.owners = {}

    def accept(self, ops, reserved=()):
        owners = dict(self.owners)
        seen = set()
        for op in ops:
            for identity, owner in creations(op):
                if not identity:
                    continue
                # Test fixtures use short serial IDs as mutable slots;
                # all app allocations have 128 random bits and are checked strictly.
                modern = bool(re.fullmatch(r"[a-z]+[0-9]+_[0-9a-f]{32}", identity))
                if modern:
                    if identity in seen or (identity in owners and owners[identity] != owner):
                        raise OpError(f"ID collision: {identity}")
                seen.add(identity)
                owners[identity] = owner
        self.owners = owners
        self.reserved.update(id_strings(ops))
        self.reserved.update(reserved)

    def seed_native(self, doc):
        for obj in doc.Objects:
            for prop in ("BodyId", "RectId", "SSOp", "AssemblyId", "SSLineId"):
                value = getattr(obj, prop, "")
                if value:
                    self.reserved.add(str(value))


_HIDDEN_IN_FREECAD = {"App::Origin", "App::Line", "App::Plane", "App::Point", "TechDraw::DrawPage"}


_ISO_AXIS = (0.74290603, 0.30772206, 0.59447277)    # FreeCAD 1.1.4's isometric view, as it writes it (H306)
_ISO_ANGLE = 1.2171158


def fit_all_camera(box):
    """An Inventor orthographic camera string framing `box` (xmin, ymin, zmin, xmax, ymax, zmax) from the isometric side."""
    cx, cy, cz = [(box[i] + box[i + 3]) / 2 for i in range(3)]
    radius = max(1.0, 0.5 * math.dist(box[:3], box[3:]))
    ax, ay, az = _ISO_AXIS
    c, sn = math.cos(_ISO_ANGLE), math.sin(_ISO_ANGLE)
    back = (ax * az * (1 - c) + ay * sn, ay * az * (1 - c) - ax * sn, c + az * az * (1 - c))   # the rotated +Z
    dist = radius * 2
    pos = (cx + back[0] * dist, cy + back[1] * dist, cz + back[2] * dist)
    return ("OrthographicCamera {\n  viewportMapping ADJUST_CAMERA\n  position %.6g %.6g %.6g\n"
            "  orientation %s %s %s  %s\n  nearDistance %.6g\n  farDistance %.6g\n  aspectRatio 1\n"
            "  focalDistance %.6g\n  height %.6g\n\n}\n") % (
        *pos, *_ISO_AXIS, _ISO_ANGLE, dist - radius * 1.1, dist + radius * 1.1, dist, radius * 2.2)


def visible_box(model):
    """World bounds of shown boards, using their already evaluated native features."""
    box = App.BoundBox()
    for obj in model.bodies().values():
        bounds = model.board(obj).visible_bounds()
        if bounds is not None:
            box.add(bounds)
    if box.isValid():
        return (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax)


def _build_gui_document(doc_xml_or_root, previous=None, box=None):
    """Build GuiDocument.xml bytes so FreeCAD's window shows each object as the model says (T29)."""
    doc = doc_xml_or_root if isinstance(doc_xml_or_root, ET.Element) else ET.fromstring(doc_xml_or_root)
    kinds = {o.get("name"): o.get("type") for o in doc.find("Objects").findall("Object")}
    shown = {}
    for o in doc.find("ObjectData").findall("Object"):
        v = [p for p in o.iter("Property") if p.get("name") == "Visibility"]
        shown[o.get("name")] = bool(v) and v[0].find("Bool").get("value") == "true"
    old, camera = {}, None
    if previous and os.path.exists(previous):
        try:
            with zipfile.ZipFile(previous) as z:
                if "GuiDocument.xml" in z.namelist():
                    g = ET.fromstring(z.read("GuiDocument.xml"))
                    old = {vp.get("name"): vp for vp in g.iter("ViewProvider")}
                    camera = g.find("Camera")
                    if camera is not None and camera.get("napkin"):
                        camera = None       # our own fitted camera goes stale when the model moves; only FreeCAD's is kept
        except (zipfile.BadZipFile, ET.ParseError, OSError):
            pass
    out = ET.Element("Document", SchemaVersion="1", HasExpansion="1")
    ET.SubElement(out, "Expand")
    data = ET.SubElement(out, "ViewProviderData", Count=str(len(kinds)))
    for name, kind in kinds.items():
        vp = old.get(name)
        if vp is None:
            vp = ET.Element("ViewProvider", name=name, expanded="0")
            ET.SubElement(vp, "Properties", Count="0", TransientCount="0")
        props = vp.find("Properties")
        vis = [p for p in props.findall("Property") if p.get("name") == "Visibility"]
        if vis:
            prop = vis[0]
        else:
            prop = ET.SubElement(props, "Property", name="Visibility", type="App::PropertyBool", status="1")
            ET.SubElement(prop, "Bool", value="false")
            props.set("Count", str(len(props.findall("Property"))))
        on = shown.get(name, False) and kind not in _HIDDEN_IN_FREECAD
        prop.find("Bool").set("value", "true" if on else "false")
        data.append(vp)
    if camera is not None:
        out.append(camera)
    elif box is not None:
        ET.SubElement(out, "Camera", settings=fit_all_camera(box), napkin="1")
    return b"<?xml version='1.0' encoding='utf-8'?>\n" + ET.tostring(out)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_stream(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1 << 20), b""):
        h.update(chunk)
    return h.hexdigest()


def sha256(path):
    with open(path, "rb") as f:
        return sha256_stream(f)


# Copies of earlier points in the model's own history, so an undo after opening rebuilds from one (H468). A zip of
# deltas, `<ops>.zip` each, named in the journal's "checkpoints": a delta holds `manifest.json` (every member of FreeCAD's
# save, in order, with its hash) and only the members whose bytes the file itself doesn't hold. A checkpoint one action
# back shares nearly every shape file with the file around it, so a whole copy doubled the file.
# The second, older checkpoint (the anchor) moves up once it is more than this many ops behind the newest, to a point
# kept from about halfway, so it stays from ANCHOR_GAP / 2 to ANCHOR_GAP ops back: an undo after reopening to any point
# from it on replays at most ANCHOR_GAP ops, where it replayed every op from the start of the file (H468).
ANCHOR_GAP = 30
SHAPE_RE = re.compile(r"\.(brp|brep)$", re.I)


def _member_hash(data):
    """A member's hash in a checkpoint manifest: sha256 cut to 128 bits, against corruption, not attack; a manifest
    lists every member, and full hashes were a fifth of a delta."""
    return sha256_bytes(data)[:32]


def checkpoint_manifest(data):
    """[[member, sha256], ...] of an .FCStd's bytes, in its own order: what a delta must give back."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return [[i.filename, _member_hash(z.read(i.filename))] for i in z.infolist()]


def manifest_sha256(manifest):
    return sha256_bytes(json.dumps(manifest, separators=(",", ":")).encode("utf-8"))


def _shared_members(zin):
    """{sha256: member} of the members `finalize_fcstd` and `write_meta_journal` copy byte for byte: a delta may point
    at these. Document.xml is rewritten on every save, so it never is one."""
    return {_member_hash(zin.read(name)): name for name in zin.namelist()
            if name != "Document.xml" and not napkin_extra(name)}


def checkpoint_delta(data, manifest, shared):
    """The stored form of a checkpoint: its manifest and the members `shared` (by hash) doesn't hold."""
    have = set(shared)
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("manifest.json", json.dumps(manifest, separators=(",", ":")))
        written = set()
        for name, sha in manifest:
            if sha not in have and name not in written:
                out.writestr("m/" + name, src.read(name))
                written.add(name)
    return buf.getvalue()


def _mostly_shared(data, manifest, shared):
    """Whether most of a checkpoint's shapes (by stored bytes) are already in the file being written. FreeCAD writes a
    shape it reloaded from saved bytes (a reopen, a rebuild from a copy) with other bytes, and such a delta would hold
    nearly the whole file: it isn't written, and the journal's entry for it then finds no delta and offers nothing.
    Document.xml and the maps change at every save, so only shapes count."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            sizes = {i.filename: i.compress_size for i in z.infolist() if SHAPE_RE.search(i.filename)}
    except Exception:
        return False
    own = sum(sizes.get(name, 0) for name, sha in manifest if sha not in shared)
    return own * 2 <= sum(sizes.values())


def checkpoint_from_delta(zin, delta, want_manifest_sha):
    """The checkpoint an .FCStd (open as `zin`) stores as `delta`, as .FCStd bytes, or None when it can't be made whole
    or doesn't match the manifest the journal names: such a checkpoint is no starting point."""
    try:
        with zipfile.ZipFile(io.BytesIO(delta)) as dz:
            manifest = json.loads(dz.read("manifest.json"))
            if manifest_sha256(manifest) != want_manifest_sha:
                return None
            own = set(dz.namelist())
            shared = None
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as out:
                for name, sha in manifest:
                    if "m/" + name in own:
                        data = dz.read("m/" + name)
                    else:
                        if shared is None:
                            shared = _shared_members(zin)
                        if sha not in shared:
                            return None
                        data = zin.read(shared[sha])
                    if _member_hash(data) != sha:
                        return None
                    out.writestr(name, data)
            return buf.getvalue()
    except Exception:       # any damage (a bad stream, an unknown compression, ...) only means no starting point
        return None


def finalize_fcstd(fcstd_path, previous=None, floor_bytes=None, box=None, checkpoints=None, branch_files=None,
                   kept=None, pages_on=()):
    """Inject NapkinSaveSha256, GuiDocument.xml, and optional NapkinFloor.FCStd and checkpoints into a saved .FCStd.
    `checkpoints`: [(ops, FreeCAD's bytes, manifest)], each stored as a delta against this file (`checkpoint_delta`).
    `kept`: {member: bytes} of Napkin's additions to carry over as they are (`write_meta_journal`). Checkpoints are
    already zips, so they are stored, not compressed again. `pages_on`: drawing pages the file says are kept up to
    date, so FreeCAD redraws them; the live document never says so, which would redraw them at every save (H811)."""
    tmp_zip = fcstd_path + ".zip"
    try:
        with zipfile.ZipFile(fcstd_path, "r") as zin, zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zout:
            names = zin.namelist()
            # Before the copy below: writestr(item) moves each ZipInfo's offsets to the new zip's.
            shared = _shared_members(zin) if checkpoints else None
            doc_bytes = zin.read("Document.xml")
            root = ET.fromstring(doc_bytes)
            if pages_on:
                _keep_updated(root, pages_on)
            new_doc_bytes = stamp_document_xml(zin, root)
            zout.writestr("Document.xml", new_doc_bytes)
            for item in zin.infolist():
                if branch_files is not None and item.filename.startswith("NapkinBranches/"):
                    continue
                if item.filename in ("Document.xml", FLOOR_MEMBER, CHECKPOINT_MEMBER):
                    continue
                zout.writestr(item, zin.read(item.filename))
            if "GuiDocument.xml" not in names:
                zout.writestr("GuiDocument.xml", _build_gui_document(root, previous, box))
            for name, data in (branch_files or {}).items():
                zout.writestr("NapkinBranches/" + name, data, compress_type=zipfile.ZIP_STORED)
            if floor_bytes is not None:
                zout.writestr(FLOOR_MEMBER, floor_bytes)
            for name, data in (kept or {}).items():
                zout.writestr(name, data, compress_type=zipfile.ZIP_STORED)
            if checkpoints:
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as box_zip:
                    for n, data, manifest in checkpoints:
                        if _mostly_shared(data, manifest, shared):
                            box_zip.writestr(f"{n}.zip", checkpoint_delta(data, manifest, shared))
                zout.writestr(CHECKPOINT_MEMBER, buf.getvalue(), compress_type=zipfile.ZIP_STORED)
        os.replace(tmp_zip, fcstd_path)
    except Exception:
        if os.path.exists(tmp_zip):
            try:
                os.remove(tmp_zip)
            except OSError:
                pass
        raise


def _keep_updated(root, pages):
    """Mark each of these drawing pages' KeepUpdated on in `root`, and not left waiting for a recompute: what
    saving with the flag on writes, without the redraw."""
    for obj in root.findall("./Objects/Object"):
        if obj.get("name") in pages:
            obj.attrib.pop("Touched", None)
    for obj in root.findall("./ObjectData/Object"):
        if obj.get("name") in pages:
            obj.find("./Properties/Property[@name='KeepUpdated']/Bool").set("value", "true")


def atomic_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def saving_path(model_path):
    base, ext = os.path.splitext(model_path)
    return base + ".saving" + ext


def write_meta_journal(fcstd_path, j, update_sha=True, key="NapkinJournal"):
    """Update NapkinJournal, or the Meta entry `key`, (and optionally NapkinContentSha256) in a .FCStd's Document.xml Meta."""
    floor_bytes = None
    kept = {}
    tmp_zip = fcstd_path + ".meta.tmp"
    with zipfile.ZipFile(fcstd_path, "r") as zin, zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zout:
        if FLOOR_MEMBER in zin.namelist():
            floor_bytes = zin.read(FLOOR_MEMBER)
        if CHECKPOINT_MEMBER in zin.namelist():    # delta checkpoints, whose shared members stay as they are
            kept[CHECKPOINT_MEMBER] = zin.read(CHECKPOINT_MEMBER)
        root = ET.fromstring(zin.read("Document.xml"))
        meta_map = root.find("./Properties/Property[@name='Meta']/Map")
        for item in list(meta_map.findall("Item")):
            if item.get("key") == key:
                meta_map.remove(item)
        ET.SubElement(meta_map, "Item", key=key, value=json.dumps(j, separators=(",", ":")))
        meta_map.set("count", str(len(meta_map.findall("Item"))))
        new_doc_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        zout.writestr("Document.xml", new_doc_bytes)
        for item in zin.infolist():
            if item.filename == "Document.xml":
                continue
            zout.writestr(item, zin.read(item.filename))
    os.replace(tmp_zip, fcstd_path)
    if update_sha:
        finalize_fcstd(fcstd_path, floor_bytes=floor_bytes, kept=kept)


def file_rev(path):
    """The NapkinRev a .FCStd carries, read from its Document.xml without opening it (None if it has none)."""
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("Document.xml").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    m = re.search(r'<Item key="NapkinRev" value="(\d+)"', xml)
    return int(m.group(1)) if m else None


def inspect_disk_state(path):
    """Read-only check of a .FCStd on disk: its NapkinRev and whether it is external (not a matching Napkin save)."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("Document.xml"))
    meta = {item.get("key"): item.get("value")
            for item in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
    rev = int(meta.get("NapkinRev", "0") or 0)
    j = None
    raw_j = meta.get("NapkinJournal")
    if raw_j:
        try:
            j = _validate_journal_dict(json.loads(raw_j))
        except ValueError:
            j = None
    content_ok = is_napkin_save(path, meta=meta)
    external = not (j and content_ok and int(j.get("rev", -1)) == rev)
    return {"rev": rev, "external": external, "keep_token": meta.get("NapkinKeepToken") or None}


# Display units saved in doc.Meta["NapkinUnits"] (I57, I62): canonical "<format>:<rounding>" strings.
# Unrecognized or absent values read as None so opening never fails (I62).
UNIT_SPECS = {
    f"{info['id']}:{precision}"
    for info in shared_fact("display_formats")
    for precision in info["precisions"]
}


def parse_units(value):
    """Return the canonical units string if valid, else None (absent or unreadable never stops open, I62)."""
    return value if isinstance(value, str) and value in UNIT_SPECS else None


_NUMBER_MM = re.compile(r"(?<![\w.])((?:-?\d+(?:\.\d+)?(?: x | and ))?)(-?\d+(?:\.\d+)?) mm\b")


def lengths_in(units, text):
    """What an action tells the window, its lengths in the model's units (H785): the worker writes them in mm ("at 6.35
    mm", "2 x 3 mm"). One too small to show in those units stays in mm, and so do two that would read the same ("can't
    be 1/16", the largest that fits is 1/16"")."""
    if units is None or units.startswith("mm:"):
        return text

    def shown(mm):
        out = format_length(float(mm), units)
        return f"{mm} mm" if out.lstrip("~-").startswith("0") and "." not in out else out

    def parts(found):
        first = re.match(r"(\S+)( x | and )", found[1])
        return ([first[1]] if first else []) + [found[2]], first[2] if first else ""

    values = {}
    for found in _NUMBER_MM.finditer(text):
        for mm in parts(found)[0]:
            values.setdefault(shown(mm), set()).add(float(mm))
    alike = {mm for same in values.values() if len(same) > 1 for mm in same}

    def swap(found):
        lengths, between = parts(found)
        return between.join(f"{mm} mm" if float(mm) in alike else shown(mm) for mm in lengths)
    return _NUMBER_MM.sub(swap, text)


def parse_hyphens(value):
    """The model's hyphen style (doc.Meta["NapkinHyphens"], I143): "join" (1-3/4 is 1 3/4) or "subtract"; else None,
    a model whose first measure hasn't set it yet."""
    return value if value in ("join", "subtract") else None


def validate_project(path):
    """FreeCAD may return an empty document on bad XML instead of raising."""
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("Document.xml"))
        if root.tag != "Document":
            raise OpError("Invalid project file: Document.xml has no Document root")
        bad_entry = archive.testzip()
        if bad_entry is not None:
            raise OpError(f"Invalid project file: damaged {bad_entry}")


def aside_name(model_path, when=None):
    """Where 'Keep Napkin's' puts FreeCAD's save first (A36): <model>.freecad-<time>.FCStd, never an existing file."""
    base, ext = os.path.splitext(model_path)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(when))
    name, n = f"{base}.freecad-{stamp}{ext}", 2
    while os.path.exists(name):
        name, n = f"{base}.freecad-{stamp}-{n}{ext}", n + 1
    return name


def _norm(v):
    """Numbers compare by value: Godot hands 18 back as 18.0, and float noise isn't a different op."""
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        r = round(float(v), 9)
        return int(r) if r == int(r) else r
    if isinstance(v, dict):
        return {k: _norm(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_norm(x) for x in v]
    return v


def canon(op):
    return json.dumps(_norm(op), sort_keys=True, separators=(",", ":"))


@contextmanager
def no_backups():
    """Disable FreeCAD's .FCBak backups only for our own saves, restoring the user's setting (A41)."""
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    had = "CreateBackupFiles" in prefs.GetBools()
    prev = prefs.GetBool("CreateBackupFiles", True)
    prefs.SetBool("CreateBackupFiles", False)
    try:
        yield
    finally:
        if had:
            prefs.SetBool("CreateBackupFiles", prev)
        else:
            prefs.RemBool("CreateBackupFiles")


AUTOSAVE_COPIES = 3
AUTOSAVE_BYTES = 16 * 1024 * 1024


@dataclass
class RestorePoint:
    """One whole copy of the model kept for rebuild or path restore.

    ops: how many actions it holds (`len(entries)`, 0 for a FreeCAD save branch).
    reason: why it is kept — "wall", "recent", "anchor", "next_anchor", or "freecad_save".
    until: when it may go — derived from `reason` via `UNTIL`.
    """
    UNTIL = {"wall": "replaced", "recent": "evicted", "anchor": "passed", "next_anchor": "passed", "freecad_save": "file"}
    data: bytes
    reason: str
    entries: tuple = ()
    key: str = ""
    _manifest: list = field(default=None, repr=False, compare=False)

    @property
    def ops(self):
        return len(self.entries)

    @property
    def until(self):
        return self.UNTIL[self.reason]

    def manifest(self):
        if self._manifest is None:
            try:
                self._manifest = checkpoint_manifest(self.data)
            except (zipfile.BadZipFile, ValueError):
                return None
        return self._manifest


class Session:
    """One live document bound to one .FCStd file.

    applied: one entry per op the document has seen, in order: {op, key, status, message, changed, ms}.
    Each ok op is exactly one FreeCAD undo transaction; failed ops were aborted and left none.
    undo_floor: the wall where undo stops (ops before this index came from a file FreeCAD changed);
    it stays separate from `restore_points` because a wall can stand where no copy survives."""

    def __init__(self, model_path, fresh=False, outside_reload=False):
        self.path = os.path.abspath(model_path) if model_path else None
        self.session_id = secrets.token_hex(16)
        self.applied = []
        self.ids = IdRegistry()
        self.undo_floor = 0        # the wall: undo stops before this action index (a rule, not a copy)
        self._wall_sha = None      # expected sha256 of the wall's restore point when FreeCAD set a wall (even at 0 ops)
        self.restore_points = []   # [RestorePoint]: wall, recent, anchor, next_anchor, freecad_save
        self._saved_drawings = {}  # drawing line -> json bytes carried across a rebuild or path switch
        self.external = False
        self.rev = 0
        self.units = None          # saved display units (doc.Meta["NapkinUnits"], I57); kept across rebuilds
        self.hyphens = None        # what a hyphen before a fraction means here (doc.Meta["NapkinHyphens"], I143)
        self.dirty = False
        self.session_base = 0
        self.doc = None
        self.file_sig = None
        self.file_sha = None       # the sha256 of the file as we last read or wrote it: an outside save differs (A36)
        self.opened_sha = None     # the sha256 the file had when opened (project_files trusts its saved record once)
        self.rev_ops = {}          # rev -> the applied entries that revision of the file holds (what a reload keeps)
        self.frame_cache = {}      # board Name -> (key, shapes, stock_frame): plane_fit.cached_snapshot (H265)
        self.in_freecad = set()    # IDs of actions read back from a FreeCAD save (H639): the history says "in FreeCAD"
        self._live_ties = None     # BodyId -> [tie dict, ...]: live ties from the last sync/open (H343)
        self._broken_ties = {}     # BodyId -> [tie dict, ...]: ties broken by the latest sync (H343)
        self._paths_memo = None    # (doc, ops facts, level paths): level_paths() (H464, H478)
        self._previewed = []       # the mesh files of the last preview (H867)
        self._names_cache = None   # incremental ModelNames index tied to self.doc / self.model (H738)
        self._freecad_changes_cache = None  # (file_sha, (model_changed, drawings_changed)): avoids walking twice
        self._unmodified_sha = None         # file_sha of a freshly opened Napkin file before any edit (H831)
        self._last_export = None            # (abs_outdir, boards) from the latest export of this document state
        self._index_written = None          # (abs_outdir, file_sha) already written to open_index.json
        self._taken_back_ops = ()           # ops just taken back during sync, still known if a branch names them
        self.tree = empty_tree()   # the history tree past the floor (H431, U01): journal_file's format, saved with the ops
        if self.path and not fresh and os.path.exists(self.path):
            if (why := file_format_problem(self.path)) is not None:
                raise OpError(why)     # wrong Napkin format: refused before anything is read or removed (A77)
        if self.path and not fresh and not outside_reload:
            sp = saving_path(self.path)
            if os.path.exists(sp):
                try:
                    os.remove(sp)
                except OSError:
                    pass
        if self.path and os.path.exists(self.path) and not fresh:
            self._open_existing(outside_reload)
        else:
            self._new_doc()
            if self.path and not fresh:
                import project_files      # a Napkin Assembly project without its .napkin model is in its files (T410)
                try:
                    project_files.restore(self)
                except Exception:
                    self.close()
                    raise

    # ----- document lifecycle -----
    def _doc_label(self):
        return os.path.splitext(os.path.basename(self.path))[0] if self.path else "Napkin"

    def _new_doc(self):
        if self.doc is not None:
            App.closeDocument(self.doc.Name)
        self.doc = App.newDocument("Napkin")
        self.doc.Label = self._doc_label()
        self.doc.UndoMode = 1
        self.model = Model(self.doc)
        self.frame_cache = {}
        self._paths_memo = None
        self._names_cache = None
        self._unmodified_sha = self._last_export = None

    def _load_file(self, path=None):
        """Open the model file as the live document."""
        self.doc, self.model, _ = self._open_document(path or self.path)
        if self.path:
            self.doc.Label = self._doc_label()

    @staticmethod
    def _open_document(path):
        doc = App.openDocument(path)
        try:
            doc.UndoMode = 1
            drawing = drawing_pages(doc)
            for page in drawing:
                page.KeepUpdated = False
            doc.recompute()
            model = Model(doc)
            model.refresh_row_copies()          # links to a whole row, saved before H872
        except Exception:
            App.closeDocument(doc.Name)
            raise
        return doc, model, drawing

    def restore_point(self, reason, key=None):
        """Find a restore point by its reason (and optional key)."""
        return next((rp for rp in self.restore_points if rp.reason == reason and (key is None or rp.key == key)), None)

    def _wall_record(self):
        return {"sha256": self._wall_sha, "ops": self.undo_floor} if self._wall_sha is not None else None

    def _set_wall(self, sha, data=None):
        """Set the wall's expected sha and optional restore point, replacing any earlier wall point."""
        kept = [rp for rp in self.restore_points if rp.reason != "wall"]
        self._wall_sha = sha
        if data is not None:
            kept.append(RestorePoint(data=data, reason="wall", entries=tuple(self.applied[:self.undo_floor]), key=sha))
        self.restore_points = kept

    def _capture_wall(self):
        """Capture a wall restore point in memory from the live document at the wall (A38, A42)."""
        with tempfile.TemporaryDirectory(prefix="napkin-floor-") as td:
            tmp = os.path.join(td, "floor.FCStd")
            with no_backups():
                self.doc.saveCopy(tmp)
            with open(tmp, "rb") as f:
                data = f.read()
        self._set_wall(sha256_bytes(data), data)

    def _freecad_save_bytes(self, digest):
        point = self.restore_point("freecad_save", digest)
        if point is None or sha256_bytes(point.data) != digest:
            raise OpError("The saved FreeCAD branch is missing or damaged")
        return point.data

    def _add_freecad_save(self, digest, data):
        if self.restore_point("freecad_save", digest) is None:
            self.restore_points = [*self.restore_points, RestorePoint(data=data, reason="freecad_save", key=digest)]

    @contextmanager
    def _open_bytes(self, data):
        """Open `.FCStd` bytes in a temporary FreeCAD document, closing it and restoring the live active document."""
        with tempfile.NamedTemporaryFile(suffix=".FCStd") as tmp:
            tmp.write(data)
            tmp.flush()
            doc, model, _ = self._open_document(tmp.name)
            try:
                yield doc, model
            finally:
                App.closeDocument(doc.Name)
                if self.doc is not None:
                    App.setActiveDocument(self.doc.Name)

    def _open_existing(self, outside_reload=False):
        if outside_reload:
            validate_project(self.path)
        self._load_file()
        if (why := file_format_problem(meta=self.doc.Meta)) is not None:
            self.close()
            raise OpError(why)
        file_meta_rev = int(self.doc.Meta.get("NapkinRev", "0") or 0)
        self.rev = file_meta_rev
        self.units = parse_units(self.doc.Meta.get("NapkinUnits"))
        self.hyphens = parse_hyphens(self.doc.Meta.get("NapkinHyphens"))
        self.file_sha = sha256(self.path)
        self.opened_sha = self.file_sha
        j = None
        raw_meta_j = self.doc.Meta.get("NapkinJournal")
        if raw_meta_j:
            try:
                j = _validate_journal_dict(json.loads(raw_meta_j))
            except ValueError:
                j = None
        content_ok = is_napkin_save(self.path, meta=self.doc.Meta)
        # ours when the content hash and revision match; otherwise FreeCAD (or something else) wrote it
        self.external = not (j and content_ok and int(j.get("rev", -1)) == file_meta_rev)
        opened = []
        if j:
            upgraded_ops = list(j.get("ops", []))
            for op, st in zip(upgraded_ops, j.get("status", [])):
                opened.append(st.get("status") == "ok")
                if st.get("status") == "ok":           # failed ops left nothing in the file
                    self.applied.append({"op": op, "key": canon(op), "id": op.get("id"), "type": op.get("type"), **st})
            if outside_reload and int(j.get("rev", -1)) > file_meta_rev:
                self.rev = int(j["rev"])
                self.rev_ops[self.rev] = self.applied
                self.applied = self._file_ops(self.path, file_meta_rev)
            self.in_freecad = set(j.get("in_freecad", []))
            self.ids.owners.update(j.get("id_owners", {}))
            self.ids.accept(upgraded_ops, j.get("reserved_ids", []))
        self.ids.seed_native(self.doc)
        # undo stops at a FreeCAD change: one since the journal, or one a reload took in earlier (the journal's floor)
        floor = min(int((j or {}).get("floor", 0) or 0), len(self.applied))
        self.undo_floor = len(self.applied) if self.external else floor
        self.tree = self._opened_tree(j, opened)
        self.session_base = len(self.applied)
        self.rev_ops[file_meta_rev] = list(self.applied)
        self.doc.clearUndos()
        self._load_restore_points(j, outside_reload)
        self._unmodified_sha = self.file_sha if not self.external and not outside_reload else None
        self.file_sig = self.disk_sig()

    def _load_restore_points(self, j, outside_reload):
        """Load every restore point the file carries (FreeCAD save branches, wall copy, and delta checkpoints),
        plus saved drawings, in one zip read. Damaged checkpoints or wall copies offer no starting point and never
        stop the file opening; a missing or tampered wall copy leaves the wall standing without a copy."""
        with zipfile.ZipFile(self.path, "r") as z:
            names = set(z.namelist())
            for name in names:
                if not name.startswith("NapkinBranches/"):
                    continue
                key = name.removeprefix("NapkinBranches/")
                if key.startswith("drawings-"):
                    self._saved_drawings[key.removeprefix("drawings-")] = z.read(name)
                else:
                    self._add_freecad_save(key, z.read(name))
            if self.external and not outside_reload:
                self._capture_wall()
                return
            fc = (j or {}).get("floor_copy")
            want_sha = fc.get("sha256") if isinstance(fc, dict) else None
            wall_data = None
            if isinstance(fc, dict) and not self.external and want_sha and fc.get("ops") == self.undo_floor and FLOOR_MEMBER in names:
                try:
                    raw = z.read(FLOOR_MEMBER)
                    if sha256_bytes(raw) == want_sha:
                        wall_data = raw
                except (OSError, zipfile.BadZipFile):
                    pass
            self._set_wall(want_sha, wall_data)
            if not j or self.external or outside_reload:
                return
            ops, statuses = list(j.get("ops", [])), list(j.get("status", []))

            def entries(n):
                if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= min(len(ops), len(statuses)):
                    return None
                m = sum(1 for st in statuses[:n] if st.get("status") == "ok")
                return m if self.undo_floor <= m < len(self.applied) else None

            found = []
            try:
                cps = j.get("checkpoints")
                if (isinstance(cps, list) and cps and CHECKPOINT_MEMBER in names
                        and z.getinfo(CHECKPOINT_MEMBER).file_size <= 2 * AUTOSAVE_BYTES):
                    with zipfile.ZipFile(io.BytesIO(z.read(CHECKPOINT_MEMBER))) as box:
                        inside = set(box.namelist())
                        for cp in cps:
                            member = f"{cp.get('ops') if isinstance(cp, dict) else ''}.zip"
                            if not isinstance(cp, dict) or member not in inside or (m := entries(cp.get("ops"))) is None:
                                continue
                            try:
                                data = checkpoint_from_delta(z, box.read(member), cp.get("manifest"))
                            except Exception:       # one damaged delta leaves the other
                                data = None
                            if data is not None and len(data) <= AUTOSAVE_BYTES:
                                found.append((m, data))
            except Exception:       # a damaged checkpoint is no starting point, never a reason the file won't open
                return
        found.sort(key=lambda pair: pair[0])
        added = []
        if len(found) > 1:
            added.append(RestorePoint(data=found[0][1], reason="anchor", entries=tuple(self.applied[:found[0][0]])))
        if found:
            added.append(RestorePoint(data=found[-1][1], reason="recent", entries=tuple(self.applied[:found[-1][0]])))
        if added:
            self.restore_points = [*self.restore_points, *added]

    def _opened_tree(self, j, opened):
        """The history tree a journal holds (H431). A journal before 0.2 has none: its ops are one path. A file
        FreeCAD changed since (external) can't replay any of it, so all of it is kept as an earlier, archived tree."""
        if not j:
            return empty_tree()
        floor = min(int(j.get("floor", 0) or 0), len(opened))
        ops = list(j.get("ops", []))[floor:]
        ok = opened[floor:]
        tree = clean_tree(j.get("tree"), len(ops))
        self.ids.reserved.update(id_strings(tree_ops(tree)))
        if self.external:
            return archive_tree(tree, ops, ok, j.get("rev"), time.strftime("%Y-%m-%dT%H:%M:%S"))
        return opened_tree(tree, ops, ok)

    def _label_nodes(self, tree, keys):
        """Each new step remembers what the boards it names were called (the History panel's label for a board
        undone, or only on another path, H431)."""
        if not keys:
            return
        names_now, bodies = self.names_now(), self.model.bodies()
        ops = dict(zip(tree["path"], (e["op"] for e in self.applied[self.undo_floor:])))
        for key in keys:
            names = {i: names_now.board_name(bodies[i]) for i in sorted(id_strings(ops.get(key, {}))) if i in bodies}
            if names:
                tree["labels"][key] = names

    def tree_ops_ok(self):
        """The current path past the floor, as the tree aligns with it: (ops, ok?)."""
        tail = self.applied[self.undo_floor:]
        return [e["op"] for e in tail], [e["status"] == "ok" for e in tail]

    def disk_sig(self):
        try:
            st = os.stat(self.path)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def changed_on_disk(self):
        """True when someone else wrote the file since we last read or saved it (an open reloads it)."""
        return self.path is not None and self.file_sig is not None and self.disk_sig() != self.file_sig

    # ----- outside saves (A36, T64) -----
    def outside_sig(self):
        """The file's (mtime, size) when it isn't what we last read or wrote, else None (a cheap stat)."""
        sig = self.disk_sig() if self.path and self.file_sig is not None else None
        return sig if sig is not None and sig != self.file_sig else None

    def same_bytes(self, sig):
        """The file was touched but holds the bytes we last read or wrote (a copy back, a touch): not an outside
        save. Then sig is ours from now on."""
        if self.file_sha is not None and sha256(self.path) == self.file_sha:
            self.file_sig = sig
            return True
        return False

    def copy_outside_aside(self):
        """'Keep Napkin's' (A36): FreeCAD's file is copied to <model>.freecad-<time>.FCStd before ours goes
        over it. Returns the copy's path."""
        aside = aside_name(self.path)
        shutil.copy2(self.path, aside)
        return aside

    def board_marks(self):
        """What each board looks like, to tell which boards a reload changed: its box, volume, area, wood, hidden."""
        m = self.model
        out = {}
        for bid, obj in m.bodies().items():
            ws = m.world_shape(obj)
            bb = exact_box(ws)
            out[bid] = (tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)),
                        round(ws.Volume, 1), round(ws.Area, 1), material_of(m, obj),
                        bool(getattr(obj, "SSHidden", False)))
        return out

    def _file_ops(self, path, frev):
        """Read the file's journal for this revision, falling back to the session's history."""
        if frev is not None:
            try:
                j = read_journal(os.fspath(path))
                if j and int(j.get("rev", -1)) == frev:
                    return [{"op": op, "key": canon(op), "id": op.get("id"), "type": op.get("type"), **st}
                            for op, st in zip(j["ops"], j["status"]) if st.get("status") == "ok"]
            except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
                pass  # A damaged journal leaves the historical fallback available.
        if frev in self.rev_ops:
            return list(self.rev_ops[frev])
        return []

    @staticmethod
    def _journal_from_meta(meta):
        """Parse (journal, frev) from a saved file's Meta; frev is None when missing/invalid."""
        try:
            frev = int(meta.get("NapkinRev") or 0) or None
        except ValueError:
            frev = None
        raw_j = meta.get("NapkinJournal")
        try:
            j = _validate_journal_dict(json.loads(raw_j)) if raw_j else None
        except ValueError:
            j = None
        return j, frev

    @staticmethod
    def _doc_changes(doc, archive, root, ignore_rebuild_ids=False):
        with tempfile.TemporaryDirectory(prefix="napkin-base-") as td:
            base_path = os.path.join(td, "base.FCStd")
            with no_backups():
                doc.saveCopy(base_path)
            return freecad_changes(archive, base_path, root=root, ignore_rebuild_ids=ignore_rebuild_ids)

    def _freecad_changes(self, archive, root, meta, file_sha):
        """Worked out only when a FreeCAD save arrives: did FreeCAD change the model, the Plans page, or both
        relative to the version FreeCAD opened (from an in-memory restore point, the live doc, or a scratch replay)?
        Returns `(model_changed, drawings_changed)`."""
        if self._freecad_changes_cache and self._freecad_changes_cache[0] == file_sha:
            return self._freecad_changes_cache[1]
        has_page = any(o.get("type", "").startswith("TechDraw::") for o in root.findall("./Objects/Object"))
        result = (True, has_page)
        j, frev = self._journal_from_meta(meta)
        if frev is not None and j is not None and int(j.get("rev", -1)) == frev:
            base_ops = [op for op, st in zip(j.get("ops", []), j.get("status", []))
                        if isinstance(op, dict) and st.get("status") == "ok"]
            base_floor = min(int(j.get("floor", 0) or 0), len(base_ops))
            base_keys = [canon(op) for op in base_ops]
            rp = next((c for c in reversed(self.restore_points)
                       if self.undo_floor == base_floor and c.reason != "freecad_save"
                       and [e["key"] for e in c.entries if e["status"] == "ok"] == base_keys), None)
            if rp is not None:
                result = freecad_changes(archive, rp.data, root=root)
            elif (self.undo_floor == base_floor
                  and [e["key"] for e in self.applied if e["status"] == "ok"] == base_keys):
                result = self._doc_changes(self.doc, archive, root)
            elif base_floor == 0 or (base_floor == self.undo_floor and self.restore_point("wall") is not None):
                scratch = Session(None, fresh=True)
                try:
                    scratch.restore_points = [p for p in self.restore_points if p.reason == "freecad_save"]
                    if base_floor > 0:
                        wall = self.restore_point("wall")
                        scratch._load_snapshot(wall.data)
                        scratch.applied = list(wall.entries)
                        scratch.undo_floor = scratch.session_base = base_floor
                        scratch._set_wall(self._wall_sha, wall.data)
                    scratch.sync(base_ops)
                    if all(e["status"] == "ok" for e in scratch.applied):
                        result = self._doc_changes(scratch.doc, archive, root, ignore_rebuild_ids=True)
                except Exception:
                    result = (True, has_page)
                finally:
                    scratch.close()
                    if self.doc is not None:
                        App.setActiveDocument(self.doc.Name)
        self._freecad_changes_cache = (file_sha, result)
        return result

    def freecad_save_info(self):
        """Inspect a native FreeCAD save on disk. Returns None when the file isn't a FreeCAD save of a Napkin model;
        otherwise {"rev", "drawings_only", "unchanged"}, where `unchanged` is True only when the file names the exact
        revision FreeCAD opened and Napkin hasn't changed since (no newer save, no unsaved edits, same ok ops)."""
        try:
            with open(self.path, "rb") as f:
                data = f.read()
            file_sha = sha256_bytes(data)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                root = ET.fromstring(archive.read("Document.xml"))
                meta = self._file_meta(root)
                if not (meta.get("NapkinJournal") and has_save_stamp(meta) and not is_napkin_save(archive, meta=meta)):
                    return None
                model_changed, _ = self._freecad_changes(archive, root, meta, file_sha)
                drawings_only = not model_changed
        except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile):
            return None
        j, frev = self._journal_from_meta(meta)
        unchanged = False
        if frev is not None and j is not None and int(j.get("rev", -1)) == frev:
            if not self.external and not self.dirty and self.rev == frev:
                file_keys = [canon(op) for op, st in zip(j.get("ops", []), j.get("status", []))
                             if st.get("status") == "ok"]
                unchanged = ([e["key"] for e in self.applied if e["status"] == "ok"] == file_keys)
        return {"rev": frev, "drawings_only": drawings_only, "unchanged": unchanged}

    def is_freecad_save(self):
        """A native save retained our revision stamp but changed the saved document."""
        return self.freecad_save_info() is not None

    @staticmethod
    def _file_meta(root):
        return {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}

    def _base_ops_from_bytes(self, data):
        """(base_ops, base_tree, "") from a saved FreeCAD file's embedded NapkinJournal: the actions that rebuild the
        version FreeCAD opened. (None, None, why) when they don't: that version isn't known, or it holds an earlier
        FreeCAD save kept whole (the journal's floor), which no action makes, so it would look new (H837)."""
        unknown = "Napkin doesn't know which version FreeCAD opened, so it can't compare the two sets of changes."
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                root = ET.fromstring(archive.read("Document.xml"))
                meta = self._file_meta(root)
                j, frev = self._journal_from_meta(meta)
                if frev is None or j is None or int(j.get("rev", -1)) != frev:
                    return None, None, unknown
                if int(j.get("floor", 0) or 0):
                    return None, None, ("The version FreeCAD opened holds an earlier FreeCAD save that Napkin's actions "
                                        "don't make, so Napkin can't tell FreeCAD's new changes from it. Switch or stay "
                                        "to choose.")
                ops = [op for op, st in zip(j.get("ops", []), j.get("status", []))
                       if isinstance(op, dict) and st.get("status") == "ok"]
                tree = j.get("tree") if isinstance(j.get("tree"), dict) else None
                return ops, tree, ""
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError, zipfile.BadZipFile):
            return None, None, unknown

    def _apply_merged_ops(self, digest, analysis, outdir, write_boards=False):
        """Apply analyzed FreeCAD edits on top of Napkin's live model as one undo group, keeping the branch."""
        before = self.board_marks()
        fc_ids = list(analysis.get("fc_ids", []))
        group_id = f"fcmerge-{digest[:8]}"
        groups = dict(self.tree.get("groups", {}))
        for op_id in fc_ids:
            groups[op_id] = group_id
        self.sync(analysis["merged_ops"], groups=groups)
        self.in_freecad |= set(fc_ids)
        self.dirty = True
        self.save(outdir)
        after = self.board_marks()
        boards = self.export(outdir, write_boards=write_boards)[0] if outdir else []
        changed = sorted(b for b in after if before.get(b) != after[b])
        removed = sorted(b for b in before if b not in after)
        return {"changed": changed, "removed": removed, "dropped": [], "boards": boards,
                "branched": False, "in_freecad": sorted(self.in_freecad),
                "tie_notes": analysis.get("tie_notes", [])}

    def _analyze_freecad_save(self, data):
        """Compare a saved FreeCAD copy against the live session from their common base version (A74)."""
        from come_back import analyze_both_changed
        base_ops, base_tree, why = self._base_ops_from_bytes(data)
        if base_ops is None:
            return {"kind": "cannot_merge", "reason": why}
        with zipfile.ZipFile(io.BytesIO(data)) as archive:       # the page is Napkin's, unless FreeCAD changed it (H842)
            root = ET.fromstring(archive.read("Document.xml"))
            _, page_changed = self._freecad_changes(archive, root, self._file_meta(root), sha256_bytes(data))
            if page_changed:
                return {"kind": "cannot_merge", "reason": "The Plans page changed in FreeCAD too, and Napkin can't merge a page."}
        with self._open_bytes(data) as (doc, model):
            return analyze_both_changed(base_ops, base_tree, self, doc, model)

    def merge_freecad_branch(self, branch_id, outdir, write_boards=False):
        """Merge a previously recorded `freecad-<digest>` branch onto the current live model (FreeCAD wins clashes)."""
        digest = str(branch_id).removeprefix("freecad-")
        data = self._freecad_save_bytes(digest)
        analysis = self._analyze_freecad_save(data)
        if analysis["kind"] in ("clean_merge", "clash"):
            info = self._apply_merged_ops(digest, analysis, outdir, write_boards=write_boards)
            info.update(branch_id=f"freecad-{digest}", merge_kind="merged", clashes=analysis.get("clashes", []))
            return info
        boards = self.export(outdir, write_boards=write_boards)[0] if outdir else []
        return {"changed": [], "removed": [], "dropped": [], "boards": boards,
                "branched": True, "branch_id": f"freecad-{digest}", "merge_kind": "cannot_merge",
                "clashes": [], "clash_reason": analysis.get("reason", "FreeCAD saved a change Napkin can't merge.")}

    def record_freecad_save(self, outdir, write_boards=False, analyze=False):
        """Attach the exact file to the revision FreeCAD opened, keeping the selected Napkin path.
        When `analyze=True` and the save isn't plans-only (H776 / A74), compare both sides from the base version
        after saving the branch: auto-merge non-clashing edits as one undo step, or report clashes / cannot-merge."""
        with open(self.path, "rb") as source:
            data = source.read()
            stat = os.fstat(source.fileno())
        digest = sha256_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            root = ET.fromstring(archive.read("Document.xml"))
            meta = self._file_meta(root)
            if not has_save_stamp(meta) or is_napkin_save(archive, meta=meta):
                raise OpError("The outside file changed before its FreeCAD save could be recorded")
            try:
                journal = json.loads(meta["NapkinJournal"])
            except ValueError:
                journal = {}
            if not isinstance(journal, dict):
                journal = {}
            model_changed, _ = self._freecad_changes(archive, root, meta, digest)
            drawings_only = not model_changed
        known = {*self.tree["path"], *(n["id"] for n in self.tree["branches"])}
        parent = next((key for key in reversed(journal.get("tree", {}).get("path", [])) if key in known), "")
        key = "freecad-" + digest
        if drawings_only and key not in known:
            with self._open_bytes(data) as (doc, _):
                pages = drawing_content(doc)
            self.doc.openTransaction("Take FreeCAD drawings")
            try:
                restore_drawings(self.doc, pages)
                self._close_transaction(False)
            except Exception:
                self._close_transaction(True)
                raise
        if key not in known:
            self._add_freecad_save(digest, data)
            op = {"type": "freecad_save", "id": key, "snapshot": digest}
            self.tree["branches"].append({"id": key, "parent": parent, "op": op})
        # Always persist Napkin's live model + FreeCAD's branch first (G09).
        self.dirty = True
        self.save(outdir, expected_sig=(stat.st_mtime_ns, stat.st_size))
        if analyze and not drawings_only:
            return self.compare_freecad_branch(key, outdir, write_boards)
        boards = self.export(outdir, write_boards=write_boards)[0] if outdir else []
        return {"changed": [], "removed": [], "dropped": [], "boards": boards,
                "branched": True, "plans_merged": drawings_only, "branch_id": key}

    def compare_freecad_branch(self, branch_id, outdir, write_boards=False):
        """Compare a recorded FreeCAD save with the live model from the version FreeCAD opened (A74): merge edits that
        don't clash as one undo step, or report the clashes, or why it can't be merged."""
        digest = branch_id.removeprefix("freecad-")
        analysis = self._analyze_freecad_save(self._freecad_save_bytes(digest))
        if analysis["kind"] == "clean_merge":
            info = self._apply_merged_ops(digest, analysis, outdir, write_boards=write_boards)
            info.update(branch_id=branch_id, merge_kind="auto_merged", clashes=[])
            return info
        boards = self.export(outdir, write_boards=write_boards)[0] if outdir else []
        if analysis["kind"] == "clash":
            return {"changed": [], "removed": [], "dropped": [], "boards": boards,
                    "branched": True, "branch_id": branch_id, "merge_kind": "clash",
                    "clashes": analysis["clashes"], "tie_notes": analysis.get("tie_notes", [])}
        return {"changed": [], "removed": [], "dropped": [], "boards": boards,
                "branched": True, "branch_id": branch_id, "merge_kind": "cannot_merge", "clashes": [],
                "clash_reason": analysis.get("reason", "FreeCAD saved a change Napkin can't merge.")}

    @staticmethod
    def _drawing_line(ops):
        return next((op["snapshot"] for op in reversed(ops) if op.get("type") == "freecad_save"), "napkin")

    def _remember_drawings(self):
        line = self._drawing_line([e["op"] for e in self.applied])
        content = [[kind, name, base64.b64encode(data).decode()] for kind, name, data in drawing_content(self.doc)]
        self._saved_drawings[line] = json.dumps(content).encode()

    def _load_snapshot(self, data):
        with tempfile.NamedTemporaryFile(suffix=".FCStd") as tmp:
            tmp.write(data)
            tmp.flush()
            doc, model, _ = self._open_document(tmp.name)
        doc.Label = self._doc_label()
        meta = doc.Meta
        meta.update({key: value for key, value in self.doc.Meta.items() if key.startswith("Napkin")})
        doc.Meta = meta
        doc.clearUndos()
        App.closeDocument(self.doc.Name)
        self.doc, self.model = doc, model
        self.frame_cache = {}
        self._paths_memo = None
        self._names_cache = None
        self._unmodified_sha = self._last_export = None
        self.ids.seed_native(doc)

    def catch_up(self, oplog):
        """Take in the window's actions before FreeCAD's save is recorded beside them (H885): a sync that failed, or was
        held, left some out. If they can't be taken in now, the window sends them again once the save is settled."""
        ops = [untag(o) for o in oplog["ops"]]
        if [canon(o) for o in ops] == [e["key"] for e in self.applied]:
            return
        try:
            self.sync(ops, oplog.get("reserved_ids", []), removed=oplog.get("removed", []), groups=oplog.get("groups"))
        except Exception as e:
            print(f"WORKER couldn't take in the window's actions before the reload: {type(e).__name__}: {e}", flush=True)

    def reload_outside(self, outdir=None, *, previous_boards=None, write_boards=False, oplog=None):
        """FreeCAD saved the file (A36): it becomes the live document. Actions the file doesn't hold (made since
        the revision FreeCAD opened) leave the list and are kept in the journal as dropped (T65); undo stops at the
        FreeCAD change, in this session and the next (the journal's floor). Returns the diff and replacement boards.
        oplog: the window's actions, which this session may not have (a restarted worker, a failed sync; H885)."""
        need_marks = not (outdir and previous_boards is not None)
        before = self.board_marks() if need_marks else None
        sig = self.disk_sig()
        folder = os.path.dirname(self.path)
        # FreeCAD returns the live document for the same path; load a sibling snapshot instead.
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".napkin-reload-", suffix=".FCStd") as snapshot:
            shutil.copyfile(self.path, snapshot.name)
            validate_project(snapshot.name)
            digest = sha256(snapshot.name)
            frev = file_rev(snapshot.name)
            kept = self._file_ops(snapshot.name, frev)
            doc, model, _ = self._open_document(snapshot.name)
            back = self._read_back(kept, doc, model, snapshot.name, frev)
            if back is None:
                # trying to read it back may have settled its ties already (come_back), and then what moved would
                # look like nothing: start again from FreeCAD's own file (H837)
                App.closeDocument(doc.Name)
                doc, model, _ = self._open_document(snapshot.name)
        file_kept = list(kept)
        tie_notes, ties_moved = [], False
        if back is not None:
            tie_notes = back["tie_notes"]                # the save came back as Napkin's own actions (A70)
            App.closeDocument(doc.Name)
            doc, model = back["session"].doc, back["session"].model
            kept = back["session"].applied
        else:                               # FreeCAD's own save is kept: its ties are still brought up to date (I133)
            from plane_fit import settle_outside_ties
            overrides, ties_moved = settle_outside_ties(model)
            tie_notes = [o["note"] for o in overrides]
        try:
            staged = copy(self)
            staged._saved_drawings = dict(self._saved_drawings)
            staged.doc, staged.model = doc, model
            staged.frame_cache = {}
            staged._unmodified_sha = staged._last_export = staged._index_written = None
            doc.FileName = self.path
            doc.Label = os.path.splitext(os.path.basename(self.path))[0]
            staged.ids = deepcopy(self.ids)
            staged.ids.seed_native(doc)
            file_meta_rev = frev if back is not None else int(doc.Meta.get("NapkinRev", "0") or 0)
            kept_keys = {e["key"] for e in kept}
            prior_ops = self.applied
            if self.rev > int(self.doc.Meta.get("NapkinRev", "0") or 0) and self.rev in self.rev_ops:
                prior_ops = self.rev_ops[self.rev]
            window_groups = {}
            if oplog:
                prior_ops = [{"op": o, "key": canon(o), "status": "ok"} for o in map(untag, oplog["ops"])]
                staged.ids.reserved.update(oplog.get("reserved_ids", []))
                groups = oplog.get("groups") or {}
                window_groups = {e["key"]: groups.get(e["op"].get("id")) for e in prior_ops}
            when = time.strftime("%Y-%m-%dT%H:%M:%S")
            gone = [{"op": e["op"], "after_rev": frev, "at": when} for e in prior_ops
                    if e["status"] == "ok" and e["key"] not in kept_keys]
            staged.tree = archive_tree(self.tree, *self.tree_ops_ok(), frev, when)
            staged.applied = kept
            staged.undo_floor = staged.session_base = len(kept)
            staged.external = False
            staged.dirty = ties_moved or bool(oplog and gone)     # followed ties and the window's branch aren't in FreeCAD's file yet
            staged.in_freecad = set(self.in_freecad) if back is not None else set()
            if back is not None:
                staged.undo_floor = staged.session_base = 0
                staged.tree = back["session"].tree
                staged.in_freecad |= set(back["ids"])
                staged.dirty = True         # the file FreeCAD wrote is not yet Napkin's rebuild of it
            if gone:                        # Napkin's own unsaved actions: a branch off where FreeCAD's version began (A72)
                common = 0
                for mine, theirs in zip(prior_ops, file_kept):
                    if mine["key"] != theirs["key"]:
                        break
                    common += 1
                path = staged.tree["path"]
                at = path[common - 1] if back is not None and 0 < common <= len(path) else ""
                keys = add_branch(staged.tree, at, [d["op"] for d in gone])
                membership = self.tree.get("groups", {})
                by_op = {e["key"]: membership.get(key) for key, e in
                         zip(self.tree["path"], self.applied[self.undo_floor:])}
                by_op.update(window_groups)
                if prior_ops is not self.applied:
                    # Resuming a reload can start with the newer journal already archived.
                    for epoch in self.tree.get("archived", []):
                        if epoch["rev"] == self.rev:
                            groups_by_node = epoch.get("groups", {})
                            by_op.update((canon(n["op"]), groups_by_node.get(n["id"])) for n in epoch["nodes"])
                for key, dropped in zip(keys, gone):
                    group = by_op.get(canon(dropped["op"]))
                    if group:
                        staged.tree.setdefault("groups", {})[key] = group
            staged.rev = max(self.rev, file_meta_rev)
            staged.units = back["units"] if back is not None else parse_units(doc.Meta.get("NapkinUnits"))
            staged.hyphens = parse_hyphens(doc.Meta.get("NapkinHyphens"))
            staged.file_sha = digest
            staged.file_sig = sig
            staged.rev_ops = {file_meta_rev: list(kept)}
            staged.drop_session_restore_points()
            doc.clearUndos()
            staged.model.show_as_hidden()
            staged._live_ties = staged._collect_ties()
            staged._broken_ties = {}
            after = staged.board_marks() if need_marks else None
            if back is None:
                staged._capture_wall()
            else:
                staged._set_wall(None, None)
            boards = []
            if outdir:
                boards, _ = staged.export(outdir, write_boards=write_boards)
                if previous_boards is not None:
                    before = {b["id"]: b for b in previous_boards}
                    after = {b["id"]: b for b in boards}
        except Exception:
            App.closeDocument(doc.Name)
            if self.doc is not None:
                App.setActiveDocument(self.doc.Name)
            raise
        if self.doc is not None:
            App.closeDocument(self.doc.Name)
        self.__dict__.update(vars(staged))
        info = {"changed": sorted(b for b in after if before.get(b) != after[b]),
                "removed": sorted(b for b in before if b not in after),
                "dropped": [d["op"] for d in gone], "boards": boards}
        if back is not None:
            info["in_freecad"] = back["ids"]
        if tie_notes:
            info["tie_notes"] = list(dict.fromkeys(tie_notes))
        if ties_moved:
            info["ties_moved"] = True
        return info

    def _read_back(self, kept, doc, model, path, frev):
        """FreeCAD's save read as Napkin's actions (come_back.py): the scratch session holding the rebuilt model and
        the new actions' IDs, or None to keep the whole save as FreeCAD's (A71). Only a file whose journal is Napkin's
        own from the start (no FreeCAD change under it) is read."""
        j = read_journal(os.fspath(path)) if frev is not None else None
        if not j or int(j.get("rev", -1)) != frev or int(j.get("floor", 0) or 0) != 0 or not kept:
            return None
        from come_back import come_back
        back = come_back(self, kept, doc, model, j.get("tree"))
        if back is not None:
            back["units"] = parse_units(doc.Meta.get("NapkinUnits"))
            back["session"].units = back["units"]
            back["session"].hyphens = parse_hyphens(doc.Meta.get("NapkinHyphens"))
        if self.doc is not None:
            App.setActiveDocument(self.doc.Name)
        return back

    def _journal(self, rev, checkpoints=()):
        j = {"format": JOURNAL_FORMAT, "rev": rev,
             "ops": [e["op"] for e in self.applied],
             "status": [{k: e[k] for k in ("status", "changed", "message", "ms") if k in e} for e in self.applied],
             "floor": self.undo_floor, "in_freecad": sorted(self.in_freecad),
             "reserved_ids": sorted(self.ids.reserved), "id_owners": self.ids.owners}
        wall_record = self._wall_record()
        if wall_record is not None:
            j["floor_copy"] = wall_record
        if checkpoints:
            j["checkpoints"] = [{"ops": n, "manifest": manifest_sha256(manifest)} for n, _, manifest in checkpoints]
        j["tree"] = self.tree
        return j

    def _known_ops(self):
        """Ops from side branches, the tail taken back by this sync, then the current accepted path."""
        branches = [node["op"] for node in self.tree.get("branches", ())
                    if isinstance(node, dict) and isinstance(node.get("op"), dict)]
        current = [e["op"] for e in self.applied if e.get("status") == "ok" and isinstance(e.get("op"), dict)]
        return [*branches, *self._taken_back_ops, *current]

    def _lend_known_ops(self):
        """The model asks for the ops when it must name a deleted drawing. Weakly held: a closed session's model must go
        with it, and the two holding each other kept both, shapes and all (H896)."""
        session = weakref.ref(self)
        self.model.known_ops = lambda: session()._known_ops()

    # ----- applying ops -----
    def _apply(self, op):
        t0 = time.perf_counter()
        entry = {"op": op, "key": canon(op), "id": op.get("id"), "type": op.get("type")}
        if entry["type"] == "freecad_save":
            self._load_snapshot(self._freecad_save_bytes(op["snapshot"]))
            self.session_base = len(self.applied) + 1
            entry.update(status="ok", changed=list(self.model.bodies()), ms=round((time.perf_counter()-t0)*1000, 1))
            self.applied.append(entry)
            return
        native = entry["type"] not in JOURNAL_ONLY_OPS
        if native:
            entry["txn"] = str(op.get("id", "op"))
            self.doc.openTransaction(entry["txn"])
        self.model.status_notes = []
        self._lend_known_ops()
        if native:
            last_native = next((e["op"] for e in reversed(self.applied)
                                if e["status"] == "ok" and e["type"] not in JOURNAL_ONLY_OPS), None)
            pending_rid = divided_pull_rect(last_native)
            tgt = op.get("target") if isinstance(op.get("target"), dict) else {}
            face_cut = (op.get("type") == "push_pull" and float(op.get("distance", 0) or 0) < 0
                        and "face" in tgt and "region" in tgt)
            self.model._prior_ops = ([e["op"] for e in self.applied if e["status"] == "ok"]
                                     if (pending_rid and divided_pull_rect(op) != pending_rid) or face_cut else ())
        else:
            self.model._prior_ops = ()
        self.model._last_named = getattr(self, "_last_named", {})
        self.model.trim_met = None
        self.model._op_index = getattr(self, "_op_index", -1)
        try:
            changed = self.model.apply(op)
            if native:
                # FreeCAD records a step only once something changes: an op that changed nothing leaves none (H419).
                entry["undo_step"] = bool(self.doc.HasPendingTransaction)
                self._close_transaction(abort=False)
            entry.update(status="ok", changed=changed)
            if self.model.trim_met is not None:
                entry["trim"] = self.model.trim_met
            if getattr(self.model, "_retired_lines", False):
                entry["retired_lines"] = True
            if self.model.status_notes:
                entry["message"] = self._spoken(lengths_in(self.units, "; ".join(self.model.status_notes)))
        except Exception as e:
            if native:
                self._close_transaction(abort=True)
                self.doc.recompute()
            raw = str(e) if isinstance(e, (OpError, UnitMismatch)) or getattr(e, "plain", False) else f"{type(e).__name__}: {e}"
            if isinstance(e, OpError):
                shown = self._spoken(lengths_in(self.units, raw))
            elif isinstance(e, UnitMismatch) or getattr(e, "plain", False):
                shown = raw
            else:
                shown = "FreeCAD couldn't complete that action"
            entry.update(status="failed", message=shown)
            if isinstance(e, OpError) and e.about:
                entry["about"] = list(e.about)
            if isinstance(e, OpError) and e.blocked_targets:
                entry["blocked_targets"] = list(e.blocked_targets)
            print(f"WORKER op failed: {canon(op)} -> {raw}", flush=True)
        finally:
            self.model._prior_ops = ()
            self.model._last_named = {}
            self.model._op_index = -1
        entry["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        self.applied.append(entry)

    def _needs_line_lookahead(self, ops):
        """Whether any op in `ops` can flush a divided pull or retire a loose line."""
        if not ops:
            return False
        last_native = next((e["op"] for e in reversed(self.applied)
                            if e["status"] == "ok" and e["type"] not in JOURNAL_ONLY_OPS), None)
        if divided_pull_rect(last_native):
            return True
        can_pull = False
        for op in ops:
            t = op.get("type")
            if t in ("push_pull", "new_board"):
                can_pull = True
                tgt = op.get("target")
                if isinstance(tgt, dict) and "region" in tgt:
                    return True
            elif t == "revolve":
                can_pull = True
                prof = op.get("profile")
                if isinstance(prof, dict) and "region" in prof:
                    return True
            elif t in ("loft", "sweep"):
                can_pull = True
            elif t == "line" and op.get("outline"):
                return True
        return can_pull and any(
            e["status"] == "ok" and e["type"] == "line" and e["op"].get("outline") for e in self.applied
        )

    def _apply_all(self, ops, groups):
        """Apply `ops` in order. A Trim or Subtract by several pieces is one `solid` op per piece, in one undo group
        (`groups`, {op ID: group}): when FreeCAD refuses one of them the whole cut is refused, for that op's reason (G10)."""
        last_named = {}
        use_index = self._needs_line_lookahead(ops)
        if use_index:
            for i, op in enumerate(ops):
                for ref in op_refs(op):
                    last_named[ref] = i
        refused = {}
        try:
            for i, op in enumerate(ops):
                group = groups.get(op.get("id")) if op.get("type") == "solid" else None
                if group in refused:
                    self.applied.append({"op": op, "key": canon(op), "id": op.get("id"), "type": "solid", "ms": 0.0, **refused[group]})
                    continue
                self._last_named = last_named
                self._op_index = i if use_index else -1
                self.model.trim_may_miss = group is not None
                self._apply(op)
                if group is not None and self.applied[-1]["status"] != "ok":
                    refused[group] = {k: self.applied[-1][k] for k in ("status", "message", "about") if k in self.applied[-1]}
                    self._refuse_cuts_before(group, groups, refused[group])
            self._say_skipped(groups)
        finally:
            self._last_named = {}
            self._op_index = -1
            self.model.trim_may_miss = False

    def _say_skipped(self, groups):
        """A board a Trim's click picked that met nothing to cut, and nothing to be cut by, is left out of it, and the
        answer says so (H905, William 2026-12-27). Refused only when nothing at all was cut."""
        cuts = {}
        for entry in self.applied:
            if "trim" in entry:
                cuts.setdefault(groups.get(entry["id"]) or entry["id"], []).append(entry)
        for entries in cuts.values():
            if all(entry.get("said") for entry in entries):
                continue
            picked = list(dict.fromkeys(bid for e in entries for bid in e["trim"][0]))
            met = set().union(*(e["trim"][1] for e in entries))
            for entry in entries:
                entry["said"] = True
            if not met:
                for entry in entries:
                    entry.update(status="failed", message=self._spoken(entry["trim"][2]), about=list(entry["trim"][0]))
                continue
            if skipped := [self.model.body(bid).Label for bid in picked if bid not in met and bid in self.model.bodies()]:
                note = f"{_and(skipped)} {'is' if len(skipped) == 1 else 'are'} not included in the boolean"
                last = entries[-1]
                last["message"] = "; ".join(filter(None, (last.get("message"), self._spoken(note))))

    def _spoken(self, text):
        """A message with each board called by its name (naming.ModelNames.spoken)."""
        return ModelNames(self.model, self.applied).spoken(text) if "Board " in text else text

    def _refuse_cuts_before(self, group, groups, why):
        """Take back the cuts of `group` made just before the last op, which was refused, and mark them refused too."""
        last, first = self.applied[-1], len(self.applied) - 1
        while first and self.applied[first - 1]["type"] == "solid" and groups.get(self.applied[first - 1]["id"]) == group:
            first -= 1
        cuts = self.applied[first:-1]
        if not cuts:
            return
        if self._take_back([e for e in reversed(cuts) if e.get("undo_step", True)]):
            self._recompute_taken_back()
            del self.applied[first:]
        else:                                   # more cuts than FreeCAD keeps undo steps for
            kept = [e["op"] for e in self.applied[:first]]
            self._rebuild(kept, [canon(o) for o in kept], groups)
        for e in cuts:
            self.applied.append({**{k: e[k] for k in ("op", "key", "id", "type", "ms")}, **why})
        self.applied.append(last)

    def preview(self, op, outdir):
        """What an action would leave, for the window's draft of it (H867): done, read and taken back whole, as a refused one
        is, so the model, its journal and its undo steps are as they were. {refused, boards: [{id, mesh, volume_mm3}] for the
        ones whose shape would change or that would come back, gone: [ids]}."""
        folder = os.path.join(outdir, "meshes")
        for name in self._previewed:
            _remove(folder, name)
        self._previewed, notes = [], self.model.status_notes
        self._lend_known_ops()
        before = self.model._shown_shapes()
        self.doc.openTransaction("preview")
        try:
            self.model.apply(dict(op, id="preview"))
            now, boards = self.model._shown_shapes(), []
            for bid, shape in now.items():
                if bid not in before or not self.model._same_shape(before[bid], shape):
                    self._previewed.append(_write_mesh(folder, f"{bid}-preview", _mesh_bytes(shape)))
                    boards.append(dict(id=bid, mesh=self._previewed[-1], volume_mm3=round(shape.Volume, 1)))
            return dict(refused="", boards=boards, gone=[b for b in before if b not in now])
        except (OpError, UnitMismatch) as e:
            return dict(refused=self._spoken(lengths_in(self.units, str(e))), boards=[], gone=[])
        finally:
            self._close_transaction(abort=True)
            self.doc.recompute()
            self.model.status_notes = notes
            self.model.show_as_hidden()

    def _close_transaction(self, abort):
        """Commit or abort this op's transaction, and close FreeCAD's application-wide one with it. The document's
        commit and abort close the application's transaction only when the document recorded a change; an op that
        failed (or finished) before changing anything left it open, and the next undo's changes were recorded in it
        as a new step, so the next take-back undid one real step too few (H419)."""
        if abort:
            self.doc.abortTransaction()
        else:
            self.doc.commitTransaction()
        if App.getActiveTransaction() is not None:
            App.closeActiveTransaction(abort)

    def _best_restore_point(self, keys):
        """Newest restore point on `keys`'s path at or above the wall; prefers a session copy over the wall at equal ops."""
        candidates = [
            rp for rp in self.restore_points
            if rp.reason != "freecad_save" and self.undo_floor <= rp.ops <= len(keys)
        ]
        candidates.sort(key=lambda rp: (rp.ops, rp.reason != "wall"), reverse=True)
        for rp in candidates:
            if rp.reason == "wall":
                if rp.ops == self.undo_floor and rp.key == self._wall_sha and sha256_bytes(rp.data) == self._wall_sha:
                    return rp
            elif [e["key"] for e in rp.entries] == keys[:rp.ops]:
                return rp
        return None

    def _rebuild(self, ops, keys, groups):
        point = self._best_restore_point(keys)
        if point is not None:
            entries, data = point.entries, point.data
        elif self.undo_floor or self._wall_sha is not None:
            raise OpError("can't undo past the FreeCAD edit: its copy is missing")
        else:
            entries, data = (), None
        leaving = self._drawing_line([e["op"] for e in self.applied])
        entering = self._drawing_line(ops)
        drawings = drawing_content(self.doc) if leaving == entering else None
        if data is None:
            self._new_doc()
        else:
            self._load_snapshot(data)
        self.applied = list(entries)
        self.session_base = len(entries)
        self._apply_all(ops[self.session_base:], groups)
        if drawings is not None and (drawings or drawing_pages(self.doc)):
            restore_drawings(self.doc, drawings)

    def _take_back(self, entries):
        """Undo one FreeCAD step per entry, newest first, each checked against the entry's transaction name before
        it is undone. False (the caller rebuilds) when FreeCAD's list doesn't match the journal: undo must never be
        off by one (H419, G09)."""
        if self.doc.HasPendingTransaction or App.getActiveTransaction() is not None:
            print("WORKER take-back: closing a transaction left open", flush=True)
            self._close_transaction(abort=False)
        for e in entries:
            names = list(self.doc.UndoNames)
            if not names or names[0] != e.get("txn", str(e["op"].get("id", "op"))):
                print(f"WORKER take-back: FreeCAD's undo list {names[:3]} doesn't match op {e['id']}; rebuilding",
                      flush=True)
                return False
            self.doc.undo()
        return True

    def _recompute_taken_back(self):
        """Recompute after FreeCAD's undo, but not the sketches and PartDesign features: the undo has put their shapes
        back, and building a board's chain again took up to a second (H828). Everything else is recomputed, because the
        undo alone left a mirrored board where the undone Move had it, and a row with its Body's later shape. So is a
        step with an error: undo and abort put its shape back but not the error (why a refused op recomputes it all)."""
        for o in self.doc.Objects:
            if o.isValid() and (o.isDerivedFrom("PartDesign::Feature") or o.TypeId == "Sketcher::SketchObject"):
                o.purgeTouched()
        self.doc.recompute()

    def _collect_ties(self):
        """All live ties keyed by tied board BodyId (H343, T63, H827)."""
        by_board = {}
        for tie in self.model.wire_ties():
            by_board.setdefault(tie["board"], []).append(tie)
        return by_board

    def sync(self, ops, reserved_ids=(), removed=(), groups=None):
        """Make the document match `ops`: keep the common prefix, take back the rest with FreeCAD's
        undo, apply the new ops as transactions. Returns how it got there.
        The history tree (H431) is recorded here, its only writer (journal_file.record_sync): what the sync takes back
        stays as a branch, except the node IDs in `removed` (the window took them out for another reason: a
        rejection, merged History clicks, a tidy-up), which go."""
        t0 = time.perf_counter()
        # Units probe: a value the window tagged with its kind ({"q": 150, "unit": "length"}) is checked against its
        # field and kept as the bare number, so the journal and the common prefix never see a tag (old files unchanged).
        ops = [untag(o) for o in ops]
        old_reserved = len(self.ids.reserved)
        self.ids.accept(ops, reserved_ids)
        if len(self.ids.reserved) != old_reserved:
            self.dirty = True
        keys = [canon(o) for o in ops]
        k = 0
        while k < len(self.applied) and k < len(keys) and self.applied[k]["key"] == keys[k]:
            k += 1
        if k < self.undo_floor:
            raise OpError(f"can't take back ops before {self.undo_floor}: the file was changed in FreeCAD "
                          f"after they were made (watch & merge is stage 2)")
        for op in ops[k:]:
            if op.get("type") == "freecad_save":
                self._freecad_save_bytes(op.get("snapshot"))
        leaving = self._drawing_line([e["op"] for e in self.applied])
        entering = self._drawing_line(ops)
        if leaving != entering:
            self._remember_drawings()
        old_tail = self.tree_ops_ok()
        tail = self.applied[k:]
        # Count the steps to take back by the journal's entries: an ok native op made one undo step unless it
        # changed nothing (H419).
        native_tail = [i for i, e in enumerate(tail, k)
                       if e["status"] == "ok" and e["type"] not in JOURNAL_ONLY_OPS and e.get("undo_step", True)]
        n_undo = len(native_tail)
        added = ops[k:]
        cut_groups = {**self.tree.get("groups", {}), **(groups if isinstance(groups, dict) else {})}
        need_before = bool(added and not n_undo)
        before_ties = (self._collect_ties() if self._live_ties is None else self._live_ties) if need_before else {}
        how = "nothing"
        self._taken_back_ops = tuple(e["op"] for e in tail if e.get("status") == "ok" and isinstance(e.get("op"), dict))
        try:
            if n_undo and (native_tail[0] < self.session_base or n_undo > self.doc.UndoCount
                           or not self._take_back([self.applied[i] for i in reversed(native_tail)])):
                self._rebuild(ops, keys, cut_groups)
                how = "rebuilt"
            else:
                if n_undo:
                    self._recompute_taken_back()
                del self.applied[k:]
                # A journal-only suffix can be removed even if it is already in the saved file.
                self.session_base = min(k, self.session_base)
                self._apply_all(added, cut_groups)
                if tail or len(ops) > k:
                    how = f"undid {n_undo}, applied {len(ops) - k}"
        finally:
            self._taken_back_ops = ()
        if leaving != entering:
            saved = self._saved_drawings.get(entering)
            if saved is not None:
                restore_drawings(self.doc, [(kind, name, base64.b64decode(raw)) for kind, name, raw in json.loads(saved)])
        if how == "nothing" and len(self.ids.reserved) != old_reserved:
            how = "reserved IDs"
        new_ops = [e["op"] for e in self.applied[self.undo_floor:]]
        new_tree = self.tree
        if how != "nothing" or removed or (isinstance(groups, dict) and any(self.tree.get("groups", {}).get(k) != v for k, v in groups.items())):
            new_tree, made = record_sync(self.tree, *old_tail, k - self.undo_floor, new_ops, removed, groups=groups)
            self._label_nodes(new_tree, made)
        if new_tree != self.tree:
            self.tree = new_tree
            self.dirty = True
            if how == "nothing":
                how = "history"
        if how != "nothing":
            self.dirty = True
            if how not in ("history", "reserved IDs"):
                self._unmodified_sha = self._last_export = None
            if n_undo or any(op["type"] not in JOURNAL_ONLY_OPS for op in added):
                self.model.show_as_hidden()     # FreeCAD's undo doesn't take Visibility back (T28)
        # Ties are read from the document, so they can only change when it does: a sync that took nothing back and
        # applied nothing (journal-only ops, reserved IDs and history moves included) keeps the ties it had (H464).
        # H478: and only by an op that can move geometry: paint, grain, hide and rename (taken back or applied) leave
        # every tie where it was, so the ties it had stand.
        doc_changed = how == "rebuilt" or any(
            tail[i - k]["type"] not in TIE_NEUTRAL_OPS for i in native_tail) or any(
            op["type"] not in JOURNAL_ONLY_OPS and op["type"] not in TIE_NEUTRAL_OPS for op in added)
        if doc_changed or (self._live_ties is None and not need_before and self._unmodified_sha is None):
            after_ties = self._collect_ties()
        else:
            after_ties = self._live_ties if self._live_ties is not None else (before_ties if need_before else None)
        broken = {}
        if how != "nothing" and not n_undo and added:
            live_bodies = self.model.bodies()
            for bid, prev_list in before_ties.items():
                if bid not in live_bodies:
                    continue
                after_ids = {t["id"] for t in after_ties.get(bid, [])}
                gone = [t for t in prev_list if t["id"] not in after_ids]
                if gone:
                    broken[bid] = gone
        if doc_changed:
            refresh_plan_sources(self.doc)
        self._live_ties = after_ties
        self._broken_ties = broken
        return how, round((time.perf_counter() - t0) * 1000, 1)

    # ----- outputs -----
    def status(self):
        out = []
        for e in self.applied:
            s = {k: e[k] for k in ("id", "type", "status", "changed", "message", "about", "blocked_targets", "ms") if k in e}
            s.setdefault("id", e["op"].get("id"))
            s.setdefault("type", e["op"].get("type"))
            out.append(s)
        return out

    def frames_and_rows(self, bodies=None, refs=None, keys=None):
        """{BodyId: (stock_frame, row)} for every board: the frame from `frame_cache` unless something
        `plane_fit.snapshot` reads changed, the row from one pass over the document (H262: on 200 boards these
        were 246 and 184 ms of a 486 ms sync that changed nothing)."""
        m = self.model
        if bodies is None:
            bodies = m.bodies()
        sources = m.row_sources()
        if refs is not None and keys is not None:
            return {bid: (cached_snapshot(obj, self.frame_cache, ref=refs[bid], sk=keys[bid]), m.row_of(obj, sources))
                    for bid, obj in bodies.items()}
        return {bid: (cached_snapshot(obj, self.frame_cache), m.row_of(obj, sources))
                for bid, obj in bodies.items()}

    def _can_increment_paths(self, names, entries):
        """Whether `entries` (removed tail + added suffix) can update `names` incrementally without a full rebuild."""
        for e in entries:
            if e["status"] != "ok" or e.get("retired_lines"):
                return False
            t = e["op"]["type"]
            if t in PATH_NEUTRAL or t in PATH_LOCAL:
                continue
            if t == "move":
                op = e["op"]
                if op.get("copy") or op.get("detach") or op.get("groups") or op.get("cut"):
                    return False
                targets = op.get("targets") or ()
                for tid in targets:
                    if tid in names.rows:
                        return False
                    obj = names.bodies.get(tid)
                    if obj is not None and getattr(obj, "SSArray", ""):
                        return False
                continue
            return False
        return True

    def level_paths(self):
        """{identity: [level, ...]} for every board and drawing (U07), as the window's breadcrumbs show them.
        Memo (H464, H478, H738): keeps the live ModelNames index for the current document object and updates only
        the boards/drawings/parents touched by ops after the common prefix. An unchanged op list returns the exact
        cached dict; anything that may reshape the tree (copies, mirrors, deletes, row conversions, assemblies)
        rebuilds ModelNames in full."""
        facts = tuple((e["key"], e["status"], e["type"], tuple(e.get("changed") or ())) for e in self.applied)
        memo = self._paths_memo
        if memo is not None and memo[0] is self.doc:
            if memo[1] == facts:
                return memo[2]
            names = self._names_cache
            if names is not None and names.model is self.model:
                try:
                    reused = self._reuse_paths(memo, facts, names)
                except ReferenceError:
                    reused = None
                if reused is not None:
                    self._paths_memo = (self.doc, facts, reused, list(self.applied))
                    return reused
        names = ModelNames(self.model, self.applied)
        paths = names.paths()
        self._names_cache = names
        self._paths_memo = (self.doc, facts, paths, list(self.applied))
        return paths

    def names_now(self):
        """What everything is called now: the index the breadcrumbs keep up to date, so no reply builds a second one."""
        self.level_paths()
        return self._names_cache

    def _reuse_paths(self, memo, facts, names):
        """level_paths' incremental update (H478, H738): update only the touched boards, drawings, and their
        dependent rows/mirror groups/children in the live ModelNames index, or return None for a full rebuild."""
        old = memo[1]
        k = 0
        while k < len(old) and k < len(facts) and old[k][:2] == facts[k][:2]:
            k += 1
        diff_facts = old[k:] + facts[k:]
        if any(f[2] not in PATH_NEUTRAL and f[2] not in PATH_LOCAL and f[2] != "move" for f in diff_facts):
            return None
        old_tail_entries = memo[3][k:]
        new_tail_entries = self.applied[k:]
        if not self._can_increment_paths(names, [*old_tail_entries, *new_tail_entries]):
            return None
        if not any(f[2] not in PATH_NEUTRAL for f in diff_facts):
            names._sync_entries(self.applied, k)
            return memo[2]
        touched = set()
        for f in diff_facts:
            if f[2] not in PATH_NEUTRAL:
                touched.update(f[3])
        for e in old_tail_entries:
            if e["type"] not in PATH_NEUTRAL:
                touched.update(id_strings(e["op"]))
        for e in new_tail_entries:
            if e["type"] not in PATH_NEUTRAL:
                touched.update(id_strings(e["op"]))
        return names.update_paths(self.applied, k, old_tail_entries, new_tail_entries, touched)

    def _write_open_index(self, outdir, boards):
        """Record this saved file's board list in `outdir/open_index.json`, never beside the model (A44, H831)."""
        if not outdir or not self.file_sha or self.external:
            return
        target = os.path.abspath(outdir)
        if self.path and target == os.path.dirname(os.path.abspath(self.path)):
            return
        if self._index_written == (target, self.file_sha):
            return
        if write_open_index(target, self.file_sha, boards):
            self._index_written = (target, self.file_sha)

    def export(self, outdir, *, write_boards=True, ties=None):
        """Return the board list and export time; publish changed meshes and an optional tool/test board file.
        `ties`: the ties sync just collected (serve.run_sync hands them over, H464), else they are read here."""
        os.makedirs(outdir, exist_ok=True)
        t0 = time.perf_counter()
        m = self.model
        doc_bodies = m.bodies()
        bodies = None
        if self._unmodified_sha and self._unmodified_sha == self.file_sha and not self.dirty and not self.external:
            self._unmodified_sha = None
            bodies = load_open_index(m, outdir, self.file_sha, doc_bodies, self.frame_cache)
            if bodies is not None:
                self._live_ties = {b["id"]: b["ties"] for b in bodies if b.get("ties")}
                self._index_written = (os.path.abspath(outdir), self.file_sha)
        if bodies is None:
            bodies = []
            refs = {bid: m.board(obj) for bid, obj in doc_bodies.items()}
            keys = {bid: refs[bid].shape_key() for bid in doc_bodies}
            frames_rows = self.frames_and_rows(bodies=doc_bodies, refs=refs, keys=keys)
            empty_slots = m.empty_row_slots(bodies=doc_bodies)
            live_ties = self._collect_ties() if ties is None else ties
            self._live_ties = live_ties
            assembly_kinds = {}
            for bid, obj in doc_bodies.items():
                ref = refs[bid]
                sk = keys[bid]
                assembly = m.assembly_of(obj)
                aid = assembly.AssemblyId if assembly is not None else ""
                if aid and aid not in assembly_kinds:
                    assembly_kinds[aid] = getattr(assembly, "SSKind", "") or (
                        "component" if m.is_pulled_component(assembly) else "assembly")
                mirror_ref = ref
                if assembly is not None and getattr(m.assembly_of(assembly), "SSKind", "") == "mirror":
                    while mirror_ref.is_mirror and getattr(mirror_ref.obj, "Replaced", False):
                        mirror_ref = m.board(mirror_ref.mirror_source)
                # The entry's key: its world shape and placement (shape_key), paint, component name, and what the grain
                # reads besides those (m.grain_key: the SSGrain a Turn Grain sets, through mirrors). grain_world itself
                # (a tip bound box per board, 15 ms on 200 boards) runs only on a miss (H464, H262 section 5).
                key = (export_key(m, sk), material_of(m, obj), component_of(m, obj), m.grain_key(obj))
                hit = _ENTRY_CACHE.get(bid)
                ws = fp = None
                if not hit or hit[0] != key:
                    grain = tuple(round(c, 6) for c in m.grain_world(obj))
                    ws = ref.world_shape()
                    fp = shape_fingerprint(ws)
                    dfn = ref.definition
                    pl = getattr(obj, "Placement", None)
                    pl_key = tuple(round(v, 4) for v in (*pl.Base, *pl.Rotation.Q)) if pl is not None else ()
                    cuts_sig = tuple(
                        (f.Name, getattr(f, "SSOp", ""), getattr(f, "SSOutsideTarget", ""))
                        for f in getattr(dfn, "Group", [])
                        if f.TypeId == "PartDesign::Pocket"
                    ) + (getattr(getattr(dfn, "BaseFeature", None), "TypeId", ""),)
                    sec_key = (fp, key[1], key[2], grain,
                               tuple(round(c, 6) for c in m.grain_world(obj, "across")),
                               pl_key, cuts_sig)
                    if hit and len(hit) == 3 and fp is not None and hit[2] == sec_key:
                        hit = (key, hit[1], sec_key)
                        _ENTRY_CACHE[bid] = hit
                    else:
                        bb = exact_box(ws)
                        tip = single_board_tip(dfn)
                        lb = exact_box(tip.Shape) if tip is not None else bb
                        hit = (key, {"id": bid, "material": key[1], "component": key[2], "grain": list(grain),
                                     "across": [round(c, 6) for c in m.grain_world(obj, "across")],
                                     "world_bbox": [round(v, 6) + 0.0 for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
                                     "size": sorted([round(lb.XLength, 2), round(lb.YLength, 2), round(lb.ZLength, 2)]),
                                     "volume_mm3": round(ws.Volume, 1), "cuts": cuts_of(m, obj),
                                     "fillets": fillets_of(m, obj), "scale": scale_facts(m, obj), "centre_line": centre_line_of(m, obj)},
                               sec_key)
                        _ENTRY_CACHE[bid] = hit
                mat = hit[1]["material"]
                bodies.append(dict(hit[1], stock_frame=frames_rows[bid][0],
                                   mesh=board_mesh_file(bid, obj, m, outdir, ws=ws, fp=fp, sk=sk, ref=ref),
                                   ghost=ghost_mesh_file(bid, obj, m, outdir, ref=ref),
                                   color=list(material_color(mat)), family=ref.definition.Name,
                                   array=getattr(obj, "SSArray", "") or "",
                                   assembly=aid, assembly_kind=assembly_kinds.get(aid, ""),
                                   row=frames_rows[bid][1],
                                   station=m.copy_station(obj),
                                   empty_slots=empty_slots.get(bid, []),
                                   hidden=bool(getattr(obj, "SSHidden", False)),
                                   mirror_plane=([list(v) for v in mirror_ref.mirror_plane] if mirror_ref.is_mirror else []),
                                   ties=live_ties.get(bid, []),
                                   broken_ties=self._broken_ties.get(bid, [])))
                support = m.face_support(obj)
                if support is not None:
                    bodies[-1]["support"] = support.BodyId
            shared = {}
            for e in bodies:
                shared[e["family"]] = shared.get(e["family"], 0) + 1
            for e in bodies:                         # boards that share a definition: the viewport tints them while editing
                if shared[e["family"]] < 2:
                    e["family"] = ""
        names = self.names_now()
        for entry in bodies:                        # what each part is called, everywhere (H905)
            entry["name"] = names.board_name(doc_bodies[entry["id"]])
            entry["ties"], entry["broken_ties"] = names.spoken_in(entry["ties"]), names.spoken_in(entry["broken_ties"])
        if write_boards:
            atomic_json(os.path.join(outdir, "bodies.json"), bodies)
        if outdir not in _MATERIALS["outdirs"]:             # the paint list, once per output folder
            _MATERIALS["outdirs"].add(outdir)
            wood.write_library(os.path.join(outdir, "materials.json"))
        self._last_export = (os.path.abspath(outdir), bodies)
        if not self.dirty:
            self._write_open_index(outdir, bodies)
        return bodies, round((time.perf_counter() - t0) * 1000, 1)

    def set_units(self, units, hyphens=None):
        """Set the model's display units (I57) and, when given, its hyphen style (I143): not ops (undo leaves them),
        saved in Meta on the next save."""
        parsed = parse_units(units)
        if parsed is None:
            raise OpError(f"unknown units '{units}'")
        style = self.hyphens if hyphens is None else parse_hyphens(hyphens)
        if hyphens is not None and style is None:
            raise OpError(f"unknown hyphen style '{hyphens}'")
        missing_on_disk = bool(self.path) and not os.path.exists(self.path)
        meta = self.doc.Meta if self.doc is not None else {}
        meta_matches = self.doc is not None and meta.get("NapkinUnits") == parsed and meta.get("NapkinHyphens") == style
        changed = parsed != self.units or style != self.hyphens or not meta_matches or missing_on_disk
        self.units = parsed
        self.hyphens = style
        if changed:
            self.dirty = True
        return changed

    def save(self, outdir=None, *, expected_sig=None, keep_token=None):
        """Atomic autosave: write a copy beside the file, then swap it in (A42). The drawing's views are not
        part of saving: write_views makes them when a sync asks for a drawing (H249)."""
        if not self.path:
            return None
        t0 = time.perf_counter()
        saved_ops = [e for e in self.applied if e["status"] == "ok"]
        meta = self.doc.Meta
        prev_meta = dict(meta)
        meta[FORMAT_KEY] = str(FILE_FORMAT)
        self.rev += 1
        meta["NapkinRev"] = str(self.rev)
        if self.units is not None:
            meta["NapkinUnits"] = self.units
        if self.hyphens is not None:
            meta["NapkinHyphens"] = self.hyphens
        if keep_token:
            meta["NapkinKeepToken"] = str(keep_token)
        else:
            meta.pop("NapkinKeepToken", None)
        checkpoints, next_points = self._pick_checkpoints()
        meta["NapkinJournal"] = json.dumps(self._journal(self.rev, checkpoints), separators=(",", ":"))
        for key in ("NapkinContentSha256", "NapkinModelSha256", SAVE_SHA_KEY):
            meta.pop(key, None)
        self.doc.Meta = meta
        tmp = saving_path(self.path)
        try:
            guard = {"expected_sig": expected_sig} if expected_sig is not None else {}
            data = self._write(tmp, outdir, checkpoints, **guard)
        except Exception:
            self.rev -= 1           # a failed save leaves the revision where it was: the retry saves this one (T79)
            self.doc.Meta = prev_meta
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        self.restore_points = self._record_autosave(next_points, self.applied, data)
        self.dirty = False
        self.rev_ops[self.rev] = saved_ops
        for old in sorted(self.rev_ops)[:-50]:        # the last 50 revisions are plenty for FreeCAD's open copy
            del self.rev_ops[old]
        self.external = False   # the file is exactly our journal again; the wall stays (the journal keeps it)
        target_out = os.path.abspath(outdir) if outdir else (self._last_export[0] if self._last_export else None)
        if target_out and self._last_export and self._last_export[0] == target_out:
            self._write_open_index(target_out, self._last_export[1])
        return round((time.perf_counter() - t0) * 1000, 1)

    def save_to(self, path, outdir=None):
        """Save a copy of the session's document to a new path without mutating this session or tripping the
        FreeCAD-save guard on the old path's file_sig / file_sha."""
        saving = copy(self)
        saving.path = path
        saving.file_sig = None
        saving.file_sha = None
        saving.rev_ops = {}
        saving._saved_drawings = dict(self._saved_drawings)
        saving._unmodified_sha = saving._last_export = saving._index_written = None
        meta, label = self.doc.Meta, self.doc.Label
        try:
            saving.save(outdir)
        finally:
            self.doc.Meta, self.doc.Label = meta, label
        return saving

    def session_restore_points(self):
        """Session-scoped restore points (recent, anchor, next_anchor), oldest first."""
        return sorted((rp for rp in self.restore_points if rp.until in ("evicted", "passed")), key=lambda rp: rp.ops)

    def _relabel_anchors(self, anchor, later):
        """Return a new restore_points list with `anchor` / `later` promoted and passed anchors demoted to recent."""
        def role(rp):
            if rp is anchor:
                return replace(rp, reason="anchor") if rp.reason != "anchor" else rp
            if rp is later:
                return replace(rp, reason="next_anchor") if rp.reason != "next_anchor" else rp
            return replace(rp, reason="recent") if rp.until == "passed" else rp
        return [role(rp) for rp in self.restore_points]

    @staticmethod
    def _record_autosave(points, applied, data):
        """Append a recent restore point (when `data` fits) and enforce the count and byte caps on recent points."""
        kept = [rp for rp in points if rp.reason != "recent"]
        recent = [rp for rp in points if rp.reason == "recent"]
        if data is not None:
            recent.append(RestorePoint(data=data, reason="recent", entries=tuple(applied)))
        recent = recent[-AUTOSAVE_COPIES:]
        while sum(len(rp.data) for rp in recent) > AUTOSAVE_BYTES:
            recent.pop(0)
        return kept + recent

    def _pick_checkpoints(self):
        """[(ops, bytes, manifest)] to store as delta checkpoints inside the file (H468), oldest first: the newest
        earlier restore point on this path at or above the wall, and an anchor kept at most ANCHOR_GAP actions behind
        it (advancing through a halfway next_anchor so a large redo jump never collapses the anchor onto the newest).
        Statuses must match too: a copy where an action failed isn't one where it worked.
        Returns (checkpoints, updated restore_points)."""
        here = [(e["key"], e["status"]) for e in self.applied]

        def fits(rp):
            return (self.undo_floor <= rp.ops < len(here)
                    and [(e["key"], e["status"]) for e in rp.entries] == here[:rp.ops])

        valid = [rp for rp in self.session_restore_points() if fits(rp)]
        if not valid:
            return [], self._relabel_anchors(None, None)
        newest = valid[-1]
        anchor = next((rp for rp in valid if rp.reason == "anchor"), valid[0])
        later = next((rp for rp in valid if rp.reason == "next_anchor"), None)
        if later is None and newest.ops - anchor.ops >= ANCHOR_GAP // 2:
            later = newest
        # The anchor moves up only to a stepping stone kept earlier, never onto newest itself.
        if newest.ops - anchor.ops > ANCHOR_GAP and later is not None and anchor.ops < later.ops < newest.ops:
            anchor, later = later, None
        updated = self._relabel_anchors(anchor, later)
        kept = [newest] if anchor.ops >= newest.ops else [anchor, newest]     # one copy per point
        return [(rp.ops, rp.data, m) for rp in kept if (m := rp.manifest()) is not None], updated

    def _write(self, tmp, outdir, checkpoints=(), expected_sig=None):
        """Write atomically, then return the bytes FreeCAD saved, before Napkin's additions, if they fit in the
        recent restore-point cap: a rebuild opens them, and one kept as a checkpoint holds no checkpoint itself."""
        folder = os.path.dirname(self.path)
        os.makedirs(folder, exist_ok=True)
        if not os.access(folder, os.W_OK):          # FreeCAD would only say "Failed to open file" (T79)
            raise PermissionError(f"the folder {os.path.basename(folder) or folder} is read-only")
        if expected_sig is None:
            expected_sig = self.file_sig if self.file_sig is not None else self.disk_sig()
        box = visible_box(self.model)
        self.doc.Label = self._doc_label()
        with no_backups():
            self.doc.saveCopy(tmp)
        with open(tmp, "rb") as raw:
            data = raw.read() if os.fstat(raw.fileno()).st_size <= AUTOSAVE_BYTES else None
        wall = self.restore_point("wall")
        floor_bytes = wall.data if wall is not None else None
        branch_files = {rp.key: rp.data for rp in self.restore_points if rp.reason == "freecad_save"}
        branch_files.update({f"drawings-{line}": raw for line, raw in self._saved_drawings.items()})
        finalize_fcstd(tmp, previous=self.path, floor_bytes=floor_bytes, box=box, checkpoints=checkpoints,
                       branch_files=branch_files,
                       pages_on=[page.Name for page in drawing_pages(self.doc)])
        # Read after the rename, through the descriptor for the exact file we wrote. FreeCAD can also save here.
        with open(tmp, "rb") as saved:
            if self.disk_sig() != expected_sig:
                raise OpError("FreeCAD saved the model again while Napkin was saving")
            os.replace(tmp, self.path)
            stat = os.fstat(saved.fileno())
            self.file_sha = sha256_stream(saved)
            self.file_sig = (stat.st_mtime_ns, stat.st_size)
        return data

    def plans_page(self):
        return next((page for page in drawing_pages(self.doc)
                     if "NapkinViews" in page.PropertiesList), None)

    def prepare_plans(self):
        page = self.plans_page()
        if page is not None:
            refresh_plan_sources(self.doc)
            return page
        box = visible_box(self.model)
        if not box:
            raise OpError("no visible boards to draw")
        self.doc.openTransaction("Create Plans page")
        try:
            page, _ = add_drawing_page(self.doc, drawing_sources(self.doc), plans_box=box)
            page.KeepUpdated = False
            self._close_transaction(abort=False)
        except Exception:
            self._close_transaction(abort=True)
            raise
        self.dirty = True
        return page

    def write_views(self, outdir, progress=None):
        """The drawing's views.json (H249): TechDraw on a throwaway copy of the live document, so no TechDraw
        temporary page reaches model.FCStd and the model's file, revision and dirty state are left alone.
        `progress(done, total)` counts the parts drawn (H793)."""
        import TechDraw
        folder = tempfile.mkdtemp(prefix="napkin-views-")
        tmp = os.path.join(folder, "views.FCStd")
        d2 = None
        try:
            with no_backups():
                self.doc.saveCopy(tmp)
            d2 = App.openDocument(tmp)
            objs = drawing_sources(d2)
            page, views = add_drawing_page(d2, objs)
            part_views = add_part_views(d2, page, progress)
            atomic_json(os.path.join(outdir, "views.json"),
                        {name: TechDraw.viewPartAsSvg(v) for name, v in views.items()})
            atomic_json(os.path.join(outdir, "part_views.json"), part_views)
        finally:
            if d2 is not None:
                App.closeDocument(d2.Name)
            if self.doc is not None:
                App.setActiveDocument(self.doc.Name)
            shutil.rmtree(folder, ignore_errors=True)

    def drop_session_restore_points(self):
        """Discard session-scoped restore points (recent, anchor, next_anchor) when a model is replaced or released."""
        self.restore_points = [rp for rp in self.restore_points if rp.until not in ("evicted", "passed")]

    def close(self):
        self.restore_points = []
        self._saved_drawings = {}
        if self.doc is not None:
            App.closeDocument(self.doc.Name)
            self.doc = None
        self.frame_cache = {}
        self._paths_memo = None
        self._names_cache = None
        self._unmodified_sha = self._last_export = None
