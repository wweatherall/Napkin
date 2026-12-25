"""H848: what a sphere costs and what other actions do to one (run: python3 tools/freecad_probe.py probes/H848-sphere/sphere_probe.py)."""
import os, sys, time, tempfile, resource
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa
from session import Session
from export import _mesh_bytes

def cpu():
    r = resource.getrusage(resource.RUSAGE_SELF); return r.ru_utime + r.ru_stime

tmp = tempfile.mkdtemp(prefix="h848-")
for d in (50.0, 200.0, 1000.0, 3000.0):
    s = Session(os.path.join(tmp, f"s{int(d)}.FCStd"), fresh=True)
    ops = [dict(id="rv1", type="revolve", kind="sphere", center=[0, 0, d / 2], diameter=d, body="b1")]
    t0, c0 = time.time(), cpu()
    s.sync(ops)
    t1, c1 = time.time(), cpu()
    ws = s.model.world_shape(s.model.body("b1"))
    t2 = time.time()
    data = _mesh_bytes(ws)
    t3, c3 = time.time(), cpu()
    v, t = ws.tessellate(0.1)
    print(f"PROBE d={d}: sync {t1-t0:.2f}s (cpu {c1-c0:.2f}) mesh_bytes {t3-t2:.2f}s tris {len(t)} bytes {len(data)} status {s.applied[-1].get('status')}", flush=True)

# other actions on a sphere
s = Session(os.path.join(tmp, "act.FCStd"), fresh=True)
base = [dict(id="r1", type="rect", plane=dict(origin=[-100, -100, 0], normal=[0, 0, 1]), size=[200, 200]),
        dict(id="n1", type="new_board", target=dict(rect="r1"), distance=40, body="brd"),
        dict(id="rv1", type="revolve", kind="sphere", center=[0, 0, 70], diameter=100.0, body="b1")]
s.sync(base)
print("PROBE base", [a.get("status") for a in s.applied], flush=True)
tries = {
  "push top": dict(id="x", type="push_pull", target=dict(face=dict(body="b1", normal=[0, 0, 1], point=[0, 0, 120])), distance=10),
  "push side": dict(id="x", type="push_pull", target=dict(face=dict(body="b1", normal=[0.7071, 0, 0.7071], point=[35.355, 0, 105.355])), distance=10),
  "fillet": dict(id="x", type="fillet", targets=[dict(body="b1", a=[0, 0, 0], b=[0, 0, 100])], radius=2),
  "trim board by sphere": dict(id="x", type="solid", kind="trim", targets=["b1", "brd"]),
  "subtract sphere from board": dict(id="x", type="solid", kind="subtract", targets=["brd", "b1"]),
  "union": dict(id="x", type="solid", kind="union", targets=["brd", "b1"]),
}
for name, op in tries.items():
    s.sync(base + [op])
    a = s.applied[-1]
    print(f"PROBE {name}: {a.get('status')} {a.get('message', '')}", flush=True)
s.sync(base)
