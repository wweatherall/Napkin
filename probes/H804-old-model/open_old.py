"""H804: open H804_OUT with ROOT's code: what loose lines and outline faces FreeCAD holds, and whether undo/redo of the last ops converge."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(os.environ["ROOT"]) / "worker"))
from session import Session

s = Session(os.environ["H804_OUT"])
lines = lambda: sorted(getattr(o, "SSLineId", "")[:2] for o in s.doc.Objects if getattr(o, "SSLineId", ""))
faces = lambda: [o.Label[:2] for o in s.doc.Objects if getattr(o, "SSRole", "") == "line-profile" and "Rectangles" in [p.Name for p in o.InList]]
ops = [e["op"] for e in s.applied]
print("H804_OPEN lines", lines(), "outline faces", faces(), "ops", len(ops), "undo floor", s.undo_floor, flush=True)
s.sync(ops[:22])
print("H804_UNDO_TO_BEFORE_PULL lines", lines(), "faces", faces(), flush=True)
s.sync(ops)
print("H804_REDO lines", lines(), "faces", faces(), flush=True)
s.close()
