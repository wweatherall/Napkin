"""Replay a feedback bundle's ops.json op by op and print every board's volume and bounding box after each.
Run: freecadcmd probes/H510-fit-vanish/replay.py -- "<ops.json>"   (BUNDLE_OPS env var also works)"""
import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from session import Session

path = os.environ.get("BUNDLE_OPS") or sys.argv[-1]
ops = json.load(open(path)); ops = ops["ops"] if isinstance(ops, dict) else ops
session = Session(str(Path(tempfile.mkdtemp()) / "m.FCStd"), fresh=True)

def boards():
    out = {}
    for o in session.model.doc.Objects:
        if o.TypeId == "PartDesign::Body":
            s = o.Shape
            out[o.Label] = (round(s.Volume), [round(v) for v in (s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax)] if not s.isNull() else None)
    return out

for i in range(1, len(ops) + 1):
    r = session.sync(ops[:i])
    st = session.applied[-1]["status"], session.applied[-1].get("error") or session.applied[-1].get("message")
    if i >= len(ops) - 2:
        print(i, ops[i-1]["type"], str(st)[:200], boards(), flush=True)

b3 = [o for o in session.model.doc.Objects if o.TypeId == "PartDesign::Body" and o.Label == "Board 3"][0]
print("TIP", b3.Tip.Name, b3.Tip.Label, "placement", b3.Placement, flush=True)
for f in b3.Group:
    sh = getattr(f, "Shape", None)
    print("FEAT", f.Name, f.TypeId, f.State, None if sh is None or sh.isNull() else round(sh.Volume),
          {p: str(getattr(f, p))[:80] for p in f.PropertiesList if p.startswith("SS") or p in ("Length", "Type", "Reversed", "Midplane", "Offset")}, flush=True)
for f in b3.Group:
    if f.TypeId.startswith("PartDesign::") and hasattr(f, "BaseFeature"):
        print("BASE", f.Name, "->", f.BaseFeature.Name if f.BaseFeature else None, flush=True)
