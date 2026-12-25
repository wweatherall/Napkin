"""A row of N boards trimmed across every end: what `row_trims_kept` costs around each action, and what the action leaves."""
import hashlib, os, sys, time
from contextlib import contextmanager
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.environ.get("TREE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")), "worker"))
import test_load  # noqa: F401
from model import Model
from session import Session

N = int(os.environ.get("N", "40"))


def box(b, x, y, z, w, d, h):
    return [dict(id=f"r_{b}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[w, d]),
            dict(id=f"n_{b}", type="new_board", target=dict(rect=f"r_{b}"), distance=h, body=b)]


ROW = [f"a{i}" for i in range(N)]
SETUP = (box("a0", 100, 0, 0, 300, 50, 20)
         + [dict(id="row", type="move", targets=["a0"], vector=[0, 80, 0], copy=True, count=N - 1, new_ids=ROW[1:])]
         + box("e", 380, -10, -5, 60, 80 * N, 15) + [dict(id="t_e", type="solid", kind="trim", targets=["e", *ROW], cutters=1)]
         + box("k", 1000, 0, 0, 50, 50, 50))
MID = ROW[N // 2]
ACTIONS = {
    "move another board": dict(id="x", type="move", targets=["k"], vector=[10, 0, 0]),
    "make a middle copy unique": dict(id="x", type="make_unique", targets=[MID]),
    "make five unique": dict(id="x", type="make_unique", targets=ROW[1:6]),
    "delete the first": dict(id="x", type="delete", targets=["a0"]),
    "detach a middle copy": dict(id="x", type="detach", targets=[MID]),
}
spent = {"before": 0.0, "after": 0.0, "lists": 0, "in lists": 0.0}
kept, listed, inside = Model.row_trims_kept, Model.bodies, [0]


@contextmanager
def timed(self, op):
    ctx = kept(self, op)
    inside[0] += 1
    t = time.process_time()
    ctx.__enter__()
    spent["before"] += time.process_time() - t
    inside[0] -= 1
    yield
    inside[0] += 1
    t = time.process_time()
    ctx.__exit__(None, None, None)
    spent["after"] += time.process_time() - t
    inside[0] -= 1


def bodies(self):
    if not inside[0]:
        return listed(self)
    t = time.process_time()
    out = listed(self)
    spent["lists"] += 1
    spent["in lists"] += time.process_time() - t
    return out


Model.row_trims_kept, Model.bodies = timed, bodies


def left(s):
    """Everything the action left in the document, in one hash (OutList sorted: FreeCAD's order varies from run to run)."""
    rows = [f"{o.Name}|{o.Label}|{o.TypeId}|{getattr(o, 'SSOp', '')}|{sorted(x.Name for x in o.OutList)}" for o in s.doc.Objects]
    for b, o in sorted(s.model.bodies().items()):
        sh = s.model.world_shape(o)
        bb = sh.BoundBox
        rows.append(f"{b}|{o.Name}|{len(sh.Solids)}|{sh.Volume:.2f}|" + " ".join(f"{v:.3f}" for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)))
    with open(os.environ["OUT"][:-4] + ".rows", "w") as f:
        f.write("\n".join(rows))
    return hashlib.sha1("\n".join(rows).encode()).hexdigest()[:10]


out = open(os.environ["OUT"], "a")       # FreeCAD's progress lines share stdout
for name, action in ACTIONS.items():
    if os.environ.get("ONLY", "") not in name:
        continue
    s = Session("")
    s.sync(SETUP)
    bad = [x for x in s.status() if x["status"] != "ok"]
    spent.update({"before": 0.0, "after": 0.0, "lists": 0, "in lists": 0.0})
    t = time.process_time()
    s.sync(SETUP + [action])
    whole = time.process_time() - t
    st = s.status()[-1]
    print(f"CASE {name}: {st['status']} {st.get('message', '')} left {left(s)}{' setup ' + str(bad) if bad else ''}\n"
          f"TIME action {whole:.2f} s; row_trims_kept {spent['before']:.3f} + {spent['after']:.3f} s; "
          f"{spent['lists']} lists of boards {spent['in lists']:.3f} s", file=out, flush=True)
    s.close()
