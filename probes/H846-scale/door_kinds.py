"""H846: what kind of copy each of the door's boards is (run from worker/)."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
import test_load  # noqa
from session import Session
from board_kinds import BoardRef
door = json.loads((Path(os.getcwd()).parent / "tests/door/william-five-panel-door.json").read_text())
ops = [s["op"] for s in door["steps"]]
s = Session(""); s.sync(ops)
for bid, obj in sorted(s.model.bodies().items()):
    r = BoardRef(s.model, obj)
    print(bid[:4], r.kind, obj.TypeId, s.model.definition(obj).Name, "row" if s.model.row_slot(obj) is not None else "")
s.close()
