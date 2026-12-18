"""H629: a blind hole into a fillet face (300 x 200 x 80 board, top front edge rounded at 60) at several angles round
it: volume removed, status, and the Hole's sketch frame. freecadcmd probes/H629-curved-blind/probe.py"""
import math, os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa
from session import Session

R, T = 60.0, 80.0
BASE = [dict(id="r1", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), corner=[0, 0], size=[300, 200]),
        dict(id="p1", type="new_board", target=dict(rect="r1"), distance=T, body="b1"),
        dict(id="f1", type="fillet", targets=[dict(body="b1", a=[0, 0, T], b=[300, 0, T])], radius=R)]
tmp = tempfile.mkdtemp()
for deg in (10, 40, 45, 80):
    for kind in ("blind", "through"):
        a = math.radians(deg)
        n = [0, -math.cos(a), math.sin(a)]
        p = [150, R + R * n[1], T - R + R * n[2]]
        op = dict(id="h1", type="hole", face=dict(body="b1", normal=n, point=p), center=p, diameter=6,
                  depth_type=kind, depth=10)
        s = Session(os.path.join(tmp, f"m{deg}{kind}.FCStd"), fresh=True)
        s.sync(BASE)
        v0 = s.model.world_shape(s.model.body("b1")).Volume
        s.sync(BASE + [op])
        st = {e["id"]: (e["status"], e.get("error", "")) for e in s.status()}
        v1 = s.model.world_shape(s.model.body("b1")).Volume
        hs = [o for o in s.doc.Objects if o.TypeId == "PartDesign::Hole"]
        info = ""
        if hs:
            h = hs[0]; sk = h.Profile[0]
            info = f"sk={sk.Placement} base={h.BaseFeature.Name} hvol={h.Shape.Volume:.1f} basevol={h.BaseFeature.Shape.Volume:.1f} tip={h.getParentGeoFeatureGroup().Tip.Name}"
        print(f"{deg:3} {kind:7} removed={v0 - v1:9.3f} want~{math.pi*9*10:.1f} {st['h1']} {info}", flush=True)
        s.close()
os._exit(0)
