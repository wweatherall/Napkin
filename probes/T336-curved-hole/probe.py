"""Run with python3 tools/freecad_probe.py probes/T336-curved-hole/probe.py."""
from pathlib import Path
import sys, tempfile
import FreeCAD as App
import Part, Sketcher

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from session import Session

V = App.Vector
normal = V(.6, .8, 0)
point = normal * 30 + V(0, 0, 40)
with tempfile.TemporaryDirectory() as temp:
    for cut in ("None", "Countersink"):
        doc = App.newDocument("Probe")
        body = doc.addObject("PartDesign::Body", "Body")
        cylinder = body.newObject("PartDesign::AdditiveCylinder", "Cylinder")
        cylinder.Radius, cylinder.Height = 30, 80
        doc.recompute()
        sketch = body.newObject("Sketcher::SketchObject", "Point")
        sketch.Placement = App.Placement(point, App.Rotation(V(0, 0, 1), normal))
        sketch.addGeometry(Part.Point(V()), False)
        hole = body.newObject("PartDesign::Hole", "Hole")
        hole.Profile = sketch
        hole.ThreadType = "None"
        hole.Diameter, hole.DepthType = 4.4, "ThroughAll"
        hole.HoleCutType = cut
        if cut != "None":
            hole.HoleCutCustomValues = True
            hole.HoleCutDiameter = 8.1
            hole.HoleCutCountersinkAngle = 82
        doc.recompute()
        volume = cylinder.Shape.Volume - hole.Shape.Volume
        print("NATIVE", cut, hole.State, "removed mm3", volume, flush=True)
        assert hole.isValid() and hole.Shape.isValid() and len(hole.Shape.Solids) == 1
        assert not hole.Shape.isInside(V(0, 0, 40), .001, True)
        assert hole.Shape.isInside(V(0, 0, 45), .001, True)
        file = str(Path(temp) / (cut + ".FCStd"))
        doc.saveAs(file)
        App.closeDocument(doc.Name)
        doc = App.openDocument(file)
        doc.recompute()
        assert abs(doc.Cylinder.Shape.Volume - doc.Hole.Shape.Volume - volume) < .001
        App.closeDocument(doc.Name)
    session = Session(str(Path(temp) / "control.FCStd"), fresh=True)
    ops = [dict(type="circle", plane=dict(origin=[0,0,0], normal=[0,0,1]), radius=30, id="c1"),
           dict(type="new_board", target=dict(rect="c1"), distance=80, body="b1", id="nb1")]
    for p,n in [([18,24,40],[.6,.8,0]), ([0,0,80],[0,0,1])]:
        op = dict(type="hole", id="h1", face=dict(body="b1", normal=n, point=p), center=p,
                  diameter=4.4, depth_type="through", cut_type="countersink", cut_diameter=8.1, cut_angle=82)
        session.sync(ops + [op])
        print("NAPKIN", p, session.status()[-1], flush=True)
        session.sync(ops)
    session.close()
