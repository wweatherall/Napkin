"""H665: convert 203707's rail row (LinearPattern in attached, fitted b5) to a point row of a Part (rail + tenon),
changing no board's placement: Part at the origin, the array at the origin, stations at world offsets."""
import json, os, sys, tempfile
sys.path.insert(0, os.environ["H665_WORKER"])
from session import Session
from serve import run_sync
import FreeCAD as App
_out = open(os.environ.get("H665_OUT", "/dev/stdout"), "w")
def say(*a):
    print(*a, file=_out, flush=True)
ALL = json.load(open(os.path.expanduser("~/Documents/Napkin/Feedback/2026-12-19 203707/ops.json")))["ops"]
ops = ALL[:next(i for i, o in enumerate(ALL) if o["id"].startswith("nb9_")) + 1]
tmp = tempfile.mkdtemp()
s = Session(os.path.join(tmp, "m.FCStd"), fresh=True)
res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": tmp, "drawing": False, "name": "h665"})
m = s.model; doc = m.doc
b16 = m.body("b16_8280fec9910ec442bda33583c603ebec")
lp = next(o for o in doc.Objects if o.TypeId == "PartDesign::LinearPattern")
host = lp.getParentGeoFeatureGroup()
W = host.Placement
import Draft
App.setActiveDocument(doc.Name)
u = m.linear_row_axis_local(lp); gaps = m.linear_row_gaps(lp)
say("u", u, "gaps", gaps)
base = lp.BaseFeature
host.Tip = base
host.removeObject(lp); doc.removeObject(lp.Name)
host.AllowCompound = False
comp = doc.addObject("App::Part", "Component")
comp.addObject(host); comp.addObject(b16)
doc.recompute()
say("host still at", host.Placement, host.Shape.BoundBox)
stations = doc.addObject("Part::Compound", "Stations")
pts = []
acc = 0.0
for k in range(len(gaps) + 1):
    p = W.Rotation.multVec(u * acc)
    pts.append(Draft.make_point(p.x, p.y, p.z))
    if k < len(gaps): acc += gaps[k]
stations.Links = pts
doc.recompute()
pa = Draft.make_point_array(comp, stations, use_link=True)
pa.ExpandArray = False
comp.Visibility = False
doc.recompute()
say("invalid:", [(o.Name, o.State) for o in doc.Objects if "Invalid" in o.State])
for sol in pa.Shape.Solids:
    bb = sol.BoundBox; say("  solid", round(bb.XMin, 1), round(bb.XMax, 1), round(bb.ZMin, 1), round(bb.ZMax, 1))
os._exit(0)
