"""What the worker reports in Properties for each board of William's bundle 222837 (H619).
Run: python3 tools/freecad_probe.py probes/H619-pull-links/probe.py"""
import json, os, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "worker"))
from session import Session
from object_properties import inspect

ops = json.load(open(HERE / "bundle_222837_ops.json"))["ops"]
tmp = tempfile.mkdtemp(prefix="h619-")
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
s.sync(ops)
print("STATUS", [(e["id"][:4], e["status"], e.get("error", "")) for e in s.status() if e["status"] != "ok"])
for bid in ("b3_7445c39ce06e3cdc11113d58b224d779", "b4_859bd39270ba0860a5cac089876f7757"):
    snap = inspect(s.model, bid)
    board = snap.get("boards", {}).get(bid, {})
    print("BOARD", bid[:2], {k: board.get(k) for k in ("fitted", "rectangular", "linked_axis", "result", "sizes")})
    print("  DIMS", [(d["label"], d["linked"], d["target_label"], d["target_face"]) for d in snap["summary"].get("dimensions", [])])
    for sec in snap["summary"].get("values", []):
        for f in sec.get("fields", []):
            print("  FIELD", sec.get("key"), f["key"], round(f["value"], 3) if isinstance(f["value"], float) else f["value"],
                  "calc" if f["calculated"] else "", f.get("source", ""), "LINK" if "link" in f else "")
    for o in s.model.body(bid).Group if hasattr(s.model.body(bid), "Group") else []:
        print("  OBJ", o.Name, o.TypeId, {p: str(getattr(o, p)) for p in o.PropertiesList if p.startswith("SS")})
sys.stdout.flush(); os._exit(0)
