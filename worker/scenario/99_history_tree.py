"""H431 (U01, A44, G09): the worker records the history tree from the syncs it sees and saves it in the model.

A, B, C; undo twice; D: the tail each sync takes back stays as a branch, so A-B-C and A-D are both there. Saved and
reopened, both paths come back with the redo choice and the boards' names, and restoring C builds the same boards it
had. A refused op leaves no branch; ops the window took out for another reason (`removed`) go; a typed correction
(same op ID, new payload) replaces its node's op (U08). The tree survives a window that drops mid-branch and a
killed worker. A model saved before the tree opens as one path. A FreeCAD save keeps the old tree as `archived`
(shown, not restorable), through later saves. The worker's tree equals `journal_file.replay` of the same syncs (the
model viewport/test_document.gd compares the window's tree with, P21). journal_file.py, in plain python3, still
reads the current path as the journal's ops."""
import json
import os
import subprocess
from contextlib import closing

from journal_file import normalized, replay
from session import Session, read_journal, write_meta_journal
from test_link import Window, board_ops, freecad_save, fresh_model, start_worker

requires = ()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = board_ops(100, rid="ht_ra", bid="ht_a", origin=(9500, 0, 0))
B = board_ops(120, rid="ht_rb", bid="ht_b", origin=(9500, 200, 0))
C = board_ops(140, rid="ht_rc", bid="ht_c", origin=(9500, 400, 0))
D = board_ops(160, rid="ht_rd", bid="ht_d", origin=(9500, 600, 0))
E = board_ops(180, rid="ht_re", bid="ht_e", origin=(9500, 800, 0))
REFUSED = {"id": "ht_bad", "type": "hide", "targets": ["ht_missing"]}
FORK = [A + B + C, A, A + D]          # A, B, C; ⌘Z twice (each action is a drawing and its pull: two steps); D


def ids(ops):
    return [o["id"] for o in ops]


def branch_ids(tree):
    return [b["id"] for b in tree["branches"]]


def parents(tree):
    return {b["id"]: b["parent"] for b in tree["branches"]}


def both_paths(tree):
    """A-D is the current path, B-C hangs off A's last step in order, and redo from A still points at B (the way
    back the undo remembered; D was a new edit, not a choice)."""
    a_tip = A[-1]["id"]
    return (tree["path"] == ids(A + D) and branch_ids(tree) == ids(B + C)
            and parents(tree) == {B[0]["id"]: a_tip, B[1]["id"]: B[0]["id"], C[0]["id"]: B[1]["id"],
                                  C[1]["id"]: C[0]["id"]}
            and tree["order"].get(a_tip) == [B[0]["id"], D[0]["id"]] and tree["preferred"].get(a_tip) == B[0]["id"])


def make_forked(path):
    """A-B-C, back to A, then D, saved; returns C's boards."""
    with closing(Session(path, fresh=True)) as s:
        s.sync(FORK[0])
        c_marks = s.board_marks()
        for ops in FORK[1:]:
            s.sync(ops)
        s.save()
    return c_marks


def saved_and_reopened(ctx):
    path = fresh_model(ctx.TESTDIR, "history-tree")
    c_marks = make_forked(path)
    with closing(Session(path)) as s:
        tree = s.tree
        ctx.check("reopened, the tree has both paths: A-D current, B-C where it left off, redo still pointing at B",
                  both_paths(tree), tree)
        ctx.check("each step remembers what the boards it made were called",
                  tree["labels"].get(D[-1]["id"], {}).get("ht_d") and tree["labels"].get(C[-1]["id"], {}).get("ht_c"),
                  tree["labels"])
        ctx.check("reopened, the current path is the model: A and D, and no unsaved edit",
                  [e["op"] for e in s.applied] == A + D and set(s.model.bodies()) == {"ht_a", "ht_d"}
                  and not s.external and not s.dirty)
        s.sync(A + B + C)
        ctx.check("restoring C after reopening builds the same boards C had", s.board_marks() == c_marks,
                  (s.board_marks(), c_marks))
        ctx.check("restoring C reuses B and C's nodes, and D is the path left behind, redo pointing at B now",
                  s.tree["path"] == ids(A + B + C) and branch_ids(s.tree) == ids(D)
                  and s.tree["preferred"].get(A[-1]["id"]) == B[0]["id"], s.tree)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("saved again on C and reopened: still both paths",
                  s.tree["path"] == ids(A + B + C) and branch_ids(s.tree) == ids(D))


def removals(ctx):
    path = fresh_model(ctx.TESTDIR, "history-removals")
    with closing(Session(path, fresh=True)) as s:
        s.sync(A + [REFUSED] + E)
        refused = s.status()[len(A)]["status"] == "failed"
        s.sync(A + E, removed=[REFUSED["id"]])
        ctx.check("a rejected op the window took out leaves no branch; the work after it stays on the path",
                  refused and s.tree["path"] == ids(A + E) and not s.tree["branches"], s.tree)
        s.sync(A + [REFUSED])
        s.sync(A)
        ctx.check("undoing past a refused op doesn't keep it as a branch either",
                  s.tree["path"] == ids(A) and branch_ids(s.tree) == ids(E), s.tree)
        s.sync(A + B)
        s.sync(A + D, removed=ids(E))
        ctx.check("ops the window took out off the path (removed: merged clicks, a tidy-up) go; the rest stay",
                  s.tree["path"] == ids(A + D) and branch_ids(s.tree) == ids(B), s.tree)
        F = board_ops(90, rid="ht_rf", bid="ht_f", origin=(9500, 1000, 0))
        s.sync(A + D + F)
        s.sync(A + D + [F[0], dict(F[1], distance=40)])
        ctx.check("a typed correction (same op ID, new payload) replaces its step's op in place: no branch (U08)",
                  s.tree["path"] == ids(A + D + F) and branch_ids(s.tree) == ids(B)
                  and s.applied[-1]["op"]["distance"] == 40, s.tree)


def mirrored(ctx):
    """The worker's tree from a real Session equals journal_file.replay of the same syncs: the model the window's
    tree is compared with (viewport/test_document.gd, P21)."""
    syncs = [{"ops": A + B + C}, {"ops": A}, {"ops": A + D}, {"ops": A + B + C},
             {"ops": A + B + [REFUSED] + E, "failed": [REFUSED["id"]]},
             {"ops": A + B + E, "removed": [REFUSED["id"]]},
             {"ops": A + B + [E[0], dict(E[1], distance=25)]}, {"ops": A}]
    path = fresh_model(ctx.TESTDIR, "history-mirror")
    with closing(Session(path, fresh=True)) as s:
        for step in syncs:
            s.sync(step["ops"], removed=step.get("removed", []))
        live = normalized(s.tree, [e["op"] for e in s.applied])
    tree, ops = replay(syncs)
    ctx.check("the worker's tree equals journal_file.replay of the same syncs", live == normalized(tree, ops),
              (live, normalized(tree, ops)))
    legacy = [{"id": "r1", "type": "rect"}, {"id": "pp1", "type": "new_board"}, {"id": "r1", "type": "rect"}]
    tree, _ = replay([{"ops": legacy}, {"ops": legacy[:1]}])
    ctx.check("an old journal's repeated op IDs get distinct node IDs, as the window gives them (r1, r1@2)",
              tree["path"] == ["r1"] and branch_ids(tree) == ["pp1", "r1@2"], tree)


def without_a_window(ctx):
    """The window drops mid-branch (no bye), then a new one opens: the worker kept every node. Then the worker is
    killed after its autosave: a new worker's open gives back the whole tree from the file."""
    folder = os.path.join(ctx.TESTDIR, "history-killed")
    path = fresh_model(folder, "killed")
    worker = start_worker(folder)
    try:
        win = Window(worker.port)
        opened = win.ask({"cmd": "open", "model": path, "fresh": True}, "open")
        out = path + "-out"
        for ops in FORK:
            reply = win.ask({"cmd": "sync", "model": path, "outdir": out,
                             "oplog": {"format": "oplog/0.1", "units": "mm", "ops": ops}}, "sync")
        saved = win.wait("saved", timeout=30, model=path)
        ctx.check("a new model's open reply carries an empty tree",
                  opened and opened.get("tree", {}).get("path") == [] and not opened["tree"]["branches"], opened)
        ctx.check("plain syncs build the tree and the autosave lands", reply and reply.get("ok") and saved is not None,
                  (reply, saved))
        win.drop()
        win = Window(worker.port)
        again = win.ask({"cmd": "open", "model": path}, "open")
        win.drop()
        ctx.check("a window gone mid-branch: the next window's open has the whole tree",
                  again and again.get("ops") == A + D and both_paths(again.get("tree", {})), again)
        worker.kill()
        worker = worker.restart()
        win = Window(worker.port)
        again = win.ask({"cmd": "open", "model": path}, "open")
        win.drop()
        ctx.check("after the worker is killed, a new worker's open reply gives back the whole tree",
                  again and again.get("ops") == A + D and both_paths(again.get("tree", {})), again)
    finally:
        worker.stop()


def old_journal(ctx):
    path = fresh_model(ctx.TESTDIR, "history-old-journal")
    make_forked(path)
    journal = read_journal(path)
    journal["format"] = "napkin-journal/0.1"
    del journal["tree"]
    write_meta_journal(path, journal)
    with closing(Session(path)) as s:
        ctx.check("a model saved before the tree (journal 0.1) opens as one path, unchanged",
                  not s.external and [e["op"] for e in s.applied] == A + D
                  and s.tree["path"] == ids(A + D) and not s.tree["branches"] and not s.tree["archived"], s.tree)


def outside_edit(ctx):
    path = fresh_model(ctx.TESTDIR, "history-outside")
    make_forked(path)
    freecad_save(path)
    with closing(Session(path)) as s:
        tree = s.tree
        epoch = tree["archived"][0] if tree["archived"] else {}
        ctx.check("after FreeCAD saved the model, the old tree is kept whole as archived, and nothing is restorable",
                  s.external and tree["path"] == [] and not tree["branches"] and len(tree["archived"]) == 1
                  and [n["id"] for n in epoch["nodes"]] == ids(A + D + B + C)
                  and epoch["nodes"][len(A + D)]["parent"] == A[-1]["id"], tree)
        ctx.check("an archived step keeps its boards' names", epoch.get("labels", {}).get(D[-1]["id"], {}).get("ht_d"),
                  epoch.get("labels"))
        with ctx.not_checking():       # a fresh build can't know FreeCAD's edit at the floor (99_reopen_checks)
            s.sync(A + D + E)
        ctx.check("later syncs leave the archived tree be", s.tree["archived"] == tree["archived"]
                  and s.tree["path"] == ids(E), s.tree)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("the archived tree survives the next save and reopen",
                  not s.external and s.tree["archived"] == tree["archived"] and s.tree["path"] == ids(E), s.tree)
        ctx.check("archived ops' IDs stay reserved", set(ids(B + C)) <= s.ids.reserved)
    # The live route: FreeCAD saves while the model is open, and the worker reloads it (A36).
    path = fresh_model(ctx.TESTDIR, "history-reload")
    make_forked(path)
    with closing(Session(path)) as s:
        freecad_save(path)
        s.reload_outside()
        nodes = [n["id"] for n in s.tree["archived"][0]["nodes"]] if s.tree["archived"] else []
        ctx.check("a live reload of FreeCAD's save archives the tree the same way",
                  s.tree["path"] == [] and nodes == ids(A + D + B + C), s.tree)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("and a reopen keeps it", [n["id"] for n in s.tree["archived"][0]["nodes"]] == ids(A + D + B + C))


def plain_python(ctx):
    path = fresh_model(ctx.TESTDIR, "history-plain")
    make_forked(path)
    code = ("import json, sys; sys.path.insert(0, sys.argv[1]); from journal_file import read_journal; "
            "j = read_journal(sys.argv[2]); print(json.dumps([o['id'] for o in j['ops']]))")
    run = subprocess.run(["/usr/bin/python3", "-I", "-c", code, HERE, path], capture_output=True, text=True,
                         timeout=60)
    got = json.loads(run.stdout) if run.returncode == 0 and run.stdout.strip() else run.stderr
    ctx.check("journal_file.py in plain python3 reads the current path as the journal's ops", got == ids(A + D), got)


def run(ctx):
    saved_and_reopened(ctx)
    removals(ctx)
    mirrored(ctx)
    without_a_window(ctx)
    old_journal(ctx)
    outside_edit(ctx)
    plain_python(ctx)
