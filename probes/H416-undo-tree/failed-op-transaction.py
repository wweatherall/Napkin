"""H416: a failed op after a cut, in one sync on a notched board, leaves its FreeCAD transaction open: the next sync's
undo closes and takes back that one first, so one real step too few is taken back and the rectangle r2 stays (G10).
Prints undo/redo names after the merge and after taking it back, without and with the failing op.
Run: python3 tools/freecad_probe.py probes/H416-undo-tree/failed-op-transaction.py"""
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
g = {"H416_NO_MAIN": True, "__file__": str(ROOT / "probes/H416-undo-tree.py")}
exec(compile(open(g["__file__"]).read(), g["__file__"], "exec"), g)
Session, A = g["Session"], g["A_TAIL"]
bad = dict(id="px", type="set_material", targets=["b1"], material="nope")
for tail in (A[1:3], A[1:3] + [bad]):
  with tempfile.TemporaryDirectory() as tmp:
    s = Session(str(Path(tmp) / "m.FCStd"), fresh=True)
    b = g["COMMON"] + g["B_TAILS"]["notch takes the edge"]
    s.sync(b); n0 = list(s.doc.UndoNames)
    s.sync(b + tail)
    a = list(s.doc.UndoNames); s.sync(b); print("RESULT after merge", a[:3], "after take-back", list(s.doc.UndoNames)[:3], "redo", list(s.doc.RedoNames)[:3], "Rects", [o.Label for o in s.doc.Objects if o.Name.startswith("Rect0") or o.Name == "Rect"], flush=True)
    s.close()
