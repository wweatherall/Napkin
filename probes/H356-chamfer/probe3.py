"""Run worker/fillet.py's chamfer_groups on a plain box, every edge, flip off and on, and print what each decides. (H356)"""
import sys, os
sys.path.insert(0, os.path.join(os.environ.get("WORKTREE", "."), "worker"))
import FreeCAD as App, Part
from fillet import FilletActions
s = Part.makeBox(100, 60, 20)
fa = FilletActions()
for i, e in enumerate(s.Edges):
    faces = fa.chamfer_faces(s, e)
    ref = None if not faces else [tuple(round(x) for x in faces[0]["normal"]), tuple(round(x) for x in faces[0]["into"])]
    print("EDGE", i + 1, [tuple(round(x) for x in v.Point) for v in e.Vertexes], "ref", ref,
          "need", fa.chamfer_groups(s, [f"Edge{i + 1}"], False), fa.chamfer_groups(s, [f"Edge{i + 1}"], True))
