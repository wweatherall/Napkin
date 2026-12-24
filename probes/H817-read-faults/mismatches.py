"""Summarise the app's draft mismatch log (user://mismatches.jsonl): one line per row, with the time, commit, action,
board, model, the largest bound difference and which sides moved. H817.

  python3 probes/H817-read-faults/mismatches.py [path]   (default: the app's log)"""
import json
import os
import sys
import time

path = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
    "~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl")
SIDES = ["x-", "y-", "z-", "x+", "y+", "z+"]
for i, line in enumerate(open(path), 1):
    r = json.loads(line)
    when = time.strftime("%m-%d %H:%M", time.localtime(r.get("time", 0)))
    kind = (r.get("action") or {}).get("kind")
    oid = ((r.get("action") or {}).get("id") or "")[:6]
    p = (r.get("predicted") or {}).get("bounds_mm")
    f = (r.get("freecad") or {}).get("bounds_mm")
    if p and f:
        d = [f[k] - p[k] for k in range(6)]
        worst = max(abs(x) for x in d)
        moved = " ".join(f"{SIDES[k]}{d[k]:+.1f}" for k in range(6) if abs(d[k]) > 0.01)
        size = "x".join(f"{f[k + 3] - f[k]:.0f}" for k in range(3))
    else:
        worst, moved, size = 0.0, "; ".join(r.get("differences", [])) or str(r.get("freecad")), ""
    print(f"{i:2} {when} {r.get('app_commit', '')[:8]:9} {kind:10} {oid:6} {r.get('board', '')[:4]:4} "
          f"{os.path.basename(r.get('model', ''))[:28]:28} {worst:7.2f}  {size:14} {moved}")
