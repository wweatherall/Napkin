sys.path.insert(0, os.environ["WORKER"])
import test_load
from session import Session
s = Session(os.environ["MODEL"])
m = s.model
for bid, obj in m.bodies().items() if isinstance(m.bodies(), dict) else []:
    pass
import FreeCAD as App
from export import is_line
print("H647 bodies", {k: (v.Name, v.TypeId) for k, v in m.bodies().items()}); sys.stdout.flush()
for bid, obj in m.bodies().items():
    if True:
        ws = m.world_shape(obj)
        print("H647", bid[:2], "edges", len(ws.Edges), "bbox", ws.BoundBox)
        for i, e in enumerate(ws.Edges):
            pts = [e.Vertexes[0].Point, e.Vertexes[1].Point] if is_line(e) and len(e.Vertexes) == 2 else e.discretize(Deflection=0.1)
            bad = any(p.z > 360 for p in pts)
            if e.Degenerated or bad or e.Length < 1e-6:
                print("H647 edge", i, "degen", e.Degenerated, "len", e.Length, "closed", e.isClosed(),
                      "verts", [v.Point for v in e.Vertexes], "pts", pts[:4], len(pts))
sys.stdout.flush(); os._exit(0)
