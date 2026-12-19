"""Napkin's unsaved actions go to a branch when FreeCAD saves (H640, T417, A72). A cabinet is saved, Napkin adds a
board it hasn't saved, and FreeCAD saves a longer side. The reload makes FreeCAD's save the history's line (read back
as actions, H639) and puts Napkin's board on a branch off the point FreeCAD's version began from; going to the branch
gives Napkin's model back, and reopening keeps both. An old journal's dropped list opens as a branch.

  freecadcmd worker/test_outside_branch.py        (TESTDIR=<folder> for its files)"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
import FreeCAD as App
from session import Session, read_journal
from test_link import freecad_save

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-outside-branch-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


BASE = box('left', (0, 0, 0), (18, 400), 720) + box('right', (582, 0, 0), (18, 400), 720)
UNSAVED = box('extra', (100, 0, 0), (100, 100), 50)


def volumes(s):
    return {bid: round(s.model.board(o).world_shape().Volume, 3) for bid, o in s.model.bodies().items()}


def longer_left(path):
    work = path + ".fc.FCStd"
    shutil.copyfile(path, work)
    doc = App.openDocument(work)
    body = next(o for o in doc.Objects if o.TypeId == "PartDesign::Body" and getattr(o, "BodyId", "") == "left")
    next(o for o in body.Group if o.TypeId == "PartDesign::Pad").Length = 760
    doc.recompute()
    doc.save()
    App.closeDocument(doc.Name)
    shutil.copyfile(work, path)
    os.remove(work)


path = os.path.join(tmp, "branch", "Cabinet.FCStd")
s = Session(path, fresh=True)
s.sync(BASE)
s.save()
plain = volumes(s)
s.sync(BASE + UNSAVED)                      # Napkin's actions, not saved
napkins = volumes(s)
longer_left(path)
info = s.reload_outside()
branch = [b for b in s.tree["branches"] if b["id"] in ("extrar", "extrap")]
check("the unsaved actions are a branch, not a dropped list",
      [b["id"] for b in branch] == ["extrar", "extrap"] and s.dropped == [] and
      [d["id"] for d in info["dropped"]] == ["extrar", "extrap"], (branch, s.dropped))
check("the line is FreeCAD's: its longer side, no extra board",
      "extra" not in volumes(s) and volumes(s)["left"] > plain["left"], volumes(s))
parent = branch[0]["parent"]
check("the branch hangs off the point FreeCAD's version began from (the last action it had)",
      parent == (s.tree["path"][len(BASE) - 1] if s.tree["path"] else ""), (parent, s.tree["path"]))
s.save()
s.close()

again = Session(path)
j = read_journal(path)
check("reopening keeps the line and the branch",
      [b["id"] for b in again.tree["branches"] if b["id"].startswith("extra")] == ["extrar", "extrap"]
      and j["dropped"] == [] and "extra" not in volumes(again), j.get("tree"))
# going back to the branch: its path is the line up to the parent, then the branch's actions
keys = list(again.tree["path"])
upto = keys.index(parent) + 1 if parent else 0
line_ops = [e["op"] for e in again.applied]
if again.undo_floor == 0:
    again.sync(line_ops[:upto] + UNSAVED)
    check("going to the branch gives Napkin's board back", "extra" in volumes(again) and
          volumes(again)["extra"] == napkins["extra"], volumes(again))
again.close()

# an old journal's dropped list opens as a branch
old = os.path.join(tmp, "old", "Old.FCStd")
o = Session(old, fresh=True)
o.sync(BASE)
o.save()
o.close()
raw = read_journal(old)
raw["dropped"] = [{"op": op, "after_rev": 1, "at": "2026-12-01T10:00:00"} for op in UNSAVED]
freecad_save(old, NapkinJournal=json.dumps(raw))
opened = Session(old)
check("an old journal's dropped list becomes a branch", opened.dropped == [] and
      [b["op"] for b in opened.tree["branches"]] == UNSAVED and opened.tree["branches"][0]["parent"] == "",
      opened.tree["branches"])
opened.close()

print(f"OUTSIDE BRANCH TESTS: {R[0]} passed, {R[1]} failed", flush=True)
os._exit(1 if R[1] else 0)
