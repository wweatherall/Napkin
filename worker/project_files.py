"""Napkin Assembly's project folder (A62, A64): every independent part written as its own FreeCAD file with its
own journal, joined in a FreeCAD Assembly, after each save of the project's model.

A project is a folder:
  <Name>.FCStd          the Assembly: Assembly::AssemblyObject, one App::Link per placed part, each part grounded
  parts/<Part>.FCStd    one part each: a copy of the board's own PartDesign::Body, drawn at zero (A47)
  .napkin/<Name>.FCStd  the model Napkin works on: a normal Napkin model with its journal (A44), so every tool, the
                        history and undo work as they do in Napkin. It can be rebuilt from the files above (`restore`)
  .napkin/files.json    what Napkin last wrote (sha256 of each file), to notice a change made outside Napkin

The journals (T410, step 2 of docs/probes/2026-12-17-assembly-mode-probe.md): the project's one history is split by
`split`. A part file's NapkinJournal holds the actions that shape that part alone; the Assembly's NapkinProject holds
the rest (placements, ties, anything naming two parts), the history tree and the order of every action by ID. Together
they are the project: `restore` replays them when the .napkin model is gone. The files' shapes are still only written:
a file changed outside Napkin is never overwritten, it moves to .napkin/set aside/ and the window says so. A board's ties to other boards (T334) are kept as their values in its
part file (a cross-file expression is a later job), and so is any expression that reads where a board sits.

What makes a part (A64): a board's own Body (a component's instances share their definition's file, each placed
by its own Link), or the boards of a group made as one component together in one file. A board whose shape a
placed copy of its Body can't reproduce (a mirror, say) is written as a plain solid in its own file.
"""
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import unicodedata

import xml.etree.ElementTree as ET
import zipfile

import FreeCAD as App
from common import OpError

PROJECT_DIR = ".napkin"
MANIFEST = "files.json"
PARTS = "parts"
PROJECT_META = "NapkinProject"      # the Assembly's Meta key: the project's journal, less what the part files hold
PLACEMENT_OPS = ("move", "rotate", "array_spacing")  # where a part is, not what it is: the Assembly's, even when one part is named
SET_ASIDE = "set aside"
_UNSAFE = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')     # what a Mac or Windows disk won't take in a name
_NAME_REF = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*)\s*\.")
_SIG_CACHE = {}         # model path -> {unit key: signature last written}, so an unchanged part isn't rewritten


def project_folder(model_path):
    """The project folder a model belongs to, or None for a plain Napkin model (A62: Napkin Assembly's
    model is <Project>/.napkin/<Project>.FCStd, or its old name once the folder is renamed)."""
    if not model_path:
        return None
    here = os.path.dirname(os.path.abspath(model_path))
    if os.path.basename(here) != PROJECT_DIR:
        return None
    folder = os.path.dirname(here)
    name = os.path.basename(folder)
    if name.startswith(".") or name == PARTS:     # (a folder renamed in Finder keeps its model's old name)
        return None
    return folder


def file_stem(label, taken):
    """A file name from a board's name, any letters kept but what a disk won't take in a name (/ : and the like);
    unique among `taken` ignoring case (a Mac's disk ignores it)."""
    stem = unicodedata.normalize("NFC", _UNSAFE.sub("", label or "")).strip(" .") or "Part"
    stem = stem[:80].rstrip(" .")
    out, n = stem, 2
    while out.lower() in taken:
        out, n = f"{stem} {n}", n + 1
    taken.add(out.lower())
    return out


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ours(files, rel, path, renamed=()):
    """Napkin wrote this file's bytes here. The Assembly also under another name, when the one Napkin wrote is
    gone (the project renamed in Finder with its Assembly file); never a part file, so a copy the user made
    (Shelf backup, P backup) is set aside or left alone, not taken. `renamed`: from _renamed_assemblies."""
    sha = _sha(path)
    return files.get(rel) == sha or ("/" not in rel and sha in renamed)


def _renamed_assemblies(folder, files):
    """The Assemblies Napkin wrote that are no longer where it wrote them."""
    return {sha for rel, sha in files.items() if "/" not in rel and not os.path.exists(os.path.join(folder, rel))}


def _check_folders(folder):
    for rel in (PROJECT_DIR, PARTS, os.path.join(PROJECT_DIR, SET_ASIDE)):
        if os.path.islink(os.path.join(folder, rel)):
            raise OSError(f"Project directory {rel} cannot be a symbolic link")


def _worker_version():
    """The worker's hash (serve.worker_identity): a saved record from another worker build is ignored."""
    try:
        from serve import worker_identity
        return worker_identity()
    except Exception:
        return None


def _pl_encode(pl):
    return [float(v) for v in (*pl.Base, *pl.Rotation.Q)]


def _pl_decode(vals):
    return App.Placement(App.Vector(*vals[:3]), App.Rotation(*vals[3:7]))


def _sig_hash(val):
    return hashlib.sha256(json.dumps(val, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _tuple_tree(val):
    if isinstance(val, list):
        return tuple(_tuple_tree(v) for v in val)
    return val


def _state_to_cache(state, model_sha, opened_sha, worker_ver):
    """Turn manifest['state'] back into _SIG_CACHE entries when it matches this model and worker."""
    if not isinstance(state, dict) or not worker_ver or state.get("worker") != worker_ver:
        return {}
    if state.get("model_sha") not in {h for h in (model_sha, opened_sha) if h}:
        return {}
    cache = {"assembly": _tuple_tree(state.get("assembly")), "record": state.get("record")}
    units = state.get("units")
    if not isinstance(units, dict):
        return {}
    for key, entry in units.items():
        if not isinstance(entry, dict):
            return {}
        try:
            cache[key] = (entry["part"], entry["where"])
            cache["stem:" + key] = entry["stem"]
            cache["placed:" + key] = [(bid, _pl_decode(pl), target) for bid, pl, target in entry["placed"]]
            if entry.get("frame") is not None:
                cache["frame:" + key] = _pl_decode(entry["frame"])
        except (KeyError, TypeError, ValueError):
            return {}
    return cache


def _cache_to_state(model_sha, worker_ver, sig, wanted, placements, frames, asm_sig, record_text):
    """The JSON-safe record saved beside the model in .napkin/files.json."""
    wanted_by_key = {key: rel for rel, key in wanted.items()}
    return {
        "model_sha": model_sha,
        "worker": worker_ver,
        "record": record_text,
        "assembly": json.loads(json.dumps(asm_sig)),
        "units": {
            key: {
                "stem": wanted_by_key[key],
                "part": sig[key][0],
                "where": sig[key][1],
                "placed": [[bid, _pl_encode(pl), target] for bid, pl, target in placements[key]],
                "frame": _pl_encode(frames[key]) if key in frames else None,
            }
            for key in wanted_by_key
        },
    }


def _read_manifest(folder):
    try:
        with open(os.path.join(folder, PROJECT_DIR, MANIFEST)) as f:
            data = json.load(f)
        files = data.get("files") if isinstance(data, dict) else None
        # Only direct project outputs can ever be removed or moved by cleanup.
        out = {"files": {}}
        if isinstance(files, dict):
            out["files"] = {rel: sha for rel, sha in files.items()
                            if re.fullmatch(r"(?:parts/)?[^/\x00]+[.]FCStd", rel)
                            and isinstance(sha, str) and re.fullmatch("[0-9a-f]{64}", sha)}
        if isinstance(data, dict) and isinstance(data.get("state"), dict):
            out["state"] = data["state"]
        return out
    except (OSError, ValueError):
        return {"files": {}}


def _update_assembly_placements(path, by_bid, meta):
    """Update App::Link Placements and Meta[PROJECT_META] inside an existing Assembly .FCStd without opening any
    part file. Returns True when every requested board matched an existing App::Link and was updated."""
    from session import finalize_fcstd
    with zipfile.ZipFile(path, "r") as z:
        xml_bytes = z.read("Document.xml")
        members = [(info, z.read(info.filename)) for info in z.infolist() if info.filename != "Document.xml"]
    root = ET.fromstring(xml_bytes)
    updated = set()
    for od in root.findall("./ObjectData/Object"):
        props = {p.get("name"): p for p in od.findall("./Properties/Property")}
        bid_prop = props.get("NapkinBoard")
        pl_prop = props.get("Placement")
        if bid_prop is None or pl_prop is None:
            continue
        bid_el = bid_prop.find("String")
        pl_el = pl_prop.find("PropertyPlacement")
        if bid_el is None or pl_el is None:
            continue
        bid = bid_el.get("value", "")
        if bid not in by_bid:
            continue
        pl = by_bid[bid]
        b, q = pl.Base, pl.Rotation.Q
        axis, angle = pl.Rotation.Axis, pl.Rotation.Angle
        if abs(angle) < 1e-12 or axis.Length < 1e-12:
            ox, oy, oz = 0.0, 0.0, 1.0
        else:
            ox, oy, oz = axis.x, axis.y, axis.z
        pl_attrs = {
            "Px": f"{b.x:.16f}", "Py": f"{b.y:.16f}", "Pz": f"{b.z:.16f}",
            "Q0": f"{q[0]:.16f}", "Q1": f"{q[1]:.16f}", "Q2": f"{q[2]:.16f}", "Q3": f"{q[3]:.16f}",
            "A": f"{angle:.16f}", "Ox": f"{ox:.16f}", "Oy": f"{oy:.16f}", "Oz": f"{oz:.16f}",
        }
        pl_el.attrib.update(pl_attrs)
        link_pl_prop = props.get("LinkPlacement")
        if link_pl_prop is not None:
            link_pl_el = link_pl_prop.find("PropertyPlacement")
            if link_pl_el is not None:
                link_pl_el.attrib.update(pl_attrs)
        updated.add(bid)
    if updated != set(by_bid):
        return False
    meta_map = root.find("./Properties/Property[@name='Meta']/Map")
    if meta_map is None:
        return False
    item = meta_map.find(f"./Item[@key='{PROJECT_META}']")
    if item is None:
        item = ET.SubElement(meta_map, "Item", {"key": PROJECT_META})
    item.set("value", json.dumps(meta, separators=(",", ":")))
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("Document.xml", ET.tostring(root, encoding="utf-8", xml_declaration=True))
        for info, data in members:
            z.writestr(info, data)
    os.replace(tmp, path)
    finalize_fcstd(path)
    return True


def _write_manifest(folder, data):
    path = os.path.join(folder, PROJECT_DIR, MANIFEST)
    with tempfile.NamedTemporaryFile(mode="w", dir=os.path.dirname(path), delete=False) as f:
        tmp = f.name
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def changed_outside(folder):
    """Project files (relative paths) that differ from what Napkin last wrote, or that Napkin never wrote."""
    _check_folders(folder)
    files = _read_manifest(folder)["files"]
    renamed = _renamed_assemblies(folder, files)
    out = []
    for rel in sorted(set(files) | set(_project_files_on_disk(folder))):
        path = os.path.join(folder, rel)
        if os.path.isfile(path) and not _ours(files, rel, path, renamed):
            out.append(rel)
    return out


def _project_files_on_disk(folder):
    out = []
    name = os.path.basename(folder)
    if os.path.isfile(os.path.join(folder, name + ".FCStd")):
        out.append(name + ".FCStd")
    parts = os.path.join(folder, PARTS)
    if os.path.isdir(parts):
        out += [f"{PARTS}/{f}" for f in sorted(os.listdir(parts)) if f.endswith(".FCStd")]
    return out


def _set_aside(folder, rel, when):
    """Move a file changed outside Napkin to .napkin/set aside/, so writing Napkin's version loses nothing."""
    aside = os.path.join(folder, PROJECT_DIR, SET_ASIDE)
    os.makedirs(aside, exist_ok=True)
    base, ext = os.path.splitext(rel.replace("/", " - "))
    dest = os.path.join(aside, f"{base} {when}{ext}")
    n = 2
    while os.path.exists(dest):
        dest, n = os.path.join(aside, f"{base} {when} {n}{ext}"), n + 1
    shutil.move(os.path.join(folder, rel), dest)
    return os.path.relpath(dest, folder)


# ---------------- the journals ----------------
def split(units, journal):
    """(record, shares): the project's journal divided. shares[key] = [(op, status)], the actions that worked and
    name only that unit's boards (a drawing counts as the boards of whatever uses it) and make no copies; record is everything else,
    for the Assembly, with "order" (every action's ID) and "ops" ({ID: [op, status]} no part holds)."""
    from session import id_strings
    from journal_file import path_keys
    owner = {bid: key for key, unit in units.items() for bid, _ in unit["boards"]}
    named = [set(id_strings(op)) for op in journal["ops"]]
    direct = [{owner[n] for n in names if n in owner} for names in named]
    ids = path_keys({}, journal["ops"])      # an ID used again (old models) or missing: a key of its own, never a part's
    through = {i: set() for i in ids}       # an action's ID -> the units of every action naming it (a drawing's)
    for names, units_named in zip(named, direct):
        for n in names:
            if n in through:
                through[n] |= units_named
    shares, rest = {key: [] for key in units}, {}
    for key, op, names, units_named, status in zip(ids, journal["ops"], named, direct, journal["status"]):
        units_named = units_named.union(*(through[n] for n in names if n in through), through[key])
        status = {k: v for k, v in status.items() if k != "ms"}
        if key == op.get("id") and len(units_named) == 1 and status["status"] == "ok" and op.get("type") not in PLACEMENT_OPS and "new_ids" not in op:
            shares[next(iter(units_named))].append((op, status))
        else:
            rest[key] = [op, status]
    record = {k: v for k, v in journal.items() if k not in ("ops", "status", "rev", "checkpoints", "floor_copy")}
    record.update(order=ids, ops=rest)
    return record, shares


def _meta(path):
    """A .FCStd's Meta, read without opening it."""
    try:
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("Document.xml"))
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError):
        return {}
    return {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}


def _unchanged(path, meta):
    """The file is as Napkin saved it (FreeCAD's save keeps Meta but not the content's hash)."""
    from journal_file import is_napkin_save
    return is_napkin_save(path, meta=meta)


def _assembly_of(folder):
    """The project's Assembly (under the folder's name, or its old one once renamed), or None."""
    if not os.path.isdir(folder):
        return None
    own = os.path.basename(folder) + ".FCStd"
    for name in sorted(os.listdir(folder), key=lambda n: (n != own, n)):
        if name.endswith(".FCStd") and PROJECT_META in _meta(os.path.join(folder, name)):
            return name
    return None


def read_project(folder, assembly_rel):
    """(journal, ours): the project's journal joined again from the Assembly and its part files, and {file: sha} of
    those still as Napkin saved them (any other is set aside at the next save, not written over)."""
    path = os.path.join(folder, assembly_rel)
    meta = _meta(path)
    record = json.loads(meta[PROJECT_META])
    ours = {assembly_rel: _sha(path)} if _unchanged(path, meta) else {}
    found = dict(record.pop("ops"))
    for rel, ids in record.pop("parts").items():
        path = os.path.join(folder, rel)
        meta = _meta(path)
        journal = json.loads(meta.get("NapkinJournal", "{}"))
        here = {op.get("id"): [op, status] for op, status in zip(journal.get("ops", []), journal.get("status", []))}
        missing = [i for i in ids if i not in here]
        if missing:
            raise OpError(f"{rel} is missing or doesn't hold its part's history: the project can't be rebuilt from it")
        found.update((i, here[i]) for i in ids)
        if list(here) == ids and _unchanged(path, meta):
            ours[rel] = _sha(path)
    order = record.pop("order")
    record.update(ops=[found[i][0] for i in order], status=[found[i][1] for i in order])
    return record, ours


def restore(session):
    """A project whose .napkin model is gone: replay the journals of its files into this new session. Returns
    False when there is no project to restore (a new one, or a plain Napkin model)."""
    from session import parse_hyphens, parse_units
    folder = project_folder(session.path)
    assembly_rel = _assembly_of(folder) if folder else None
    if assembly_rel is None:
        if folder and os.path.isfile(os.path.join(folder, os.path.basename(folder) + ".FCStd")):
            raise OpError("this project's files don't hold its history, only its .napkin folder does: put that folder back")
        return False
    _check_folders(folder)
    journal, ours = read_project(folder, assembly_rel)
    if journal.get("floor") or any(op.get("type") == "freecad_save" for op in journal["ops"]):
        raise OpError("this project holds a FreeCAD save only its .napkin folder can rebuild: put that folder back")
    ok = [status["status"] == "ok" for status in journal["status"]]
    session.units = parse_units(journal.get("units"))
    session.hyphens = parse_hyphens(journal.get("hyphens"))
    session.sync([op for op, good in zip(journal["ops"], ok) if good], journal.get("reserved_ids", []))
    failed = [e for e in session.applied if e["status"] != "ok"]
    if failed:
        raise OpError(f"the project couldn't be rebuilt from its files: {failed[0].get('message')}")
    session.ids.owners.update(journal.get("id_owners", {}))
    session.tree = session._opened_tree(journal, ok)
    session.in_freecad = set(journal.get("in_freecad", []))
    session.rev = int(journal["rev"])
    session.dirty = True
    os.makedirs(os.path.dirname(session.path), exist_ok=True)
    _write_manifest(folder, {"files": ours})
    return True


# ---------------- what the model holds ----------------
def _component_group(model, obj):
    """The group this board was made into one component with (its boards share one file), or None."""
    group = model.assembly_of(obj)
    while group is not None:
        if getattr(group, "SSKind", "") == "component" or model.is_pulled_component(group):
            return group
        group = model.assembly_of(group)
    return None


def plan(model):
    """[(key, label, [(placement or None, board obj)], bodies)]: one entry per part file. `bodies` are the Bodies to
    copy (none: the board's world shape is written as a plain solid)."""
    units = {}
    for bid, obj in sorted(model.bodies().items()):
        ref = model.board(obj)
        group = _component_group(model, obj)
        if group is not None:
            key = "group:" + group.Name
            label = getattr(group, "ComponentName", "") or group.Label
            unit = units.setdefault(key, {"label": label, "boards": [], "bodies": [], "group": group})
            unit["boards"].append((bid, obj))
            if ref.definition.TypeId != "PartDesign::Body" or ref.is_mirror or ref.is_station:
                unit["plain"] = True
            elif ref.definition not in unit["bodies"]:
                unit["bodies"].append(ref.definition)
            continue
        if ref.is_station:                      # a row's boards: one file of the board, a Link for each
            key = "row:" + obj.arr.Name
            unit = units.setdefault(key, {"label": obj.Label, "boards": [], "bodies": [], "group": None, "row": True})
            unit["boards"].append((bid, obj))
            continue
        if ref.is_mirror:                       # a reflection: no placement of its source's Body makes it
            units["mirror:" + bid] = {"label": obj.Label, "boards": [(bid, obj)], "bodies": [], "group": None}
            continue
        dfn = ref.definition
        key = "body:" + dfn.Name
        label = getattr(dfn, "ComponentName", "") or (dfn.Label if ref.is_instance else obj.Label)
        bodies = [dfn] if dfn.TypeId == "PartDesign::Body" else []      # else written as a plain solid
        unit = units.setdefault(key, {"label": label, "boards": [], "bodies": bodies, "group": None})
        unit["boards"].append((bid, obj))
    return units


def _hidden(obj):
    return bool(getattr(obj, "SSHidden", False))


def _world(model, obj):
    return model.board(obj).world_shape()


def _same_solid(a, b, tol=0.01):
    """The same solid within tol (mm): same volume and box, and their common part is all of either."""
    if a is None or b is None or a.isNull() or b.isNull():
        return False
    va, vb = a.Volume, b.Volume
    scale = max(abs(va), abs(vb), 1.0)
    if abs(va - vb) > 1e-4 * scale:
        return False
    ba, bb = a.BoundBox, b.BoundBox
    if any(abs(x - y) > tol for x, y in zip((ba.XMin, ba.YMin, ba.ZMin, ba.XMax, ba.YMax, ba.ZMax),
                                            (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))):
        return False
    try:
        return abs(a.common(b).Volume - va) <= 1e-4 * scale
    except Exception:
        return False


def _placement_of(model, obj, at_zero):
    """Where a part drawn at zero has to go to be this board, or None when no placement makes it (a mirror)."""
    world = _world(model, obj)
    tries = []
    for get in (lambda: model.board(obj).placed_definition[1], lambda: obj.getGlobalPlacement(),
                lambda: obj.Placement, lambda: model.board(obj).definition.getGlobalPlacement()):
        try:
            tries.append(get())
        except Exception:
            pass
    for pl in tries:
        placed = at_zero.copy()
        placed.Placement = pl.multiply(placed.Placement)
        if _same_solid(placed, world):
            return pl
    return None


def _at_zero(body):
    """A Body's solid where its part file draws it: at zero (A47). Exactly, when the solid sits at the Body's
    placement (the usual case), so moving a board doesn't change its part's fingerprint."""
    shape = body.Shape.copy()
    if shape.Placement.isSame(body.Placement, 1e-12):
        shape.Placement = App.Placement()
    else:
        shape.Placement = body.Placement.inverse().multiply(shape.Placement)
    return shape


def _local_fingerprint(body):
    """The Body's solid in its own coordinates, rounded: moving or turning the board leaves it the same (a B-Rep
    fingerprint doesn't, since FreeCAD bakes a turned board's placement into the solid's parts)."""
    return _fingerprint_in(body.Shape, body.Placement)


def _fingerprint_in(shape, frame):
    """A solid's fingerprint in the coordinates of `frame` (a placement), rounded."""
    back = frame.inverse()
    points = sorted(tuple(round(c, 5) + 0.0 for c in back.multVec(v.Point)) for v in shape.Vertexes)
    data = (round(shape.Volume, 4), round(shape.Area, 4), len(shape.Faces), len(shape.Edges),
            tuple(sorted(f.Surface.__class__.__name__ for f in shape.Faces)), tuple(points))
    return hashlib.sha1(repr(data).encode()).hexdigest()


def _pl_key(pl):
    return tuple(round(v, 6) for v in (*pl.Base, *pl.Rotation.Q))


def _board_frame(model, obj):
    """A board's place in the world, for comparing its solid without world position."""
    try:
        pl = model.board(obj).placed_definition[1]
    except Exception:
        pl = None
    return pl if pl is not None else obj.getGlobalPlacement()


def _unit_frame(model, unit):
    """The placement a unit's cached links are relative to: a row's first board's Placement (what _row divides
    by), else the first board's _board_frame."""
    obj = unit["boards"][0][1]
    if unit.get("row"):
        return getattr(obj, "Placement", App.Placement())
    return _board_frame(model, obj)


def signature(model, units, shares):
    """{key: (what decides the part file's bytes, what decides where its boards go)}, cheap to compare."""
    from board_kinds import outside_tip
    sig = {}
    for key, unit in units.items():
        if unit["group"] is not None:            # every board where it sits in the group: moving one inside it
            frame = _frame(model, unit)          # changes the file, moving the whole group doesn't
            part = (unit["label"], bool(unit.get("plain")), tuple((b.Name, b.Label) for b in unit["bodies"]),
                    tuple((bid, obj.Label, _fingerprint_in(_world(model, obj), frame), _hidden(obj))
                          for bid, obj in unit["boards"]))
        elif unit["bodies"] and not unit.get("plain"):
            # A board edited from outside isn't its Body alone, so the file holds a plain solid until that's undone.
            edited = tuple(bid for bid, obj in unit["boards"] if outside_tip(obj) is not None)
            part = (unit["label"], edited, tuple((b.Name, b.Label, _local_fingerprint(b)) for b in unit["bodies"]))
        elif unit.get("row"):                    # each copy in its own frame: moving or spacing the row keeps the file
            part = (unit["label"], tuple((bid, obj.Label,
                                          _fingerprint_in(_world(model, obj), getattr(obj, "Placement", App.Placement())))
                                         for bid, obj in unit["boards"]))
        else:                                    # plain solids and mirrors: relative to the board's own frame
            frame = _frame(model, unit)
            part = (unit["label"], tuple((bid, obj.Label, _fingerprint_in(_world(model, obj), frame))
                                         for bid, obj in unit["boards"]))
        where = tuple((bid, _pl_key(_board_frame(model, obj)), _pl_key(getattr(obj, "Placement", App.Placement())))
                      for bid, obj in unit["boards"])
        sig[key] = ((part, json.dumps(shares[key], sort_keys=True)), where)
    return sig


def _frame(model, unit):
    """A group's place in the world: its first board's (a move or turn of the group moves each board, not the
    group's own placement), so the boards keep their places relative to it."""
    return _board_frame(model, unit["boards"][0][1])


def _replace(model, unit, placed, frame=None):
    """Where each board goes now, for a part file that hasn't changed (`placed`: the last answer; `frame`: the
    unit's place when it was written), or None when the part file has to be written again."""
    target = placed[0][2]
    if unit["group"] is not None:
        if frame is None or len(placed) != 1:
            return None
        moved = _frame(model, unit).multiply(frame.inverse())      # the whole group moved: its one Link moves with it
        return [(placed[0][0], moved.multiply(placed[0][1]), target)]
    if unit.get("row") and target != "Part" and len(placed) == len(unit["boards"]):
        if frame is None:
            return None
        solid_pl = frame.inverse().multiply(placed[0][1])
        return [(bid, getattr(obj, "Placement", App.Placement()).multiply(solid_pl), target)
                for bid, obj in unit["boards"]]
    if not unit["bodies"] or unit.get("plain"):
        if frame is None or len(placed) != 1 or len(unit["boards"]) != 1:
            return None
        moved = _frame(model, unit).multiply(frame.inverse())
        return [(placed[0][0], moved.multiply(placed[0][1]), target)]
    at_zero = _at_zero(unit["bodies"][0])
    out = []
    for bid, obj in unit["boards"]:
        pl = _placement_of(model, obj, at_zero)
        if pl is None:
            return None
        out.append((bid, pl, target))
    return out


# ---------------- writing ----------------
def _outside_names(obj, keep):
    """Object names an expression on obj reads that aren't in `keep` (or that read a placement)."""
    out = []
    for prop, expr in getattr(obj, "ExpressionEngine", []) or []:
        names = set(_NAME_REF.findall(expr.replace("<<", "").replace(">>", "")))
        if ".Placement" in expr or any(n not in keep for n in names if n not in ("href", "hiddenref")):
            out.append(prop)
    return out


def _copy_bodies(doc, bodies):
    """Copy each Body with its own features into doc, drawn at zero. Anything the copy dragged in that isn't the
    Body's own (the face another board was pulled off, H506) is let go: attachments to it are switched off (the
    placement stays) and it's removed. Expressions that read outside the copies, or a placement, become their
    value. Returns the copied Bodies."""
    copies = []
    for body in bodies:
        before = {o.Name for o in doc.Objects}
        cp = doc.copyObject(body, True)
        own = {cp.Name} | {o.Name for o in cp.Group}
        origin = getattr(cp, "Origin", None)
        if origin is not None:
            own |= {origin.Name} | {o.Name for o in origin.OutList}
        new = [o for o in doc.Objects if o.Name not in before]
        stray = [o for o in new if o.Name not in own]
        for o in new:
            if o.Name in own and getattr(o, "AttachmentSupport", None):
                if any(ref[0].Name not in own for ref in o.AttachmentSupport):
                    pl = o.Placement
                    o.MapMode = "Deactivated"
                    o.AttachmentSupport = None
                    o.Placement = pl
        for o in new:
            if o.Name in own:
                for prop in _outside_names(o, own):
                    o.setExpression(prop, None)
        for name in [o.Name for o in sorted(stray, key=lambda x: len(x.InListRecursive))]:
            if doc.getObject(name) is not None:        # removing one can take others that hung off it
                doc.removeObject(name)
        cp.Placement = App.Placement()          # A47: the part sits at zero; the Assembly's Link holds its place
        cp.Visibility = True                    # (a component's definition is hidden in the model)
        copies.append(cp)
    doc.recompute()
    return copies


def _part_doc(unit, model, stem):
    """A new document holding one part. Returns (doc, [(bid, placement, target object name)])."""
    doc = App.newDocument("NapkinPart", stem, True)
    try:
        if unit.get("row"):
            placed = _row(doc, unit, model, stem)
        else:
            placed = _parametric(doc, unit, model, stem) if unit["bodies"] and not unit.get("plain") else None
        if placed is None:
            placed = _plain(doc, unit, model, stem)
        return doc, placed
    except BaseException:
        App.closeDocument(doc.Name)
        raise


def _parametric(doc, unit, model, stem):
    """Copies of the Bodies, each board placed by a Link; None when the copies can't reproduce every board."""
    copies = _copy_bodies(doc, unit["bodies"])
    if unit["group"] is not None:
        # A group made as one component: its boards keep their places relative to the group's first board.
        first_pl = unit["bodies"][0].getGlobalPlacement()
        for cp, body in zip(copies, unit["bodies"]):
            cp.Placement = first_pl.inverse().multiply(body.getGlobalPlacement())
        doc.recompute()
        boards = {model.board(obj).definition.Name: obj for _, obj in unit["boards"]}
        if len(copies) != len(unit["boards"]) or not all(
                _same_solid(_shape_placed(cp, first_pl), _world(model, boards.get(body.Name)))
                for cp, body in zip(copies, unit["bodies"]) if boards.get(body.Name) is not None):
            return None
        part = doc.addObject("App::Part", "Component")
        part.Label = stem
        for cp, body in zip(copies, unit["bodies"]):
            part.addObject(cp)
            cp.Visibility = not _hidden(boards.get(body.Name))
        return [(unit["boards"][0][0], first_pl, part.Name)]
    cp = copies[0]
    cp.Label = unit["label"]
    if not cp.Shape.isValid():
        return None
    placed = []
    for bid, obj in unit["boards"]:
        pl = _placement_of(model, obj, cp.Shape)
        if pl is None:
            return None
        placed.append((bid, pl, cp.Name))
    return placed


def _row(doc, unit, model, stem):
    """A row's board as one solid at zero, each of the row's boards placed by its own Link; None when the boards
    differ (one cut through, say) and no one solid makes them all."""
    first = unit["boards"][0][1]
    shape = _world(model, first).copy()
    shape.Placement = first.Placement.inverse().multiply(shape.Placement)
    solid = doc.addObject("Part::Feature", "Board")
    solid.Shape = shape
    solid.Label = stem
    doc.recompute()
    placed = []
    for bid, obj in unit["boards"]:
        pl = obj.Placement.multiply(solid.Placement)      # a Link sets its object's placement, not adds to it
        if not _same_solid(_linked(solid, pl), _world(model, obj)):
            doc.removeObject(solid.Name)
            return None
        placed.append((bid, pl, solid.Name))
    return placed


def _plain(doc, unit, model, stem):
    """The boards' world shapes as plain solids in one App::Part, the file's origin at the first board's box
    corner: for a shape no placed copy of a Body reproduces (a mirror)."""
    for name in [o.Name for o in doc.Objects]:
        if doc.getObject(name) is not None:
            doc.removeObject(name)
    bb = _world(model, unit["boards"][0][1]).BoundBox
    at = App.Placement(App.Vector(bb.XMin, bb.YMin, bb.ZMin), App.Rotation())
    part = doc.addObject("App::Part", "Part")
    part.Label = stem
    for bid, obj in unit["boards"]:
        solid = doc.addObject("Part::Feature", "Solid")
        shape = _world(model, obj).copy()
        shape.Placement = at.inverse().multiply(shape.Placement)
        solid.Shape = shape
        solid.Label = obj.Label
        part.addObject(solid)
        solid.Visibility = not _hidden(obj)
    doc.recompute()
    return [(unit["boards"][0][0], at, part.Name)]


def _linked(obj, pl):
    """obj's solid as an App::Link with placement pl shows it: pl in place of obj's own placement."""
    s = obj.Shape.copy()
    s.Placement = pl.multiply(obj.Placement.inverse()).multiply(s.Placement)
    return s


def _shape_placed(obj, pl):
    s = obj.Shape.copy()
    s.Placement = pl.multiply(s.Placement)
    return s


def _save(doc, path):
    from session import no_backups
    with no_backups():
        doc.saveAs(path)
    if not os.path.isfile(path) or os.path.getsize(path) == 0:     # FreeCAD can fail on a full disk without a word
        raise OSError(f"{os.path.basename(path)} came out empty (is the disk full?)")


def _save_part(doc, path, share, session):
    """Save a part file as a Napkin model that opens in plain Napkin (A65): its journal, with the undo floor at its
    end and the file itself as the floor's copy, since its actions replay only as part of the project."""
    from journal_file import FILE_FORMAT, FORMAT_KEY
    from session import JOURNAL_FORMAT, finalize_fcstd, sha256_bytes, write_meta_journal
    doc.Meta = {FORMAT_KEY: str(FILE_FORMAT), "NapkinRev": str(session.rev),
                **({"NapkinUnits": session.units} if session.units else {})}
    _save(doc, path)
    with open(path, "rb") as f:
        floor = f.read()
    journal = {"format": JOURNAL_FORMAT, "rev": session.rev, "ops": [op for op, _ in share],
               "status": [status for _, status in share], "floor": len(share), "in_freecad": [],
               "reserved_ids": sorted(session.ids.reserved), "id_owners": {},
               "floor_copy": {"sha256": sha256_bytes(floor), "ops": len(share)}}
    write_meta_journal(path, journal, update_sha=False)
    finalize_fcstd(path, floor_bytes=floor)


def write_project(session):
    """Write the project's part files and its Assembly from the session's model. Returns a note for the window:
    {"written": [...], "removed": [...], "set_aside": [...], "ms": ...}. Raises on a failure: the model itself is
    already saved, and the next save writes the project files again."""
    import JointObject
    folder = project_folder(session.path)
    if folder is None:
        return None
    t0 = time.perf_counter()
    model = session.model
    name = os.path.basename(folder)
    when = time.strftime("%Y-%m-%d %H.%M.%S")
    _check_folders(folder)
    manifest = _read_manifest(folder)
    files = manifest["files"]
    known = _renamed_assemblies(folder, files)
    units = plan(model)
    record, shares = split(units, session._journal(session.rev))
    sig = {key: (_sig_hash(part), _sig_hash(where)) for key, (part, where) in signature(model, units, shares).items()}
    real_path = os.path.realpath(session.path)
    model_sha = _sha(session.path) if os.path.isfile(session.path) else None
    worker_ver = _worker_version()
    last = _SIG_CACHE.get(real_path)
    if last is None:
        last = _state_to_cache(manifest.get("state"), model_sha, getattr(session, "opened_sha", None), worker_ver)
    state_changed = False
    taken = set()
    stems = {key: file_stem(unit["label"], taken) for key, unit in sorted(units.items())}
    wanted = {f"{PARTS}/{stems[key]}.FCStd": key for key in units}
    assembly_rel = name + ".FCStd"
    note = {"written": [], "removed": [], "set_aside": []}
    os.makedirs(os.path.join(folder, PARTS), exist_ok=True)
    active = App.ActiveDocument
    # Documents another window has open (a part file in plain Napkin, A65): linked to, never closed here
    already = {os.path.realpath(d.FileName): d for d in App.listDocuments().values() if d.FileName}
    opened = []
    docs = {}

    def take(rel):
        """Before writing rel: a file there Napkin didn't write (or that changed since) goes aside; Napkin's own
        under another case of the name (a board renamed Leg to leg) goes, so a Mac's disk keeps the new name."""
        sub, base = os.path.split(rel)
        here = os.path.join(folder, sub)
        for f in (os.listdir(here) if os.path.isdir(here) else []):
            if f.lower() != base.lower():
                continue
            frel = f"{sub}/{f}" if sub else f
            path = os.path.join(here, f)
            if os.path.isfile(path) and _ours(files, frel, path, known):
                if frel != rel:
                    os.remove(path)
                    files.pop(frel, None)
                    note["removed"].append(frel)
            else:
                note["set_aside"].append(_set_aside(folder, frel, when))
                files.pop(frel, None)

    def part_doc(rel):
        path = os.path.realpath(os.path.join(folder, rel))
        if rel in docs:
            return docs[rel]
        doc = already.get(path)
        if doc is None:
            doc = App.openDocument(path, True)
            opened.append(doc)
        docs[rel] = doc
        return doc

    staging = None
    done = False
    try:
        placements = {}
        for rel, key in sorted(wanted.items()):            # first, which part files have to be written
            path = os.path.join(folder, rel)
            placed, before = last.get("placed:" + key), last.get(key)
            same_file = (placed is not None and before is not None and before[0] == sig[key][0]
                         and last.get("stem:" + key) == rel and os.path.isfile(path) and files.get(rel) == _sha(path))
            if same_file and before[1] != sig[key][1]:      # the boards moved: where do they go now?
                placed = _replace(model, units[key], placed, last.get("frame:" + key))
                same_file = placed is not None
            if not same_file:
                doc, placed = _part_doc(units[key], model, stems[key])
                opened.append(doc)
                docs[rel] = doc
                take(rel)
                _save_part(doc, path, shares[key], session)
                files[rel] = _sha(path)
                note["written"].append(rel)
            placements[key] = placed
        links = []
        for rel, key in sorted(wanted.items()):
            hidden = {bid for bid, obj in units[key]["boards"] if _hidden(obj)}
            if units[key]["group"] is not None:     # one Link for the group: hidden only when all of it is (each
                hidden = {placements[key][0][0]} if len(hidden) == len(units[key]["boards"]) else set()   # hidden
            links += [(bid, units[key]["label"], pl, rel, target, bid in hidden)      # board is hidden in its file)
                      for bid, pl, target in placements[key]]
        wanted_lower = {rel.lower() for rel in wanted}
        # parts the model no longer has, and files dropped into parts/ by hand (set aside, so the window's notice holds)
        for rel in sorted((set(files) | set(_project_files_on_disk(folder))) - set(wanted) - {assembly_rel}):
            path = os.path.join(folder, rel)
            if rel.lower() not in wanted_lower and os.path.lexists(path):
                if os.path.isfile(path) and _ours(files, rel, path, known):
                    os.remove(path)
                    note["removed"].append(rel)
                else:
                    note["set_aside"].append(_set_aside(folder, rel, when))
            files.pop(rel, None)
        record["units"] = session.units
        if session.hyphens is not None:
            record["hyphens"] = session.hyphens
        record["parts"] = {rel: [op["id"] for op, _ in shares[key]] for rel, key in sorted(wanted.items())}
        record_text = json.dumps(record, sort_keys=True, separators=(",", ":"))
        asm_sig = (tuple(sorted(wanted)), tuple((bid, label, _pl_key(pl), rel, target, hide)
                                                for bid, label, pl, rel, target, hide in links))
        asm_no_pl = (tuple(sorted(wanted)), tuple((bid, label, rel, target, hide)
                                                  for bid, label, pl, rel, target, hide in links))
        last_asm = last.get("assembly")
        last_no_pl = (
            (last_asm[0], tuple((item[0], item[1], item[3], item[4], item[5]) for item in last_asm[1]))
            if isinstance(last_asm, tuple) and len(last_asm) == 2 and all(len(item) == 6 for item in last_asm[1])
            else None
        )
        asm_path = os.path.join(folder, assembly_rel)
        meta = dict(record, rev=session.rev)
        asm_ok = os.path.isfile(asm_path) and files.get(assembly_rel) == _sha(asm_path)
        same_links = (last_asm == asm_sig and asm_ok)
        only_placements = (not same_links and asm_ok and not note["written"] and last_no_pl == asm_no_pl)
        updated_in_place = False
        if same_links and last.get("record") != record_text:    # only the history changed: no part file is opened
            from session import write_meta_journal
            fd, staging = tempfile.mkstemp(dir=folder, suffix=".saving.FCStd")
            os.close(fd)
            shutil.copyfile(asm_path, staging)
            write_meta_journal(staging, meta, key=PROJECT_META)
            os.replace(staging, asm_path)
            staging = None
            files[assembly_rel] = _sha(asm_path)
            note["written"].append(assembly_rel)
        elif only_placements:                                   # only placements moved: update the Assembly in place
            fd, staging = tempfile.mkstemp(dir=folder, suffix=".saving.FCStd")
            os.close(fd)
            shutil.copyfile(asm_path, staging)
            by_bid = {bid: pl for bid, label, pl, rel, target, hide in links}
            if _update_assembly_placements(staging, by_bid, meta):
                os.replace(staging, asm_path)
                staging = None
                files[assembly_rel] = _sha(asm_path)
                note["written"].append(assembly_rel)
                updated_in_place = True
            else:
                os.remove(staging)
                staging = None
        if not same_links and not updated_in_place:
            doc = App.newDocument("NapkinAssembly", name, True)
            opened.append(doc)
            # Keep relative links without ever claiming an existing file.
            fd, staging = tempfile.mkstemp(dir=folder, suffix=".saving.FCStd")
            os.close(fd)
            _save(doc, staging)                  # FreeCAD links across files only from a saved document
            assembly = doc.addObject("Assembly::AssemblyObject", "Assembly")
            assembly.Label = name
            joints = assembly.newObject("Assembly::JointGroup", "Joints")
            for bid, label, pl, rel, target, hide in links:
                obj = part_doc(rel).getObject(target)
                if obj is None:
                    raise OSError(f"{rel} has no {target} to link")
                link = assembly.newObject("App::Link", "Part")
                link.LinkedObject = obj
                link.Label = label
                link.Placement = pl
                link.Visibility = not hide
                link.addProperty("App::PropertyString", "NapkinBoard", "Napkin", "The board in Napkin's model this places")
                link.NapkinBoard = bid
                ground = joints.newObject("App::FeaturePython", "Ground")
                JointObject.GroundedJoint(ground, link)
                ground.Label = f"{link.Label} stays put"
            doc.recompute()
            from journal_file import FILE_FORMAT, FORMAT_KEY
            from session import finalize_fcstd, no_backups
            doc.Meta = {FORMAT_KEY: str(FILE_FORMAT), PROJECT_META: json.dumps(meta, separators=(",", ":"))}
            with no_backups():
                doc.save()
            finalize_fcstd(staging)
            take(assembly_rel)
            os.replace(staging, asm_path)
            staging = None
            files[assembly_rel] = _sha(asm_path)
            note["written"].append(assembly_rel)
        done = True
    finally:
        try:                                     # what was written is Napkin's, even when a later step failed
            if done and model_sha and worker_ver:
                frames = {key: _unit_frame(model, unit) for key, unit in units.items()
                          if unit["group"] is not None or unit.get("row") or not unit["bodies"] or unit.get("plain")}
                new_state = _cache_to_state(model_sha, worker_ver, sig, wanted, placements, frames, asm_sig, record_text)
                if manifest.get("state") != new_state:
                    manifest["state"] = new_state
                    state_changed = True
            if note["written"] or note["removed"] or note["set_aside"] or state_changed or not os.path.isfile(os.path.join(folder, PROJECT_DIR, MANIFEST)):
                _write_manifest(folder, manifest)
        except OSError as e:
            print(f"WORKER project manifest not written: {e}", flush=True)
        for doc in opened:
            try:
                if doc.Name in App.listDocuments():
                    App.closeDocument(doc.Name)
            except Exception:
                pass
        try:
            if active is not None and active.Name in App.listDocuments():
                App.setActiveDocument(active.Name)
        except Exception:
            pass
        if staging and os.path.exists(staging):
            os.remove(staging)
    if done:
        frames = {key: _unit_frame(model, unit) for key, unit in units.items()
                  if unit["group"] is not None or unit.get("row") or not unit["bodies"] or unit.get("plain")}
        cache = dict(sig, assembly=asm_sig, record=record_text)
        cache.update({"stem:" + key: rel for rel, key in wanted.items()})
        cache.update({"placed:" + key: placed for key, placed in placements.items()})
        cache.update({"frame:" + key: fr for key, fr in frames.items()})
        _SIG_CACHE[real_path] = cache
    note["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return note


def needs_write(session):
    """True for a project whose part files and Assembly don't match the model on disk (e.g. a kill during the
    pause, or a project written before files.json kept its state). False for a plain model or an unsaved one."""
    folder = project_folder(session.path)
    if folder is None or not os.path.isfile(session.path):
        return False
    state = _read_manifest(folder).get("state")
    if not isinstance(state, dict):
        return True
    return state.get("model_sha") != _sha(session.path) or state.get("worker") != _worker_version()


def forget(model_path):
    """A closed project's cache, so a reopen writes every file again."""
    _SIG_CACHE.pop(os.path.realpath(model_path or ""), None)
