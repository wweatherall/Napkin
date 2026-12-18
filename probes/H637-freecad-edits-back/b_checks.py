"""H637, for shape (b) (the part files are the model): what FreeCAD does to the things (b) needs in each part file.
  1. A journal kept in a part file's Meta (A44's place for it) survives FreeCAD opening, editing and saving it.
  2. A tie across files (the shelf's length follows the right side's place in the Assembly) as a FreeCAD expression:
     (a) the shelf reads the Assembly's Link directly; (b) both read a master file (A62/A68's master sketch).
  3. A person moving a Link whose placement is an expression of the master.
Run after probe.py (it uses scratch/h637/move/written as a fresh project).
  freecadcmd probes/H637-freecad-edits-back/b_checks.py"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "worker")))
import FreeCAD as App

ROOT = os.environ.get("PROBE_DIR") or os.path.abspath(os.path.join(HERE, "..", "..", "scratch", "h637"))
out = {}


def close_all():
    for n in list(App.listDocuments()):
        App.closeDocument(n)


def say(k, v):
    out[k] = v
    print("CHECK", k, json.dumps(v, default=str), flush=True)


src = os.path.join(ROOT, "move", "written")
P = os.path.join(ROOT, "b", "Cabinet")
shutil.rmtree(os.path.dirname(P), ignore_errors=True)
shutil.copytree(src, P)
shelf_path = os.path.join(P, "parts", "shelf.FCStd")

# 1. the journal in Meta through a FreeCAD edit and save
d = App.openDocument(shelf_path)
meta = dict(d.Meta)
meta["NapkinJournal"] = json.dumps({"format": "napkin-journal/0.2", "ops": [{"id": "shp", "type": "new_board"}]})
d.Meta = meta
d.save()
close_all()
d = App.openDocument(shelf_path)
d.getObject("Pad005").Length = 400
d.recompute()
d.save()
close_all()
d = App.openDocument(shelf_path)
say("journal survives FreeCAD's open, edit and save", "NapkinJournal" in d.Meta and
    json.loads(d.Meta["NapkinJournal"])["ops"][0]["id"] == "shp")
d.getObject("Pad005").Length = 564
d.recompute()
d.save()
close_all()

# 2a. the shelf reads the Assembly's Link for the right side
asm = App.openDocument(os.path.join(P, "Cabinet.FCStd"))
shelf = App.getDocument([n for n, doc in App.listDocuments().items() if doc.FileName == shelf_path][0]) \
    if any(doc.FileName == shelf_path for doc in App.listDocuments().values()) else App.openDocument(shelf_path)
right_link = [o for o in asm.Objects if getattr(o, "NapkinBoard", "") == "right"][0]
pad = shelf.getObject("Pad005")
try:
    pad.setExpression("Length", f"Cabinet#{right_link.Name}.Placement.Base.x - 18 mm")
    shelf.recompute()
    asm.recompute()
    first = pad.Length.Value
    right_link.Placement.Base = right_link.Placement.Base + App.Vector(100, 0, 0)
    asm.recompute()
    shelf.recompute()
    asm.recompute()
    moved = pad.Length.Value
    err = [o.Name for o in shelf.Objects if "Invalid" in o.State] + [o.Name for o in asm.Objects if "Invalid" in o.State]
    shelf.save()
    asm.save()
    close_all()
    asm = App.openDocument(os.path.join(P, "Cabinet.FCStd"))
    shelf = [doc for doc in App.listDocuments().values() if doc.FileName == shelf_path][0]
    reopened = shelf.getObject("Pad005").Length.Value
    say("2a: shelf Length reads the Assembly's Link (a loop: the Assembly links the shelf)",
        {"set": True, "length": first, "after_moving_right_100": moved, "invalid": err,
         "after_save_and_reopen": reopened})
except Exception as e:
    say("2a: shelf Length reads the Assembly's Link (a loop: the Assembly links the shelf)", {"refused": str(e)})
close_all()

# 2b. both read a master file
shutil.rmtree(P)
shutil.copytree(src, P)
master = App.newDocument("Master")
vs = master.addObject("App::VarSet", "Sizes")
vs.addProperty("App::PropertyLength", "RightSide", "Master")
vs.RightSide = 582
master.saveAs(os.path.join(P, "Cabinet master.FCStd"))
asm = App.openDocument(os.path.join(P, "Cabinet.FCStd"))
shelf = [doc for doc in App.listDocuments().values() if doc.FileName == shelf_path][0]
right_link = [o for o in asm.Objects if getattr(o, "NapkinBoard", "") == "right"][0]
right_link.setExpression(".Placement.Base.x", "<<Cabinet master>>#Sizes.RightSide")
shelf.getObject("Pad005").setExpression("Length", "<<Cabinet master>>#Sizes.RightSide - 18 mm")
for doc in (master, shelf, asm):
    doc.recompute()
    doc.save()
close_all()
# a person opens only the master in FreeCAD, makes the cabinet 100 wider, saves, closes
m = App.openDocument(os.path.join(P, "Cabinet master.FCStd"))
m.getObject("Sizes").RightSide = 682
m.recompute()
m.save()
close_all()
# then opens the Assembly
asm = App.openDocument(os.path.join(P, "Cabinet.FCStd"))
shelf = [doc for doc in App.listDocuments().values() if doc.FileName == shelf_path][0]
right_link = [o for o in asm.Objects if getattr(o, "NapkinBoard", "") == "right"][0]
before = (right_link.Placement.Base.x, shelf.getObject("Pad005").Length.Value)
touched = [doc.Name for doc in App.listDocuments().values() if any("Touched" in o.State for o in doc.Objects)]
for doc in App.listDocuments().values():
    doc.recompute()
asm.recompute()
after = (right_link.Placement.Base.x, shelf.getObject("Pad005").Length.Value)
for doc in App.listDocuments().values():           # what Napkin would do on open: recompute everything
    for o in doc.Objects:
        if o.ExpressionEngine:
            o.touch()
for doc in (master_doc() if False else App.listDocuments().values()):
    doc.recompute()
forced = (right_link.Placement.Base.x, shelf.getObject("Pad005").Length.Value)
say("2b': ...after touching every object with an expression and recomputing", forced)
say("2b: master edited alone, then the Assembly opened: (right x, shelf length) before and after recompute",
    {"on_open": before, "after_recompute": after, "touched_on_open": touched})
# 3. a person drags the right side in the Assembly while its x is the master's
right_link.Placement.Base = right_link.Placement.Base + App.Vector(50, 0, 0)
asm.recompute()
say("3: a Link moved by hand where the master drives it ends at", right_link.Placement.Base.x)
close_all()
with open(os.path.join(HERE, "b_results.json"), "w") as f:
    json.dump(out, f, indent=1, default=str)
os._exit(0)
