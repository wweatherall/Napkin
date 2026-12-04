"""H270: open an old-layout file (a copy of William's `Array example.FCStd`) with a checkout's worker, add a new
rectangle board, copy it and array it, save, reopen, and compare every board's world box before and after.
Run: PROBE_REPO=<checkout> FCSTD=<copy> freecadcmd old_file.py"""
import os
import shutil
import sys

sys.path.insert(0, os.environ["PROBE_REPO"] + "/worker")
import test_load  # noqa: F401
from session import Session

src = os.environ["FCSTD"]
path = src.replace(".FCStd", "-probe.FCStd")
shutil.copyfile(src, path)


def boxes(s):
    out = {}
    for bid, obj in s.model.bodies().items():
        bb = s.model.world_shape(obj).BoundBox
        out[bid] = tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))
    return out


s = Session(path)
ops = [e["op"] for e in s.applied]
before = boxes(s)
print("OPENED", len(ops), "ops,", len(before), "boards")
new = [{"id": "h270r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [1000, 3000, 0]}, "size": [300, 200]},
       {"id": "h270p", "type": "new_board", "target": {"rect": "h270r"}, "distance": 18, "body": "h270b"},
       {"id": "h270m", "type": "move", "targets": ["h270b"], "vector": [-1180, 0, 0]},
       {"id": "h270a", "type": "move", "targets": ["h270b"], "vector": [400, 0, 0], "copy": True, "count": 3,
        "new_ids": ["h270c", "h270d", "h270e"]},
       {"id": "h270x", "type": "move", "targets": [next(iter(before))], "vector": [0, 0, 50]}]
s.sync(ops + new)
bad = [(e["id"], e.get("error")) for e in s.status() if e["status"] != "ok"]
print("STATUS", "all ok" if not bad else bad)
after = boxes(s)
s.save()
s.close()
s2 = Session(path)
again = boxes(s2)
s2.sync([e["op"] for e in s2.applied])
rebuilt = boxes(s2)
all_ops = [e["op"] for e in s2.applied]
s2.close()
s3 = Session(None)          # the same journal built from nothing: the checkout's own layout throughout
s3.sync(all_ops)
fresh = boxes(s3)
s3.close()
moved = [b for b in before if before[b] != after.get(b)]
print("OLD BOARDS MOVED BY THE EDIT:", moved)
print("NEW BOARDS:", {b: after[b] for b in after if b not in before})
print("REOPEN SAME:", again == after, " REPLAY SAME:", rebuilt == after, " FRESH BUILD SAME:", fresh == after,
      "" if fresh == after else {b: (after.get(b), fresh.get(b)) for b in set(after) | set(fresh) if after.get(b) != fresh.get(b)})
os.remove(path)
