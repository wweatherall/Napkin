"""Find a followed face again: today's four ways and the proposed one ("where did it go?"), on the same real edits.
A stile T (x 0..100, y 0..600, z 0..40); what is followed is its right face, x = 100, looking +x.
Run: python3 tools/freecad_probe.py probes/H818-follower/finders.py"""
import os, sys, json, tempfile
from types import SimpleNamespace as NS
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
sys.path.insert(0, os.path.join(os.getcwd(), "probes", "H818-follower"))
import test_load  # noqa: F401
from common import V, TOL
import plane_fit as pf, later_steps as ls
from session import Session
from went import Before, where_went


def board(bid, x, y, z, w, h, t):
    return [dict(id="r" + bid, type="rect", plane=dict(normal=[0, 0, 1], origin=[x, y, z]), corner=[0, 0], size=[w, h]),
            dict(id="n" + bid, type="new_board", target=dict(rect="r" + bid), distance=t, body=bid)]


def push(oid, bid, n, p, d, kind="resize_stock"):
    return dict(id=oid, type=kind, target=dict(face=dict(body=bid, normal=n, point=p)), distance=d)


X, NX, Z = [1, 0, 0], [-1, 0, 0], [0, 0, 1]
T = board("T", 0, 0, 0, 100, 600, 40)
R = board("R", 100, 200, 0, 400, 100, 40)
FACE = [100, 250, 20]
on_top = lambda oid, x, y, w, h, d: [
    dict(id="r" + oid, type="rect", plane=dict(on=dict(body="T", normal=Z, point=[x, y, 40])), size=[w, h]),
    dict(id=oid, type="push_pull", target=dict(rect="r" + oid), distance=d)]
# name -> (ops before, ops after, where the face is afterwards by the rule: its x, None = gone)
CASES = {
    "T moved 30": ([], [dict(id="m", type="move", targets=["T"], vector=[30, 0, 0])], 130),
    "followed face pushed 20": ([], [push("p", "T", X, FACE, 20)], 120),
    "far face pushed 20": ([], [push("p", "T", NX, [0, 300, 20], 20)], 100),
    "a mortise cut in it": ([], on_top("c", 90, 220, 10, 40, -10), 100),
    "ripped 30 narrower with a cut": ([], on_top("c", 70, 0, 30, 600, -40), None),
    "a rebate: half its thickness cut 30 back": ([], on_top("c", 70, 0, 30, 600, -20), 100),
    "a housing cut in it, taller than the rail's end": ([], on_top("c", 70, 150, 30, 200, -40), 100),
    "the rebate there; T moved 30": (on_top("c", 70, 0, 30, 600, -20),
                                                       [dict(id="m", type="move", targets=["T"], vector=[30, 0, 0])], 130),
    "a groove behind it: two faces look +x": ([], on_top("c", 40, 0, 20, 600, -20), 100),
    "groove there; its own side cut wider, face stays": (on_top("c", 40, 0, 20, 600, -20), [push("p", "T", X, FACE, 0.5, "push_pull")], 100.5),
    "groove there; the followed face's strip cut away": (on_top("c", 40, 0, 20, 600, -20), on_top("d", 60, 0, 40, 600, -40), None),
    "notched T, its face pushed 20 (a step added)": (on_top("c", 0, 0, 50, 100, -40), [push("p", "T", X, FACE, 20, "push_pull")], 120),
    "notched T, its face pushed in 15": (on_top("c", 0, 0, 50, 100, -40), [push("p", "T", X, FACE, -15, "push_pull")], 85),
    "T turned a quarter": ([], [dict(id="t", type="rotate", targets=["T"], centre=[100, 0, 0], axis=[0, 0, 1], angle=90)], "turned"),
    "a trim takes that side off, 20 back": (board("K", 80, -50, -10, 60, 700, 60),
                                       [dict(id="s", type="solid", kind="trim", targets=["K", "T"], cutters=1, follow=True)], None),
    "ripped 30 and shortened to half in one go": ([], on_top("c", 70, 0, 30, 600, -40) + on_top("d", 0, 300, 100, 300, -40), None),
    "T deleted": ([], [dict(id="x", type="delete", targets=["T"])], None),
}


def x_of(got):
    return "gone" if got is None else ("x %.4g" % got[0].x if abs(got[1].x) > 0.999 else "looks %s" % [round(c) for c in got[1]])


def four(m, rec, ref, tip, was):
    out, bodies = {}, m.bodies()
    t, r = bodies.get("T"), bodies["R"]
    for name, find in {
        "fit": lambda: (lambda a: a[1] if a[2] == "live" else None)(pf._resolve_face(t, tip, along=V(-1, 0, 0), reference=ref)),
        "board tie": lambda: pf._resolve_tie(m, r, dict(target="T", axis=0, side=-1, **rec), pf.tie_frame(r)),
        "face tie": lambda: None if t is None else m.tie_plane(t, NS(SSTiePoint=V(*rec["point"]), SSTieNormal=V(*rec["normal"])), V(500, 250, 20), V(-1, 0, 0)),
        "stop": lambda: stop(m, bodies, r, rec),
        "proposed": lambda: timed(lambda: where_went(m, was, t)),
    }.items():
        try:
            got = find()
            out[name] = got if isinstance(got, str) else x_of(got)
        except Exception as exc:
            out[name] = f"{type(exc).__name__}: {exc}"[:40]
    return out


def timed(find):
    at = time.perf_counter()
    got = find()
    cost.append((time.perf_counter() - at) * 1000)
    return got


def stop(m, bodies, r, rec):
    fr = m.edit_frame(r)[1]
    saved = json.dumps(dict(body="T", point=rec["point"], normal=rec["normal"]))
    d = m._live_stop(saved, bodies, fr, fr.pt(V(500, 250, 20)), fr.dir(V(-1, 0, 0)), 600.0)
    return "gone" if d is None else "x %.4g" % (500 - d)


import time
rows, wrong, cost = [], {}, []
for name, (first, then, want) in CASES.items():
    s = Session(os.path.join(tempfile.mkdtemp(), "f.FCStd"), fresh=True)
    s.sync(T + R + first)
    m, t = s.model, s.model.body("T")
    p, n = pf._target_local_plane(t, V(*FACE), V(1, 0, 0))
    rec = dict(point=list(p), normal=list(n), obj=t.Name, world=[FACE, X])
    tip = NS(SSTargetNormal=n, SSTargetPoint=p, SSTargetSign=-1, SSFace=1)
    ref, was = pf._target_reference(t, tip, V(-1, 0, 0)), Before(m, t, V(*FACE), V(1, 0, 0))
    s.sync(T + R + first + then)
    bad = [f"{e['type']}: {e.get('message', '')}" for e in s.status() if e["status"] != "ok"]
    got = four(m, rec, ref, tip, was)
    right = "gone" if want is None else want if isinstance(want, str) else "x %.4g" % want
    rows.append((name, right, got, bad))
print("| edit | right answer | " + " | ".join(rows[0][2]) + " |")
for name, right, got, bad in rows:
    for k, v in got.items():
        if v != right and right != "turned":
            wrong[k] = wrong.get(k, 0) + 1
    print(f"| {name} | {right} | " + " | ".join((v if v == right or right == "turned" else f"**{v}**") for v in got.values()) + " |" + (f"  REFUSED {bad}" if bad else ""), flush=True)
print("wrong:", wrong, "| proposed, ms:", [round(c, 1) for c in cost], flush=True)
os._exit(0)
