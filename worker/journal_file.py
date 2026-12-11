"""Reading a model's journal without FreeCAD (A44, H249): plain python3 can import this (drawing.py does).

The journal lives in the .FCStd's Document.xml Meta as `NapkinJournal`; a legacy `<model>.napkin.json` beside it
is read too (tools/UPDATE_OLD_FILES.py folds it in, A44). Entry points: read_journal, validate_journal, JOURNAL_FORMAT,
and the history tree's helpers (H431, U01): clean_tree, derive_tree, opened_tree, archive_tree, tree_ops.

Format 0.2 adds `tree` beside the op list, which stays the current path (A45), so a reader that wants the model's
ops needs nothing new. The tree holds what the op list can't: the paths you left (`branches`, each node's op and its
parent's node ID, parents first), the node ID of each op on the current path (`path`, aligned with `ops[floor:]`), the
redo choice at each fork (`preferred`), sibling order at forks (`order`), the labels the window showed (`labels`), and
`archived`: whole trees from before a FreeCAD edit (A36), kept and shown but not restorable (the U01 spec's
"External edits"). Node ID "" is the root: the undo floor."""
import json
import xml.etree.ElementTree as ET
import zipfile

JOURNAL_FORMAT = "napkin-journal/0.2"
JOURNAL_FORMATS = ("napkin-journal/0.1", JOURNAL_FORMAT)
ROOT = ""


def validate_journal(j, require_sha=False):
    """The journal dict if it is one Napkin wrote (its format, and a file_sha256 when require_sha), else None."""
    if not isinstance(j, dict) or j.get("format") not in JOURNAL_FORMATS:
        return None
    if require_sha and not j.get("file_sha256"):
        return None
    return j


def read_journal(path):
    """Read the journal from a .FCStd's NapkinJournal Meta, or from a legacy .napkin.json file."""
    if path.lower().endswith(".fcstd"):
        try:
            with zipfile.ZipFile(path) as z:
                root = ET.fromstring(z.read("Document.xml"))
            meta = {item.get("key"): item.get("value")
                    for item in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
            raw = meta.get("NapkinJournal")
            if not raw:
                return None
            return validate_journal(json.loads(raw), require_sha=False)
        except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError):
            return None
    try:
        with open(path) as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    return validate_journal(j, require_sha=True)


# ----- the history tree (H431) -----
def empty_tree():
    return {"path": [], "branches": [], "preferred": {}, "order": {}, "labels": {}, "archived": []}


def _label(value):
    if isinstance(value, (list, tuple)) and len(value) == 2 and all(isinstance(v, str) for v in value):
        return [value[0], value[1]]
    return None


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
        node = {"id": key, "parent": parent if parent in known else ROOT, "op": n["op"]}
        if n.get("failed"):
            node["failed"] = True
            if isinstance(n.get("reason"), str) and n["reason"]:
                node["reason"] = n["reason"]
        if _label(n.get("label")):
            node["label"] = _label(n["label"])
        known.add(key)
        out.append(node)
    return out


def clean_tree(raw, path_len):
    """A tree from the window or a journal, checked: unknown fields go, bad nodes go to the root rather than away.
    `path` must have one node ID per op past the floor (`path_len`); otherwise the op IDs stand in (G09: the
    branches still keep their place)."""
    t = empty_tree()
    if not isinstance(raw, dict):
        return t
    path = raw.get("path")
    if isinstance(path, list) and len(path) == path_len and all(isinstance(k, str) and k for k in path) \
            and len(set(path)) == len(path):
        t["path"] = list(path)
    known = {ROOT, *t["path"]}
    t["branches"] = _clean_nodes(raw.get("branches"), known)
    for name in ("preferred",):
        v = raw.get(name)
        if isinstance(v, dict):
            t[name] = {p: c for p, c in v.items() if isinstance(p, str) and isinstance(c, str) and p in known and c in known}
    order = raw.get("order")
    if isinstance(order, dict):
        t["order"] = {p: [c for c in kids if isinstance(c, str) and c in known]
                      for p, kids in order.items() if isinstance(p, str) and p in known and isinstance(kids, list)}
    labels = raw.get("labels")
    if isinstance(labels, dict):
        t["labels"] = {k: _label(v) for k, v in labels.items() if k in known and _label(v)}
    archived = raw.get("archived")
    for epoch in archived if isinstance(archived, list) else []:
        if isinstance(epoch, dict):
            nodes = _clean_nodes(epoch.get("nodes"), {ROOT})
            if nodes:
                t["archived"].append({"rev": epoch.get("rev"), "at": str(epoch.get("at", "")), "nodes": nodes})
    return t


def path_keys(tree, ops):
    """The node ID of each op past the floor: the tree's, or each op's own ID when the tree has none for them."""
    if len(tree.get("path", [])) == len(ops):
        return list(tree["path"])
    taken = set()
    keys = []
    for op in ops:
        keys.append(_unique(str(op.get("id") or "op"), taken))
        taken.add(keys[-1])
    return keys


def derive_tree(tree, old_ops, old_ok, keep, new_ops):
    """A sync that came without a tree (a script, a test, an older window): the old path past the common prefix
    (`keep` ops past the floor) becomes a branch where it left off, as undo-then-edit would leave it, so nothing a
    sync replaces is lost (G09). Failed ops left nothing to keep. Returns the new tree."""
    old_keys = path_keys(tree, old_ops)
    t = {**tree, "path": old_keys[:keep], "branches": list(tree.get("branches", []))}
    taken = {ROOT, *old_keys, *(b["id"] for b in t["branches"])}
    anchor = old_keys[keep - 1] if keep else ROOT
    parent, left = anchor, None
    for key, op, good in zip(old_keys[keep:], old_ops[keep:], old_ok[keep:]):
        if not good:
            continue
        t["branches"].append({"id": key, "parent": parent, "op": op})
        left = left or key
        parent = key
    for op in new_ops[keep:]:
        key = _unique(str(op.get("id") or "op"), taken)
        taken.add(key)
        t["path"].append(key)
    # Redo goes where you went: the new path, or (a plain undo) back down the path you just left.
    chosen = t["path"][keep] if len(t["path"]) > keep else left
    if chosen and any(b["parent"] == anchor for b in t["branches"]):
        t["preferred"] = {**t.get("preferred", {}), anchor: chosen}
    return t


def opened_tree(tree, ops, ok):
    """The tree as a reopened model holds it: failed ops past the floor aren't reopened (only successful ops are
    adopted), so their nodes leave the path and anything hanging off one hangs off the node before it."""
    keys = path_keys(tree, ops)
    t = {**tree, "path": [], "branches": []}
    remap = {}
    last = ROOT
    for key, good in zip(keys, ok):
        if good:
            t["path"].append(key)
            last = key
        else:
            remap[key] = last
    for b in tree.get("branches", []):
        t["branches"].append({**b, "parent": remap.get(b["parent"], b["parent"])})
    known = {ROOT, *t["path"], *(b["id"] for b in t["branches"])}
    t["preferred"] = {remap.get(p, p): c for p, c in tree.get("preferred", {}).items()
                      if remap.get(p, p) in known and c in known}
    t["order"] = {p: [c for c in kids if c in known] for p, kids in tree.get("order", {}).items() if p in known}
    t["labels"] = {k: v for k, v in tree.get("labels", {}).items() if k in known}
    return t


def archive_tree(tree, ops, ok, rev, at):
    """A FreeCAD edit (A36): every node of the tree so far, the current path's ops included, goes into `archived`,
    to be shown but not restored (they can't be replayed on FreeCAD's geometry). Returns a tree with an empty path."""
    keys = path_keys(tree, ops)
    labels = tree.get("labels", {})
    nodes = []
    parent = ROOT
    for key, op, good in zip(keys, ops, ok):
        if good:
            nodes.append({"id": key, "parent": parent, "op": op})
            parent = key
    nodes += [dict(b) for b in tree.get("branches", [])]
    for n in nodes:
        if n["id"] in labels and "label" not in n:
            n["label"] = labels[n["id"]]
    archived = list(tree.get("archived", []))
    if nodes:
        archived.append({"rev": rev, "at": at, "nodes": nodes})
    return {**empty_tree(), "archived": archived}


def tree_ops(tree):
    """Every op the tree keeps off the current path (branches and archived epochs): their IDs stay reserved."""
    out = [b["op"] for b in tree.get("branches", [])]
    for epoch in tree.get("archived", []):
        out += [n["op"] for n in epoch.get("nodes", [])]
    return out
