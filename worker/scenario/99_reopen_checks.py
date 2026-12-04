"""A36, A38, A45: opening an atomic save or a document that FreeCAD has saved."""

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import zipfile

import FreeCAD as App

from common import OpError
from scenario.context import snap
from session import Session, read_journal
from test_link import board_ops, freecad_save, fresh_model, unreadable


BASE = board_ops(300)
EXTRA = board_ops(200, rid="r2", bid="b2", origin=(400, 0, 0))


def saved_journal(ctx):
    path = fresh_model(ctx.TESTDIR, "reopen-journal")
    board_id = "b31_" + "1" * 32
    abandoned = board_ops(180, rid="r3", bid=board_id, origin=(700, 0, 0))
    failed = {"id": "hide-missing", "type": "hide", "targets": ["missing-board"]}
    with closing(Session(path)) as s:
        s.set_units("in-frac:1/16")
        s.sync(BASE + abandoned)
        s.sync(BASE + [failed])
        failed_before_save = s.status()[-1]["status"] == "failed"
        s.save()
    glb = Path(path).with_name("model.glb")
    glb.write_bytes(b"stale render")
    with closing(Session(path)) as s:
        ctx.check("reopening leaves actions that failed out of the applied history",
                  failed_before_save and [e["op"] for e in s.applied] == BASE
                  and set(s.model.bodies()) == {"b1"}, s.status())
        ctx.check("reopening restores the saved revision and display units",
                  s.rev == 1 and s.units == "in-frac:1/16" and not s.external)
        ctx.check("reopening sets the boundary for undo across sessions",
                  s.session_base == len(BASE) and s.sync([])[0] == "rebuilt" and not s.model.bodies())
        s.sync(BASE)
        collision = False
        try:
            s.sync(BASE + board_ops(200, rid="r4", bid=board_id, origin=(400, 0, 0)))
        except OpError as err:
            collision = str(err) == f"ID collision: {board_id}"
        ctx.check("reopening remembers who owns a board ID after the board was undone",
                  collision and board_id in s.ids.reserved and set(s.model.bodies()) == {"b1"})
    # Save without syncing, so this uses the render invalidation that happens on reopen.
    with closing(Session(path)) as s:
        s.save(glb.parent)
        ctx.check("reopening makes the next save replace a stale render", glb.read_bytes()[:4] == b"glTF")


def reopened_floor(ctx):
    path = fresh_model(ctx.TESTDIR, "reopen-floor")
    with closing(Session(path)) as s:
        s.sync(BASE)
        s.save()
    freecad_save(path)
    with closing(Session(path)) as s:
        ctx.check("opening a FreeCAD save protects all edits it already contains",
                  s.external and s.undo_floor == len(BASE) and snap(s)["boards"]["b1"]["box"][5] == 30.0)
        # A fresh replay cannot know about the native edit at the floor.
        with ctx.not_checking():
            s.sync(BASE + EXTRA)
        s.save()
    with closing(Session(path)) as s:
        with ctx.not_checking():
            how, _ = s.sync(BASE)
        ctx.check("reopening a Napkin save restores its recorded FreeCAD floor and allows later undo",
                  not s.external and s.undo_floor == len(BASE) and how == "rebuilt"
                  and set(s.model.bodies()) == {"b1"} and snap(s)["boards"]["b1"]["box"][5] == 30.0)


def resume_with_newer_journal(ctx):
    path = fresh_model(ctx.TESTDIR, "reopen-newer-journal")
    older = Path(path).with_name("older.FCStd")
    with closing(Session(path)) as s:
        s.sync(BASE)
        s.save()
        shutil.copyfile(path, older)
        s.sync(BASE + EXTRA)
        s.save()
        previous, _ = s.export(Path(path).parent / "before-reload", write_boards=False)
    journal = read_journal(path)
    # FreeCAD opened the older geometry. Store newer Napkin metadata through FreeCAD's own save.
    freecad_save(str(older), NapkinJournal=json.dumps(journal))
    os.replace(older, path)
    with closing(Session(path, outside_reload=True)) as s:
        ctx.check("resuming an outside reload does not treat newer journal actions as applied to older geometry",
                  s.rev == 2 and not s.applied and set(s.model.bodies()) == {"b1"})
        info = s.reload_outside(Path(path).parent / "reloaded", previous_boards=previous)
        ctx.check("resuming an outside reload keeps the newer revision and recovers its displaced actions",
                  s.rev == 2 and info["dropped"] == BASE + EXTRA and not s.applied)
        ctx.check("a resumed reload reports the changes from the window's last board list",
                  info["changed"] == ["b1"] and info["removed"] == ["b2"], info)
        s.save()
        dropped = read_journal(path)["dropped"]
    with closing(Session(path)) as s:
        ctx.check("reopening restores the list of actions displaced by FreeCAD",
                  [d["op"] for d in dropped] == BASE + EXTRA and s.dropped == dropped)


def open_then_reload(ctx):
    path = fresh_model(ctx.TESTDIR, "reopen-then-reload")
    with closing(Session(path)) as s:
        s.sync(BASE)
        s.save()
    with closing(Session(path)) as s:
        saw_saved_bytes = s.same_bytes(s.disk_sig())
        freecad_save(path, NapkinJournal=None)
        ctx.check("reopening records the file's bytes for detecting a later outside edit",
                  saw_saved_bytes and s.outside_sig() is not None and not s.same_bytes(s.outside_sig()))
        s.reload_outside()
        ctx.check("a later FreeCAD save without a journal can use the revision loaded at reopen",
                  [e["op"] for e in s.applied] == BASE and s.undo_floor == len(BASE))


def native_open(ctx):
    path = fresh_model(ctx.TESTDIR, "reopen-native-only")
    with closing(Session(path)) as s:
        s.sync(BASE)
        s.save()
    freecad_save(path, NapkinRev=None, NapkinJournal="[")
    with closing(Session(path)) as s:
        ctx.check("opening a native save with unusable Napkin metadata still reserves the native IDs",
                  s.external and s.rev == 0 and not s.applied and {"r1", "b1"} <= s.ids.reserved
                  and snap(s)["boards"]["b1"]["box"][5] == 30.0)

    path = fresh_model(ctx.TESTDIR, "reopen-damaged")
    with closing(Session(path)) as s:
        s.sync(BASE)
        s.save()
    freecad_save(path)
    with unreadable(path):
        docs = set(App.listDocuments())
        rejected = False
        try:
            with closing(Session(path, outside_reload=True)):
                pass
        except zipfile.BadZipFile:
            rejected = True
        ctx.check("resuming an outside reload rejects a damaged file before opening a document",
                  rejected and set(App.listDocuments()) == docs)


def run(ctx):
    saved_journal(ctx)
    reopened_floor(ctx)
    resume_with_newer_journal(ctx)
    open_then_reload(ctx)
    native_open(ctx)
