"""H875: which drawing a double-click opens, asked as the window asks: the middle of every mesh triangle (or every Nth) of every board.
F=<model.FCStd> [N=1] python3 tools/freecad_probe.py probes/H875-which-outline/which_outline.py"""
import os, shutil, struct, sys, tempfile, collections
ROOT = os.path.abspath(os.environ.get("ROOT", "."))
sys.path.insert(0, os.path.join(ROOT, "worker"))
import FreeCAD as App
import test_load                                        # noqa: FreeCAD's settings for a test
from session import Session
import edit_drawing as ed
from feature_stack import walk

tmp = tempfile.mkdtemp()
path = shutil.copy(os.environ["F"], tmp)
s = Session(path)
m = s.model
for o in m.doc.Objects:
    if o.TypeId == "PartDesign::Body":
        print("BODY", o.Name, o.Label, getattr(o, "BodyId", ""), "tip", o.Tip.Name, "end", getattr(getattr(o.Tip, "SSHistoryEnd", None), "Name", None))
        print("  walk ", [(f.Name, f.TypeId.split("::")[1], f.Label) for f in walk(o.Tip)][::-1])
        print("  shown", [f.Name for f in ed._shown_steps(o)])
from common import mesh_sag
for bid in m.bodies():
    shape = m.board(bid).world_shape()
    print("==", bid, m.board(bid).kind, "faces", len(shape.Faces), flush=True)
    for f in shape.Faces:
        got = collections.Counter()
        pts, tris = f.tessellate(mesh_sag(f))
        for a, b, c in tris[::int(os.environ.get("N", "1"))]:
            p = (pts[a] + pts[b] + pts[c]) / 3
            n = (pts[b] - pts[a]).cross(pts[c] - pts[a])
            if n.Length < 1e-9:
                continue
            n.normalize()
            true = f.normalAt(*f.Surface.parameter(p))
            if n.dot(true) < 0:
                n = n * -1
            step, _ = ed._find(m, bid, dict(point=list(p), normal=list(n)))
            got[step.Name if step else None] += 1
        z = f.BoundBox
        print("  ", type(f.Surface).__name__, "z %.1f..%.1f" % (z.ZMin, z.ZMax), "sag", mesh_sag(f), dict(got), flush=True)
sys.stdout.flush()
os._exit(0)
