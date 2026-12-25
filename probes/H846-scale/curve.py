"""H846: a curved outline stretched: what the sketch holds and where it ends up (run from worker/)."""
import sys, os
sys.path.insert(0, os.getcwd())
import test_load  # noqa
import FreeCAD as App
from session import Session
from curve import bspline
from feature_stack import board_shape_chain
import scale

poles = [[0, 0, 0], [30, 60, 0], [70, 60, 0], [100, 0, 0]]
c = bspline([App.Vector(*p) for p in poles])
outline = [list(c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / 16)) for i in range(16)]
region = dict(outline=outline + [poles[-1]], holes=[], normal=[0, 0, 1], lines=["cv", "ln"])
ops = [dict(id="cv", type="curve", plane=dict(origin=poles[0], normal=[0, 0, 1]), poles=poles),
       dict(id="ln", type="line", plane=dict(origin=poles[-1], normal=[0, 0, 1]), end=poles[0]),
       dict(id="n_c", type="new_board", target=dict(region=region), distance=15.0, body="c")]
s = Session("")
s.sync(ops)
sk = board_shape_chain(s.model.body("c"))[0].Profile[0]
print("placement", sk.Placement)
print("geo", [(g.TypeId, getattr(g, "StartPoint", None), getattr(g, "EndPoint", None)) for g in sk.Geometry])
print("cons", [(c.Type, c.First, c.FirstPos, c.Second, c.SecondPos, c.Value) for c in sk.Constraints])
orig = scale.ScaleActions._scale_check
def spy(self, base, st, label, bid):
    print("after", base.Shape.BoundBox, sk.Shape.BoundBox, [(g.TypeId, [tuple(p) for p in g.getPoles()] if hasattr(g, "getPoles") else (g.StartPoint, g.EndPoint)) for g in sk.Geometry])
    return orig(self, base, st, label, bid)
scale.ScaleActions._scale_check = spy
s.sync(ops + [dict(id="sc", type="scale", targets=["c"], anchor=[0, 0, 0], factors=[1.5, 1, 1])])
print(s.status()[-1])
s.close()
