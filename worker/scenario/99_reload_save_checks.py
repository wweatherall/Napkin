"""A36, A38: an open Session adopts the revision and geometry FreeCAD actually saved."""

from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import zipfile

import FreeCAD as App

from common import OpError
from scenario.context import snap
from session import Session, read_journal, sha256_bytes
from test_link import board_ops, freecad_save, fresh_model


BASE = board_ops(300)
EXTRA = board_ops(200, rid="r2", bid="b2", origin=(400, 0, 0))
HIDE = {"id": "hide-board", "type": "hide", "targets": ["b1"]}


def edited_older_save(ctx):
    path = fresh_model(ctx.TESTDIR, "take-freecad-save")
    folder = Path(path).parent
    older = folder / "freecad-start.FCStd"
    unsaved = {"id": "p2_" + "2" * 32, "type": "set_material", "targets": ["b2"], "material": "black-walnut"}
    rejected = {"id": "hide-missing", "type": "hide", "targets": ["missing-board"]}
    displaced = EXTRA + [unsaved]
    with closing(Session(path)) as s:
        kept = BASE + [HIDE]
        s.sync(kept)
        # FreeCAD can save its visibility separately from Napkin's hidden flag.
        s.model.body("b1").Visibility = True
        s.save(folder)
        shutil.copyfile(path, older)
        with ctx.affects("b1"):
            s.sync(kept + EXTRA)
        s.save(folder)
        s.sync(kept + displaced + [rejected])
        old_doc = s.doc.Name
        freecad_save(str(older), NapkinUnits="in-frac:1/16")
        os.replace(older, path)
        first_second = datetime.now().replace(microsecond=0)
        outdir = folder / "reload-export"
        result = s.reload_outside(outdir, write_boards=True)
        last_second = datetime.now().replace(microsecond=0)
        ctx.check("reload binds the replacement document to the model file",
                  s.doc.FileName == path, s.doc.FileName)
        ctx.check("reload closes the superseded live document", old_doc not in App.listDocuments())
        ctx.check("reload keeps the revision counter when FreeCAD saved an older revision", s.rev == 2, s.rev)
        ctx.check("reload takes its display units from FreeCAD's save", s.units == "in-frac:1/16", s.units)
        ctx.check("reload forgets the autosave rebuild points for the previous document", not s._autosaves)
        ctx.check("reload uses the file's revision as the only fallback history",
                  set(s.rev_ops) == {1} and [e["op"] for e in s.rev_ops[1]] == kept)
        board = snap(s)["boards"]["b1"]
        ctx.check("a hidden board stays hidden after FreeCAD's save",
                  board["hidden"] and not board["shown"][0], board)
        ctx.check("reload exports FreeCAD's boards and reports changed and removed boards",
                  result["changed"] == ["b1"] and result["removed"] == ["b2"]
                  and [row["id"] for row in result["boards"]] == ["b1"]
                  and result["boards"][0]["hidden"]
                  and json.loads((outdir / "bodies.json").read_text()) == result["boards"]
                  and board["box"][5] == 30.0, result)
        refused = False
        try:
            s.sync(BASE)
        except OpError as err:
            refused = "file was changed in FreeCAD" in str(err)
        ctx.check("after FreeCAD's save, undo stops at its change",
                  refused and s.undo_floor == len(kept) and s.session_base == len(kept)
                  and snap(s)["boards"]["b1"] == board)

        s.save(folder)
        with zipfile.ZipFile(path) as model_file:
            floor_bytes = (model_file.read("NapkinFloor.FCStd")
                           if "NapkinFloor.FCStd" in model_file.namelist() else None)
        ctx.check("the next save embeds the floor snapshot of FreeCAD's edit",
                  floor_bytes is not None and s.floor_copy == {"sha256": sha256_bytes(floor_bytes), "ops": len(kept)})
        dropped = read_journal(path)["dropped"]
        ctx.check("actions missing from FreeCAD's save are journaled with the source revision and reload time",
                  result["dropped"] == displaced and [entry["op"] for entry in dropped] == displaced
                  and all(entry["after_rev"] == 1
                          and first_second <= datetime.fromisoformat(entry["at"]) <= last_second for entry in dropped),
                  dropped)

        # The user reapplies the displaced actions with their original IDs.
        with ctx.not_checking():
            s.sync(kept + displaced)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("reopening keeps the same action ID in the applied and displaced histories when it was reapplied",
                  [e["op"] for e in s.applied] == kept + displaced and s.dropped == dropped)


def reload_new_native_ids(ctx):
    path = fresh_model(ctx.TESTDIR, "take-freecad-native-ids")
    edited = str(Path(path).with_name("edited.FCStd"))
    with closing(Session(path)) as s, closing(Session(edited)) as other:
        s.sync(BASE)
        s.save()
        other.sync(BASE + EXTRA)
        other.save()
    freecad_save(edited, NapkinJournal=None, NapkinRev="3")
    with closing(Session(path)) as s:
        folder = Path(path).parent
        s.save(folder)
        glb = folder / "model.glb"
        old_glb = glb.read_bytes()
        s.set_units("mm:1")
        old_doc = s.doc.Name
        docs = set(App.listDocuments())
        os.replace(edited, path)
        # A file where the output directory belongs makes export fail after staging the reload.
        blocked = Path(path).with_name("blocked-output")
        blocked.touch()
        failed = False
        try:
            s.reload_outside(blocked)
        except FileExistsError:
            failed = True
        active = App.activeDocument()
        ctx.check("when reload export fails, the live document and its ID reservations stay intact",
                  failed and set(App.listDocuments()) == docs and active is not None and active.Name == old_doc
                  and s.doc.Name == old_doc and set(s.model.bodies()) == {"b1"} and "b2" not in s.ids.reserved)
        s.reload_outside()
        ctx.check("reload names the replacement document after the model",
                  s.doc.Label == Path(path).stem, s.doc.Label)
        ctx.check("reload reserves IDs found in the native file even without its Napkin journal",
                  {"r2", "b2"} <= s.ids.reserved and set(s.model.bodies()) == {"b1", "b2"})
        ctx.check("reload adopts a newer FreeCAD revision and records the file as already read",
                  s.rev == 3 and not s.dirty and not s.external and s.outside_sig() is None
                  and s.same_bytes(s.disk_sig()))
        s.save(folder)
        ctx.check("the next save refreshes the render to reflect FreeCAD's edit", glb.read_bytes() != old_glb)


def run(ctx):
    edited_older_save(ctx)
    reload_new_native_ids(ctx)
