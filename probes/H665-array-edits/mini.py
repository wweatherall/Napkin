"""H665: the scenario's small model (two posts, a rail attached to one and fitted to the other, a row of 3)."""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)
ops = [
    {"id": "pe_ra", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [5000, 5000, 0]}, "size": [50, 50]},
    {"id": "pe_a", "type": "new_board", "target": {"rect": "pe_ra"}, "distance": 900, "body": "pe_postA"},
    {"id": "pe_rb", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [5500, 5000, 0]}, "size": [50, 50]},
    {"id": "pe_b", "type": "new_board", "target": {"rect": "pe_rb"}, "distance": 900, "body": "pe_postB"},
    {"id": "pe_rr", "type": "rect", "corner": [0, -150], "size": [50, 150],
     "plane": {"on": {"body": "pe_postA", "normal": [1, 0, 0], "point": [5050, 5000, 900]}}},
    {"id": "pe_rail", "type": "new_board", "target": {"rect": "pe_rr"}, "distance": 300, "body": "pe_rail0",
     "support": "pe_postA", "fit": {"target_body": "pe_postB", "face": {"normal": [-1, 0, 0], "point": [5500, 5000, 900]},
                                     "fit_mode": 0}},
    {"id": "pe_row", "type": "move", "targets": ["pe_rail0"], "vector": [0, 0, -600], "copy": True, "count": 3,
     "divide": True, "new_ids": ["pe_rail1", "pe_rail2", "pe_rail3"]},
]
tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
say([(o["id"], o.get("message")) for o in res["ops"] if o.get("status") != "ok"])
for bid, obj in s.model.bodies().items():
    bb = s.model.world_shape(obj).BoundBox
    say(bid, s.model.board(obj).kind, [round(v, 1) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)])
os._exit(0)
