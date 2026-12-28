# What Properties' Position says for a drawn, spun leg, before and after turns, and where it really stands.
import os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import object_properties as P
from session import Session
Z = [0, 0, 1]
def rect(rid, x, y, w, d, z=0):
    return dict(id=rid, type="rect", plane=dict(normal=Z, origin=[x, y, z]), size=[w, d])
def board(bid, x=0, y=0, w=100, d=50, h=20):
    return [rect("r_" + bid, x, y, w, d), dict(id="n_" + bid, type="new_board", target=dict(rect="r_" + bid), distance=h, body=bid)]
def box(s, bid):
    b = s.model.world_shape(s.model.body(bid)).BoundBox
    return [round(v, 1) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]

def show(s, bid, what):
    sec = [x for x in P.inspect(s.model, bid)["summary"]["values"] if x["key"] == "position"]
    said = [round(f["value"], 2) for f in sec[0]["fields"][:3]] if sec else None
    b = s.model.body(bid)
    print(f"{what:28} Position {said} title={sec[0].get('title') if sec else None} base={[round(c,2) for c in b.Placement.Base]} box={box(s,bid)} edit={sec[0]['fields'][0].get('edit') if sec else None}")

axis = dict(point=[50, 0, 0], direction=[1, 0, 0])
leg = [rect("rim", 50, 0, 400, 25), dict(id="turn", type="revolve", kind="profile", axis=axis, body="leg",
       profile=dict(drawing=["rim"], normal=Z, areas=[[60, 15, 0]]))]
s = Session(None)
s.sync(leg); show(s, "leg", "spun")
ops = leg + [dict(id="t", type="rotate", targets=["leg"], centre=[50, 0, 0], axis=[0, 1, 0], angle=-90)]
s.sync(ops); show(s, "leg", "stood up")
ops += [dict(id="row", type="rotate", targets=["leg"], centre=[-50, 0, 0], axis=Z, angle=120, copy=True, count=2, new_ids=["l2", "l3"])]
s.sync(ops)
for b in ("leg", "l2", "l3"): show(s, b, "in polar row " + b)
s_ops = (ops + [dict(id="sp", type="rotate", targets=["l2"], centre=[-100, 86.6, 0], axis=[-0.866, -0.5, 0], angle=10, detach=True, each=True)]); s.sync(s_ops)
for b in ("leg", "l2", "l3"): show(s, b, "splayed " + b)
full = P.inspect(s.model, "leg")["summary"]
print("location", full.get("location"))
for x in full["values"]: print(x["key"], x.get("title"), x.get("note"), [(f["key"], f["value"], f.get("edit")) for f in x["fields"][:3]])
full = P.inspect(s.model, "leg", dict(kind="row", source="leg", members=["leg","l2","l3"]))["summary"]
for x in full["values"]: print("GROUP", x["key"], x.get("title"), [(f["key"], round(f["value"],2) if isinstance(f["value"], float) else f["value"], (f.get("edit") or {}).get("type")) for f in x["fields"][:3]])
for n in ("Array", "Board"):
    o = s.doc.getObject(n); print(n, o.TypeId, o.Placement.Base)
s.sync(s_ops + [dict(id="mv", type="move", targets=["leg"], vector=[10, 0, 0])])
for b in ("leg", "l2"): show(s, b, "row moved 10 " + b)
s.close()
s = Session(None)
s.sync(board("a", 200, 100) + [dict(id="t", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=90)])
show(s, "a", "plain board turned 90")
s.close()
sys.stdout.flush(); os._exit(0)
