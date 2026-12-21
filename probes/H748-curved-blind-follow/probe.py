"""H748: a blind hole 40 degrees round a 60 mm fillet, then the fillet's radius 60 -> 40 -> 60: does the hole's sketch
follow, and does it still cut 10 mm? freecadcmd probes/H748-curved-blind-follow/probe.py"""
import math, os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa
from session import Session

R, T = 60.0, 80.0
a = math.radians(40)
n = [0, -math.cos(a), math.sin(a)]
p = [150, R + R * n[1], T - R + R * n[2]]
fil = lambda r: dict(id="f1", type="fillet", targets=[dict(body="b1", a=[0, 0, T], b=[300, 0, T])], radius=r)
BASE = [dict(id="r1", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), corner=[0, 0], size=[300, 200]),
        dict(id="p1", type="new_board", target=dict(rect="r1"), distance=T, body="b1")]
H = dict(id="h1", type="hole", face=dict(body="b1", normal=n, point=p), center=p, diameter=6, depth_type="blind", depth=10)
s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
for r in (60.0, 40.0, 60.0):
    ops = BASE + [fil(60.0), H] + ([fil(r)] if r != 60.0 else [])
    if r != 60.0: ops = BASE + [fil(60.0), H, dict(fil(r), id="f2")]
    s.sync(ops)
    st = {e["id"]: (e["status"], e.get("message", "")) for e in s.status()}
    h = [o for o in s.doc.Objects if o.TypeId == "PartDesign::Hole"][0]
    sk = h.Profile[0]
    lost = h.BaseFeature.Shape.Volume - h.Shape.Volume
    # the surface now at the hole: a 40 degree point round a radius-r fillet
    q = [150, r + r * n[1], T - r + r * n[2]]
    print(f"r={r}: {st} sketch={tuple(round(x, 3) for x in sk.Placement.Base)} want={tuple(round(x, 3) for x in q)} cut={lost:.1f}", flush=True)
s.close()
os._exit(0)
