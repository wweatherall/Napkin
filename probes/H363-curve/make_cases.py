"""Writes viewport/tests/curve_cases.json: FreeCAD's own points on cubic B-splines by control points (P21).
Run: python3 tools/freecad_probe.py probes/H363-curve/make_cases.py"""
import json, os
import FreeCAD as App, Part
import sys
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
from curve import bspline, periodic_bspline
POLES = [
    [[0, 0, 0], [40, 70, 0], [100, 0, 0]],      # three points: one bend
    [[0, 0, 0], [30, 60, 0], [70, 60, 0], [100, 0, 0]],
    [[0, 0, 0], [10, 20, 0], [30, 20, 0], [40, 0, 0], [60, -10, 0]],
    [[5, 5, 0], [40, 90, 0], [80, 10, 0], [120, 70, 0], [160, 0, 0], [200, 50, 0], [230, -20, 0]],
]
CLOSED = [
    [[0, 0, 0], [60, 0, 0], [80, 50, 0], [30, 80, 0], [-20, 40, 0]],
    [[0, 0, 0], [50, 10, 0], [20, 60, 0]],
]
PER_SPAN = 16
cases = []
for poles in POLES:
    c = bspline([App.Vector(*p) for p in poles])
    count = max(1, len(poles) - 3) * PER_SPAN
    pts = [list(c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / count)) for i in range(count + 1)]
    cases.append({"poles": poles, "per_span": PER_SPAN, "points": pts})
for poles in CLOSED:    # H807: periodic, smooth round
    c = periodic_bspline([App.Vector(*p) for p in poles])
    count = len(poles) * PER_SPAN
    pts = [list(c.value(c.FirstParameter + (c.LastParameter - c.FirstParameter) * i / count)) for i in range(count + 1)]
    cases.append({"poles": poles, "per_span": PER_SPAN, "points": pts, "closed": True})
out = os.path.join(os.getcwd(), "viewport", "tests", "curve_cases.json")
open(out, "w").write(json.dumps(cases, indent=1))
print("wrote", out)
