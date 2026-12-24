"""Build replay fixtures from the mismatch log: for each logged move, the model's ops before it (its path in the
journal's history tree) and the move itself, with the board and FreeCAD's bounds then. Reads the models only. H817.

  python3 probes/H817-read-faults/fixtures.py > scratch/h817/fixtures.json"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
from journal_file import _nodes, read_journal

LOG = os.path.expanduser("~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl")
out = []
for i, line in enumerate(open(LOG), 1):
    r = json.loads(line)
    kind, oid = (r.get("action") or {}).get("kind"), (r.get("action") or {}).get("id")
    if kind != "move":
        continue
    j = read_journal(r["model"])
    _, nodes = _nodes(j.get("tree") or {}, j.get("ops", []))
    key = next((k for k, n in nodes.items() if n["op"] and n["op"].get("id") == oid), None)
    if key is None:
        out.append({"row": i, "missing": True})
        continue
    chain, at = [], nodes[key]["parent"]
    while at:
        chain.append(nodes[at]["op"])
        at = nodes[at]["parent"]
    out.append({"row": i, "op": nodes[key]["op"], "before": chain[::-1], "board": r["board"],
                "freecad": r["freecad"]["bounds_mm"], "predicted": r["predicted"]["bounds_mm"],
                "floor": j.get("floor", 0)})
json.dump(out, sys.stdout)
