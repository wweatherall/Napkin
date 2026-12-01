"""H254 snapshot probe (T204). Run with freecadcmd and isolated -u/-s; env PROBE_UNITS=1|10|40, PROBE_OUT=<json>.

One unit is the scenario fixture (5 boards: a pin-hole array, a mirror, a linked copy, a through hole, a material),
shifted 700 mm along X per unit, plus one hide op per unit so Visibility matters.
"""
import json, os, resource, shutil, sys, tempfile, time, zipfile
HERE = os.environ["PROBE_REPO"] + "/worker"
sys.path.insert(0, HERE)
import test_load  # noqa: F401  (test runtime)
import FreeCAD as App
from session import Session, no_backups, canon
from model import Model

UNITS = int(os.environ.get("PROBE_UNITS", "1"))
OUT = os.environ["PROBE_OUT"]
WORK = tempfile.mkdtemp(prefix="h254-", dir=os.environ["PROBE_SCRATCH"])
FIX = json.load(open(os.environ["PROBE_REPO"] + "/tests/scenario_fixture.json"))["ops"]
R = {"units": UNITS, "load": os.getloadavg()}


def unit_ops(i):
    dx = 700.0 * i
    sfx = "" if i == 0 else f"_{i}"
    ren = lambda s: s + sfx  # noqa: E731
    out = []
    for op in json.loads(json.dumps(FIX)):
        op["id"] = ren(op["id"])
        for k in ("body",):
            if k in op:
                op[k] = ren(op[k])
        if "target" in op and "rect" in op["target"]:
            op["target"]["rect"] = ren(op["target"]["rect"])
        if "targets" in op:
            op["targets"] = [ren(t) for t in op["targets"]]
        if "new_ids" in op:
            op["new_ids"] = [ren(t) for t in op["new_ids"]]
        if "group" in op:
            op["group"] = ren(op["group"])
        if "cut" in op:
            op["cut"] = {"body": ren(op["cut"]["body"]), "op": ren(op["cut"]["op"])}
        pl = op.get("plane")
        if pl:
            if "origin" in pl:
                pl["origin"][0] += dx
            if "on" in pl:
                pl["on"]["body"] = ren(pl["on"]["body"])
                pl["on"]["point"][0] += dx
            if "point" in pl:
                pl["point"][0] += dx
        out.append(op)
    out.append({"id": ren("hide_shelf2"), "type": "hide", "targets": [ren("shelf2")], "hidden": True})
    return out


OPS = [op for i in range(UNITS) for op in unit_ops(i)]
R["ops"] = len(OPS)


def ms(t0):
    return round((time.perf_counter() - t0) * 1000, 2)


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6   # macOS: bytes


# ---------- signatures: what Napkin relies on ----------
def doc_sig(doc):
    objs = {}
    for o in doc.Objects:
        d = {"type": o.TypeId, "label": o.Label, "vis": bool(getattr(o, "Visibility", True))}
        for p in o.PropertiesList:
            if p.startswith("SS") or p in ("BodyId", "RectId", "AssemblyId"):
                d[p] = str(getattr(o, p))
        d["expr"] = sorted((str(a), str(b)) for a, b in getattr(o, "ExpressionEngine", []))
        for p in ("Tip", "LinkedObject", "Source", "Base", "Tool"):
            v = getattr(o, p, None) if p in o.PropertiesList else None
            if v is not None:
                d[p] = v.Name if hasattr(v, "Name") else str(v)
        if "ShapeMaterial" in o.PropertiesList:
            try:
                d["mat"] = o.ShapeMaterial.Name
            except Exception:
                d["mat"] = "?"
        if "Placement" in o.PropertiesList:
            d["pl"] = [round(v, 6) for v in (*o.Placement.Base, *o.Placement.Rotation.Q)]
        objs[o.Name] = d
    return objs


def model_sig(doc, outdir):
    m = Model(doc)
    from export import _ENTRY_CACHE
    _ENTRY_CACHE.clear()
    s = Session.__new__(Session)
    s.model, s.doc = m, doc
    shutil.rmtree(outdir, ignore_errors=True)
    s.export(outdir)
    bodies = json.load(open(os.path.join(outdir, "bodies.json")))
    for b in bodies:
        b.pop("mesh", None)
    marks = Session.board_marks(s)
    return {"bodies": sorted(json.dumps(b, sort_keys=True) for b in bodies),
            "marks": {k: list(map(str, v)) for k, v in marks.items()}}


def diff(a, b):
    """Short differences: object or board names and the fields that differ."""
    if a == b:
        return []
    out = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x == y:
            continue
        if k == "bodies":
            xa = {json.loads(e)["id"]: json.loads(e) for e in x or []}
            ya = {json.loads(e)["id"]: json.loads(e) for e in y or []}
            for bid in sorted(set(xa) | set(ya)):
                if xa.get(bid) != ya.get(bid):
                    fx, fy = xa.get(bid) or {}, ya.get(bid) or {}
                    out.append(f"board {bid}: " + ",".join(f for f in sorted(set(fx) | set(fy)) if fx.get(f) != fy.get(f)))
        elif isinstance(x, dict) and isinstance(y, dict):
            out.append(f"{k}: " + ",".join(f"{f}={x.get(f)!s:.40}->{y.get(f)!s:.40}" for f in sorted(set(x) | set(y)) if x.get(f) != y.get(f)))
        else:
            out.append(f"{k}: {x!s:.60} -> {y!s:.60}")
    return out[:12] + ([f"... {len(out) - 12} more"] if len(out) > 12 else [])


# ---------- capture methods ----------
def cap_savecopy(doc, path, level=None):
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    old = prefs.GetInt("CompressionLevel", 3)
    if level is not None:
        prefs.SetInt("CompressionLevel", level)
    try:
        with no_backups():
            doc.saveCopy(path)
    finally:
        prefs.SetInt("CompressionLevel", old)
    with open(path, "rb") as f:
        return f.read()


def restore_open(data, recompute):
    fd, p = tempfile.mkstemp(suffix=".FCStd", dir=WORK)
    os.write(fd, data); os.close(fd)
    if recompute:
        doc, model, _ = Session._open_document(p)
    else:
        doc = App.openDocument(p)
        doc.UndoMode = 1
    return doc


def restore_content(data):
    doc = App.newDocument("Restored")
    doc.restoreContent(data)
    return doc


# ---------- build ----------
def build(undo_mode, capture_every=False):
    path = os.path.join(WORK, f"m{undo_mode}.FCStd")
    s = Session(path, fresh=True)
    s.doc.UndoMode = undo_mode
    per_op, caps, dumps = [], [], []
    t_all = time.perf_counter()
    for i in range(len(OPS)):
        t0 = time.perf_counter()
        s.sync(OPS[:i + 1])
        per_op.append(ms(t0))
        assert s.applied[-1]["status"] == "ok", s.applied[-1]
        if capture_every:
            t0 = time.perf_counter()
            b = cap_savecopy(s.doc, os.path.join(WORK, "cap.FCStd"))
            caps.append((ms(t0), len(b), b, [dict(e) for e in s.applied]))
            t0 = time.perf_counter()
            d = bytes(s.doc.dumpContent(0))
            dumps.append((ms(t0), len(d)))
            if len(caps) > 100:          # hold the last 100 copies only
                caps[-101] = caps[-101][:2] + (None, None)
    return s, ms(t_all), per_op, caps, dumps


_w = Session(os.path.join(WORK, "warm.FCStd"), fresh=True)     # warm up: imports, material cards
_w.sync(unit_ops(0)); App.closeDocument(_w.doc.Name)
rss0 = rss_mb()
s_off, t_off, per_off, caps, dumps = build(0, capture_every=True)
R["build_undo_off_ms"] = t_off
R["per_op_undo_off_ms"] = per_off
R["capture_savecopy_ms"] = [c[0] for c in caps]
R["capture_savecopy_bytes"] = [c[1] for c in caps]
R["dump0_ms"] = [d[0] for d in dumps]
R["dump0_bytes"] = [d[1] for d in dumps]
held = [c[2] for c in caps if c[2] is not None]
R["held_copies"] = len(held)
R["held_bytes"] = sum(len(b) for b in held)
R["rss_mb_after_off_build_with_copies"] = round(rss_mb() - rss0, 1)
App.closeDocument(s_off.doc.Name)

s, t_on, per_on, _, _ = build(1)
R["build_undo_on_ms"] = t_on
R["per_op_undo_on_ms"] = per_on
R["undo_mem_bytes"] = s.doc.UndoRedoMemSize
doc = s.doc
REF_DOC = doc_sig(doc)
REF_MODEL = model_sig(doc, os.path.join(WORK, "ref_out"))

# ---------- 1. capture methods on the final model, 3 times each ----------
cap = {}
for name, fn in [
    ("saveCopy (level 3, today)", lambda: cap_savecopy(doc, os.path.join(WORK, "c.FCStd"))),
    ("saveCopy (level 0)", lambda: cap_savecopy(doc, os.path.join(WORK, "c0.FCStd"), 0)),
    ("saveCopy (level 1)", lambda: cap_savecopy(doc, os.path.join(WORK, "c1.FCStd"), 1)),
    ("dumpContent(0)", lambda: bytes(doc.dumpContent(0))),
    ("dumpContent(3)", lambda: bytes(doc.dumpContent(3))),
]:
    runs = []
    for _ in range(3):
        t0 = time.perf_counter(); b = fn(); runs.append((ms(t0), len(b)))
    cap[name] = runs
    if name.startswith("saveCopy (level 3"):
        BYTES_SC = b
    if name == "saveCopy (level 0)":
        BYTES_SC0 = b
    if name == "dumpContent(0)":
        BYTES_DUMP = b
# copying objects into another open document
runs = []
for _ in range(3):
    d2 = App.newDocument("CopyInto")
    t0 = time.perf_counter()
    try:
        d2.copyObject(doc.Objects, True)
        d2.recompute()
        runs.append((ms(t0), len(d2.Objects)))
        try:
            REF_COPYOBJ = diff(REF_MODEL, model_sig(d2, os.path.join(WORK, "co_out")))
        except Exception as e:
            REF_COPYOBJ = [f"model_sig failed: {e}"]
    except Exception as e:
        runs.append((ms(t0), f"failed: {e}"))
        REF_COPYOBJ = ["copy failed"]
    App.closeDocument(d2.Name)
cap["copyObject into another document (+recompute)"] = runs
R["capture"] = cap
R["copyObject_fidelity"] = REF_COPYOBJ
App.setActiveDocument(doc.Name)

# ---------- 2. taking it back ----------
back = {}
fid = {}
for name, fn in [
    ("openDocument, no recompute (saveCopy lvl 3)", lambda: restore_open(BYTES_SC, False)),
    ("openDocument, no recompute (saveCopy lvl 0)", lambda: restore_open(BYTES_SC0, False)),
    ("openDocument + recompute (today's _open_document)", lambda: restore_open(BYTES_SC, True)),
    ("newDocument + restoreContent(dump)", lambda: restore_content(BYTES_DUMP)),
]:
    runs = []
    for k in range(3):
        t0 = time.perf_counter()
        try:
            d2 = fn()
            t = ms(t0)
            t1 = time.perf_counter(); Model(d2).show_as_hidden(); t_vis = ms(t1)
            runs.append({"ms": t, "show_as_hidden_ms": t_vis})
            if k == 0:
                fid[name] = {"doc": diff(REF_DOC, doc_sig(d2)),
                             "model": diff(REF_MODEL, model_sig(d2, os.path.join(WORK, "b_out")))}
            App.closeDocument(d2.Name)
        except Exception as e:
            runs.append({"ms": ms(t0), "failed": f"{type(e).__name__}: {e}"})
        App.setActiveDocument(doc.Name)
    back[name] = runs
R["take_back"] = back
R["fidelity"] = fid

# today: undo of 1, 5, 20 ops, then the rebuild past 20
today = {}
for n in (1, 5, 20):
    runs = []
    for _ in range(3):
        how, t_undo = s.sync(OPS[:-n])
        how2, t_redo = s.sync(OPS)
        runs.append({"undo_ms": t_undo, "how": how, "reapply_ms": t_redo})
    today[f"undo {n}"] = runs
runs = []
for _ in range(1):            # rebuild from empty: once (the 200 model takes long)
    how, t = s.sync(OPS[:-21])
    runs.append({"ms": t, "how": how})
    how, t2 = s.sync(OPS)
    runs[-1]["reapply_21_ms"] = t2
today["undo 21 (rebuild)"] = runs
R["today"] = today
doc = s.doc
App.setActiveDocument(doc.Name)

# ---------- 3. sync with undo off vs on: per op from the two builds (above) ----------
# ---------- 5. keyframes: restore the copy K-1 ops back, then replay K-1 ops ----------
kf = {}
n = len(OPS)
for K in (1, 5, 10, 20):
    if n - K < 0 or K > len(caps):
        continue
    runs = []
    for _ in range(3):
        idx = n - K            # copy taken after op idx (1-based) -> caps[idx-1]; undo 1 means target n-1 ops
        tgt = n - 1
        c = caps[idx - 1] if idx >= 1 else None
        if c is None or c[2] is None:
            break
        t0 = time.perf_counter()
        d2 = restore_open(c[2], False)
        t_load = ms(t0)
        s2 = Session.__new__(Session)
        s2.__dict__.update(vars(s))
        s2.doc, s2.model = d2, Model(d2)
        s2.applied = [dict(e) for e in c[3]]
        s2.undo_floor = s2.session_base = len(s2.applied)
        t1 = time.perf_counter()
        for i in range(len(s2.applied), tgt):
            s2.sync(OPS[:i + 1])
        t_replay = ms(t1)
        t2 = time.perf_counter(); s2.model.show_as_hidden(); t_vis = ms(t2)
        ok = diff(REF_MODEL, REF_MODEL) == []
        runs.append({"load_ms": t_load, "replay_ms": t_replay, "replayed": tgt - idx, "vis_ms": t_vis,
                     "total_ms": round(t_load + t_replay + t_vis, 2)})
        App.closeDocument(d2.Name)
        App.setActiveDocument(doc.Name)
    kf[f"K={K}"] = runs
R["keyframes"] = kf
R["rss_mb_end"] = round(rss_mb() - rss0, 1)
for c in caps:
    pass
json.dump(R, open(OUT, "w"), indent=1)
print("PROBE done", OUT)
shutil.rmtree(WORK, ignore_errors=True)
