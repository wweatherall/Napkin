"""H846: what the door rail's fit is made of (run from worker/)."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
import test_load  # noqa
from session import Session
from feature_stack import board_shape_chain
door = json.loads((Path(os.getcwd()).parent / "tests/door/william-five-panel-door.json").read_text())
ops = [s["op"] for s in door["steps"]]
s = Session(""); s.units = door.get("units"); s.sync(ops)
rail = next(b for b in s.model.bodies() if b.startswith("b17"))
body = s.model.definition(s.model.bodies()[rail])
print("ties", getattr(body, "SSTies", None))
for o in body.Group:
    print(o.Name, o.TypeId, o.Label, {p: str(getattr(o, p))[:80] for p in o.PropertiesList if p.startswith("SS")},
          "Type", getattr(o, "Type", None), "UpToFace", getattr(o, "UpToFace", None), "Profile", getattr(o, "Profile", None))
fit = [o for o in body.Group if hasattr(o, "SSStock")]
print("fit ops", [o["type"] for o in ops if o.get("body") == rail or rail in o.get("targets", [])])
s.close()
