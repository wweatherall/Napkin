"""H858: what kinds of faces and edges a Part::Scale leaves, and whether a sweep's outside path survives it.
Run: python3 tools/freecad_probe.py probes/H858-scale-step/kinds.py"""
from collections import Counter
import FreeCAD as App
import Part
V = App.Vector
def say(*a): print("PROBE", *a, flush=True)
def kinds(s):
    def k(x, attr):
        try: return type(getattr(x, attr)).__name__
        except Exception as e: return "?"
    return dict(Counter(k(f, "Surface") for f in s.Faces)), dict(Counter(k(e, "Curve") for e in s.Edges))
def box(s):
    b = s.optimalBoundingBox(False, False); return [round(x, 4) for x in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]
doc = App.newDocument("K")
b = doc.addObject("PartDesign::Body", "Body")
def outline(z, w, h, r=0):
    sk = b.newObject("Sketcher::SketchObject", "S"); sk.Placement = App.Placement(V(0, 0, z), App.Rotation())
    if r: sk.addGeometry(Part.Circle(V(), V(0, 0, 1), r), False)
    else:
        p = [V(-w, -h), V(w, -h), V(w, h), V(-w, h)]
        for i in range(4): sk.addGeometry(Part.LineSegment(p[i], p[(i + 1) % 4]), False)
    return sk
def loft(ruled, *secs):
    l = b.newObject("PartDesign::AdditiveLoft", "Loft"); l.Profile = secs[0]; l.Sections = list(secs[1:]); l.Ruled = ruled; l.BaseFeature = None
    doc.recompute(); return l
cases = {"2 rects": loft(False, outline(0, 20, 20), outline(60, 10, 10)), "3 rects smooth": loft(False, outline(0, 20, 20), outline(30, 8, 8), outline(60, 10, 10)),
         "rect to circle": loft(False, outline(0, 20, 20), outline(60, 0, 0, 10))}
pad = b.newObject("PartDesign::Pad", "Pad"); pad.Profile = outline(0, 20, 10); pad.Length = 30; pad.BaseFeature = None; doc.recompute(); cases["pad"] = pad
for name, src in cases.items():
    for f in ((1, 1, 2), (2, 1, 1), (2, 2, 1)):
        sc = doc.addObject("Part::Scale", "Scale"); sc.Base = src; sc.Uniform = False; sc.XScale, sc.YScale, sc.ZScale = f; doc.recompute()
        if f == (1, 1, 2): say(name, "before", round(src.Shape.Volume, 4), kinds(src.Shape))
        say(name, f, round(sc.Shape.Volume, 4), kinds(sc.Shape), "planes found", [bool(x.findPlane()) for x in sc.Shape.Faces], box(sc.Shape))
        if f == (1, 1, 2):
            c = doc.addObject("PartDesign::Body", "After"); c.BaseFeature = sc; doc.recompute(); say("   FeatureBase", kinds(c.Tip.Shape))
            for prop in ("Refine",): say("   Scale has", [p for p in sc.PropertiesList if "efine" in p or "imple" in p])
            r = doc.addObject("Part::Refine", "Refined"); r.Source = sc; doc.recompute(); say("   Part::Refine", kinds(r.Shape))
            s = sc.Shape.copy()
            try: say("   removeSplitter", kinds(s.removeSplitter()))
            except Exception as e: say("   removeSplitter", e)
            sc.Uniform = True; sc.UniformScale = 2; doc.recompute(); say("   Uniform", kinds(sc.Shape))
# a sweep whose path is a loose drawing; its Body is turned and moved; the Scale reads it through a Link that drops the Body's placement
d = App.newDocument("Sweep")
path = d.addObject("Sketcher::SketchObject", "Path"); path.Placement = App.Placement(V(100, 0, 0), App.Rotation(V(1, 0, 0), 90)); path.addGeometry(Part.LineSegment(V(0, 0, 0), V(0, 50, 0)), False)
B0 = App.Placement(V(100, 0, 0), App.Rotation(V(0, 0, 1), 30))
inner = d.addObject("PartDesign::Body", "Before"); inner.Placement = B0
prof = inner.newObject("Sketcher::SketchObject", "Profile"); p = [V(-10, -5), V(10, -5), V(10, 5), V(-10, 5)]
for i in range(4): prof.addGeometry(Part.LineSegment(p[i], p[(i + 1) % 4]), False)
sb = inner.newObject("PartDesign::SubShapeBinder", "Spine"); sb.Support = [(path, ("Edge1",))]; d.recompute()
pipe = inner.newObject("PartDesign::AdditivePipe", "Sweep"); pipe.Profile = prof; pipe.Spine = (sb, ["Edge1"]); inner.Tip = pipe; d.recompute()
say("sweep", pipe.Shape.isNull() or (round(pipe.Shape.Volume, 3), box(pipe.Shape)), "body", box(inner.Shape))
ln = d.addObject("App::Link", "Local"); ln.LinkedObject = inner; ln.LinkTransform = False
sc = d.addObject("Part::Scale", "Scale"); sc.Base = ln; sc.Uniform = False; sc.XScale, sc.YScale, sc.ZScale = 2, 1, 1
out = d.addObject("PartDesign::Body", "Board"); out.BaseFeature = sc; out.Placement = B0; d.recompute()
say("scaled through the Link", round(sc.Shape.Volume, 3), box(sc.Shape), "base", box(out.Tip.Shape), sc.getStatusString())
path.delGeometry(0); path.addGeometry(Part.LineSegment(V(0, 0, 0), V(0, 80, 0)), False); d.recompute()
say("path lengthened to 80", box(sc.Shape), box(out.Tip.Shape))
out.Placement = App.Placement(V(0, 500, 0), App.Rotation()); d.recompute(); say("board moved", box(out.Tip.Shape), box(out.Shape))
