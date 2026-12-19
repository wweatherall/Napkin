"""Napkin Assembly's project files (A62, A64): after a save, every independent part is its own FreeCAD file,
joined in a FreeCAD Assembly that puts each where the model has it. One model, actions stacked on it.

  freecadcmd worker/test_project_files.py        (TESTDIR=<folder> for its files)"""
import json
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
    keep = {s.doc.Name} | pf.live_documents()       # the part files' own sessions stay open between saves
    for name in list(App.listDocuments()):
        if name not in keep:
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
check("a project folder renamed in Finder (its model keeps the old name) is still a project",
      pf.project_folder(os.path.join(folder, ".napkin", "Other.FCStd")) == folder)
check("no project is named parts or starts with a dot (its files would hide among a project's own)",
      pf.project_folder(os.path.join(tmp, "parts", ".napkin", "parts.FCStd")) is None
      and pf.project_folder(os.path.join(tmp, ".x", ".napkin", ".x.FCStd")) is None)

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
check("a part file is a real PartDesign Body (editable in FreeCAD), drawn at zero, shown (not hidden like the "
      "component's definition in the model)", len(bodies) == 1 and bodies[0].Placement.isIdentity()
      and bodies[0].Shape.isValid() and bodies[0].Visibility, bodies)
App.closeDocument(leg.Name)
top = App.openDocument(os.path.join(folder, "parts", "top.FCStd"))
top.recompute()
check("a board tied to another (T334) keeps the tie's value in its own file and recomputes cleanly",
      not [o.Name for o in top.Objects if "Invalid" in o.State]
      and abs(sum(b.Shape.Volume for b in top.Objects if b.TypeId == "PartDesign::Body")
              - s.model.board(s.model.body('top')).world_shape().Volume) < 0.01,
      [(o.Name, o.State) for o in top.Objects])
App.closeDocument(top.Name)
note_first = note
mirrored = [p for p in parts() if p not in ("Leg.FCStd", "top.FCStd", "tall.FCStd", "turned.FCStd")]
mirrored_name = mirrored[0]
mdoc = App.openDocument(os.path.join(folder, "parts", mirrored[0]))
check("a mirror, which no placed copy of a Body makes, is written as a plain solid",
      [o.TypeId for o in mdoc.Objects if o.TypeId == "Part::Feature"] == ["Part::Feature"], mirrored)
App.closeDocument(mdoc.Name)

note = pf.write_project(s)
check("a save that changed nothing rewrites nothing", note["written"] == [] and not note["removed"], note)


def history_of(name):
    """A part file opened on its own, as plain Napkin opens it (A65): (its actions' IDs, is it Napkin's own?)."""
    p = Session(os.path.join(folder, "parts", name))
    try:
        return [e["op"] for e in p.applied if e["status"] == "ok"], not p.external
    finally:
        p.close()


# T410 job 2: each part file is a Napkin model with its own history, kept by its own session between saves
first = pf._SIG_CACHE[os.path.realpath(model_path)]
top_ops, top_ours = history_of("top.FCStd")
check("a part file carries its own history: the actions that built it, and it opens as Napkin's own, not FreeCAD's",
      [o["id"] for o in top_ops] == ["topr", "topp", "pr", "pp"] and top_ours, (top_ops, top_ours))
pp = top_ops[-1]
check("a pull tied to another part (T334) is kept in the part's history as its plain distance (job 5 ties files)",
      "to_face" not in pp and abs(pp["distance"] - 90) < 1e-6, pp)
check("a component's copy and a turned board leave their copy and turn to the Assembly; each part is drawn at zero",
      [o["id"] for o in history_of("Leg.FCStd")[0]] == ["legr", "legp"]
      and [o["id"] for o in history_of("turned.FCStd")[0]] == ["turnedr", "turnedp"]
      and history_of("turned.FCStd")[0][0]["plane"]["origin"] == [0, 0, 0], history_of("turned.FCStd"))
check("only the mirror (no history of its own yet) is written as before, and the note says why",
      list(note_first["no_history"]) == [f"parts/{mirrored_name}"] and note_first["no_history"][f"parts/{mirrored_name}"],
      note_first)
part = Session(os.path.join(folder, "parts", "top.FCStd"))
before = part.model.board(part.model.body("top")).world_shape().Volume
part.sync(top_ops[:-2])
check("plain Napkin can undo a part file's own steps (the tied pull and its drawing)",
      not [e for e in part.applied if e["status"] != "ok"]
      and abs(part.model.board(part.model.body("top")).world_shape().Volume - (before - 40 * 40 * 90)) < 1e-3,
      (before, part.model.board(part.model.body("top")).world_shape().Volume))
part.close()
close_all()
adoc = App.openDocument(os.path.join(folder, "Bench.FCStd"))
record = json.loads(adoc.Meta.get("NapkinProject", "{}"))
close_all()
check("the Assembly keeps its own record: each board's file and place, the ties between parts, each file's actions",
      record.get("format") == "napkin-project/0.1" and len(record["links"]) == 6
      and any(t.get("board") == "top" and t.get("target_board") == "tall" for t in record["ties"])
      and record["history"].get("parts/top.FCStd") == ["topr", "topp", "pr", "pp"], record)
lives = pf._LIVE[os.path.realpath(model_path)]
top_live = next(l for l in lives.values() if l.path.endswith("top.FCStd"))
s.sync(ops[:-3])
s.save()
note = pf.write_project(s)
undone = pf.live_ops(top_live)
s.sync(ops)
s.save()
note = pf.write_project(s)
check("undoing in the project takes the steps back in the part's own session, and redoing puts them back",
      [o["id"] for o in undone] == ["topr", "topp"] and [o["id"] for o in pf.live_ops(top_live)] == ["topr", "topp", "pr", "pp"]
      and next(l for l in lives.values() if l.path.endswith("top.FCStd")) is top_live
      and [o["id"] for o in history_of("top.FCStd")[0]] == ["topr", "topp", "pr", "pp"], (undone, note))

s.sync(ops + [dict(id='mv', type='move', targets=['leg2'], vector=[0, 50, 0])])
s.save()
note = pf.write_project(s)
check("moving a part rewrites only the Assembly", note["written"] == ["Bench.FCStd"], note)
check("...and the Assembly follows", not assembly_matches(s)[0])

with open(os.path.join(folder, "parts", "tall.FCStd"), "ab") as f:      # someone edits it outside Napkin
    f.write(b"\0")
check("a change made outside Napkin is noticed", pf.changed_outside(folder) == ["parts/tall.FCStd"],
      pf.changed_outside(folder))
open(os.path.join(folder, "parts", "Dropped in.FCStd"), "wb").close()     # a file put in parts/ by hand
import shutil
shutil.copy(os.path.join(folder, "parts", "Leg.FCStd"), os.path.join(folder, "parts", "Leg backup.FCStd"))
check("a copy of a part kept in parts/ is noticed, not taken for Napkin's own",
      "parts/Leg backup.FCStd" in pf.changed_outside(folder), pf.changed_outside(folder))
note = pf.write_project(s)
check("a file changed outside Napkin is set aside, not written over, and so are ones dropped into parts/",
      len(note["set_aside"]) == 3 and all(os.path.isfile(os.path.join(folder, f)) for f in note["set_aside"])
      and "parts/tall.FCStd" in note["written"], note)

grown = ops + [dict(id='mv', type='move', targets=['leg2'], vector=[0, 50, 0]),
               dict(id='g', type='resize_stock', distance=30,
                    target=dict(face=dict(body='tall', normal=[0, 0, 1], point=[820, 20, 600])))]
s.sync(grown)
s.save()
note = pf.write_project(s)
check("growing the tied-to board rewrites it and the board tied to it (the tie's new value)",
      {"parts/tall.FCStd", "parts/top.FCStd"} <= set(note["written"]), note)
check("...each from its own history: the resize in the grown board's, the tie's new value in the other's",
      [o["id"] for o in history_of("tall.FCStd")[0]] == ["tallr", "tallp", "g"]
      and abs(history_of("top.FCStd")[0][-1]["distance"] - 105) < 1e-6 and not note["no_history"].get("parts/top.FCStd"),
      (history_of("tall.FCStd"), note))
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

outside = Path(tmp) / "Other.FCStd"
outside.write_bytes(b"unrelated")
staging_name = Path(folder) / "Bench.saving.FCStd"
staging_name.write_bytes(b"mine")
manifest = pf._read_manifest(folder)
manifest["files"]["../Other.FCStd"] = pf._sha(outside)
pf._write_manifest(folder, manifest)
pf.write_project(s)
check("manifest cleanup stays inside the project", outside.exists() and outside.read_bytes() == b"unrelated")
check("a user file under the old staging name survives", staging_name.exists() and staging_name.read_bytes() == b"mine")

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
      failed and any(c.endswith(".saving.FCStd") for c in calls) and not note["set_aside"] and pf.changed_outside(folder) == [] and not assembly_matches(s)[0],
      (failed, note, pf.changed_outside(folder)))

s.close()
pf.forget(model_path)
s = Session(model_path)
check("the project's model reopens with its history", len(s.applied) == len(more), len(s.applied))
note = pf.write_project(s)
check("a reopened project writes its files again and still matches",
      len(parts()) == 5 and not assembly_matches(s)[0] and not note["set_aside"], note)
more.append(dict(id='accent', type='rename', kind='board', object_id='turned', label='Étagère'))
s.sync(more)
s.save()
pf.write_project(s)
note = pf.write_project(s)
check("an accented part survives a second save", (Path(folder) / "parts/Étagère.FCStd").is_file()
      and not note["set_aside"] and not assembly_matches(s)[0], note)
s.close()

# A second project: Solid Tools steps, and a component instance with a piece pulled onto it (one group)
import Part
folder = os.path.join(tmp, "Joined")
s = Session(os.path.join(folder, ".napkin", "Joined.FCStd"), fresh=True)


def all_placed(sess):
    """Every link in the Assembly together is every board in the model together (boards apart from each other)."""
    close_all()
    doc = App.openDocument(os.path.join(folder, "Joined.FCStd"))
    doc.recompute()
    links = [l.Shape for l in doc.getObject("Assembly").Group if l.TypeId == "App::Link"]
    boards = [sess.model.board(o).world_shape() for o in sess.model.bodies().values()]
    common = Part.makeCompound(links).common(Part.makeCompound(boards)).Volume
    vb = sum(b.Volume for b in boards)
    close_all()
    return abs(sum(l.Volume for l in links) - vb) < 1 and abs(common - vb) < 1


ops = box('a', (0, 0, 0), (100, 100), 20) + box('b', (50, 50, 0), (100, 100), 20)
ops += [dict(id='u', type='solid', kind='trim', targets=['a', 'b'])]
ops += box('i1', (500, 0, 0), (100, 50), 18) + [
    dict(id='ic', type='move', targets=['i1'], vector=[150, 0, 0], copy=True, new_ids=['i2']),
    on_top('pr', 'i1', (550, 25, 18), (20, 20)),
    dict(id='pc', type='new_board', target=dict(rect='pr'), distance=30, body='pc', group='g1')]
s.sync(ops)
s.save()
check("(the Joined model builds)", not [e for e in s.status() if e['status'] != 'ok'])
pf.write_project(s)
check("a board cut by a Solid Tools step is written, and the Assembly matches", all_placed(s))
ops.append(dict(id='mg', type='move', targets=['i1', 'pc'], vector=[0, 0, 40]))
s.sync(ops)
s.save()
note = pf.write_project(s)
check("a group holding a component's copy moves as one, rewriting only the Assembly",
      all_placed(s) and note["written"] == ["Joined.FCStd"], note)
s.sync(ops + [dict(id='hp', type='hide', targets=['pc'])])
s.save()
pf.write_project(s)
close_all()
doc = App.openDocument(os.path.join(folder, "Joined.FCStd"))
shown = [l.Visibility for l in doc.getObject("Assembly").Group if l.TypeId == "App::Link" and l.NapkinBoard == "i1"]
close_all()
check("hiding one board of a group hides it in the group's file, not the whole group", shown == [True], shown)
ops.append(dict(id='mi', type='move', targets=['i1'], vector=[0, 100, 0]))
s.sync(ops)
s.save()
note = pf.write_project(s)
check("moving one board inside that group rewrites the group's file, and the Assembly matches",
      any("g1" in w or "Component" in w for w in note["written"]) and all_placed(s), note)
check("a group's file is written without a history of its own yet, and the note says why",
      any(why for rel, why in note["no_history"].items() if rel in note["written"]), note)
s.close()

# A third project: edits that each part's own history has to carry, stacked on one model (T410 job 2)
folder = os.path.join(tmp, "Edits")
model_path = os.path.join(folder, ".napkin", "Edits.FCStd")
s = Session(model_path, fresh=True)
ops = box('side', (0, 0, 0), (300, 18), 500) + box('shelf', (400, 0, 0), (250, 200), 18)
ops += [dict(id='sm', type='move', targets=['shelf'], vector=[0, 300, 100]),
        dict(id='st', type='rotate', targets=['shelf'], centre=[400, 300, 100], axis=[0, 0, 1], angle=40),
        # a pocket drawn on the turned shelf's top, after the turn: its plane must be turned back into the part
        dict(id='sr', type='rect', plane=dict(on=dict(body='shelf', normal=[0, 0, 1], point=[450, 360, 118])),
             size=[30, 20]),
        dict(id='sp', type='push_pull', target=dict(rect='sr'), distance=-6),
        # a block drawn on the side's top face (another part) and pulled up into a new board of its own
        dict(id='br', type='rect', plane=dict(on=dict(body='side', normal=[0, 0, 1], point=[100, 5, 500])),
             size=[40, 10]),
        dict(id='bp', type='new_board', target=dict(rect='br'), distance=25, body='block'),
        dict(id='nm', type='rename', kind='board', object_id='side', label='Left side'),
        dict(id='pt', type='set_material', targets=['side'], material='white-oak'),
        dict(id='ch', type='chamfer', targets=[dict(body='side', a=[0, 0, 500], b=[300, 0, 500])], size=3),
        dict(id='cp2', type='move', targets=['side'], vector=[800, 0, 0], copy=True, new_ids=['side2']),
        dict(id='hl2', type='hole', face=dict(body='side2', normal=[0, -1, 0], point=[950, 0, 250]),
             center=[950, 0, 250], diameter=8, depth_type='through', cut_type='plain', preset='')]
s.sync(ops)
check("(the Edits model builds)", not [e for e in s.status() if e['status'] != 'ok'],
      [e for e in s.status() if e['status'] != 'ok'])
pad = next(f for f in s.model.body('block').Group if getattr(f, 'SSOp', '') == 'bp') if s.model.body('block').TypeId == "PartDesign::Body" else None
ops.append(dict(id='pe', type='property_edit', body='block', object=pad.Name, property='Length', value='40', mode='value'))
s.sync(ops)
check("(the edit applies)", s.applied[-1]["status"] == "ok", s.applied[-1])
s.save()
note = pf.write_project(s)
check("every part of the Edits model keeps its own history", not note["no_history"], note)
check("a part turned after it was made takes a pocket drawn after the turn into its own frame",
      [o["id"] for o in history_of("shelf.FCStd")[0]] == ["shelfr", "shelfp", "sr", "sp"], history_of("shelf.FCStd"))
block = history_of("block.FCStd")[0]
check("a board drawn on another part's face starts its history on that plane, written out, and a property edit "
      "names the part file's own Pad", [o["id"] for o in block] == ["br", "bp", "pe"] and "on" not in block[0]["plane"]
      and block[2]["object"] != "" and history_of("block.FCStd")[1], block)
ops.append(dict(id='nm2', type='rename', kind='board', object_id='side2', label='Right side'))
s.sync(ops)
s.save()
pf.write_project(s)
close_all()
adoc = App.openDocument(os.path.join(folder, "Edits.FCStd"))
file_of = {l["board"]: l["file"] for l in json.loads(adoc.Meta["NapkinProject"])["links"]}
link_names = {l.NapkinBoard: l.Label for l in adoc.getObject("Assembly").Group if l.TypeId == "App::Link"}
close_all()
check("a copy renamed after it was copied keeps its name on its own Link in the Assembly, not in the shared file",
      link_names.get("side2") == "Right side" and link_names.get("side") == "Left side", link_names)
side = history_of(os.path.basename(file_of["side"]))[0]
check("rename, paint and a chamfer stay in the board's history; its copy is a Link, and a hole drilled in the copy "
      "lands in the shared part file", [o["id"] for o in side] == ["sider", "sidep", "nm", "pt", "ch", "hl2"]
      and file_of["side"] == file_of["side2"], (side, file_of))
# a group moved and turned as one keeps its boards' histories; a cut moved on its own isn't followed yet, and a
# missing pin hole on a big board is too small for a relative tolerance but not for the part's own check
ops += [dict(id='gr', type='make_assembly', targets=['shelf', 'block'], new_id='grp'),
        dict(id='gm', type='move', targets=['grp'], vector=[0, 0, 50]),
        dict(id='gt', type='rotate', targets=['grp'], centre=[400, 300, 150], axis=[0, 0, 1], angle=15)]
ops += box('sheet', (0, 2000, 0), (2440, 1220), 18) + [
    dict(id='pinr', type='rect', plane=dict(on=dict(body='sheet', normal=[0, 0, 1], point=[100, 2100, 18])),
         size=[5, 5]),
    dict(id='pin', type='push_pull', target=dict(rect='pinr'), distance=-12),
    dict(id='pinm', type='move', targets=[], cut=dict(body='sheet', op='pin'), vector=[300, 0, 0], copy=False)]
ops += box('leg', (3000, 0, 0), (40, 40), 700) + [     # Push/Pull on a face, the app's main action, before and after
    dict(id='lf1', type='push_pull', target=dict(face=dict(body='leg', normal=[0, 0, 1], point=[3020, 20, 700])),
         distance=20),                                                      # a turn about a level axis
    dict(id='lt', type='rotate', targets=['leg'], centre=[3000, 0, 0], axis=[1, 0, 0], angle=90),
    dict(id='lf2', type='push_pull', target=dict(face=dict(body='leg', normal=[0, -1, 0], point=[3020, -720, 20])),
         distance=-15)]
s.sync(ops)
check("(the group and the sheet build)", not [e for e in s.status() if e['status'] != 'ok'],
      [e for e in s.status() if e['status'] != 'ok'])
s.save()
note = pf.write_project(s)
check("moving and turning a group keeps its boards' own histories (the group's moves go to the Assembly)",
      not note["no_history"].get("parts/shelf.FCStd") and not note["no_history"].get("parts/block.FCStd")
      and "parts/shelf.FCStd" not in note["written"], note)
check("a file name keeps under a disk's byte limit for a name in emoji (255 bytes, with '.saving.FCStd')",
      len(pf.file_stem("\U0001F600" * 80, set()).encode()) <= pf.MAX_STEM_BYTES)
check("a pull on a board's own face, before and after the board was turned, is in its history",
      [o["id"] for o in history_of("leg.FCStd")[0]] == ["legr", "legp", "lf1", "lf2"]
      and not note["no_history"].get("parts/leg.FCStd"), (history_of("leg.FCStd"), note))
check("a cut moved on its own leaves its board without a history (no wrong one), saying which action",
      "pinm" in note["no_history"].get("parts/sheet.FCStd", ""), note)
check("the part's own check is absolute: a 5 mm pin hole missing on a full sheet is caught",
      not pf._same_part(pf._at_zero(s.model.body('sheet')),
                        pf._at_zero(s.model.body('sheet')).fuse(Part.makeBox(5, 5, 5, App.Vector(400, 100, 6)))))
s.close()
pf.forget(model_path)
check("closing a project closes its part files' sessions", not pf._LIVE.get(os.path.realpath(model_path)))
print(f"PROJECT FILES TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)
