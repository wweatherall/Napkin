#!/usr/bin/env python3
"""H482: all Codex worker rollouts on disk: steps, first-edit share, what a context cap would save, guardian share, escalations."""
import glob, json, os, re, statistics as st
from codex_tokens import analyse, rollout_for, usage_rows
CAPS = (80_000, 100_000, 120_000)
rows = {}
for r in usage_rows():
    if r["agent"] == "codex" and r["event"] == "take" and r.get("session"): rows[r["session"]] = r["job"]
res = []
for sess, job in rows.items():
    f = rollout_for(sess)
    if not f: continue
    steps, calls, outs, order = analyse(f)
    if len(steps) < 30: continue
    N = len(steps); tot = sum(s["inp"] for s in steps)
    fe = next((i for i, c in enumerate(order) if calls[c][0] == "edit"), None)
    fe_step = next((i for i, s in enumerate(steps) if fe is not None and s["n_calls"] > fe), N - 1)
    pre = sum(s["inp"] for s in steps[:fe_step + 1])
    esc = sum(1 for c in order if "require_escalated" in calls[c][1])
    guard = [g for g in glob.glob(os.path.dirname(f) + "/rollout-*.jsonl") if sess in open(g).readline() and g != f]
    gt = 0
    for g in guard:
        last = 0
        for l in open(g):
            x = json.loads(l)
            if x["type"] == "token_usage_record": last = x["payload"]["thread_token_usage"]["input_tokens"]
        gt += last
    caps = {c: sum(min(s["inp"], c) for s in steps) / tot for c in CAPS}
    res.append(dict(job=job, N=N, tot=tot, fe_step=fe_step + 1, pre=pre / tot, esc=esc, guard=gt / tot, start=steps[0]["inp"], end=steps[-1]["inp"], caps=caps))
    print(f"{job}: {N} steps, {tot/1e6:.1f}M, first edit step {fe_step+1} ({100*pre/tot:.0f}%), escalations {esc}, guardian {100*gt/tot:.1f}% extra, ctx {steps[0]['inp']//1000}k->{steps[-1]['inp']//1000}k, kept with cap " + " ".join(f"{c//1000}k:{100*v:.0f}%" for c, v in caps.items()))
print(f"\n{len(res)} jobs: steps median {st.median(r['N'] for r in res)}, before-first-edit share median {100*st.median(r['pre'] for r in res):.0f}% (max {100*max(r['pre'] for r in res):.0f}%), "
      f"guardian median {100*st.median(r['guard'] for r in res):.1f}%, escalations median {st.median(r['esc'] for r in res)}")
for c in CAPS: print(f"  cap {c//1000}k: total input kept {100*sum(r['caps'][c]*r['tot'] for r in res)/sum(r['tot'] for r in res):.0f}% (before compaction cost)")
