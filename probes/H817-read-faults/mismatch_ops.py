"""For each mismatch row (user://mismatches.jsonl), the op from the model's journal (or its history tree, if the op
was later undone) and every op naming the board before it: what the board followed when the window drew it. H817.
Reads the models only.

  python3 probes/H817-read-faults/mismatch_ops.py [rows, e.g. 9,14,23]"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
from journal_file import read_journal, tree_ops

LOG = os.path.expanduser("~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl")
want = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 else None
RELS = ("fit", "tape", "to_face", "tie", "assembly", "group", "mirror", "row", "copies", "count", "trim", "cutters",
        "support", "edge_fit", "hole", "through", "attach")


def names(op, bid):
    return bid in json.dumps(op)


for i, line in enumerate(open(LOG), 1):
    if want and i not in want:
        continue
    r = json.loads(line)
    oid, board = (r.get("action") or {}).get("id"), r.get("board", "")
    try:
        j = read_journal(r["model"])
    except Exception as e:
        print(f"--- row {i}: can't read {r['model']}: {e}")
        continue
    ops = list(j.get("ops", []))
    tree = j.get("tree")
    pool = ops + ([o for o in tree_ops(tree) if o not in ops] if tree else [])
    at = next((k for k, o in enumerate(pool) if o.get("id") == oid), None)
    print(f"--- row {i} {(r.get('action') or {}).get('kind')} {oid} board {board} "
          f"({'journal' if at is not None and at < len(ops) else 'tree' if at is not None else 'not found'})")
    if at is None:
        continue
    op = pool[at]
    print("  op:", json.dumps(op)[:600])
    before = pool[:at] if at < len(ops) else ops
    for o in before:
        if names(o, board) and o.get("id") != oid and o.get("type") not in ("hole", "set_board_tip", "rect", "fillet",
                                                                             "chamfer", "paint", "grain") \
                and (o.get("type") not in ("move", "property_edit", "push_pull", "resize_stock") or any(k in o for k in RELS)):
            print("  before:", json.dumps(o)[:300])
