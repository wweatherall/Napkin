"""Reading a model's journal without FreeCAD (A44, H249): plain python3 can import this (drawing.py does).

The journal lives in the .FCStd's Document.xml Meta as `NapkinJournal`; a legacy `<model>.napkin.json` beside it
is read too (tools/UPDATE_OLD_FILES.py folds it in, A44). Entry points: read_journal, validate_journal, JOURNAL_FORMAT,
and the history tree (H431, U01): record_sync, clean_tree, opened_tree, archive_tree, tree_ops, normalized, replay.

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
import hashlib
from copy import deepcopy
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


def model_digest(archive, root):
    """Compare native model objects across saves, excluding the TechDraw graph and document bookkeeping."""
    return _objects_digest(archive, root, drawings=False)


def drawing_digest(archive, root):
    """The TechDraw graph alone, as `model_digest` leaves it out (H842): FreeCAD saving a board edit rewrites only
    the page's touched bits (`status`), which don't count."""
    return _objects_digest(archive, root, drawings=True)


def drawings_changed(archive, root):
    """Whether the TechDraw graph in this file isn't the one Napkin's save recorded (NapkinDrawingSha256), so FreeCAD
    changed the page; a file saved before H842 doesn't say, so any page in it counts as changed."""
    meta = {item.get("key"): item.get("value") for item in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
    recorded = meta.get("NapkinDrawingSha256")
    if recorded is None:
        return any(o.get("type", "").startswith("TechDraw::") for o in root.findall("./Objects/Object"))
    return recorded != drawing_digest(archive, root)


def _objects_digest(archive, root, drawings):
    kinds = {obj.get("name"): obj.get("type") for obj in root.findall("./Objects/Object")}
    digest = hashlib.sha256()
    for obj in sorted(root.findall("./ObjectData/Object"), key=lambda o: o.get("name")):
        kind = kinds[obj.get("name")]
        if kind.startswith("TechDraw::") != drawings:
            continue
        digest.update(kind.encode())
        if drawings:
            obj = deepcopy(obj)     # the page is small; the model's objects are hashed in place, as before
        for item in obj.iter():
            # References to native binary properties are local to this archive.
            member = item.get("file")
            if member and member in archive.NameToInfo:
                item.set("file", hashlib.sha256(archive.read(member)).hexdigest())
            if drawings:
                item.attrib.pop("status", None)
        digest.update(ET.canonicalize(ET.tostring(obj, encoding="unicode"), strip_text=True).encode())
    return digest.hexdigest()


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
