import json, os, sys
sys.path.insert(0, os.environ["PROBE_REPO"] + "/worker")
import test_load  # noqa
from session import Session
FIX = json.load(open(os.environ["PROBE_REPO"] + "/tests/scenario_fixture.json"))["ops"]
def unit_ops(i):
    dx = 700.0 * i
    sfx = "" if i == 0 else f"_{i}"
    ren = lambda s: s + sfx  # noqa: E731
    out = []
    for op in json.loads(json.dumps(FIX)):
        op["id"] = ren(op["id"])
        for k in ("body",):
            if k in op:
                op[k] = ren(op[k])
        if "target" in op and "rect" in op["target"]:
            op["target"]["rect"] = ren(op["target"]["rect"])
        if "targets" in op:
            op["targets"] = [ren(t) for t in op["targets"]]
        if "new_ids" in op:
            op["new_ids"] = [ren(t) for t in op["new_ids"]]
        if "group" in op:
            op["group"] = ren(op["group"])
        if "cut" in op:
            op["cut"] = {"body": ren(op["cut"]["body"]), "op": ren(op["cut"]["op"])}
        pl = op.get("plane")
        if pl:
            if "origin" in pl:
                pl["origin"][0] += dx
            if "on" in pl:
                pl["on"]["body"] = ren(pl["on"]["body"])
                pl["on"]["point"][0] += dx
            if "point" in pl:
                pl["point"][0] += dx
        out.append(op)
    out.append({"id": ren("hide_shelf2"), "type": "hide", "targets": [ren("shelf2")], "hidden": True})
    return out
OPS = [op for i in range(40) for op in unit_ops(i)]
out = os.environ["PROBE_OUT"]
if os.path.exists(out): os.remove(out)
s = Session(out, fresh=True)
s.sync(OPS)
bad = [e for e in s.status() if e["status"] != "ok"]
print("BUILD", len(OPS), "ops", len(s.model.bodies()), "boards", len(s.doc.Objects), "objects", len(bad), "failed")
s.save()
s.close()
