"""T196: test_floor_copy.py's checks (A38, A42) under their own names: rebuilding past FreeCAD's undo steps keeps
FreeCAD's edits. The invariant checker is off: FreeCAD's own objects appear beside the boards."""
from contextlib import closing
import os
import shutil
import tempfile
import zipfile

import FreeCAD as App

import update_old_files as uof
from common import OpError
from session import OLD_FILE_MSG, Session, finalize_fcstd, no_backups, read_journal, sha256_bytes, write_meta_journal
from test_link import freecad_save

requires = ()
MISSING_MSG = "can't undo past the FreeCAD edit: its copy is missing"


def floor_entry(path):
    with zipfile.ZipFile(path, "r") as z:
        return z.read("NapkinFloor.FCStd") if "NapkinFloor.FCStd" in z.namelist() else None


def board(n, w=200):
    return [{"id": f"r{n}", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, n * 300, 0]}, "size": [w, 100]},
            {"id": f"pp{n}", "type": "new_board", "target": {"rect": f"r{n}"}, "distance": 18, "body": f"b{n}"}]


def extra_25_ops(start=4):
    """25 ok ops (> FreeCAD's 20 undo steps): 12 new boards (24 ops) + 1 paint op."""
    ops = []
    for n in range(start, start + 12):
        ops += board(n)
    ops.append({"id": f"pt{start}", "type": "paint", "body": f"b{start}", "material": "walnut"})
    assert len(ops) == 25
    return ops


def model(tmp, name):
    folder = os.path.join(tmp, name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    return os.path.join(folder, "m.FCStd")


def add_freecad_cube(path, label):
    d = App.openDocument(path)
    box = d.addObject("Part::Box", label)
    box.Label = label
    box.Length = 50
    box.Width = 50
    box.Height = 50
    d.recompute()
    # Keep the fixture's external save from adding a backup beside the model.
    with no_backups():
        d.save()
    App.closeDocument(d.Name)


def has_label(doc, label):
    return any(o.Label == label for o in doc.Objects)


def three_boards(path):
    s = Session(path)
    ops = board(1) + board(2) + board(3)
    s.sync(ops)
    s.save()
    return s, ops


def zero_op_floor(ctx, tmp):
    check = ctx.check
    native = model(tmp, "zero-op-native")
    with closing(Session(native)) as s:
        s.sync(board(1))
        s.save()
    freecad_save(native, NapkinJournal=None, NapkinRev=None, NapkinContentSha256=None)
    check("plain FreeCAD fixture has no Napkin journal", read_journal(native) is None)
    volume = 200 * 100 * 30  # FreeCAD thickens the 18 mm board by 12 mm.

    for reopen in (False, True):
        mode = "after reopen" if reopen else "in the same session"
        p = model(tmp, "zero-op-reopen" if reopen else "zero-op-live")
        shutil.copyfile(native, p)
        with closing(Session(p)) as s:
            s.sync(board(2))
            check(f"zero-op floor has both boards before undo {mode}",
                  sorted(s.model.bodies()) == ["b1", "b2"], sorted(s.model.bodies()))
            s.save()
            if not reopen:
                s.clear_autosaves()
                s.doc.clearUndos()
                how, _ = s.sync([])
                marks = s.board_marks()
                check("zero-op floor undo in the same session keeps the FreeCAD board and volume",
                      how == "rebuilt" and set(marks) == {"b1"} and marks["b1"][1] == volume, (how, marks))
        if reopen:
            embedded = floor_entry(p)
            check("zero-op floor is embedded and its hash matches the journal",
                  embedded is not None and read_journal(p)["floor_copy"] == {"sha256": sha256_bytes(embedded), "ops": 0})
            with closing(Session(p)) as s:
                how, _ = s.sync([])
                marks = s.board_marks()
                check("zero-op floor undo after reopen keeps the FreeCAD board and volume",
                      how == "rebuilt" and set(marks) == {"b1"} and marks["b1"][1] == volume, (how, marks))
            finalize_fcstd(p, floor_bytes=(embedded or b"") + b"tampered")
            with closing(Session(p)) as s:
                before = s.board_marks()
                err = None
                try:
                    s.sync([])
                except OpError as e:
                    err = str(e)
                check("zero-op floor with mismatched embedded hash refuses undo and keeps both boards",
                      not s.external and err == MISSING_MSG and len(before) == 2 and s.board_marks() == before,
                      (s.external, err, s.board_marks()))

    with closing(Session(native)) as s:
        freecad_save(native, add=5)
        s.reload_outside()
        reloaded = s.board_marks()
        s.sync(board(2))
        s.doc.clearUndos()
        how, _ = s.sync([])
        check("zero-op floor rebuild after outside reload keeps the updated FreeCAD volume",
              how == "rebuilt" and s.undo_floor == 0 and reloaded["b1"][1] == 200 * 100 * 35
              and s.board_marks() == reloaded, (how, reloaded, s.board_marks()))
        s.save()
        s.sync(board(2))
        s.doc.clearUndos()
        s._floor_bytes = None
        how, _ = s.sync([])
        check("zero-op floor rebuild prefers a fitting autosave even when the floor copy is missing",
              how == "rebuilt" and s.board_marks() == reloaded, (how, s.board_marks()))


def run(ctx):
    check = ctx.check
    tmp = tempfile.mkdtemp(prefix="fit-floor-", dir=ctx.TESTDIR)
    with ctx.not_checking():
        zero_op_floor(ctx, tmp)

        # ---------- 1. External edit -> reopen -> floor copy & journal -> 25 ops -> rebuild ----------
        p = model(tmp, "external-reopen")
        s, base_ops = three_boards(p)
        s.close()

        add_freecad_cube(p, "WorkshopCube")
        s = Session(p)
        check("reopen after FreeCAD edit: external, undo_floor=6, floor copy captured in memory",
              s.external and s.undo_floor == 6 and s._floor_bytes is not None
              and os.listdir(os.path.dirname(p)) == ["m.FCStd"],
              (s.external, s.undo_floor, s._floor_bytes is not None, os.listdir(os.path.dirname(p))))
        floor_sha = sha256_bytes(s._floor_bytes)
        check("... floor_copy matches the floor bytes' sha and undo_floor",
              s.floor_copy == {"sha256": floor_sha, "ops": 6}, s.floor_copy)
        s.save()
        j = read_journal(p)
        check("... saved NapkinJournal records floor_copy matching embedded NapkinFloor.FCStd",
              j is not None and j.get("floor_copy") == {"sha256": floor_sha, "ops": 6} and j.get("floor") == 6
              and floor_entry(p) is not None and sha256_bytes(floor_entry(p)) == floor_sha
              and os.listdir(os.path.dirname(p)) == ["m.FCStd"],
              j and (j.get("floor_copy"), j.get("floor"), os.listdir(os.path.dirname(p))))

        more = extra_25_ops(4)
        how, _ = s.sync(base_ops + more)
        check("25 new ops apply on top of FreeCAD's edit (15 boards + cube)",
              len(s.model.bodies()) == 15 and has_label(s.doc, "WorkshopCube"),
              (how, len(s.model.bodies()), has_label(s.doc, "WorkshopCube")))

        how, _ = s.sync(base_ops + more[:2])
        check("sync back to the first 2 new ops rebuilds from the floor copy",
              how == "rebuilt" and s.undo_floor == 6 and s.session_base == 6,
              (how, s.undo_floor, s.session_base))
        check("... FreeCAD's cube survives the rebuild and boards are b1..b4",
              has_label(s.doc, "WorkshopCube") and sorted(s.model.bodies()) == ["b1", "b2", "b3", "b4"]
              and len(s.applied) == 8,
              (has_label(s.doc, "WorkshopCube"), sorted(s.model.bodies()), len(s.applied)))

        s.save()
        check("saving after a floor-copy rebuild preserves embedded floor copy",
              floor_entry(p) is not None and sha256_bytes(floor_entry(p)) == floor_sha
              and read_journal(p).get("floor_copy") == {"sha256": floor_sha, "ops": 6})
        s.close()

        # Reopen after save: floor_copy comes from NapkinJournal and still supports rebuild across restarts.
        s = Session(p)
        check("reopen after save: not external, keeps cube, b1..b4, undo_floor=6, floor_copy from .FCStd",
              not s.external and has_label(s.doc, "WorkshopCube")
              and sorted(s.model.bodies()) == ["b1", "b2", "b3", "b4"]
              and s.undo_floor == 6 and s.floor_copy == {"sha256": floor_sha, "ops": 6},
              (s.external, s.undo_floor, s.floor_copy))
        how, _ = s.sync(base_ops)
        check("rebuild across a restart (below session_base) keeps FreeCAD's cube and b1..b3",
              how == "rebuilt" and has_label(s.doc, "WorkshopCube")
              and sorted(s.model.bodies()) == ["b1", "b2", "b3"] and s.undo_floor == 6 and s.session_base == 6,
              (how, has_label(s.doc, "WorkshopCube"), sorted(s.model.bodies())))
        s.close()

        # FreeCAD save on top of a file carrying NapkinFloor.FCStd: FreeCAD may drop it; newer edit becomes the floor.
        add_freecad_cube(p, "NewerFreeCADCube")
        s = Session(p)
        check("FreeCAD save on top of floor-carrying .FCStd opens external with newer floor",
              s.external and s.undo_floor == 8 and has_label(s.doc, "NewerFreeCADCube")
              and s.floor_copy is not None and s.floor_copy["sha256"] != floor_sha,
              (s.external, s.undo_floor, s.floor_copy))
        s.sync(base_ops + more)
        how, _ = s.sync(base_ops + more[:2])
        check("... rebuild past 20 steps keeps NewerFreeCADCube",
              how == "rebuilt" and has_label(s.doc, "NewerFreeCADCube") and sorted(s.model.bodies()) == ["b1", "b2", "b3", "b4"])
        s.close()

        # ---------- 2. Outside save while open (reload_outside) -> 25 ops -> rebuild ----------
        p = model(tmp, "reload-outside")
        s, base_ops = three_boards(p)

        add_freecad_cube(p, "ReloadCube")
        s.reload_outside()
        check("reload_outside captures the floor copy in memory without writing sidecars",
              s._floor_bytes is not None and s.undo_floor == 6
              and s.floor_copy == {"sha256": sha256_bytes(s._floor_bytes), "ops": 6}
              and os.listdir(os.path.dirname(p)) == ["m.FCStd"],
              (s._floor_bytes is not None, s.undo_floor, s.floor_copy, os.listdir(os.path.dirname(p))))
        floor_sha = sha256_bytes(s._floor_bytes)

        more = extra_25_ops(4)
        s.sync(base_ops + more)
        how, _ = s.sync(base_ops + more[:2])
        check("after reload_outside, rebuild past 20 undo steps keeps FreeCAD's cube and b1..b4",
              how == "rebuilt" and has_label(s.doc, "ReloadCube")
              and sorted(s.model.bodies()) == ["b1", "b2", "b3", "b4"]
              and s.undo_floor == 6 and s.session_base == 6,
              (how, has_label(s.doc, "ReloadCube"), sorted(s.model.bodies())))
        s.save()
        check("saving after reload_outside rebuild writes model path and embeds floor copy",
              floor_entry(p) is not None and sha256_bytes(floor_entry(p)) == floor_sha)
        s.close()

        # ---------- 3. Deleted or tampered floor copy -> OpError and document unchanged ----------
        for mode in ("deleted", "tampered"):
            p = model(tmp, "missing-" + mode)
            s, base_ops = three_boards(p)
            s.close()
            add_freecad_cube(p, "GuardedCube")
            s = Session(p)
            more = extra_25_ops(4)
            s.sync(base_ops + more)
            before_doc = s.doc.Name
            before_bodies = sorted(s.model.bodies())
            before_applied = [e["id"] for e in s.applied]
            if mode == "deleted":
                s._floor_bytes = None
            else:
                s._floor_bytes = s._floor_bytes + b"x"
            err = None
            try:
                s.sync(base_ops + more[:2])
            except OpError as e:
                err = str(e)
            check(f"{mode} floor copy: rebuild raises OpError with the exact message",
                  err == MISSING_MSG, err)
            check(f"{mode} floor copy: document and applied ops stay unchanged",
                  s.doc is not None and s.doc.Name == before_doc
                  and sorted(s.model.bodies()) == before_bodies
                  and [e["id"] for e in s.applied] == before_applied
                  and has_label(s.doc, "GuardedCube"),
                  (s.doc and s.doc.Name, len(s.model.bodies()), len(s.applied)))
            s.close()

        # Legacy journal without floor_copy field reads as no copy and refuses rebuild safely.
        p = model(tmp, "legacy-no-floor-copy")
        s, base_ops = three_boards(p)
        s.close()
        add_freecad_cube(p, "LegacyCube")
        s = Session(p)
        s.sync(base_ops + board(4))
        s.save()
        s.close()
        j = read_journal(p)
        j.pop("floor_copy", None)
        write_meta_journal(p, j)
        s = Session(p)
        check("a journal without floor_copy reads as no copy",
              not s.external and s.undo_floor == 6 and s.floor_copy is None,
              (s.external, s.undo_floor, s.floor_copy))
        before_bodies = sorted(s.model.bodies())
        err = None
        try:
            s.sync(base_ops)
        except OpError as e:
            err = str(e)
        check("... rebuild without journal floor_copy raises OpError and leaves document unchanged",
              err == MISSING_MSG and sorted(s.model.bodies()) == before_bodies and has_label(s.doc, "LegacyCube"),
              (err, sorted(s.model.bodies())))
        s.close()

        # ---------- 4. Model never edited outside: no floor copy, rebuild works as today ----------
        p = model(tmp, "never-edited")
        s, base_ops = three_boards(p)
        s.close()
        s = Session(p)
        check("model never edited outside: no floor copy entry, no floor_copy in journal",
              not s.external and s.undo_floor == 0 and s.floor_copy is None
              and floor_entry(p) is None
              and "floor_copy" not in read_journal(p),
              (s.external, s.undo_floor, s.floor_copy, floor_entry(p) is not None))
        more = extra_25_ops(4)
        s.sync(base_ops + more)
        how, _ = s.sync(base_ops + more[:2])
        check("... rebuild past 20 undo steps works as today and writes no floor copy",
              how == "rebuilt" and sorted(s.model.bodies()) == ["b1", "b2", "b3", "b4"]
              and s.undo_floor == 0 and floor_entry(p) is None,
              (how, sorted(s.model.bodies()), floor_entry(p) is not None))
        s.save()
        check("... saving still leaves no floor copy and no floor_copy field",
              floor_entry(p) is None and "floor_copy" not in read_journal(p))
        s.close()
        with closing(Session(p)) as s:
            how, _ = s.sync([])
            check("undo to zero after reopening a Napkin-only model rebuilds an empty document",
                  how == "rebuilt" and not s.model.bodies(), (how, sorted(s.model.bodies())))

        # ---------- 5. Legacy fit op in floor entries + floor_copy rebuild ----------
        p = model(tmp, "legacy-fit-floor")
        s = Session(p)
        fit_base = board(1) + board(2)
        fit_base[2]["plane"]["origin"] = [0, 0, 100]  # b2 above b1
        fit_op = {"id": "fit1", "type": "fit", "body": "b1", "target_body": "b2", "axis": 2,
                  "face": {"normal": [0.0, 0.0, -1.0], "point": [0.0, 0.0, 100.0]}, "fit_mode": 0}
        s.sync(fit_base + [fit_op])
        s.save()
        s.close()

        add_freecad_cube(p, "FitFloorCube")
        # Rewrite NapkinJournal before reopen so the floor entry is a legacy property_edit plane_fit.
        j_raw = read_journal(p)
        j_raw["ops"][-1] = {"id": "fit1", "type": "property_edit", "mode": "plane_fit",
                            "body": "b1", "target_body": "b2", "axis": 2, "face": 4, "fit_mode": 0}
        write_meta_journal(p, j_raw, update_sha=False)

        old_err = ""
        try:
            Session(p).close()
        except OpError as e:
            old_err = str(e)
        check("legacy fit in floor entries is rejected on open until updated",
              old_err == OLD_FILE_MSG, old_err)
        uof.update_paths([p])

        s = Session(p)
        check("updated fit in floor entries opens cleanly",
              s.external and s.undo_floor == 5 and s.applied[-1]["op"] == fit_op,
              (s.external, s.undo_floor, s.applied[-1]["op"]))
        more = extra_25_ops(4)
        s.sync(fit_base + [fit_op] + more)
        how, _ = s.sync(fit_base + [fit_op] + more[:2])
        check("rebuild from floor copy keeps upgraded fit floor entry and FreeCAD cube",
              how == "rebuilt" and has_label(s.doc, "FitFloorCube") and s.applied[4]["op"] == fit_op,
              (how, has_label(s.doc, "FitFloorCube"), s.applied[4]["op"]))
        s.close()
