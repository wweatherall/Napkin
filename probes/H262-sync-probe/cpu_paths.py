"""H478: CPU time (process_time) of level paths and ties after one op, new code vs the full walk it replaces.
freecadcmd -u u.cfg -s s.cfg probes/H262-sync-probe/cpu_paths.py (from the worktree root, source200.FCStd beside it)."""
import os, shutil, sys, time
sys.path.insert(0, os.getcwd() + "/worker"); sys.dont_write_bytecode = True
from session import Session
import naming
shutil.copy("probes/H262-sync-probe/source200.FCStd", "scratch/cpu.FCStd")
s = Session("scratch/cpu.FCStd")
ops = [e["op"] for e in s.applied]
cpu = time.process_time
def timed(fn, n=5):
    t = cpu()
    for _ in range(n):
        r = fn()
    return r, (cpu() - t) / n * 1000
s.sync(ops); s.level_paths()
shelf = [{"id": "x_pt", "type": "set_material", "targets": ["shelf"], "material": "white-oak"}]
push = [{"id": "x_pp", "type": "push_pull", "distance": 5, "target": {"face": {"body": "left", "normal": [-1, 0, 0], "point": [-1, 200, 100]}}}]
for name, extra in (("paint", shelf), ("push", push)):
    for phase, new in (("do", ops + extra), ("undo", ops)):
        t = cpu(); s.sync(new); sync_ms = (cpu() - t) * 1000
        t = cpu(); p = s.level_paths(); lp = (cpu() - t) * 1000
        _, walk = timed(lambda: naming.ModelNames(s.model, s.applied).paths(), 3)
        _, ties = timed(s._collect_ties, 3)
        print(f"CPU {name:6} {phase:4} sync {sync_ms:6.1f}  level_paths {lp:5.1f} (full walk {walk:5.1f})  full ties {ties:4.1f}", flush=True)
