"""Build one 200-board FCStd using the H254 fixture generator."""
import json
import os
from pathlib import Path
import sys

root = Path(os.environ["FRAME_REPO"])
scratch = root / "scratch" / "frame_probe"
sys.path.insert(0, str(root / "worker"))
sys.dont_write_bytecode = True
from session import Session
import FreeCAD as App

fixture = json.loads((root / "tests" / "scenario_fixture.json").read_text())["ops"]
source = Path(os.environ["FRAME_H254"]).read_text()
scope = {"FIX": fixture, "json": json}
exec(source[source.index("def unit_ops"):source.index("\n\nOPS =")], scope)
ops = [op for i in range(40) for op in scope["unit_ops"](i)]
# One extra operation on a plain, visible shelf to make pre-open undo measurable.
ops.append({"id": "p_before_open", "type": "push_pull", "distance": 7,
            "target": {"face": {"body": "shelf", "normal": [0, 0, 1], "point": [310, 130, 378]}}})
session = Session(str(scratch / "source.FCStd"), fresh=True)
how, timing = session.sync(ops)
bad = [r for r in session.status() if r["status"] != "ok"]
assert not bad, bad
assert len(session.model.bodies()) == 200, len(session.model.bodies())
session.save()
print("FRAME FIXTURE", len(ops), len(session.model.bodies()), how, timing, flush=True)
App.closeDocument(session.doc.Name)
