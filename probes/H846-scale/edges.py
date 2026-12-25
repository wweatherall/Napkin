"""H846: why a scaled board's fillet loses its edges (run: freecadcmd edges.py from worker/)."""
import sys, os
sys.path.insert(0, os.getcwd())
import test_load  # noqa
from session import Session
from scenario.later_steps import board, fillet
import scale, later_steps
from feature_stack import board_shape_chain

s = Session("")
ops = board("a", (0, 0, 0), (100, 60), 20.0) + [fillet("f", "a", 3.0, ((0, 0, 0), (0, 0, 20)))]
s.sync(ops)
m = s.model
body = m.body("a")
chain = board_shape_chain(body)
print("chain", [f.Name for f in chain])
orig = scale.ScaleActions._refind_scaled_edges
def spy(self, body, chain, held, maps, label, bid):
    print("held", held)
    for f in chain:
        if f.Name in held:
            base = getattr(f, held[f.Name][0])[0]
            print("base", base.Name, base.Shape.BoundBox, [ (e.Vertexes[0].Point, e.Vertexes[-1].Point) for e in base.Shape.Edges if abs(e.Vertexes[0].Point.x) < 1e-6 and abs(e.Vertexes[0].Point.y) < 1e-6])
    for mm in maps: print("map", mm.axes)
    return orig(self, body, chain, held, maps, label, bid)
scale.ScaleActions._refind_scaled_edges = spy
s.sync(ops + [dict(id="sc", type="scale", targets=["a"], anchor=[0, 0, 0], factors=[2, 2, 2], features=True)])
print(s.status()[-1])
s.close()
