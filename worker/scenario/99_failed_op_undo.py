"""H419: a failed op leaves FreeCAD's undo and redo lists exactly as they were, and the next take-back undoes exactly
the steps the journal says (G10, G09).

FreeCAD's `abortTransaction` (and `commitTransaction`) closes the application's active transaction only when the
document recorded a change. A paint refused before it changed anything left `px` open, and the next sync's first
undo recorded its changes in it as a new step: on a board whose notch takes an edge, taking back a rectangle and its
cut after a failed paint left the rectangle in the document (probes/H416-undo-tree/failed-op-transaction.py,
probes/H419-failed-op/trace.py). Session now closes the application's transaction with the document's, and checks
each undo step's name against the journal before taking it back, rebuilding when they differ."""
import os
from contextlib import closing

import FreeCAD as App

from scenario.context import face
from session import Session

requires = ()

TOP = (0, 0, 1)


def rect_on(rid, point, size):
    return {"id": rid, "type": "rect", "plane": {"on": face("b1", TOP, point)}, "size": size}


def cut(pid, rid, depth):
    return {"id": pid, "type": "push_pull", "target": {"rect": rid}, "distance": -depth}


BASE = [{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 60]},
        {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
        {"id": "c1", "type": "circle", "plane": {"on": face("b1", TOP, [30, 30, 20])}, "radius": 12},
        cut("p1", "c1", 10),
        rect_on("nb", [0, 0, 20], [100, 8]), cut("pnb", "nb", 5)]          # the notch takes the front top edge
TAIL = [rect_on("r2", [75, 25, 20], [10, 10]), cut("p2", "r2", 5)]
BAD = {"id": "px", "type": "set_material", "targets": ["b1"], "material": "nope"}


def lists(s):
    return list(s.doc.UndoNames), list(s.doc.RedoNames)


def labels(s):
    return sorted(o.Label for o in s.doc.Objects)


def volume(s):
    return round(s.model.world_shape(s.model.body("b1")).Volume, 6)


def run(ctx):
    path = lambda name: os.path.join(ctx.TESTDIR, name)

    with closing(Session(path("h419_clean.FCStd"), fresh=True)) as clean:
        clean.sync(BASE + TAIL)
        want_labels, want_volume = labels(clean), volume(clean)
        clean.sync(BASE)
        base_lists, base_labels, base_volume = lists(clean), labels(clean), volume(clean)

    with closing(Session(path("h419_failed.FCStd"), fresh=True)) as s:
        s.sync(BASE)
        before = lists(s)
        s.sync(BASE + TAIL)
        merged = lists(s)
        s.sync(BASE + TAIL + [BAD])
        ctx.check("failed op: the paint is refused, saying why", s.status()[-1]["status"] == "failed"
                  and "nope" in (s.status()[-1].get("message") or ""), s.status()[-1])
        ctx.check("failed op: FreeCAD's undo and redo lists are as they were before it", lists(s) == merged,
                  (merged, lists(s)))
        ctx.check("failed op: no transaction is left open", App.getActiveTransaction() is None
                  and not s.doc.HasPendingTransaction, App.getActiveTransaction())
        how, _ = s.sync(BASE)
        ctx.check("failed op: taking the tail back undoes both real steps", how == "undid 2, applied 0", how)
        ctx.check("failed op: the rectangle and its cut are gone",
                  labels(s) == base_labels and volume(s) == base_volume, (labels(s), base_labels))
        ctx.check("failed op: the undo list is the one before the tail", lists(s)[0] == before[0]
                  and lists(s)[0] == base_lists[0], (before, lists(s)))
        ctx.check("failed op: the redo list holds the tail, nothing else", lists(s)[1] == ["r2", "p2"], lists(s))

        # A failed op in the middle of a sync: the same document as without it, live, saved and reopened.
        s.sync(BASE + TAIL[:1] + [BAD] + TAIL[1:])
        ctx.check("failed op mid-sync: the same document as without it", labels(s) == want_labels
                  and volume(s) == want_volume, (labels(s), volume(s), want_volume))
        if ctx.deep:
            s.save()
            with closing(Session(s.path)) as again:
                ctx.check("failed op mid-sync: reopened, the same document", labels(again) == want_labels
                          and volume(again) == want_volume, (labels(again), volume(again)))
                again.sync(BASE + TAIL)
                ctx.check("failed op mid-sync: reopened, dropping the failed op leaves the document as it was",
                          volume(again) == want_volume and labels(again) == want_labels, labels(again))
        how, _ = s.sync(BASE)
        ctx.check("failed op mid-sync: taken back by undo to the base", how == "undid 2, applied 0"
                  and lists(s)[0] == base_lists[0], (how, lists(s)))

        # Whatever is left open, the take-back counts by the journal: a stray step makes it rebuild, never undo
        # one step too few.
        s.sync(BASE + TAIL)
        s.doc.openTransaction("stray")
        s.model.body("b1").Label2 = "stray edit"
        how, _ = s.sync(BASE)
        ctx.check("a stray FreeCAD step: the take-back rebuilds instead of undoing the wrong step", how == "rebuilt"
                  and App.getActiveTransaction() is None, (how, lists(s)))
        ctx.check("a stray FreeCAD step: the tail is gone", volume(s) == base_volume and labels(s) == base_labels, labels(s))

