"""H811: the overlap answer kept for a copy in a row (BoardRef._kept_overlap) is always what a fresh search gives:
through William's five-panel door forward, back and forward again, after FreeCAD saved a changed model, and after the
caller changed the shape it was given."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import FreeCAD as App
import object_properties
from board_kinds import BoardRef
from session import Session
from test_link import Checks

checks = Checks("KEPT SHAPES")
check = checks.check


def signature(shape):
    if shape.isNull():
        return None
    point = lambda v: tuple(round(c, 6) for c in (v.x, v.y, v.z))
    return (round(shape.Volume, 4), round(shape.Area, 4),
            [(round(f.Area, 4), point(f.CenterOfMass)) for f in shape.Faces],
            [round(e.Length, 4) for e in shape.Edges], [point(v.Point) for v in shape.Vertexes])


def differing(s):
    """The boards whose kept answer isn't a fresh one, asking twice so the second is certainly a kept one."""
    bad = []
    for bid, obj in s.model.bodies().items():
        fresh = signature(BoardRef(None, obj).world_shape())
        if signature(s.model.world_shape(obj)) != fresh or signature(s.model.world_shape(obj)) != fresh:
            bad.append(bid)
    return bad


with open(os.path.join(HERE, "..", "tests", "door", "william-five-panel-door.json")) as f:
    ops = [step["op"] for step in json.load(f)["steps"]]
tmp = tempfile.mkdtemp(prefix="napkin-kept-")
path = os.path.join(tmp, "door.FCStd")
s = Session(path, fresh=True)

def snapshots_differ(s):
    """Whether Properties with export's kept board snapshots reads anything else than with fresh ones."""
    s.export(tmp)
    body = next(iter(s.model.overlaps), next(iter(s.model.bodies())))
    both = [object_properties.inspect(s.model, body, applied=s.applied, frames=frames) for frames in (None, s.frame_cache)]
    return (both[0]["boards"], both[0]["summary"]) != (both[1]["boards"], both[1]["summary"])


wrong, stale, asked = [], [], 0
for n in [*range(1, len(ops) + 1), *range(len(ops) - 1, len(ops) - 16, -3), len(ops) - 30, len(ops)]:
    s.sync(ops[:n])
    bad = differing(s)
    asked += len(s.model.overlaps)
    wrong += [(n, bad)] if bad else []
    if n >= len(ops) - 30:
        stale += [n] if snapshots_differ(s) else []
check("kept answers are fresh ones forward, back and forward again", not wrong, wrong[:5])
check("the door's row of 8 is kept (so the above compared something)", len(s.model.overlaps) >= 8 and asked > 50,
      (len(s.model.overlaps), asked))

check("Properties reads the same from export's kept board snapshots", not stale, stale)
member = next(o for o in s.model.bodies().values() if o.BodyId in s.model.overlaps)
given = s.model.world_shape(member)
given.translate(App.Vector(500, 0, 0))
check("changing the shape given out leaves the kept one alone",
      signature(s.model.world_shape(member)) == signature(BoardRef(None, member).world_shape()))

s.save()
s.close()
native = App.openDocument(path)
for o in native.Objects:
    if o.TypeId == "PartDesign::Pad" and not o.ExpressionEngine:
        o.Length = o.Length.Value + 3
native.recompute()
native.save()
App.closeDocument(native.Name)
s = Session(path)
check("after a reload of FreeCAD's save", not differing(s) and s.model.overlaps, differing(s))
# The same Model, its document changed underneath it: what a kept answer reads moves, so it is asked again.
before = {bid: signature(s.model.world_shape(o)) for bid, o in s.model.bodies().items()}
for o in s.doc.Objects:
    if o.TypeId == "PartDesign::Pad" and not o.ExpressionEngine:
        o.Length = o.Length.Value + 3
s.doc.recompute()
changed = [bid for bid, o in s.model.bodies().items() if signature(s.model.world_shape(o)) != before[bid]]
check("a change and recompute on the same Model is seen", not differing(s) and changed, (differing(s), changed))
s.close()
sys.exit(checks.done())
