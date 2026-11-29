"""Hole arrays and hole moves (Move on a cut-out). Run: freecadcmd worker/test_arrays.py"""
import os, json, time
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # Configure the FreeCAD test runtime before loading worker modules.
import FreeCAD as App
from session import Session
ok=[0,0]
def check(n,c,d=""):
    ok[0 if c else 1]+=1; print(("PASS " if c else "FAIL ")+n+("" if c else f"  {d}"), flush=True)
base=[{"id":"r1","type":"rect","plane":{"normal":[0,0,1],"origin":[0,0,0]},"size":[600,300]},
      {"id":"pp1","type":"new_board","target":{"rect":"r1"},"distance":18,"body":"b1"},
      {"id":"r2","type":"rect","plane":{"on":{"body":"b1","normal":[0,0,1],"point":[30,30,18]}},"size":[20,20]},
      {"id":"pp2","type":"push_pull","target":{"rect":"r2"},"distance":-18}]
V0=600*300*18; H=20*20*18
arr={"id":"mv1","type":"move","targets":[],"cut":{"body":"b1","op":"pp2"},"vector":[60,0,0],"copy":True,"count":5,"divide":False}
os.makedirs(os.environ.get("TESTDIR", "/tmp/arrt") + "",exist_ok=True)
s=Session(os.environ.get("TESTDIR", "/tmp/arrt") + "/model.FCStd",fresh=True); s.sync(base+[arr])
st=s.status(); check("array op ok", st[-1]["status"]=="ok", st[-1])
vol=s.model.world_shape(s.model.body("b1")).Volume
check("6 holes cut (original + 5 copies)", abs(vol-(V0-6*H))<1e-3, vol)
s.export(os.environ.get("TESTDIR", "/tmp/arrt") + ""); cuts=json.load(open(os.environ.get("TESTDIR", "/tmp/arrt") + "/bodies.json"))[0]["cuts"]
check("bodies.json lists 6 cut-outs, all from pp2", len(cuts)==6 and {c["op"] for c in cuts}=={"pp2"}, cuts[:2])
check("FreeCAD tree has a Draft array", any(getattr(getattr(o,"Proxy",None),"__class__",type(None)).__name__=="Array" for o in s.doc.Objects))
# amend: 5x -> divide /4 across 240
s.sync(base+[dict(arr, count=4, divide=True, vector=[240,0,0])])
check("retyped as /4 over 240 mm: 5 holes", abs(s.model.world_shape(s.model.body("b1")).Volume-(V0-5*H))<1e-3)
# undo the array
how,_=s.sync(base); check("undo the array uses FreeCAD undo", how.startswith("undid 1"), how)
check("back to one hole", abs(s.model.world_shape(s.model.body("b1")).Volume-(V0-H))<1e-3)
# move the single hole
mv={"id":"mv2","type":"move","targets":[],"cut":{"body":"b1","op":"pp2"},"vector":[100,50,0],"copy":False}
s.sync(base+[mv]); s.export(os.environ.get("TESTDIR", "/tmp/arrt") + ""); c1=json.load(open(os.environ.get("TESTDIR", "/tmp/arrt") + "/bodies.json"))[0]["cuts"]
check("moved hole now at x 130..150, y 80..100", s.status()[-1]["status"]=="ok" and [round(v) for v in c1[0]["lo"][:2]]==[130,80], c1)
off={"id":"mv3","type":"move","targets":[],"cut":{"body":"b1","op":"pp2"},"vector":[5000,0,0],"copy":False}
s.sync(base+[mv,off]); check("moving a hole off the board is rejected", s.status()[-1]["status"]=="failed", s.status()[-1])
# array + save + FreeCAD edit of the count
s.sync(base+[arr]); s.save(os.environ.get("TESTDIR", "/tmp/arrt") + ""); s.close()
d=App.openDocument(os.environ.get("TESTDIR", "/tmp/arrt") + "/model.FCStd"); a=[o for o in d.Objects if o.Label.startswith("mv1 array")][0]; a.NumberX=9; d.recompute(); d.save(); App.closeDocument(d.Name)
s=Session(os.environ.get("TESTDIR", "/tmp/arrt") + "/model.FCStd")
check("count changed in FreeCAD (9) shows on reopen", abs(s.model.world_shape(s.model.body("b1")).Volume-(V0-9*H))<1e-3)
s.close()
# Board array whose original and five instances share a FreeCAD definition (I82).
path = os.path.join(os.environ.get("TESTDIR", "/tmp/arrt"), "component-row.FCStd")
s = Session(path, fresh=True)
row = base[:2] + [{"id": "row", "type": "move", "targets": ["b1"], "vector": [700, 0, 0],
                   "copy": True, "count": 5, "new_ids": ["b2", "b3", "b4", "b5", "b6"]}]
moved = row + [{"id": "move_copy", "type": "move", "targets": ["b2"], "vector": [0, 60, 0],
                "detach": True, "selection": True}]
def placements(session):
    return {bid: tuple(obj.Placement.Base) for bid, obj in session.model.bodies().items()}

s.sync(row)
originals = placements(s)
s.sync(moved)
b2 = s.model.body("b2")
after = placements(s)
check("inside Move clears array placement expressions and keeps the same linked definition",
      not b2.SSArray and not b2.ExpressionEngine and b2.LinkedObject == s.model.body("b1").LinkedObject
      and after["b2"] == (700, 60, 0)
      and all(after[b] == at for b, at in originals.items() if b != "b2"), after)
how, _ = s.sync(row)
check("one native undo restores the member's placement, holder and expressions",
      how.startswith("undid 1") and placements(s) == originals and bool(s.model.body("b2").SSArray)
      and len(s.model.body("b2").ExpressionEngine) == 3, how)
s.sync(moved)
check("redo restores the detached position and array survivors", placements(s) == after
      and not s.model.body("b2").SSArray and bool(s.model.body("b3").SSArray))

cut = [{"id": "drill", "type": "rect",
        "plane": {"on": {"body": "b3", "normal": [0, 0, 1], "point": [1430, 30, 18]}}, "size": [20, 20]},
       {"id": "hole", "type": "push_pull", "target": {"rect": "drill"}, "distance": -18}]
s.sync(moved + cut)
check("the detached copy still receives the hole cut through another instance",
      all(abs(s.model.world_shape(obj).Volume - (V0 - H)) < 1e-3 for obj in s.model.bodies().values()))
s.sync(moved)
s.save()
s.close()
doc = App.openDocument(path)
holder = next(obj for obj in doc.Objects if getattr(obj, "SSRole", "") == "array")
holder.Step = App.Vector(800, 0, 0)
doc.recompute()
doc.save()
App.closeDocument(doc.Name)
s = Session(path)
check("after reopening with a FreeCAD spacing edit, only array members follow the holder",
      placements(s)["b2"] == (700, 60, 0) and placements(s)["b3"] == (1600, 0, 0)
      and not s.model.body("b2").SSArray and bool(s.model.body("b3").SSArray), placements(s))
s.close()

s = Session(None)
unique = row + [{"id": "unique_original", "type": "make_unique", "targets": ["b1"]}]
s.sync(unique)
source = s.model.body("b2")
holder = s.model.arrays_of(source)[0]
check("making the original unique promotes the first linked copy and preserves all six positions",
      holder.SSSource == source.BodyId and source.LinkedObject.BodyId == source.BodyId
      and s.model.body("b1").SSArray == holder.Name and placements(s) == originals, placements(s))
s.sync(unique + [{"id": "move_promoted_row", "type": "move", "targets": ["b3"], "vector": [0, 40, 0]}])
check("a row with a promoted source moves all six positions once",
      all(at[1] == originals[b][1] + 40 and at[0] == originals[b][0] for b, at in placements(s).items())
      and len(placements(s)) == 6, placements(s))
s.sync(row)
check("undo of original Make Unique restores the holder and family source",
      s.model.arrays_of(s.model.body("b2"))[0].SSSource == "b1"
      and s.model.body("b2").LinkedObject == s.model.body("b1").LinkedObject and placements(s) == originals)
s.close()
print(f"ARRAY TESTS: {ok[0]} passed, {ok[1]} failed")
