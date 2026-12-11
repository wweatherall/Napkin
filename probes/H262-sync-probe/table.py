"""table.py (H464 adds sync ties and grain; H452 adds row_of/row_sources to arrays, and ghosts, ties, level_paths columns; they are 0 in H262's files): medians per op type from res_*.json (client) and worker_*.jsonl (worker), warm-ups (i < 2) dropped."""
import json, statistics as st, sys
def load(tag):
    rows = json.load(open(f"res_{tag}.json"))["rows"]
    w = [json.loads(l) for l in open(f"worker_{tag}.jsonl")]
    w = w[1:]   # the warm sync(BASE)
    w = [x for x in w if True]
    # worker records are in the same order as client rows (plus the hole's setup sync)
    out, wi = [], 0
    for r in rows:
        if r["scen"] == "hole" and r["i"] == 0 and r["phase"] == "do":
            wi += 1   # skip setup sync
        out.append((r, w[wi])); wi += 1
    return out
def med(xs): return round(st.median(xs), 1) if xs else 0.0
tags = sys.argv[1].split(",")
data = [p for t in tags for p in load(t)]
cols = [("rt", lambda r, w: r["rt"]), ("worker", lambda r, w: r["wall_ms"]),
        ("sync", lambda r, w: w.get("sync", 0)),
        ("ids+canon", lambda r, w: w.get("sync.ids_accept", 0) + w.get("sync.canon", 0)),
        ("undo+rc", lambda r, w: w.get("sync", 0) - w.get("sync.ids_accept", 0) - w.get("sync.canon", 0) - w.get("sync.apply", 0) - w.get("sync.show_as_hidden", 0)),
        ("handler", lambda r, w: w.get("apply.handler", 0)),
        ("refit", lambda r, w: w.get("apply.refit_inputs", 0) + w.get("apply.refit_changed", 0)),
        ("rc+check", lambda r, w: w.get("sync.apply", 0) - w.get("apply.handler", 0) - w.get("apply.refit_inputs", 0) - w.get("apply.refit_changed", 0)),
        ("export", lambda r, w: w.get("export", 0)),
        ("stock", lambda r, w: w.get("export.stock_snapshot", 0)),
        ("arrays", lambda r, w: w.get("export.arrays_of", 0) + w.get("export.row_of", 0) + w.get("export.row_sources", 0)),
        ("meshes", lambda r, w: w.get("export.mesh_file", 0)),
        ("entry", lambda r, w: w.get("export.world_shape", 0) + w.get("export.cuts_of", 0)),
        ("ghosts", lambda r, w: w.get("export.ghost_file", 0)),
        ("ties", lambda r, w: w.get("export.ties", 0)),
        ("sync ties", lambda r, w: w.get("sync.ties", 0)),          # H464: inside "undo+rc" too
        ("grain", lambda r, w: w.get("export.grain_world", 0) + w.get("export.grain_key", 0)),
        ("rest", lambda r, w: w.get("export", 0) - sum(w.get("export." + k, 0) for k in ("stock_snapshot", "arrays_of", "row_of", "row_sources", "mesh_file", "world_shape", "cuts_of", "ghost_file", "ties", "grain_world", "grain_key"))),
        ("paths", lambda r, w: w.get("level_paths", 0)),
        ("dumps", lambda r, w: w.get("json_dumps", 0)),
        ("sock+parse", lambda r, w: r["rt"] - r["wall_ms"] - w.get("json_dumps", 0)),
        ]
print("| op | phase | " + " | ".join(c for c, _ in cols) + " |")
print("|---" * (len(cols) + 2) + "|")
order = []
for r, w in data:
    k = (r["scen"], r["phase"])
    if k not in order: order.append(k)
for k in order:
    sel = [(r, w) for r, w in data if (r["scen"], r["phase"]) == k and r["i"] >= 2]
    bad = {b for r, _ in sel for b in r["bad"]}
    print(f"| {k[0]} | {k[1]} | " + " | ".join(str(med([f(r, w) for r, w in sel])) for _, f in cols) + " |" + (f" FAILED {bad}" if bad else ""))
loads = [r["load1"] for r, _ in data]
print("load1 during:", round(min(loads), 1), "-", round(max(loads), 1), " n per cell:", len([1 for r, _ in data if (r["scen"], r["phase"]) == order[1] and r["i"] >= 2]))
