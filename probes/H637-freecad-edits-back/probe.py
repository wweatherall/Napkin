"""H637: each edit in edits.py made in FreeCAD to a fresh copy of the probe cabinet, read back with come_back.py,
applied to Napkin's model as ops, and checked: the model's board against the edited file, the shelf's tie, the
doors sharing one file. Prints one RESULT line per edit and writes results.json beside it.

  freecadcmd probes/H637-freecad-edits-back/probe.py      (PROBE_DIR=<folder> for its files; default scratch/h637)"""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "worker")))
import FreeCAD as App
import cabinet
import come_back
import edits
import project_files as pf

ROOT = os.environ.get("PROBE_DIR") or os.path.abspath(os.path.join(HERE, "..", "..", "scratch", "h637"))
only = [a for a in sys.argv[1:] if a in {e[0] for e in edits.EDITS}]


def close_except(keep):
    for name in list(App.listDocuments()):
        if name != keep:
            App.closeDocument(name)


def placements(folder, asm_name):
    """{bid: (placement, part file relative path)} from the project's Assembly."""
    doc = App.openDocument(os.path.join(folder, asm_name))
    out = {}
    for o in doc.Objects:
        bid = getattr(o, "NapkinBoard", "")
        if bid:
            out[bid] = (o.Placement, "parts/" + os.path.basename(o.LinkedObject.Document.FileName))
    return out


def body_shape(path):
    doc = App.openDocument(path)
    doc.recompute()
    b = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"][0]
    shape = b.Shape.copy()
    shape.Placement = b.Placement.inverse().multiply(shape.Placement)
    return shape, all(o.isValid() for o in doc.Objects)


def bbox(shape):
    bb = shape.BoundBox
    return [round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)]


results = []
for name, what, steps in edits.EDITS:
    if only and name not in only:
        continue
    folder = os.path.join(ROOT, name, "Cabinet")
    shutil.rmtree(os.path.dirname(folder), ignore_errors=True)
    s, _ = cabinet.build(folder)
    keep = s.doc.Name
    written = os.path.join(ROOT, name, "written")
    shutil.copytree(folder, written, ignore=shutil.ignore_patterns(".napkin"))
    before = placements(folder, "Cabinet.FCStd")
    close_except(keep)
    # the person's edit, saved by FreeCAD
    edit_ok = True
    for rel, fn in steps:
        doc = App.openDocument(os.path.join(folder, rel))
        fn(doc)
        doc.recompute()
        edit_ok &= all(o.isValid() for o in doc.Objects if o.TypeId.startswith("PartDesign"))
        doc.save()
        close_except(keep)
    noticed = pf.changed_outside(folder)
    # read it back
    t0 = time.perf_counter()
    counter = iter(range(1, 1000))
    new_id = lambda: f"fc{next(counter)}"
    ops = cabinet.ops()
    new_ops, removed, verdicts, changes = [], set(), [], {}
    for rel in sorted({rel for rel, _ in steps}):
        wdoc = App.openDocument(os.path.join(written, rel))
        edoc = App.openDocument(os.path.join(folder, rel))
        changes[rel] = come_back.diff(wdoc, edoc)
        if rel == "Cabinet.FCStd":
            o, v = come_back.assembly_moves(wdoc, edoc, new_id)
            new_ops += o
            verdicts += v
        else:
            bid = come_back._bid(edoc)
            world = before[bid][0] if bid in before else next(pl for pl, r in before.values() if r == rel)
            o, r, v = come_back.translate(changes[rel], wdoc, edoc, world, ops, new_id)
            new_ops += o
            removed |= r
            verdicts += v
        close_except(keep)
    read_ms = (time.perf_counter() - t0) * 1000
    t1 = time.perf_counter()
    target = [op for op in ops if op["id"] not in removed] + new_ops
    s.sync(target)
    sync_ms = (time.perf_counter() - t1) * 1000
    status = {e["id"]: (e["status"], e.get("error", "")) for e in s.status()}
    failed = {k: v for k, v in status.items() if v[0] != "ok"}
    # the model now against the edited files: each board placed where the edited Assembly puts it
    after = placements(folder, "Cabinet.FCStd")
    close_except(keep)
    same = {}
    for rel in sorted({rel for rel, _ in steps} - {"Cabinet.FCStd"}) or sorted({r for _, r in after.values()}):
        if rel == "Cabinet.FCStd":
            continue
        shape, valid = body_shape(os.path.join(folder, rel))
        close_except(keep)
        for bid, (pl, r) in after.items():
            if r != rel:
                continue
            placed = shape.copy()
            placed.Placement = pl.multiply(placed.Placement)
            model = s.model.board(s.model.body(bid)).world_shape()
            same[bid] = pf._same_solid(placed, model)
    if "Cabinet.FCStd" in {rel for rel, _ in steps}:
        for bid, (pl, rel) in after.items():
            if bid in same or before[bid][0].isSame(pl, 1e-9):
                continue
            shape, _ = body_shape(os.path.join(folder, rel))
            close_except(keep)
            placed = shape.copy()
            placed.Placement = pl.multiply(placed.Placement)
            same[bid] = pf._same_solid(placed, s.model.board(s.model.body(bid)).world_shape())
    shelf = s.model.board(s.model.body("shelf")).world_shape().BoundBox
    right = s.model.board(s.model.body("right")).world_shape().BoundBox
    tied = abs(shelf.XMax - right.XMin) < 1e-6
    tie_obj = s.doc.getObject("Pad005")
    doors = [s.model.board(s.model.body(b)).world_shape().Volume for b in ("door", "door2")]
    # Napkin's save after taking it in: today's write sets the edited file aside
    s.save()
    note = pf.write_project(s)
    r = dict(edit=name, what=what, edit_valid=edit_ok, noticed=noticed,
             changes={k: [list(map(str, c)) for c in v] for k, v in changes.items()},
             verdicts=[(str(c[0]), c[1], v, why) for c, v, why in verdicts],
             ops=new_ops, removed=sorted(removed), failed=failed,
             same_as_edited=same, shelf_x=[round(shelf.XMin, 3), round(shelf.XMax, 3)],
             right_inner_x=round(right.XMin, 3), shelf_still_tied=tied,
             shelf_tie_kept=bool(getattr(tie_obj, "SSTiedBoard", "")) and bool(tie_obj.ExpressionEngine),
             doors_same_volume=abs(doors[0] - doors[1]) < 1e-6, door_volume=round(doors[0], 1),
             set_aside_on_save=note["set_aside"], read_ms=round(read_ms, 1), sync_ms=round(sync_ms, 1))
    results.append(r)
    print("RESULT", json.dumps({k: r[k] for k in ("edit", "verdicts", "failed", "same_as_edited", "shelf_x",
                                                  "right_inner_x", "shelf_still_tied", "door_volume",
                                                  "set_aside_on_save", "read_ms", "sync_ms")}), flush=True)
    s.close()
    close_except(None)
    pf.forget(os.path.join(folder, ".napkin", "Cabinet.FCStd"))

if not only:
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
print("PROBE DONE", len(results), flush=True)
os._exit(0)
