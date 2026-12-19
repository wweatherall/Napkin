"""Napkin Assembly's project folder (A62, A64): every independent part written as its own FreeCAD file,
joined in a FreeCAD Assembly, after each save of the project's model.

A project is a folder:
  <Name>.FCStd          the Assembly: Assembly::AssemblyObject, one App::Link per placed part, each part grounded
  parts/<Part>.FCStd    one part each: a copy of the board's own PartDesign::Body, drawn at zero (A47)
  .napkin/<Name>.FCStd  the model Napkin works on: a normal Napkin model with its journal (A44), so every tool, the
                        history and undo work as they do in Napkin
  .napkin/files.json    what Napkin last wrote (sha256 of each file), to notice a change made outside Napkin

First build (docs/probes/2026-12-17-assembly-mode-probe.md, "First build"): the part files and the Assembly are
written from the model; Napkin doesn't read them back. A file changed outside Napkin is never overwritten: it moves to
.napkin/set aside/ and the window says so. A board's ties to other boards (T334) are kept as their values in its
part file (a cross-file expression is a later job), and so is any expression that reads where a board sits.

Each part file is a normal Napkin model with its own history (T410 job 2, the probe's option B): the project's
actions that built it, moved into the part's own frame (part_history.py), replayed by the part's own Session, which
the worker keeps between saves (one per part file: a project is a set of sessions). A part kept only when its
Session builds the same solid as the model's board; otherwise (a group, a row, a mirror, an action part_history
can't move yet) it is written as before, a copy of the board's features, and the window's note says why. The
Assembly keeps its own record in its Meta (`NapkinProject`): which file places which board where, the ties between
parts, and which of the project's actions each part file holds.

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

import FreeCAD as App

PROJECT_DIR = ".napkin"
MANIFEST = "files.json"
PARTS = "parts"
SET_ASIDE = "set aside"
MAX_STEM_BYTES = 200    # room under a disk's 255-byte names for " 99" and ".saving.FCStd"
_UNSAFE = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')     # what a Mac or Windows disk won't take in a name
_NAME_REF = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*)\s*\.")
_SIG_CACHE = {}         # model path -> {unit key: signature last written}, so an unchanged part isn't rewritten
_LIVE = {}              # model path -> {unit key: the part file's own Session} (T410 job 2): kept between saves
PROJECT_FORMAT = "napkin-project/0.1"
ASSEMBLY_ACTIONS = {"move", "rotate", "make_component", "hide"}   # the Assembly's share of the project's actions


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
    stem = stem[:80]
    while len(stem.encode("utf-8")) > MAX_STEM_BYTES:      # a disk caps a name in bytes (255), with ".saving.FCStd"
        stem = stem[:-1]
    stem = stem.rstrip(" .") or "Part"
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


def _read_manifest(folder):
    try:
        with open(os.path.join(folder, PROJECT_DIR, MANIFEST)) as f:
            data = json.load(f)
        files = data.get("files") if isinstance(data, dict) else None
        # Only direct project outputs can ever be removed or moved by cleanup.
        if isinstance(files, dict):
            return {"files": {rel: sha for rel, sha in files.items()
                              if re.fullmatch(r"(?:parts/)?[^/\x00]+[.]FCStd", rel)
                              and isinstance(sha, str) and re.fullmatch("[0-9a-f]{64}", sha)}}
        return {"files": {}}
    except (OSError, ValueError):
        return {"files": {}}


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
        out += [f"{PARTS}/{f}" for f in sorted(os.listdir(parts)) if f.endswith(".FCStd") and not f.endswith(".saving.FCStd")]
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


PART_TOLERANCE_MM3 = 0.5     # a part's own history must rebuild the board to within this much material, either way


def _same_part(a, b):
    """The same solid to within PART_TOLERANCE_MM3 of material either way, however big it is: a part rebuilt from its
    own history must lose no hole and gain no stray cut (_same_solid's relative tolerance lets a pin hole through
    on a full sheet)."""
    if a is None or b is None or a.isNull() or b.isNull():
        return False
    try:
        return (a.cut(b).Volume <= PART_TOLERANCE_MM3 and b.cut(a).Volume <= PART_TOLERANCE_MM3
                and abs(a.Volume - b.Volume) <= PART_TOLERANCE_MM3)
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


def signature(model, units):
    """{key: (what decides the part file's bytes, what decides where its boards go)}, cheap to compare."""
    from export import shape_fingerprint
    sig = {}
    for key, unit in units.items():
        if unit["group"] is not None:            # every board where it sits in the group: moving one inside it
            frame = _frame(model, unit)          # changes the file, moving the whole group doesn't
            part = (unit["label"], bool(unit.get("plain")), tuple((b.Name, b.Label) for b in unit["bodies"]),
                    tuple((bid, obj.Label, _fingerprint_in(_world(model, obj), frame), _hidden(obj))
                          for bid, obj in unit["boards"]))
        elif unit["bodies"] and not unit.get("plain"):
            part = (unit["label"], tuple((b.Name, b.Label, _local_fingerprint(b), getattr(b, "SSMaterial", ""),
                                          tuple(getattr(b, "SSGrain", None) or ()), _made_by(b))
                                         for b in unit["bodies"]))
        else:                                    # plain solids are written where the boards are
            part = (unit["label"], tuple((bid, obj.Label, shape_fingerprint(_world(model, obj)))
                                         for bid, obj in unit["boards"]))
        where = tuple((bid, shape_fingerprint(_world(model, obj)), _pl_key(getattr(obj, "Placement", App.Placement())))
                      for bid, obj in unit["boards"])
        sig[key] = (part, where)
    return sig


def _made_by(body):
    """The actions that made a Body's features: a step undone and done again the same is a new action, so the part
    file's own history changes though its solid doesn't."""
    import part_history
    return tuple(sorted(part_history._feature_ops(body)))


def _frame(model, unit):
    """A group's place in the world: its first board's (a move or turn of the group moves each board, not the
    group's own placement), so the boards keep their places relative to it."""
    obj = unit["boards"][0][1]
    try:
        pl = model.board(obj).placed_definition[1]
    except Exception:
        pl = None
    return pl if pl is not None else obj.getGlobalPlacement()


def _replace(model, unit, placed, frame=None):
    """Where each board goes now, for a part file that hasn't changed (`placed`: the last answer; `frame`: the
    group's place when it was written), or None when the part file has to be written again."""
    target = placed[0][2]
    if unit["group"] is not None:
        if frame is None or len(placed) != 1:
            return None
        moved = _frame(model, unit).multiply(frame.inverse())      # the whole group moved: its one Link moves with it
        return [(placed[0][0], moved.multiply(placed[0][1]), target)]
    if not unit["bodies"] or unit.get("plain"):
        return None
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
    sig = signature(model, units)
    last = _SIG_CACHE.get(os.path.realpath(session.path), {})
    taken = set()
    stems = {key: file_stem(unit["label"], taken) for key, unit in sorted(units.items())}
    wanted = {f"{PARTS}/{stems[key]}.FCStd": key for key in units}
    assembly_rel = name + ".FCStd"
    note = {"written": [], "removed": [], "set_aside": [], "no_history": {}}
    history = {}                                    # part file -> the project's actions it holds, in order
    lives = _LIVE.setdefault(os.path.realpath(session.path), {})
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
                placed, why, live = _history_part(session, units[key], path, lives.get(key))
                if live is not None:
                    lives[key] = live
                else:
                    _close(lives.pop(key, None))
                if placed is not None:
                    take(rel)
                    live.file_sig = live.disk_sig()     # what's left there is Napkin's own (take set the rest aside)
                    live.save()
                    files[rel] = live.file_sha
                    history[rel] = [op["id"] for op in live_ops(live)]
                else:
                    doc, placed = _part_doc(units[key], model, stems[key])
                    opened.append(doc)
                    docs[rel] = doc
                    take(rel)
                    _save(doc, path)
                    files[rel] = _sha(path)
                    note["no_history"][rel] = why
                note["written"].append(rel)
            elif key in lives:
                history[rel] = [op["id"] for op in live_ops(lives[key])]
            elif rel in last.get("history", {}):
                history[rel] = last["history"][rel]
            placements[key] = placed
        links = []
        for rel, key in sorted(wanted.items()):
            hidden = {bid for bid, obj in units[key]["boards"] if _hidden(obj)}
            if units[key]["group"] is not None:     # one Link for the group: hidden only when all of it is (each
                hidden = {placements[key][0][0]} if len(hidden) == len(units[key]["boards"]) else set()   # hidden
            names = {} if units[key]["group"] is not None else {bid: obj.Label for bid, obj in units[key]["boards"]}
            links += [(bid, names.get(bid) or units[key]["label"], pl, rel, target, bid in hidden)   # board is hidden
                      for bid, pl, target in placements[key]]                                         # in its file)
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
        for key in [k for k in lives if k not in units]:     # a part the model no longer has: its session goes
            _close(lives.pop(key))
        record = _project_record(session, links, history)
        asm_sig = (tuple(sorted(wanted)), tuple((bid, label, _pl_key(pl), rel, target, hide)
                                                for bid, label, pl, rel, target, hide in links),
                   json.dumps(record, sort_keys=True))
        asm_path = os.path.join(folder, assembly_rel)
        if (last.get("assembly") != asm_sig or not os.path.isfile(asm_path)
                or files.get(assembly_rel) != _sha(asm_path)):
            doc = App.newDocument("NapkinAssembly", name, True)
            opened.append(doc)
            # Keep relative links without ever claiming an existing file.
            fd, staging = tempfile.mkstemp(dir=folder, suffix=".saving.FCStd")
            os.close(fd)
            _save(doc, staging)                  # FreeCAD links across files only from a saved document
            doc.Meta = dict(doc.Meta, NapkinProject=json.dumps(record, separators=(",", ":"), sort_keys=True))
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
            from session import no_backups
            with no_backups():
                doc.save()
            take(assembly_rel)
            os.replace(staging, asm_path)
            staging = None
            files[assembly_rel] = _sha(asm_path)
            note["written"].append(assembly_rel)
        done = True
    finally:
        try:                                     # what was written is Napkin's, even when a later step failed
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
        cache = dict(sig, assembly=asm_sig, history=history)
        cache.update({"stem:" + key: rel for rel, key in wanted.items()})
        cache.update({"placed:" + key: placed for key, placed in placements.items()})
        cache.update({"frame:" + key: _frame(model, unit) for key, unit in units.items() if unit["group"] is not None})
        _SIG_CACHE[os.path.realpath(session.path)] = cache
    note["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return note


def forget(model_path):
    """A closed project's cache, so a reopen writes every file again, and its part files' sessions."""
    _SIG_CACHE.pop(os.path.realpath(model_path or ""), None)
    for live in _LIVE.pop(os.path.realpath(model_path or ""), {}).values():
        _close(live)


def _close(live):
    """Close a part file's session, even one whose document was closed under it."""
    if live is None:
        return
    if not _alive(live):
        live.doc = None
    try:
        live.close()
    except Exception:
        pass


def _alive(live):
    try:
        return live.doc is not None and live.doc.Name in App.listDocuments()
    except Exception:
        return False


def live_documents():
    """The names of the documents the part files' sessions hold (FreeCAD documents Napkin keeps open)."""
    return {live.doc.Name for lives in _LIVE.values() for live in lives.values() if _alive(live)}


def live_ops(live):
    """The actions a part file's own session holds (its history), in order."""
    return [e["op"] for e in live.applied if e["status"] == "ok"]


def _history_part(session, unit, path, live):
    """Write a part from its own history (T410 job 2): (placed, None, its Session) when the part's own actions,
    replayed by its Session, make every board the same solid as in the model; else (None, why, None) and the part is
    written as before. `live`: the Session kept from the last save, or None. See part_history.py."""
    import part_history
    from session import Session
    model = session.model
    definition = unit["bodies"][0] if len(unit.get("bodies") or []) == 1 else None
    if definition is None or unit.get("group") is not None or unit.get("row") or unit.get("plain"):
        _close(live)
        return None, "a group, a row, a mirror or a plain solid keeps its features as they are (a later job)", None
    at_zero = _at_zero(definition)
    poses = {bid: _placement_of(model, obj, at_zero) for bid, obj in unit["boards"]}
    try:
        ops, primary, why = part_history.derive(model, session.applied, unit, poses)
    except Exception as e:                       # never a reason the project can't be written: as before
        ops, primary, why = None, None, f"its history couldn't be worked out ({type(e).__name__}: {e})"
    if ops is None:
        _close(live)
        return None, why, None
    path = os.path.abspath(path)
    if live is not None and not _alive(live):        # its document was closed under it: start again from the history
        live = None
    if live is not None and live.path != path:      # renamed: the session saves under the new name
        _close(live)
        live = None
    try:
        if live is None:
            live = Session(path, fresh=True)
        _replay(live, ops, model)
        bad = [e for e in live.applied if e["status"] != "ok"]
        if bad:
            raise ValueError(f"{bad[0]['type']} {bad[0]['id']} doesn't replay in the part: {bad[0].get('message')}")
        body = live.model.bodies().get(primary)
        if body is None or body.TypeId != "PartDesign::Body":
            raise ValueError("the part's board isn't a Body")
        if not body.Placement.isIdentity(1e-9):
            raise ValueError("the part's board doesn't sit at zero")
        if not _same_part(body.Shape, at_zero):
            raise ValueError("its history doesn't make the same solid as the model's board")
        for prop in ("SSMaterial", "SSGrain"):      # paint or grain changed through a copy since gone: not followed
            if str(getattr(body, prop, "")) != str(getattr(definition, prop, "")):
                raise ValueError(f"its history doesn't give the board's {'wood' if prop == 'SSMaterial' else 'grain'}")
        placed = [(bid, poses[bid], body.Name) for bid, _ in unit["boards"]]
        return placed, None, live
    except Exception as e:
        _close(live)
        return None, str(e) or type(e).__name__, None


def _jsonable(value):
    try:
        json.dumps(value, allow_nan=False)
        return True
    except (TypeError, ValueError):
        return False


def _object_key(obj):
    """What names an object across documents: the drawing (RectId), the action that made it (SSOp) or its board
    (BodyId), with its kind; object Names differ between the model and a part file."""
    for prop in ("RectId", "SSOp", "BodyId"):
        value = getattr(obj, prop, "")
        if value:
            return prop, value, obj.TypeId
    return None


def _replay(live, ops, model):
    """Bring a part's session to `ops`. A property edit names its object by the model document's Name: it's
    renamed to the part document's object with the same key (_object_key), worked out once per action and object (kept
    on the session with the key, so an earlier action put in before it can't leave a stale name) after replaying
    the actions before it, so later saves compare the same op."""
    names = live.__dict__.setdefault("napkin_object_names", {})
    out = []
    for op in ops:
        if op["type"] == "property_edit" and op.get("object"):
            src = model.doc.getObject(op["object"])
            key = _object_key(src) if src is not None else None
            if key is None:
                raise ValueError(f"property_edit {op['id']}: its object ({op['object']}) has nothing that names it")
            cached = names.get((op["id"], op["object"]))
            if cached is None or cached[0] != key:
                live.sync(out)
                match = [o.Name for o in live.doc.Objects if _object_key(o) == key]
                if len(match) != 1:
                    raise ValueError(f"property_edit {op['id']}: its object ({op['object']}) isn't in the part")
                names[(op["id"], op["object"])] = cached = (key, match[0])
            op = dict(op, object=cached[1])
        out.append(op)
    live.sync(out)


def _project_record(session, links, history):
    """The Assembly's own record (NapkinProject in its Meta): which part file places which board where, the ties
    from a board in one part file to a board in another (kept as values in the part files until job 5), and the
    project's actions each part file holds (its own history), so a later job can merge them in time order, and the
actions that place parts rather than shape them (`placing`: moves, turns, copies, components, hiding)."""
    file_of = {bid: rel for bid, _label, _pl, rel, _target, _hide in links}
    ties = []
    try:
        found = session._collect_ties()
    except Exception:
        found = {}
    for bid, entries in sorted(found.items()):
        for tie in entries:
            target = tie.get("target_board") or ""
            if not isinstance(target, str) or file_of.get(bid) is None or file_of.get(target) in (None, file_of[bid]):
                continue
            ties.append({k: v for k, v in sorted(tie.items()) if _jsonable(v)})
    return {"format": PROJECT_FORMAT,
            "links": [{"board": bid, "file": rel, "object": target, "placement": list(_pl_key(pl)), "hidden": hide}
                      for bid, _label, pl, rel, target, hide in links],
            "ties": ties,
            "history": {rel: ids for rel, ids in sorted(history.items())},
            "placing": [e["op"] for e in session.applied if e.get("status") == "ok"
                        and e["op"].get("type") in ASSEMBLY_ACTIONS]}
