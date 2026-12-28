"""What making a model's mesh files costs (CPU time, best of 5), for a change to how finely curves are drawn:
  WORKER=<checkout>/worker BUILDS=<checkout>/probes/builds python3 tools/freecad_probe.py probes/H880-leftovers/mesh_cost.py"""
import os, struct, sys, time, glob
sys.path.insert(0, os.environ["WORKER"])
import FreeCAD as App, Part
from FreeCAD import Vector as V
import export
def cost(name, shapes):
    best = None
    for _ in range(5):
        fresh = [s.copy() for s in shapes]
        t = time.process_time(); size = sum(len(export._mesh_bytes(s)) for s in fresh); t = time.process_time() - t
        best = t if best is None else min(best, t)
    print(f"{name:42} {best*1000:8.0f} ms {size/1e6:8.2f} MB", flush=True)
board = Part.makeBox(600, 300, 18)
def holes(r, n): 
    s = board
    for i in range(n): s = s.cut(Part.makeCylinder(r, 18, V(40 + i * 60, 150, 0)))
    return s
small = holes(1.5, 8)
cost("20 boards, 8 screw holes of 3 mm each", [small] * 20)
cost("20 boards, 8 dowel holes of 20 mm each", [holes(10, 8)] * 20)
cost("200 plain boards", [board] * 200)
soft = board.makeFillet(3, board.Edges)
cost("5 boards rounded 3 mm all round", [soft] * 5)
root = os.environ["BUILDS"]
for f in sorted(glob.glob(root + "/*/*.FCStd"))[:6]:
    d = App.openDocument(f, True)
    shapes = [o.Shape for o in d.Objects if o.TypeId == "PartDesign::Body" and not o.Shape.isNull()]
    if shapes: cost(os.path.basename(f), shapes)
    App.closeDocument(d.Name)
