"""Reading a model's journal and file format without FreeCAD (A44, A77): plain python3 can import this (drawing.py does).

The journal lives in the .FCStd's Document.xml Meta as `NapkinJournal`, and the file's format version in Meta as
`NapkinFormat` (`FILE_FORMAT`). `file_format_problem` is the one place that checks whether this version's format
wrote a file; anything saved by another Napkin format is refused in one sentence without touching disk. Entry points:
read_journal, validate_journal, file_format_problem, FILE_FORMAT, FORMAT_KEY, OLD_FILE_MSG, NEW_FILE_MSG,
JOURNAL_FORMAT, and the history tree (H431, U01): record_sync, clean_tree, opened_tree, archive_tree, tree_ops,
normalized, replay.

Format 0.2 adds `tree` beside the op list, which stays the current path (A45), so a reader that wants the model's
ops needs nothing new. The tree holds what the op list can't: the other paths you left (`branches`, each node's op and its
parent's node ID, parents first), the node ID of each op on the current path (`path`, aligned with `ops[floor:]`), the
redo choice at each node (`preferred`), sibling order at forks (`order`), undo group membership (`groups`),
the boards each action named and what they were called then (`labels`: `{node: {board ID: label}}`), and `archived`:
whole paths from before FreeCAD's save (A36), kept and shown but not restorable. Node ID "" is the root: the wall
where undo stops.

The worker is the tree's only writer (U01 spec; architecture review 2026-12-11 item 1): `record_sync` builds it from
the syncs it is sent. The window mirrors it (viewport/model_history_tree.gd mirrors `record_sync`'s rules locally between
replies and takes the worker's tree on open and reload); `replay` lets viewport/test_document.gd compare the two."""
import base64
from contextlib import contextmanager
import hashlib
import io
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile

FORMAT_KEY = "NapkinFormat"
FILE_FORMAT = 1
OLD_FILE_MSG = "This file was saved by an older Napkin and can't be opened here."
NEW_FILE_MSG = "This file was saved by a newer Napkin and can't be opened here."
LEGACY_SIDECAR_SUFFIXES = (".napkin.json", ".napkin.saving.json", ".napkin.prev.json", ".shopsketch.json")
JOURNAL_FORMAT = "napkin-journal/0.2"
ROOT = ""
FLOOR_MEMBER = "NapkinFloor.FCStd"
CHECKPOINT_MEMBER = "NapkinCheckpoint.FCStd"
SAVE_SHA_KEY = "NapkinSaveSha256"
_BLANK_HEX = b"0" * 64
_HASH_KEYS = rb"(?:NapkinSaveSha256|NapkinModelSha256|NapkinContentSha256)"
_HASH_ITEM_KV = re.compile(rb'(<Item\b[^>]*\bkey="' + _HASH_KEYS + rb'"[^>]*\bvalue=")([0-9a-fA-F]{64})(")')
_HASH_ITEM_VK = re.compile(rb'(<Item\b[^>]*\bvalue=")([0-9a-fA-F]{64})("[^>]*\bkey="' + _HASH_KEYS + rb'")')
_SAVE_ITEM_KV = re.compile(rb'(<Item\b[^>]*\bkey="NapkinSaveSha256"[^>]*\bvalue=")([0-9a-fA-F]{64})(")')
_SAVE_ITEM_VK = re.compile(rb'(<Item\b[^>]*\bvalue=")([0-9a-fA-F]{64})("[^>]*\bkey="NapkinSaveSha256")')


def napkin_extra(name):
    """Members Napkin adds around FreeCAD's own save; none is part of the model's content."""
    return (name in ("GuiDocument.xml", FLOOR_MEMBER, CHECKPOINT_MEMBER)
            or name.startswith("NapkinBranches/"))


@contextmanager
def _open_zip(source):
    """Yield an open ZipFile from a ZipFile, path, or bytes/file-like."""
    if isinstance(source, zipfile.ZipFile):
        yield source
        return
    if isinstance(source, (bytes, bytearray, memoryview)):
        source = io.BytesIO(source)
    with zipfile.ZipFile(source, "r") as z:
        yield z


def read_meta(source, root=None):
    """Read Meta items from a parsed Document.xml root or a .FCStd archive."""
    if root is None:
        with _open_zip(source) as z:
            root = ET.fromstring(z.read("Document.xml"))
    return {item.get("key"): item.get("value")
            for item in root.findall("./Properties/Property[@name='Meta']/Map/Item")}


def _blank_save_hashes(doc_xml_bytes):
    out = _HASH_ITEM_KV.sub(rb"\g<1>" + _BLANK_HEX + rb"\g<3>", doc_xml_bytes)
    return _HASH_ITEM_VK.sub(rb"\g<1>" + _BLANK_HEX + rb"\g<3>", out)


def save_sha256(source, doc_xml=None):
    """Hash Document.xml's stored bytes (with hash values blanked) plus each non-extra member's size and CRC32."""
    h = hashlib.sha256()
    with _open_zip(source) as z:
        infos = sorted((i for i in z.infolist() if not napkin_extra(i.filename)), key=lambda i: i.filename)
        for info in infos:
            if info.filename == "Document.xml":
                raw = doc_xml if doc_xml is not None else z.read("Document.xml")
                blanked = _blank_save_hashes(raw)
                h.update(b"Document.xml\0" + str(len(blanked)).encode("ascii") + b"\0" + blanked)
            else:
                h.update(f"{info.filename}\0{info.file_size}\0{info.CRC:08x}\0".encode("utf-8"))
    return h.hexdigest()


def stamp_document_xml(archive, root):
    """Write `NapkinSaveSha256` into `root`, serialize once, hash stored bytes + CRCs, and splice the digest in place."""
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    if meta_map is None:
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)
    drop = {"NapkinContentSha256", "NapkinModelSha256", SAVE_SHA_KEY}
    for item in list(meta_map.findall("Item")):
        if item.get("key") in drop:
            meta_map.remove(item)
    ET.SubElement(meta_map, "Item", key=SAVE_SHA_KEY, value="0" * 64)
    meta_map.set("count", str(len(meta_map.findall("Item"))))
    doc_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    digest = save_sha256(archive, doc_xml=doc_bytes).encode("ascii")
    return _SAVE_ITEM_KV.sub(rb"\g<1>" + digest + rb"\g<3>", doc_bytes, count=1)


def has_save_stamp(meta):
    """Whether `meta` carries Napkin's save fingerprint key."""
    return bool(meta and meta.get(SAVE_SHA_KEY))


def is_napkin_save(source, meta=None):
    """Is this .FCStd file exactly as Napkin saved it?"""
    try:
        with _open_zip(source) as z:
            doc_xml = z.read("Document.xml")
            if meta is not None:
                stamp = meta.get(SAVE_SHA_KEY)
            else:
                found = _SAVE_ITEM_KV.search(doc_xml) or _SAVE_ITEM_VK.search(doc_xml)
                stamp = found.group(2).decode("ascii") if found else None
            return bool(stamp and stamp == save_sha256(z, doc_xml=doc_xml))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return False


_BRP_NEG_ZERO = re.compile(rb"-0(\.0+)?(?![0-9])")
_BRP_FLAG = re.compile(rb"(?m)^[01]{3}([01]{4})$")
_FLOAT_RE = re.compile(rb"-?(?:\d+\.\d+|\d+(?:\.\d+)?[eE][+-]?\d+)")
_BRP_AFTER_LOC = (b"\nCurve2ds ", b"\nCurves ", b"\nPolygon3D ", b"\nSurfaces ", b"\nTriangulations ", b"\nTShapes ")


def _round_6(val):
    num = round(float(val), 6)
    return "0.000000" if num == 0 else f"{num:.6f}"


def _normalize_brp(data):
    """Ignore FreeCAD re-save noise in OCCT .brp shapes: -0, transient Free/Modified/Checked flags, and 1e-13
    location-matrix roundtrip drift."""
    loc = data.find(b"\nLocations ")
    if loc != -1:
        end = min((idx for m in _BRP_AFTER_LOC if (idx := data.find(m, loc + 1)) != -1), default=len(data))
        data = data[:loc] + _FLOAT_RE.sub(lambda m: _round_6(m.group(0)).encode("ascii"), data[loc:end]) + data[end:]
    return _BRP_NEG_ZERO.sub(rb"0\1", _BRP_FLAG.sub(rb"000\1", data))


def _norm_python_val(val):
    try:
        parsed = json.loads(base64.b64decode(val))
        if isinstance(parsed, dict):
            parsed.pop("props_changed", None)
            return json.dumps(parsed, sort_keys=True, separators=(",", ":"))
    except Exception:
        pass
    return val


def content_digests(archive, root=None, *, ignore_rebuild_ids=False):
    """Single plain-walk fingerprint returning `(model_hex, drawing_hex)` for non-TechDraw objects and TechDraw
    pages/views respectively. Ignores FreeCAD re-save noise (element maps, -0 and OCCT transient flags in .brp,
    Property status bit 0, AttacherEngine, 1e-16 placement drift, Draft Proxy props_changed; on TechDraw objects,
    all `status` attributes, which FreeCAD rewrites on any save)."""
    with _open_zip(archive) as z:
        if root is None:
            root = ET.fromstring(z.read("Document.xml"))
        kinds = {obj.get("name"): obj.get("type") for obj in root.findall("./Objects/Object")}
        names_in_zip = z.NameToInfo
        model_h = hashlib.sha256()
        drawing_h = hashlib.sha256()

        def walk_model(el, upd):
            tag = el.tag
            if tag in ("ElementMap", "ElementMap2"):
                return
            upd(f"({tag}\0".encode("utf-8"))
            is_place = tag == "PropertyPlacement"
            is_py = tag == "Python" and el.get("encoded") == "yes"
            for k, v in sorted(el.attrib.items()):
                if ignore_rebuild_ids and k == "shadow":
                    continue
                if is_place:
                    try:
                        v = _round_6(v)
                    except ValueError:
                        pass
                elif is_py and k == "value" and v:
                    v = _norm_python_val(v)
                elif k == "file" and v in names_in_zip:
                    if v.endswith(".Map.txt"):
                        continue
                    raw = z.read(v)
                    v = hashlib.sha256(_normalize_brp(raw) if v.endswith(".brp") else raw).hexdigest()
                upd(f"{k}={v}\0".encode("utf-8"))
            if el.text and (txt := el.text.strip()):
                upd(txt.encode("utf-8"))
            for child in el:
                walk_model(child, upd)
            upd(b")\0")

        def walk_drawing(el, upd):
            if el.tag == "Property" and el.get("name") == "KeepUpdated":
                return
            upd(f"({el.tag}\0".encode("utf-8"))
            for k, v in sorted(el.attrib.items()):
                if k == "status":
                    continue
                if k == "file" and v in names_in_zip:
                    v = hashlib.sha256(z.read(v)).hexdigest()
                upd(f"{k}={v}\0".encode("utf-8"))
            if el.text and (txt := el.text.strip()):
                upd(txt.encode("utf-8"))
            for child in el:
                walk_drawing(child, upd)
            upd(b")\0")

        for obj in sorted(root.findall("./ObjectData/Object"), key=lambda o: o.get("name", "")):
            oname = obj.get("name", "")
            kind = kinds.get(oname, "")
            if kind.startswith("TechDraw::"):
                drawing_h.update(f"O\0{oname}\0{kind}\0".encode("utf-8"))
                walk_drawing(obj, drawing_h.update)
                continue
            model_h.update(f"O\0{oname}\0{kind}\0".encode("utf-8"))
            for prop in obj.find("Properties") or ():
                pname = prop.get("name", "")
                if pname == "AttacherEngine" or (ignore_rebuild_ids and pname == "Uid"):
                    continue
                model_h.update(b"P\0")
                for k, v in sorted(prop.attrib.items()):
                    if k == "status" and v.isdigit():
                        v = str(int(v) & ~1)
                    model_h.update(f"{k}={v}\0".encode("utf-8"))
                for child in prop:
                    walk_model(child, model_h.update)
        return model_h.hexdigest(), drawing_h.hexdigest()


def model_digest(archive, root=None, *, ignore_rebuild_ids=False):
    """Fingerprint of non-TechDraw objects in `archive`."""
    return content_digests(archive, root=root, ignore_rebuild_ids=ignore_rebuild_ids)[0]


def drawing_digest(archive, root=None):
    """Fingerprint of TechDraw objects in `archive`."""
    return content_digests(archive, root=root)[1]


def freecad_changes(archive, baseline, *, root=None, ignore_rebuild_ids=False):
    """Did FreeCAD change the model, the drawings (TechDraw pages/views), or both relative to `baseline`?
    Returns `(model_changed, drawings_changed)`."""
    m_now, d_now = content_digests(archive, root=root, ignore_rebuild_ids=ignore_rebuild_ids)
    m_base, d_base = content_digests(baseline, ignore_rebuild_ids=ignore_rebuild_ids)
    return (m_now != m_base, d_now != d_base)


def file_format_problem(path=None, meta=None):
    """Did this version's format write `path`? Returns None if the file may open (current Napkin format, a plain
    FreeCAD file with no Napkin Meta, or a damaged file left for the project validator), else one plain sentence."""
    if path:
        base, _ = os.path.splitext(str(path))
        if any(os.path.exists(base + suf) for suf in LEGACY_SIDECAR_SUFFIXES):
            return OLD_FILE_MSG
    if meta is None:
        if not path:
            return None
        try:
            meta = read_meta(path)
        except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError):
            return None
    if FORMAT_KEY in meta:
        try:
            ver = int(meta[FORMAT_KEY])
        except (TypeError, ValueError):
            return OLD_FILE_MSG
        if ver == FILE_FORMAT:
            return None
        return NEW_FILE_MSG if ver > FILE_FORMAT else OLD_FILE_MSG
    if any(k.startswith(("Napkin", "ShopSketch")) for k in meta):
        return OLD_FILE_MSG
    return None


def validate_journal(j):
    """The journal dict if it carries Napkin's op list, else None."""
    if not isinstance(j, dict) or not isinstance(j.get("ops"), list):
        return None
    return j


def read_journal(path):
    """Read the journal from a .FCStd's NapkinJournal Meta."""
    try:
        meta = read_meta(path)
        raw = meta.get("NapkinJournal")
        if not raw:
            return None
        return validate_journal(json.loads(raw))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError):
        return None


# ----- the history tree (H431) -----
def empty_tree():
    return {"path": [], "branches": [], "preferred": {}, "order": {}, "labels": {}, "from": {}, "groups": {}, "archived": []}


def _labels(value):
    if not isinstance(value, dict):
        return None
    out = {k: v for k, v in value.items() if isinstance(k, str) and isinstance(v, str)}
    return out or None


def _unique(key, taken):
    out, n = key, 2
    while out == ROOT or out in taken:
        out = f"{key}@{n}"
        n += 1
    return out


def _clean_nodes(raw, known):
    """Branch nodes with an op, parents first; a node whose parent is unknown hangs off the root (never dropped)."""
    out = []
    for n in raw if isinstance(raw, list) else []:
        if not (isinstance(n, dict) and isinstance(n.get("id"), str) and isinstance(n.get("op"), dict)):
            continue
        key = n["id"]
        if key == ROOT or key in known:
            continue
        parent = n.get("parent") if isinstance(n.get("parent"), str) else ROOT
        known.add(key)
        out.append({"id": key, "parent": parent if parent in known else ROOT, "op": n["op"]})
    return out


def _clean_groups(raw, known):
    """Group IDs are opaque: even when the first op is refused, surviving members keep its token."""
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if k and k in known and isinstance(v, str) and v}


def clean_tree(raw, path_len):
    """A journal's tree, checked: unknown fields go, a node whose parent is missing goes to the root rather than
    away. `path` must have one node ID per op past the wall (`path_len`); otherwise each op's ID stands in."""
    t = empty_tree()
    if not isinstance(raw, dict):
        return t
    path = raw.get("path")
    if isinstance(path, list) and len(path) == path_len and all(isinstance(k, str) and k for k in path) \
            and len(set(path)) == len(path):
        t["path"] = list(path)
    known = {ROOT, *t["path"]}
    t["branches"] = _clean_nodes(raw.get("branches"), known)
    t["groups"] = _clean_groups(raw.get("groups"), known)
    sources = raw.get("from")
    if isinstance(sources, dict):
        t["from"] = {k: v for k, v in sources.items() if k in known and isinstance(v, str) and v in known}
    pref = raw.get("preferred")
    if isinstance(pref, dict):
        t["preferred"] = {p: c for p, c in pref.items() if isinstance(c, str) and p in known and c in known}
    order = raw.get("order")
    if isinstance(order, dict):
        t["order"] = {p: [c for c in kids if isinstance(c, str) and c in known]
                      for p, kids in order.items() if p in known and isinstance(kids, list)}
    labels = raw.get("labels")
    if isinstance(labels, dict):
        t["labels"] = {k: _labels(v) for k, v in labels.items() if k in known and _labels(v)}
    for epoch in raw.get("archived") if isinstance(raw.get("archived"), list) else []:
        if isinstance(epoch, dict):
            nodes = _clean_nodes(epoch.get("nodes"), {ROOT})
            if nodes:
                names = {n["id"] for n in nodes}
                labels = epoch.get("labels") if isinstance(epoch.get("labels"), dict) else {}
                t["archived"].append({"rev": epoch.get("rev"), "at": str(epoch.get("at", "")), "nodes": nodes,
                                      "groups": _clean_groups(epoch.get("groups"), names),
                                      "labels": {k: _labels(v) for k, v in labels.items()
                                                 if k in names and _labels(v)}})
    return t


def path_keys(tree, ops):
    """The node ID of each op past the wall: the tree's, or each op's own ID when the tree has none for them."""
    if len(tree.get("path", [])) == len(ops):
        return list(tree["path"])
    taken = set()
    keys = []
    for op in ops:
        keys.append(_unique(str(op.get("id") or "op"), taken))
        taken.add(keys[-1])
    return keys


def _nodes(tree, ops):
    """The tree as a node map ({key: {parent, op, children}}, the root "" included) and the path's keys."""
    keys = path_keys(tree, ops)
    nodes = {ROOT: {"parent": None, "op": None, "children": []}}
    parent = ROOT
    for key, op in zip(keys, ops):
        nodes[key] = {"parent": parent, "op": op, "children": []}
        nodes[parent]["children"].append(key)
        parent = key
    for b in tree.get("branches", []):
        if b["id"] in nodes:
            continue
        parent = b["parent"] if b["parent"] in nodes else ROOT
        nodes[b["id"]] = {"parent": parent, "op": b["op"], "children": []}
        nodes[parent]["children"].append(b["id"])
    for parent, kids in tree.get("order", {}).items():
        if parent in nodes:
            have = nodes[parent]["children"]
            nodes[parent]["children"] = [k for k in kids if k in have] + [k for k in have if k not in kids]
    return keys, nodes


def _dump(nodes, path, preferred, labels, archived, groups):
    on_path = set(path)
    branches, order = [], {}
    scan = [ROOT]
    for key in scan:
        kids = nodes[key]["children"]
        scan += kids
        if len(kids) > 1:
            order[key] = list(kids)
        if key != ROOT and key not in on_path:
            branches.append({"id": key, "parent": nodes[key]["parent"], "op": nodes[key]["op"]})
    sources = {k: n["op"]["history_apply"]["from"] for k, n in nodes.items()
               if k and isinstance(n["op"].get("history_apply"), dict)
               and isinstance(n["op"]["history_apply"].get("from"), str) and n["op"]["history_apply"]["from"] in nodes}
    return {"path": list(path), "branches": branches, "from": sources,
            "preferred": {p: c for p, c in preferred.items() if p in nodes and c in nodes[p]["children"]},
            "order": order, "labels": {k: v for k, v in labels.items() if k in nodes},
            "groups": _clean_groups(groups, nodes), "archived": archived}


def _erase(nodes, preferred, key, keep_child=None):
    """Take a node out, as model_history_tree.gd's erase does: `keep_child` (the path's next step) takes its place under
    the parent; any other child, and all below it, goes with it."""
    node = nodes.pop(key)
    siblings = nodes[node["parent"]]["children"]
    at = siblings.index(key)
    siblings.pop(at)
    if keep_child is not None:
        siblings.insert(at, keep_child)
        nodes[keep_child]["parent"] = node["parent"]
    if preferred.get(node["parent"]) == key:
        if keep_child is None:
            preferred.pop(node["parent"])
        else:
            preferred[node["parent"]] = keep_child
    gone = [c for c in node["children"] if c != keep_child]
    while gone:
        child = gone.pop()
        gone += nodes.pop(child)["children"]
        preferred.pop(child, None)
    preferred.pop(key, None)


def record_sync(tree, old_ops, old_ok, keep, new_ops, removed=(), groups=None):
    """The tree after a sync (the worker is its only writer). `old_ops` / `old_ok`: the path past the wall before the
    sync and which ops succeeded; `keep`: how many of them the sync kept; `new_ops`: the path past the wall after it.
    - The tail the sync takes back is another path you left: it stays under the last kept action, and
      redo points down it (the window's undo remembers the way back).
    - Except for `removed` (node IDs the window took out for another reason: a rejection, U06's merged History
      clicks, a tidy-up) and failed ops: those go, and the step after one takes its place.
    - A new op whose ID is already a child of its parent is that node again: restoring another path, or (same ID,
      new payload) a typed correction, whose op is replaced in place (U08). Otherwise it is a new node.
    Group membership is supplied by the window; the worker keeps it on the nodes it records.
    Returns (tree, keys of the nodes made)."""
    keys, nodes = _nodes(tree, old_ops)
    preferred = dict(tree.get("preferred", {}))
    labels = dict(tree.get("labels", {}))
    removed = set(removed) - set(keys[:keep])
    tail = keys[keep:]
    left = []
    for i, (key, good) in enumerate(zip(tail, old_ok[keep:])):
        if good and key not in removed:
            left.append(key)
            continue
        _erase(nodes, preferred, key, tail[i + 1] if i + 1 < len(tail) else None)
    for key in removed:
        if key in nodes and key not in keys:          # a node off the path the window took out
            _erase(nodes, preferred, key)
    anchor = keys[keep - 1] if keep else ROOT
    if left:                                          # the way back down the path you left
        for a, b in zip([anchor] + left, left):
            preferred[a] = b
    path = keys[:keep]
    made = []
    parent = anchor
    for op in new_ops[keep:]:
        match = next((c for c in nodes[parent]["children"] if (nodes[c]["op"] or {}).get("id") == op.get("id")),
                     None)
        if match is not None:
            nodes[match]["op"] = op                   # restoring it, or its typed correction (U08)
            preferred[parent] = match
            key = match
        else:
            key = _unique(str(op.get("id") or "op"), nodes)
            nodes[key] = {"parent": parent, "op": op, "children": []}
            nodes[parent]["children"].append(key)
            made.append(key)
        path.append(key)
        parent = key
    for key in list(labels):
        if key not in nodes:
            labels.pop(key)
    membership = dict(tree.get("groups", {}))
    membership.update(_clean_groups(groups, nodes))
    return _dump(nodes, path, preferred, labels, list(tree.get("archived", [])), membership), made


def opened_tree(tree, ops, ok):
    """The tree as a reopened model holds it: failed ops past the wall aren't reopened (only successful ops are
    adopted), so their nodes go, and the action after one takes its place."""
    keys, nodes = _nodes(tree, ops)
    preferred = dict(tree.get("preferred", {}))
    path = []
    for i, (key, good) in enumerate(zip(keys, ok)):
        if good:
            path.append(key)
        else:
            _erase(nodes, preferred, key, keys[i + 1] if i + 1 < len(keys) else None)
    return _dump(nodes, path, preferred, tree.get("labels", {}), list(tree.get("archived", [])),
                 tree.get("groups", {}))


def archive_tree(tree, ops, ok, rev, at):
    """FreeCAD's save (A36): every node of the tree so far, the current path's ops included, goes into `archived`,
    to be shown but not restored (they can't be replayed on FreeCAD's geometry). Returns a tree with an empty path."""
    t = opened_tree(tree, ops, ok)
    nodes = []
    parent = ROOT
    for key, op in zip(t["path"], [o for o, g in zip(ops, ok) if g]):
        nodes.append({"id": key, "parent": parent, "op": op})
        parent = key
    nodes += [dict(b) for b in t["branches"]]
    archived = list(tree.get("archived", []))
    if nodes:
        names = {n["id"] for n in nodes}
        archived.append({"rev": rev, "at": at, "nodes": nodes,
                         "groups": _clean_groups(t["groups"], names),
                         "labels": {k: v for k, v in t["labels"].items() if k in names}})
    return {**empty_tree(), "archived": archived}


def add_branch(tree, parent, ops):
    """Napkin's own actions FreeCAD's save didn't have (H640, A72): another path of nodes under `parent` (a node of the
    current path, or the root: the wall), each node's op one of `ops`. Nothing is lost and going to the last node
    replays them. Returns the node IDs made, in order."""
    taken = {ROOT, *tree.get("path", []), *(b["id"] for b in tree.get("branches", []))}
    keys = []
    for op in ops:
        key = _unique(str(op.get("id") or "op"), taken)
        taken.add(key)
        tree.setdefault("branches", []).append({"id": key, "parent": keys[-1] if keys else parent, "op": op})
        keys.append(key)
    return keys


def tree_ops(tree):
    """Every op the tree keeps off the current path (branches and archived epochs): their IDs stay reserved."""
    out = [b["op"] for b in tree.get("branches", [])]
    for epoch in tree.get("archived", []):
        out += [n["op"] for n in epoch.get("nodes", [])]
    return out


# ----- comparing the window's tree with the worker's (P21) -----
def _canon(op):
    return json.dumps(op, sort_keys=True, separators=(",", ":"))


def normalized(tree, ops):
    """What both sides must agree on: the path, every node's parent and op, sibling order, and the redo choice
    where it can matter (off the path, and at its tip). A step on the path before its tip has its redo choice
    rewritten by the next undo, so it isn't compared."""
    keys, nodes = _nodes(tree, ops)
    tip = keys[-1] if keys else ROOT
    on_path = {ROOT, *keys}
    return {"path": keys, "from": tree.get("from", {}), "groups": tree.get("groups", {}),
            "nodes": {k: [n["parent"], _canon(n["op"])] for k, n in nodes.items() if k != ROOT},
            "order": {k: n["children"] for k, n in nodes.items() if len(n["children"]) > 1},
            "preferred": {p: c for p, c in tree.get("preferred", {}).items()
                          if (p not in on_path or p == tip) and p in nodes and c in nodes[p]["children"]}}


def replay(syncs):
    """The tree a worker records from these syncs ([{ops, removed?, failed?}], from an empty model): what the
    window's test checks its own tree against. `failed`: op IDs FreeCAD refused when they were first applied."""
    tree, applied = empty_tree(), []
    for s in syncs:
        ops = s["ops"]
        k = 0
        while k < len(applied) and k < len(ops) and _canon(applied[k][0]) == _canon(ops[k]):
            k += 1
        tree, _ = record_sync(tree, [o for o, _ in applied], [g for _, g in applied], k, ops, s.get("removed", []), groups=s.get("groups"))
        failed = set(s.get("failed", []))
        applied = applied[:k] + [(o, o.get("id") not in failed) for o in ops[k:]]
    return tree, [o for o, _ in applied]
