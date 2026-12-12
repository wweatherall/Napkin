"""Writes the scenario bookcase's model.glb and ops.json (worker/scenario/99_bookcase.py) into $OUT. Run with tools/freecad_probe.py."""
import importlib.util
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "worker"))
import test_load  # noqa: F401,E402  (the FreeCAD test runtime)
from export import write_glb  # noqa: E402
from session import Session  # noqa: E402

out = os.environ["OUT"]
os.makedirs(out, exist_ok=True)
spec = importlib.util.spec_from_file_location("bookcase", os.path.join(ROOT, "worker", "scenario", "99_bookcase.py"))
bookcase = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bookcase)


class Recording(Session):
    def sync(self, ops, *args, **kwargs):
        with open(os.path.join(out, "ops.json"), "w") as f:
            json.dump(ops, f)
        return super().sync(ops, *args, **kwargs)


s = Recording(os.path.join(out, "bookcase.FCStd"), fresh=True)
bookcase.build(s)
write_glb(s.model, os.path.join(out, "model.glb"))
print("GLB", os.path.getsize(os.path.join(out, "model.glb")), flush=True)
