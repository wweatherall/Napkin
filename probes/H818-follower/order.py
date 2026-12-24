"""Can the repairs be done in one pass, the followed one first? Every follower in a model, as (who follows) -> (what),
first board by board, then step by step (a face belongs to the step that made it). Prints loops at each grain.
Run: python3 tools/freecad_probe.py probes/H818-follower/order.py             (the H699 door, trims as the window sends them)
     NAPKIN_BUNDLE="<feedback bundle>" python3 tools/freecad_probe.py ...     (a person's own model, read only)"""
import collections, functools, json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
sys.path.insert(0, os.path.join(os.getcwd(), "probes", "H699-ties"))
import test_load  # noqa: F401
import plane_fit as pf
from common import V, TOL
from feature_stack import board_shape_chain
from session import Session
print = functools.partial(print, flush=True)

bundle = os.environ.get("NAPKIN_BUNDLE")
if bundle:
    ops = json.load(open(os.path.join(bundle, "ops.json")))["ops"]
    COUNT = dict(sb1=8, sb2=1, sb3=5, sb5=5, sb31=5, sb32=5, sb33=5, sb34=5, sb35=5, sb36=5)     # as H784's stub.py: the door's rows
    ops = [dict(o, cutters=COUNT.get(o["id"].split("_")[0], 1)) if o["type"] == "solid" and o["kind"] == "trim" else o for o in ops]
else:
    from door_ops import door_ops
    ops = [dict(o, cutters=1) if o["type"] == "solid" else o for o in door_ops()]
s = Session(os.path.join(tempfile.mkdtemp(), "o.FCStd"), fresh=True)
s.sync(ops)
print(f"{len(ops)} actions, refused:", [(e["id"], e.get("message", "")) for e in s.status() if e["status"] != "ok"][:5])
m, bodies = s.model, s.model.bodies()


def chain(bid):
    d, _ = pf._def(bodies[bid])
    return board_shape_chain(d) if d is not None else []


def maker(bid, point, normal):
    """(board, step number) of the step that made the face in this world plane."""
    fr = pf._target_frame(bodies[bid])
    p, n = fr.pt(point), fr.dir(normal)
    for i, f in enumerate(chain(bid), 1):
        for g in f.Shape.Faces:
            if getattr(g.Surface, "TypeId", "") == "Part::GeomPlane":
                u0, u1, v0, v1 = g.ParameterRange
                if g.normalAt((u0 + u1) / 2, (v0 + v1) / 2).dot(n) > 0.9999 and abs((g.CenterOfMass - p).dot(n)) <= TOL:
                    return bid, i
    return bid, len(chain(bid))


edges, kinds = [], collections.Counter()          # ((board, step), (board, step), kind)
for bid, ts in s._collect_ties().items():
    for t in ts:
        kinds[t["kind"]] += 1
        to = t["target_board"]
        if to not in bodies or to == bid:
            continue
        steps = [f.Name for f in chain(bid)]
        if t["kind"] == "trim":
            link = m.doc.getObject(t["id"].split(":", 2)[2])
            at = next((steps.index(o.Name) + 1 for o in link.InList if o.Name in steps), len(steps) + 1)
            edges.append(((bid, at), (to, max(len(chain(to)), 1)), "trim"))
            continue
        face = t["target_face"]
        at = next((i for i, f in enumerate(chain(bid), 1) if getattr(f, "SSOp", "") and t["id"].endswith(f.SSOp)), 1)
        edges.append(((bid, at), maker(to, V(*face["point"]), V(*face["normal"])), t["kind"]))


def loops(nodes, out):
    """The nodes left when everything that waits for nothing has been done, again and again."""
    left = set(nodes)
    while True:
        ready = {n for n in left if not (out.get(n, set()) & left)}
        if not ready:
            return left
        left -= ready


by_board, by_step, steps = collections.defaultdict(set), collections.defaultdict(set), set()
for bid in bodies:
    n = max(len(chain(bid)), 1)
    steps |= {(bid, i) for i in range(1, n + 2)}
    for i in range(2, n + 2):
        by_step[(bid, i)].add((bid, i - 1))
for a, b, k in edges:
    by_board[a[0]].add(b[0])
    by_step[a].add(b)
stuck, stuck_steps = loops(bodies, by_board), loops(steps, by_step)
print(f"{len(bodies)} boards, followers by kind: {dict(kinds)}")
print(f"board by board: {len(stuck)} boards are in or behind a loop")
print(f"step by step:   {len(stuck_steps)} steps are in or behind a loop", sorted((m.body(b).Label, i) for b, i in stuck_steps)[:6])
made = collections.Counter(b[1] for a, b, k in edges if k != "trim")
print("the followed faces were made by step:", dict(made))
os._exit(0)
