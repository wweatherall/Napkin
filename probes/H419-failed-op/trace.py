"""H419: trace FreeCAD's undo/redo lists and the pending transaction around a failing op after the H416 tail.
Run: python3 tools/freecad_probe.py probes/H419-failed-op/trace.py"""
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
g = {"H416_NO_MAIN": True, "__file__": str(ROOT / "probes/H416-undo-tree.py")}
exec(compile(open(g["__file__"]).read(), g["__file__"], "exec"), g)
Session, A = g["Session"], g["A_TAIL"]
bad = dict(id="px", type="set_material", targets=["b1"], material="nope")
def st(s, tag):
    d = s.doc
    print("TRACE", tag, "undo", list(d.UndoNames)[:4], "redo", list(d.RedoNames)[:3], "count", d.UndoCount,
          "pending", d.HasPendingTransaction, "active", __import__("FreeCAD").getActiveTransaction(), "applied", [(e["id"], e["status"]) for e in s.applied][-4:], flush=True)
print("TRACE tail", [(o["id"], o["type"]) for o in A[1:3]])
with tempfile.TemporaryDirectory() as tmp:
    s = Session(str(Path(tmp) / "m.FCStd"), fresh=True)
    b = g["COMMON"] + g["B_TAILS"]["notch takes the edge"]
    s.sync(b); st(s, "base")
    orig = s._apply
    def traced(op):
        orig(op); st(s, "after " + op["id"])
    s._apply = traced
    s.sync(b + A[1:3] + [bad]); st(s, "merged")
    s._apply = orig
    ou = s.doc.undo
    class D: pass
    import FreeCAD as App
    for i in range(2):
        s.doc.undo(); print("TRACE undo", i, list(s.doc.UndoNames)[:3], list(s.doc.RedoNames)[:3], App.getActiveTransaction(), s.doc.HasPendingTransaction, flush=True)
    s.doc.recompute(); print("TRACE recomputed", list(s.doc.UndoNames)[:3], list(s.doc.RedoNames)[:3], flush=True)
    s.close()
