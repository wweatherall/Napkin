"""Which of 200 boards' mesh bytes survive a reopen, an outside change and a rebuild; what hashing and tessellating cost."""
import hashlib, os, shutil, sys, tempfile, time
root = os.getcwd()
sys.path.insert(0, os.path.join(root, "worker")); sys.dont_write_bytecode = True
import FreeCAD as App
import export
from session import Session

def names(s, label):
    out = tempfile.mkdtemp(dir=os.path.join(root, "scratch"))
    t = time.perf_counter()
    r = {b: export.board_mesh_file(b, o, s.model, out) for b, o in s.model.bodies().items()}
    t1 = time.perf_counter() - t
    size = sum(os.path.getsize(os.path.join(out, "meshes", n)) for n in r.values())
    blobs = [open(os.path.join(out, "meshes", n), "rb").read() for n in r.values()]
    t = time.perf_counter()
    for x in blobs: hashlib.sha1(x).hexdigest()
    t2 = time.perf_counter() - t
    t = time.perf_counter()
    for b, o in s.model.bodies().items(): export.board_mesh_file(b, o, s.model, out)
    t3 = time.perf_counter() - t
    hashes = {b: hashlib.sha1(open(os.path.join(out, "meshes", n), "rb").read()).hexdigest() for b, n in r.items()}
    print(f"NAMES {label}: {len(r)} boards, write all {t1*1000:.1f} ms, unchanged again {t3*1000:.1f} ms, {size} bytes, sha1 of all {t2*1000:.2f} ms", flush=True)
    shutil.rmtree(out)
    return r, hashes

def same(a, b, label):
    print(f"NAMES {label}: {sum(a[0][k] == b[0][k] for k in a[0])}/{len(a[0])} names kept, {sum(a[1][k] == b[1].get(k) for k in a[1])}/{len(a[1])} contents the same", flush=True)

work = os.path.join(root, "scratch", "frame_probe", "names.FCStd")
shutil.copy(os.path.join(root, "scratch", "frame_probe", "source.FCStd"), work)
s = Session(work); a = names(s, "first open")
App.closeDocument(s.doc.Name)
s = Session(work); b = names(s, "reopen"); same(a, b, "reopen")
pad = [o for o in s.doc.Objects if hasattr(o, "LengthFwd")][0]
pad.LengthFwd = float(pad.LengthFwd) + 3.0; s.doc.recompute(); c = names(s, "one extrusion changed"); same(b, c, "after change")
s.doc.save(); App.closeDocument(s.doc.Name)
s = Session(work); d = names(s, "reopen of changed"); same(b, d, "first state -> reopened changed")
ops = [e["op"] for e in s.applied]
App.closeDocument(s.doc.Name)
s = Session(None); s.sync(ops); e = names(s, "fresh build"); same(a, e, "first open -> fresh build")
