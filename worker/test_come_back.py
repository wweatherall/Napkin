"""A FreeCAD save read back as Napkin's actions (H639, T413, A69-A71). A small cabinet is built and saved; each edit a
person makes in FreeCAD (a Pad Length, a sketch datum, a pocket and a hole on a picked face, a fillet on a picked
edge, a board moved, a rename, a feature deleted, a tied length typed in) is made to a copy of the file, which is
put back over the model and reloaded. Each must come back as ordinary actions marked in_freecad, rebuild to the
same solid as FreeCAD's, and undo through them. A Thickness (no Napkin action), and a save mixing one with an
ordinary edit, stay whole as FreeCAD's: one floor, nothing translated (A71).

  freecadcmd worker/test_come_back.py        (TESTDIR=<folder> for its files)"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
import FreeCAD as App
from session import Session
from project_files import _same_solid

V = App.Vector
tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-come-back-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)
from test_freecad_edits import (EDITS, body_of, cabinet, chamfer, edit_in_freecad, face_named, mixed, pad_length,
                                pointed_hole, thickness)


def volumes(s):
    return {bid: round(s.model.board(o).world_shape().Volume, 3) for bid, o in s.model.bodies().items()}


def run(name, fn, board, mark_floor):
    path = os.path.join(tmp, name, "Cabinet.FCStd")
    ops = cabinet()
    s = Session(path, fresh=True)
    s.sync(ops)
    s.save()
    before = volumes(s)
    in_freecad_before = set(s.in_freecad)
    shapes = edit_in_freecad(path, fn)
    info = s.reload_outside()
    ids = info.get("in_freecad")
    if mark_floor:                                    # nothing Napkin can read: one step where undo stops (A71)
        check(f"{name}: kept whole as FreeCAD's", ids is None and s.undo_floor == len(s.applied) and not s.in_freecad,
              (ids, s.undo_floor, len(s.applied)))
        s.close()
        return
    check(f"{name}: read back as actions", bool(ids) or name == "delete", ids)
    check(f"{name}: history marks them in FreeCAD", set(ids or []) <= s.in_freecad and s.in_freecad != in_freecad_before
          or name == "delete", sorted(s.in_freecad))
    check(f"{name}: all actions ok, no floor", all(e["status"] == "ok" for e in s.applied) and s.undo_floor == 0,
          [(e["type"], e.get("message")) for e in s.applied if e["status"] != "ok"])
    if name == "tied_length":
        said = [e["op"].get("note", "") for e in s.applied if e["type"] == "property_edit"]
        check(f"{name}: the history says the tie went", info.get("tie_notes") == said
              and said[0].startswith("Tie to ") and said[0].endswith("removed: changed in FreeCAD"),
              (info.get("tie_notes"), said))
    mine = {bid: s.model.board(o).world_shape() for bid, o in s.model.bodies().items()}
    check(f"{name}: every board is FreeCAD's solid",
          set(mine) == set(shapes) and all(_same_solid(mine[b], shapes[b]) for b in shapes),
          [b for b in shapes if b in mine and not _same_solid(mine[b], shapes[b])])
    # undo goes through them: take the new actions back and the file is the one before
    added = [e["op"] for e in s.applied if e["id"] in set(ids or [])]
    keep = [e["op"] for e in s.applied if e["id"] not in set(ids or [])]
    removed_back = name == "delete"
    s.sync(keep if not removed_back else cabinet())
    check(f"{name}: undo through them gives the boards from before",
          volumes(s) == before, (volumes(s), before))
    s.sync(keep + added if not removed_back else keep)
    check(f"{name}: redo gives FreeCAD's solid again",
          all(_same_solid(s.model.board(o).world_shape(), shapes[b]) for b, o in s.model.bodies().items()))
    s.save()
    s.close()
    again = Session(path)
    check(f"{name}: reopened keeps the marks", again.in_freecad == s.in_freecad and again.undo_floor == 0,
          (again.in_freecad, again.undo_floor, again.external))
    again.close()


def merged(name, fn, napkin_op, expect="merged", lossy=False):
    """Both changed (A74, H837): Napkin's own action since the copy FreeCAD opened, FreeCAD's edit on that copy. A
    merge must give every board FreeCAD changed FreeCAD's solid, or say it can't (never guess). `lossy` reads
    FreeCAD's chamfers as 3 x 3 again, as before H837: the merge's own comparison must refuse it."""
    import come_back
    path = os.path.join(tmp, "merge-" + name, "Cabinet.FCStd")
    s = Session(path, fresh=True)
    s.sync(cabinet())
    s.save()
    copy = path + ".base.FCStd"
    shutil.copyfile(path, copy)
    s.sync(cabinet() + [napkin_op])
    s.save()
    shapes = edit_in_freecad(copy, fn)
    os.replace(copy, path)
    real = come_back.translate
    if lossy:
        def translate(*a, **k):
            out = real(*a, **k)
            for op in out[0]:
                if op["type"] == "chamfer":
                    op.pop("size2", None)
                    op["kind"] = "equal"
            return out
        come_back.translate = translate
    try:
        info = s.record_freecad_save(None, analyze=True)
    finally:
        come_back.translate = real
    kind = info.get("merge_kind")
    if expect == "merged":
        mine = {bid: s.model.board(o).world_shape() for bid, o in s.model.bodies().items()}
        check(f"merge {name}: merged, FreeCAD's board is FreeCAD's solid", kind == "auto_merged"
              and _same_solid(mine["top"], shapes["top"]), (kind, info.get("clash_reason")))
    else:
        check(f"merge {name}: can't merge, and says why", kind == "cannot_merge" and expect in info.get("clash_reason", ""),
              (kind, info.get("clash_reason")))
    s.close()


def followed_tie_kept_whole():
    """H837 item 2: FreeCAD moves a board another is tied to, beside a change Napkin has no action for. The save is
    kept whole; the tied board follows, and that is saved: closed and reopened, it is still where it followed to."""
    on = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
              move_unties=True, property_edit_unties=True, move_snap_ties=True)
    def board(bid, x, w):
        return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, 0, 0], normal=[0, 0, 1]), size=[w, 100]),
                dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=40, body=bid, ties=dict(on))]
    ops = board("tg", 0, 100) + board("mv", 400, 200) + board("o", 700, 100)
    ops.append(dict(id="m1", type="move", targets=["mv"], vector=[-300, 0, 0], ties=dict(on)))
    path = os.path.join(tmp, "tie-kept-whole", "Model.FCStd")
    s = Session(path, fresh=True)
    s.sync(ops)
    s.save()

    def edit(doc):
        tg = body_of(doc, "tg")
        tg.Placement = App.Placement(tg.Placement.Base + V(50, 0, 0), tg.Placement.Rotation)
        b = body_of(doc, "o")
        name, _ = face_named(b.Tip, (0, 0, 1))
        th = b.newObject("PartDesign::Thickness", "Thickness")
        th.Base = (b.Tip, [name])
        th.Value = 4
    edit_in_freecad(path, edit)
    info = s.reload_outside()
    left = lambda ss: round(ss.model.world_shape(ss.model.body("mv")).BoundBox.XMin, 3)
    check("tie, kept whole: the tied board followed", info.get("in_freecad") is None and left(s) == 150, left(s))
    check("tie, kept whole: it says the ties moved, and the model needs saving", info.get("ties_moved") is True
          and s.dirty, (info.get("ties_moved"), s.dirty))
    if info.get("ties_moved"):                # serve saves a reload that says so (on_reload)
        s.save()
    s.close()
    again = Session(path)
    check("tie, kept whole: closed and reopened, still where it followed to", left(again) == 150, left(again))
    again.close()


def merge_over_floor():
    """H837 item 3: an earlier FreeCAD save was kept whole (the journal's floor); then both changed. The version the
    merge starts from isn't Napkin's actions alone, so the earlier FreeCAD change mustn't look new."""
    path = os.path.join(tmp, "merge-over-floor", "Cabinet.FCStd")
    s = Session(path, fresh=True)
    s.sync(cabinet())
    s.save()
    edit_in_freecad(path, thickness)               # kept whole: a floor
    s.reload_outside()
    check("floor: the first FreeCAD save made a floor", s.undo_floor == len(s.applied) > 0, s.undo_floor)
    ops = [e["op"] for e in s.applied]
    s.sync(ops + [dict(id="mv1_" + "0" * 32, type="move", targets=["shelf"], vector=[0, 0, 10])])
    s.save()
    copy = path + ".base.FCStd"
    shutil.copyfile(path, copy)
    s.sync([e["op"] for e in s.applied] + [dict(id="mv2_" + "0" * 32, type="move", targets=["right"], vector=[50, 0, 0])])
    s.save()
    edit_in_freecad(copy, pad_length)
    os.replace(copy, path)
    info = s.record_freecad_save(None, analyze=True)
    reason = info.get("clash_reason", "")
    thick = sum(1 for o in s.doc.Objects if o.TypeId == "PartDesign::Thickness")
    check("floor: the earlier FreeCAD change isn't taken for a new one", "Thickness" not in reason and thick == 1,
          (info.get("merge_kind"), reason, thick))
    check("floor: it says why it can't compare, or merges right",
          info.get("merge_kind") == "cannot_merge" and "earlier FreeCAD save" in reason
          or info.get("merge_kind") == "auto_merged", (info.get("merge_kind"), reason))
    s.close()


def plans(merge):
    """H842: a Plans page is Napkin's, not FreeCAD's edit. FreeCAD lengthens a board and moves one of the page's
    views: read back, the board is an action and the page comes as FreeCAD saved it, view moved, there after a
    reopen. With Napkin's own change beside it (`merge`), the page FreeCAD changed refuses the merge, saying so."""
    name = "plans-merge" if merge else "plans"
    path = os.path.join(tmp, name, "Cabinet.FCStd")
    s = Session(path, fresh=True)
    s.sync(cabinet())
    page = s.prepare_plans().Name
    s.save()
    copy = path + ".base.FCStd"
    shutil.copyfile(path, copy)
    if merge:
        s.sync(cabinet() + [dict(id="mv9_" + "0" * 32, type="move", targets=["right"], vector=[50, 0, 0])])
        s.save()

    def edit(doc):
        pad_length(doc)
        doc.getObject(page).NapkinViews[0].X = 77
    edit_in_freecad(copy, edit)
    os.replace(copy, path)
    if merge:
        info = s.record_freecad_save(None, analyze=True)
        check("plans merge: FreeCAD changed the page too: can't merge, and says so",
              info.get("merge_kind") == "cannot_merge" and "Plans page" in info.get("clash_reason", ""),
              (info.get("merge_kind"), info.get("clash_reason")))
        s.close()
        return
    info = s.reload_outside()
    moved = lambda ss: [round(v.X.Value, 3) for v in ss.plans_page().NapkinViews] if ss.plans_page() else None
    check("plans: the board edit is read back as an action", bool(info.get("in_freecad")), info.get("in_freecad"))
    check("plans: the page comes as FreeCAD saved it", (moved(s) or [0])[0] == 77, moved(s))
    s.save()
    s.close()
    again = Session(path)
    check("plans: closed and reopened, the page is still there, as FreeCAD left it", (moved(again) or [0])[0] == 77,
          moved(again))
    again.close()


import traceback
only = set(filter(None, os.environ.get("COME_BACK_ONLY", "").split(",")))
for name, fn, board in EDITS:
    if not only or name in only:
        try:
            run(name, fn, board, False)
        except Exception:
            traceback.print_exc()
            check(f"{name}: ran", False, "raised")
for name, fn, board in (("thickness", thickness, "bottom"), ("mixed", mixed, "left"), ("pointed_hole", pointed_hole, "left")):
    if not only or name in only:
        run(name, fn, board, True)

MERGES = [("chamfer_3x10", chamfer("Two distances", 10), {}),
          ("chamfer_3x10_flipped", chamfer("Two distances", 10, True), {}),
          ("chamfer_3_at_30", chamfer("Distance and Angle", 30), {}),
          ("chamfer_3_at_30_flipped", chamfer("Distance and Angle", 30, True), {}),
          ("chamfer_equal", chamfer("Equal distance"), {}),
          ("pointed_hole", pointed_hole, dict(expect="pointed bottom")),
          ("lossy_read_refused", chamfer("Two distances", 10), dict(expect="differs from FreeCAD", lossy=True))]
for name, fn, kw in MERGES:
    if not only or "merge_" + name in only:
        try:
            merged(name, fn, dict(id="mv9_" + "0" * 32, type="move", targets=["right"], vector=[50, 0, 0]), **kw)
        except Exception:
            traceback.print_exc()
            check(f"merge {name}: ran", False, "raised")
for name, fn in (("tie_kept_whole", followed_tie_kept_whole), ("merge_over_floor", merge_over_floor),
                 ("plans", lambda: plans(False)), ("plans_merge", lambda: plans(True))):
    if not only or name in only:
        try:
            fn()
        except Exception:
            traceback.print_exc()
            check(f"{name}: ran", False, "raised")

print(f"COME BACK TESTS: {R[0]} passed, {R[1]} failed", flush=True)
os._exit(1 if R[1] else 0)
