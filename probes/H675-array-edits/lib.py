"""H675 probe helpers: a Session in a temp folder, ops synced, boxes printed."""
import os, sys, tempfile
sys.path.insert(0, os.environ["H675_WORKER"])
from session import Session
_out = open(os.environ.get("H675_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)
tmp = tempfile.mkdtemp()
S = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
def sync(ops, label=""):
    S.sync(ops)
    bad = [(e["id"], e["status"], e.get("message")) for e in S.status() if e["status"] != "ok"]
    say("==", label, "bad:", bad)
def boxes(ids=None):
    m = S.model
    for bid, obj in sorted(m.bodies().items()):
        if ids and bid not in ids:
            continue
        bb = m.world_shape(obj).BoundBox
        say(f"  {bid:12s} x {bb.XMin:8.2f}..{bb.XMax:8.2f}  y {bb.YMin:7.2f}..{bb.YMax:7.2f}  z {bb.ZMin:7.2f}..{bb.ZMax:7.2f}")
def rect(rid, origin, size, normal=(0, 0, 1)):
    return {"id": rid, "type": "rect", "plane": {"normal": list(normal), "origin": list(origin)}, "size": list(size)}
def on_rect(rid, body, normal, point, size, corner=None):
    r = {"id": rid, "type": "rect", "plane": {"on": {"body": body, "normal": list(normal), "point": list(point)}},
         "size": list(size)}
    if corner:
        r["corner"] = list(corner)
    return r
