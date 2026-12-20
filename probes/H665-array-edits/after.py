"""H665: after a tenon pulled inside rail b5 (on every copy), each later edit William might make; then undo and
save/reopen. Prints which boards each step changed. Run: probes/H665-array-edits/run.sh after.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)

ALL = json.load(open(os.path.expanduser("~/Documents/Napkin/Feedback/2026-12-19 203707/ops.json")))["ops"]
base = ALL[:next(i for i, o in enumerate(ALL) if o["id"].startswith("hd1_")) + 1]
B = {"b5": "b5_d5260be459ccc239557572438020719f", "b7": "b7_a53e0d0e7e54493860430308d73663f6",
     "b8": "b8_461d37d4f05e1775ce9e34e03c8397e4", "b9": "b9_5f15b12fbfdb243f623bd411b4a4cb75",
     "b10": "b10_a67050f42ab0ea9644b9525952538af2"}
NAME = {v: k for k, v in B.items()}
Z = {"b5": 0.0, "b7": -365.76, "b8": -731.52, "b9": -1097.28, "b10": -1463.04}
T = {"b5": "t5", "b7": "t7", "b8": "t8", "b9": "t9", "b10": "t10"}
NAME.update({v: v for v in T.values()})
tenon = [{"corner": [0.0, -101.6], "id": "r90", "plane": {"on": {"body": B["b5"], "normal": [1, 0, 0],
          "point": [787.4, 12.7, 2006.6]}}, "size": [25.4, 101.6], "type": "rect"},
         {"id": "nb90", "type": "new_board", "body": "t5", "distance": 152.4, "support": B["b5"],
          "target": {"rect": "r90"}, "copies": {B[k]: T[k] for k in B if k != "b5"}}]
STEPS = {
    "resize tenon on b5": [{"id": "rs90", "type": "resize_stock", "distance": 25.4,
                            "target": {"face": {"body": "t5", "normal": [1, 0, 0], "point": [939.8, 25.4, 1955.8]}}}],
    "resize tenon on b8 (a copy)": [{"id": "rs90", "type": "resize_stock", "distance": 25.4,
                            "target": {"face": {"body": "t8", "normal": [1, 0, 0], "point": [939.8, 25.4, 1955.8 + Z["b8"]]}}}],
    "cut into rail b9": [{"corner": [0, 0], "id": "r91", "plane": {"on": {"body": B["b9"], "normal": [0, 1, 0],
                          "point": [400, 50.8, 1950 + Z["b9"]]}}, "size": [20, 20], "type": "rect"},
                         {"id": "pp91", "type": "push_pull", "distance": -10, "target": {"rect": "r91"}}],
    "push rail b5's far end (pp3)": [{"distance": 152.4, "id": "pp3", "target": {"face": {"body": B["b5"],
                          "normal": [-1, 0, 0], "point": [127.0, 30.082, 1921.626]}}, "type": "push_pull"}],
    "row of 7 then 4": [{"id": "an1", "type": "array_number", "body": B["b5"], "row": "mv3_03686c27408e80987effe73d16017e5f",
                  "number": 7, "new_ids": ["b40"]}, {"id": "an2", "type": "array_number", "body": B["b5"], "row": "mv3_03686c27408e80987effe73d16017e5f", "number": 4}],
    "row of 7": [{"id": "an1", "type": "array_number", "body": B["b5"], "row": "mv3_03686c27408e80987effe73d16017e5f",
                  "number": 7, "new_ids": ["b40", "b41"]}],
    "tenon tied to another (fit, as nb10)": [{"corner": [0.0, -101.6], "id": "r92", "plane": {"on": {"body": B["b5"],
                          "normal": [1, 0, 0], "point": [787.4, 12.7, 2006.6]}}, "size": [25.4, 101.6], "type": "rect"},
                         {"id": "nb92", "type": "new_board", "body": "u5", "distance": 152.4, "support": B["b5"],
                          "target": {"rect": "r92"}, "copies": {B[k]: "u" + k[1:] for k in B if k != "b5"},
                          "fit": {"face": {"normal": [1, 0, 0], "point": [939.8, 12.7, 1905.0]}, "fit_mode": 0,
                                  "target_body": "t5"}}],
    "outside piece on b8 (A52)": [{"corner": [0.0, -101.6], "id": "r93", "plane": {"on": {"body": B["b8"],
                          "normal": [-1, 0, 0], "point": [127.0, 12.7, 2006.6 + Z["b8"]]}}, "size": [25.4, 101.6], "type": "rect"},
                         {"id": "nb93", "type": "new_board", "body": "o8", "distance": 50, "outside": True,
                          "target": {"rect": "r93"}}],
    "delete rail b8": [{"id": "del90", "type": "delete", "targets": [B["b8"]]}],
    "delete tenon t9": [{"id": "del90", "type": "delete", "targets": ["t9"]}],
    "make b9 unique": [{"id": "mu90", "type": "make_unique", "targets": [B["b9"]]}],
    "mirror tenon across b5's middle (op 28)": [{"group": "a90", "id": "m90", "new_ids": ["t50"],
                          "plane": {"normal": [1, 0, 0], "point": [457.2, 0, 0]}, "targets": ["t5"], "type": "mirror"}],
}


def boxes(s):
    out = {}
    for bid, obj in s.model.bodies().items():
        sh = s.model.world_shape(obj)
        bb = sh.BoundBox
        out[NAME.get(bid, bid[:3] + bid[-5:])] = (round(bb.XMin, 1), round(bb.XMax, 1), round(bb.ZMin, 1), round(bb.ZMax, 1),
                                       round(sh.Volume))
    return out


def sync(s, tmp, ops):
    res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
    return [(o["id"], o.get("message")) for o in res["ops"] if o.get("status") != "ok"]


def diff(a, b):
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            say("   ", k, a.get(k), "->", b.get(k))


tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
sync(s, tmp, base)
b0 = boxes(s)
say("== tenon", sync(s, tmp, base + tenon))
b1 = boxes(s)
diff(b0, b1)
only = os.environ.get("H665_STEP")
for name, ops in STEPS.items():
    if only and only not in name:
        continue
    say("==", name, sync(s, tmp, base + tenon + ops))
    diff(b1, boxes(s))
    errs = sync(s, tmp, base + tenon)
    if boxes(s) != b1 or errs:
        say("   UNDO DIFFERS", errs); diff(b1, boxes(s))
say("== undo the tenon", sync(s, tmp, base))
if boxes(s) != b0:
    say("   UNDO DIFFERS"); diff(b0, boxes(s))
sync(s, tmp, base + tenon)
s.save(tmp)
s.close()
s2 = Session(os.path.join(tmp, "m.FCStd"))
say("== reopened", "same" if boxes(s2) == b1 else "DIFFERS")
if boxes(s2) != b1:
    diff(b1, boxes(s2))
os._exit(0)
