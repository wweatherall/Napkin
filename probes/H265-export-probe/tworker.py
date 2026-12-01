"""Instrumented worker for H262: the real serve loop, with timers wrapped round the parts of a sync.
Run by freecadcmd with SERVE_PORT=0 SERVE_PORT_FILE, PROBE_REPO, PROBE_LOG (jsonl, one record per sync reply)."""
import json, os, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["PROBE_REPO"] + "/worker")
import serve, session, model, plane_fit  # noqa
import materials as wood

T = {}
STACK = []
LOG = open(os.environ["PROBE_LOG"], "a")
pc = time.perf_counter
OFF = os.environ.get("PROBE_OFF") == "1"      # 1: no inner timers (overhead check)


def add(k, dt):
    T[k] = T.get(k, 0.0) + dt * 1000


def timed(name, fn, phase_root=False, count=False):
    if OFF and not phase_root:
        return fn

    def w(*a, **kw):
        if STACK and not phase_root and STACK[-1] != "__phase__":
            return fn(*a, **kw)            # nested inside another timed call: the outer one counts it
        key = (STACK[-2] + "." if len(STACK) >= 2 and STACK[-1] == "__phase__" else "") + name
        STACK.append(name)
        if phase_root:
            STACK.append("__phase__")
        t0 = pc()
        try:
            return fn(*a, **kw)
        finally:
            add(key, pc() - t0)
            if count:
                T["n." + key] = T.get("n." + key, 0) + 1
            if phase_root:
                STACK.pop()
            STACK.pop()
    return w


S = session.Session
M = model.Model

# ---- PROBE_FIX=1: the two candidate fixes, as they'd look in export (scratch only, not app code) ----
if os.environ.get("PROBE_FIX") == "1":
    from export import shape_key as _sk
    _snap = plane_fit.snapshot
    _SNAP = {}

    def cached_snapshot(board):
        dfn, _ = plane_fit._def(board)
        tip = getattr(dfn, "Tip", None)
        key = (_sk(board), board.Label, getattr(tip, "Name", None), getattr(tip, "SSReverse", None),
               getattr(tip, "SSAxis", None), getattr(tip, "SSFitResult", None), hasattr(tip, "SSStock"))
        hit = _SNAP.get(board.Name)
        if hit and hit[0] == key:
            return hit[1]
        out = _snap(board)
        _SNAP[board.Name] = (key, out)
        return out
    session.stock_snapshot = cached_snapshot

    _arrays_of = M.arrays_of
    IDX = {}

    def indexed_arrays_of(self, obj):
        if not IDX.get("on"):
            return _arrays_of(self, obj)
        if "by" not in IDX:
            by = {}
            for a in self.doc.Objects:
                if getattr(a, "SSRole", "") == "array":
                    by.setdefault(a.SSSource, []).append(a)
            IDX["by"] = by
        name = getattr(obj, "SSArray", "")
        src = self.doc.getObject(name).SSSource if name else getattr(obj, "BodyId", None)
        return list(IDX["by"].get(src, []))
    M.arrays_of = indexed_arrays_of
    _export = S.export

    def export_with_index(self, *a, **kw):
        IDX.clear(); IDX["on"] = True
        try:
            return _export(self, *a, **kw)
        finally:
            IDX.clear()
    S.export = export_with_index

S.sync = timed("sync", S.sync, phase_root=True)
S.export = timed("export", S.export, phase_root=True)
S.status = timed("status", S.status)
M = model.Model
M.apply = timed("apply", M.apply, phase_root=True, count=True)
for n in [n for n in dir(M) if n.startswith("op_")]:
    setattr(M, n, timed("handler", getattr(M, n)))
plane_fit.refit_inputs = timed("refit_inputs", plane_fit.refit_inputs)
plane_fit.refit_changed = timed("refit_changed", plane_fit.refit_changed)
M.show_as_hidden = timed("show_as_hidden", M.show_as_hidden)
if hasattr(session, "canon"): session.canon = timed("canon", session.canon)
session.IdRegistry.accept = timed("ids_accept", session.IdRegistry.accept)
if hasattr(session, "stock_snapshot"): session.stock_snapshot = timed("stock_snapshot", session.stock_snapshot)
if hasattr(session, "board_mesh_file"): session.board_mesh_file = timed("mesh_file", session.board_mesh_file)
if hasattr(session, "shape_key"): session.shape_key = timed("shape_key", session.shape_key)
if hasattr(session, "material_of"): session.material_of = timed("material_of", session.material_of)
if hasattr(session, "component_of"): session.component_of = timed("component_of", session.component_of)
if hasattr(session, "material_color"): session.material_color = timed("material_color", session.material_color)
import inspect
for n in ("bodies", "grain_world", "definition", "assembly_of", "arrays_of", "world_shape", "row_sources", "row_of"):
    if not hasattr(M, n): continue
    w = timed(n, getattr(M, n), count=(n == "world_shape"))
    setattr(M, n, staticmethod(w) if isinstance(inspect.getattr_static(M, n), staticmethod) else w)
if hasattr(session, "cuts_of"):
    session.cuts_of = timed("cuts_of", session.cuts_of)
wood.write_library = timed("materials_json", wood.write_library)

_run_sync = serve.run_sync


def run_sync(s, req):
    T.clear()
    T["load1"] = os.getloadavg()[0]
    t0 = pc()
    r = _run_sync(s, req)
    add("run_sync", pc() - t0)
    T["t_run_sync_done"] = time.time()
    return r


serve.run_sync = run_sync


class J:
    def __getattr__(self, k):
        return getattr(json, k)

    @staticmethod
    def dumps(obj, *a, **kw):
        t0 = pc()
        s = json.dumps(obj, *a, **kw)
        if isinstance(obj, dict) and obj.get("cmd") == "sync":
            add("json_dumps", pc() - t0)
            T["bytes"] = len(s) + 1
            T["wall_ms"] = obj.get("wall_ms")
            T["seq"] = obj.get("seq")
            T["how"] = obj.get("result", {}).get("how")
            T["t_dumps_done"] = time.time()
            LOG.write(json.dumps(T) + "\n")
            LOG.flush()
        return s


serve.json = J()
serve.main()
