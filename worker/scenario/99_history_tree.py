"""H431 (U01, A44, G09): the history tree is saved inside the model and comes back when it is reopened.

A, B, C; undo twice; D: the window's tree has A-B-C and A-D. Saved and reopened, both paths are there, with the
current node and the redo choice, and restoring C builds the same boards it had. A sync without a tree (a script, an
older window) keeps what it replaces as a branch. A model saved before the tree opens as one path. An autosave
survives a killed worker, and a new worker gives the tree back on open. A FreeCAD save keeps the old tree as
`archived` (shown, not restorable), through later saves. journal_file.py, in plain python3, still reads the current
path as the journal's ops."""
import json
import os
import subprocess
from contextlib import closing

from session import Session, read_journal, write_meta_journal
from test_link import Window, board_ops, freecad_save, fresh_model, start_worker

requires = ()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = board_ops(100, rid="ht_ra", bid="ht_a", origin=(9500, 0, 0))
B = board_ops(120, rid="ht_rb", bid="ht_b", origin=(9500, 200, 0))
C = board_ops(140, rid="ht_rc", bid="ht_c", origin=(9500, 400, 0))
D = board_ops(160, rid="ht_rd", bid="ht_d", origin=(9500, 600, 0))
E = board_ops(180, rid="ht_re", bid="ht_e", origin=(9500, 800, 0))


def ids(ops):
    return [o["id"] for o in ops]


def chain(ops, parent):
    """Window-style branch nodes: each op hangs off the one before it."""
    out = []
    for op in ops:
        out.append({"id": op["id"], "parent": parent, "op": op})
        parent = op["id"]
    return out


def window_tree(path_ops, branches=(), preferred=None, order=None, labels=None):
    """What document.gd's history_tree.export() sends with a sync."""
    return {"path": ids(path_ops), "branches": list(branches), "preferred": preferred or {}, "order": order or {},
            "labels": labels or {}}


# A, B, C; ⌘Z twice; D (each action is a drawing and its pull: two nodes)
ABC = window_tree(A + B + C)
UNDONE = window_tree(A, chain(B + C, A[-1]["id"]), {A[-1]["id"]: B[0]["id"]})
FORKED = window_tree(A + D, chain(B + C, A[-1]["id"]), {A[-1]["id"]: D[0]["id"]},
                     {A[-1]["id"]: [B[0]["id"], D[0]["id"]]}, {D[-1]["id"]: ["ht_d", "Shelf"]})
BACK_TO_C = window_tree(A + B + C, chain(D, A[-1]["id"]), {A[-1]["id"]: B[0]["id"]},
                        {A[-1]["id"]: [B[0]["id"], D[0]["id"]]}, {D[-1]["id"]: ["ht_d", "Shelf"]})


def branch_ids(tree):
    return [b["id"] for b in tree["branches"]]


def parents(tree):
    return {b["id"]: b["parent"] for b in tree["branches"]}


def both_paths(tree):
    """A-D is the current path and B-C hangs off A's last op, in order, with D the redo choice."""
    a_tip = A[-1]["id"]
    return (tree["path"] == ids(A + D) and branch_ids(tree) == ids(B + C)
            and parents(tree) == {B[0]["id"]: a_tip, B[1]["id"]: B[0]["id"], C[0]["id"]: B[1]["id"],
                                  C[1]["id"]: C[0]["id"]}
            and tree["preferred"].get(a_tip) == D[0]["id"])


def make_forked(path):
    """Build A-B-C, undo to A, then D, the way the window sends it; returns C's boards."""
    with closing(Session(path, fresh=True)) as s:
        s.sync(A + B + C, tree=ABC)
        c_marks = s.board_marks()
        s.sync(A, tree=UNDONE)
        s.sync(A + D, tree=FORKED)
        s.save()
    return c_marks


def saved_and_reopened(ctx):
    path = fresh_model(ctx.TESTDIR, "history-tree")
    c_marks = make_forked(path)
    with closing(Session(path)) as s:
        tree = s.tree
        ctx.check("reopened, the tree has both paths: A-D current, B-C where it left off, D the redo choice",
                  both_paths(tree), tree)
        ctx.check("reopened, the label the window showed comes back",
                  tree["labels"].get(D[-1]["id"]) == ["ht_d", "Shelf"], tree["labels"])
        ctx.check("reopened, the current path is the model: A and D, and no unsaved edit",
                  [e["op"] for e in s.applied] == A + D and set(s.model.bodies()) == {"ht_a", "ht_d"}
                  and not s.external and not s.dirty)
        s.sync(A + B + C, tree=BACK_TO_C)
        ctx.check("restoring C after reopening builds the same boards C had",
                  s.board_marks() == c_marks, (s.board_marks(), c_marks))
        ctx.check("after restoring C, D is the path left behind",
                  s.tree["path"] == ids(A + B + C) and branch_ids(s.tree) == ids(D), s.tree)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("saved again on C and reopened: still both paths",
                  s.tree["path"] == ids(A + B + C) and branch_ids(s.tree) == ids(D))


def without_a_tree(ctx):
    path = fresh_model(ctx.TESTDIR, "history-derived")
    with closing(Session(path, fresh=True)) as s:
        s.sync(A + B + C)
        s.sync(A)
        undone = dict(s.tree)
        s.sync(A + D)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("a sync without a tree keeps the undone actions as a branch, redo pointing down it",
                  undone["path"] == ids(A) and branch_ids(undone) == ids(B + C)
                  and undone["preferred"] == {A[-1]["id"]: B[0]["id"]}, undone)
        ctx.check("and a new edit after them forks, both paths kept through a save and reopen",
                  both_paths(s.tree), s.tree)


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


def killed_worker(ctx):
    folder = os.path.join(ctx.TESTDIR, "history-killed")
    path = fresh_model(folder, "killed")
    worker = start_worker(folder)
    try:
        win = Window(worker.port)
        opened = win.ask({"cmd": "open", "model": path, "fresh": True}, "open")
        out = path + "-out"
        for ops, tree in ((A + B + C, ABC), (A, UNDONE), (A + D, FORKED)):
            reply = win.ask({"cmd": "sync", "model": path, "outdir": out,
                             "oplog": {"format": "oplog/0.1", "units": "mm", "ops": ops, "tree": tree}}, "sync")
        saved = win.wait("saved", timeout=30, model=path)
        ctx.check("a new model's open reply carries an empty tree",
                  opened and opened.get("tree", {}).get("path") == [] and not opened["tree"]["branches"], opened)
        ctx.check("the window's tree goes out with its sync and the autosave lands",
                  reply and reply.get("ok") and saved is not None, (reply, saved))
        win.drop()
        worker.kill()
        worker = worker.restart()
        win = Window(worker.port)
        again = win.ask({"cmd": "open", "model": path}, "open")
        win.drop()
        ctx.check("after the worker is killed mid-branch, a new worker's open reply gives back the whole tree",
                  again and again.get("ops") == A + D and both_paths(again.get("tree", {})), again)
    finally:
        worker.stop()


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
        ctx.check("an archived node keeps the label the window showed",
                  any(n.get("label") == ["ht_d", "Shelf"] for n in epoch.get("nodes", [])), epoch)
        with ctx.not_checking():       # a fresh build can't know FreeCAD's edit at the floor (99_reopen_checks)
            s.sync(A + D + E, tree=window_tree(E))
        ctx.check("a window's sync (which never sends archived trees) leaves them be",
                  s.tree["archived"] == tree["archived"] and s.tree["path"] == ids(E), s.tree)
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
    without_a_tree(ctx)
    old_journal(ctx)
    killed_worker(ctx)
    outside_edit(ctx)
    plain_python(ctx)
