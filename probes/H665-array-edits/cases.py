"""H665: each edit kind inside rail b5 (or another member) of 203707's five-rail row: which rails it reaches.
Run: probes/H665-array-edits/run.sh cases.py  (H665_CASE=name to run one)"""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)

ALL = json.load(open(os.path.expanduser("~/Documents/Napkin/Feedback/2026-12-19 203707/ops.json")))["ops"]
base = ALL[:next(i for i, o in enumerate(ALL) if o["id"].startswith("hd1_")) + 1]
B5 = "b5_d5260be459ccc239557572438020719f"
RAILS = {B5: "b5", "b7_a53e0d0e7e54493860430308d73663f6": "b7", "b8_461d37d4f05e1775ce9e34e03c8397e4": "b8",
         "b9_5f15b12fbfdb243f623bd411b4a4cb75": "b9", "b10_a67050f42ab0ea9644b9525952538af2": "b10"}
Z = {"b5": 0.0, "b7": -365.76, "b8": -731.52, "b9": -1097.28, "b10": -1463.04}


def rect(rid, member, x=787.4, n=1.0):
    return {"corner": [0.0, -101.6], "id": rid, "plane": {"on": {"body": member, "normal": [n, 0, 0],
            "point": [x, 12.7, 2006.6 + Z[RAILS[member]]]}}, "size": [25.4, 101.6], "type": "rect"}


def case_ops(name):
    r = rect("r90_x", B5)
    if name == "join":
        return [r, {"id": "pp90_x", "type": "push_pull", "distance": 152.4, "target": {"rect": "r90_x"}}]
    if name == "separate":
        return [r, {"id": "nb90_x", "type": "new_board", "body": "b90_x", "distance": 152.4, "support": B5,
                    "target": {"rect": "r90_x"}}]
    if name == "every":
        return [r, {"id": "nb90_x", "type": "new_board", "body": "b90_x", "distance": 152.4, "support": B5,
                    "target": {"rect": "r90_x"}, "copies": {k: "b9%d_x" % i for i, k in enumerate(RAILS) if k != B5}}]
    if name == "every_on_b8":
        r = rect("r90_x", "b8_461d37d4f05e1775ce9e34e03c8397e4")
        return [r, {"id": "nb90_x", "type": "new_board", "body": "b90_x", "distance": 152.4,
                    "support": "b8_461d37d4f05e1775ce9e34e03c8397e4", "target": {"rect": "r90_x"}, "copies": {}}]
    if name == "unique_b9_no_tenon":
        return [{"id": "mu90_x", "type": "make_unique", "targets": ["b9_5f15b12fbfdb243f623bd411b4a4cb75"]}]
    if name == "share":
        return [r, {"id": "nb90_x", "type": "new_board", "body": "b90_x", "distance": 152.4, 
                    "group": "a90_x", "share_piece": True, "target": {"rect": "r90_x"}}]
    if name == "cut":
        return [r, {"id": "pp90_x", "type": "push_pull", "distance": -20, "target": {"rect": "r90_x"}}]
    if name == "join_on_b8":
        r = rect("r90_x", "b8_461d37d4f05e1775ce9e34e03c8397e4")
        return [r, {"id": "pp90_x", "type": "push_pull", "distance": 152.4, "target": {"rect": "r90_x"}}]
    raise KeyError(name)


def boxes(s):
    m = s.model
    out = {}
    for bid, obj in m.bodies().items():
        sh = m.world_shape(obj)
        bb = sh.BoundBox
        out[bid] = (round(bb.XMin, 1), round(bb.XMax, 1), round(bb.ZMin, 1), round(bb.ZMax, 1), round(sh.Volume))
    return out


for name in os.environ.get("H665_CASE", "join,separate,cut,join_on_b8").split(","):
    tmp = tempfile.mkdtemp()
    s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
    res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": base}, "outdir": tmp, "drawing": False, "name": "h665"})
    before = boxes(s)
    ops = base + case_ops(name)
    res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
    bad = [o for o in res["ops"] if o.get("status") != "ok"]
    after = boxes(s)
    say(f"== {name}", "errors:", bad)
    for bid, b in after.items():
        if before.get(bid) != b:
            say("  ", RAILS.get(bid, bid[:6]), before.get(bid), "->", b)
    s.close()
os._exit(0)
