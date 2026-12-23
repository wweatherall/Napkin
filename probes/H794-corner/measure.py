"""Grooves at the door's corners in William's bundle 2026-12-22 221323 (H794): what each board's groove spans, after chosen ops.
BUNDLE=<ops.json> [UPTO=47,72,74,77,79,81]"""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import test_load  # noqa: F401
import Part, FreeCAD as App
from session import Session
ops = json.load(open(os.environ["BUNDLE"])); ops = ops["ops"] if isinstance(ops, dict) else ops
V = App.Vector


def gaps(shape, axis_box, along, lo, hi, step=0.05):
    """Where along `along` (0=x,1=y,2=z) the thin probe line through `axis_box` misses material: list of (from, to)."""
    out, start, v = [], None, lo
    while v <= hi + 1e-9:
        p = list(axis_box); p[along] = v
        inside = shape.isInside(V(*p), 1e-4, True)
        if not inside and start is None: start = v
        if inside and start is not None: out.append((round(start, 2), round(v - step, 2))); start = None
        v += step
    if start is not None: out.append((round(start, 2), round(hi, 2)))
    return out


s = Session("")
for upto in [int(x) for x in os.environ.get("UPTO", "81").split(",")]:
    s.sync(ops[:upto])
    have = s.model.bodies()
    sh = {b.split("_")[0]: s.model.world_shape(o) for b, o in have.items()}
    print("## after op", upto, ops[upto - 1]["id"][:5], s.status()[-1].get("status"), flush=True)
    # stile b5: groove across its inner face (x=127), probed 6 mm in, at the top opening's middle height and near the rail
    for z in (1780.0, 1650.0, 1645.0):
        print("##  b5 stile x=121 z=%g: open y" % z, gaps(sh["b5"], (121.0, 0, z), 1, 0, 44.45))
    for y in (11.0, 22.2, 36.5):
        print("##  b5 stile x=121 y=%g: open z" % y, gaps(sh["b5"], (121.0, y, 0), 2, 1600, 1960))
    # rail b15 (top 1651) and top rail b17 (bottom 1905): groove across, at x=400 and at the stile (x=130)
    for x in (400.0, 130.0):
        print("##  b15 rail x=%g z=1648: open y" % x, gaps(sh["b15"], (x, 0, 1648.0), 1, 0, 44.45),
              " z=1640:", gaps(sh["b15"], (x, 0, 1640.0), 1, 0, 44.45))
        for y in (11.0, 22.2, 36.5):
            print("##  b15 rail x=%g y=%g: open z" % (x, y), gaps(sh["b15"], (x, y, 0), 2, 1620, 1651))
        print("##  b17 rail x=%g z=1910: open y" % x, gaps(sh["b17"], (x, 0, 1910.0), 1, 0, 44.45),
              " z=1925:", gaps(sh["b17"], (x, 0, 1925.0), 1, 0, 44.45))
        for y in (11.0, 22.2, 36.5):
            print("##  b17 rail x=%g y=%g: open z" % (x, y), gaps(sh["b17"], (x, y, 0), 2, 1905, 1940))
s.close()
