"""table.py: run in the folder with cold*.txt / one*.txt (all.sh's output); medians by eye from the three columns."""
import json,glob,re
for group in ["cold","one"]:
    rows={}; loads=[]
    for n in (1,2,3):
        seen={}
        for l in open(f"{group}{n}.txt"):
            if l.startswith("LOAD"): loads.append(float(l.split("{")[1].split()[0]))
            if "SCRIPT ERROR" in l or "TIMEOUT" in l: print(group,n,l.strip())
            if not l.startswith("FRAME RESULT"): continue
            r=json.loads(l[13:]); s=r["stage"]; seen[s]=seen.get(s,0)+1
            rows.setdefault(f"{s}#{seen[s]}",[]).append(r)
    print("=====",group,"load",min(loads),"-",max(loads))
    for k,rs in rows.items():
        def col(f): return "/".join(str(round(f(r)/1000)) for r in rs)
        def part(w,key): return "/".join(f"{r.get(w,{}).get(key,0)/1000:.1f}" for r in rs)
        print(k,[r["how"][:8] for r in rs][0],"| visual",col(lambda r:r["visual_us"]),"| worst",col(lambda r:r["worst"]["frame"]),"| reply",col(lambda r:r["reply"].get("frame",0)),"| files",[r["reply"].get("mesh_files") for r in rs][0],"bytes",rs[0]["reply"].get("bytes"))
        for w in ("worst","reply"):
            print("    ",w," ".join(f"{x}={part(w,x)}" for x in ("json","handler","mesh","build","attach","draw")))
        # H452: the answered path (document.answered -> main._on_answered -> history.apply_answer -> presenter.show_answer)
        print("     answer path", " ".join(f"{x}={part('reply',x)}" for x in ("a_record","a_answered","a_apply_answer",
              "b_show_answer","prepare","cuts","ghosts_ties","remember","b_reconcile","b_settle","a_level_paths","a_history_changed")))
        print("     input", " ".join(f"{x}={part('input',x)}" for x in ("frame","undo_dispatch","cached_attach","u_oplog","u_send","draw")))
