"""Replay the drawing at the edge of the ground with both pull distances, Join and push down."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
import test_load
from session import Session

if len(sys.argv) > 1:
    ops = json.loads(Path(sys.argv[1]).read_text())["ops"]
else:
    ops = [
        dict(id="r1", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, -100]), size=[1000, 1800]),
        dict(id="pp1", type="new_board", target=dict(rect="r1"), distance=100, body="b1"),
        dict(type="rect", id="r4", plane=dict(on=dict(body="b1", normal=[0, 0, 1],
                                                      point=[1000, 1041.62573242188, 0])),
             corner=[0, 0], x=[0, -1, 0], size=[741.625732421875, 571.3173828125])]

with tempfile.TemporaryDirectory() as tmp:
    s = Session(str(Path(tmp) / "Ground.FCStd"), fresh=True)
    for d, mode in [(86, "support"), (45, "support"), (45, "join"), (-45, "cut"),
                    (86, "free"), (45, "free"), (-45, "free")]:
        separate = mode in ("support", "free")
        op = dict(type="new_board" if separate else "push_pull", id="pull",
                  target=dict(rect=ops[-1]["id"]), distance=d)
        if separate:
            op["body"] = "b4"
            if mode == "support":
                op["support"] = "b1"
        s.sync(ops + [op])
        print(d, mode, op["type"], [st for st in s.status() if st["status"] != "ok"] or list(s.model.bodies()), flush=True)
        s.sync(ops)
