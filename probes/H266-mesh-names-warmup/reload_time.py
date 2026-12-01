"""The worker's side of an outside reload on the 200-board model: whole reload and its export. WORKER=<folder>."""
import os, shutil, sys, tempfile, time
root = os.getcwd(); here = os.path.join(root, "scratch", "frame_probe")
sys.path.insert(0, os.environ["WORKER"]); sys.dont_write_bytecode = True
import FreeCAD as App
import session as S
tmp = tempfile.mkdtemp(dir=here)
path = os.path.join(tmp, "m.FCStd"); shutil.copy(os.path.join(here, "source.FCStd"), path)
out = os.path.join(tmp, "out")
s = S.Session(path); s.export(out)
spent = []
real = S.Session.export
def timed(self, *a, **k):
    t = time.perf_counter(); r = real(self, *a, **k); spent.append(time.perf_counter() - t); return r
S.Session.export = timed
for n in range(4):
    copy = os.path.join(tmp, f"edit{n}.FCStd"); shutil.copy(path, copy)
    d = App.openDocument(copy)
    pad = [o for o in d.Objects if hasattr(o, "LengthFwd")][0]; pad.LengthFwd = float(pad.LengthFwd) + 3.0
    d.recompute(); d.save(); App.closeDocument(d.Name)
    os.replace(copy, path)
    t = time.perf_counter(); r = s.reload_outside(out); t = time.perf_counter() - t
    print(f"RELOAD {os.path.basename(os.environ['WORKER'])} #{n}: whole {t*1000:.0f} ms, export {spent[-1]*1000:.0f} ms, changed {len(r['changed'])}, mesh files {len(os.listdir(os.path.join(out, 'meshes')))}", flush=True)
shutil.rmtree(tmp)
