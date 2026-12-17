"""Assembly mode probe: each component is its own .FCStd, joined by FreeCAD 1.1's Assembly workbench.

A sketch of how Napkin's worker could keep a project of several files. Not wired into the worker; see
docs/probes/2026-12-17-assembly-mode-probe.md for the design and the open choices.

Layout of a project folder `<Name>/`:
  <Name>.FCStd          the assembly: Assembly::AssemblyObject, one App::Link per component, joints
  <Name> master.FCStd   the master sketch: named dimensions the components and joints read
  parts/<Part>.FCStd    one component each, built the way Napkin builds a board (Body, placed sketch, Pad)

Rules the probe follows:
- A component is drawn at zero in its own file (A47); the assembly's Link holds its position.
- Joints are FreeCAD joints, but never name a face (A03): each joint references whole Links with empty element
  names, is detached (Detach1/Detach2), and its coordinate systems are Napkin's numbers, with expressions on the
  component's own named sizes so that FreeCAD keeps them live when the file is opened outside Napkin.
- A tie is made where the part already sits (Napkin's move put it there): JCS2 is worked out from the current
  placements, so the solver keeps the part where it is until the target face moves.
- Every part that isn't tied to another is grounded, so it stays where Napkin put it. A tie takes the moving part's
  ground off; untie puts it back. One tie per part (a second would over-constrain a Fixed joint).
- Every joint is Fixed, so Napkin works out where tied parts go itself and puts them there before FreeCAD
  recomputes the assembly; the answer is checked by geometry. FreeCAD's MbD solver, run from a stale start or far
  from the origin, turned grounded parts, gave up or didn't stop.
- The master sketch lives in its own file: in the assembly file it makes a document loop
  (assembly links part, part reads assembly), which FreeCAD reports as "The graph must be a DAG".
- Every action is one app-wide transaction ("Napkin N: ...") with the assembly as the active document, so each
  file it touches records one step of that name; undo takes it back in each of them. A file made by an aborted
  action is deleted; one made by an undone action stays until save, which sets it aside in parts/.unlinked.
- Saving writes every file as a copy beside it first, then swaps them all in (A44's way); if one copy can't be
  written, nothing on disk changes.
- A project changed outside Napkin in ways it can't read (strange joints, loose or looping ties, parts not one
  link to one file) is refused at open, not repaired.
"""
import contextlib
import glob
import math
import os
import re
import shutil
import zipfile

import FreeCAD as App
import Part
import Sketcher

import JointObject

V = App.Vector
TOL = 1e-6
SIZE_NAMES = ("Width", "Length", "Thickness")       # local x, y, z of a board drawn at zero (A47)
AXES = {"x": V(1, 0, 0), "y": V(0, 1, 0), "z": V(0, 0, 1)}
AXIS_SIZE = {"x": "Width", "y": "Length", "z": "Thickness"}
MASTER_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
PART_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9 _-]*$")
TXN = re.compile(r"^(?:-> )?Napkin (\d+): ")
SMALLEST, LARGEST = 0.01, 1e5      # mm: a hundredth of a millimetre to a hundred metres (a building, not a map)
WAY_OUT = 1e8                       # mm: 100 km. Past it a file is refused even to open (doubles lose the hundredth)
UNDO_DEPTH = 20                    # FreeCAD keeps 20 steps per file headless; Python can't raise it
# Every action also writes its number on the assembly (NapkinAction), so the assembly file holds every action's step
# and is the one history undo goes by; a part file's own older steps past the assembly's 20 are out of reach.
RESERVED = {"true", "false", "none"}     # read as Python's words by FreeCAD's expressions
UNLINKED = ".unlinked"             # parts/.unlinked: part files the assembly no longer links, set aside


class AssemblyModeError(Exception):
    pass


NAME_LONGEST = 80                   # characters: a file name with " master.FCStd" stays well inside the disk's 255


def _file_stem(name):
    stem = re.sub(r"[^A-Za-z0-9 _-]", "", name).strip()
    if not stem or stem != name.strip():
        raise AssemblyModeError(f"{name!a} can't be a file name: letters, digits, spaces, - and _")
    if len(stem) > NAME_LONGEST:
        raise AssemblyModeError(f"a name can be at most {NAME_LONGEST} characters")
    return stem


def _doc_name(stem):
    """FreeCAD names an opened document after its file: what expressions call it."""
    return re.sub(r"\W", "_", stem)


@contextlib.contextmanager
def _no_backups():
    """No .FCBak beside our own saves (A41), the user's setting restored after (as worker/session.py does)."""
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


def _doc_for(path):
    """The open document saved at this path, if any."""
    real = os.path.realpath(path)
    for doc in App.listDocuments().values():
        if doc.FileName and os.path.realpath(doc.FileName) == real:
            return doc
    return None


def _new_doc(path, label):
    if os.path.exists(path) or _doc_for(path):
        raise AssemblyModeError(f"{os.path.basename(path)} already exists")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except OSError as e:
        raise AssemblyModeError(f"{os.path.dirname(path)} can't hold the files: {e.strerror}") from None
    doc = App.newDocument(_doc_name(label))
    doc.Label = label
    doc.UndoMode = 1
    before = _temps(path) | _temps(_saving_path(path))
    try:
        with _no_backups():
            doc.saveAs(path)         # cross-document links and expressions need a saved owner
            _written(path)
            _write_copy(doc, _saving_path(path))   # and save's copy beside it has to fit too (a long path)
        _remove_copy(_saving_path(path), before)
    except Exception as e:
        App.closeDocument(doc.Name)
        _remove_copy(_saving_path(path), before)
        _remove_copy(path, before)
        raise AssemblyModeError(f"{os.path.basename(path)} can't be written: {e}") from None
    return doc


def _written(path):
    """FreeCAD can fail to write a file without saying so (a full disk leaves it empty)."""
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise OSError(f"{os.path.basename(path)} came out empty (is the disk full?)")


def _write_copy(doc, path):
    doc.saveCopy(path)
    _written(path)


TEMP = re.compile(r"\.[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _temps(path):
    """FreeCAD's temporary files for a write to path (name.<uuid>), which a failed write leaves behind."""
    return {f for f in glob.glob(glob.escape(path) + ".*") if TEMP.fullmatch(f[len(path):])}


def _remove_copy(path, before=frozenset()):
    """A file this call wrote, and FreeCAD's temporary files for it that weren't there before the write."""
    for leftover in [path] + sorted(_temps(path) - before):
        with contextlib.suppress(OSError):
            os.remove(leftover)


def _saving_path(path):
    base, ext = os.path.splitext(path)
    return base + ".saving" + ext


def _rect_sketch(body, w, l):
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    pts = [V(0, 0, 0), V(w, 0, 0), V(w, l, 0), V(0, l, 0)]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
    for kind, i in (("Horizontal", 0), ("Horizontal", 2), ("Vertical", 1), ("Vertical", 3)):
        sk.addConstraint(Sketcher.Constraint(kind, i))
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
    sk.renameConstraint(sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, w)), "Width")
    sk.renameConstraint(sk.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, l)), "Length")
    return sk


def _reads_as_unit(name):
    """FreeCAD's expressions read W, H, mm, ft ... as units, so a constraint or file by that name can't be named."""
    try:
        App.Units.parseQuantity(name)
        return True
    except Exception:
        return False


def _rotation_z_to(normal):
    return App.Rotation(V(0, 0, 1), normal)


def _length(what, value):
    """A length in mm: a plain finite number in Napkin's range (no bools, strings, inf or nan)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise AssemblyModeError(f"{what} has to be a length in mm")
    if not SMALLEST <= value <= LARGEST:
        raise AssemblyModeError(f"{what} has to be between {SMALLEST} mm and {LARGEST:g} mm")
    return float(value)


def _placement(placement):
    """A Placement with finite parts inside Napkin's range (no nan, inf or 1e300)."""
    if not isinstance(placement, App.Placement):
        raise AssemblyModeError("a placement has to be a FreeCAD Placement")
    base, q = placement.Base, placement.Rotation.Q
    if all(math.isfinite(v) for v in q) and abs(math.sqrt(sum(v * v for v in q)) - 1) > 1e-6:
        raise AssemblyModeError("a placement's rotation has to be a turn (a unit quaternion)")
    if not all(math.isfinite(v) for v in (base.x, base.y, base.z, *q)) or \
            max(abs(base.x), abs(base.y), abs(base.z)) > LARGEST:
        raise AssemblyModeError(f"a placement has to be within {LARGEST:g} mm of the origin")
    return placement


def _vector(what, value):
    try:
        v = V(*(float(c) for c in value))
    except (TypeError, ValueError):
        raise AssemblyModeError(f"{what} has to be three numbers") from None
    if not all(math.isfinite(c) for c in (v.x, v.y, v.z)):
        raise AssemblyModeError(f"{what} has to be three numbers")
    return v


def _live(method):
    """Every public call on a closed project is refused plainly."""
    def call(self, *args, **kwargs):
        try:
            self.doc.Name, self.master.Name, self.assembly.Name
        except (ReferenceError, AttributeError):
            raise AssemblyModeError(f"{self.name} was closed") from None
        return method(self, *args, **kwargs)
    call.__name__, call.__doc__ = method.__name__, method.__doc__
    return call


def _same(a, b, tol=1e-6):
    return (a.Base - b.Base).Length < 1e-4 and a.Rotation.isSame(b.Rotation, tol)


def _txn_number(name):
    m = TXN.match(name)
    return int(m.group(1)) if m else None


class Project:
    """One assembly-mode project: an assembly file, a master file and a file per component."""

    def __init__(self, folder, name=None, *, create=False):
        self.folder = os.path.realpath(folder)
        self.name = _file_stem(name or os.path.basename(self.folder))
        self.path = os.path.join(self.folder, self.name + ".FCStd")
        self.master_path = os.path.join(self.folder, self.name + " master.FCStd")
        self._depth = 0
        self._txn = None
        self._far_before = {}                    # how far each part already beyond the limit was when the action began
        if App.getActiveTransaction():           # files made or opened now would join another project's change
            raise AssemblyModeError("can't open or make a project in the middle of a change")
        if create:
            self._create()
        else:
            self._open()

    # ---- files -----------------------------------------------------------------------------------------
    def _create(self):
        if os.path.exists(self.path) or os.path.exists(self.master_path):
            raise AssemblyModeError(f"{self.name} already exists in {self.folder}")
        if os.path.isdir(self.folder) and any(f.endswith(".FCStd") or f == "parts" for f in os.listdir(self.folder)):
            raise AssemblyModeError(f"{self.folder} already holds a project: one project to a folder")
        if os.path.exists(self.folder) and not os.path.isdir(self.folder):
            raise AssemblyModeError(f"{self.folder} is a file, not a folder")
        made = []                                # files this create wrote, and only those, go if it fails
        try:
            self.master = _new_doc(self.master_path, self.name + " master")
            made.append(self.master_path)
            self.master_sketch = self.master.addObject("Sketcher::SketchObject", "MasterSketch")
            self.master_sketch.Label = "Master sketch"
            self.master.recompute()
            self.doc = _new_doc(self.path, self.name)
            made.append(self.path)
            self.assembly = self.doc.addObject("Assembly::AssemblyObject", "Assembly")
            self.joints = self.assembly.newObject("Assembly::JointGroup", "Joints")
            self.doc.recompute()
            self.save()
        except BaseException:                    # a half-made project would block the folder for good
            for path in made:
                doc = _doc_for(path)
                if doc is not None:
                    App.closeDocument(doc.Name)
                if os.path.exists(path):
                    os.remove(path)
            raise

    def _open(self):
        for path, what in ((self.path, "assembly"), (self.master_path, "master")):
            if not os.path.exists(path):
                raise AssemblyModeError(f"the {what} file {os.path.basename(path)} is missing")
        before = set(App.listDocuments())
        try:
            try:
                self.doc = _doc_for(self.path) or App.openDocument(self.path)
                self.master = _doc_for(self.master_path) or App.openDocument(self.master_path)
            except OSError as e:
                raise AssemblyModeError(f"{self.name} can't be opened: {e}") from None
            self.assembly = self.doc.getObject("Assembly")
            self.master_sketch = self.master.getObject("MasterSketch")
            if self.assembly is None or self.master_sketch is None:
                raise AssemblyModeError(f"{self.name} isn't an assembly-mode project")
            self.joints = next((o for o in self.assembly.Group if o.TypeId == "Assembly::JointGroup"), None)
            if self.joints is None:
                raise AssemblyModeError(f"{self.name} has lost its joints group")
            missing = [link.Label for link in self.links() if link.LinkedObject is None]
            if missing:
                raise AssemblyModeError("missing part files: " + ", ".join(missing))
            loose = [link.Label for link in self.links() if not self._ground_of(link) and not self.ties_of(link.Label)]
            if loose:
                raise AssemblyModeError("parts with neither a ground nor a tie (changed outside Napkin): "
                                        + ", ".join(loose))
            strange = self._strange_joints()
            if strange:
                raise AssemblyModeError("joints Napkin can't read (made or changed outside it): " + ", ".join(strange))
            adrift = self._adrift()
            if adrift:
                raise AssemblyModeError("parts that don't follow back to a ground (changed outside Napkin): "
                                        + ", ".join(adrift))
            if self.master_sketch.TypeId != "Sketcher::SketchObject":
                raise AssemblyModeError("the master file is damaged")
            kinds = {"Body": "PartDesign::Body", "Sketch": "Sketcher::SketchObject", "Pad": "PartDesign::Pad"}
            damaged = [link.Label for link in self.links()
                       if not all(getattr(link.LinkedObject.Document.getObject(n), "TypeId", None) == t
                                  for n, t in kinds.items())]
            if damaged:
                raise AssemblyModeError("damaged part files: " + ", ".join(damaged))
            parts, seen, mislinked = self._parts_folder(), set(), []
            for link in self.links():
                body, where = link.LinkedObject, os.path.realpath(link.LinkedObject.Document.FileName or "")
                if (body.Name != "Body" or where in seen or where != os.path.realpath(
                        os.path.join(parts, link.Label.strip() + ".FCStd"))):
                    mislinked.append(link.Label)
                seen.add(where)
            if mislinked:
                raise AssemblyModeError("parts not linked one to a file, by name (changed outside Napkin): "
                                        + ", ".join(mislinked))
            bad = self._settle(far_ok=True)      # a part already out there opens, so it can be moved back
            bad += [link.Label for link in self.links() if link.LinkedObject.Document.getObject("Pad").Shape.isNull()]
            if bad:
                raise AssemblyModeError("these part files can't be rebuilt: " + ", ".join(sorted(set(bad))))
        except Exception:
            for name in set(App.listDocuments()) - before:
                App.closeDocument(name)
            raise
        for doc in self.documents():
            doc.UndoMode = 1

    def _links_on_disk(self):
        """The part files the saved assembly links, read from the file itself (another Project may have the
        documents open with changes that aren't saved). If it can't be read, every part file counts."""
        try:
            xml = zipfile.ZipFile(self.path).read("Document.xml").decode("utf-8", "replace")
            files = re.findall(r'<XLink file="([^"]+)"', xml)
            return {os.path.realpath(os.path.join(self.folder, f)) for f in files}
        except Exception:
            parts = self._parts_folder()
            return {os.path.realpath(os.path.join(parts, f)) for f in os.listdir(parts)} if os.path.isdir(parts) \
                else set()

    def links(self):
        try:
            return [o for o in self.assembly.Group if o.TypeId == "App::Link"]
        except ReferenceError:
            raise AssemblyModeError(f"{self.name} was closed") from None

    @_live
    def link(self, name):
        for o in self.links():
            if o.Label == name:
                return o
        raise AssemblyModeError(f"no component '{name}' in {self.name}")

    @_live
    def part_doc(self, name):
        target = self.link(name).LinkedObject
        if target is None:
            raise AssemblyModeError(f"the file for '{name}' is missing")
        return target.Document

    def documents(self):
        """Every file of the project, in the order they recompute and save: master, parts, assembly."""
        docs = [self.master]
        for link in self.links():
            if link.LinkedObject is not None and link.LinkedObject.Document not in docs:
                docs.append(link.LinkedObject.Document)
        docs.append(self.doc)
        return docs

    @_live
    def recompute(self):
        missing = [link.Label for link in self.links() if link.LinkedObject is None]
        if missing:
            raise AssemblyModeError("missing part files: " + ", ".join(missing))
        bad = self._settle(far_ok=not self._depth)   # outside an action nothing new was put far
        if bad:
            raise AssemblyModeError("these parts can't be built at those sizes: " + ", ".join(bad))
        return 0

    def _settle(self, far_ok=False):
        """Rebuild every file and put each part where Napkin says: grounded parts where they were put, tied parts
        from their ties. Every joint is Fixed, so Napkin works the answer out itself and puts it in place before
        FreeCAD recomputes the assembly (which runs the MbD solver from wherever the parts are: from a stale start
        it can turn a grounded part, give up far from the origin, or not stop). Then the ties are checked by
        geometry, not by the solver's status. Returns the parts that couldn't be built."""
        grounds = {link.Name: App.Placement(link.Placement) for link in self.links() if self._ground_of(link)}
        for doc in self.documents()[:-1]:
            doc.recompute()
        bad = [link.Label for link in self.links()
               if any(not o.isValid() for o in link.LinkedObject.Document.Objects)]
        if bad:
            return bad
        self._place(grounds)
        out = self._far()
        way = sorted(label for label, d in out.items() if d > WAY_OUT)
        if way:                                  # never, not even part way through an action or on undo
            raise AssemblyModeError(f"these parts would end up beyond {WAY_OUT / 1e6:g} km: " + ", ".join(way))
        far = sorted(label for label, d in out.items() if d > self._far_before.get(label, LARGEST) + 1e-6)
        if far and not far_ok:
            raise AssemblyModeError(f"these parts would end up beyond {LARGEST / 1000:g} m: " + ", ".join(far))
        self.doc.recompute()
        if not self._placed(grounds):
            self._place(grounds)                 # the solver strayed: Napkin's answer stands
            if not self._placed(grounds):
                raise AssemblyModeError("the ties can't all be met")
        return []

    def _far(self):
        """Parts beyond the limit, with how far out each is (its largest coordinate). A part opened out there may
        stay or come back, never go farther."""
        out = {}
        for link in self.links():
            b = link.Placement.Base
            d = max(abs(b.x), abs(b.y), abs(b.z))
            if d > LARGEST:
                out[link.Label] = d
        return out

    def _place(self, grounds):
        for name, placement in grounds.items():
            self.doc.getObject(name).Placement = placement
        for j in self._ties():
            self._face_anchor(j)
        self._place_followers()

    def _placed(self, grounds):
        if not all(_same(self.doc.getObject(n).Placement, p) for n, p in grounds.items()):
            return False
        return all(_same(j.Reference1[0].Placement.multiply(j.Placement1),
                         j.Reference2[0].Placement.multiply(j.Placement2), 1e-7) for j in self._ties())

    def _strange_joints(self):
        """Joints that aren't a Napkin ground or tie between two of this assembly's own parts (matched as objects
        in this file, not by name: a look-alike in another file isn't one of ours)."""
        ours = {link.Name for link in self.links()}

        def own(obj):
            try:
                return obj is not None and obj.Document.Name == self.doc.Name and obj.Name in ours
            except (AttributeError, ReferenceError):
                return False

        tied = {t.Reference2[0].Name for t in self.joints.Group
                if not hasattr(t, "ObjectToGround") and getattr(t, "Reference2", None) and own(t.Reference2[0])}
        out = []
        for j in self.joints.Group:
            if hasattr(j, "ObjectToGround"):
                target = j.ObjectToGround
                ok = target is None or (own(target) and target.Name not in tied)
            else:
                refs = [getattr(j, "Reference1", None), getattr(j, "Reference2", None)]
                ok = (getattr(j, "NapkinFace", "") in ("+x", "-x", "+y", "-y", "+z", "-z")
                      and getattr(j, "JointType", None) == "Fixed"
                      and all(r and own(r[0]) for r in refs))
            if not ok:
                out.append(j.Label)
        return out

    def _ties(self):
        return [j for j in self.joints.Group if getattr(j, "Reference2", None)]

    def _face_anchor(self, j):
        """The target face's place on its part, from the part's size now (what the tie's expression says)."""
        axis, side = j.NapkinFace[1], j.NapkinFace[0]
        target = j.Reference1[0].Label
        value = self.size_value(target, AXIS_SIZE[axis]) if side == "+" else 0.0
        base = App.Vector(j.Placement1.Base)
        if abs(getattr(base, axis) - value) > 1e-9:
            setattr(base, axis, value)
            j.Placement1 = App.Placement(base, j.Placement1.Rotation)

    @_live
    def save(self):
        """Each file written as a copy beside itself and swapped in, parts and master before the assembly.
        Then part files the assembly no longer links (an undone make) are set aside in parts/.unlinked."""
        if self._depth or App.getActiveTransaction():
            raise AssemblyModeError("not saved: a change is still open")
        missing = [link.Label for link in self.links() if link.LinkedObject is None]
        if missing:
            raise AssemblyModeError("not saved: missing part files: " + ", ".join(missing))
        aside = os.path.join(self._parts_folder(), UNLINKED)
        if os.path.islink(aside) or (os.path.lexists(aside) and not os.path.isdir(aside)):
            raise AssemblyModeError(f"not saved: parts/{UNLINKED} has to be a folder")
        docs = self.documents()
        copies = []
        before = {d.FileName: _temps(_saving_path(d.FileName)) for d in docs}
        try:                                     # every copy written before any is swapped in
            with _no_backups():
                for doc in docs:
                    copies.append(_saving_path(doc.FileName))
                    _write_copy(doc, copies[-1])
        except Exception as e:
            for doc, tmp in zip(docs, copies):
                _remove_copy(tmp, before[doc.FileName])
            raise AssemblyModeError(f"not saved, nothing changed on disk: {e}") from None
        for doc, tmp in zip(docs, copies):
            os.replace(tmp, doc.FileName)
        for path in self._stray_files():
            self._set_aside(path)

    def _parts_folder(self):
        return os.path.join(self.folder, "parts")

    def _stray_files(self):
        """Part files in parts/ that the assembly doesn't link and no document has open."""
        folder = self._parts_folder()
        if not os.path.isdir(folder):
            return []
        linked = {os.path.realpath(d.FileName) for d in self.documents()}
        out = []
        for f in sorted(os.listdir(folder)):
            path = os.path.join(folder, f)
            if f.endswith(".FCStd") and os.path.realpath(path) not in linked and _doc_for(path) is None:
                out.append(path)
        return out

    def _set_aside(self, path):
        """Never delete a file that was saved: move it to parts/.unlinked, numbered if one is there already."""
        aside = os.path.join(self._parts_folder(), UNLINKED)
        os.makedirs(aside, exist_ok=True)
        stem, ext = os.path.splitext(os.path.basename(path))
        dest, n = os.path.join(aside, stem + ext), 1
        while os.path.exists(dest):
            n += 1
            dest = os.path.join(aside, f"{stem} {n}{ext}")
        shutil.move(path, dest)
        return dest

    def close(self):
        """Close the project's files (any another Project over them closed already are skipped)."""
        if self._depth or App.getActiveTransaction():
            raise AssemblyModeError("can't close in the middle of a change")
        try:
            docs = list(reversed(self.documents()))
        except (ReferenceError, AssemblyModeError):
            docs = [self.doc, self.master]
        for doc in docs:
            try:
                name = doc.Name
            except ReferenceError:
                continue
            if name in App.listDocuments():
                App.closeDocument(name)

    # ---- one action = one transaction in every file ----------------------------------------------------
    def _next_number(self):
        """Numbered from the files' own undo history, so a second Project over open files can't reuse a number."""
        numbers = [_txn_number(n) for d in self.documents() for n in list(d.UndoNames) + list(d.RedoNames)]
        return 1 + max([n for n in numbers if n is not None] or [0])

    @_live
    @contextlib.contextmanager
    def action(self, label):
        """One Napkin action: one FreeCAD transaction across every file, files made during it included.
        Actions inside an action join it, so an error the outer action catches keeps what the inner one did."""
        if self._depth:
            yield
            return
        self._depth += 1
        try:
            with self._transaction(label):
                yield
        finally:
            self._depth -= 1

    @contextlib.contextmanager
    def _transaction(self, label):
        # FreeCAD's application-wide transaction: every file changed while it's open records one step of the same
        # id, a file made during it too. (A document's own openTransaction would split the others' steps.)
        if App.getActiveTransaction():
            raise AssemblyModeError(f"another change is still open ({App.getActiveTransaction()[0]})")
        txn = f"Napkin {self._next_number()}: {label}"
        self._txn_files, self._txn_aside = [], []
        # FreeCAD opens the step in the active document too, changed or not: make it the assembly, which every
        # action changes, so no other file (another project's, a scratch document) collects Napkin's steps.
        App.setActiveDocument(self.doc.Name)
        App.setActiveTransaction(txn)
        self._far_before = self._far()           # an action may leave a far part (opened that way) or bring it in, not add one
        try:
            yield
            if not hasattr(self.assembly, "NapkinAction"):
                self.assembly.addProperty("App::PropertyInteger", "NapkinAction", "Napkin", "the last action's number")
            self.assembly.NapkinAction = _txn_number(txn)
            self.recompute()
        except BaseException:
            App.closeActiveTransaction(True)
            self._delete_new_parts(self._txn_files)
            for path, dest in reversed(self._txn_aside):      # strays the action set aside go back
                shutil.move(dest, path)
                with contextlib.suppress(OSError):
                    os.rmdir(os.path.dirname(dest))              # only if nothing else is in it
            try:
                self.recompute()
            except AssemblyModeError:
                pass
            raise
        finally:
            self._far_before = {}
            if App.getActiveTransaction():
                App.closeActiveTransaction()

    def _delete_new_parts(self, paths):
        """Files made by an action that was aborted: never saved into the assembly, so deleted."""
        for path in paths:
            doc = _doc_for(path)
            if doc is not None:
                App.closeDocument(doc.Name)
            if os.path.exists(path):
                os.remove(path)

    @_live
    def undo(self):
        """Take back the newest action in every file that recorded it. A part it made is closed; its file stays
        (the saved assembly may still link it) until the next save sets it aside."""
        if self._depth or App.getActiveTransaction():
            raise AssemblyModeError("finish the open change before undoing")
        missing = [link.Label for link in self.links() if link.LinkedObject is None]
        if missing:
            raise AssemblyModeError("missing part files: " + ", ".join(missing))
        for doc in self.documents():
            names = list(doc.UndoNames)
            if names and _txn_number(names[0]) is None:
                raise AssemblyModeError(f"{doc.Label} was last changed outside Napkin ('{names[0]}'); "
                                        "Napkin can't undo past that")
        if not self.doc.UndoNames:
            older = any(d.UndoNames for d in self.documents())
            raise AssemblyModeError(f"Napkin can only undo the last {UNDO_DEPTH} actions here" if older
                                    else "nothing to undo")
        newest = _txn_number(self.doc.UndoNames[0])
        later = [d.Label for d in self.documents() if d.UndoNames and _txn_number(d.UndoNames[0]) > newest]
        if later:
            raise AssemblyModeError("these files have changes the assembly doesn't know of: " + ", ".join(later))
        txn = None
        linked = {link.LinkedObject.Document for link in self.links() if link.LinkedObject is not None}
        for doc in reversed(self.documents()):
            while doc.UndoNames and _txn_number(doc.UndoNames[0]) == newest:
                txn = txn or doc.UndoNames[0].replace("-> ", "")
                doc.undo()
        still = {link.LinkedObject.Document for link in self.links() if link.LinkedObject is not None}
        for doc in linked - still:
            App.closeDocument(doc.Name)
        App.setActiveDocument(self.doc.Name)
        self._settle(far_ok=True)                # undo goes back to a state that was there
        return txn

    # ---- master sketch ----------------------------------------------------------------------------------
    @_live
    def master_names(self):
        return [c.Name for c in self.master_sketch.Constraints if c.Name]

    @_live
    def master_expr(self, name):
        if name not in self.master_names():
            raise AssemblyModeError(f"the master sketch has no '{name}'")
        return f"{self.master.Name}#MasterSketch.Constraints.{name}"

    @_live
    def master_value(self, name):
        self.master_expr(name)
        return self.master_sketch.getDatum(name).Value

    @_live
    def set_master(self, name, mm):
        if not isinstance(name, str) or not MASTER_NAME.fullmatch(name) or name in ("x", "y", "z") \
                or name.lower() in RESERVED or _reads_as_unit(name):
            raise AssemblyModeError(f"'{name}' can't name a master dimension")
        mm = _length(f"master {name}", mm)
        sk = self.master_sketch
        with self.action(f"master {name}"):
            if name in self.master_names():
                sk.setDatum(name, App.Units.Quantity(f"{mm} mm"))
                return
            y = 20.0 * len(self.master_names())
            geo = sk.addGeometry(Part.LineSegment(V(0, y, 0), V(mm, y, 0)))
            sk.addConstraint(Sketcher.Constraint("Horizontal", geo))
            sk.renameConstraint(sk.addConstraint(Sketcher.Constraint("DistanceX", geo, 1, geo, 2, mm)), name)

    # ---- components ---------------------------------------------------------------------------------------
    @_live
    def size_expr(self, part, size):
        doc = self.part_doc(part)
        return f"{doc.Name}#Pad.Length" if size == "Thickness" else f"{doc.Name}#Sketch.Constraints.{size}"

    @_live
    def size_value(self, part, size):
        doc = self.part_doc(part)
        if self._depth:
            self.master.recompute()              # inside an action, read what earlier steps made
            doc.recompute()
        if size == "Thickness":
            return doc.getObject("Pad").Length.Value
        return doc.getObject("Sketch").getDatum(size).Value

    def _check_part_name(self, name):
        if not isinstance(name, str) or not PART_NAME.fullmatch(name) or name.strip().lower() in RESERVED:
            raise AssemblyModeError(f"'{name}': a component name takes letters, digits, spaces, - and _")
        stem = name.strip()
        if len(stem) > NAME_LONGEST:
            raise AssemblyModeError(f"a component name can be at most {NAME_LONGEST} characters")
        if stem != name or _reads_as_unit(_doc_name(stem)) or _reads_as_unit(stem):
            raise AssemblyModeError(f"'{name}' can't name a component file")
        taken = {o.Label.lower() for o in self.doc.Objects} | {self.name.lower(), self.name.lower() + " master"}
        stray = {os.path.splitext(os.path.basename(f))[0].lower(): f for f in self._stray_files()}
        held = stray.get(name.strip().lower())
        if held and os.path.realpath(held) in self._links_on_disk():
            raise AssemblyModeError(f"'{name}' was undone but is still in the saved project; save to use the name "
                                    "again")
        parts = self._parts_folder()
        if os.path.isdir(parts):
            taken |= {os.path.splitext(f)[0].lower() for f in os.listdir(parts)
                      if f.endswith(".FCStd") and os.path.splitext(f)[0].lower() not in stray}
        if stem.lower() in taken:                # case too: the Mac's disk doesn't tell Side from side
            raise AssemblyModeError(f"'{name}' is already used here")
        return stem, stray.get(stem.lower())

    @_live
    def make_component(self, name, sizes, placement=None):
        """A new component file with one board, linked into the assembly. sizes: Width, Length, Thickness,
        each a number (mm) or a master name ("=Depth"). It stays put where placed until it's tied."""
        if not isinstance(sizes, dict):
            raise AssemblyModeError("sizes are given as {Width, Length, Thickness}")
        stem, stray = self._check_part_name(name)
        values = {}
        for size in SIZE_NAMES:
            v = sizes.get(size)
            if isinstance(v, str) and v.startswith("="):
                values[size] = self.master_value(v[1:])
            else:
                values[size] = _length(f"{name}'s {size}", v)
        if placement is not None:
            _placement(placement)
        path = os.path.join(self.folder, "parts", stem + ".FCStd")
        if os.path.lexists(self._parts_folder()) and (os.path.islink(self._parts_folder())
                                                       or not os.path.isdir(self._parts_folder())):
            raise AssemblyModeError("parts/ has to be a folder in the project")
        with self.action(f"make {name}"):
            if stray:                            # a file a make that was never saved left behind
                self._txn_aside.append((stray, self._set_aside(stray)))
            part = _new_doc(path, stem)
            self._txn_files.append(path)
            body = part.addObject("PartDesign::Body", "Body")
            body.Label = name
            sk = _rect_sketch(body, values["Width"], values["Length"])
            sk.Label = name + " sketch"
            pad = body.newObject("PartDesign::Pad", "Pad")
            pad.Profile = sk
            pad.Length = values["Thickness"]
            pad.Label = name
            for size in SIZE_NAMES:
                v = sizes[size]
                if isinstance(v, str):
                    prop = "Length" if size == "Thickness" else f"Constraints.{size}"
                    (pad if size == "Thickness" else sk).setExpression(prop, self.master_expr(v[1:]))
            part.recompute()
            link = self.assembly.newObject("App::Link", "Part")
            link.LinkedObject = body
            link.Label = name
            if link.Label != name:
                raise AssemblyModeError(f"'{name}' is already used here")
            link.Placement = placement or App.Placement()
            self._ground(link)
        return link

    # ---- moves and ties -----------------------------------------------------------------------------------
    @_live
    def local_face(self, part, normal, point):
        """A face given by geometry (A03: {body, normal, point} in model space) as (axis, side) in the part."""
        link = self.link(part)
        if self._depth:
            self._settle(far_ok=True)            # inside an action, read what earlier steps made (the action's end checks)

        inv = link.Placement.inverse()
        n = _vector("a face's direction", normal)
        point = _vector("a face's point", point)
        if n.Length < 1e-9:
            raise AssemblyModeError("a face needs a direction")
        n = inv.Rotation.multVec(n.normalize())
        p = inv.multVec(point)
        sizes = {a: self.size_value(part, AXIS_SIZE[a]) for a in AXES}
        for axis, unit in AXES.items():
            dot = n.dot(unit)
            if abs(abs(dot) - 1) < 1e-6:
                side = 1 if dot > 0 else -1
                expect = sizes[axis] if side > 0 else 0.0
                inside = all(-1e-4 <= getattr(p, a) <= sizes[a] + 1e-4 for a in AXES if a != axis)
                if abs(getattr(p, axis) - expect) > 1e-4 or not inside:
                    raise AssemblyModeError(f"no face of '{part}' there")
                return axis, side
        raise AssemblyModeError(f"'{part}' has no face facing that way")

    @_live
    def ties_of(self, part):
        link = self.link(part)
        return [j for j in self.joints.Group if getattr(j, "Reference2", None) and j.Reference2[0] == link]

    @_live
    def tie(self, part, target, face):
        """Tie part to a face of target where the part sits now (a Fixed joint, A03-clean). face: (normal, point)
        in model space, on target. When target's face moves (its size, the master or a move), part follows."""
        if part == target:
            raise AssemblyModeError("a part can't be tied to itself")
        try:
            normal, point = face
        except (TypeError, ValueError):
            raise AssemblyModeError("a face is given as (direction, point)") from None
        face = (normal, point)
        moving, fixed = self.link(part), self.link(target)
        if self.ties_of(part):
            raise AssemblyModeError(f"'{part}' is already tied; untie it first")
        if self._tied_through(target, part):
            raise AssemblyModeError(f"'{target}' already follows '{part}'")
        axis, side = self.local_face(target, *face)
        anchor = V(0, 0, 0)
        if side > 0:
            setattr(anchor, axis, self.size_value(target, AXIS_SIZE[axis]))
        jcs1 = App.Placement(anchor, _rotation_z_to(AXES[axis] * side))
        with self.action(f"tie {part} to {target}"):
            self._unground(moving)
            j = self.joints.newObject("App::FeaturePython", "Tie")
            JointObject.Joint(j, 0)                       # Fixed
            j.Label = f"{part} on {target}"
            j.Detach1 = True
            j.Detach2 = True
            j.Reference1 = [fixed, ["", ""]]
            j.Reference2 = [moving, ["", ""]]
            j.Placement1 = jcs1
            j.Placement2 = moving.Placement.inverse().multiply(fixed.Placement.multiply(jcs1))
            if side > 0:
                j.setExpression(f".Placement1.Base.{axis}", self.size_expr(target, AXIS_SIZE[axis]))
            j.addProperty("App::PropertyString", "NapkinFace", "Napkin", "the target face, by axis and side")
            j.NapkinFace = ("+" if side > 0 else "-") + axis
        return j

    @_live
    def untie(self, part):
        ties = self.ties_of(part)
        if not ties:
            raise AssemblyModeError(f"'{part}' isn't tied")
        nested = self._depth > 0
        with self.action(f"untie {part}"):
            if nested:
                self._settle(far_ok=True)        # inside a larger action, earlier changes are put in place first
            for j in ties:
                self.doc.removeObject(j.Name)
            self._ground(self.link(part))

    @_live
    def move(self, part, placement):
        """Napkin's move: the Link's placement. A tied part keeps its tie at the new offset from the face (the tie
        holds the distance, as T334's face link does); parts tied to the moved part come along."""
        link = self.link(part)
        _placement(placement)
        nested = self._depth > 0
        with self.action(f"move {part}"):
            if nested:
                self._settle(far_ok=True)        # inside a larger action, earlier changes are put in place first
            link.Placement = placement
            for j in self.ties_of(part):
                fixed = j.Reference1[0]
                j.Placement2 = placement.inverse().multiply(fixed.Placement.multiply(j.Placement1))

    @_live
    def resize(self, part, size, value):
        """Change one of the part's sizes in its own file: a number, or =<master name> to follow the master."""
        if size not in SIZE_NAMES:
            raise AssemblyModeError(f"no size '{size}'")
        doc = self.part_doc(part)
        obj = doc.getObject("Pad") if size == "Thickness" else doc.getObject("Sketch")
        prop = "Length" if size == "Thickness" else f"Constraints.{size}"
        with self.action(f"resize {part}"):
            if isinstance(value, str) and value.startswith("="):
                obj.setExpression(prop, self.master_expr(value[1:]))
            else:
                value = _length(f"{part}'s {size}", value)
                obj.setExpression(prop, None)
                if size == "Thickness":
                    obj.Length = value
                else:
                    obj.setDatum(size, App.Units.Quantity(f"{value} mm"))

    def _ground_of(self, link):
        return [j for j in self.joints.Group
                if getattr(j, "ObjectToGround", None) is not None and j.ObjectToGround == link]

    def _ground(self, link):
        if not self._ground_of(link):
            g = self.joints.newObject("App::FeaturePython", "Ground")
            JointObject.GroundedJoint(g, link)
            g.Label = f"{link.Label} stays put"

    def _unground(self, link):
        for g in self._ground_of(link):
            self.doc.removeObject(g.Name)

    @_live
    def is_grounded(self, part):
        return bool(self._ground_of(self.link(part)))

    def _place_followers(self):
        """Put each tied part where its tie says, from the ground outwards: fixed * JCS1 == moving * JCS2. A Fixed
        joint has one answer, so Napkin gives it to the solver rather than let it pick from a far-off guess."""
        done = {link.Label for link in self.links() if self._ground_of(link)}
        ties = self._ties()
        for _ in range(len(ties)):
            for j in ties:
                fixed, moving = j.Reference1[0], j.Reference2[0]
                if fixed.Label in done and moving.Label not in done:
                    moving.Placement = fixed.Placement.multiply(j.Placement1).multiply(j.Placement2.inverse())
                    done.add(moving.Label)

    def _adrift(self):
        """Parts that don't reach a grounded part by following one tie at a time: two ties, or a loop."""
        out = []
        for link in self.links():
            name, seen = link.Label, set()
            while not self._ground_of(self.link(name)):
                ties = self.ties_of(name)
                if len(ties) != 1 or name in seen:
                    out.append(link.Label)
                    break
                seen.add(name)
                name = ties[0].Reference1[0].Label
        return out

    def _tied_through(self, start, goal):
        """Whether start already follows goal through ties (a loop would leave the solver nothing fixed)."""
        seen, todo = set(), [start]
        while todo:
            name = todo.pop()
            if name == goal:
                return True
            if name in seen:
                continue
            seen.add(name)
            todo += [j.Reference1[0].Label for j in self.ties_of(name)]
        return False

    # ---- reading back -----------------------------------------------------------------------------------
    @_live
    def world_box(self, part):
        if self._depth:
            self._settle(far_ok=True)            # inside an action, read what earlier steps made (the action's end checks)
        return self.link(part).Shape.BoundBox
