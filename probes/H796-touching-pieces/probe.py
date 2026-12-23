"""Which pieces each 'Piece of Boolean' filter lets through, during the bundle's refused Trim (op 73).
  BUNDLE=<ops.json> freecadcmd probe.py"""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import test_load  # noqa: F401
from session import Session
import solid_tools

ops = json.load(open(os.environ["BUNDLE"]))
ops = ops["ops"] if isinstance(ops, dict) else ops
last = int(os.environ.get("UPTO", "73"))
bb = lambda sh: "x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f vol %.0f" % (
    sh.BoundBox.XMin, sh.BoundBox.XMax, sh.BoundBox.YMin, sh.BoundBox.YMax, sh.BoundBox.ZMin, sh.BoundBox.ZMax, sh.Volume)
s = Session("")
s.sync(ops[:last - 1])
for b in ("b14_", "b20_"):
    m = next(o for i, o in s.model.bodies().items() if i.startswith(b))
    r = s.model.board(m)
    print("BEFORE", b, r.kind, "row", m.arr.Name, "tip", getattr(r.outside_tip, "Name", None), bb(s.model.world_shape(m)), flush=True)
old = solid_tools.SolidActions._solid_check
def check(self, op, result, **k):
    for o in result.OutListRecursive:
        if o.Name.startswith("CutPiece"):
            st = o.Stencil.Shape
            print("FILTER", o.Name, "of", o.Base.Name, "stencil", o.Stencil.Name, bb(st), flush=True)
            for p in o.Base.Shape.childShapes():
                d = p.distToShape(st)[0]
                if d < 1:
                    print("   piece", bb(p), "dist %.4g common %.4g" % (d, p.common(st).Volume), "solids", len(p.Solids), flush=True)
    return old(self, op, result, **k)
type(s.model)._solid_check = check
s.sync(ops[:last])
print("STATUS", s.status()[-1], flush=True)
s.close()
