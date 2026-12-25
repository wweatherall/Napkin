"""H862: what telling which boards a typed size changed costs, on 80 boards (half with a hole and a rounded edge).
Run: freecadcmd with PYTHONPATH=worker (see README.md)."""
import functools, os, sys, tempfile, time
print = functools.partial(print, flush=True)
sys.path.insert(0, os.environ["WORKER"])
import test_load  # noqa: F401
from session import Session
Z = [0, 0, 1]
ops = []
for i in range(80):
    x, b = i * 120, f"b{i}"
    ops += [dict(id=f"r{i}", type="rect", plane=dict(normal=Z, origin=[x, 0, 0]), size=[100, 50]),
            dict(id=f"n{i}", type="new_board", target=dict(rect=f"r{i}"), distance=20, body=b)]
    if i % 2:
        ops.append(dict(id=f"f{i}", type="fillet", radius=3, targets=[dict(body=b, a=[x, 0, 20], b=[x + 100, 0, 20])]))
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
t = time.perf_counter(); s.sync(ops); print("built", round(time.perf_counter() - t, 1), "s", flush=True)
m = s.model
def ms(f, n=5):
    best = 1e9
    for _ in range(n):
        t = time.perf_counter(); f(); best = min(best, time.perf_counter() - t)
    return round(best * 1000, 1)
print("RESULT world_shape", ms(lambda: [m.world_shape(o) for o in m.bodies().values()]))
before, now = m._shown_shapes(), m._shown_shapes()
print("RESULT comparing", ms(lambda: [m._same_shape(before[b], now[b]) for b in now]))
pad = next(o.Name for o in m.body("b0").Group if o.TypeId == "PartDesign::Pad")
n = [0]
def edit():
    n[0] += 1
    s.sync([e["op"] for e in s.applied] + [dict(id=f"e{n[0]}", type="property_edit", body="b0", object=pad, property="Length", value=str(20 + n[0]), mode="value")])
print("RESULT one edit", ms(edit, 3), s.status()[-1])
type(m)._shown_shapes = lambda self: {}      # the same edit without telling the boards apart
print("RESULT one edit, not told apart", ms(edit, 3), len(s.status()[-1]["changed"]), "boards named")
os._exit(0)
