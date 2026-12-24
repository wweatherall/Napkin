"""Replay a curve op and the pull of its region (the JSON the quick test saved) in a worker Session; prints each status.
Run: python3 tools/freecad_probe.py probes/H807-periodic-curve/replay_region.py   (reads /tmp/h807_ops.json)"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
from session import Session
ops = json.load(open("/tmp/h807_ops.json"))
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
s.sync([])
r = s.sync(ops)
print("RESULT", [(o.get("type"), st) for o, st in zip(ops, r["statuses"] if isinstance(r, dict) and "statuses" in r else [r])], flush=True)
print("STATUS", [(e["type"] if "type" in e else e.get("id"), e["status"], e.get("message")) for e in s.status()], flush=True)
os._exit(0)
