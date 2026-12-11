#!/usr/bin/env python3
"""H482: quota (codex-5h) per million tokens across finished Codex jobs, by model; least-squares of quota on uncached/cached/output."""
import json, collections
from codex_tokens import usage_rows
done = [r for r in usage_rows() if r["agent"] == "codex" and r["event"] == "done" and r.get("session_metrics") and r["quota_deltas"]]
by = collections.defaultdict(list)
for r in done: by[r["model"]].append(r)
for m, rs in by.items():
    q = sum(r["quota_deltas"]["codex-5h"] for r in rs) * 100
    inp = sum(r["session_metrics"]["input_tokens"] for r in rs) / 1e6
    unc = sum(r["session_metrics"]["input_tokens"] - r["session_metrics"]["cached_input_tokens"] for r in rs) / 1e6
    out = sum(r["session_metrics"]["output_tokens"] for r in rs) / 1e6
    print(f"{m}: {len(rs)} jobs, {q:.1f}% of 5h window, {inp:.1f}M input ({unc:.2f}M uncached), {out:.2f}M output -> {q/inp:.2f}% per M input, {q/len(rs):.2f}% per job")
try:
    import numpy as np
    rs = by["gpt-6.2-sol"]
    X = np.array([[ (r["session_metrics"]["input_tokens"]-r["session_metrics"]["cached_input_tokens"])/1e6, r["session_metrics"]["cached_input_tokens"]/1e6, r["session_metrics"]["output_tokens"]/1e6] for r in rs])
    y = np.array([r["quota_deltas"]["codex-5h"]*100 for r in rs])
    c, *_ = np.linalg.lstsq(X, y, rcond=None)
    print("fit sol: % per M uncached, per M cached, per M output =", [round(float(x), 3) for x in c], " R2 =", round(1-float(((X@c-y)**2).sum()/((y-y.mean())**2).sum()), 2))
    c1, *_ = np.linalg.lstsq(X[:, 1:2], y, rcond=None); print("cached-only fit:", c1)
except ImportError:
    print("(numpy missing: fit skipped)")
