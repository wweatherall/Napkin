import json,glob,statistics as st
def med(xs): return round(st.median(xs),1)
for tag in ("fix","b50","b200"):
    Rs=[json.load(open(f)) for f in sorted(glob.glob(f"res_{tag}_*.json"))]
    if not Rs: continue
    R=Rs[0]; print(f"\n=== {tag}: {len(Rs)} runs, ops {R['ops']}, loads", [round(r['load'][0],2) for r in Rs])
    on=[sum(r["per_op_undo_on_ms"]) for r in Rs]; off=[sum(r["per_op_undo_off_ms"]) for r in Rs]
    print(" build sum per-op on/off", [round(x) for x in on],[round(x) for x in off])
    print(" last20 per-op mean on/off", [round(st.mean(r["per_op_undo_on_ms"][-20:]),1) for r in Rs],[round(st.mean(r["per_op_undo_off_ms"][-20:]),1) for r in Rs])
    print(" capture last20 saveCopy ms",[round(st.mean(r["capture_savecopy_ms"][-20:]),1) for r in Rs], "bytes", R["capture_savecopy_bytes"][-1])
    print(" held",[ (r["held_copies"], round(r["held_bytes"]/1e6,1), r["rss_mb_after_off_build_with_copies"]) for r in Rs])
    for k in R["capture"]:
        vals=[x[0] for r in Rs for x in r["capture"][k]]; print(f"  cap {k}: med {med(vals)} ms (min {min(vals)}, max {max(vals)}), size {R['capture'][k][0][1]}")
    print("  copyObject fid:", R["copyObject_fidelity"][:3])
    for k in R["take_back"]:
        vals=[x["ms"] for r in Rs for x in r["take_back"][k] if "ms" in x and "failed" not in x]
        fails=[x.get("failed") for r in Rs for x in r["take_back"][k] if "failed" in x]
        vis=[x.get("show_as_hidden_ms",0) for r in Rs for x in r["take_back"][k]]
        print(f"  back {k}: med {med(vals)} (min {min(vals)} max {max(vals)}) vis {med(vis)} fails {fails[:1]}; fid {[r['fidelity'].get(k,{}).get('doc',[])[:1]+r['fidelity'].get(k,{}).get('model',[])[:1] for r in Rs][0]}")
    for k in R["today"]:
        if "rebuild" in k:
            print(f"  today {k}:", [ (x["how"],x["ms"]) for r in Rs for x in r["today"][k]])
        else:
            u=[x["undo_ms"] for r in Rs for x in r["today"][k]]; a=[x["reapply_ms"] for r in Rs for x in r["today"][k]]
            print(f"  today {k}: undo med {med(u)} ({min(u)}-{max(u)}) {R['today'][k][0]['how']}; reapply med {med(a)}")
    for k in R["keyframes"]:
        t=[x["total_ms"] for r in Rs for x in r["keyframes"][k]]; l=[x["load_ms"] for r in Rs for x in r["keyframes"][k]]; p=[x["replay_ms"] for r in Rs for x in r["keyframes"][k]]
        if t: print(f"  kf {k}: total med {med(t)} ({min(t)}-{max(t)}); load {med(l)} replay {med(p)}")
    print(" undo mem", [r["undo_mem_bytes"] for r in Rs], "rss end", [r["rss_mb_end"] for r in Rs])
