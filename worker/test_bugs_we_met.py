# runner: python3
"""One small check for every bug we've met (H854, T608, P118): the FreeCAD ones. Each is the fewest actions on the
smallest model that show the bug, then what William would have seen. The merge test runs all of them; the window's
are in viewport/tests/quick/bugs_we_met.gd, and docs/bugs-we-met.md lists every bug, in or out, with why.

Add one: write a function under `@bug("H123", "what went wrong, in plain words")`. It gets a folder of its own and
returns nothing; `see(what, true or false, detail)` is what must hold. Put the bug back and see it fail
(probes/H854-bugs-back/put_back.py), then add its line to docs/bugs-we-met.md.

All run in one FreeCAD, each with its own Session. If one crashes FreeCAD, that one fails and the rest go on in
another. BUGS=<function name>,... runs only those (wildcards work).

  python3 worker/test_bugs_we_met.py        (TESTDIR=<folder> for its files)"""
import math
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from fnmatch import fnmatch

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import FreeCAD as App
except ImportError:
    App = None                 # plain python3: the part that starts FreeCAD, at the bottom

QUIET_S = 60                   # a check that prints nothing for this long (times the load slack) is stuck
BUGS = []                      # (function, job, what went wrong)
FAILS = []


def bug(job, what):
    def add(fn):
        BUGS.append((fn, job, what))
        return fn
    return add


def see(what, cond, detail=""):
    if not cond:
        FAILS.append(f"{what}  {str(detail)[:600]}")


if App is not None:
    from test_load import ball_on, bitten, half_turned_board, solids_freecad_shows      # test_load: FreeCAD's settings for a test
    import project_files
    from object_properties import inspect
    import serve
    from session import Session
    from test_freecad_edits import body_of, cabinet, chamfer, edit_in_freecad, face_named, pad_length, thickness

Z = [0, 0, 1]
LONG = "_" + "0" * 32          # an id as the app makes them; short ones are let through more easily


# ---------------- small models ----------------
def rect(rid, x, y, w, d, z=0, on=None):
    plane = dict(on=dict(body=on, normal=Z, point=[x, y, z])) if on else dict(normal=Z, origin=[x, y, z])
    return dict(id=rid, type="rect", plane=plane, size=[w, d])


def board(bid, x=0, y=0, w=100, d=50, h=20, z=0):
    return [rect("r_" + bid, x, y, w, d, z), dict(id="n_" + bid, type="new_board", target=dict(rect="r_" + bid), distance=h, body=bid)]


def move(oid, bid, *vector, **more):
    return dict(id=oid, type="move", targets=[bid], vector=list(vector), **more)


def row(bid, copies, *vector):
    return move("row", bid, *vector, copy=True, count=len(copies), new_ids=copies)


def refused(s):
    return [(st["id"], st.get("message")) for st in s.status() if st["status"] != "ok"]


def box(s, bid):
    b = s.model.world_shape(s.model.body(bid)).BoundBox
    return [round(v, 3) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]


def volume(s, bid):
    return round(s.model.world_shape(s.model.body(bid)).Volume, 2)


def boards(s):
    return sorted(s.model.bodies())


def drawn_lines(s):
    return sorted(o.SSLineId for o in s.doc.Objects if getattr(o, "SSLineId", ""))


def saved(folder, ops, name="Model"):
    s = Session(os.path.join(folder, name + ".FCStd"), fresh=True)
    s.sync(ops)
    s.save()
    return s


def both_change(s, napkin_ops, freecad_edit):
    """FreeCAD opened the model as it's saved now; Napkin goes on and saves; then FreeCAD saves its copy over it."""
    copy = s.path + ".opened.FCStd"
    shutil.copyfile(s.path, copy)
    s.sync([e["op"] for e in s.applied] + napkin_ops)
    s.save()
    edit_in_freecad(copy, freecad_edit)
    os.replace(copy, s.path)


def pad(bid, length):
    def edit(doc):
        next(o for o in body_of(doc, bid).Group if o.TypeId == "PartDesign::Pad").Length = length
    return edit


class Heard(list):
    """A window that only listens."""
    def sendall(self, data):
        self.append(data)

    def close(self):
        pass

    __hash__ = object.__hash__


# ---------------- saving, reopening, FreeCAD's saves ----------------
@bug("H048", "a save that failed was forgotten, so the work was never saved")
def failed_save_is_tried_again(folder):
    w = serve.Worker()
    path = os.path.join(folder, "Model.FCStd")
    s = w.session_for(path, fresh=True)
    s.sync(board("a"))
    w.to_save[path] = (s, None)
    os.chmod(folder, 0o500)
    try:
        first = w.save_pending()
    finally:
        os.chmod(folder, 0o700)
    see("the save fails and says why", first["failed"] and not os.path.exists(path), first)
    w.save_pending()
    s.close()
    see("the next save has the board", os.path.exists(path) and boards(Session(path)) == ["a"])


@bug("H092", "an action FreeCAD refused came back after a FreeCAD save")
def refused_action_stays_gone(folder):
    s = saved(folder, board("a") + [move("bad", "nobody", 5, 0, 0)])
    edit_in_freecad(s.path, thickness_on("a"))
    s.reload_outside()
    see("only the board's two actions are there", [e["id"] for e in s.applied] == ["r_a", "n_a"], [e["id"] for e in s.applied])


def thickness_on(bid):
    """A change Napkin has no action for, so FreeCAD's save is kept whole."""
    def edit(doc):
        b = body_of(doc, bid)
        tip = b.Tip
        t = b.newObject("PartDesign::Thickness", "Thickness")
        t.Base = (tip, [face_named(tip, (0, 0, 1))[0]])
        t.Value = 4
    return edit


@bug("H095", "Redo of an action undone before FreeCAD had it was refused: ID already reserved")
def redo_of_an_action_freecad_never_saw(folder):
    ops = [dict(op, id=f"r{i}{LONG}") for i, op in enumerate(board("a"), 1)]
    ops[1].update(target=dict(rect=ops[0]["id"]), body="b1" + LONG)
    s = Session(None)
    s.sync(ops[:1], [ops[1]["id"], ops[1]["body"]])     # undone at once: the window only says its ids are taken
    try:
        s.sync(ops)
        err = ""
    except Exception as e:
        err = str(e)
    see("the board is there", not err and not refused(s) and boards(s) == ["b1" + LONG], (err, refused(s), boards(s)))


@bug("H767", "after reopening, Undo took back one cut of a group instead of the whole group")
def undo_group_survives_reopening(folder):
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    ops = board("a") + [move("m1", "a", 5, 0, 0), move("m2", "a", 5, 0, 0)]
    s.sync(ops, groups=dict(m1="m1", m2="m1"))
    s.save()
    s.close()
    told = serve.open_reply(Session(s.path), 1)["tree"].get("groups")
    see("the window is told the two moves are one step", told == dict(m1="m1", m2="m1"), told)


@bug("H774", "a change made in FreeCAD, with nothing new in Napkin, was put aside as a branch instead of coming in")
def freecads_change_comes_in_at_once(folder):
    w = serve.Worker()
    path = os.path.join(folder, "Model.FCStd")
    s = w.session_for(path, fresh=True)
    s.sync(board("a"))
    s.save()
    edit_in_freecad(path, pad("a", 35))
    w.check_freecad_save(path, s, settle=False)
    see("the window is told to take it, not to branch", w.freecad_saves[path]["freecad"] and not w.freecad_saves[path]["branch"],
        w.freecad_saves)


@bug("H785", "Merge made a board FreeCAD's length plus Napkin's pull, not FreeCAD's length")
def merge_gives_freecads_length(folder):
    s = saved(folder, board("a"))
    both_change(s, [dict(id="up", type="push_pull", distance=6, target=dict(face=dict(body="a", normal=Z, point=[50, 25, 20])))],
                pad("a", 60))
    kept = s.record_freecad_save(None, analyze=True)
    s.merge_freecad_branch(kept["branch_id"], None)
    see("the board is 60 high", box(s, "a")[5] == 60, (kept.get("merge_kind"), box(s, "a")))


@bug("H815", "an Assembly project whose part files weren't written before a crash never got them")
def project_catches_up_after_a_crash(folder):
    path = os.path.join(folder, "Desk", ".napkin", "Desk.FCStd")
    os.makedirs(os.path.dirname(path))
    s = Session(path, fresh=True)
    s.sync(board("a"))
    s.save()
    s.close()                             # crashed before the part files
    w, window = serve.Worker(), Heard()
    w.connect(window)
    serve.on_open(w, window, dict(cmd="open", model=path, seq=1), 0)
    w.write_projects(force=True)
    parts = os.path.join(folder, "Desk", "parts")
    see("opening it writes the board's file", os.path.isdir(parts) and len(os.listdir(parts)) == 1)


@bug("H815", "reopening an Assembly project wrote every part file again")
def reopened_project_writes_nothing(folder):
    path = os.path.join(folder, "Desk", ".napkin", "Desk.FCStd")
    os.makedirs(os.path.dirname(path))
    s = Session(path, fresh=True)
    s.sync(board("a"))
    s.save()
    project_files.write_project(s)
    s.close()
    project_files.forget(path)
    note = project_files.write_project(Session(path))
    see("nothing is written", note["written"] == [], note)


@bug("H837", "a 3 x 10 chamfer made in FreeCAD was merged in as 3 x 3")
def freecads_chamfer_keeps_its_sizes(folder):
    s = saved(folder, cabinet())
    before = volume(s, "top")
    both_change(s, [move("mv" + LONG, "right", 50, 0, 0)], chamfer("Two distances", 10))
    s.record_freecad_save(None, analyze=True)
    lost = round(before - volume(s, "top"), 1)
    length = box(s, "top")[3] - box(s, "top")[0]
    see("the top loses a 3 x 10 corner", abs(lost - 15 * length) < 1, (lost, 15 * length))


@bug("H837", "a board that followed a move made in FreeCAD was back in its old place after reopening")
def what_followed_freecad_is_saved(folder):
    ties = dict(between_faces=True, corner=True, drawn_on_face=True, move_snap_ties=True)
    ops = board("goes", 0, 0, 100, 100, 40) + board("follows", 400, 0, 200, 100, 40) + board("other", 700, 0, 100, 100, 40)
    for op in ops[1::2]:
        op["ties"] = ties
    s = saved(folder, ops + [move("m", "follows", -300, 0, 0, ties=ties)])

    def edit(doc):
        b = body_of(doc, "goes")
        b.Placement = App.Placement(b.Placement.Base + App.Vector(50, 0, 0), b.Placement.Rotation)
        thickness_on("other")(doc)
    edit_in_freecad(s.path, edit)
    info = s.reload_outside()
    see("it follows", box(s, "follows")[0] == 150, box(s, "follows"))
    see("the worker knows there is something to save", info.get("ties_moved") and s.dirty, info.get("ties_moved"))


@bug("H837", "a second FreeCAD save was refused for the first one's change, already in the model")
def merge_after_a_save_kept_whole(folder):
    s = saved(folder, cabinet())
    edit_in_freecad(s.path, thickness)
    s.reload_outside()
    s.save()
    both_change(s, [move("mv" + LONG, "right", 50, 0, 0)], pad_length)
    said = s.record_freecad_save(None, analyze=True).get("clash_reason", "")
    see("the first save's Thickness isn't called new", "Thickness" not in said and "earlier FreeCAD save" in said, said)


@bug("H838", "with a Plans page, FreeCAD's change was dropped when Napkin saved first")
def freecads_save_found_by_our_own(folder):
    w, window = serve.Worker(), Heard()
    w.connect(window)
    path = os.path.join(folder, "Model.FCStd")
    s = w.session_for(path, fresh=True)
    s.sync(board("a") + board("b", 300))
    s.prepare_plans()
    s.save()
    edit_in_freecad(path, pad("b", 35))
    s.sync([e["op"] for e in s.applied] + [move("mv" + LONG, "a", 50, 0, 0)])
    w.to_save[path] = (s, None)
    w.save_pending()
    try:
        reply, _ = serve.on_reload(w, window, dict(cmd="reload", model=path, branch=True, outdir=folder, seq=1), 0)
        err = ""
    except Exception as e:
        reply, err = {}, str(e)
    see("the two sides are compared", not err and reply.get("merge_kind"), (err, reply.get("merge_kind")))


def drawn_beside_freecads_save(folder, restarted):
    """Board b was drawn and never reached the worker, or did and the worker stopped; FreeCAD made board a 35 thick."""
    w, window = serve.Worker(), Heard()
    w.connect(window)
    path = os.path.join(folder, "Model.FCStd")
    s = w.session_for(path, fresh=True)
    s.sync(board("a"))
    s.save()
    edit_in_freecad(path, pad("a", 35))
    if restarted:
        s.close()
        w = serve.Worker()
        w.connect(window)
    ops = board("a") + board("b", 300)
    req = dict(cmd="reload", model=path, branch=True, outdir=folder, seq=1, oplog={"ops": ops, "groups": {o["id"]: "g" for o in ops[2:]}})
    reply, after = serve.on_reload(w, window, req, 0)
    if after:
        after[0].save(folder)
    w.sessions[path].close()                     # FreeCAD hands an open document back for its own path
    return reply, Session(path), {o["id"] for o in ops[2:]}


@bug("H885", "after the worker stopped, FreeCAD's save couldn't be taken in, however often you asked")
def a_new_worker_keeps_both_versions(folder):
    reply, again, drawn = drawn_beside_freecads_save(folder, restarted=True)
    see("FreeCAD's version is the line", box(again, "a")[5] == 35 and "b" not in again.model.bodies(), reply.get("merge_kind"))
    branch = {b["id"] for b in again.tree["branches"]}
    see("what Napkin had not saved is a branch, in the file", drawn <= branch and {d["id"] for d in reply["dropped"]} == drawn, again.tree)
    see("and one step to undo, as it was", {again.tree["groups"].get(i) for i in drawn} == {"g"}, again.tree["groups"])


@bug("H885", "an action whose sync failed was left out when FreeCAD's save was taken in")
def an_action_left_out_of_a_sync_is_kept(folder):
    reply, again, _ = drawn_beside_freecads_save(folder, restarted=False)
    see("both sides are in", reply.get("merge_kind") == "auto_merged" and box(again, "a")[5] == 35 and "b" in again.model.bodies(),
        (reply.get("merge_kind"), reply.get("clash_reason")))


@bug("H842", "a model with a Plans page could never merge with a FreeCAD save")
def plans_page_doesnt_stop_a_merge(folder):
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    s.sync(board("a") + board("b", 300))
    s.prepare_plans()
    s.save()
    both_change(s, [move("mv" + LONG, "a", 50, 0, 0)], pad("b", 35))
    said = s.record_freecad_save(None, analyze=True)
    see("both changes are in", box(s, "a")[0] == 50 and box(s, "b")[5] == 35, (said.get("merge_kind"), said.get("clash_reason")))


# ---------------- what William met lately ----------------
@bug("H933", "pulling the top to another board failed after pulling the bottom")
def fit_opposite_last_pull(folder):
    ops = board("b1", -118, -46, 118, 46, 15.3) + board("b2", -121, -49, 124, 52, 7)
    ops += [dict(id="down", type="push_pull", distance=4,
                 target=dict(face=dict(body="b2", normal=[0, 0, -1], point=[-33, -46.769, 0]))),
            dict(id="top", type="fit", body="b2", target_body="b1", axis=2,
                 face=dict(normal=Z, point=[-59, -23, 15.3]), fit_mode=0, reverse=True)]
    s = Session(None)
    s.sync(ops)
    see("the top meets Board 1 and the bottom stays put",
        not refused(s) and box(s, "b2") == [-121, -49, -4, 3, 3, 15.3], (refused(s), box(s, "b2")))
    s.sync(ops + [move("raise", "b1", 0, 0, 2)])
    see("the fitted top follows Board 1", box(s, "b2") == [-121, -49, -4, 3, 3, 17.3], box(s, "b2"))
    s.close()


@bug("H931", "a refused rounding blamed a wide face and left no way to leave out the edges that stopped it")
def a_refusal_names_the_edge_that_stops_it(folder):
    s = Session("")
    stock = board("b1")
    top = dict(body="b1", a=[0, 0, 20], b=[100, 0, 20])
    bottom = dict(body="b1", a=[0, 0, 0], b=[100, 0, 0])
    upright = dict(body="b1", a=[100, 50, 0], b=[100, 50, 20])
    for kind, size in (("fillet", dict(radius=30)), ("chamfer", dict(size=30))):
        s.sync(stock + [dict(id=kind, type=kind, targets=[upright, top, top], **size)])
        answer = s.status()[-1]
        see(kind + " marks both picks of the bad edge and keeps the good one",
            answer.get("blocked_targets") == [1, 2] and "19.99 mm" in answer["message"], answer)
        see("the refusal makes no cut", abs(s.model.body("b1").Tip.Shape.Volume - 100000) < 1e-4)
    s.sync(stock + [dict(id="pair", type="fillet", radius=12, targets=[top, bottom])])
    answer = s.status()[-1]
    see("both work at 12 alone, together only at 9.99, leaving out one is enough",
        len(answer.get("blocked_targets", [])) == 1 and "alone" in answer["message"]
        and "9.99 mm" in answer["message"] and "12 mm" in answer["message"], answer)
    # A stalled search must never mark an untried edge, even if it too would have failed.
    from unittest.mock import patch
    import fillet
    with patch.object(fillet, "EDGE_REFUSAL_SECONDS", 0):
        s.sync(stock + [dict(id="none", type="chamfer", size=30, targets=[top, upright])])
        answer = s.status()[-1]
        see("no trials means no marked edges and no claim about a smaller size",
            not answer.get("blocked_targets") and "stopped looking" in answer["message"]
            and "try fewer edges" in answer["message"].lower() and "size" not in answer["message"], answer)
    with patch.object(fillet, "monotonic", side_effect=[0, 1, 16]):
        s.sync(stock + [dict(id="partial", type="fillet", radius=30, targets=[top, top, bottom, upright])])
        answer = s.status()[-1]
        see("only the first edge was tried and failed, so mark both of its picks",
            answer.get("blocked_targets") == [0, 1] and "At least 1 edge fails even alone" in answer["message"]
            and "stopped looking" in answer["message"] and "Leave out" not in answer["message"], answer)
    with patch.object(fillet, "monotonic", side_effect=[0, 1, 2, 3, 16]):
        s.sync(stock + [dict(id="group", type="fillet", radius=12, targets=[top, bottom, upright])])
        answer = s.status()[-1]
        see("unfinished group search leaves individually good picks alone",
            not answer.get("blocked_targets") and "stopped looking" in answer["message"]
            and "Leave out" not in answer["message"], answer)
    with patch.object(fillet, "monotonic", side_effect=[0, 1, 2, 16]):
        s.sync(stock + [dict(id="smaller", type="fillet", radius=12, targets=[top, bottom])])
        answer = s.status()[-1]
        see("a completed subset survives an interrupted size search",
            answer.get("blocked_targets") == [1] and "Leave out 1" in answer["message"]
            and "stopped looking" in answer["message"] and "size" not in answer["message"], answer)
    with patch.object(fillet, "EDGE_REFUSAL_SECONDS", 0):
        ops = stock + [rounded("round", "b1", 0, 100, 20)]
        s.sync(ops)
        s.sync(ops + [dict(id="thin", type="property_edit", body="b1", object=pad_of(s, "b1"),
                           property="Length", value="4", mode="value")])
        answer = s.status()[-1]
        see("an edit that breaks a later rounding also stops and offers the preceding step",
            "stopped looking" in answer["message"] and "step 1" in answer["message"]
            and "smaller" not in answer["message"], answer)
    # A sharp corner needs more setback than its radius. Both faces are at least 20 mm wide.
    pts = [[0, 0, 0], [20, 0, 0], [20, 4, 0]]
    lines = [dict(id=f"l{i}", type="line", plane=dict(origin=pts[i], normal=Z), end=pts[(i + 1) % 3]) for i in range(3)]
    lines[2]["outline"] = pts
    wedge = dict(id="n", type="new_board", target=dict(rect="l2"), distance=20, body="a")
    tip = dict(body="a", a=pts[0], b=[0, 0, 20])
    s.sync(lines + [wedge, dict(id="tip", type="fillet", radius=5, targets=[tip])])
    answer = s.status()[-1]
    see("a wide face isn't a reason to refuse a small radius",
        answer.get("blocked_targets") == [0] and "across" not in answer["message"]
        and "largest size" in answer["message"], answer)


@bug("H647", "stray dots beside a board with rounded corners")
def no_dots_beside_a_rounded_corner(folder):
    from export import _mesh_bytes
    import struct
    ends = [(x, y, z) for x in (0, 100) for y in (0, 50) for z in (0, 20)]
    edges = [(a, b) for a in ends for b in ends if a < b and sum(p != q for p, q in zip(a, b)) == 1]
    s = Session(None)
    s.sync(board("a") + [dict(id="f", type="fillet", radius=5, targets=[dict(body="a", a=a, b=b) for a, b in edges])])
    see("the corners are rounded", not refused(s), refused(s))
    data, at, lists = _mesh_bytes(s.model.world_shape(s.model.body("a"))), 0, []
    for _ in range(3):                    # triangles, normals, then the lines the window draws
        n = struct.unpack_from("<I", data, at + 4)[0]
        lists.append(struct.unpack_from(f"<{n * 3}f", data, at + 8))
        at += 8 + n * 12
    flat = lists[2]
    dots = [flat[i:i + 3] for i in range(0, len(flat), 6) if flat[i:i + 3] == flat[i + 3:i + 6]]
    see("no line is a dot", not dots, dots[:3])


@bug("H791", "Trim with one board of a row among those picked was refused with a Python error")
def trim_a_board_of_a_row(folder):
    ops = board("a", 40, 340, 240, 50) + [row("a", ["b", "c"], 0, 40, 0)] + board("p", 40, 330, 240, 20)
    s = Session(None)
    s.sync(ops)
    before = volume(s, "c")
    s.sync(ops + [dict(id="t", type="solid", kind="trim", targets=["a", "b", "p", "c"], follow=True)])
    see("the row's third board is cut", not refused(s) and volume(s, "c") < before, (refused(s), before, volume(s, "c")))


@bug("H796", "trimming a board of a row was refused because the next one touches it")
def trim_a_board_beside_its_neighbour(folder):
    ops = (board("a", 100, 0, 300, 50) + [row("a", ["b", "c"], 0, 80, 0)] + board("e", 380, -10, 60, 300, 15, -5)
           + [dict(id="ends", type="solid", kind="trim", targets=["e", "a", "b", "c"], follow=True)]
           + board("k", 200, 90, 20, 100, 30, 10))
    s = Session(None)
    s.sync(ops + [dict(id="t", type="solid", kind="trim", targets=["k", "b"], follow=True)])
    want = 300 * 50 * 20 - 20 * 50 * 10 - 20 * 40 * 10
    see("it loses its end and what crosses it, no more", not refused(s) and volume(s, "b") == want, (refused(s), volume(s, "b"), want))


@bug("H873", "a refused Trim by several boards had already made some of its cuts, and saved them")
def a_refused_cut_leaves_nothing(folder):
    # sides: one with a linked copy (c), and a mirrored pair (l and r); a row of shelves; a back that only touches
    ops = (board("l", 0, 0, 20, 200, 100) + [move("copy", "l", 150, 0, 0, copy=True, count=1, new_ids=["c"]),
            dict(id="mir", type="mirror", targets=["l"], new_ids=["r"], plane=dict(point=[160, 0, 0], normal=[1, 0, 0]))]
            + board("s", 10, 0, 300, 180, 10, 10) + [row("s", ["s2"], 0, 0, 40)] + board("back", -10, 100, 340, 10, 120, -10))
    shelves, back = ["s", "s2"], ["back"]
    for name, kind, pieces, on in (("last", "trim", [shelves, back], "lrc"), ("first", "trim", [back, shelves], "lrc"),
                                   ("subtract", "subtract", [["s"], back], "l")):
        s = saved(folder, ops, name)
        look = lambda s: {b: (volume(s, b), box(s, b)) for b in boards(s)}
        before, objects = look(s), sorted(o.Name for o in s.doc.Objects)
        cuts = [dict(id=f"cut{i}", type="solid", kind=kind, targets=[*by, *on], **(dict(follow=True, cutters=len(by)) if kind == "trim" else {}))
                for i, by in enumerate(pieces)]
        group = {c["id"]: "cut0" for c in cuts}
        s.sync(ops + cuts, groups=group)
        why = refused(s)
        see(f"{name}: every cut is refused, for the same reason", [oid for oid, _ in why] == list(group)
            and len({text for _, text in why}) == 1 and "in two" in why[0][1], why)
        see(f"{name}: the boards and the file's objects are as they were", look(s) == before
            and sorted(o.Name for o in s.doc.Objects) == objects, (before, look(s)))
        s.save()
        again = Session(s.path)
        see(f"{name}: so is the saved file", look(again) == before and len(again.applied) == len(ops), (look(again), len(again.applied)))
        again.close()
        s.sync(ops + cuts + [move("later", "back", 0, 50, 0)], groups=group)
        see(f"{name}: what you did next still happens", box(s, "back")[1] == before["back"][1][1] + 50, refused(s))
        s.sync(ops[:-2], removed=list(group))
        see(f"{name}: and Undo goes on from there", boards(s) == sorted(set(before) - {"back"}) and not refused(s), (boards(s), refused(s)))
        s.close()


@bug("H804", "the lines of a pulled drawing stayed behind")
def pulled_lines_go(folder):
    pts = [[0, 0, 0], [100, 0, 0], [0, 60, 0]]
    lines = [dict(id=f"l{i}", type="line", plane=dict(origin=pts[i], normal=Z), end=pts[(i + 1) % 3]) for i in range(3)]
    lines[2]["outline"] = pts
    s = Session(None)
    s.sync(lines + [dict(id="n", type="new_board", target=dict(rect="l2"), distance=20, body="a")])
    see("the board is there and its lines aren't", boards(s) == ["a"] and drawn_lines(s) == [], (refused(s), drawn_lines(s)))
    s.sync(lines)
    see("Undo brings the lines back", drawn_lines(s) == ["l0", "l1", "l2"], drawn_lines(s))


@bug("H914", "a loop pulled beyond the edge left its drawing on the board")
def outward_loop_takes_its_lines(folder):
    s = Session(None)
    points = [[100, 10, 20], [125, 25, 20], [100, 40, 20]]
    lines = [dict(id=f"l{i}", type="line", plane=dict(on=dict(body="b1", normal=Z, point=points[a])),
                  end=points[b]) for i, (a, b) in enumerate([(0, 1), (2, 1), (2, 0)])]
    region = dict(normal=Z, outline=points, holes=[], lines=[line["id"] for line in lines])
    s.sync(board("b1") + lines + [dict(id="n", type="new_board", body="b2", distance=15, target=dict(region=region))])
    see("a separate board and no loose lines", boards(s) == ["b1", "b2"] and not drawn_lines(s),
        (refused(s), drawn_lines(s)))


@bug("H897", "pulling a slice of a circle left its arcs behind, or took lines before other areas could be pulled")
def pulled_slice_of_a_circle_takes_its_arcs(folder):
    r = 12.7
    r_chord = r * math.cos(math.pi / 64.0)      # a rim snap on a 64-sided circle chord sits 0.015 mm inside the true circle
    rim1 = [r_chord * math.cos(math.radians(60)), r_chord * math.sin(math.radians(60)), 0.0]
    rim2 = [r * math.cos(math.radians(-30)), r * math.sin(math.radians(-30)), 0.0]
    a1_mid, a2_mid = [7.0, 3.5, 0.0], [3.7, -5.8, 0.0]

    def arc_pts(a, mid, b):
        from common import V
        va, vm, vb = V(*a), V(*mid), V(*b)
        half = (vb - va).Length * 0.5
        along = (vb - va) * (1.0 / (2.0 * half))
        cm = (va + vb) * 0.5
        sag = vm - cm
        sag -= along * sag.dot(along)
        h = sag.Length
        side = sag * (1.0 / h)
        hs = 2.0 * math.atan2(h, half)
        rad = (half * half + h * h) / (2.0 * h)
        cnt = max(2, math.ceil(64 * hs / math.pi))
        pts = [list(a)]
        for i in range(1, cnt):
            ang = (2.0 * i / cnt - 1.0) * hs
            rise = 2.0 * rad * math.sin((hs + ang) * 0.5) * math.sin((hs - ang) * 0.5)
            p = cm + along * (rad * math.sin(ang)) + side * rise
            pts.append([p.x, p.y, p.z])
        pts.append(list(b))
        return pts

    c_pts = [[r * math.cos(math.radians(-30 + 90 * k / 16.0)), r * math.sin(math.radians(-30 + 90 * k / 16.0)), 0.0]
             for k in range(1, 16)]
    wedge_outline = arc_pts([0, 0, 0], a2_mid, rim2)[:-1] + [rim2] + c_pts + list(reversed(arc_pts([0, 0, 0], a1_mid, rim1)))[:-1]
    draw = [
        dict(id="c1", type="circle", plane=dict(origin=[0, 0, 0], normal=Z), radius=r),
        dict(id="a1", type="arc", plane=dict(origin=[0, 0, 0], normal=Z), mid=a1_mid, end=rim1),
        dict(id="a2", type="arc", plane=dict(origin=[0, 0, 0], normal=Z), mid=a2_mid, end=rim2),
    ]
    pull_wedge = dict(id="nb1", type="new_board",
                      target=dict(rect="c1", region=dict(outline=wedge_outline, holes=[], normal=Z, lines=["a1", "a2"])),
                      distance=30.0, body="w")
    guide_op = dict(id="g1", type="guide", point=[10.0, 0.0, 0.0], direction=[0.0, 1.0, 0.0])
    mv_wedge = move("mv", "w", 50, 0, 0)
    pull_whole = dict(id="nb2", type="new_board", target=dict(rect="c1"), distance=20.0, body="whole")

    # 1. William's steps: after pulling the wedge, arcs stay (and measuring/saving+reopening keeps them pullable).
    s = Session(os.path.join(folder, "Circle.FCStd"), fresh=True)
    s.sync(draw + [pull_wedge])
    see("right after pulling the wedge, both arcs and the circle stay",
        not refused(s) and boards(s) == ["w"] and drawn_lines(s) == ["a1", "a2"] and s.model.rect_obj("c1") is not None,
        (refused(s), drawn_lines(s), s.model.rect_obj("c1")))
    s.sync(draw + [pull_wedge, guide_op])
    see("measuring (a guide) is not an action: arcs still stay",
        not refused(s) and drawn_lines(s) == ["a1", "a2"], (refused(s), drawn_lines(s)))
    s.save()
    path = s.path
    s.close()
    s = Session(path)
    see("saving and reopening right after the pull keeps both arcs pullable",
        boards(s) == ["w"] and drawn_lines(s) == ["a1", "a2"] and s.model.rect_obj("c1") is not None,
        (boards(s), drawn_lines(s)))
    # The next action (moving the wedge) retires both arcs and keeps the circle to pull whole.
    s.sync(draw + [pull_wedge, guide_op, mv_wedge])
    see("moving the wedge retires both arcs and keeps the circle",
        not refused(s) and drawn_lines(s) == [] and s.model.rect_obj("c1") is not None,
        (refused(s), drawn_lines(s), s.model.rect_obj("c1")))
    # Undo of that next action brings both arcs back; redo takes them again.
    s.sync(draw + [pull_wedge, guide_op])
    see("undoing the move brings both arcs back",
        not refused(s) and drawn_lines(s) == ["a1", "a2"], (refused(s), drawn_lines(s)))
    s.sync(draw + [pull_wedge, guide_op, mv_wedge])
    see("redoing the move takes both arcs again",
        not refused(s) and drawn_lines(s) == [], (refused(s), drawn_lines(s)))
    s.sync(draw + [pull_wedge, guide_op, mv_wedge, pull_whole])
    see("the circle still pulls whole after the arcs go",
        not refused(s) and boards(s) == ["w", "whole"] and abs(volume(s, "whole") - math.pi * r * r * 20.0) < 0.05,
        (refused(s), volume(s, "whole") if "whole" in boards(s) else None))
    # Hide + reopen keeps arcs gone and circle ready.
    s.sync(draw + [pull_wedge, mv_wedge, dict(id="hd", type="hide", targets=["w"], hidden=True)])
    w_vol = volume(s, "w")
    s.save()
    s.close()
    s = Session(path)
    see("reopened moved+hidden wedge keeps arcs gone and circle ready",
        boards(s) == ["w"] and drawn_lines(s) == [] and s.model.rect_obj("c1") is not None and volume(s, "w") == w_vol,
        (drawn_lines(s), s.model.rect_obj("c1"), volume(s, "w")))
    s.close()

    # 2. A circle divided into three wedges by three spokes: all three pull one after another.
    def spoke_wedge(a0_deg, a1_deg):
        arc = [[r * math.cos(math.radians(a0_deg + (a1_deg - a0_deg) * k / 16.0)),
                r * math.sin(math.radians(a0_deg + (a1_deg - a0_deg) * k / 16.0)), 0.0] for k in range(17)]
        return [[0.0, 0.0, 0.0]] + arc

    spokes = [
        dict(id="c3", type="circle", plane=dict(origin=[0, 0, 0], normal=Z), radius=r),
        dict(id="s1", type="line", plane=dict(origin=[0, 0, 0], normal=Z), end=[r, 0.0, 0.0]),
        dict(id="s2", type="line", plane=dict(origin=[0, 0, 0], normal=Z),
             end=[r * math.cos(math.radians(120)), r * math.sin(math.radians(120)), 0.0]),
        dict(id="s3", type="line", plane=dict(origin=[0, 0, 0], normal=Z),
             end=[r * math.cos(math.radians(240)), r * math.sin(math.radians(240)), 0.0]),
    ]
    w1 = dict(id="pw1", type="new_board",
              target=dict(rect="c3", region=dict(outline=spoke_wedge(0, 120), holes=[], normal=Z, lines=["s1", "s2", "s3"])),
              distance=10.0, body="w1")
    w2 = dict(id="pw2", type="new_board",
              target=dict(rect="c3", region=dict(outline=spoke_wedge(120, 240), holes=[], normal=Z, lines=["s1", "s2", "s3"])),
              distance=20.0, body="w2")
    w3 = dict(id="pw3", type="new_board",
              target=dict(rect="c3", region=dict(outline=spoke_wedge(240, 360), holes=[], normal=Z, lines=["s1", "s2", "s3"])),
              distance=30.0, body="w3")
    s2 = Session(None)
    s2.sync(spokes + [w1, w2, w3])
    third = math.pi * r * r / 3.0
    see("three-spoke circle pulls all three wedges one after another",
        not refused(s2) and boards(s2) == ["w1", "w2", "w3"]
        and abs(volume(s2, "w1") - third * 10.0) < 0.05
        and abs(volume(s2, "w2") - third * 20.0) < 0.05
        and abs(volume(s2, "w3") - third * 30.0) < 0.05
        and drawn_lines(s2) == ["s1", "s2", "s3"],
        (refused(s2), boards(s2), drawn_lines(s2)))
    s2.sync(spokes + [w1, w2, w3, move("m3", "w1", 40, 0, 0)])
    see("next action after pulling all three wedges retires all three spokes",
        not refused(s2) and drawn_lines(s2) == [] and s2.model.rect_obj("c3") is not None,
        (refused(s2), drawn_lines(s2)))
    # Pulling only one wedge and moving leaves two unpulled wedges, so all three spokes stay; pulling a second and moving retires them.
    s2.sync(spokes + [w1, move("m1", "w1", 40, 0, 0)])
    see("two unpulled wedges keep all three spokes after a move",
        not refused(s2) and drawn_lines(s2) == ["s1", "s2", "s3"], (refused(s2), drawn_lines(s2)))
    s2.sync(spokes + [w1, move("m1", "w1", 40, 0, 0), w2, move("m2", "w2", -40, 0, 0)])
    see("leaving one unpulled wedge retires all three spokes on the next move",
        not refused(s2) and drawn_lines(s2) == [] and s2.model.rect_obj("c3") is not None,
        (refused(s2), drawn_lines(s2)))
    s2.close()

    # 3. Rectangle's two halves pulled 20 and 40; and a 2x2 window grid keeps its lines while >= 2 panes are unpulled.
    s3 = Session(None)
    rect_ops = [
        rect("r1", 0, 0, 100, 60),
        dict(id="div", type="line", plane=dict(origin=[50, 0, 0], normal=Z), end=[50, 60, 0]),
    ]
    left_half = dict(id="nr1", type="new_board",
                     target=dict(rect="r1", region=dict(outline=[[0, 0, 0], [50, 0, 0], [50, 60, 0], [0, 60, 0]], holes=[], normal=Z, lines=["div"])),
                     distance=20, body="left")
    right_half = dict(id="nr2", type="new_board",
                      target=dict(rect="r1", region=dict(outline=[[50, 0, 0], [100, 0, 0], [100, 60, 0], [50, 60, 0]], holes=[], normal=Z, lines=["div"])),
                      distance=40, body="right")
    s3.sync(rect_ops + [left_half, right_half])
    see("rectangle two halves pull 20 and 40 one after another",
        not refused(s3) and boards(s3) == ["left", "right"]
        and abs(volume(s3, "left") - 60000.0) < 0.05 and abs(volume(s3, "right") - 120000.0) < 0.05
        and drawn_lines(s3) == ["div"],
        (refused(s3), boards(s3), drawn_lines(s3)))
    s3.sync(rect_ops + [left_half, right_half, move("mr", "left", -30, 0, 0)])
    see("next action after pulling both halves retires the divider and keeps the rectangle",
        not refused(s3) and drawn_lines(s3) == [] and s3.model.rect_obj("r1") is not None,
        (refused(s3), drawn_lines(s3)))
    # 2x2 window grid: 1 pane pulled + move keeps both grid lines; 3 panes pulled + move retires both.
    grid = [
        rect("g_r", 0, 0, 100, 100),
        dict(id="gv", type="line", plane=dict(origin=[50, 0, 0], normal=Z), end=[50, 100, 0]),
        dict(id="gh", type="line", plane=dict(origin=[0, 50, 0], normal=Z), end=[100, 50, 0]),
    ]
    pane = lambda pid, bid, x0, y0: dict(
        id=pid, type="new_board",
        target=dict(rect="g_r", region=dict(outline=[[x0, y0, 0], [x0 + 50, y0, 0], [x0 + 50, y0 + 50, 0], [x0, y0 + 50, 0]],
                                            holes=[], normal=Z, lines=["gv", "gh"])),
        distance=15, body=bid)
    p1, p2, p3 = pane("gp1", "p1", 0, 0), pane("gp2", "p2", 50, 0), pane("gp3", "p3", 0, 50)
    s3.sync(grid + [p1, move("mg1", "p1", 0, 0, 30)])
    see("window grid with one pane pulled keeps its grid after a move",
        not refused(s3) and drawn_lines(s3) == ["gh", "gv"], (refused(s3), drawn_lines(s3)))
    s3.sync(grid + [p1, move("mg1", "p1", 0, 0, 30), p2, p3, move("mg2", "p2", 0, 0, 30)])
    see("window grid with one pane left retires both grid lines after a move",
        not refused(s3) and drawn_lines(s3) == [] and s3.model.rect_obj("g_r") is not None,
        (refused(s3), drawn_lines(s3)))
    # Same rule for polygon, curve, and circle slice on a board face.
    s3.sync([
        dict(id="p1", type="polygon", plane=dict(origin=[200, 0, 0], normal=Z), radius=40, sides=6),
        dict(id="pl1", type="line", plane=dict(origin=[200, 0, 0], normal=Z), end=[240, 0, 0]),
        dict(id="pl2", type="line", plane=dict(origin=[200, 0, 0], normal=Z), end=[220, 40 * math.sin(math.pi / 3), 0]),
        dict(id="np", type="new_board",
             target=dict(rect="p1", region=dict(outline=[[200, 0, 0], [240, 0, 0], [220, 40 * math.sin(math.pi / 3), 0]],
                                                holes=[], normal=Z, lines=["pl1", "pl2"])),
             distance=15, body="slice"),
        move("mp", "slice", 50, 0, 0),
    ])
    see("polygon slice retires its lines on the next action and keeps the polygon",
        not refused(s3) and drawn_lines(s3) == [] and s3.model.rect_obj("p1") is not None,
        (refused(s3), drawn_lines(s3)))
    s3.sync([
        rect("rc", 0, 0, 100, 60),
        dict(id="cv", type="curve", plane=dict(origin=[50, 0, 0], normal=Z),
             poles=[[50, 0, 0], [60, 20, 0], [40, 40, 0], [50, 60, 0]]),
        dict(id="nc", type="new_board",
             target=dict(rect="rc", region=dict(outline=[[0, 0, 0], [50, 0, 0], [55, 20, 0], [45, 40, 0], [50, 60, 0], [0, 60, 0]],
                                                holes=[], normal=Z, lines=["cv"])),
             distance=15, body="curved_half"),
        move("mc", "curved_half", 0, 100, 0),
    ])
    see("curve dividing a rectangle retires on the next action",
        not refused(s3) and drawn_lines(s3) == [] and s3.model.rect_obj("rc") is not None,
        (refused(s3), drawn_lines(s3)))
    on_top = dict(on=dict(body="base", normal=Z, point=[50, 30, 20]))
    s3.sync(board("base", 0, 0, 100, 60, 20) + [
        dict(id="cf", type="circle", plane=on_top, radius=20),
        dict(id="fl1", type="line", plane=on_top, end=[70, 30, 20]),
        dict(id="fl2", type="line", plane=on_top, end=[50, 50, 20]),
        dict(id="fp", type="push_pull",
             target=dict(rect="cf", region=dict(
                 outline=[[50, 30, 20], [70, 30, 20]] + [[50 + 20 * math.cos(math.radians(a)), 30 + 20 * math.sin(math.radians(a)), 20]
                                                        for a in range(10, 90, 10)] + [[50, 50, 20]],
                 holes=[], normal=Z, lines=["fl1", "fl2"])),
             distance=-5),
        move("mb", "base", 20, 0, 0),
    ])
    see("circle slice cut on a board face retires its lines on the next action and keeps the circle",
        not refused(s3) and drawn_lines(s3) == [] and s3.model.rect_obj("cf") is not None,
        (refused(s3), drawn_lines(s3)))
    s3.close()


@bug("H897", "rebuilding a saved model with two halves pulled lost the second board")
def old_model_with_pulled_halves_rebuilds_same_boards(folder):
    rect_ops = [
        rect("r1", 0, 0, 100, 60),
        dict(id="div", type="line", plane=dict(origin=[50, 0, 0], normal=Z), end=[50, 60, 0]),
    ]
    left_half = dict(id="nr1", type="new_board",
                     target=dict(rect="r1", region=dict(outline=[[0, 0, 0], [50, 0, 0], [50, 60, 0], [0, 60, 0]], holes=[], normal=Z, lines=["div"])),
                     distance=20, body="left")
    right_half = dict(id="nr2", type="new_board",
                      target=dict(rect="r1", region=dict(outline=[[50, 0, 0], [100, 0, 0], [100, 60, 0], [50, 60, 0]], holes=[], normal=Z, lines=["div"])),
                      distance=40, body="right")
    # 1. Both halves pulled back-to-back, saved, reopened and rebuilt fresh.
    back_to_back = rect_ops + [left_half, right_half]
    s = Session(os.path.join(folder, "BackToBack.FCStd"), fresh=True)
    s.sync(back_to_back)
    s.save()
    path = s.path
    s.close()
    reopened = Session(path)
    fresh = Session(None)
    fresh.sync(back_to_back)
    see("old model with back-to-back half pulls rebuilds both boards identically",
        not refused(fresh) and boards(reopened) == ["left", "right"] and boards(fresh) == ["left", "right"]
        and abs(volume(fresh, "left") - 60000.0) < 0.05 and abs(volume(fresh, "right") - 120000.0) < 0.05,
        (refused(fresh), boards(reopened), boards(fresh)))
    reopened.close()
    fresh.close()

    # 2. Both halves pulled WITH other work between them: div is named by the later pull so it is never gone before it.
    with_work_between = rect_ops + [left_half, move("m_mid", "left", -40, 0, 0), right_half]
    s2 = Session(os.path.join(folder, "WorkBetween.FCStd"), fresh=True)
    s2.sync(with_work_between)
    see("rebuilding a model with other work between two half pulls keeps both boards",
        not refused(s2) and boards(s2) == ["left", "right"]
        and abs(volume(s2, "left") - 60000.0) < 0.05 and abs(volume(s2, "right") - 120000.0) < 0.05,
        (refused(s2), boards(s2)))
    s2.save()
    p2 = s2.path
    s2.close()
    s2 = Session(p2)
    see("reopened model with work between half pulls keeps both boards",
        boards(s2) == ["left", "right"]
        and abs(volume(s2, "left") - 60000.0) < 0.05 and abs(volume(s2, "right") - 120000.0) < 0.05,
        boards(s2))
    # A later action after the second half pull (not named by anything further) now retires div.
    s2.sync(with_work_between + [move("m_end", "right", 40, 0, 0)])
    see("an action after the last pull retires the divider",
        not refused(s2) and drawn_lines(s2) == [], (refused(s2), drawn_lines(s2)))
    s2.close()

    # 3. Sweep along the dividing line keeps its path both live and when rebuilt from an older model.
    sweep_setup = rect_ops + [
        dict(id="c1", type="circle", plane=dict(origin=[50, 0, 0], normal=[0, -1, 0]), radius=5.0),
    ]
    sweep_op = dict(id="sw1", type="sweep", profile=dict(rect="c1"), path=["div"], body="rod")
    rod_vol = math.pi * 25.0 * 60.0
    s_live = Session(None)
    s_live.sync(sweep_setup + [left_half])
    s_live.sync(sweep_setup + [left_half, sweep_op])
    see("sweep along the dividing line succeeds live and keeps left and rod",
        not refused(s_live) and boards(s_live) == ["left", "rod"]
        and abs(volume(s_live, "left") - 60000.0) < 0.05 and abs(volume(s_live, "rod") - rod_vol) < 0.2
        and drawn_lines(s_live) == ["div"],
        (refused(s_live), boards(s_live), drawn_lines(s_live)))
    s_live.close()

    s_rebuilt = Session(os.path.join(folder, "SweepDivider.FCStd"), fresh=True)
    s_rebuilt.sync(sweep_setup + [left_half, sweep_op])
    see("sweep along the dividing line rebuilds left and rod cleanly",
        not refused(s_rebuilt) and boards(s_rebuilt) == ["left", "rod"]
        and abs(volume(s_rebuilt, "left") - 60000.0) < 0.05 and abs(volume(s_rebuilt, "rod") - rod_vol) < 0.2
        and drawn_lines(s_rebuilt) == ["div"],
        (refused(s_rebuilt), boards(s_rebuilt), drawn_lines(s_rebuilt)))
    s_rebuilt.save()
    sp = s_rebuilt.path
    s_rebuilt.close()
    s_rebuilt = Session(sp)
    see("reopened sweep along the dividing line keeps left and rod",
        boards(s_rebuilt) == ["left", "rod"] and drawn_lines(s_rebuilt) == ["div"],
        (boards(s_rebuilt), drawn_lines(s_rebuilt)))
    s_rebuilt.close()

    s_between = Session(None)
    s_between.sync(sweep_setup + [left_half, move("m_mid2", "left", -40, 0, 0), sweep_op])
    see("sweep along the dividing line after other work rebuilds left and rod",
        not refused(s_between) and boards(s_between) == ["left", "rod"]
        and abs(volume(s_between, "rod") - rod_vol) < 0.2,
        (refused(s_between), boards(s_between)))
    s_between.close()


@bug("H817", "a pull that ended on a tenon jumped to another face when the tenon was cut off")
def cut_off_face_leaves_the_length(folder):
    ops = (board("a", 0, 0, 200, 100, 18) + board("tall", 300, 0, 40, 40, 60)
           + [rect("tr", 310, 10, 20, 20, 60, on="tall"), dict(id="tp", type="push_pull", target=dict(rect="tr"), distance=20),
              rect("pr", 50, 50, 40, 40, 18, on="a"),
              dict(id="pp", type="push_pull", target=dict(rect="pr"), distance=62,
                   to_face=dict(normal=Z, point=[320, 20, 80], body="tall")),
              dict(id="cr", type="rect", plane=dict(on=dict(body="tall", normal=[1, 0, 0], point=[330, 10, 60])), size=[20, 20]),
              dict(id="cc", type="push_pull", target=dict(rect="cr"), distance=-20, through=True)])
    s = Session(None)
    s.sync(ops)
    see("the tenon is gone", box(s, "tall")[5] == 60, (refused(s), box(s, "tall")))
    see("the pull is still 80 up", box(s, "a")[5] == 80, box(s, "a"))


@bug("H826, H843", "FreeCAD refused a curve now and then, and everything made from it")
def the_same_curve_every_time(folder):
    his = [[-8229.6, -7315.2, 0], [-7924.8, -7010.4, 0], [-7620, -7315.2, 0], [-7924.8, -7620, 0], [-8229.6, -7620, 0],
           [-8229.6, -7315.2, 0]]
    said = []
    for _ in range(10):                   # one curve in sixteen was refused, so a hundred miss it once in 600 runs
        s = Session(None)
        s.sync([dict(id=f"c{i}", type="curve", plane=dict(normal=Z, origin=his[0]), poles=his) for i in range(10)])
        said += refused(s)
        s.close()
    see("none is refused", not said, said[:2])


@bug("H834", "one hand-made Cut in the file stopped nearly every action")
def a_cut_made_in_freecad(folder):
    s = saved(folder, board("a"))
    s.close()

    def edit(doc):
        cut = doc.addObject("Part::Cut", "HandCut")
        cut.Base, cut.Tool = doc.addObject("Part::Box", "One"), doc.addObject("Part::Box", "Two")
        cut.Tool.Placement.Base = App.Vector(5, 5, 5)
    edit_in_freecad(s.path, edit)
    s = Session(s.path)
    s.sync([e["op"] for e in s.applied] + [move("m", "a", 30, 0, 0)])
    see("the board moves", not refused(s) and box(s, "a")[0] == 30, (refused(s), box(s, "a")))


@bug("H834", "a dashed empty slot showed where a copy of a row's board stood")
def no_empty_slot_under_a_copy(folder):
    s = Session(None)
    s.sync(board("a") + [row("a", ["b", "c"], 0, 150, 0), move("m", "b", 200, 0, 0, copy=True, detach=True, new_ids=["d"])])
    see("the copy is there and no slot is empty", boards(s) == ["a", "b", "c", "d"] and not any(s.model.empty_row_slots().values()),
        (refused(s), s.model.empty_row_slots()))


@bug("H834", "lines drawn on a mirrored board stayed after the pull from them")
def pulled_lines_go_on_a_mirrored_board(folder):
    pts = [[20, 160, 20], [40, 160, 20], [40, 180, 20], [20, 180, 20]]
    ops = board("a", 0, 50) + [dict(id="m", type="mirror", targets=["a"], new_ids=["b"], group="g", plane=dict(point=[0, 125, 0], normal=[0, 1, 0]))]
    ops += [dict(id=f"l{i}", type="line", plane=dict(on=dict(body="b", normal=Z, point=pts[i])), end=pts[(i + 1) % 4]) for i in range(4)]
    s = Session(None)
    s.sync(ops + [dict(id="p", type="push_pull", distance=-5, outside=True,
                       target=dict(face=dict(body="b", normal=Z, point=[30, 170, 20]),
                                   region=dict(normal=Z, outline=pts, lines=["l0", "l1", "l2", "l3"])))])
    see("the lines are gone", not refused(s) and drawn_lines(s) == [], (refused(s), drawn_lines(s)))


def piece_in_a_row():
    return board("a") + [row("a", ["b", "c"], 0, 150, 0), rect("tr", 10, 10, 20, 20, 20, on="a"),
                         dict(id="tn", type="new_board", target=dict(rect="tr"), distance=12, body="t", support="a",
                              copies=dict(b="tb", c="tc"))]


@bug("H834", "a copy inside a row with wrong group ids was made anyway, so its groups were wrong")
def move_checks_its_group_ids(folder):
    s = Session(None)
    s.sync(piece_in_a_row() + [move("m", "tb", 40, 0, 0, copy=True, count=2, detach=True, new_ids=["x", "y"], groups=dict(g=["g1", "g1"]))])
    see("it is refused and nothing is made", [i for i, _ in refused(s)] == ["m"] and "x" not in boards(s), (refused(s), boards(s)))


@bug("H842", "a turned copy inside a row with wrong group ids was made anyway")
def rotate_checks_its_group_ids(folder):
    s = Session(None)
    s.sync(piece_in_a_row() + [dict(id="t1", type="rotate", targets=["tb"], centre=[0, 0, 0], axis=Z, angle=90, copy=True,
                                    count=1, detach=True, new_ids=["x"], groups=dict(g=["g1", "g2"]))])
    see("it is refused and nothing is made", [i for i, _ in refused(s)] == ["t1"] and "x" not in boards(s), (refused(s), boards(s)))


@bug("H842", "a chamfer that fits was refused, and one that doesn't was let through")
def chamfer_tried_the_right_way_round(folder):
    said = {}
    for side, y, notch_y in (("front", 0, 6), ("back", 400, 374)):
        for flip in (False, True):
            s = Session(None)
            s.sync(board("a", 0, 0, 600, 400, 18) + [rect("nr", 280, notch_y, 40, 20, 18, on="a"),
                   dict(id="np", type="push_pull", target=dict(rect="nr"), distance=-6),
                   dict(id="c", type="chamfer", targets=[dict(body="a", a=[0, y, 18], b=[600, y, 18])], size=3, kind="distances",
                        size2=10, flip=flip)])
            said[side, flip] = [i for i, _ in refused(s)]
            s.close()
    see("3 on the top fits beside the notch, 10 runs into it", said == {("front", False): [], ("front", True): ["c"],
        ("back", False): [], ("back", True): ["c"]}, said)


@bug("H858", "an edge profile on one copy was lost when its row changed")
def one_copys_profile_stays_with_its_row(folder):
    s = Session(None)
    ops = board("a") + [row("a", ["b", "c"], 0, 150, 0), dict(id="p", type="profile_cut", outside=True, size=4, profile=dict(name="cove"),
        face=dict(body="b", normal=Z, point=[50, 175, 20]), targets=[dict(body="b", a=[0, 150, 20], b=[100, 150, 20])])]
    s.sync(ops)
    cut = volume(s, "b")
    s.sync(ops + [move("m", "c", 0, 0, 40, detach=True)])
    see("the profile is still on that copy", not refused(s) and cut < 99999 and volume(s, "b") == cut, (refused(s), cut, volume(s, "b")))


@bug("H858", "a board joined to another scaled to the wrong size without a word")
def joined_board_scales_whole(folder):
    s = Session(None)
    s.sync(board("a", 0, 0, 60, 40, 20) + board("b", 40, 10, 60, 20, 30, 10) + [
        dict(id="un", type="solid", kind="union", targets=["a", "b"]),
        dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[1, 1, 2])])
    see("40 tall is 80 at twice", box(s, "a") == [0, 0, 0, 100, 40, 80], (refused(s), box(s, "a")))


@bug("H858", "a board whose outline was edited couldn't be scaled: its free corners slipped")
def edited_outline_scales(folder):
    from edit_drawing import drawing_at
    s = Session(None)
    ops = board("a", 0, 0, 60, 40, 20)
    s.sync(ops)
    d = drawing_at(s.model, "a")["drawing"]
    out = lambda p: [p[0] + 12, p[1] + 5] if p[0] > 59 and p[1] > 39 else p
    lines = [dict(g, a=out(g["a"]), b=out(g["b"])) for g in d["geometry"]]
    first = lines[0]
    lines.append(dict(kind="line", a=[33, -4], b=first["b"], of=first["was"]))
    first["b"] = [33, -4]
    s.sync(ops + [dict(id="ed", type="edit_drawing", body="a", object=d["object"], plane=d["plane"], geometry=lines),
                  dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[1.5, 1.5, 1.5])])
    see("every corner is half as far again", box(s, "a") == [0, -6, 0, 108, 67.5, 30], (refused(s), box(s, "a")))


# ---------------- more bugs we've met (H859) ----------------
@bug("H094", "a FreeCAD save of an older version didn't keep its saved actions")
def older_freecad_rev_keeps_ops(folder):
    s = saved(folder, board("a"))
    old_path = os.path.join(folder, "old.FCStd")
    shutil.copyfile(s.path, old_path)
    old_rev = s.rev
    s.sync(board("a") + [move("m", "a", 20, 0, 0)])
    s.save()
    s.rev_ops.clear()
    kept = s._file_ops(old_path, old_rev)
    see("the older save's actions are read back from its file", [e["id"] for e in kept] == ["r_a", "n_a"], kept)


@bug("H093", "a FreeCAD save that can't be read damaged the open model")
def unreadable_freecad_save_leaves_model(folder):
    import zipfile
    s = saved(folder, board("a"))
    with zipfile.ZipFile(s.path, "w") as z:
        z.writestr("Document.xml", "<broken")
    try:
        s.reload_outside()
        raised = False
    except Exception:
        raised = True
    got_boards = boards(s)
    kept = got_boards == ["a"] and box(s, "a")[0] == 0
    see("reload refuses the unreadable file and keeps board a", raised and kept,
        (raised, got_boards, box(s, "a") if "a" in got_boards else None))


@bug("H776", "Napkin and FreeCAD both changed: one side was lost")
def both_changed_keeps_both_sides(folder):
    s = saved(folder, board("a") + board("b", 300))
    both_change(s, [move("mv" + LONG, "a", 50, 0, 0)], pad("b", 35))
    kept = s.record_freecad_save(None, analyze=True)
    see("both changes are in", kept.get("merge_kind") == "auto_merged" and box(s, "a")[0] == 50 and box(s, "b")[5] == 35,
        (kept.get("merge_kind"), box(s, "a"), box(s, "b")))


@bug("H776", "a merge took several Undos, and wrote the file again")
def merge_groups_into_one_undo(folder):
    s = saved(folder, board("a") + board("b", 300))
    both_change(s, [move("mv" + LONG, "a", 50, 0, 0)], pad("b", 35))
    kept = s.record_freecad_save(None, analyze=True)
    groups = serve.open_reply(s, 1)["tree"].get("groups", {})
    fc_groups = {v for v in groups.values() if str(v).startswith("fcmerge-")}
    see("the merge's actions share one undo group", kept.get("merge_kind") == "auto_merged" and len(fc_groups) == 1,
        (kept.get("merge_kind"), groups))


@bug("H815", "quitting didn't wait for the project's files; a failed write was tried for ever")
def quit_writes_projects_and_stops_failed_retry(folder):
    w, window = serve.Worker(), Heard()
    w.connect(window)
    path = os.path.join(folder, "Desk", ".napkin", "Desk.FCStd")
    os.makedirs(os.path.dirname(path))
    s = w.session_for(path, fresh=True)
    s.sync(board("a"))
    s.save()
    w.project_pending[path] = 0.0
    serve.on_quit(w, window, dict(cmd="quit", seq=1), 0)
    parts = os.path.join(folder, "Desk", "parts")
    wrote_on_quit = os.path.isdir(parts) and len(os.listdir(parts)) == 1
    w.project_pending[path] = 0.0
    orig_write = project_files.write_project
    project_files.write_project = lambda *_a, **_k: (_ for _ in ()).throw(OSError("disk full"))
    try:
        w.write_projects(force=True)
        stopped = path in w.project_failed
    finally:
        project_files.write_project = orig_write
    see("quit writes the project and a failed write is marked failed instead of spinning",
        wrote_on_quit and stopped, (wrote_on_quit, stopped))


@bug("H815", "moving a row or a mirror rewrote part files that hadn't changed")
def moving_row_skips_unchanged_parts(folder):
    path = os.path.join(folder, "Desk", ".napkin", "Desk.FCStd")
    os.makedirs(os.path.dirname(path))
    s = Session(path, fresh=True)
    ops = board("a") + [row("a", ["b", "c"], 0, 150, 0)]
    s.sync(ops)
    s.save()
    project_files.write_project(s)
    s.sync(ops + [move("m", "a", 50, 0, 0)])
    s.save()
    note = project_files.write_project(s)
    see("only the Assembly file is rewritten", note["written"] == ["Desk.FCStd"], note)


@bug("H689", "a Properties edit came back stale after rounding")
def property_edit_tolerates_rounding(folder):
    from object_properties import _same_shown
    shown = {"value": "127.0 mm", "expression": ""}
    see("same number within tolerance is accepted",
        _same_shown(shown, {"value": "127.000003540039 mm", "expression": ""})
        and not _same_shown(shown, {"value": "120.65 mm", "expression": ""}))


@bug("H817", "a tape that moved a board didn't move the fit that ends on it")
def tape_move_refits_following_fit(folder):
    from object_properties import inspect
    ops = (board("T", 300, 0, 40, 40, 60) + board("S", 500, 0, 200, 40, 18) + board("D", 0, 600, 80, 50, 18)
           + [dict(id="f1", type="fit", body="S", axis=0, target_body="T",
                   face=dict(normal=[1, 0, 0], point=[340, 20, 30]), fit_mode=0, reverse=True)])
    s = Session(None)
    s.sync(ops)
    obj = next(o for o in inspect(s.model, "T", applied=s.applied)["objects"]
               if any(f["path"] == "Constraints.Length" for f in o["fields"]))
    fld = next(f for f in obj["fields"] if f["path"] == "Constraints.Length")
    ops.append(dict(id="tt", type="property_edit", body="T", object=obj["name"], property="Constraints.Length",
                    value="", mode="value", expected=dict(value=fld["value"], expression=fld["expression"]),
                    tape=dict(a=dict(point=[0, 600, 18], body="D"), b=dict(point=[80, 600, 18], body="D"),
                              along=[1, 0, 0])))
    s.sync(ops)
    s.sync(ops + [dict(id="gD", type="resize_stock", distance=20,
                       target=dict(face=dict(body="D", normal=[1, 0, 0], point=[80, 625, 9])))])
    see("the fitted board followed the tape-moved target", not refused(s) and abs(box(s, "S")[0] - 400) < 0.1,
        (refused(s), box(s, "T"), box(s, "S")))


@bug("H798", "a face groove on a part sheet said how far it was from a face, not the bottom edge")
def part_sheet_face_groove_edge_offset(folder):
    from drawing_sheets import _format_joint_summary
    groove = dict(kind="groove", face="front face", x0=0, x1=600, y0=20, y1=28, z0=30, z1=40, width=8, depth=10)
    said = _format_joint_summary(groove, str, 600, 100, 40)
    see("it measures from the bottom edge", "20 from bottom edge" in said and "from back face" not in said, said)


@bug("H788", "pulling a tenoned shoulder took the tenons with it")
def shoulder_pull_keeps_tenons(folder):
    ops = (board("r", 0, 0, 400, 100, 20)
           + [dict(id="tr", type="rect", plane=dict(on=dict(body="r", normal=[1, 0, 0], point=[400, 50, 10])),
                   size=[60, 10]),
              dict(id="tp", type="push_pull", target=dict(rect="tr"), distance=40),
              dict(id="sp", type="resize_stock", target=dict(face=dict(body="r", normal=[1, 0, 0], point=[400, 10, 10])),
                   distance=-20)])
    s = Session(None)
    s.sync(ops)
    see("the tenon stays out at 440 while the shoulder moves back", not refused(s) and abs(box(s, "r")[3] - 440) < 0.1,
        (refused(s), box(s, "r")))


@bug("H785", "a size change was refused before everything had moved")
def length_change_goes_through_later_fillet(folder):
    ops = (board("a", 0, 0, 200, 50, 20)
           + [dict(id="f", type="fillet", radius=3, targets=[dict(body="a", a=[200, 0, 20], b=[200, 50, 20])]),
              dict(id="rs", type="resize_stock", distance=50,
                   target=dict(face=dict(body="a", normal=[1, 0, 0], point=[200, 25, 10])))])
    s = Session(None)
    s.sync(ops)
    want = 250 * 50 * 20 - 50 * (9 - 3.141592653589793 * 9 / 4)
    see("the length changed to 250 with its end fillet",
        not refused(s) and abs(box(s, "a")[3] - 250) < 0.1 and abs(volume(s, "a") - want) < 1.0,
        (refused(s), box(s, "a"), volume(s, "a"), round(want, 2)))


@bug("H784", "a cut made a loop when boards cut each other in a ring")
def ring_trim_doesnt_loop(folder):
    ops = (board("a", 0, 0, 100, 40, 20) + board("b", 80, 0, 40, 120, 20) + board("c", 0, 20, 120, 40, 20)
           + [dict(id="t1", type="solid", kind="trim", targets=["a", "b"], cutters=1, follow=True),
              dict(id="t2", type="solid", kind="trim", targets=["b", "c"], cutters=1, follow=True),
              dict(id="t3", type="solid", kind="trim", targets=["c", "a"], cutters=1, follow=True)])
    s = Session(None)
    s.sync(ops)
    before_b = volume(s, "b")
    s.sync(ops + [move("m", "a", 10, 0, 0)])
    see("moving a ring-trimmed board updates its neighbor without looping",
        not refused(s) and box(s, "a")[0] == 10 and volume(s, "b") != before_b,
        (refused(s), box(s, "a"), before_b, volume(s, "b")))


@bug("H784", "a trimmed board lost its sizes, ties and links")
def trimmed_board_keeps_ties_and_sizes(folder):
    ops = (board("s", 0, 0, 40, 200, 20) + board("r", 20, 80, 160, 40, 20)
           + [dict(id="t", type="solid", kind="trim", targets=["s", "r"], cutters=1, follow=True)])
    s = Session(None)
    s.sync(ops)
    body = s.model.body("r")
    in_body = any(o.TypeId == "PartDesign::Boolean" for o in body.Group)
    outside = [o.Name for o in s.doc.Objects if getattr(o, "SSRole", "") == "outside-feature"]
    see("the trimmed board stays a Body with the cut inside it",
        body.TypeId == "PartDesign::Body" and in_body and not outside and not refused(s),
        (refused(s), body.TypeId, in_body, outside))


def pad_of(s, bid):
    return next(o.Name for o in s.model.body(bid).Group if o.TypeId == "PartDesign::Pad")


@bug("H862", "a size typed on one board said it had changed every board")
def typed_size_names_only_what_changed(folder):
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    ops = board("a") + board("c", x=400) + [move("copy", "a", 0, 200, 0, copy=True, count=1, new_ids=["a2"])]
    s.sync(ops)
    s.sync(ops + [dict(id="e", type="property_edit", body="a", object=pad_of(s, "a"), property="Length", value="30", mode="value")])
    see("the board and its linked copy, not the other board", sorted(s.status()[-1].get("changed", [])) == ["a", "a2"], s.status()[-1])


@bug("H862", "a size typed on a side branch couldn't find its board made anew")
def typed_size_brought_back_finds_its_board(folder):
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    s.sync(board("a"))
    old = pad_of(s, "a")
    ops = board("c", x=400) + board("a2")          # made anew after another board: FreeCAD numbers its Pad afresh
    s.sync(ops)
    edit = dict(type="property_edit", body="a2", object=old, property="Length", value="30", mode="value")
    s.sync(ops + [dict(edit, id="e", history_apply={"from": "e0", "batch": "e"})])
    see("the new board has the size, the other keeps its own", box(s, "a2")[5] == 30 and box(s, "c")[5] == 20, refused(s))
    s.sync(ops + [dict(edit, id="e2")])
    see("an ordinary edit of a feature that isn't the board's is still refused", len(refused(s)) == 1, s.status()[-1])


# ---------------- more bugs we've met (H860) ----------------
@bug("H762", "a copy of a member inside a row was copied onto every copy instead of standing alone")
def copy_member_inside_row_is_independent(folder):
    s = Session(None)
    ops = board("a") + [row("a", ["b", "c"], 0, 100, 0),
                        move("cp", "b", 200, 0, 0, copy=True, detach=True, new_ids=["d"])]
    s.sync(ops)
    see("the detached copy stands as its own board with no extra copies",
        not refused(s) and boards(s) == ["a", "b", "c", "d"] and abs(box(s, "d")[0] - 200) < 0.1,
        (refused(s), boards(s), box(s, "d") if "d" in boards(s) else None))


@bug("H754", "a curve drawn on a face wasn't projected onto the face plane")
def curve_on_face_projects_to_plane(folder):
    s = Session(None)
    ops = board("a") + [dict(id="c1", type="curve",
                             plane=dict(on=dict(body="a", normal=Z, point=[50, 25, 20])),
                             poles=[[10, 10, 20.005], [35, 40, 20.005], [65, 40, 20.005], [90, 10, 20.005]])]
    s.sync(ops)
    see("the curve within PICK_TOL is projected and accepted", not refused(s), refused(s))


@bug("H751", "making a row of a fitted board lost the row's frame")
def row_on_fitted_board_keeps_frame(folder):
    s = Session(None)
    ops = (board("T", 250, 0, 40, 60, 20) + board("S", 0, 0, 100, 40, 20)
           + [dict(id="f1", type="fit", body="S", axis=0, target_body="T",
                   face=dict(normal=[-1, 0, 0], point=[250, 30, 10]), fit_mode=0, reverse=False),
              row("S", ["S2", "S3"], 0, 100, 0)])
    s.sync(ops)
    lp = next(o for o in s.doc.Objects if o.TypeId == "PartDesign::LinearPattern")
    pa = s.model.convert_linear_to_point(lp)
    base_type = getattr(getattr(pa, "Base", None), "TypeId", "") if pa is not None else ""
    see("converting the fitted row keeps its frame inside an App::Part",
        not refused(s) and base_type == "App::Part",
        (refused(s), getattr(pa, "Name", None), base_type))


@bug("H749", "a face link on a board growing toward negative measured from the wrong end")
def face_link_grows_from_fixed_end(folder):
    from object_properties import inspect
    ops = board("T", 0, 0, 100, 40, 20) + board("D", 300, 0, 200, 40, 20)
    s = Session(None)
    s.sync(ops)
    sk = next(o["name"] for o in inspect(s.model, "D", applied=s.applied)["objects"] if o["name"].startswith("Sketch"))
    root = s.model.bodies()["D"].Name
    ops.append(dict(id="b1", type="property_edit", body="D", object=root, property="Placement.Base.x",
                    value=f"500 mm - {sk}.Constraints.Length", mode="expression"))
    ops.append(dict(id="b2", type="property_edit", body="D", object=sk, property="Constraints.Length",
                    value="", mode="token", token="FaceBack",
                    face=dict(body="T", normal=[1, 0, 0], point=[100, 20, 10])))
    ops.append(dict(id="b3", type="property_edit", body="D", object=sk, property="Constraints.Length",
                    value="FaceBack.Distance / 2", mode="expression"))
    s.sync(ops)
    b = box(s, "D")
    see("the board keeps XMax at 500 and measures (500 - 100) / 2 = 200",
        not refused(s) and abs(b[3] - 500) < 0.1 and abs((b[3] - b[0]) - 200) < 0.1, (refused(s), b))


@bug("H731", "a pull inserted before a fillet didn't move the held fillet edge with the face")
def stepped_back_pull_moves_later_fillet(folder):
    import math
    ops = (board("a", 0, 0, 100, 60, 20)
           + [dict(id="fl", type="fillet", radius=2, targets=[
                  dict(body="a", a=[0, 0, 20], b=[100, 0, 20]),
                  dict(body="a", a=[0, 60, 0], b=[100, 60, 0])]),
              dict(id="bk", type="set_board_tip", body="a", step=1),
              dict(id="pp", type="push_pull", target=dict(face=dict(body="a", normal=Z, point=[50, 30, 20])), distance=10),
              dict(id="fw", type="set_board_tip", body="a", step=3)])
    s = Session(None)
    s.sync(ops)
    want = 100 * 60 * 30 - 200 * (4 - math.pi)
    see("the fillet stays on the moved top face with exact rounded volume",
        not refused(s) and abs(volume(s, "a") - want) < 0.5, (refused(s), volume(s, "a"), round(want, 2)))


@bug("H725", "stopped chamfers meeting at a corner failed to find the clipped edge")
def stopped_chamfers_meet_at_corner(folder):
    ops = (board("top", 0, 0, 200, 100, 20)
           + [dict(id="c1", type="chamfer", size=10,
                   targets=[dict(body="top", a=[0, 0, 20], b=[200, 0, 20])],
                   stop_start=[50, 0, 20], stop_end=[200, 0, 20]),
              dict(id="c2", type="chamfer", size=10,
                   targets=[dict(body="top", a=[200, 0, 20], b=[200, 100, 20])],
                   stop_start=[200, 0, 20], stop_end=[200, 50, 20])])
    s = Session(None)
    s.sync(ops)
    see("both stopped chamfers cut cleanly without refusal",
        not refused(s) and volume(s, "top") < 200 * 100 * 20 - 5000, (refused(s), volume(s, "top")))


@bug("H715", "a mixed fraction typed with a space (56 5/16) was read wrong")
def mixed_fraction_with_space_reads_right(folder):
    from length_input import evaluate
    try:
        got = evaluate("56 5/16", "in")
    except Exception as e:
        got = str(e)
    see("56 5/16 in evaluates to 56.3125 inches", isinstance(got, (int, float)) and abs(got - 56.3125 * 25.4) < 0.01, got)


@bug("H714", "a tie that couldn't hold refused the action instead of letting go")
def broken_tie_lets_go_instead_of_refusing(folder):
    ops = (board("T", 200, 0, 40, 100, 20) + board("S", 0, 0, 100, 40, 20)
           + [dict(id="f1", type="fit", body="S", axis=0, target_body="T",
                   face=dict(normal=[-1, 0, 0], point=[200, 50, 10]), fit_mode=0, reverse=False)])
    s = Session(None)
    s.sync(ops)
    s.sync(ops + [move("m", "T", -400, 0, 0)])
    see("moving the target past the board lets the fit go instead of refusing",
        not refused(s) and box(s, "T")[0] == -200, (refused(s), box(s, "T")))


@bug("H701", "Trim couldn't cut a board that a mirror copies")
def trim_a_mirrors_source(folder):
    ops = (board("a", 0, 0, 40, 200, 20) + board("cut", 20, 80, 100, 40, 20)
           + [dict(id="mir", type="mirror", targets=["a"], plane=dict(normal=[1, 0, 0], point=[200, 0, 0]),
                   new_ids=["a_m"]),
              dict(id="t", type="solid", kind="trim", targets=["cut", "a"], cutters=1, follow=True)])
    s = Session(None)
    s.sync(ops)
    see("the source is trimmed and its mirror stays whole",
        not refused(s) and volume(s, "a") < 160000 and volume(s, "a_m") == 160000,
        (refused(s), volume(s, "a"), volume(s, "a_m") if "a_m" in boards(s) else None))


@bug("H676", "an arc on a tilted face wasn't projected onto the face plane")
def arc_on_tilted_face_projects_to_plane(folder):
    s = Session(None)
    ops = board("a") + [dict(id="arc1", type="arc",
                             plane=dict(on=dict(body="a", normal=Z, point=[50, 25, 20])),
                             mid=[50, 40, 20.005], end=[90, 10, 20.005])]
    s.sync(ops)
    see("the arc within PICK_TOL is projected and accepted", not refused(s), refused(s))


@bug("H675", "a separate piece pulled inside a row didn't land on every copy")
def piece_in_row_copy_lands_on_every_copy(folder):
    s = Session(None)
    ops = (board("a", 0, 0, 100, 50, 20) + [row("a", ["b", "c"], 0, 150, 0)]
           + [dict(id="r1", type="rect", plane=dict(on=dict(body="b", normal=Z, point=[50, 175, 20])), size=[20, 20]),
              dict(id="p1", type="new_board", target=dict(rect="r1"), distance=15, body="pa", support="b",
                   copies=dict(a="pa_a", b="pa", c="pa_c"))])
    s.sync(ops)
    see("every copy of the row gets its separate piece",
        not refused(s) and all(k in boards(s) for k in ("pa_a", "pa", "pa_c")), (refused(s), boards(s)))


@bug("H665", "a divided point row changed its span when its count changed")
def divided_point_row_keeps_span(folder):
    s = Session(None)
    ops = board("a", 0, 0, 20, 20, 20) + [move("row", "a", 300, 0, 0, copy=True, count=3, divide=True,
                                               new_ids=["b", "c", "d"])]
    s.sync(ops)
    s.sync(ops + [dict(id="r1", type="rect", plane=dict(on=dict(body="b", normal=Z, point=[110, 10, 20])), size=[10, 10]),
                  dict(id="p1", type="new_board", target=dict(rect="r1"), distance=10, body="pa", support="b",
                       copies=dict(a="pa_a", b="pa", c="pa_c", d="pa_d")),
                  dict(id="cnt", type="array_number", body="a", row="row", number=5, new_ids=["e"])])
    see("the divided point row keeps its 300 mm span at count 5",
        not refused(s) and abs(box(s, "e")[0] - 300) < 0.1,
        (refused(s), box(s, "e") if "e" in boards(s) else None))


@bug("H868", "a ball drawn centred on its click, or before balls had ties, wasn't tied where Move left it")
def any_ball_ties_where_move_leaves_it(folder):
    ties = dict(move_snap_ties=True, move_unties=True)
    ops = [dict(id="s_" + b, type="revolve", kind="sphere", center=[x, 0, 30], diameter=60, body=b) for b, x in (("low", 0), ("top", 200))]
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    s.sync(ops)
    s.model.body("top").removeProperty("SSSits")
    s.model.body("top").removeProperty("Sunk")
    ops = ops + [move("m", "top", -200, 0, 60, ties=ties)]
    s.sync(ops)
    see("Move leaves it where it was put", not refused(s) and abs(box(s, "top")[2] - 60) < 0.01, (refused(s), box(s, "top")))
    s.sync(ops + [move("m2", "low", 0, 0, 7, ties=ties)])
    see("it follows the one under it", abs(box(s, "top")[2] - 67) < 0.01, box(s, "top"))


@bug("H868", "a loft between rectangles, stretched, lost its sizes to a Scale step")
def stretched_loft_keeps_its_sizes(folder):
    s = Session(None)
    s.sync([rect("r1", 0, 0, 40, 40), rect("r2", 10, 10, 20, 20, 60),
            dict(id="n", type="loft", sections=[dict(rect="r1"), dict(rect="r2")], body="a"),
            dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[2, 1, 1])])
    loft = next(o for o in s.doc.Objects if o.TypeId == "PartDesign::AdditiveLoft")
    long = loft.Profile[0].getDatum("Length").Value
    see("the stretch is in its drawing, with no Scale step", not refused(s) and abs(long - 80) < 1e-6
        and not any(o.TypeId == "Part::Scale" for o in s.doc.Objects), (refused(s), long))


@bug("H871", "Subtract said a big ball doesn't overlap the board under it")
def a_big_ball_cuts_the_board_under_it(folder):
    size = lambda s: s.model.world_shape(s.model.body("b")).Volume
    # his ball, its bottom pole beside a curved face; then a small one whose Trim follows it there
    for pole, r, by in (((374.7, -161.52, -231.15), 6391.4, None), ((754.97, -289.64, -45.23), 100, [7, 5, 30])):
        s = Session(None)
        ops = half_turned_board()
        s.sync(ops)
        whole, want = size(s), bitten(s, pole, r)
        if by is None:
            ops += [ball_on(pole, r), dict(id="cut", type="solid", kind="subtract", targets=["ball", "b"])]
        else:
            ops += [ball_on([a + b for a, b in zip(pole, by)], r), dict(id="cut", type="solid", kind="trim", targets=["ball", "b"], cutters=1),
                    move("mv", "ball", *(-b for b in by))]
        s.sync(ops)
        see(f"a ball of {r} cuts", not refused(s), refused(s))
        see(f"a ball of {r} takes off what it covers", abs(whole - size(s) - want) < 0.01 * want, (whole - size(s), want))
        s.close()


@bug("H871", "a boolean that FreeCAD got wrong was shown as done, or called no overlap")
def a_wrong_boolean_is_refused(folder):
    import boolean_check
    tilts, boolean_check.TILTS = boolean_check.TILTS, ()          # nothing that would mend it
    try:
        for kind in ("subtract", "intersect"):
            s = Session(None)
            s.sync(half_turned_board() + [ball_on((754.97, -289.64, -45.23), 100)])
            before = {bid: s.model.world_shape(b).Volume for bid, b in s.model.bodies().items()}
            s.sync(half_turned_board() + [ball_on((754.97, -289.64, -45.23), 100), dict(id="cut", type="solid", kind=kind, targets=["ball", "b"])])
            see(f"{kind} says FreeCAD got it wrong", "wrong shape" in str(refused(s)), refused(s))
            see(f"a refused {kind} leaves both", before == {bid: s.model.world_shape(b).Volume for bid, b in s.model.bodies().items()})
            s.close()
    finally:
        boolean_check.TILTS = tilts


@bug("H850", "a typed size could make a cove disappear")
def a_size_keeps_the_cove(folder):
    axis = dict(point=[0, 0, 0], direction=[1, 0, 0])
    leg = [rect("rim", 0, 0, 140, 30), dict(id="turn", type="revolve", kind="profile", axis=axis, body="leg",
           profile=dict(drawing=["rim"], normal=Z, areas=[[60, 15, 0]]))]
    group = board("rail", y=-100) + [
        dict(id="g", type="make_assembly", targets=["leg", "rail"], new_id="gl"),
        dict(id="cp", type="move", targets=["leg", "rail"], vector=[0, 300, 0], copy=True, count=2,
             new_ids=["leg2", "rail2", "leg3", "rail3"], groups={"gl": ["gl2", "gl3"]})]
    for one in (False, True):
        s = Session(None)
        ops = leg + (group if one else []) + [
            dict(id="cc", type="circle", plane=dict(origin=[70, 32, 0], normal=Z), radius=5),
            dict(id="cv", type="revolve", kind="profile", axis=axis, into="leg", cut=True, outside=one,
                 profile=dict(drawing=["cc"], normal=Z, areas=[[70, 32, 0]]))]
        s.sync(ops)
        see("the cove was made", not refused(s), refused(s))
        kind = "PartDesign::Revolution" if one else "PartDesign::Groove"
        sketch = next(f.Profile[0] for f in s.doc.Objects if f.TypeId == kind)
        before = s.model.world_shape(s.model.body("leg")).Volume
        ops.append(dict(id="shrink", type="property_edit", body="leg", object=sketch.Name, mode="value",
                        property="Constraints.Width" if one else "Constraints.Radius", value="25" if one else "1"))
        s.sync(ops)
        see("the size is refused and the cove stays", s.applied[-1]["status"] != "ok" and
            abs(s.model.world_shape(s.model.body("leg")).Volume - before) < .01, (one, s.applied[-1]))


@bug("H874", "Revolve refused a filled outline whose lines and arcs meet a hair apart: a leg, or an arc beside a tangent arc or a curve")
def a_filled_outline_spins(folder):
    def drawn(kind, oid, *points):
        points = [list(p) for p in points]
        end = dict(poles=points) if kind == "curve" else dict(end=points[-1], **(dict(mid=points[1]) if kind == "arc" else {}))
        return dict(id=oid, type=kind, plane=dict(origin=points[0], normal=Z), snap_start=True, snap_end=True, **end)

    def spun(what, ops, at, inside, size):
        s = Session(None)
        s.sync(ops + [dict(id="spin", type="revolve", kind="profile", body="leg", axis=dict(point=at, direction=[1, 0, 0]),
                           profile=dict(drawing=[o["id"] for o in ops], normal=Z, areas=[inside]))])
        see(f"{what} spins", not refused(s), refused(s))
        see(f"{what} is one solid of its size", "leg" in s.model.bodies() and abs(volume(s, "leg") - size) < size * 1e-4,
            (size, [volume(s, b) for b in s.model.bodies()]))
        s.close()

    # The stool's leg as the window recorded it: lines in single precision, arcs rounded, the first line drawn the
    # other way round from the rest (probes/builds/three-legged-stool/leg-refused-2.FCStd).
    foot, top = (457.20001220703125, -25.399999618530273, 0), (457.20001220703125, -12.699999809265137, 0)
    line = [foot, (863.5999755859375, -25.399999618530273, 0), (863.5999755859375, -15.875, 0), (844.5499877929688, -15.875, 0),
            (844.5499877929688, -3.1750001907348633, 0), (749.2999877929688, -3.1750001907348633, 0)]
    leg = [drawn("line", "end", foot, top)] + [drawn("line", f"l{i}", a, b) for i, (a, b) in enumerate(zip(line, line[1:]))] + [
        drawn("arc", "cove", (749.3, -3.175, 0), (730.25, -12.7, 0), (711.2, -3.175, 0)),
        drawn("line", "fillet", (711.2000122070312, -3.174999952316284, 0), (704.8500366210938, -3.174999952316284, 0)),
        drawn("arc", "bead", (704.85, -3.175, 0), (695.325, 6.35, 0), (685.8, -3.175, 0)),
        drawn("line", "taper", (685.7999877929688, -3.174999952316284, 0), top)]
    spun("the leg", leg, foot, (600, -20, 0), 470495.6)

    # A plain arc is rounded to 0.001 mm; a tangent arc or a curve starting from its end isn't.
    sides = [drawn("line", "l1", (0, 0, 0), (0, 20, 0)), drawn("line", "l2", (0, 0, 0), (40, 0, 0)),
             drawn("line", "l3", (40, 0, 0), (40, 20, 0)), drawn("arc", "a1", (0, 20, 0), (10, 30, 0), (20, 20, 0))]
    half = math.pi * 50
    size = 2 * math.pi * (800 * 10 + half * (20 + 40 / (3 * math.pi)) - half * (20 - 40 / (3 * math.pi)))
    spun("an arc into a tangent arc", sides + [drawn("arc", "a2", (20.0003, 20, 0), (30, 10, 0), (40, 20, 0))], (0, 0, 0), (20, 5, 0), size)
    # The curve's hump, y = 20 + 60 t(1-t)(1-2t) over x = 20 to 40, evenly: as much above 20 as below.
    third = 20 / 3
    hump = 2 * math.pi * 0.5 * 20 * sum((20 + 60 * t * (1 - t) * (1 - 2 * t)) ** 2 for t in ((i + .5) / 2000 for i in range(2000))) / 2000
    size = 2 * math.pi * (400 * 10 + half * (20 + 40 / (3 * math.pi))) + hump
    spun("an arc into a curve", sides + [drawn("curve", "c", (20.0003, 20, 0), (20 + third, 40, 0), (20 + 2 * third, 0, 0), (40, 20, 0))],
         (0, 0, 0), (20, 5, 0), size)


@bug("H852", "an edge stretch of a group refused a turned board even though the stretch kept it square")
def turned_board_in_scaled_group(folder):
    s = Session(None)
    s.sync(board("a") + board("b", x=150) + [
        dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=30),
        dict(id="g", type="make_assembly", targets=["a", "b"], new_id="A1"),
        dict(id="sc", type="scale", targets=["A1"], anchor=[0, 0, 0], factors=[2, 2, 1])])
    a, b = [s.model.world_shape(s.model.body(bid)) for bid in ("a", "b")]
    see("both footprints and the gap grew, both thicknesses stayed", not refused(s) and abs(a.Volume - 400000) < 0.01
        and abs(a.BoundBox.XMin + 50) < 1e-6 and abs(b.BoundBox.XMin - 300) < 1e-6
        and abs(b.BoundBox.ZLength - 20) < 1e-6, (refused(s), a.BoundBox, b.BoundBox))


@bug("H852", "shrinking a board let a hole miss it entirely and still reported success")
def scale_keeps_hole(folder):
    from scenario.later_steps import hole
    s = Session(None)
    ops = board("a", w=200, d=60, h=18) + [hole("h", "a", Z, (70, 30, 18))]
    s.sync(ops)
    before = volume(s, "a")
    s.sync(ops + [dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[0.25, 1, 1])])
    see("Scale names the lost step and restores the drilled board", len(refused(s)) == 1 and refused(s)[0][0] == "sc"
        and "step" in refused(s)[0][1].lower() and volume(s, "a") == before < 216000, (refused(s), volume(s, "a")))


@bug("H852", "turning a sweep left its path behind and Scale enlarged the bent result")
def turn_sweep_path(folder):
    from importlib import import_module
    s = Session(None)
    ops = import_module("scenario.99_scale_anything").shapes()["a sweep"][0]
    s.sync(ops + [dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=90),
                  dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[2, 2, 2])])
    b = box(s, "a")
    see("the bend turns from red to green", not refused(s) and b[0] == -10 and b[3] == 10 and b[4] == 120, (refused(s), b))


@bug("H852", "a sweep along a single line or curve lost the path's position and made an empty solid")
def sweep_along_one_piece(folder):
    s = Session(None)
    s.sync([dict(id="r", type="rect", plane=dict(origin=[0, 0, 0], normal=Z), size=[20, 20]),
            dict(id="l", type="line", plane=dict(origin=[10, 10, 0], normal=[0, 1, 0]), end=[10, 10, 50]),
            dict(id="n", type="sweep", profile=dict(rect="r"), path=["l"], body="a"),
            dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=90)])
    see("a 20 x 20 x 50 bar, turned with its board", not refused(s) and abs(volume(s, "a") - 20000) < .01
        and all(abs(p - q) < 1e-6 for p, q in zip(box(s, "a"), [-20, 0, 0, 0, 20, 50])), (refused(s), box(s, "a")))


@bug("H852", "saving a board crashed once a hole of a run had been copied into a row")
def copied_hole_in_a_run_exports(folder):
    from scenario.later_steps import hole
    s = Session(None)
    top = lambda x, y: dict(on=dict(body="a", normal=Z, point=[x, y, 20]))
    s.sync(board("a", w=300, d=100) + [op for i, x in enumerate((40, 120)) for op in (
        dict(id=f"q{i}", type="rect", plane=top(x, 20), size=[10, 10]),
        dict(id=f"c{i}", type="push_pull", target=dict(rect=f"q{i}"), distance=-20))]
        + [dict(id="m", type="move", targets=[], cut=dict(body="a", op="c1"), vector=[0, 25, 0], copy=True, count=2)])
    listed = [c["op"] for c in s.export(folder)[0][0]["cuts"]]
    see("four holes, three of them the second one's", not refused(s) and sorted(listed) == ["c0", "c1", "c1", "c1"],
        (refused(s), listed))


def rounded(oid, bid, x, w, h, radius=6.35):
    """A board's top front edge, from (x, 0), rounded."""
    return dict(id=oid, type="fillet", radius=radius, targets=[dict(body=bid, a=[x, 0, h], b=[x + w, 0, h])])


@bug("H880", "refusals named a step by FreeCAD's label: Fillet 6.35 mm005")
def a_refusal_names_a_step_in_napkins_words(folder):
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    s.units = "in-frac:1/16"
    ops = board("a") + board("b", x=200) + [rounded("f1", "a", 0, 100, 20), rounded("f2", "b", 200, 100, 20)]
    s.sync(ops)
    second = [o for o in s.doc.Objects if o.TypeId == "PartDesign::Fillet"][-1]
    second.Label = "Fillet 6.35 mm005"        # as FreeCAD numbers it in a file from before
    s.sync(ops + [dict(id="thin", type="property_edit", body="b", object=pad_of(s, "b"), property="Length", value="4", mode="value")])
    said = str(dict(refused(s)).get("thin", ""))
    see("the refusal names it, its size in inches", 'Round edges (radius 1/4")' in said and "005" not in said and " mm" not in said, refused(s))


@bug("H880", "after U on one side of a mirrored pair, the group was named by its board's id")
def an_unlinked_pair_is_a_group(folder):
    from naming import ModelNames
    s = Session(os.path.join(folder, "Model.FCStd"), fresh=True)
    pair = board("b1" + LONG) + [dict(id="m", type="mirror", targets=["b1" + LONG], new_ids=["b2" + LONG], group="g1" + LONG,
                                      plane=dict(point=[300, 0, 0], normal=[1, 0, 0]))]

    def name():
        return ModelNames(s.model, s.applied).assembly_name(s.model.assemblies()["g1" + LONG])

    s.sync(pair)
    before = name()
    s.sync(pair + [dict(id="u", type="make_unique", targets=["b2" + LONG])])
    after = name()
    s.sync(pair + [dict(id="d", type="delete", targets=["b2" + LONG])])
    see("the pair's name while mirrored, after Make unique, after Delete", (before, after) == ("Mirrored Board 1", "Assembly")
        and "_0" not in str(name()), (before, after, name()))


@bug("H880", "a small hole's edge was drawn as a triangle or a diamond")
def a_small_hole_is_drawn_round(folder):
    import Part
    import export
    from common import EDGE_SIDES
    for r in (0.2, 0.5, 1.5, 3, 10):
        shape = Part.makeBox(60, 60, 3).cut(Part.makeCylinder(r, 3, App.Vector(30, 30, 0)))
        counts = export._mesh_bytes(shape)
        runs = array_at_end(counts, len(shape.Edges))
        rims = [n for n, e in zip(runs, shape.Edges) if isinstance(e.Curve, Part.Circle)]
        see(f"the sides of a hole of radius {r}", len(rims) == 2 and min(rims) >= EDGE_SIDES, rims)


def array_at_end(data, count):
    import struct
    return struct.unpack(f"<{count}i", data[-4 * count:])


# ---------------- running them ----------------
@bug("H856", "a bookcase wouldn't stretch: its sides are a mirrored pair, and its shelves a row let into them")
def bookcase_stretches(folder):
    s = Session(None)
    s.sync(board("side", w=20, d=100, h=300) + [
        dict(id="m", type="mirror", targets=["side"], new_ids=["other"], plane=dict(point=[150, 0, 0], normal=[1, 0, 0]))]
        + board("shelf", x=10, w=280, d=100, h=20, z=50) + [
        row("shelf", ["shelf2"], 0, 0, 150),
        dict(id="tr", type="solid", kind="trim", targets=["shelf", "shelf2", "side", "other"], cutters=2, follow=True),
        dict(id="sc", type="scale", targets=["side", "other", "shelf", "shelf2"], anchor=[0, 0, 0], factors=[1.5, 1, 1])])
    solid = {b: s.model.world_shape(s.model.body(b)) for b in ("side", "other", "shelf", "shelf2")}
    lost = max(solid[a].common(solid[b]).Volume for a in ("side", "other") for b in ("shelf", "shelf2"))
    see("both sides and both shelves are half as wide again, the shelves still in their dados", not refused(s)
        and box(s, "other")[0::3] == [420, 450] and box(s, "shelf2") == [15, 0, 200, 435, 100, 220] and lost < 0.01
        and volume(s, "side") == volume(s, "other") == 30 * 100 * 300 - 2 * 15 * 100 * 20, (refused(s), box(s, "other"), box(s, "shelf2"), lost))


@bug("H856", "a copy of a piece drawn on a face stopped the action once that face had gone: a link has no place of its own to put back")
def copy_of_a_piece_on_a_lost_face(folder):
    s = Session(None)
    s.sync(board("a") + [rect("r", 10, 10, 30, 20, z=20, on="a"),
                         dict(id="p", type="new_board", target=dict(rect="r"), distance=15, body="b", support="a"),
                         move("cp", "b", 200, 0, 0, copy=True, count=1, new_ids=["c"])])
    link = next((o for o in s.model.bodies().values() if o.TypeId == "App::Link"), None)
    piece = link.LinkedObject if link is not None else None
    if piece is not None:
        piece.AttachmentSupport = [(s.model.body("a"), "?Face99")]
    try:
        said = s.model.reseat_riders() is not None
    except AttributeError as e:
        said = str(e)
    see("the copy is left alone", link is not None and said is True, (link, said))


def copied_row():
    return board("a") + [row("a", ["b", "c"], 0, 0, 60), dict(id="cp", type="move", targets=["a", "b", "c"], vector=[300, 0, 0], copy=True,
                                                              count=1, new_ids=["d", "e", "f"])]


@bug("H872", "copying a row of 3 shelves left 9 in the FreeCAD file, where the window showed 3")
def copied_row_is_the_same_in_freecad(folder):
    s = saved(folder, copied_row())
    see("6 boards in the window and 6 solids in the file", len(boards(s)) == solids_freecad_shows(s) == 6, (refused(s), boards(s), solids_freecad_shows(s)))
    s.sync(copied_row() + [dict(id="u", type="make_unique", targets=["e"])])
    see("make unique on one copied shelf gives that one shelf", volume(s, "e") == 100 * 50 * 20 and box(s, "e") == [300, 0, 60, 400, 50, 80]
        and solids_freecad_shows(s) == 6, (refused(s), volume(s, "e"), box(s, "e"), solids_freecad_shows(s)))
    s.sync(copied_row() + [dict(id="x", type="delete", targets=["a", "b", "c"])])
    see("with the first row deleted its copies are still 3", boards(s) == ["d", "e", "f"] and solids_freecad_shows(s) == 3
        and volume(s, "d") == 100 * 50 * 20, (refused(s), boards(s), solids_freecad_shows(s)))


@bug("H872", "a file saved with those extra shelves kept them")
def extra_shelves_go_when_the_file_opens(folder):
    s = saved(folder, copied_row())
    for link in s.doc.findObjects(Type="App::Link"):            # as it was saved before
        if (whole := getattr(link, "SSCopyOf", None)) is not None:
            link.SSCopyOf = None
            link.LinkTransform, link.LinkedObject = False, whole
    s.doc.recompute()
    before = solids_freecad_shows(s)
    s.close()
    s = Session(s.path)
    see("12 solids in the old file, 6 once it is opened", (before, solids_freecad_shows(s), len(boards(s))) == (12, 6, 6), (before, solids_freecad_shows(s), boards(s)))


@bug("H872", "copying a bookshelf stopped the joints of both: a moved shelf left its dado behind")
def copied_joints_follow_their_own_shelf(folder):
    ops = board("side", w=20, d=100, h=300) + board("shelf", x=10, w=190, d=100, h=20, z=50) + [
        dict(id="tr", type="solid", kind="trim", targets=["shelf", "side"], cutters=1, follow=True),
        dict(id="cp", type="move", targets=["side", "shelf"], vector=[500, 0, 0], copy=True, count=1, new_ids=["side2", "shelf2"])]
    s = Session(None)
    s.sync(ops)
    s.sync(ops + [move("m1", "shelf", 0, 0, 60), move("m2", "shelf2", 0, 0, 130)])
    solid = {b: s.model.world_shape(s.model.body(b)) for b in ("side", "side2", "shelf", "shelf2")}
    lost = [solid["side" + n].common(solid["shelf" + n]).Volume for n in ("", "2")]
    left = [solid[b].isInside(App.Vector(x, 50, z), 0.01, False) for b, x, z in (("side", 15, 60), ("side2", 515, 60), ("side2", 515, 120))]
    see("each side has one dado, where its own shelf is now", not refused(s) and max(lost) < 0.01 and all(left)
        and volume(s, "side") == volume(s, "side2") == 20 * 100 * 300 - 10 * 100 * 20, (refused(s), lost, left, volume(s, "side"), volume(s, "side2")))
    s.sync(ops[:-1])
    see("the copy undoes in one step", boards(s) == ["shelf", "side"] and volume(s, "side") == 20 * 100 * 300 - 10 * 100 * 20, boards(s))


@bug("H875", "double-clicking the leg's taper or ring said it was made on that copy alone, or opened another step's outline")
def a_picked_curved_face_opens_its_own_outline(folder):
    from common import mesh_sag
    from edit_drawing import drawing_at
    front = [0, -1, 0]
    side = [[0, 0], [12, 0], [20, 90], [20, 120], [0, 120]]
    lines = [dict(id=f"l{i}", type="line", plane=dict(origin=[a[0], 0, a[1]], normal=front), end=[b[0], 0, b[1]])
             for i, (a, b) in enumerate(zip(side, side[1:]))]
    spin = dict(type="revolve", kind="profile", axis=dict(point=[0, 0, 0], direction=Z))
    s = Session(None)
    s.sync(lines + [dict(spin, id="rv", body="a", profile=dict(drawing=["l0", "l1", "l2", "l3"], normal=front, areas=[[5, 0, 30]])),
                    dict(id="c", type="circle", plane=dict(normal=front, origin=[20, 0, 105]), radius=6),
                    dict(spin, id="cv", cut=True, into="a", profile=dict(drawing=["c"], normal=front, areas=[[20, 0, 105]])),
                    dict(id="row", type="rotate", targets=["a"], centre=[-80, 0, 0], axis=Z, angle=120, copy=True, count=2, new_ids=["b", "c3"])])
    wrong = []
    for bid in ("a", "b", "c3"):
        for f in s.model.board(bid).world_shape().Faces:
            kind = "circle" if type(f.Surface).__name__ == "Toroid" else "line"
            points, triangles = f.tessellate(mesh_sag(f))
            for a, b, c in triangles[::max(1, len(triangles) // 4)]:            # as the window picks: on the mesh, not the true face
                p = (points[a] + points[b] + points[c]) / 3
                found = drawing_at(s.model, bid, dict(point=list(p), normal=list(f.normalAt(*f.Surface.parameter(p)))))
                kinds = {g["kind"] for g in (found["drawing"] or {}).get("geometry", [])}
                if kind not in kinds:
                    wrong.append((bid, type(f.Surface).__name__, [round(v, 1) for v in p], sorted(kinds), found["reason"]))
    see("every face of the three legs opens the outline that made it", not refused(s) and not wrong, (refused(s), len(wrong), wrong[:3]))


@bug("H900", "a dish whose arc sat within tolerance across the revolve axis was refused by FreeCAD")
def a_dish_with_a_rounded_arc_spins(folder):
    # Exact coordinates from the stool's dish (05_Jobs/Napkin/feedback/2026-12-27-dish): Line stored float32
    # 357.3840026855469 while Arc rounded to 357.384, leaving the arc's end a hair across the upright spin axis.
    x, y = 357.3840026855469, 287.44500732421875
    front = [0.0, -1.0, 0.0]
    seat = [
        dict(id="r1", type="circle", plane=dict(origin=[357.384, 287.445, 0.0], normal=Z), radius=127.0),
        dict(id="nb1", type="new_board", target=dict(rect="r1"), distance=38.0, body="b1"),
        dict(id="r2", type="line", plane=dict(origin=[x, y, 38.0], normal=front), end=[x, y, 28.0]),
        dict(id="r3", type="line", plane=dict(on=dict(body="b1", normal=Z, point=[x, y, 38.0])), end=[x + 80.0, y, 38.0]),
        dict(id="r4", type="arc", plane=dict(origin=[357.384, 287.445, 28.0], normal=front),
             mid=[397.756, 287.445, 30.023], end=[437.384, 287.445, 38.0]),
    ]
    cyl_vol = math.pi * 127.0 ** 2 * 38.0
    for label, profile in (
        ("saved model closed with dashes", dict(drawing=["r2", "r4"], normal=front, areas=[[x + 30.0, y, 33.0]],
                                                close=[[[437.3840026855469, y, 38.0], [x, y, 38.0]]])),
        ("all three strokes including top line on seat", dict(drawing=["r2", "r3", "r4"], normal=front, areas=[[x + 30.0, y, 33.0]])),
    ):
        rev = dict(id="rv1", type="revolve", kind="profile", profile=profile,
                   axis=dict(point=[x, y, 38.0], direction=Z), angle=360.0, into="b1", cut=True)
        s = Session(None)
        s.sync(seat + [rev])
        cut_vol = cyl_vol - volume(s, "b1")
        see(f"{label} cuts the dish", not refused(s) and 107000.0 < cut_vol < 108500.0, (refused(s), cut_vol))
        s.sync(seat)
        see(f"{label} undoes cleanly", not refused(s) and abs(volume(s, "b1") - cyl_vol) < 1.0, (refused(s), volume(s, "b1")))
    # Worst-case 0.001 mm rounding (0.0005 mm across the axis) also spins; a genuine crossing (0.5 mm) is still refused.
    shifted = list(seat[:-1]) + [
        dict(id="r4", type="arc", plane=dict(origin=[x - 0.0005, y, 28.0], normal=front),
             mid=[x + 40.3715, y, 30.023], end=[x + 79.9995, y, 38.0])]
    s = Session(None)
    s.sync(shifted + [dict(id="rv1", type="revolve", kind="profile",
                           profile=dict(drawing=["r2", "r3", "r4"], normal=front, areas=[[x + 30.0, y, 33.0]]),
                           axis=dict(point=[x, y, 38.0], direction=Z), angle=360.0, into="b1", cut=True)])
    see("arc 0.0005 mm across axis spins", not refused(s) and cyl_vol - volume(s, "b1") > 107000.0, (refused(s), volume(s, "b1")))
    s2 = Session(None)
    s2.sync([dict(id="r1", type="rect", plane=dict(origin=[-0.5, 0.0, 0.0], normal=front), size=[20.0, 10.0]),
             dict(id="rv1", type="revolve", kind="profile", profile=dict(rect="r1"),
                  axis=dict(point=[0.0, 0.0, 0.0], direction=Z), angle=360.0, body="b1")])
    see("genuine 0.5 mm axis crossing is still refused", bool(refused(s2)) and "crosses" in refused(s2)[0][1], refused(s2))


@bug("H893", "two arcs drawn from centre to rim on a round top stopped 0.09 mm short of the true circle and FreeCAD refused the pull")
def a_wedge_with_arcs_on_a_round_top_pulls(folder):
    # William's steps (05_Jobs/Napkin/feedback/2026-12-27/095445): circle r=12.7 pulled up 30, two arcs from centre to
    # the 26-sided rim (r=12.608, 0.092 mm short of 12.7) with snap_end=True, then Push/Pull on the wedge through -30.
    import json
    from pathlib import Path
    r = 12.7
    cyl = [
        dict(id="r1", type="circle", plane=dict(origin=[0.0, 0.0, 0.0], normal=Z), radius=r),
        dict(id="nb1", type="new_board", target=dict(rect="r1"), distance=30.0, body="b1"),
    ]
    on_top = dict(on=dict(body="b1", normal=Z, point=[0.0, 0.0, 30.0]))
    arc1 = dict(id="a1", type="arc", plane=on_top, mid=[7.018, 3.44, 30.0], end=[5.851, 11.168, 30.0],
                snap_start=False, snap_end=True)
    arc2 = dict(id="a2", type="arc", plane=on_top, mid=[3.684, -5.781, 30.0], end=[10.409, -7.114, 30.0],
                snap_start=True, snap_end=True)
    # Build the predicted wedge outline spanning the rim from a2's end CCW to a1's end, back via a1 and a2.
    def arc_pts(a, mid, b, n=16):
        import Part
        e = Part.Arc(App.Vector(*a), App.Vector(*mid), App.Vector(*b)).toShape()
        return [[p.x, p.y, p.z] for p in e.discretize(n)]
    ang2 = math.atan2(-7.114, 10.409)
    ang1 = math.atan2(11.168, 5.851)
    rim = [[r * math.cos(ang2 + (ang1 - ang2) * k / 24), r * math.sin(ang2 + (ang1 - ang2) * k / 24), 30.0]
           for k in range(25)]
    outline = rim + arc_pts([5.851, 11.168, 30.0], [7.018, 3.44, 30.0], [0.0, 0.0, 30.0])[1:-1] + \
        arc_pts([0.0, 0.0, 30.0], [3.684, -5.781, 30.0], [10.409, -7.114, 30.0])[:-1]
    push_wedge = dict(
        id="pp1", type="push_pull", distance=-30.0, through=True,
        target=dict(face=dict(body="b1", normal=Z, point=[7.913, -2.523, 30.0]),
                    region=dict(outline=outline, holes=[], normal=Z, lines=["a1", "a2"])),
    )
    cyl_vol = math.pi * r * r * 30.0
    s = Session(None)
    s.sync(cyl + [arc1, arc2, push_wedge])
    see("snapped arcs 0.092 mm short of a round rim cut the wedge",
        not refused(s) and 11650.0 < volume(s, "b1") < 11750.0, (refused(s), volume(s, "b1")))

    # Same gap (0.092 mm) with clamped B-spline curves and with a straight line.
    c1 = dict(id="c1", type="curve", plane=on_top,
              poles=[[0.0, 0.0, 30.0], [4.0, 2.0, 30.0], [6.0, 6.0, 30.0], [5.851, 11.168, 30.0]],
              snap_start=False, snap_end=True)
    c2 = dict(id="c2", type="curve", plane=on_top,
              poles=[[0.0, 0.0, 30.0], [3.0, -3.0, 30.0], [7.0, -6.0, 30.0], [10.409, -7.114, 30.0]],
              snap_start=True, snap_end=True)
    from curve import bspline
    sc1 = [[p.x, p.y, p.z] for p in bspline([App.Vector(*pt) for pt in c1["poles"]]).toShape().discretize(16)]
    sc2 = [[p.x, p.y, p.z] for p in bspline([App.Vector(*pt) for pt in c2["poles"]]).toShape().discretize(16)]
    c_outline = rim + list(reversed(sc1))[1:-1] + sc2[:-1]
    s_cur = Session(None)
    s_cur.sync(cyl + [c1, c2, dict(push_wedge, target=dict(
        face=push_wedge["target"]["face"], region=dict(outline=c_outline, holes=[], normal=Z, lines=["c1", "c2"])))])
    see("snapped curves 0.092 mm short of a round rim cut the wedge",
        not refused(s_cur) and 11200.0 < volume(s_cur, "b1") < 11700.0, (refused(s_cur), volume(s_cur, "b1")))

    # A straight line as short cuts too, marked as snapped or not: models saved before the marks hold such lines.
    chord_rim = [[r * math.cos(-math.pi / 2 + math.pi * k / 24), r * math.sin(-math.pi / 2 + math.pi * k / 24), 30.0]
                 for k in range(25)]
    line = dict(id="l1", type="line", plane=dict(on=dict(body="b1", normal=Z, point=[0.0, -12.608, 30.0])),
                end=[0.0, 12.608, 30.0])
    l_push = dict(id="lpp", type="push_pull", distance=-30.0, through=True,
                  target=dict(face=dict(body="b1", normal=Z, point=[6.0, 0.0, 30.0]),
                              region=dict(outline=chord_rim, holes=[], normal=Z, lines=["l1"])))
    s_line = Session(None)
    s_line.sync(cyl + [line, l_push])
    see("a line 0.092 mm short of a round rim splits it, with no snap marks",
        not refused(s_line) and abs(volume(s_line, "b1") - cyl_vol * 0.5) < 1.0, (refused(s_line), volume(s_line, "b1")))

    # Two spokes ending on the flat sides a drawn circle is shown with, a hair off the true circle: lines, then arcs.
    ring = chord_rim + [[5.0 * math.cos(math.pi / 2 - math.pi * k / 24), 5.0 * math.sin(math.pi / 2 - math.pi * k / 24), 30.0]
                        for k in range(25)]
    inner = dict(id="c", type="circle", plane=on_top, radius=5.0)
    for kind, more in (("lines", {}), ("arcs", {"type": "arc"})):
        spokes = []
        for name, sign in (("s1", -1), ("s2", 1)):
            spoke = dict(id=name, type="line", plane=dict(on=dict(body="b1", normal=Z, point=[0.0, sign * r, 30.0])),
                         end=[0.0, sign * 5.05, 30.0])
            if more:
                spoke.update(more, mid=[0.02, sign * 9.0, 30.0])
            spokes.append(spoke)
        s_ring = Session(None)
        s_ring.sync(cyl + [inner, *spokes, dict(l_push, target=dict(
            face=dict(body="b1", normal=Z, point=[9.0, 0.0, 30.0]),
            region=dict(outline=ring, holes=[], normal=Z, lines=["c", "s1", "s2"])))])
        see(f"{kind} stopping 0.05 mm from a drawn circle still close the area",
            not refused(s_ring) and abs(volume(s_ring, "b1") - (cyl_vol - math.pi * (r * r - 25.0) * 15.0)) < 10.0,
            (refused(s_ring), volume(s_ring, "b1")))

    # Arc that genuinely stops short (> 0.1 mm, here 0.25 mm) must still be refused with words saying what to do.
    short_end = [5.851 * (12.45 / 12.608), 11.168 * (12.45 / 12.608), 30.0]
    s_short = Session(None)
    s_short.sync(cyl + [dict(arc1, end=short_end), arc2, push_wedge])
    ref_short = refused(s_short)
    see("arc stopping 0.25 mm short is refused with actionable guidance",
        bool(ref_short) and "no longer matches" not in (ref_short[0][1] or "")
        and any(w in (ref_short[0][1] or "").lower() for w in ("edge", "reaches", "redraw", "close")),
        ref_short)

    # Two arcs that meet each other just short of the rim both reach it.
    tip = [12.608, 0.0, 30.0]
    m1, m2 = [6.0, 8.0, 30.0], [6.0, -8.0, 30.0]
    p1, p2 = [0.0, r, 30.0], [0.0, -r, 30.0]
    def up_to(p, m, i):
        return dict(id=i, type="arc", plane=dict(on=dict(body="b1", normal=Z, point=p)), mid=m, end=tip)
    corner = [q for q in chord_rim if q[1] >= -1e-9] + arc_pts(p1, m1, tip)[1:-1]
    s_tip = Session(None)
    s_tip.sync(cyl + [up_to(p1, m1, "t1"), up_to(p2, m2, "t2"), dict(push_wedge, target=dict(
        face=dict(body="b1", normal=Z, point=[8.8, 8.8, 30.0]),
        region=dict(outline=corner, holes=[], normal=Z, lines=["t1", "t2"])))])
    see("two arcs meeting just short of the rim both reach it",
        not refused(s_tip) and cyl_vol * 0.7 < volume(s_tip, "b1") < cyl_vol * 0.97, (refused(s_tip), volume(s_tip, "b1")))

    # Guards: a wedge on a flat board and a circle drawn over a rim stay working.
    flat = board("fb", 0, 0, 40, 40, 20)
    fa1 = dict(id="fa1", type="arc", plane=dict(on=dict(body="fb", normal=Z, point=[20.0, 20.0, 20.0])),
               mid=[32.0, 28.0, 20.0], end=[40.0, 35.0, 20.0], snap_start=False, snap_end=True)
    fa2 = dict(id="fa2", type="arc", plane=dict(on=dict(body="fb", normal=Z, point=[20.0, 20.0, 20.0])),
               mid=[32.0, 12.0, 20.0], end=[40.0, 5.0, 20.0], snap_start=True, snap_end=True)
    f_out = [[40.0, 5.0, 20.0], [40.0, 35.0, 20.0]] + arc_pts([40.0, 35.0, 20.0], [32.0, 28.0, 20.0], [20.0, 20.0, 20.0])[1:-1] + \
        arc_pts([20.0, 20.0, 20.0], [32.0, 12.0, 20.0], [40.0, 5.0, 20.0])[:-1]
    s_flat = Session(None)
    s_flat.sync(flat + [fa1, fa2, dict(id="fpp", type="push_pull", distance=-10.0,
                                       target=dict(face=dict(body="fb", normal=Z, point=[35.0, 20.0, 20.0]),
                                                   region=dict(outline=f_out, holes=[], normal=Z, lines=["fa1", "fa2"])))])
    see("wedge with arcs on a flat board still cuts", not refused(s_flat) and volume(s_flat, "fb") < 32000.0,
        (refused(s_flat), volume(s_flat, "fb")))

    over = dict(id="ov", type="circle", plane=dict(on=dict(body="b1", normal=Z, point=[r, 0.0, 30.0])), radius=5.0)
    # Predicted overlap lens between circle(0,0,12.7) and circle(12.7,0,5.0)
    lens = []
    a_big = math.acos(1 - (25.0 / (2 * r * r)))
    a_sml = math.acos(5.0 / (2 * r))
    for k in range(16):
        th = -a_big + 2 * a_big * k / 16
        lens.append([r * math.cos(th), r * math.sin(th), 30.0])
    for k in range(16):
        th = (math.pi - a_sml) + 2 * a_sml * k / 16
        lens.append([r + 5.0 * math.cos(th), 5.0 * math.sin(th), 30.0])
    s_over = Session(None)
    s_over.sync(cyl + [over, dict(id="opp", type="push_pull", distance=-30.0, through=True,
                                  target=dict(face=dict(body="b1", normal=Z, point=[10.0, 0.0, 30.0]),
                                              region=dict(outline=lens, holes=[], normal=Z, lines=["ov"])))])
    see("circle drawn over a round rim still cuts", not refused(s_over) and volume(s_over, "b1") < cyl_vol - 900.0,
        (refused(s_over), volume(s_over, "b1")))


@bug("H896", "going back to an old branch said 'region refers to a missing drawing' without naming the deleted drawing")
def missing_drawing_in_region_names_the_deleted_drawing(folder):
    c1 = dict(id="c1", type="circle", plane=dict(origin=[0.0, 0.0, 0.0], normal=Z), radius=20.0)
    a1 = dict(id="a1", type="arc", plane=dict(origin=[0.0, 0.0, 0.0], normal=Z), mid=[10.0, 5.0, 0.0], end=[20.0, 0.0, 0.0])
    a2 = dict(id="a2", type="arc", plane=dict(origin=[0.0, 0.0, 0.0], normal=Z), mid=[10.0, -5.0, 0.0], end=[0.0, -20.0, 0.0])
    pull = dict(id="nb1", type="new_board", distance=10.0, body="b1",
                target=dict(region=dict(outline=[[0.0, 0.0, 0.0], [20.0, 0.0, 0.0], [0.0, -20.0, 0.0]],
                                        holes=[], normal=Z, lines=["c1", "a1", "a2"])))

    # 1. Default drawing name (an unrenamed Arc deleted before the region pull).
    s = Session(None)
    s.sync([c1, a1, a2, dict(id="d1", type="delete", targets=["a1"]), pull])
    ref = refused(s)
    msg = ref[0][1] if ref else ""
    see("missing unrenamed arc names Arc and says deleted, without raw ID",
        bool(ref) and "missing drawing" not in msg and "Arc" in msg and "was deleted" in msg and "a1" not in msg, ref)

    # 2. Renamed drawing (Napkin's given name).
    s2 = Session(None)
    s2.sync([c1, a1, a2, dict(id="rn1", type="rename", kind="drawing", object_id="a1", label="Rim arc"),
             dict(id="d1", type="delete", targets=["a1"]), pull])
    ref2 = refused(s2)
    msg2 = ref2[0][1] if ref2 else ""
    see("missing renamed arc uses its given name and says deleted",
        bool(ref2) and "Rim arc" in msg2 and "was deleted" in msg2 and "a1" not in msg2, ref2)

    # 3. Multiple missing drawings counted Napkin's way ("2 Arcs ... were deleted").
    s3 = Session(None)
    s3.sync([c1, a1, a2, dict(id="d2", type="delete", targets=["a1", "a2"]), pull])
    ref3 = refused(s3)
    msg3 = ref3[0][1] if ref3 else ""
    see("two missing arcs are counted as 2 Arcs and say were deleted",
        bool(ref3) and "2 Arcs" in msg3 and "were deleted" in msg3, ref3)

    # 4. Old branch: drawing existed on an earlier branch, undone, then region pull replayed without it.
    s4 = Session(None)
    s4.sync([c1, a1, a2])
    s4.sync([c1, a2])              # undoes a1 onto a side branch
    s4.sync([c1, a2, pull])        # pull refers to a1 from that branch
    ref4 = refused(s4)
    msg4 = ref4[0][1] if ref4 else ""
    see("drawing from an undone branch still gets named Arc when missing",
        bool(ref4) and "Arc" in msg4 and "was deleted" in msg4 and "a1" not in msg4, ref4)


@bug("H894", "FreeCAD's Start page opened over the Plans page, and Napkin said FreeCAD could not show it")
def plans_are_found_behind_the_start_page(folder):
    import types
    from unittest import mock
    from export import plans_macro

    class Pane:                                 # one of FreeCAD's tabs; the page and a 3D view both hold a canvas
        def __init__(self, title, canvas):
            self.title, self.canvas = title, canvas

        def windowTitle(self):
            return self.title

        def findChild(self, _kind):
            return self.canvas

    canvas = mock.MagicMock()
    page = Pane("Plans[*]", canvas)
    tabs = [Pane("Plans of a door : 1[*]", mock.MagicMock()), page, Pane("Start", None)]
    front = [tabs[-1]]
    mdi = types.SimpleNamespace(subWindowList=lambda: tabs, activeSubWindow=lambda: front[0], setActiveSubWindow=lambda w: front.__setitem__(0, w))
    app, gui, pyside = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
    app.openDocument.return_value.getObject.return_value = types.SimpleNamespace(Name="Page", Label="Plans", Views=[])
    gui.getMainWindow.return_value.findChild.return_value = mdi
    macro, receipt = plans_macro(folder, os.path.join(folder, "door.FCStd"), "Page")
    with mock.patch.dict(sys.modules, {"FreeCAD": app, "FreeCADGui": gui, "PySide": pyside}):
        exec(compile(open(macro, encoding="utf-8").read(), macro, "exec"), {})
    said = open(receipt, encoding="utf-8").read()
    see("the Plans page is found, fitted and brought to the front", said == "ok" and front[0] is page and canvas.fitInView.called,
        (said, front[0].title))


# ---------------- a whole bookshelf at once ----------------
SHELF = ["side", "other", "s1", "s2", "s3", "back"]      # two sides, a mirrored pair; three shelves, a row; a back


def shelf(*more):
    return (board("side", 0, 0, 20, 200, 700)
            + [dict(id="mir", type="mirror", targets=["side"], plane=dict(normal=[1, 0, 0], point=[300, 0, 0]), new_ids=["other"], group="pair")]
            + board("s1", 20, 0, 560, 200, 20, z=60) + [row("s1", ["s2", "s3"], 0, 0, 300)] + board("back", 0, 200, 600, 6, 700) + list(more))


GROUP = dict(id="g", type="make_assembly", targets=SHELF, new_id="grp", name="Group 1")


def levels(s, bid):
    return [level["kind"] + ":" + level["id"] for level in s.level_paths()[bid]][1:-1]


def places(s):
    return {bid: box(s, bid) for bid in boards(s)}


@bug("H878", "in a group with a row in it, the row's boards said they were in no group, so a click on one selected the others")
def a_row_in_a_group_says_so(folder):
    s = saved(folder, shelf(GROUP))
    want = {"side": ["assembly:grp", "assembly:pair"], "s1": ["assembly:grp", "row:s1"], "s3": ["assembly:grp", "row:s1"], "back": ["assembly:grp"]}
    seen = {b: levels(s, b) for b in want}
    see("each board says it's in the group, the pair and the row in between", seen == want, seen)
    see("only the pair is marked as mirrored", [[level.get("mirror") for level in s.level_paths()[b]] for b in ("side", "s1")]
        == [[None, None, True, None], [None] * 4], s.level_paths()["side"])
    s.close()
    again = Session(s.path)
    seen = {b: levels(again, b) for b in want}
    see("and so it does after opening the file again", seen == want, seen)
    loose = Session(None)
    loose.sync(shelf())
    see("a row in no group is as it was", levels(loose, "s2") == ["row:s1"], levels(loose, "s2"))


@bug("H878", "Ungroup on a group with a mirrored pair in it was refused, and would have taken the pair apart")
def ungroup_gives_back_the_pair_and_the_row(folder):
    apart = dict(id="u", type="ungroup", targets=SHELF, apart=["grp"])
    s = saved(folder, shelf(GROUP, dict(move("m", "", 0, 500, 0, selection=True), targets=SHELF)))
    before = places(s)
    s.sync([e["op"] for e in s.applied] + [apart])
    want = {"side": ["assembly:pair"], "other": ["assembly:pair"], "s2": ["row:s1"], "back": []}
    seen = {b: levels(s, b) for b in want}
    see("the group is gone, the pair and the row are left, and nothing moved", not refused(s) and seen == want and places(s) == before,
        [refused(s), seen, places(s)])
    s.sync([e["op"] for e in s.applied][:-1])
    see("undo brings the group back", levels(s, "side") == ["assembly:grp", "assembly:pair"] and places(s) == before, levels(s, "side"))
    s.sync([e["op"] for e in s.applied] + [apart, dict(move("m2", "", 0, 0, 40, selection=True), targets=["side", "other"])])
    s.save()
    s.close()
    again = Session(s.path)
    seen = {b: levels(again, b) for b in want}
    see("saved and opened again it is the same, and the pair moves by itself", seen == want
        and box(again, "side")[2] == 40 and box(again, "back") == before["back"], [seen, places(again)])


@bug("H878", "a group in a group came apart with it")
def ungroup_leaves_the_inner_group(folder):
    s = Session(None)
    outer = dict(id="o", type="make_assembly", targets=[*SHELF, "x"], new_id="outer")
    s.sync(shelf(GROUP) + board("x", 900) + [outer, dict(id="u", type="ungroup", targets=[*SHELF, "x"], apart=["outer"])])
    see("the bookshelf is still a group", not refused(s) and levels(s, "back") == ["assembly:grp"] and levels(s, "x") == []
        and levels(s, "s2") == ["assembly:grp", "row:s1"], [refused(s), levels(s, "back"), levels(s, "x")])
    s.sync(shelf(GROUP) + board("x", 900) + [outer, dict(id="u", type="ungroup", targets=SHELF, apart=["grp"])])
    see("the inner one taken apart leaves its boards in the outer", not refused(s) and levels(s, "back") == ["assembly:outer"]
        and levels(s, "side") == ["assembly:outer", "assembly:pair"], [refused(s), levels(s, "back"), levels(s, "side")])


@bug("H917", "a pair and a shelf row could not be grouped inside their bookcase")
def grouping_inside_keeps_the_pair_and_row(folder):
    s = Session(None)
    inside = dict(id="i", type="make_assembly", targets=SHELF[:-1], assembly="grp", new_id="inside")
    s.sync(shelf(GROUP))
    before = places(s)
    for missing in ("other", "s3"):
        s.sync(shelf(GROUP, dict(inside, targets=[b for b in SHELF[:-1] if b != missing])))
        see("an incomplete pair or row leaves no child", refused(s) and "inside" not in s.model.assemblies()
            and places(s) == before, (missing, refused(s)))
    s.sync(shelf(GROUP, inside))
    see("the pair and the row go in whole and the back stays outside them", not refused(s) and places(s) == before
        and levels(s, "side") == ["assembly:grp", "assembly:inside", "assembly:pair"]
        and levels(s, "s3") == ["assembly:grp", "assembly:inside", "row:s1"] and levels(s, "back") == ["assembly:grp"],
        [refused(s), levels(s, "side"), levels(s, "s3"), levels(s, "back")])
    s.sync(shelf(GROUP, inside, move("m", "back", 0, 50, 0)))
    before["back"][1] += 50
    before["back"][4] += 50
    see("moving the remaining back leaves the child alone", not refused(s) and places(s) == before, places(s))


@bug("H878", "a row of groups couldn't go in a group")
def a_row_of_groups_goes_in_a_group(folder):
    six = ["a", "b", "a1", "a2", "b1", "b2"]
    ops = (board("a", h=20) + board("b", 120) + [dict(id="g1", type="make_assembly", targets=["a", "b"], new_id="ab"),
           dict(id="r", type="move", targets=["a", "b"], selection=True, vector=[0, 100, 0], copy=True, count=2, groups=dict(ab=["ab1", "ab2"]),
                new_ids=["a1", "a2", "b1", "b2"])] + board("z", 400) + [dict(id="g", type="make_assembly", targets=[*six, "z"], new_id="grp")])
    s = Session(None)
    s.sync(ops)
    see("it holds the row, and the row its groups", not refused(s) and levels(s, "b2") == ["assembly:grp", "row:a", "assembly:ab2"]
        and levels(s, "z") == ["assembly:grp"], [refused(s), levels(s, "b2"), levels(s, "z")])
    before = places(s)
    s.sync(ops + [dict(id="u", type="ungroup", targets=[*six, "z"], apart=["grp"])])
    see("and gives it back", not refused(s) and levels(s, "b2") == ["row:a", "assembly:ab2"] and levels(s, "z") == [] and places(s) == before,
        [refused(s), levels(s, "b2"), places(s)])


def position(s, bid):
    """Properties' Position of a board: (what the three boxes say, the boxes)."""
    fields = next(x for x in inspect(s.model, bid)["summary"]["values"] if x["key"] == "position")["fields"][:3]
    return [round(f["value"], 3) for f in fields], fields


def type_position(s, bid, axis, mm, oid):
    """What the window sends for a number typed into a Position box that moves (property_panel.gd submit_value)."""
    value, fields = position(s, bid)
    edit = fields[axis]["edit"]
    vector = [0.0, 0.0, 0.0]
    vector[axis] = mm - fields[axis]["value"]
    return dict(id=oid, type="move", targets=edit.get("targets", [edit["body"]]), vector=vector, detach="targets" not in edit)


def stands(s, bid):
    """Where a board's own origin is in the world."""
    return [round(c, 3) for c in s.model.board(s.model.body(bid)).world_placement.Base]


@bug("H876", "after turning every leg of a row in place, Properties said X, Y and Z were 0 for a leg standing 50 mm out")
def position_is_where_a_turned_leg_stands(folder):
    path = os.path.join(folder, "Legs.FCStd")
    axis = dict(point=[50, 0, 0], direction=[1, 0, 0])
    ops = [rect("rim", 50, 0, 400, 25), dict(id="spin", type="revolve", kind="profile", axis=axis, body="leg",
           profile=dict(drawing=["rim"], normal=Z, areas=[[60, 15, 0]])),
           dict(id="up", type="rotate", targets=["leg"], centre=[50, 0, 0], axis=[0, 1, 0], angle=-90),
           dict(id="row", type="rotate", targets=["leg"], centre=[-50, 0, 0], axis=Z, angle=120, copy=True, count=2,
                new_ids=["l2", "l3"]),
           dict(id="splay", type="rotate", targets=["l2"], centre=[-100, 86.6, 0], axis=[-0.866, -0.5, 0], angle=10,
                detach=True, each=True)]
    s = Session(path, fresh=True)
    s.sync(ops)
    see("Position says where the leg stands", position(s, "leg")[0] == stands(s, "leg") and position(s, "leg")[0][0] == 50.0,
        (position(s, "leg")[0], stands(s, "leg")))
    typed = list(ops)
    for i, mm in enumerate([120.0, -30.0, 15.0]):
        typed.append(type_position(s, "leg", i, mm, f"p{i}"))
        s.sync(typed)
    see("typed X, Y and Z put the leg exactly there", stands(s, "leg") == [120, -30, 15] and position(s, "leg")[0] == [120, -30, 15]
        and not refused(s), (stands(s, "leg"), position(s, "leg")[0], refused(s)))
    s.sync(typed[:-1])
    see("after undo it says where the leg is again", position(s, "leg")[0] == stands(s, "leg") == [120, -30, 0],
        (position(s, "leg")[0], stands(s, "leg")))
    s.sync(typed)
    s.save()
    s.close()
    s = Session(path)
    see("and the same after saving and reopening", position(s, "leg")[0] == stands(s, "leg") == [120, -30, 15],
        (position(s, "leg")[0], stands(s, "leg")))
    s.close()
    s = Session(None)
    ops = board("a", 50, 0, 40, 40, 200) + [row("a", ["a2", "a3"], 0, 100, 0),
           dict(id="lean", type="rotate", targets=["a2"], centre=[50, 100, 0], axis=[1, 0, 0], angle=10, detach=True, each=True)]
    s.sync(ops)
    see("a copy in a row says where it stands", position(s, "a2")[0] == stands(s, "a2"), (position(s, "a2")[0], stands(s, "a2")))
    see("so does the first board", position(s, "a")[0] == stands(s, "a"), (position(s, "a")[0], stands(s, "a")))
    s.sync(ops + [type_position(s, "a2", 0, 90.0, "p")])
    see("typed X takes the copy exactly there", stands(s, "a2")[0] == 90 and position(s, "a2")[0][0] == 90 and not refused(s),
        (stands(s, "a2"), position(s, "a2")[0], refused(s)))
@bug("H906", "opening a row copy's outline by step name or default put it on the first copy, and returned no copy frames")
def outline_opens_on_the_asked_copy(folder):
    from common import V
    from edit_drawing import drawing_at
    front = [0, -1, 0]
    side = [[0, 0], [20, 0], [20, 120], [0, 120]]
    lines = [dict(id=f"l{i}", type="line", plane=dict(origin=[a[0], 0, a[1]], normal=front), end=[b[0], 0, b[1]])
             for i, (a, b) in enumerate(zip(side, side[1:]))]
    leg = lines + [dict(id="rv", type="revolve", kind="profile", body="a", axis=dict(point=[0, 0, 0], direction=Z),
                        profile=dict(drawing=["l0", "l1", "l2"], normal=front, areas=[[10, 0, 30]]))]
    polar = leg + [dict(id="row", type="rotate", targets=["a"], centre=[-80, 0, 0], axis=Z, angle=120, copy=True,
                        count=2, new_ids=["b", "c"])]
    s = Session(None)
    s.sync(polar)
    obj = drawing_at(s.model, "a")["drawing"]["object"]
    at_c = drawing_at(s.model, "c")["drawing"]
    by_name = drawing_at(s.model, "c", name=obj)["drawing"]
    center_c = s.model.board("c").world_shape().BoundBox.Center
    see("polar row's third leg opens on leg 3 by default and by step name",
        not refused(s) and at_c and by_name
        and math.hypot(at_c["origin"][0] - center_c.x, at_c["origin"][1] - center_c.y) < 1e-3
        and math.hypot(by_name["origin"][0] - center_c.x, by_name["origin"][1] - center_c.y) < 1e-3,
        (refused(s), center_c, at_c and at_c["origin"], by_name and by_name["origin"]))
    copies = {cp["body"]: cp for cp in (by_name or {}).get("copies", [])}
    see("its copies list the other two legs at their own places",
        set(copies) == {"a", "b"} and all(
            math.hypot(copies[k]["origin"][0] - s.model.board(k).world_shape().BoundBox.Center.x,
                       copies[k]["origin"][1] - s.model.board(k).world_shape().BoundBox.Center.y) < 1e-3
            for k in ("a", "b")), copies)
    # Mirrored copy: outline opens on the mirrored side and lists the original with opposite handedness.
    mir = leg + [dict(id="mi", type="mirror", targets=["a"], new_ids=["m"], group="gm",
                      plane=dict(point=[60, 0, 0], normal=[1, 0, 0]))]
    s.sync(mir)
    dm = drawing_at(s.model, "m", name=obj)["drawing"]
    see("mirrored leg opens on its own side and lists the original with reflected frame",
        dm and abs(dm["origin"][0] - 120.0) < 1e-3 and len(dm["copies"]) == 1 and dm["copies"][0]["body"] == "a"
        and abs(dm["copies"][0]["origin"][0]) < 1e-3
        and (V(*dm["x"]).cross(V(*dm["y"])).dot(V(*dm["n"]))) * (
            V(*dm["copies"][0]["x"]).cross(V(*dm["copies"][0]["y"])).dot(V(*dm["copies"][0]["n"]))) < 0, dm)
    # Copy inside a group inside a row: only linked copies of that board are listed, not the other board in the group.
    grp_row = (board("p", h=20) + board("q", 120, h=20)
               + [dict(id="g1", type="make_assembly", targets=["p", "q"], new_id="ab"),
                  dict(id="r", type="move", targets=["p", "q"], selection=True, vector=[0, 100, 0], copy=True, count=2,
                       groups=dict(ab=["ab1", "ab2"]), new_ids=["p1", "p2", "q1", "q2"])])
    s.sync(grp_row)
    dp2 = drawing_at(s.model, "p2")["drawing"]
    see("copy in a group in a row opens on that copy and lists only its linked copies",
        not refused(s) and dp2 and abs(dp2["origin"][1] - 200.0) < 1e-3
        and {cp["body"] for cp in dp2["copies"]} == {"p", "p1"}, (refused(s), dp2 and dp2["origin"], dp2 and dp2["copies"]))
    # Unique copy isn't linked; detached copy stays shape-linked.
    s.sync(polar + [dict(id="mu", type="make_unique", targets=["c"])])
    uc = drawing_at(s.model, "c")["drawing"]
    ub = drawing_at(s.model, "b")["drawing"]
    see("a unique copy has no linked copies and drops from the row's list",
        uc and uc["copies"] == [] and ub and [cp["body"] for cp in ub["copies"]] == ["a"],
        (uc and uc["copies"], ub and ub["copies"]))
    s.sync(polar + [dict(id="dt", type="detach", targets=["b"])])
    db = drawing_at(s.model, "b")["drawing"]
    see("a detached copy keeps its shape link and opens at its own place",
        db and math.hypot(db["origin"][0] - s.model.board("b").world_shape().BoundBox.Center.x,
                          db["origin"][1] - s.model.board("b").world_shape().BoundBox.Center.y) < 1e-3
        and {cp["body"] for cp in db["copies"]} == {"a", "c"}, db)


def run_in_freecad():
    """Run the checks named in BUGS_TO_RUN, one after another. Each says when it starts, so the other side knows which
    one FreeCAD stopped in."""
    folder = os.environ["TESTDIR"]
    names = os.environ["BUGS_TO_RUN"].split(",")
    for fn, job, what in BUGS:
        if fn.__name__ not in names:
            continue
        print(f"\nSTART {fn.__name__}", flush=True)
        FAILS.clear()
        own = tempfile.mkdtemp(prefix=fn.__name__ + "-", dir=folder)
        t0 = time.perf_counter()
        try:
            fn(own)
        except Exception as e:
            FAILS.append(f"it raised {type(e).__name__}: {e}  " + " < ".join(
                f"{os.path.basename(f.filename)}:{f.lineno}" for f in reversed(traceback.extract_tb(e.__traceback__))))
        ms = (time.perf_counter() - t0) * 1000
        for doc in list(App.listDocuments()):          # nothing left for the next one
            App.closeDocument(doc)
        for line in FAILS:
            print(f"\nFAIL {job} {fn.__name__} ({what}): {line}".replace("\r", " "), flush=True)
        if FAILS:
            print(f"\nrun only this again: BUGS={fn.__name__} tools/RUN_ONE_TEST.sh worker/test_bugs_we_met.py", flush=True)
        print(f"\nDONE {fn.__name__} {'fail' if FAILS else 'pass'} {ms:.0f}", flush=True)
    os._exit(0)


def start_freecad(names, folder, slack):
    """Run `names` in one FreeCAD. Returns {name: (passed, ms)}; a name it never finished isn't there."""
    from test_link import freecad_command
    env = dict(os.environ, TESTDIR=folder, BUGS_TO_RUN=",".join(names))
    p = subprocess.Popen(freecad_command(folder, os.path.abspath(__file__)), env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = queue.Queue()

    def read():
        for line in p.stdout:
            lines.put(line)
        lines.put(None)
    threading.Thread(target=read, daemon=True).start()
    done, now, said = {}, None, []
    while True:
        try:
            line = lines.get(timeout=QUIET_S * slack)
        except queue.Empty:
            p.kill()
            said.append(f"nothing for {QUIET_S * slack:.0f} s")
            break
        if line is None:
            break
        said = (said + [line.strip()])[-5:] if line.strip() else said
        word = line.split()
        if line.startswith("START "):
            now = word[1]
        elif line.startswith("DONE "):
            done[word[1]] = (word[2] == "pass", float(word[3]))
        elif line.startswith(("FAIL ", "run only this again: ")):
            print(line.rstrip(), flush=True)
    p.wait()
    if now is None:                       # FreeCAD never got to a check: every one of them would say the same
        print(f"FAIL FreeCAD ran no check: {' | '.join(said)}", flush=True)
        return dict.fromkeys(names, (False, 0.0))
    if now not in done:
        print(f"FAIL {now}: FreeCAD stopped in it (exit {p.returncode}): {' | '.join(said)}", flush=True)
        done[now] = (False, 0.0)
    return done


def circle(rid, x, y, r, z=0):
    return dict(id=rid, type="circle", plane=dict(normal=Z, origin=[x, y, z]), radius=r)


def cylinder(bid, x=0, y=0, r=20, h=40, z=0):
    return [circle("r_" + bid, x, y, r, z), dict(id="n_" + bid, type="new_board", target=dict(rect="r_" + bid), distance=h, body=bid)]


def trim(oid, by, on):
    return dict(id=oid, type="solid", kind="trim", targets=[*by, *on], follow=True, cutters=len(by))


@bug("H905", "a Trim with one board that only touched was refused whole, not saying it could cut with the others")
def a_board_that_only_touches_is_left_out(folder):
    base = board("b1", 0, 0, 200, 100, 20) + board("b2", 20, 20, 20, 20, 40)      # b2 stands through b1
    for name, third in (("face", board("b3", 100, 20, 20, 20, 20, 20)), ("edge", board("b3", 200, 100, 20, 20, 20, 20))):
        ops = base + third
        s = saved(folder, ops, name)
        whole = volume(s, "b1")
        cuts = [trim("c1", ["b2"], ["b1"]), trim("c2", ["b3"], ["b1"])]
        s.sync(ops + cuts, groups={"c1": "c1", "c2": "c1"})
        said = [st.get("message") for st in s.status() if st.get("message")]
        see(f"{name}: the rest is cut", not refused(s) and volume(s, "b1") == whole - 8000, (refused(s), volume(s, "b1")))
        see(f"{name}: and it says which board isn't", said == ["Board 3 is not included in the boolean"], said)
        s.save()
        again = Session(s.path)
        see(f"{name}: saved and opened, the same cut", volume(again, "b1") == whole - 8000 and len(again.applied) == len(ops) + 2,
            (volume(again, "b1"), len(again.applied)))
        again.close()
        s.close()
    ops = board("b1", 0, 0, 200, 100, 20) + board("b2", 20, 20, 20, 20, 40) + board("b3", 400, 0, 20, 20, 20)
    s = Session(None)
    s.sync(ops + [trim("one", ["b2"], ["b1", "b3"])])
    said = [st.get("message") for st in s.status() if st.get("message")]
    see("a board losing material that nothing reaches is named too", said == ["Board 3 is not included in the boolean"], (refused(s), said))
    s.sync(ops + [trim("x", ["b3"], ["b1"]), trim("y", ["b3"], ["b2"])], groups={"x": "x", "y": "x"})
    see("refused only when nothing at all is cut", [o for o, _ in refused(s)] == ["x", "y"] and "nothing to cut" in refused(s)[0][1],
        refused(s))


@bug("H905", "Properties said 'Board 5' and 'Array of 3 Board' where the Trim panel said 'Cylinder'")
def a_part_is_called_its_shape_everywhere(folder):
    ops = (cylinder("b1") + cylinder("b2", 100) + board("b3", 0, 100) + [row("b2", ["b4", "b5"], 0, 60, 0)])
    s = saved(folder, ops)
    named = lambda: {e["id"]: e["name"] for e in s.export(folder)[0]}
    want = dict(b1="Cylinder 1", b2="Cylinder 2", b3="Board 3", b4="Cylinder 4", b5="Cylinder 5")
    see("the window is told each part's shape and number", named() == want, named())
    from drawing_sheets import group_parts
    listed = sorted((r["part"], r["qty"]) for r in group_parts(s.export(folder)[0], {}))
    see("the drawing's cut list calls parts the same", listed == [("Board 3", 1), ("Cylinder 1", 4)], listed)
    heading = lambda bid, **group: inspect(s.model, bid, group or None, applied=s.applied)["summary"]["label"]
    see("Properties says the same", [heading("b1"), heading("b3")] == ["Cylinder 1", "Board 3"], (heading("b1"), heading("b3")))
    row_name = heading("b2", source="b2", kind="row", members=["b2", "b4", "b5"])
    see("a row says its shape too", row_name == "Cylinder 2 × 3", row_name)
    see("FreeCAD's own labels stay, so opening writes nothing", s.model.body("b1").Label == "Board 1", s.model.body("b1").Label)
    told = [names for names in s.tree["labels"].values() if "b1" in names or "b4" in names]
    see("history calls them the same", told and all(n[b] == want[b] for n in told for b in n), told)
    s.sync(ops + cylinder("b7", 300) + board("b8", 300, 0, 60, 60) + [dict(id="u", type="solid", kind="union", targets=["b7", "b8"])])
    see("a joined part keeps the name of the board it was joined into", heading("b7") == "Cylinder 7", (refused(s), heading("b7")))
    flat = ops + board("b6", 15, -30, 20, 60, 40) + [trim("flat", ["b6"], ["b1"])]
    s.sync(flat)
    see("a flat cut off a cylinder doesn't rename it", named()["b1"] == "Cylinder 1", (refused(s), named()["b1"]))
    s.sync(flat + [trim("apart", ["b3"], ["b1"])])
    see("a refusal calls them by those names", "Board 3 doesn't overlap Cylinder 1" in str(refused(s)), refused(s))
    typed = flat + [dict(id="n1", type="rename", kind="board", object_id="b1", label="Leg"),
                    dict(id="n3", type="rename", kind="board", object_id="b3", label="Board 9")]
    s.sync(typed)
    s.save()
    s.close()
    s = Session(s.path)
    see("a typed name wins, one that looks made up too, after reopening", [named()["b1"], named()["b3"]] == ["Leg", "Board 9"],
        [named()["b1"], named()["b3"]])
    see("opening changes no label and leaves nothing to save", [s.model.body(b).Label for b in ("b1", "b2")] == ["Leg", "Board 2"]
        and not s.dirty, ([s.model.body(b).Label for b in ("b1", "b2")], s.dirty))
    s.close()


@bug("H930", "Union of a board with pieces pulled off its faces formed a cyclic dependency and failed, showing a Python error")
def union_after_three_subtracts(folder):
    # Pattern from William's 2026-12-29 210208 bundle: Board 1 with separate pieces pulled off its faces (attached via
    # FlatFace AttachmentSupport), a linked copy, and a linear row; three subtracts, ungroup, then Union of the pieces.
    ties = {"drawn_on_face": True, "between_faces": True, "copies_tie": True, "corner": True, "move_unties": True}
    ops = [
        rect("r1", -118, -46, 118, 46, 0),
        dict(id="nb1", type="new_board", body="b1", distance=15.3, target=dict(rect="r1")),
        rect("r2", -122, -49, 100, 52, -4),
        dict(id="nb2", type="new_board", body="b2", distance=22.0, target=dict(rect="r2")),
        # Pieces pulled off b1's faces (FlatFace attached to b1, like b12, b13/b15, b3..b11 in 210208)
        dict(id="r12", type="rect", plane=dict(on=dict(body="b1", normal=[0, 1, 0], point=[-100, 0, 3])), size=[12, 8]),
        dict(id="nb12", type="new_board", body="b12", distance=15.0, support="b1", target=dict(rect="r12"), ties=ties),
        dict(id="r13", type="rect", plane=dict(on=dict(body="b1", normal=[0, -1, 0], point=[-90, -46, 3])), size=[10, 8]),
        dict(id="nb13", type="new_board", body="b13", distance=15.0, support="b1", target=dict(rect="r13"), ties=ties),
        dict(id="mv15", type="move", targets=["b13"], vector=[24, 0, 0], copy=True, count=1, divide=False, new_ids=["b15"]),
        dict(id="r3", type="rect", plane=dict(on=dict(body="b1", normal=[0, 1, 0], point=[-80, 0, 4])), size=[8, 6]),
        dict(id="nb3", type="new_board", body="b3", distance=15.0, support="b1", target=dict(rect="r3"), ties=ties),
        dict(id="mv_row", type="move", targets=["b3"], vector=[75, 0, 0], copy=True, count=3, divide=True, new_ids=["b9", "b10", "b11"]),
        dict(id="as1", type="make_assembly", targets=["b1", "b12", "b13", "b15", "b3", "b9", "b10", "b11"], new_id="a1", name="Group 1"),
    ]
    s = Session(os.path.join(folder, "u210208.FCStd"), fresh=True)
    s.sync(ops)
    see("setup builds cleanly", not refused(s) and len(boards(s)) == 9, (refused(s), boards(s)))
    # Three subtract attempts (like sb6/sb15/sb28 and sb72..sb74 in 210208), then undo back before Union.
    g1 = ["b1", "b12", "b13", "b15", "b3", "b9", "b10", "b11"]
    subs = [dict(id=f"sb{i}", type="solid", kind="subtract", inside=False, targets=[cid, "b2"]) for i, cid in enumerate(g1, 70)]
    grp = {op["id"]: "sb70" for op in subs}
    b2_before = volume(s, "b2")
    s.sync(ops + subs, groups=grp)
    said = [st.get("message") for st in s.status() if st.get("message")]
    see("H930 (205943): multi-cutter Subtract skips non-overlapping b11 and cuts b2 with the rest",
        not refused(s) and volume(s, "b2") < b2_before and "b11" in boards(s) and "b1" not in boards(s)
        and any("not included in the boolean" in m for m in said), (refused(s), volume(s, "b2"), boards(s), said))
    # Undo subtract, then run three individual subtracts (b12, b15, b13 from b2) and undo before ungroup + union.
    s.sync(ops)
    three = [dict(id=f"sb{72 + k}", type="solid", kind="subtract", inside=False, targets=[cid, "b2"])
             for k, cid in enumerate(["b12", "b15", "b13"])]
    s.sync(ops + three)
    see("three subtracts succeed", not refused(s) and volume(s, "b2") < b2_before, refused(s))
    s.sync(ops)
    ug = dict(id="ug1", type="ungroup", targets=g1, apart=["a1"])
    s.sync(ops + [ug])
    before_boards = boards(s)
    before_vols = {b: volume(s, b) for b in before_boards}
    union_op = dict(id="sb29", type="solid", kind="union", inside=False, targets=g1)
    s.sync(ops + [ug, union_op])
    sh = s.model.world_shape(s.model.body("b1"))
    try:
        acyclic = len(s.model.body("b1").OutListRecursive) > 0
    except Exception as e:
        acyclic = False
    see("H930 (210208): Union of a board with pieces attached to its faces makes one valid solid with no cycle",
        not refused(s) and sh.isValid() and len(sh.Solids) == 1 and sh.Volume > before_vols["b1"]
        and acyclic and boards(s) == ["b1", "b2"],
        (refused(s), sh.isValid(), len(sh.Solids), round(sh.Volume, 1), before_vols["b1"], acyclic, boards(s)))
    # Undoing the Union restores all 9 boards with their original volumes.
    s.sync(ops + [ug])
    after_vols = {b: volume(s, b) for b in boards(s)}
    see("H930 (210208): undoing Union restores all boards",
        boards(s) == before_boards and after_vols == before_vols, (boards(s), after_vols, before_vols))
    # Unexpected Python exceptions never leak raw class names (like "IndexError:") to William.
    orig = s.model.op_guide
    def boom(_op):
        raise IndexError("DocumentObject::getOutListRecursive(): cyclic dependency detected!")
    s.model.op_guide = boom
    try:
        s.sync(ops + [ug, dict(id="g_boom", type="guide", point=[0, 0, 0], direction=[1, 0, 0])])
    finally:
        s.model.op_guide = orig
    fail = refused(s)
    see("H930: an unexpected Python exception never shows its raw class name to William",
        len(fail) == 1 and "IndexError" not in fail[0][1] and "getOutListRecursive" not in fail[0][1] and bool(fail[0][1]),
        fail)
    s.close()


@bug("H930", "a line drawn across a board's face stayed behind after the cut it was drawn for")
def cut_retires_face_line_keeps_partial(folder):
    base = board("b1", 0, 0, 100, 50, 20)
    corner = [
        dict(id="l_corner", type="line", plane=dict(on=dict(body="b1", normal=Z, point=[80, 0, 20])), end=[100, 20, 20]),
        dict(id="pp_corner", type="push_pull", distance=-20, through=True, target=dict(
            face=dict(body="b1", normal=Z, point=[95, 5, 20]),
            region=dict(outline=[[80, 0, 20], [100, 0, 20], [100, 20, 20]], holes=[], normal=Z, lines=["l_corner"]),
        )),
    ]
    s = Session(os.path.join(folder, "cut_line.FCStd"), fresh=True)
    s.sync(base + corner)
    see("H930 (205807): cutting a corner off a face retires its line",
        not refused(s) and drawn_lines(s) == [], (refused(s), drawn_lines(s)))
    s.sync(base + corner[:1])
    see("H930 (205807): undoing the cut brings the line back", drawn_lines(s) == ["l_corner"], drawn_lines(s))
    # One part used, one part not (T-junction: l_full runs across the whole face, l_half splits the top half).
    t_draw = [
        dict(id="l_full", type="line", plane=dict(on=dict(body="b1", normal=Z, point=[0, 25, 20])), end=[100, 25, 20]),
        dict(id="l_half", type="line", plane=dict(on=dict(body="b1", normal=Z, point=[50, 25, 20])), end=[50, 50, 20]),
    ]
    cut_tl = dict(id="pp_tl", type="push_pull", distance=-20, through=True, target=dict(
        face=dict(body="b1", normal=Z, point=[25, 37.5, 20]),
        region=dict(outline=[[0, 25, 20], [50, 25, 20], [50, 50, 20], [0, 50, 20]], holes=[], normal=Z, lines=["l_full", "l_half"]),
    ))
    cut_tr = dict(id="pp_tr", type="push_pull", distance=-20, through=True, target=dict(
        face=dict(body="b1", normal=Z, point=[75, 37.5, 20]),
        region=dict(outline=[[50, 25, 20], [100, 25, 20], [100, 50, 20], [50, 50, 20]], holes=[], normal=Z, lines=["l_full"]),
    ))
    s.sync(base + t_draw + [cut_tl])
    see("H930: a line with one part used and one part unused stays after the first cut",
        not refused(s) and drawn_lines(s) == ["l_full"], (refused(s), drawn_lines(s)))
    s.sync(base + t_draw + [cut_tl, cut_tr])
    see("H930: cutting the remaining half retires the rest too",
        not refused(s) and drawn_lines(s) == [], (refused(s), drawn_lines(s)))
    s.close()


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
    from load_slack import run_load
    slack = max(1.0, run_load()[1])
    t0 = time.perf_counter()
    folder = os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-bugs-we-met-")
    folder = os.path.abspath(folder)
    wanted = [w for w in os.environ.get("BUGS", "").split(",") if w]
    names = [fn.__name__ for fn, _, _ in BUGS if not wanted or any(fnmatch(fn.__name__, w) for w in wanted)]
    done, left = {}, names
    while left:
        done.update(start_freecad(left, folder, slack))
        left = [n for n in names if n not in done]
    for name, (ok, ms) in sorted(done.items(), key=lambda d: -d[1][1])[:5 if not wanted else None]:
        print(f"SLOWEST {name}: {ms:.0f} ms")
    failed = sum(not ok for ok, _ in done.values())
    if not names:
        print(f"FAIL no check is called {os.environ.get('BUGS')}")
        failed = 1
    print(f"BUGS WE MET TESTS: {len(names) - failed if names else 0} passed, {failed} failed in {time.perf_counter() - t0:.1f} s", flush=True)
    sys.exit(1 if failed else 0)


if App is not None:
    run_in_freecad()
elif __name__ == "__main__":
    main()
