#!/usr/bin/env python3
"""compare.py <old.jsonl> <new.jsonl>: what thickness.py found with two workers, change by change."""
import json
import sys

old, new = ([json.loads(line) for line in open(p)] for p in sys.argv[1:3])
assert [r["what"] for r in old] == [r["what"] for r in new], "not the same changes"
total, different = [0, 0, 0, 0], 0
for a, b in zip(old, new):
    diffs = [f"{n}.{k}: {a['objects'].get(n, {}).get(k)} -> {b['objects'].get(n, {}).get(k)}"
             for n in sorted(set(a["objects"]) | set(b["objects"]))
             for k in sorted(set(a["objects"].get(n, {})) | set(b["objects"].get(n, {})))
             if a["objects"].get(n, {}).get(k) != b["objects"].get(n, {}).get(k)]
    if a["status"] != b["status"]:
        diffs.insert(0, f"status: {a['status']} -> {b['status']}")
    different += bool(diffs)
    if "undone" not in a["what"] and a["what"] != "made":
        total = [t + v for t, v in zip(total, (a["cpu"], b["cpu"], a["builds"], b["builds"]))]
        if diffs or "-v" in sys.argv:
            print(f"{a['what']:28} {a['cpu']:7.0f} -> {b['cpu']:6.0f} ms  {a['builds']:3} -> {b['builds']:3} steps built  "
                  f"{a['status'][0]}{'  ' + a['status'][1][:90] if a['status'][1] else ''}")
    for d in diffs[:6]:
        print(f"    {a['what']}: {d[:260]}")
print(f"{len(old)} documents, {different} different; the changes: {total[0]:.0f} -> {total[1]:.0f} ms CPU, "
      f"{total[2]} -> {total[3]} steps built")
