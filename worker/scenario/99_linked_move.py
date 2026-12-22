"""H743 (T523, I125, I133): a board moved flat onto another's face stays tied to it and rides it, on any of its three
directions, keeping its size; moved to another face it ties there instead. After a FreeCAD save the ties are brought up
to date: a changed target carries the tied board, a change to the tied board itself takes the tie off and says why."""
import os
import shutil
import tempfile

import FreeCAD as App

from scenario.context import face, ok, on_rect
from session import Session

requires = ()

X = 60000.0
T = 40.0
ON = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
          move_unties=True, property_edit_unties=True, move_snap_ties=True)


def board(bid, x, y, w, h, z=0.0):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[w, h]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=T, body=bid, ties=dict(ON))]


def move(oid, bid, v, ties=ON):
    return dict(id=oid, type="move", targets=[bid], vector=list(v), ties=dict(ties))


def run(ctx):
    frame = board("tg", X, 0, 100, 500) + board("mv", X + 400, 100, 200, 100) + board("o", X + 700, 0, 100, 500)
    base = ctx.FIX + frame
    snap = move("m1", "mv", (-300, 0, 0))                     # mv's left face onto tg's right face

    def ties_of(s, bid):
        return sorted((t["kind"], t["target_board"]) for t in s._collect_ties().get(bid, []))

    def size_of(box):
        return tuple(round(box[i + 3] - box[i], 3) for i in range(3))

    def mv_at(n, x, z=0.0, tied=("tg",)):
        def check(st, before, after):
            box = after["boards"]["mv"]["box"]
            return [ok(st, n), ("where the moved board is", (box[0], box[2]) == (X + x, z), box),
                    ("its size is its own", size_of(box) == (200, 100, T), box),
                    ("tied to", [t[1] for t in ties_of(ctx.S, "mv")] == list(tied), ties_of(ctx.S, "mv"))]
        return check

    ctx.step("moved flat onto a face: tied", base + [snap], mv_at(1, 100))
    ctx.step("the target moved 50: the tied board rides it",
             base + [snap, move("m2", "tg", (50, 0, 0))], mv_at(1, 150), affects=("mv",))
    ctx.step("the target's face pushed 20: the tied board rides it",
             base + [snap, dict(id="e1", type="resize_stock", distance=20.0,
                                target=dict(face=face("tg", (1, 0, 0), (X + 100, 100, 20))))],
             mv_at(1, 120), affects=("mv",))
    notch = [on_rect("r_nt", "mv", [0, 0, 1], [X + 150, 130, T], [40, 30]),
             dict(id="p_nt", type="push_pull", target=dict(rect="r_nt"), distance=-10)]
    ctx.step("a notch in the tied board goes with it", base + [snap] + notch + [move("m2", "tg", (50, 0, 0))],
             lambda st, before, after: [ok(st, 1), ("the notch's volume is still out",
                                                   abs(after["boards"]["mv"]["vol"] - (200 * 100 * T - 40 * 30 * 10)) < 0.1,
                                                   after["boards"]["mv"]["vol"])], affects=("mv",))
    ctx.step("the preference off: moved the same, not tied",
             base + [move("m1", "mv", (-300, 0, 0), dict(ON, move_snap_ties=False)), move("m2", "tg", (50, 0, 0))],
             mv_at(2, 100, tied=()))
    ctx.step("moved on to another board's face: tied there, not pulled back",
             base + [snap, move("m2", "mv", (400, 0, 0)), move("m3", "o", (30, 0, 0))],
             mv_at(2, 530, tied=("o",)), affects=("mv",))
    ctx.step("moved off the face: untied", base + [snap, move("m2", "mv", (10, 0, 0))], mv_at(1, 110, tied=()))
    onto = move("m1", "mv", (-380, 0, T))                     # down on top of tg: the thickness direction
    top = dict(id="e1", type="resize_stock", distance=10.0, target=dict(face=face("tg", (0, 0, 1), (X + 50, 400, T))))
    ctx.step("set down on a board: it rides the top face and keeps its thickness", base + [onto, top],
             mv_at(1, 20, T + 10), affects=("mv",))

    # ---------- the same through FreeCAD saves (I133) ----------
    folder = tempfile.mkdtemp(prefix="linked-move-", dir=os.path.dirname(ctx.S.path))

    def body_of(doc, bid):
        return next(o for o in doc.Objects if o.TypeId == "PartDesign::Body" and getattr(o, "BodyId", "") == bid)

    def shift(bid, dx):
        def edit(doc):
            b = body_of(doc, bid)
            pose = b.Placement
            pose.Base = pose.Base + App.Vector(dx, 0, 0)
            b.Placement = pose
        return edit

    def widen(bid, length):
        def edit(doc):
            sk = next(o for o in body_of(doc, bid).Group if o.TypeId == "Sketcher::SketchObject")
            sk.setDatum("Length", App.Units.Quantity(f"{length} mm"))
        return edit

    def thicken_other(doc):            # no Napkin action: the whole save stays FreeCAD's
        b = body_of(doc, "o")
        name = next(f"Face{i}" for i, f in enumerate(b.Tip.Shape.Faces, 1) if f.normalAt(0, 0).z > 0.9)
        th = b.newObject("PartDesign::Thickness", "Thickness")
        th.Base = (b.Tip, [name])
        th.Value = 4

    def saved_in_freecad(name, *edits):
        path = os.path.join(folder, name, "Model.FCStd")
        os.makedirs(os.path.dirname(path))
        s = Session(path, fresh=True)
        s.sync(frame + [snap])
        s.save()
        copy = path + ".fc.FCStd"
        shutil.copyfile(path, copy)
        doc = App.openDocument(copy)
        for edit in edits:
            edit(doc)
        doc.recompute()
        doc.save()
        App.closeDocument(doc.Name)
        os.replace(copy, path)
        return s, s.reload_outside()

    def left_of(s):
        return round(s.model.world_shape(s.model.body("mv")).BoundBox.XMin - X, 3)

    gone = "Tie to Tg removed: changed in FreeCAD"
    with ctx.not_checking():
        for name, edits, at, tied in (("target-moved", (shift("tg", 50),), 150, True),
                                      ("target-resized", (widen("tg", 125),), 125, True),
                                      ("tied-moved", (shift("mv", 30),), 130, False),
                                      ("tied-resized", (widen("mv", 250),), 100, False),
                                      ("kept-whole", (shift("tg", 50), thicken_other), 150, True)):
            s, info = saved_in_freecad(name, *edits)
            read_back = bool(info.get("in_freecad"))
            ctx.check(f"{name}: read back as actions unless there is no action for it",
                      read_back == (name != "kept-whole"), info.get("in_freecad"))
            ctx.check(f"{name}: where the tied board is", left_of(s) == at, left_of(s))
            ctx.check(f"{name}: tied or not", bool(ties_of(s, "mv")) == tied, ties_of(s, "mv"))
            notes = info.get("tie_notes", [])
            ctx.check(f"{name}: says why a tie went", bool(notes) != tied
                      and all(n.startswith("Tie to ") and n.endswith("removed: changed in FreeCAD") for n in notes), notes)
            if not tied:
                said = [e["op"].get("note") for e in s.applied if e["type"] == "untie"]
                ctx.check(f"{name}: the history step says so", said == notes, (said, notes))
            s.save()
            s.close()
            again = Session(s.path)
            ctx.check(f"{name}: reopened the same", left_of(again) == at, left_of(again))
            again.close()
    shutil.rmtree(folder)
    App.setActiveDocument(ctx.S.doc.Name)
    ctx.S.sync(ctx.FIX)
