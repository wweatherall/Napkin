"""H665: rebuild bundle 203707 up to an op and print the FreeCAD structure of the array and the pieces.
Run: H665_UPTO=nb9 tools/../probes/H665-array-edits/run.sh structure.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
import FreeCAD as App
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)

ops = json.load(open(os.path.expanduser("~/Documents/Napkin/Feedback/2026-12-19 203707/ops.json")))["ops"]
upto = os.environ.get("H665_UPTO", "nb9")
cut = next(i for i, o in enumerate(ops) if o["id"].split("_")[0] == upto)
ops = ops[:cut + 1]
extra = os.environ.get("H665_EXTRA")
if extra:
    ops += json.loads(extra)
tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
for o in res["ops"]:
    if o.get("status") != "ok": say("OP", o)
doc = s.model.doc
for o in doc.Objects:
    p = o.getParentGeoFeatureGroup()
    extra = {k: getattr(o, k) for k in ("BodyId", "SSRole", "SSArrayKind", "SSMembers", "Occurrences", "Spacing", "Mode", "SSSource") if hasattr(o, k)}
    say(o.Name, o.TypeId, o.Label, "in", p.Name if p else "-", extra)
for b in res["boards"]:
    bb = b.get("bounds") or b.get("bbox")
    say("BOARD", b.get("id", "")[:4], bb)
os._exit(0)
