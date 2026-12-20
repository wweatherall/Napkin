"""H665: can rail b5 (attached to b4's face, fitted to b3) sit in an App::Part with its tenon, the Part repeated by a
Draft link array at identity? Prints recompute errors and the world boxes."""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
import FreeCAD as App
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)
ALL = json.load(open(os.path.expanduser("~/Documents/Napkin/Feedback/2026-12-19 203707/ops.json")))["ops"]
cut = next(i for i, o in enumerate(ALL) if o["id"].startswith("nb9_"))
ops = ALL[:cut + 1]
ops = [o for o in ops if not o["id"].startswith("mv3_") and not o["id"].startswith("del3_")]
tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
say([o for o in res["ops"] if o.get("status") != "ok"])
m = s.model; doc = m.doc
b5 = m.body("b5_d5260be459ccc239557572438020719f"); b16 = m.body("b16_8280fec9910ec442bda33583c603ebec")
say("b5 attach", getattr(b5, "AttachmentSupport", None), getattr(b5, "MapMode", None), b5.Shape.BoundBox)
say("b16 attach", b16.AttachmentSupport, b16.Shape.BoundBox)
comp = doc.addObject("App::Part", "Component")
comp.addObject(b5); comp.addObject(b16)
doc.recompute()
import Draft
App.setActiveDocument(doc.Name)
arr = Draft.make_ortho_array(comp, v_x=App.Vector(0, 0, -365.76), v_y=App.Vector(0, 1, 0), v_z=App.Vector(0, 0, 1),
                             n_x=5, n_y=1, n_z=1, use_link=True)
arr.ExpandArray = False
doc.recompute()
bad = [(o.Name, o.State) for o in doc.Objects if "Invalid" in o.State or "Error" in str(o.State)]
say("invalid:", bad)
say("b5", b5.Shape.BoundBox, "b16", b16.Shape.BoundBox)
say("array", arr.Shape.BoundBox, len(arr.Shape.Solids))
for sol in arr.Shape.Solids:
    bb = sol.BoundBox
    say("  solid", round(bb.XMin, 1), round(bb.XMax, 1), round(bb.ZMin, 1), round(bb.ZMax, 1))
# Does a later edit of the rail (pp2: push b5's end out 152.4) still work inside the Part?
os._exit(0)
