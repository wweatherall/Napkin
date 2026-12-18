"""Napkin Assembly's project files (A-new-1, A-new-3): after a save, every independent part is its own FreeCAD file,
joined in a FreeCAD Assembly that puts each where the model has it. One model, actions stacked on it.

  freecadcmd worker/test_project_files.py        (TESTDIR=<folder> for its files)"""
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
import FreeCAD as App
from session import Session
import project_files as pf

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-project-files-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)
folder = os.path.join(tmp, "Bench")
model_path = os.path.join(folder, ".napkin", "Bench.FCStd")


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


def on_top(rid, body, point, size):
    return dict(id=rid, type='rect', plane=dict(on=dict(body=body, normal=[0, 0, 1], point=list(point))),
                size=list(size))


def parts():
    return sorted(f for f in os.listdir(os.path.join(folder, "parts")) if f.endswith(".FCStd"))


def close_all():
    for name in list(App.listDocuments()):
        if name != s.doc.Name:
            App.closeDocument(name)


def assembly_matches(sess):
    """Open the Assembly as FreeCAD would and compare each placed part with the board in the model."""
    close_all()
    doc = App.openDocument(os.path.join(folder, "Bench.FCStd"))
    doc.recompute()
    bad, seen = [], set()
    asm = doc.getObject("Assembly")
    for link in asm.Group:
        if link.TypeId != "App::Link":
            continue
        bid = getattr(link, "NapkinBoard", "")
        seen.add(bid)
        board = sess.model.board(sess.model.body(bid)).world_shape() if bid else None
        if board is None or not pf._same_solid(link.Shape, board):
            bad.append((link.Label, bid))
    grounded = [j for j in asm.Group if j.TypeId == "Assembly::JointGroup"][0].Group
    close_all()
    return bad, seen, len(grounded)


assert pf.project_folder(model_path) == folder
check("a plain Napkin model isn't a project", pf.project_folder(os.path.join(tmp, "plain.FCStd")) is None)
check("a .napkin folder named for another project isn't one",
      pf.project_folder(os.path.join(folder, ".napkin", "Other.FCStd")) is None)

s = Session(model_path, fresh=True)
ops = box('top', (0, 0, 400), (600, 300), 20) + box('leg', (0, 0, 0), (60, 300), 400)
ops += box('tall', (800, 0, 0), (40, 40), 600) + box('turned', (1100, 0, 0), (50, 80), 200)
ops += [dict(id='mc', type='make_component', body='leg', name='Leg'),
        dict(id='cp', type='move', targets=['leg'], vector=[540, 0, 0], copy=True, new_ids=['leg2']),
        on_top('pr', 'top', (300, 150, 420), (40, 40)),
        dict(id='pp', type='push_pull', target=dict(rect='pr'), distance=90,
             to_face=dict(normal=[0, 0, 1], point=[820, 20, 600], body='tall', factor=0.5)),
        dict(id='turn', type='rotate', targets=['turned'], centre=[1125, 40, 0], axis=[0, 0, 1], angle=30),
        dict(id='mi', type='mirror', targets=['turned'], plane=dict(point=[1300, 0, 0], normal=[1, 0, 0]),
             new_ids=['turned_m'])]
s.sync(ops)
bad_ops = [e for e in s.status() if e['status'] != 'ok']
check("the bench builds", not bad_ops, bad_ops)
s.save()
note = pf.write_project(s)
check("first save writes the Assembly and a file per part",
      "Bench.FCStd" in note["written"] and len(parts()) == 5 and not note["set_aside"], (note, parts()))
check("a component's instances share one file", "Leg.FCStd" in parts(), parts())
bad, seen, grounds = assembly_matches(s)
check("every board in the model is placed in the Assembly where the model has it",
      not bad and seen == set(s.model.bodies()), (bad, seen, sorted(s.model.bodies())))
check("each placed part is grounded, so FreeCAD's solver leaves it where Napkin put it", grounds == len(seen), grounds)

leg = App.openDocument(os.path.join(folder, "parts", "Leg.FCStd"))
bodies = [o for o in leg.Objects if o.TypeId == "PartDesign::Body"]
check("a part file is a real PartDesign Body (editable in FreeCAD), drawn at zero",
      len(bodies) == 1 and bodies[0].Placement.isIdentity() and bodies[0].Shape.isValid(), bodies)
App.closeDocument(leg.Name)
top = App.openDocument(os.path.join(folder, "parts", "top.FCStd"))
top.recompute()
check("a board tied to another (T334) keeps the tie's value in its own file and recomputes cleanly",
      not [o.Name for o in top.Objects if "Invalid" in o.State]
      and abs(sum(b.Shape.Volume for b in top.Objects if b.TypeId == "PartDesign::Body")
              - s.model.board(s.model.body('top')).world_shape().Volume) < 0.01,
      [(o.Name, o.State) for o in top.Objects])
App.closeDocument(top.Name)
mirrored = [p for p in parts() if p not in ("Leg.FCStd", "top.FCStd", "tall.FCStd", "turned.FCStd")]
mdoc = App.openDocument(os.path.join(folder, "parts", mirrored[0]))
check("a mirror, which no placed copy of a Body makes, is written as a plain solid",
      [o.TypeId for o in mdoc.Objects if o.TypeId == "Part::Feature"] == ["Part::Feature"], mirrored)
App.closeDocument(mdoc.Name)

note = pf.write_project(s)
check("a save that changed nothing rewrites nothing", note["written"] == [] and not note["removed"], note)

s.sync(ops + [dict(id='mv', type='move', targets=['leg2'], vector=[0, 50, 0])])
s.save()
note = pf.write_project(s)
check("moving a part rewrites only the Assembly", note["written"] == ["Bench.FCStd"], note)
check("...and the Assembly follows", not assembly_matches(s)[0])

with open(os.path.join(folder, "parts", "tall.FCStd"), "ab") as f:      # someone edits it outside Napkin
    f.write(b"\0")
check("a change made outside Napkin is noticed", pf.changed_outside(folder) == ["parts/tall.FCStd"],
      pf.changed_outside(folder))
note = pf.write_project(s)
check("a file changed outside Napkin is set aside, not written over",
      len(note["set_aside"]) == 1 and os.path.isfile(os.path.join(folder, note["set_aside"][0]))
      and "parts/tall.FCStd" in note["written"], note)

grown = ops + [dict(id='mv', type='move', targets=['leg2'], vector=[0, 50, 0]),
               dict(id='g', type='resize_stock', distance=30,
                    target=dict(face=dict(body='tall', normal=[0, 0, 1], point=[820, 20, 600])))]
s.sync(grown)
s.save()
note = pf.write_project(s)
check("growing the tied-to board rewrites it and the board tied to it (the tie's new value)",
      {"parts/tall.FCStd", "parts/top.FCStd"} <= set(note["written"]), note)
check("...and the Assembly still matches the model", not assembly_matches(s)[0])

s.sync(grown + [dict(id='hide', type='hide', targets=['turned_m'])])
s.save()
note = pf.write_project(s)
close_all()
doc = App.openDocument(os.path.join(folder, "Bench.FCStd"))
hidden = [l.Label for l in doc.getObject("Assembly").Group if l.TypeId == "App::Link" and not l.Visibility]
check("a hidden board stays a part, hidden in the Assembly", len(hidden) == 1 and len(parts()) == 5, (hidden, parts()))
close_all()

s.sync(grown + [dict(id='del', type='delete', targets=['turned_m'])])
s.save()
note = pf.write_project(s)
check("deleting a board removes the file Napkin wrote for it", len(parts()) == 4 and len(note["removed"]) == 1,
      (note, parts()))
check("...and nothing Napkin wrote is left changed outside", pf.changed_outside(folder) == [],
      pf.changed_outside(folder))

opened = []
real_open = App.openDocument
App.openDocument = lambda *a, **k: (opened.append(a[0]), real_open(*a, **k))[1]
note = pf.write_project(s)
App.openDocument = real_open
check("a save that changed nothing opens no part file (fast with many parts)", not opened and not note["written"],
      (opened, note))

more = grown + [dict(id='del', type='delete', targets=['turned_m'])] + box('peg', (0, 600, 0), (30, 30), 120) + [
    dict(id='row', type='move', targets=['peg'], vector=[100, 0, 0], copy=True, count=3, new_ids=['peg2', 'peg3', 'peg4'])]
s.sync(more)
s.save()
note = pf.write_project(s)
close_all()
doc = App.openDocument(os.path.join(folder, "Bench.FCStd"))
row_links = {l.LinkedObject.Document.FileName for l in doc.getObject("Assembly").Group
             if l.TypeId == "App::Link" and l.NapkinBoard.startswith("peg")}
close_all()
check("a row of copies is one part file, placed once per copy", len(row_links) == 1 and len(parts()) == 5
      and not assembly_matches(s)[0], (row_links, parts(), note))

more.append(dict(id='mvt', type='move', targets=['turned'], vector=[0, 0, 30]))
s.sync(more)
s.save()
note = pf.write_project(s)
check("moving a plain (turned) board rewrites only the Assembly", note["written"] == ["Bench.FCStd"], note)

more.append(dict(id='mvt2', type='move', targets=['turned'], vector=[0, 0, 30]))
s.sync(more)
s.save()
other = App.openDocument(os.path.join(folder, "parts", "top.FCStd"))    # a part open in another window
note = pf.write_project(s)
check("a part file another window has open is linked to, not closed", other.Name in App.listDocuments()
      and note["written"] == ["Bench.FCStd"], note)
App.closeDocument(other.Name)

more.append(dict(id='nm', type='rename', kind='board', object_id='turned', label='Turned'))
s.sync(more)
s.save()
note = pf.write_project(s)
check("renaming a board by case alone keeps one file, under the new name (a Mac's disk ignores case)",
      "Turned.FCStd" in parts() and "turned.FCStd" not in parts() and not note["set_aside"], (parts(), note))

real_save = pf._save
calls = []
def failing_save(doc, path):
    calls.append(path)
    if path.endswith(".saving.FCStd"):            # the part is written, then the Assembly fails
        raise OSError("disk full")
    real_save(doc, path)
pf._save = failing_save
more.append(dict(id='g2', type='resize_stock', distance=5,
                 target=dict(face=dict(body='turned', normal=[0, 0, 1], point=[1125, 40, 260]))))
more.append(dict(id='mv3', type='move', targets=['leg2'], vector=[0, 10, 0]))
s.sync(more)
check("(the pull applies)", not [e for e in s.status() if e['status'] != 'ok'], [e for e in s.status() if e['status'] != 'ok'])
s.save()
try:
    pf.write_project(s)
    failed = False
except OSError:
    failed = True
pf._save = real_save
note = pf.write_project(s)
check("after a failed write, what Napkin did write is still known as its own (nothing set aside)",
      failed and len(calls) == 2 and not note["set_aside"] and pf.changed_outside(folder) == [] and not assembly_matches(s)[0],
      (failed, note, pf.changed_outside(folder)))

s.close()
pf.forget(model_path)
s = Session(model_path)
check("the project's model reopens with its history", len(s.applied) == len(more), len(s.applied))
note = pf.write_project(s)
check("a reopened project writes its files again and still matches",
      len(parts()) == 5 and not assembly_matches(s)[0] and not note["set_aside"], note)
s.close()
print(f"PROJECT FILES TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)
