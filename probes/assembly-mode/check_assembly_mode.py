# runner: freecadcmd
"""Assembly mode probe tests: two component files, a master file and an assembly with one tie.

Run: freecadcmd probes/assembly-mode/check_assembly_mode.py   (FREECAD=... tools set it; FreeCAD 1.1)
Kept out of the gate: probes/ isn't scanned by tools/featuretest.sh.
"""
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import FreeCAD as App

from assembly_mode import AssemblyModeError, Project

V = App.Vector
STAND = App.Rotation(V(1, 0, 0), 90)       # a side standing up: its Length runs up the model's Z
results = {"pass": 0, "fail": 0}


def check(what, ok, detail=""):
    results["pass" if ok else "fail"] += 1
    print(("ok   " if ok else "FAIL ") + what + (f"  ({detail})" if detail and not ok else ""))


def near(a, b, tol=1e-4):
    return abs(a - b) <= tol


def refused(what, fn):
    try:
        fn()
    except AssemblyModeError as e:
        check(what, True)
        return str(e)
    except Exception as e:                     # a FreeCAD error is not a refusal
        check(what, False, f"{type(e).__name__}: {e}")
        return None
    check(what, False, "it went through")
    return None


def close_all():
    for name in list(App.listDocuments()):
        App.closeDocument(name)


def build(folder):
    p = Project(folder, "Cabinet", create=True)
    with p.action("master"):
        p.set_master("Depth", 400)
        p.set_master("Height", 300)
    p.make_component("Side", {"Width": "=Depth", "Length": "=Height", "Thickness": 18},
                     App.Placement(V(0, 0, 0), STAND))
    p.make_component("Top", {"Width": "=Depth", "Length": 200, "Thickness": 18},
                     App.Placement(V(0, -100, 300), App.Rotation()))
    p.tie("Top", "Side", ((0, 0, 1), (10, -5, 300)))
    return p


def test_build_and_master(p):
    side, top = p.world_box("Side"), p.world_box("Top")
    check("side stands 300 tall from the master", near(side.ZMax, 300) and near(side.ZMin, 0), side)
    check("both boards are 400 deep from one master value", near(side.XLength, 400) and near(top.XLength, 400))
    check("top sits on the side", near(top.ZMin, 300), top)
    with p.action("deeper and taller"):
        p.set_master("Depth", 250)
        p.set_master("Height", 500)
    side, top = p.world_box("Side"), p.world_box("Top")
    check("one master value drives both files", near(side.XLength, 250) and near(top.XLength, 250),
          (side.XLength, top.XLength))
    check("the tie follows the side's new height", near(side.ZMax, 500) and near(top.ZMin, 500), (side, top))
    check("top keeps its offset along the face", near(top.YMin, -100), top)


def test_joints_are_freecad_but_name_no_faces(p):
    ties = [j for j in p.joints.Group if hasattr(j, "Reference2")]
    check("one tie, a FreeCAD Fixed joint", len(ties) == 1 and ties[0].JointType == "Fixed")
    j = ties[0]
    subs = list(j.Reference1[1]) + list(j.Reference2[1])
    check("the joint names no face or edge (A03)", all(s == "" for s in subs), subs)
    check("its coordinate systems are Napkin's (detached)", j.Detach1 and j.Detach2)
    exprs = dict(j.ExpressionEngine)
    check("the face's height is an expression on the side's own size",
          any("Sketch.Constraints.Length" in e for e in exprs.values()), exprs)
    grounds = [g for g in p.joints.Group if hasattr(g, "ObjectToGround")]
    check("the first component stays put", len(grounds) == 1 and grounds[0].ObjectToGround.Label == "Side")


def test_move_keeps_tie(p):
    top = p.link("Top")
    moved = App.Placement(top.Placement.Base + V(30, 0, 0), top.Placement.Rotation)
    p.move("Top", moved)
    check("a move along the face stays put after solving", near(p.world_box("Top").XMin, 30))
    with p.action("shorter"):
        p.set_master("Height", 450)
    box = p.world_box("Top")
    check("the moved top still follows the side", near(box.ZMin, 450) and near(box.XMin, 30), box)
    p.move("Top", App.Placement(top.Placement.Base + V(0, 0, 5), top.Placement.Rotation))
    check("a lift off the face keeps its gap", near(p.world_box("Top").ZMin, 455))
    with p.action("taller again"):
        p.set_master("Height", 500)
    check("the gap holds as the side grows", near(p.world_box("Top").ZMin, 505))


def test_undo_across_files(p):
    before = (p.master_value("Height"), p.world_box("Top").ZMin, p.world_box("Side").ZMax)
    with p.action("much taller"):
        p.set_master("Height", 900)
        p.resize("Top", "Length", 260)
    check("the action reached three files", near(p.world_box("Side").ZMax, 900)
          and near(p.size_value("Top", "Length"), 260))
    p.undo()
    after = (p.master_value("Height"), p.world_box("Top").ZMin, p.world_box("Side").ZMax)
    check("undo takes it back in every file", all(near(a, b) for a, b in zip(before, after)), (before, after))
    check("the part's own size is back too", near(p.size_value("Top", "Length"), 200))


def test_save_and_reopen(p, folder):
    p.save()
    leftovers = [f for _, _, fs in os.walk(folder) for f in fs if ".saving" in f]
    check("saving leaves no copies behind", not leftovers, leftovers)
    want = (p.world_box("Top").ZMin, p.world_box("Top").XMin)
    p.close()
    close_all()
    q = Project(folder, "Cabinet")
    names = sorted(d.Label for d in q.documents())
    check("opening the assembly opens its master and parts", names == sorted(
        ["Cabinet", "Cabinet master", "Side", "Top"]), names)
    q.recompute()
    got = (q.world_box("Top").ZMin, q.world_box("Top").XMin)
    check("reopened, the top is where it was", all(near(a, b) for a, b in zip(want, got)), (want, got))
    with q.action("after reopening"):
        q.set_master("Height", 620)
    check("the reopened tie still follows the master", near(q.world_box("Top").ZMin, 625))
    q.save()
    return q


def test_moved_folder(q, folder):
    q.close()
    close_all()
    elsewhere = folder + " moved"
    shutil.copytree(folder, elsewhere)
    r = Project(elsewhere, "Cabinet")
    files = [os.path.dirname(os.path.realpath(d.FileName)) for d in r.documents()]
    check("a copied project folder links to its own files",
          all(f.startswith(os.path.realpath(elsewhere)) for f in files), files)
    with r.action("in the copy"):
        r.set_master("Height", 700)
    check("the copy follows its own master", near(r.world_box("Top").ZMin, 705))
    r.close()
    close_all()
    q = Project(folder, "Cabinet")
    check("the original is untouched", near(q.master_value("Height"), 620))
    q.close()
    close_all()


def test_part_opens_alone(folder):
    part = App.openDocument(os.path.join(folder, "parts", "Side.FCStd"))
    part.recompute()
    names = sorted(d.Label for d in App.listDocuments().values())
    check("a part opened alone brings its master", "Cabinet master" in names, names)
    width = part.getObject("Sketch").getDatum("Width").Value
    check("a part opened alone keeps its master sizes", near(width, 250), width)
    close_all()


def test_refusals(folder):
    p = Project(folder, "Cabinet")
    face = ((0, 0, 1), (10, -5, p.world_box("Side").ZMax))
    refused("tying a part to itself", lambda: p.tie("Side", "Side", face))
    refused("tying a part twice", lambda: p.tie("Top", "Side", face))
    refused("tying the side to the top that follows it", lambda: p.tie("Side", "Top", face))
    refused("a master name that reads as a unit", lambda: p.set_master("mm", 10))
    refused("a master name FreeCAD can't parse", lambda: p.set_master("2x", 10))
    refused("a zero master value", lambda: p.set_master("Depth", 0))
    refused("a missing master name", lambda: p.make_component("Shelf", {"Width": "=Nope", "Length": 1,
                                                                         "Thickness": 1}))
    refused("a size of zero", lambda: p.make_component("Shelf", {"Width": 0, "Length": 1, "Thickness": 1}))
    refused("a face that isn't on the target", lambda: p.tie("Top", "Side", ((0, 0, 1), (10, -5, 1))))
    refused("a component name already used", lambda: p.make_component("Top", {"Width": 1, "Length": 1,
                                                                                "Thickness": 1}))
    check("refusals left no stray part files", sorted(os.listdir(os.path.join(folder, "parts"))) ==
          ["Side.FCStd", "Top.FCStd"], os.listdir(os.path.join(folder, "parts")))
    p.close()
    close_all()


def board(w=100, l=200, t=18):
    return {"Width": w, "Length": l, "Thickness": t}


def files_in(folder):
    return sorted(f for f in os.listdir(os.path.join(folder, "parts")) if not f.startswith("."))


def test_moving_the_target(folder):
    """Parts stay where they're put; moving one carries every part tied to it."""
    p = Project(folder, "Cabinet")
    side, top = p.link("Side"), p.link("Top")
    before = p.world_box("Top")
    p.move("Side", App.Placement(side.Placement.Base + V(0, 50, 0), side.Placement.Rotation))
    after = p.world_box("Top")
    check("moving the side carries the top", near(after.YMin, before.YMin + 50) and near(after.ZMin, before.ZMin),
          (before, after))
    check("the side stays where it was moved", near(side.Placement.Base.y, 50), side.Placement)
    p.undo()
    check("undo puts both back", near(p.world_box("Top").YMin, before.YMin), p.world_box("Top"))
    p.close()
    close_all()


def test_challenger_round_1(root):
    """Each break the first challenger found, now held."""
    folder = os.path.join(root, "Round1")
    p = Project(folder, create=True)
    p.make_component("Base", board(), App.Placement(V(0, 0, 0), App.Rotation()))

    # 1. a component made inside a larger action is undone and aborted with it
    p.make_component("Keep", board(), App.Placement(V(500, 0, 0), App.Rotation()))
    try:
        with p.action("make two"):
            p.make_component("Shelf", board(), App.Placement(V(0, 0, 18), App.Rotation()))
            p.resize("Base", "Width", 150)
            raise RuntimeError("stop")
    except RuntimeError:
        pass
    check("an aborted action takes its new part with it", files_in(folder) == ["Base.FCStd", "Keep.FCStd"]
          and near(p.size_value("Base", "Width"), 100) and [l.Label for l in p.links()] == ["Base", "Keep"],
          (files_in(folder), [l.Label for l in p.links()]))
    with p.action("make two"):
        p.make_component("Shelf", board(), App.Placement(V(0, 0, 18), App.Rotation()))
        p.resize("Base", "Width", 150)
    p.undo()
    check("undoing an action that made a part takes the part and the rest back",
          [l.Label for l in p.links()] == ["Base", "Keep"] and near(p.size_value("Base", "Width"), 100)
          and "Shelf" not in App.listDocuments(), ([l.Label for l in p.links()], list(App.listDocuments())))
    check("its file stays until the project is saved", "Shelf.FCStd" in files_in(folder))
    # 3. its name can be used again
    p.make_component("Shelf", board(), App.Placement(V(0, 0, 18), App.Rotation()))
    check("an undone part's name can be used again", "Shelf.FCStd" in files_in(folder))

    # 2. a tie to a part that was tied nowhere still follows it
    p.make_component("Lid", board(), App.Placement(V(0, 0, 36), App.Rotation()))
    p.tie("Lid", "Shelf", ((0, 0, 1), (5, 5, 36)))
    p.resize("Shelf", "Thickness", 30)
    check("a part tied to any part follows it", near(p.world_box("Lid").ZMin, 48), p.world_box("Lid"))
    check("an untied part stays put", p.is_grounded("Shelf") and not p.is_grounded("Lid"))
    p.untie("Lid")
    check("untying puts the part's ground back", p.is_grounded("Lid"))
    p.undo()
    check("undoing the untie ties it again", not p.is_grounded("Lid") and len(p.ties_of("Lid")) == 1)

    # 4. a second Project over the same open files numbers on from their history
    q = Project(folder)
    q.resize("Base", "Length", 210)
    name = q.undo()
    check("a second view of the open files undoes the newest action", name.endswith("resize Base")
          and near(q.size_value("Base", "Length"), 200), name)

    # 5. a change made outside Napkin
    doc = p.part_doc("Base")
    doc.openTransaction("Edit in FreeCAD")
    doc.getObject("Pad").Length = 25
    doc.commitTransaction()
    refused("undo past a change made outside Napkin", p.undo)
    doc.undo()
    p.recompute()

    # 6, 7, 8. names
    for bad in ("mm", "in", "Joints", "Assembly", "Base stays put", "Lid on Shelf", "Côté", "Side!", "棚", " Base", "A", "m",
                "Round1", "Round1 master", ""):
        refused(f"a component named {bad!a}", lambda bad=bad: p.make_component(bad, board()))
    check("refused names left no files or links", files_in(folder) == ["Base.FCStd", "Keep.FCStd", "Lid.FCStd",
          "Shelf.FCStd"] and len(p.links()) == 4, (files_in(folder), [l.Label for l in p.links()]))
    p.make_component("Back panel-2", board(), App.Placement(V(0, 300, 18), App.Rotation()))
    p.tie("Back panel-2", "Base", ((0, 0, 1), (5, 5, 18)))
    p.resize("Base", "Thickness", 20)
    check("a name with a space and a dash ties and follows", near(p.world_box("Back panel-2").ZMin, 20))

    # 10. faces
    refused("a point off the face's edges", lambda: p.local_face("Base", (0, 0, 1), (99999, 99999, 20)))
    check("a face normal needn't be one long", p.local_face("Base", (0, 0, 5), (5, 5, 20)) == ("z", 1))
    refused("a face with no direction", lambda: p.local_face("Base", (0, 0, 0), (5, 5, 20)))
    p.save()
    q.close()
    p.close()
    close_all()

    # 9. missing files
    shutil.copytree(folder, folder + " copy")
    copy = folder + " copy"
    os.rename(os.path.join(copy, "Round1 master.FCStd"), os.path.join(copy, "gone.FCStd"))
    refused("opening a project whose master is missing", lambda: Project(copy, "Round1"))
    check("a refused open leaves nothing open", not App.listDocuments(), list(App.listDocuments()))
    os.rename(os.path.join(copy, "gone.FCStd"), os.path.join(copy, "Round1 master.FCStd"))
    os.remove(os.path.join(copy, "parts", "Keep.FCStd"))
    refused("opening a project with a part file missing", lambda: Project(copy, "Round1"))
    check("that refused open leaves nothing open", not App.listDocuments(), list(App.listDocuments()))
    close_all()


def rel(p, part, target):
    """part's placement as seen from target: what a tie should keep."""
    return p.link(target).Placement.inverse().multiply(p.link(part).Placement)


def same_placement(a, b):
    return (a.Base - b.Base).Length < 1e-4 and a.Rotation.isSame(b.Rotation, 1e-6)


def test_challenger_round_2(root):
    """Each break the second challenger found, now held."""
    folder = os.path.join(root, "Round2")
    p = Project(folder, create=True)
    p.make_component("Tgt", board(), App.Placement())
    p.make_component("Peg", board(30, 40, 10), App.Placement(V(100, 50, 5), App.Rotation(V(0, 1, 1), 21)))
    p.tie("Peg", "Tgt", ((1, 0, 0), (100, 50, 5)))
    p.make_component("Cap", board(), App.Placement(V(0, 0, 18), App.Rotation()))
    p.tie("Cap", "Tgt", ((0, 0, 1), (5, 5, 18)))
    keep_peg, keep_cap = rel(p, "Peg", "Tgt"), rel(p, "Cap", "Tgt")
    # 1. big turns of the target
    for axis, angle in ((V(0, 0, 1), 90), (V(0, 0, 1), 180), (V(1, 0, 0), 180), (V(1, 0, 0), 90), (V(1, 1, 0), 135)):
        p.move("Tgt", App.Placement(V(10, 20, 30), App.Rotation(axis, angle)))
        check(f"tied parts follow a {angle} degree turn of their target",
              same_placement(rel(p, "Peg", "Tgt"), keep_peg) and same_placement(rel(p, "Cap", "Tgt"), keep_cap),
              (rel(p, "Peg", "Tgt"), keep_peg))
    for _ in range(5):
        p.undo()
    check("five undos put the target back", same_placement(p.link("Tgt").Placement, App.Placement()))

    # 2. two parts made in one action
    try:
        with p.action("two"):
            p.make_component("Alpha", board(), App.Placement(V(0, 0, 40), App.Rotation()))
            p.make_component("Beta", board(), App.Placement(V(0, 0, 60), App.Rotation()))
            raise RuntimeError("stop")
    except RuntimeError:
        pass
    check("an aborted action takes both its new parts with it",
          [l.Label for l in p.links()] == ["Tgt", "Peg", "Cap"] and files_in(folder) == ["Cap.FCStd", "Peg.FCStd",
          "Tgt.FCStd"], ([l.Label for l in p.links()], files_in(folder)))
    with p.action("two"):
        p.make_component("Alpha", board(), App.Placement(V(0, 0, 40), App.Rotation()))
        p.make_component("Beta", board(), App.Placement(V(0, 0, 60), App.Rotation()))
    check("two parts made in one action are one step in the assembly", p.doc.UndoNames[0] != p.doc.UndoNames[1],
          p.doc.UndoNames[:2])
    p.save()
    p.undo()
    check("one undo takes both back", [l.Label for l in p.links()] == ["Tgt", "Peg", "Cap"])
    # 3. quit without saving after undoing a saved make
    p.close()
    close_all()
    p = Project(folder)
    check("the project still opens after undoing a saved make unsaved",
          [l.Label for l in p.links()] == ["Tgt", "Peg", "Cap", "Alpha", "Beta"], [l.Label for l in p.links()])
    # 4. undo through a second view of the open files
    q = Project(folder)
    p.make_component("Gamma", board(), App.Placement(V(300, 0, 0), App.Rotation()))
    q.undo()
    check("undo of a make through another view closes the part's file", "Gamma" not in App.listDocuments())
    p.make_component("Gamma", board(), App.Placement(V(300, 0, 0), App.Rotation()))
    check("and the name can be used again", "Gamma" in [l.Label for l in p.links()])
    # 5. a make that was never saved
    p.make_component("Delta", board(), App.Placement(V(600, 0, 0), App.Rotation()))
    p.close()
    close_all()
    p = Project(folder)
    p.make_component("Delta", board(), App.Placement(V(600, 0, 0), App.Rotation()))
    check("a part file the saved assembly never linked can be made again", "Delta" in [l.Label for l in p.links()])
    aside = os.path.join(folder, "parts", ".unlinked")
    check("old files made again are set aside, not deleted", sorted(os.listdir(aside)) == ["Delta.FCStd",
          "Gamma.FCStd"], os.listdir(aside))
    p.make_component("Eps", board(), App.Placement(V(900, 0, 0), App.Rotation()))
    p.save()
    p.undo()
    p.save()
    check("saving sets aside the file of an undone make", "Eps.FCStd" not in files_in(folder) and
          "Eps.FCStd" in os.listdir(aside), (files_in(folder), os.listdir(aside)))
    # 6. FreeCAD keeps 20 steps a file
    for i in range(24):
        p.move("Delta", App.Placement(V(600 + i, 0, 0), App.Rotation()))
    undone = 0
    while True:
        try:
            p.undo()
            undone += 1
        except AssemblyModeError:
            break
    check("undo stops at FreeCAD's depth with every part whole",
          undone >= 19 and all(l.LinkedObject is not None for l in p.links()), undone)
    # 7. sizes Napkin can't build
    for bad in (float("inf"), float("nan"), 1e-9, 0, -5, True, "5", 1e12):
        refused(f"a thickness of {bad!r}", lambda bad=bad: p.resize("Tgt", "Thickness", bad))
        refused(f"a master value of {bad!r}", lambda bad=bad: p.set_master("Depth", bad))
    check("refused sizes changed nothing", near(p.size_value("Tgt", "Thickness"), 18))
    # 8. an action that changes nothing closes its transaction
    with p.action("nothing"):
        pass
    check("an empty action leaves no transaction open", App.getActiveTransaction() is None)
    # 9. an interrupt inside an action aborts it; set_master is an action of its own
    try:
        with p.action("interrupted"):
            p.resize("Tgt", "Width", 120)
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    check("an interrupt aborts the action", near(p.size_value("Tgt", "Width"), 100))
    p.set_master("Depth", 333)
    check("setting the master is an undo step of its own", p.undo().endswith("master Depth") and
          "Depth" not in p.master_names())
    p.save()
    p.close()
    refused("using a closed project", lambda: p.resize("Tgt", "Width", 120))
    close_all()
    with open(os.path.join(folder, "Round2 master.FCStd"), "wb") as f:
        f.write(b"not a FreeCAD file")
    refused("opening a project whose master is damaged", lambda: Project(folder))
    check("the refused open left nothing open", not App.listDocuments(), list(App.listDocuments()))
    close_all()


def test_challenger_round_3(root):
    """Each break the third challenger found, now held."""
    fa, fb = os.path.join(root, "Aaa"), os.path.join(root, "Bbb")
    a, b = Project(fa, create=True), Project(fb, create=True)
    a.make_component("Left", board(), App.Placement())
    b.make_component("Right", board(), App.Placement())
    # 1. another file being the active one
    scratch = App.newDocument("Scratch")
    App.setActiveDocument(a.master.Name)
    b.resize("Right", "Width", 150)
    App.setActiveDocument(scratch.Name)
    b.resize("Right", "Width", 160)
    check("one project's actions leave no steps in another's files or a scratch file",
          not list(a.master.UndoNames) or all("resize Right" not in n for n in a.master.UndoNames)
          and not list(scratch.UndoNames), (list(a.master.UndoNames), list(scratch.UndoNames)))
    a.resize("Left", "Width", 120)
    check("so each project undoes its own", a.undo().endswith("resize Left") and b.undo().endswith("resize Right")
          and near(b.size_value("Right", "Width"), 150) and near(a.size_value("Left", "Width"), 100))
    App.closeDocument(scratch.Name)
    # 2. a saved part that was undone keeps its name until the next save
    a.make_component("Xx", board(), App.Placement(V(300, 0, 0), App.Rotation()))
    a.save()
    a.undo()
    refused("making a name the saved project still holds", lambda: a.make_component("Xx", board()))
    a.save()
    a.make_component("Xx", board(), App.Placement(V(300, 0, 0), App.Rotation()))
    check("after a save the name is free again, the old file set aside",
          "Xx.FCStd" in os.listdir(os.path.join(fa, "parts", ".unlinked")))
    # 3. one project to a folder
    refused("a second project in the same folder", lambda: Project(fa, "Other", create=True))
    # 4. save inside an action
    def save_inside():
        with a.action("save inside"):
            a.resize("Left", "Width", 111)
            a.save()
    refused("saving in the middle of an action", save_inside)
    check("and the action was aborted", near(a.size_value("Left", "Width"), 100))
    # 5. undo with a change open elsewhere
    App.setActiveTransaction("Foreign")
    refused("undo while another change is open", a.undo)
    App.closeActiveTransaction(True)
    check("it recorded nothing", all(_ok(n) for d in a.documents() for n in d.UndoNames))
    # 6. placements
    for bad in (App.Placement(V(float("nan"), 0, 0), App.Rotation()), App.Placement(V(float("inf"), 0, 0),
                App.Rotation()), App.Placement(V(1e300, 0, 0), App.Rotation())):
        refused(f"a placement at {bad.Base.x!r}", lambda bad=bad: a.move("Left", bad))
    # 8. calls that aren't well formed
    refused("a face given as one value", lambda: a.tie("Xx", "Left", ((0, 0, 1),)))
    refused("a face given as words", lambda: a.tie("Xx", "Left", ("up", "here")))
    refused("a face of None", lambda: a.tie("Xx", "Left", None))
    refused("sizes given as a list", lambda: a.make_component("Yy", [1, 2, 3]))
    refused("a master name that isn't text", lambda: a.set_master(7, 10))
    def close_inside():
        with a.action("close inside"):
            a.close()
    refused("closing in the middle of an action", close_inside)
    # 9. a part file closed from outside
    App.closeDocument(a.part_doc("Xx").Name)
    refused("undo with a part file closed from outside", a.undo)
    a.close()
    b.save()
    b.close()
    refused("asking a closed project for its master", lambda: b.master_names())
    refused("making a part in a closed project", lambda: b.make_component("Zz", board()))
    close_all()
    # 7. damaged files
    doc = App.openDocument(os.path.join(fb, "parts", "Right.FCStd"))
    doc.removeObject("Pad")
    doc.save()
    close_all()
    refused("opening a project whose part lost its board", lambda: Project(fb))
    check("nothing left open", not App.listDocuments(), list(App.listDocuments()))
    close_all()
    doc = App.openDocument(os.path.join(fa, "Aaa.FCStd"))
    doc.removeObject("Joints")
    doc.save()
    close_all()
    refused("opening a project that lost its joints", lambda: Project(fa))
    check("nothing left open there either", not App.listDocuments(), list(App.listDocuments()))
    close_all()


def test_challenger_round_4(root):
    """Each break the fourth challenger found, now held."""
    import random
    folder = os.path.join(root, "Round4")
    p = Project(folder, create=True)
    p.make_component("Aa", board(150, 90, 60), App.Placement())
    p.make_component("Bb", board(30, 90, 18), App.Placement(V(306, 151, 328), App.Rotation()))
    p.tie("Bb", "Aa", ((1, 0, 0), (150, 45, 30)))
    keep = rel(p, "Bb", "Aa")
    # A. a turning move of a grounded part lands exactly where it was put, its tied part with it
    rng = random.Random(509)
    turns = [App.Placement(V(41, 19, 102), App.Rotation(V(0.4147031255268172, -0.4232859890313244,
                                                          0.32437043125241083), 120))]
    for _ in range(40):
        axis = V(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))
        turns.append(App.Placement(V(rng.uniform(-200, 200), rng.uniform(-200, 200), rng.uniform(-200, 200)),
                                   App.Rotation(axis, rng.uniform(-180, 180))))
    wrong = 0
    for t in turns:
        p.move("Aa", t)
        if not (same_placement(p.link("Aa").Placement, t) and same_placement(rel(p, "Bb", "Aa"), keep)):
            wrong += 1
    check("41 turning moves of a grounded part land exactly, its tied part with them", wrong == 0, wrong)
    p.save()
    # B. a second view of the open files doesn't take a name the saved project still holds
    p.make_component("Xx", board(10, 20, 5), App.Placement(V(500, 0, 0), App.Rotation()))
    p.save()
    p.undo()
    q = Project(folder)
    refused("a second view making a name the saved project holds", lambda: q.make_component("Xx", board()))
    # C, D. names FreeCAD's expressions read as words, and a trailing newline
    for bad in ("True", "None", "false"):
        refused(f"a component named {bad}", lambda bad=bad: p.make_component(bad, board()))
        refused(f"a master named {bad}", lambda bad=bad: p.set_master(bad, 10))
    refused("a master name with a newline", lambda: p.set_master("Depth\n", 400))
    # G. a rotation that isn't a turn
    refused("a zero rotation", lambda: p.move("Aa", App.Placement(V(0, 0, 0), App.Rotation(0, 0, 0, 0))))
    # F. something that isn't a folder where the set-aside files go
    with open(os.path.join(folder, "parts", ".unlinked"), "w") as f:
        f.write("x")
    refused("saving with parts/.unlinked not a folder", p.save)
    os.remove(os.path.join(folder, "parts", ".unlinked"))
    p.save()
    q.close()
    close_all()
    refused("a project folder with letters FreeCAD's files can't keep", lambda: Project(os.path.join(root, "Caf\u00e9"),
                                                                                         create=True))
    # E. damaged part files
    doc = App.openDocument(os.path.join(folder, "parts", "Bb.FCStd"))
    doc.removeObject("Sketch")
    doc.addObject("Part::Box", "Sketch")
    doc.save()
    close_all()
    refused("opening a project whose part's sketch was swapped for a box", lambda: Project(folder))
    check("nothing left open", not App.listDocuments(), list(App.listDocuments()))
    close_all()


def test_challenger_round_5(root):
    """Each break the fifth challenger found, now held."""
    import random
    folder = os.path.join(root, "Round5")
    p = Project(folder, create=True)
    q = Project(folder)
    # 1. a second view reads the saved assembly from disk at the moment it checks a name
    p.make_component("Xx", board(10, 20, 5), App.Placement())
    p.save()
    p.undo()
    refused("a view opened before the save can't take a name the saved project holds",
            lambda: q.make_component("Xx", board(300, 300, 300)))
    # 2, 3, 4. far from the origin and long tie arms: Napkin places the ties, so FreeCAD's solver has nothing to do
    p.make_component("Aa", board(100, 90, 18), App.Placement())
    p.make_component("Bb", board(10, 10, 10), App.Placement(V(100, 0, 0), App.Rotation()))
    p.make_component("Cc", board(10, 10, 10), App.Placement(V(20100, 0, 0), App.Rotation(V(1, 2, 3), 70)))
    p.tie("Bb", "Aa", ((1, 0, 0), (100, 45, 9)))
    p.tie("Cc", "Bb", ((1, 0, 0), (110, 5, 5)))
    keep = rel(p, "Cc", "Bb")
    rng = random.Random(7)
    wrong = 0
    for _ in range(20):
        quat = [rng.uniform(-1, 1) for _ in range(4)]
        size = sum(x * x for x in quat) ** 0.5
        p.move("Aa", App.Placement(V(*(rng.uniform(-75000, 75000) for _ in range(3))),
                                   App.Rotation(*(x / size for x in quat))))
        wrong += not same_placement(rel(p, "Cc", "Bb"), keep)
    check("20 turning moves up to 75 m out, with a 20 m tie arm, all held", wrong == 0, wrong)
    refused("a move that would carry a tied part beyond 100 m",
            lambda: p.move("Aa", App.Placement(V(95000, 0, 0), App.Rotation())))
    refused("a placement beyond 100 m", lambda: p.move("Aa", App.Placement(V(4.8e6, 0, 0), App.Rotation())))
    p.save()
    q.close()
    p.close()
    close_all()
    p = Project(folder)
    check("and the far project reopens with its ties", same_placement(rel(p, "Cc", "Bb"), keep))
    # 5. parts/.unlinked or parts/ that aren't plain folders
    aside = os.path.join(folder, "parts", ".unlinked")
    if os.path.isdir(aside):
        shutil.rmtree(aside)
    os.symlink(os.path.join(root, "nowhere"), aside)
    refused("saving with parts/.unlinked a link", p.save)
    os.remove(aside)
    p.save()
    p.close()
    close_all()


def test_challenger_round_6(root):
    """Each break the sixth challenger found, now held."""
    folder = os.path.join(root, "Round6")
    p = Project(folder, create=True)
    p.set_master("Wide", 100)
    p.make_component("Aa", {"Width": "=Wide", "Length": 90, "Thickness": 18}, App.Placement())
    p.make_component("Bb", board(10, 10, 10), App.Placement(V(100, 0, 0), App.Rotation()))
    p.make_component("Cc", board(10, 10, 10), App.Placement(V(110, 0, 0), App.Rotation()))
    p.tie("Bb", "Aa", ((1, 0, 0), (100, 5, 5)))
    p.tie("Cc", "Bb", ((1, 0, 0), (110, 5, 5)))
    # 1. moves and ties after other changes in the same action work from what's there by then
    with p.action("drag"):
        p.resize("Aa", "Width", 200)
        p.move("Bb", App.Placement(V(300, 20, 0), App.Rotation()))
    check("a move after a resize in one action lands where it was put",
          same_placement(p.link("Bb").Placement, App.Placement(V(300, 20, 0), App.Rotation())), p.link("Bb").Placement)
    with p.action("two moves"):
        p.move("Aa", App.Placement(V(0, 1000, 0), App.Rotation()))
        p.move("Cc", App.Placement(V(500, 1000, 0), App.Rotation()))
    check("a move after a move of its target in one action lands where it was put",
          same_placement(p.link("Cc").Placement, App.Placement(V(500, 1000, 0), App.Rotation())),
          p.link("Cc").Placement)
    p.undo()
    p.undo()
    p.untie("Bb")
    p.move("Bb", App.Placement(V(200, 0, 0), App.Rotation()))
    with p.action("wider and tie"):
        p.set_master("Wide", 200)
        p.tie("Bb", "Aa", ((1, 0, 0), (200, 5, 5)))
    check("a tie at a face a master change just moved, in one action", near(p.link("Bb").Placement.Base.x, 200),
          p.link("Bb").Placement)
    p.save()
    p.close()
    close_all()
    # 3. joints made or broken outside Napkin
    import JointObject
    doc = App.openDocument(os.path.join(folder, "Round6.FCStd"))
    links = [o for o in doc.Objects if o.TypeId == "App::Link"]
    joints = doc.getObject("Joints")
    j = joints.newObject("App::FeaturePython", "Hand")
    JointObject.Joint(j, 0)
    j.Reference1 = [links[0], ["", ""]]
    j.Reference2 = [links[2], ["", ""]]
    doc.save()
    close_all()
    refused("opening a project with a joint made in plain FreeCAD", lambda: Project(folder))
    check("nothing left open", not App.listDocuments(), list(App.listDocuments()))
    close_all()


def test_challenger_round_7(root):
    """Each break the seventh challenger found, now held."""
    folder = os.path.join(root, "Round7")
    p = Project(folder, create=True)
    p.set_master("Wide", 100)
    p.make_component("Aa", {"Width": "=Wide", "Length": 90, "Thickness": 18}, App.Placement())
    p.make_component("Bb", board(10, 10, 10), App.Placement(V(100, 0, 0), App.Rotation()))
    p.tie("Bb", "Aa", ((1, 0, 0), (100, 5, 5)))
    # 1. untie after a resize in one action leaves the part where the resize put it
    with p.action("wider, then untie"):
        p.resize("Aa", "Width", 200)
        p.untie("Bb")
    check("untie after a resize in one action keeps the part where it had followed to",
          near(p.link("Bb").Placement.Base.x, 200), p.link("Bb").Placement)
    p.undo()
    # 5. reads inside an action see the earlier steps
    with p.action("read back"):
        p.set_master("Wide", 300)
        box = p.world_box("Aa")
        width = p.size_value("Aa", "Width")
    check("world_box and sizes read inside an action see its earlier steps", near(box.XMax, 300) and
          near(width, 300), (box, width))
    p.undo()
    p.save()
    p.close()
    close_all()
    # 4. a ground added in FreeCAD to a part that's tied
    import JointObject
    doc = App.openDocument(os.path.join(folder, "Round7.FCStd"))
    bb = [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Bb"][0]
    g = doc.getObject("Joints").newObject("App::FeaturePython", "HandGround")
    JointObject.GroundedJoint(g, bb)
    doc.save()
    close_all()
    refused("opening a project with a tied part grounded in plain FreeCAD", lambda: Project(folder))
    close_all()
    # 3. a part deleted in FreeCAD, leaving its ground with nothing in it
    doc = App.openDocument(os.path.join(folder, "Round7.FCStd"))
    doc.removeObject("HandGround")
    for j in list(doc.getObject("Joints").Group):
        if getattr(j, "Reference2", None):
            doc.removeObject(j.Name)
    doc.removeObject([o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Bb"][0].Name)
    doc.save()
    close_all()
    try:
        p = Project(folder)
        check("a part deleted in FreeCAD leaves a project that opens", [l.Label for l in p.links()] == ["Aa"])
        p.close()
    except AssemblyModeError as e:
        check("a part deleted in FreeCAD leaves a project that opens", False, e)
    close_all()


def test_challenger_round_8(root):
    """Each break the eighth challenger found, now held."""
    folder = os.path.join(root, "Round8")
    p = Project(folder, create=True)
    p.make_component("Aa", board(100, 100, 10), App.Placement())
    p.make_component("Bb", board(10, 10, 10), App.Placement(V(500, 0, 0), App.Rotation()))
    p.make_component("Cc", board(10, 10, 10), App.Placement(V(0, 500, 0), App.Rotation()))
    p.save()
    p.close()
    close_all()
    # 1. two parts put far out in plain FreeCAD can each be brought back on their own
    doc = App.openDocument(os.path.join(folder, "Round8.FCStd"))
    for label, where in (("Bb", V(150000, 0, 0)), ("Cc", V(0, 150000, 0))):
        [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == label][0].Placement.Base = where
    doc.recompute()
    doc.save()
    close_all()
    p = Project(folder)
    try:
        p.move("Cc", App.Placement(V(0, 500, 0), App.Rotation()))
        p.move("Bb", App.Placement(V(500, 0, 0), App.Rotation()))
        check("two far parts can each be moved back on their own",
              near(p.link("Bb").Placement.Base.x, 500) and near(p.link("Cc").Placement.Base.y, 500))
    except AssemblyModeError as e:
        check("two far parts can each be moved back on their own", False, e)
    # 2. undo back into the far state goes through and says so truthfully
    try:
        name = p.undo()
        check("undo back into a far state goes through", _ok(name) and near(p.link("Bb").Placement.Base.x, 150000),
              (name, p.link("Bb").Placement))
    except AssemblyModeError as e:
        check("undo back into a far state goes through", False, e)
    refused("putting a part newly beyond 100 m", lambda: p.move("Aa", App.Placement(V(0, 0, 200000), App.Rotation())))
    p.close()
    close_all()
    # 3. a part whose ground was removed in FreeCAD is neither grounded nor tied
    doc = App.openDocument(os.path.join(folder, "Round8.FCStd"))
    g = [j for j in doc.getObject("Joints").Group if j.Label.startswith("Cc stays")][0]
    doc.removeObject(g.Name)
    doc.recompute()
    doc.save()
    close_all()
    refused("opening a project with a part neither grounded nor tied", lambda: Project(folder))
    close_all()


def test_challenger_round_9(root):
    """Each break the ninth challenger found, now held."""
    import JointObject
    folder = os.path.join(root, "Round9")
    p = Project(folder, create=True)
    p.make_component("Aa", board(100, 100, 10), App.Placement(V(0, 0, 99950), App.Rotation()))
    p.make_component("Bb", board(10, 10, 10), App.Placement(V(500, 0, 0), App.Rotation()))
    p.make_component("Cc", board(10, 10, 10), App.Placement(V(20, 20, 99960), App.Rotation()))
    p.tie("Cc", "Aa", ((0, 0, 1), (25, 25, 99960)))
    # 4. part way through an action a follower may pass the limit if the action ends inside it
    try:
        with p.action("thicker, then down"):
            p.resize("Aa", "Thickness", 100)
            p.move("Aa", App.Placement())
        check("an action may pass the limit part way if it ends inside it", near(p.link("Cc").Placement.Base.z, 100),
              p.link("Cc").Placement)
    except AssemblyModeError as e:
        check("an action may pass the limit part way if it ends inside it", False, e)
    p.save()
    p.close()
    close_all()
    # 3. a far part opened that way may come back but never go farther, even carried by a tie
    path = os.path.join(folder, "Round9.FCStd")
    doc = App.openDocument(path)
    [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Bb"][0].Placement.Base = V(150000, 0, 0)
    doc.recompute()
    doc.save()
    close_all()
    p = Project(folder)
    p.untie("Cc")
    p.move("Cc", App.Placement(V(50000, 0, 0), App.Rotation()))
    p.tie("Bb", "Cc", ((-1, 0, 0), (50000, 5, 5)))
    refused("carrying a far part farther out", lambda: p.move("Cc", App.Placement(V(100000, 0, 0), App.Rotation())))
    p.move("Cc", App.Placement(V(-10000, 0, 0), App.Rotation()))
    check("a far part can be carried back in by a tie", near(p.link("Bb").Placement.Base.x, 90000),
          p.link("Bb").Placement)
    p.save()
    p.close()
    close_all()
    # 2. a part put absurdly far out in FreeCAD, where a hundredth of a mm can't be kept
    doc = App.openDocument(path)
    p_link = [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Aa"][0]
    p_link.Placement.Base = V(1e17, 0, 0)
    doc.recompute()
    doc.save()
    close_all()
    refused("opening a part beyond 100 km", lambda: Project(folder))
    close_all()
    doc = App.openDocument(path)
    p_link = [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Aa"][0]
    p_link.Placement.Base = V(0, 0, 0)
    # 1. a loop of ties with no ground, made in FreeCAD
    joints = doc.getObject("Joints")
    for g in list(joints.Group):
        if hasattr(g, "ObjectToGround") and g.ObjectToGround == p_link:
            doc.removeObject(g.Name)
    cc = [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Cc"][0]
    j = joints.newObject("App::FeaturePython", "Loop")
    JointObject.Joint(j, 0)
    j.Detach1, j.Detach2 = True, True
    j.Reference1, j.Reference2 = [cc, ["", ""]], [p_link, ["", ""]]
    j.Placement1 = App.Placement()
    j.Placement2 = p_link.Placement.inverse().multiply(cc.Placement)
    j.addProperty("App::PropertyString", "NapkinFace", "Napkin", "")
    j.NapkinFace = "-x"
    for t in list(joints.Group):                 # and Cc tied back to Aa
        if hasattr(t, "ObjectToGround") and t.ObjectToGround == cc:
            doc.removeObject(t.Name)
    k = joints.newObject("App::FeaturePython", "Back")
    JointObject.Joint(k, 0)
    k.Detach1, k.Detach2 = True, True
    k.Reference1, k.Reference2 = [p_link, ["", ""]], [cc, ["", ""]]
    k.Placement1 = App.Placement()
    k.Placement2 = cc.Placement.inverse().multiply(p_link.Placement)
    k.addProperty("App::PropertyString", "NapkinFace", "Napkin", "")
    k.NapkinFace = "-x"
    doc.recompute()
    doc.save()
    close_all()
    refused("opening a loop of ties with no ground", lambda: Project(folder))
    close_all()


def test_challenger_round_10(root):
    """Each break the tenth challenger found, now held."""
    folder = os.path.join(root, "Round10")
    p = Project(folder, create=True)
    p.make_component("Gg", board(100, 100, 10), App.Placement())
    p.make_component("Ff", board(10, 10, 10), App.Placement(V(5, 5, 10), App.Rotation()))
    p.tie("Ff", "Gg", ((0, 0, 1), (5, 5, 10)))
    # 3. making or opening a project inside another's change is refused before any file is written
    other = os.path.join(root, "Round10b")
    with p.action("try a second project"):
        refused("making a project in the middle of a change", lambda: Project(other, create=True))
        refused("opening a project in the middle of a change", lambda: Project(folder))
    check("a refused make leaves no files behind", not os.path.exists(other) or files_in(other) == [], other)
    q = Project(other, create=True)
    check("the folder can still be made into a project", os.path.exists(q.path))
    q.close()
    # 2. a second view over the same files can't close them in the middle of this one's change
    second = Project(folder)
    with p.action("hold"):
        refused("closing a second view in the middle of a change", second.close)
    gname = p.link("Gg").Name
    p.save()
    p.close()
    close_all()
    # 1. a tie pointed at a look-alike object in another file
    doc = App.openDocument(os.path.join(folder, "Round10.FCStd"))
    master = App.openDocument(os.path.join(folder, "Round10 master.FCStd"))
    fake = master.addObject("App::Link", gname)
    fake.Label = "Gg"
    j = [j for j in doc.getObject("Joints").Group if getattr(j, "Reference2", None)][0]
    j.Reference1 = [fake, ["", ""]]
    master.save()
    doc.save()
    close_all()
    refused("opening a tie pointed at a look-alike in another file", lambda: Project(folder))
    close_all()


def test_challenger_round_11(root):
    """Each break the eleventh challenger found, now held."""
    folder = os.path.join(root, "Round11")
    p = Project(folder, create=True)
    p.make_component("Gg", board(), App.Placement())
    p.save()
    # 1. a refused make over a live project's folder leaves that project open and its work in place
    os.remove(p.path)
    os.remove(p.master_path)
    refused("making a project over one that's open", lambda: Project(folder, create=True))
    try:
        p.set_master("Wide", 120)
        p.save()
        check("the open project survives a refused make over it", os.path.exists(p.path) and os.path.exists(p.master_path))
    except AssemblyModeError as e:
        check("the open project survives a refused make over it", False, e)
    # 3. names too long for a file
    refused("a 250-character component name", lambda: p.make_component("G" * 250, board(), App.Placement()))
    refused("a 248-character project name", lambda: Project(os.path.join(root, "x"), "P" * 248, create=True))
    p.close()
    close_all()
    # 2. a folder that's a file
    plain = os.path.join(root, "plain")
    open(plain, "w").close()
    refused("making a project where the folder is a file", lambda: Project(plain, create=True))
    # 4. two links to one part file, made in plain FreeCAD
    doc = App.openDocument(p.path)
    gg = [o for o in doc.Objects if o.TypeId == "App::Link" and o.Label == "Gg"][0]
    copy = doc.getObject("Assembly").newObject("App::Link", "Part")
    copy.LinkedObject = gg.LinkedObject
    copy.Label = "Gcopy"
    import JointObject
    g = doc.getObject("Joints").newObject("App::FeaturePython", "Ground")
    JointObject.GroundedJoint(g, copy)
    doc.recompute()
    doc.save()
    close_all()
    refused("opening two links to one part file", lambda: Project(folder))
    close_all()


def test_challenger_round_12(root):
    """The break the twelfth challenger found, now held: a save that can't write one file writes none."""
    folder = os.path.join(root, "Round12")
    p = Project(folder, create=True)
    p.set_master("Wide", 100)
    p.make_component("Aa", {"Width": "=Wide", "Length": 90, "Thickness": 18}, App.Placement())
    p.save()
    def stamps():
        return {os.path.relpath(os.path.join(d, f), folder): os.path.getmtime(os.path.join(d, f))
                for d, _, fs in os.walk(folder) for f in fs}
    before = stamps()
    p.set_master("Wide", 250)
    p.move("Aa", App.Placement(V(0, 0, 77), App.Rotation()))
    import assembly_mode
    real = assembly_mode._saving_path               # the assembly's copy can't be written (as with a long path)
    wall = os.path.join(root, "wall")
    open(wall, "w").close()                         # a file where a folder would have to be
    assembly_mode._saving_path = lambda path: (os.path.join(wall, "x.FCStd")
                                               if os.path.realpath(path) == os.path.realpath(p.path)
                                               else real(path))
    try:
        refused("a save that can't write the assembly", p.save)
    finally:
        assembly_mode._saving_path = real
    after = stamps()
    check("a failed save leaves every file as it was, and no copies", after == before, (before, after))
    p.save()
    p.close()
    close_all()
    q = Project(folder)
    check("the next save writes it all", near(q.master_value("Wide"), 250) and near(q.link("Aa").Placement.Base.z, 77))
    q.close()
    close_all()


def test_challenger_round_13(root):
    """The thirteenth challenger's breaks, now held: a refused save leaves none of FreeCAD's temporary files."""
    folder = os.path.join(root, "Round13")
    p = Project(folder, create=True)
    p.make_component("Aa", board(), App.Placement())
    p.save()
    p.move("Aa", App.Placement(V(0, 0, 5), App.Rotation()))
    blocker = os.path.join(folder, "parts", "Aa.saving.FCStd", "inner")
    os.makedirs(blocker)                         # a folder, not empty, where the copy has to go
    open(os.path.join(blocker, "f"), "w").close()
    refused("a save blocked by a folder in the copy's place", p.save)
    left = sorted(f for f in os.listdir(os.path.join(folder, "parts")) if f not in ("Aa.FCStd", "Aa.saving.FCStd"))
    left += sorted(f for f in os.listdir(folder) if f not in ("parts", "Round13.FCStd", "Round13 master.FCStd"))
    check("a refused save leaves no temporary files", left == [], left)
    shutil.rmtree(os.path.dirname(blocker))
    p.save()
    p.close()
    close_all()


def test_challenger_round_14(root):
    """The fourteenth challenger's break, now held: cleaning up after a failed write touches only its own files."""
    import assembly_mode
    folder = os.path.join(root, "Round14")
    p = Project(folder, create=True)
    parts = os.path.join(folder, "parts")
    os.makedirs(parts, exist_ok=True)
    mine = [os.path.join(parts, n) for n in ("Cc.FCStd.mine", "Cc.saving.FCStd.keep")]
    for path in mine:
        open(path, "w").close()
    wall = os.path.join(root, "wall14")
    open(wall, "w").close()
    real = assembly_mode._saving_path
    assembly_mode._saving_path = lambda path: os.path.join(wall, "x.FCStd") if "Cc" in path else real(path)
    try:
        refused("a make whose file can't be written", lambda: p.make_component("Cc", board(), App.Placement()))
    finally:
        assembly_mode._saving_path = real
    check("a failed make leaves the user's own files alone", all(os.path.exists(f) for f in mine))
    check("and leaves no file of its own", not os.path.exists(os.path.join(parts, "Cc.FCStd")))
    p.make_component("Cc", board(), App.Placement())
    p.save()
    check("a save leaves them alone too", all(os.path.exists(f) for f in mine))
    p.close()
    close_all()


def _ok(name):
    return name.lstrip("-> ").startswith("Napkin ")


def main():
    root = tempfile.mkdtemp(prefix="assembly-mode-")
    folder = os.path.join(root, "Cabinet")
    try:
        p = build(folder)
        test_build_and_master(p)
        test_joints_are_freecad_but_name_no_faces(p)
        test_move_keeps_tie(p)
        test_undo_across_files(p)
        q = test_save_and_reopen(p, folder)
        test_moved_folder(q, folder)
        test_part_opens_alone(folder)
        test_refusals(folder)
        test_moving_the_target(folder)
        test_challenger_round_1(root)
        test_challenger_round_2(root)
        test_challenger_round_3(root)
        test_challenger_round_4(root)
        test_challenger_round_5(root)
        test_challenger_round_6(root)
        test_challenger_round_7(root)
        test_challenger_round_8(root)
        test_challenger_round_9(root)
        test_challenger_round_10(root)
        test_challenger_round_11(root)
        test_challenger_round_12(root)
        test_challenger_round_13(root)
        test_challenger_round_14(root)
    except Exception:
        traceback.print_exc()
        results["fail"] += 1
    finally:
        close_all()
        shutil.rmtree(root, ignore_errors=True)
    print(f"ASSEMBLY MODE TESTS: {results['pass']} passed, {results['fail']} failed")
    return results["fail"]


failed = main()
sys.stdout.flush()
if failed:
    os._exit(1)
