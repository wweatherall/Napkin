"""H262: inside one process, where export's per-board time goes (cProfile + micro timings). freecadcmd, PROBE_REPO."""
import cProfile, io, json, os, pstats, shutil, sys, time
sys.dont_write_bytecode = True
R = os.environ["PROBE_REPO"]
sys.path.insert(0, R + "/worker")
import test_load  # noqa
import FreeCAD as App
from session import Session
import plane_fit
H = os.path.dirname(os.path.abspath(__file__))
work = os.path.join(H, "run_prof"); shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
shutil.copy(os.path.join(H, "source200.FCStd"), work + "/m.FCStd")
s = Session(work + "/m.FCStd")
out = work + "/out"
s.export(out, write_boards=False)
pc = time.perf_counter
m = s.model
bodies = m.bodies()
print("PROF objects", len(s.doc.Objects), "bodies", len(bodies), "load", os.getloadavg()[0])
t = pc(); [s.doc.Objects for _ in range(20)]; print("PROF doc.Objects list ms", (pc() - t) * 50)
t = pc(); [getattr(o, "SSRole", "") for o in s.doc.Objects]; print("PROF one SSRole scan ms", (pc() - t) * 1000)
# per kind of board: stock_snapshot cost
kinds = {}
for bid, obj in bodies.items():
    t = pc(); snap = plane_fit.snapshot(obj); dt = (pc() - t) * 1000
    k = (obj.TypeId, (snap or {}).get("rectangular"), len(getattr(m.definition(obj), "Group", [])))
    a = kinds.setdefault(str(k), [0, 0.0]); a[0] += 1; a[1] += dt
for k, (n, ms) in sorted(kinds.items(), key=lambda x: -x[1][1]):
    print(f"PROF snapshot {k}: n={n} total={ms:.1f} ms each={ms/n:.2f}")
if 0:
  pr = cProfile.Profile(); pr.enable()
  for _ in range(3):
    s.export(out, write_boards=False)
  pr.disable()
  st = io.StringIO(); pstats.Stats(pr, stream=st).sort_stats("cumulative").print_stats(35); print(st.getvalue())
  st = io.StringIO(); pstats.Stats(pr, stream=st).sort_stats("tottime").print_stats(20); print(st.getvalue())
# FreeCAD-side alternatives (H262)
t = pc(); arr_py = [a for a in s.doc.Objects if getattr(a, "SSRole", "") == "array"]; d1 = (pc() - t) * 1000
t = pc(); arr_fc = [a for a in s.doc.findObjects(Type="App::Placement") if getattr(a, "SSRole", "") == "array"]; d2 = (pc() - t) * 1000
print("PROF arrays scan py", round(d1, 2), "ms n", len(arr_py), "| findObjects(Type=App::Placement)", round(d2, 2), "ms n", len(arr_fc))
t = pc(); s.doc.recompute(); print("PROF clean recompute ms", round((pc() - t) * 1000, 2))
t = pc(); bad = [o for o in s.doc.Objects if "Invalid" in o.State or "Error" in o.State]; print("PROF State scan ms", round((pc() - t) * 1000, 2))
import plane_fit as pf
t = pc(); pf.refit_inputs(m); print("PROF refit_inputs ms", round((pc() - t) * 1000, 2))
