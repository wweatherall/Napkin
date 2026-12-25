"""T196: test_floor_copy.py's checks (A38, A42) under their own names: rebuilding past FreeCAD's undo steps keeps
FreeCAD's edits. The invariant checker is off: FreeCAD's own objects appear beside the boards.
H468: a save keeps a checkpoint of an earlier point in its history (NapkinCheckpoint.FCStd, a stored zip of deltas), and the first undo after
reopening rebuilds from it only when it is a prefix of the target and at or above the floor. That part runs with the
checker on (no FreeCAD objects), so --deep compares each of its syncs with a fresh build and a reopened save."""
from contextlib import closing
from dataclasses import replace
import io
import json
import os
import shutil
import tempfile
import zipfile

import FreeCAD as App

import update_old_files as uof
from common import OpError
from session import (ANCHOR_GAP, CHECKPOINT_MEMBER, OLD_FILE_MSG, Session, checkpoint_from_delta,
                     finalize_fcstd, no_backups, read_journal, sha256_bytes, write_meta_journal)
from test_link import freecad_save

requires = ()
MISSING_MSG = "can't undo past the FreeCAD edit: its copy is missing"


def floor_entry(path):
    with zipfile.ZipFile(path, "r") as z:
        return z.read("NapkinFloor.FCStd") if "NapkinFloor.FCStd" in z.namelist() else None


def checkpoint_entry(path):
    """The deltas a file holds: {"<ops>.zip": bytes}, empty when it holds none."""
    with zipfile.ZipFile(path, "r") as z:
        if CHECKPOINT_MEMBER not in z.namelist():
            return {}
        with zipfile.ZipFile(io.BytesIO(z.read(CHECKPOINT_MEMBER))) as box:
            return {n: box.read(n) for n in box.namelist()}


def checkpoint_ops(path):
    return [cp.get("ops") for cp in read_journal(path).get("checkpoints") or ()]


def empty_replay(ops):
    """The boards an empty document reaches by replaying `ops`: what every rebuild must equal."""
    with closing(Session(None)) as fresh:
        fresh.sync(ops)
        return fresh.board_marks()


def paint(n, body, material):
    return {"id": f"pt{n}", "type": "set_material", "targets": [body], "material": material}


def saved_checkpoint(ctx, tmp):
    """H468: each save keeps the newest earlier point of its own history inside the file, and an older one, the anchor;
    after reopening, an undo into that history rebuilds from the newest one at or before its target (bounds, volumes,
    area, wood and hidden equal the empty replay's), and never from one that isn't a prefix of the target. Each is
    stored as a delta: only the members the file itself doesn't hold."""
    check = ctx.check
    p = model(tmp, "checkpoint")
    ops = board(1) + board(2) + board(3) + [paint(1, "b1", "black-walnut"), paint(2, "b2", "black-cherry")]
    with closing(Session(p)) as s:
        for n in (6, 7, 8):                 # one autosave per action, as the window's idle saves make them
            s.sync(ops[:n])
            s.save()
        first = [rp.data for rp in s.session_restore_points() if rp.ops == 6]
    j = read_journal(p)
    deltas = checkpoint_entry(p)
    check("a save keeps the previous save's copy and the anchor before it as checkpoints, named in the journal",
          checkpoint_ops(p) == [6, 7] and sorted(deltas) == ["6.zip", "7.zip"]
          and "checkpoint" not in j, (j.get("checkpoints"), sorted(deltas)))
    with zipfile.ZipFile(p) as z:
        info = z.getinfo(CHECKPOINT_MEMBER)
        whole = checkpoint_from_delta(z, deltas["6.zip"], j["checkpoints"][0]["manifest"])
        file_members = len(z.namelist())
    with zipfile.ZipFile(io.BytesIO(deltas["6.zip"])) as dz:
        own = [n for n in dz.namelist() if n.startswith("m/")]
    with zipfile.ZipFile(io.BytesIO(whole)) as inner:
        names = inner.namelist()
        with zipfile.ZipFile(io.BytesIO(first[0])) as orig:
            same = orig.namelist() == names and all(orig.read(n) == inner.read(n) for n in names)
    check("... stored, not compressed again, and made whole equals FreeCAD's own save of that point, member for member",
          info.compress_type == zipfile.ZIP_STORED and same and "Document.xml" in names
          and not any(n.startswith(("NapkinCheckpoint", "NapkinFloor")) for n in names), names)
    check("... holding only the members the file doesn't (the shapes the paint left alone are the file's)",
          "m/Document.xml" in own and len(own) < len(names) < file_members, (len(own), len(names), file_members))

    with closing(Session(p)) as s:
        check("reopening offers both checkpoints as rebuild starting points",
              [rp.ops for rp in s.session_restore_points()] == [6, 7] and s.session_base == 8,
              [rp.ops for rp in s.session_restore_points()])
        how, _ = s.sync(ops[:7])
        check("the first undo into the history from before opening rebuilds from the newest checkpoint, replaying nothing",
              how == "rebuilt" and s.session_base == 7, (how, s.session_base))
        check("... and equals the empty replay", s.board_marks() == empty_replay(ops[:7]), s.board_marks())

    with closing(Session(p)) as s:
        how, _ = s.sync(ops[:6])
        check("a deeper undo after reopening rebuilds from the anchor, not from empty",
              how == "rebuilt" and s.session_base == 6 and s.board_marks() == empty_replay(ops[:6]),
              (how, s.session_base))

    with closing(Session(p)) as s:
        how, _ = s.sync(ops[:5])
        check("an undo to before both checkpoints can't start from them: it replays from empty",
              how == "rebuilt" and s.session_base == 0 and s.board_marks() == empty_replay(ops[:5]),
              (how, s.session_base))

    # A target that leaves the checkpoints' history: same length as the anchor, other wood on b1 where b3's pull was.
    # A checkpoint used on its length alone would keep b3's pull.
    other = ops[:5] + [paint(9, "b1", "white-oak")]
    with closing(Session(p)) as s:
        how, _ = s.sync(other)
        check("a checkpoint that isn't a prefix of the target is never used: the rebuild equals the empty replay",
              how == "rebuilt" and s.session_base == 0 and s.board_marks() == empty_replay(other),
              (how, s.session_base, s.board_marks().get("b1")))
        s.save()
        check("... and the next save keeps no checkpoint from the history it left",
              "checkpoints" not in read_journal(p) and not checkpoint_entry(p), read_journal(p).get("checkpoints"))

    # A journal naming a checkpoint whose manifest doesn't match is no starting point; nor is a delta that points at a
    # member the file no longer holds.
    p2 = model(tmp, "checkpoint-tampered")
    with closing(Session(p2)) as s:
        for n in (6, 7, 8):
            s.sync(ops[:n])
            s.save()
    j = read_journal(p2)
    for cp in j["checkpoints"]:
        cp["manifest"] = "0" * 64
    write_meta_journal(p2, j)
    with closing(Session(p2)) as s:
        check("a checkpoint whose manifest doesn't match the journal isn't offered",
              not s.external and not s.session_restore_points(), (s.external, len(s.session_restore_points())))
    p3 = model(tmp, "checkpoint-member-gone")
    with closing(Session(p3)) as s:
        for n in (6, 7, 8):
            s.sync(ops[:n])
            s.save()
    with zipfile.ZipFile(p3) as z:
        members = {i.filename: z.read(i.filename) for i in z.infolist()}
    delta = checkpoint_entry(p3)["7.zip"]
    with zipfile.ZipFile(io.BytesIO(delta)) as dz:
        listed = [name for name, _ in json.loads(dz.read("manifest.json")) if "m/" + name not in dz.namelist()]
    with zipfile.ZipFile(p3, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data + b" " if name == listed[0] else data)
    with zipfile.ZipFile(p3) as z:
        gone = checkpoint_from_delta(z, delta, read_journal(p3)["checkpoints"][1]["manifest"])
    check("a delta whose shared member changed in the file can't be made whole", gone is None, listed[:1])

    # A delta damaged with the file's own checksums still valid (an unknown compression method) is no starting point,
    # and never stops the file opening.
    p4 = model(tmp, "checkpoint-damaged")
    with closing(Session(p4)) as s:
        for n in (6, 7, 8):
            s.sync(ops[:n])
            s.save()
    with zipfile.ZipFile(p4) as z:
        members = {i.filename: z.read(i.filename) for i in z.infolist()}
    box = bytearray(members[CHECKPOINT_MEMBER])
    for sig, at in ((b"PK\x01\x02", 10), (b"PK\x03\x04", 8)):    # the first delta claims compression method 99
        k = bytes(box).find(sig) + at
        box[k:k + 2] = b"\x63\x00"
    members[CHECKPOINT_MEMBER] = bytes(box)
    with zipfile.ZipFile(p4, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_STORED if name == CHECKPOINT_MEMBER else None)
    try:
        with closing(Session(p4)) as s:
            opened = [rp.ops for rp in s.session_restore_points()]
    except Exception as e:
        opened = f"{type(e).__name__}: {e}"
    check("a damaged delta isn't offered, the other still is, and the file opens", opened == [7], opened)

    # A file saved before deltas: one whole copy in NapkinCheckpoint.FCStd, named in the journal by its hash.
    p4 = model(tmp, "checkpoint-whole")
    with closing(Session(p4)) as s:
        for n in (7, 8):
            s.sync(ops[:n])
            s.save()
        data = s.session_restore_points()[0].data
    with zipfile.ZipFile(p4) as z:
        members = {i.filename: z.read(i.filename) for i in z.infolist() if i.filename != CHECKPOINT_MEMBER}
    with zipfile.ZipFile(p4, "w", zipfile.ZIP_DEFLATED) as z:
        for name, raw in members.items():
            z.writestr(name, raw)
        z.writestr(CHECKPOINT_MEMBER, data, compress_type=zipfile.ZIP_STORED)
    j = read_journal(p4)
    del j["checkpoints"]
    j["checkpoint"] = {"sha256": sha256_bytes(data), "ops": 7}
    write_meta_journal(p4, j)
    with closing(Session(p4)) as s:
        how, _ = s.sync(ops[:7])
        check("a whole checkpoint from before deltas still opens as a starting point",
              how == "rebuilt" and s.session_base == 7 and s.board_marks() == empty_replay(ops[:7]),
              (how, s.session_base))


def anchor_moves(ctx, tmp):
    """The anchor stays from ANCHOR_GAP / 2 to ANCHOR_GAP ops behind the newest checkpoint: when it falls further
    behind it moves up to a point kept from about halfway, and never collapses onto the newest."""
    check = ctx.check
    p = model(tmp, "checkpoint-anchor")
    ops = board(1) + [paint(i, "b1", ("black-walnut", "black-cherry")[i % 2]) for i in range(ANCHOR_GAP + 12)]
    behind = []
    with closing(Session(p)) as s:
        for n in range(2, len(ops) + 1):
            s.sync(ops[:n])
            s.save()
            cps = checkpoint_ops(p)
            if len(cps) == 2:
                behind.append(cps[1] - cps[0])
    check("the anchor moved up and stayed within its gap",
          behind and max(behind) <= ANCHOR_GAP and behind[-1] >= ANCHOR_GAP // 2 - 1 and min(behind[-5:]) > 1,
          behind[-12:])

    # A jump (a redo of many ops) never drops the anchor: the save after it still offers an older point.
    p2 = model(tmp, "checkpoint-anchor-jump")
    seen = []
    with closing(Session(p2)) as s:
        for n in (2, 5, ANCHOR_GAP + 8, len(ops)):
            s.sync(ops[:n])
            s.save()
            seen.append(checkpoint_ops(p2))
    check("after a jump the save still offers an older point beside the newest",
          seen[-1] and len(seen[-1]) == 2 and seen[-1][0] < seen[-1][1] == ANCHOR_GAP + 8, seen)


def checkpoint_and_floor(ctx, tmp):
    """H468: a FreeCAD edit floor wins over a saved checkpoint, and one saved past the floor keeps FreeCAD's edit."""
    check = ctx.check
    p = model(tmp, "checkpoint-floor")
    ops = board(1) + board(2) + board(3) + [paint(1, "b1", "black-walnut"), paint(2, "b2", "black-cherry")]
    with closing(Session(p)) as s:
        for n in (6, 7):
            s.sync(ops[:n])
            s.save()
    check("the file carries a checkpoint before FreeCAD edits it", checkpoint_ops(p) == [6])
    add_freecad_cube(p, "CheckpointCube")
    with closing(Session(p)) as s:
        check("a model edited in FreeCAD keeps its floor and offers no checkpoint",
              s.external and s.undo_floor == 7 and not s.session_restore_points(),
              (s.external, s.undo_floor, len(s.session_restore_points())))
        err = None
        try:
            s.sync(ops[:6])
        except OpError as e:
            err = str(e)
        check("... so undo below the floor is refused, not rebuilt from the old checkpoint",
              err is not None and "can't take back" in err and has_label(s.doc, "CheckpointCube"), err)
        s.save()
        check("... and its first save keeps no checkpoint from before the edit",
              "checkpoints" not in read_journal(p) and not checkpoint_entry(p))
        for n in (7, 8):
            s.sync(ops[:n])
            s.save()
    check("a save past the floor keeps a checkpoint at the floor",
          checkpoint_ops(p) == [7] and read_journal(p).get("floor") == 7)
    with closing(Session(p)) as s:
        how, _ = s.sync(ops[:7])
        check("undo to the floor after reopening rebuilds from the checkpoint and keeps FreeCAD's cube",
              how == "rebuilt" and s.session_base == 7 and has_label(s.doc, "CheckpointCube")
              and sorted(s.model.bodies()) == ["b1", "b2", "b3"], (how, s.session_base))


def board(n, w=200):
    return [{"id": f"r{n}", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, n * 300, 0]}, "size": [w, 100]},
            {"id": f"pp{n}", "type": "new_board", "target": {"rect": f"r{n}"}, "distance": 18, "body": f"b{n}"}]


def extra_25_ops(start=4):
    """25 ok ops (> FreeCAD's 20 undo steps): 12 new boards (24 ops) + 1 paint op."""
    ops = []
    for n in range(start, start + 12):
        ops += board(n)
    ops.append(paint(start, f"b{start}", "black-walnut"))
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
    freecad_save(native, NapkinJournal=None, NapkinRev=None, NapkinContentSha256=None, NapkinSaveSha256=None)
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
                s.drop_session_restore_points()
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
        s.restore_points = [rp for rp in s.restore_points if rp.reason != "wall"]
        how, _ = s.sync([])
        check("zero-op floor rebuild prefers a fitting autosave even when the floor copy is missing",
              how == "rebuilt" and s.board_marks() == reloaded, (how, s.board_marks()))


def run(ctx):
    check = ctx.check
    tmp = tempfile.mkdtemp(prefix="fit-floor-", dir=ctx.TESTDIR)
    saved_checkpoint(ctx, tmp)
    anchor_moves(ctx, tmp)
    with ctx.not_checking():
        checkpoint_and_floor(ctx, tmp)
        zero_op_floor(ctx, tmp)

        # ---------- 1. External edit -> reopen -> floor copy & journal -> 25 ops -> rebuild ----------
        p = model(tmp, "external-reopen")
        s, base_ops = three_boards(p)
        s.close()

        add_freecad_cube(p, "WorkshopCube")
        s = Session(p)
        wp = s.restore_point("wall")
        check("reopen after FreeCAD edit: external, undo_floor=6, wall restore point captured in memory",
              s.external and s.undo_floor == 6 and wp is not None and wp.ops == 6 and wp.until == "replaced"
              and os.listdir(os.path.dirname(p)) == ["m.FCStd"],
              (s.external, s.undo_floor, wp is not None, os.listdir(os.path.dirname(p))))
        floor_sha = sha256_bytes(wp.data)
        check("... wall record matches the wall restore point's sha and undo_floor",
              s._wall_record() == {"sha256": floor_sha, "ops": 6}, s._wall_record())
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

        # Reopen after save: wall restore point comes from NapkinJournal and still supports rebuild across restarts.
        s = Session(p)
        check("reopen after save: not external, keeps cube, b1..b4, undo_floor=6, floor_copy from .FCStd",
              not s.external and has_label(s.doc, "WorkshopCube")
              and sorted(s.model.bodies()) == ["b1", "b2", "b3", "b4"]
              and s.undo_floor == 6 and s._wall_record() == {"sha256": floor_sha, "ops": 6},
              (s.external, s.undo_floor, s._wall_record()))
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
              and s._wall_record() is not None and s._wall_record()["sha256"] != floor_sha,
              (s.external, s.undo_floor, s._wall_record()))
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
        wp = s.restore_point("wall")
        check("reload_outside captures the wall restore point in memory without writing sidecars",
              wp is not None and s.undo_floor == 6
              and s._wall_record() == {"sha256": sha256_bytes(wp.data), "ops": 6}
              and os.listdir(os.path.dirname(p)) == ["m.FCStd"],
              (wp is not None, s.undo_floor, s._wall_record(), os.listdir(os.path.dirname(p))))
        floor_sha = sha256_bytes(wp.data)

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
                s.restore_points = [rp for rp in s.restore_points if rp.reason != "wall"]
            else:
                s.restore_points = [replace(rp, data=rp.data + b"x") if rp.reason == "wall" else rp
                                    for rp in s.restore_points]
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
              not s.external and s.undo_floor == 6 and s._wall_record() is None and s.restore_point("wall") is None,
              (s.external, s.undo_floor, s._wall_record()))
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
              not s.external and s.undo_floor == 0 and s._wall_record() is None and s.restore_point("wall") is None
              and floor_entry(p) is None
              and "floor_copy" not in read_journal(p),
              (s.external, s.undo_floor, s._wall_record(), floor_entry(p) is not None))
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
