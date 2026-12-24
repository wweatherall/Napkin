"""H804 worker probe: check what Lines and Rectangles remain in FreeCAD after replaying bundle 005056."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(os.environ["ROOT"]) / "worker"))
from session import Session

bundle = Path(os.environ["H804_BUNDLE"])
raw = json.loads((bundle / "ops.json").read_text(encoding="utf-8"))
ops = raw if isinstance(raw, list) else raw["ops"]

with tempfile.TemporaryDirectory() as tmp:
    model_path = str(Path(tmp) / "test.FCStd")
    s = Session(model_path, fresh=True)
    s.sync(ops)
    doc = s.model.doc
    lines = [(o.Name, o.Label, getattr(o, "SSLineId", ""), getattr(o, "OnBody", ""), o.Visibility)
             for o in doc.Objects if getattr(o, "SSLineId", "")]
    rects = [(o.Name, o.Label, getattr(o, "RectId", ""), getattr(o, "SSRole", ""), o.Visibility,
              [p.Name for p in o.InList])
             for o in doc.Objects if getattr(o, "RectId", "")]
    print("H804_WORKER_AFTER_PULL_MOVE:", flush=True)
    print("  Lines:", lines, flush=True)
    print("  Rects:", rects, flush=True)
    print("  Statuses:", [(st["id"].split("_")[0], st["type"], st["status"]) for st in s.status()], flush=True)
