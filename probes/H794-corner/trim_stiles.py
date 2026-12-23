"""Would the first panel row (Board 24 and copies) trim the stiles? Appends such a Trim after chosen ops of bundle 221323 (H794).
BUNDLE=<ops.json> [AT=49,81]"""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import test_load  # noqa: F401
from session import Session
ops = json.load(open(os.environ["BUNDLE"])); ops = ops["ops"] if isinstance(ops, dict) else ops
row = next(o for o in ops if o["id"].startswith("sb5_"))["targets"][:5]   # b24 and its four copies
stiles = [t for t in next(o for o in ops if o["id"].startswith("sb34_"))["targets"] if t.startswith(("b22_", "b5_"))]
s = Session("")
for at in [int(x) for x in os.environ.get("AT", "49,81").split(",")]:
    s.sync(ops[:at])
    m = s.model; have = m.bodies()
    sh = {b.split("_")[0]: m.world_shape(have[b]) for b in row + stiles}
    print("## at", at, "kinds", {b.split("_")[0]: m.board(have[b]).kind for b in row + stiles}, flush=True)
    print("## at", at, "overlaps", {f"{r.split('_')[0]}&{t.split('_')[0]}": round(sh[r.split('_')[0]].common(sh[t.split('_')[0]]).Volume)
                                    for r in row for t in stiles}, flush=True)
    print("## at", at, "boxes", {k: [round(x, 1) for x in (v.BoundBox.XMin, v.BoundBox.ZMin, v.BoundBox.XMax, v.BoundBox.ZMax)] for k, v in sh.items()}, flush=True)
    for order in ("row first", "stile first"):
        targets = row + stiles if order == "row first" else stiles[::-1] + row
        trim = {"id": f"sbX{at}{order[:3]}_x", "type": "solid", "kind": "trim", "follow": True, "inside": False, "targets": targets}
        s.sync(ops[:at] + [trim])
        print("## after op", at, order, [(st["id"][:8], st.get("status"), (st.get("message") or "")[:200]) for st in s.status() if st.get("status") != "ok"], flush=True)
s.close()
