"""H736: which native object joins path pieces whose ends miss by up to TOL, and recomputes without Napkin?"""
import FreeCAD as App
import Part

V = App.Vector

def build(gap, how):
    doc = App.newDocument("p")
    a = doc.addObject("Part::Feature", "A")
    a.Shape = Part.makeLine(V(0, 0, 0), V(0, 0, 50))
    b = doc.addObject("Part::Feature", "B")
    b.Shape = Part.Arc(V(0, 0, 50 + gap), V(17.573593, 0, 92.426407), V(60, 0, 110)).toShape()
    body = doc.addObject("PartDesign::Body", "Body")
    prof = body.newObject("Sketcher::SketchObject", "Prof")
    for p, q in [((-5, -5), (5, -5)), ((5, -5), (5, 5)), ((5, 5), (-5, 5)), ((-5, 5), (-5, -5))]:
        prof.addGeometry(Part.LineSegment(V(*p, 0), V(*q, 0)), False)
    sb = body.newObject("PartDesign::SubShapeBinder", "Spine")
    sb.Support = [(a, ("Edge1",)), (b, ("Edge1",))]
    if how == "fuse":
        sb.Fuse = True
    doc.recompute()
    pipe = body.newObject("PartDesign::AdditivePipe", "Sweep")
    pipe.Profile = prof
    pipe.Spine = (sb, ["Edge1", "Edge2"])
    pipe.Transition = "Right corner"
    doc.recompute()
    ok = not pipe.Shape.isNull() and pipe.Shape.isValid() and len(pipe.Shape.Solids) == 1 and "Invalid" not in pipe.State
    print("RESULT", gap, how, "wires", len(sb.Shape.Wires), "edges", len(sb.Shape.Edges), "ok", ok,
          round(pipe.Shape.Volume, 3) if not pipe.Shape.isNull() else None, pipe.State, flush=True)
    App.closeDocument(doc.Name)

for gap in (0, 1e-8, 1e-6, 1e-4, 1e-3, 5e-3, 9e-3):
    for how in ("plain", "fuse"):
        try:
            build(gap, how)
        except Exception as e:
            print("RESULT", gap, how, "EXC", e, flush=True)
