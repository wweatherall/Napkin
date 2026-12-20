"""H665: what kind each rail of 203707 is to the worker."""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)
ALL = json.load(open(os.path.expanduser("~/Documents/Napkin/Feedback/2026-12-19 203707/ops.json")))["ops"]
ops = ALL[:next(i for i, o in enumerate(ALL) if o["id"].startswith("hd1_")) + 1]
tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
m = s.model
for bid, obj in m.bodies().items():
    r = m.board(obj)
    say(bid[:4], type(obj).__name__, r.kind, r.is_station, getattr(obj, "Name", ""), r.definition.Name if r.definition else None,
        r.world_placement)
os._exit(0)
