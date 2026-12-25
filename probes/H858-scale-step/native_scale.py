"""H858: how a Part::Scale can sit inside a board (a PartDesign::Body), in bare FreeCAD, no Napkin code.
Run: python3 tools/freecad_probe.py probes/H858-scale-step/native_scale.py"""
import os, sys, tempfile
import FreeCAD as App
import Part
import Sketcher
V = App.Vector
def say(*a): print("PROBE", *a, flush=True)
def box(s):
    b = s.optimalBoundingBox(False, False)
    return [round(x, 4) for x in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]
def look(tag, *objs):
    for o in objs:
        s = o.Shape
        say(f"  {tag} {o.Name}: {'NULL' if s.isNull() else (s.ShapeType, len(s.Solids), 'valid' if s.isValid() else 'INVALID', round(s.Volume, 3), box(s))} state={o.State} status={o.getStatusString()}")

def rims(p):
    out = []
    for i, e in enumerate(p.Shape.Edges, 1):
        try:
            if not e.Degenerated and e.isClosed(): out.append(f"Edge{i}")
        except Exception: pass
    return out

def ball(doc, body, r=20.0, c=(10, 0, 30)):
    sk = body.newObject("Sketcher::SketchObject", "Half")
    sk.Placement = App.Placement(V(*c), App.Rotation(V(1, 0, 0), 90.0))
    import math
    sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(), V(0, 0, 1), r), -math.pi / 2, math.pi / 2), False)
    sk.addGeometry(Part.LineSegment(V(0, r, 0), V(0, -r, 0)), False)
    rev = body.newObject("PartDesign::Revolution", "Revolution")
    rev.Profile = (sk, []); rev.ReferenceAxis = (sk, ["V_Axis"]); rev.Angle = 360
    return rev

def hole(doc, body, z=100.0, r=4.0, at=(10, 0), name="Cut"):
    sk = body.newObject("Sketcher::SketchObject", name + "Sketch")
    sk.Placement = App.Placement(V(at[0], at[1], z), App.Rotation())
    sk.addGeometry(Part.Circle(V(), V(0, 0, 1), r), False)
    p = body.newObject("PartDesign::Pocket", name)
    p.Profile = sk; p.Type = "ThroughAll"
    return p

def way_same_body():
    doc = App.newDocument("SameBody"); doc.UndoMode = 1
    body = doc.addObject("PartDesign::Body", "Body"); body.Placement = App.Placement(V(100, 0, 0), App.Rotation(V(0, 0, 1), 30))
    doc.openTransaction("ball"); rev = ball(doc, body); body.Tip = rev; doc.recompute(); doc.commitTransaction()
    look("made", rev, body)
    doc.openTransaction("scale")
    sc = doc.addObject("Part::Scale", "Scale"); sc.Base = rev; sc.Uniform = False
    sc.XScale, sc.YScale, sc.ZScale = 1, 1, 2
    fb = body.newObject("PartDesign::FeatureBase", "Scaled")
    say("group after newObject", [o.Name for o in body.Group], "tip", body.Tip.Name)
    try:
        fb.BaseFeature = sc
    except Exception as e: say("BaseFeature refused", e)
    say("body.BaseFeature", body.BaseFeature and body.BaseFeature.Name, "group", [o.Name for o in body.Group])
    body.Tip = fb
    doc.recompute(); doc.commitTransaction()
    look("scaled", rev, sc, fb, body)
    # anchor: does a Placement on the Scale survive?
    doc.openTransaction("anchor"); sc.Placement = App.Placement(V(0, 0, -30), App.Rotation()); doc.recompute(); look("moved Scale", sc, fb, body)
    sc.ZScale = 3; doc.recompute(); look("moved Scale, ZScale 3", sc, fb, body); doc.commitTransaction()
    doc.openTransaction("hole"); p = hole(doc, body); body.Tip = p; doc.recompute(); doc.commitTransaction()
    look("hole", p, body); say("hole.BaseFeature", p.BaseFeature and p.BaseFeature.Name)
    doc.openTransaction("fillet")
    f = body.newObject("PartDesign::Fillet", "Fillet")
    es = rims(p)
    f.Base = (p, es); f.Radius = 0.5; body.Tip = f; doc.recompute(); doc.commitTransaction()
    look(f"fillet {es}", f, body)
    say("undo names", doc.UndoNames)
    for _ in range(3): doc.undo(); 
    doc.recompute(); look("undone to scale", sc, fb, body)
    doc.redo(); doc.redo(); doc.redo(); doc.recompute(); look("redone", sc, body)
    ln = doc.addObject("App::Link", "Copy"); ln.LinkedObject = body; ln.Placement = App.Placement(V(0, 200, 0), App.Rotation())
    mr = doc.addObject("Part::Mirroring", "Mirror"); mr.Source = body; mr.Normal = V(1, 0, 0); doc.recompute()
    look("mirror", mr); say("  link", box(Part.getShape(ln)))
    path = os.path.join(tempfile.mkdtemp(), "a.FCStd"); doc.saveAs(path); App.closeDocument(doc.Name)
    doc = App.openDocument(path); body = doc.getObject("Body"); look("reopened", doc.getObject("Scale"), body)
    doc.getObject("Scale").ZScale = 1.5
    say("recomputed after reopen", doc.recompute()); look("factor edited", doc.getObject("Scale"), doc.getObject("Scaled"), body, doc.getObject("Mirror"))
    say("group", [(o.Name, o.TypeId) for o in body.Group], "in list of Scale", [o.Name for o in doc.getObject("Scale").InList])
    say("parent of Scale", doc.getObject("Scale").getParentGeoFeatureGroup())
    App.closeDocument(doc.Name)


def way_inner_body():
    """The board's first step moves to a Body of its own ("before scaling"); Part::Scale takes that Body; the board's
    Body starts from the Scale (FreeCAD's own base feature), and its later steps go on from there."""
    doc = App.newDocument("Inner"); doc.UndoMode = 1
    body = doc.addObject("PartDesign::Body", "Body"); body.Placement = App.Placement(V(100, 0, 0), App.Rotation(V(0, 0, 1), 30))
    doc.openTransaction("ball"); rev = ball(doc, body); body.Tip = rev; doc.recompute(); doc.commitTransaction()
    doc.openTransaction("hole"); p = hole(doc, body); body.Tip = p; doc.recompute(); doc.commitTransaction()
    doc.openTransaction("fillet"); f = body.newObject("PartDesign::Fillet", "Fillet"); f.Base = (p, rims(p)); f.Radius = 0.5
    body.Tip = f; doc.recompute(); doc.commitTransaction()
    look("before", rev, p, f, body)
    want = rev.Shape.copy()
    m = App.Matrix(); m.scale(V(1, 1, 2)); want = want.transformGeometry(m)
    say("  want (scaled about the board's origin)", round(want.Volume, 3), box(want))
    doc.openTransaction("scale")
    inner = doc.addObject("PartDesign::Body", "Before")
    moved = [rev.Profile[0], rev]
    for o in moved: body.removeObject(o)
    say("after removeObject: Cut.BaseFeature", p.BaseFeature and p.BaseFeature.Name)
    for o in moved: inner.addObject(o)
    inner.Tip = rev
    sc = doc.addObject("Part::Scale", "Scale"); sc.Base = inner; sc.Uniform = False
    sc.XScale, sc.YScale, sc.ZScale = 1, 1, 2
    body.BaseFeature = sc
    say("group", [o.Name for o in body.Group], "tip", body.Tip and body.Tip.Name, "Cut.BaseFeature", p.BaseFeature and p.BaseFeature.Name)
    fb = body.Group[0]
    p.BaseFeature = fb; f.Base = (p, f.Base[1]); body.Tip = f
    say("recompute", doc.recompute())
    look("scaled", rev, inner, sc, fb, p, f, body)
    say("placements: inner tip", rev.Placement, "Scale", sc.Placement, "fb", fb.Placement)
    f.Base = (p, rims(p)); doc.recompute(); look("fillet's edges taken again", f, body)
    doc.commitTransaction()
    doc.openTransaction("again"); sc.ZScale = 3; sc.XScale = 1.5
    fb.Placement = App.Placement(V(0, 0, -7), App.Rotation()); doc.recompute(); look("factors changed, moved by the FeatureBase", sc, fb, p, f, body); doc.commitTransaction()
    doc.openTransaction("uniform"); sc.Uniform = True; sc.UniformScale = 2; doc.recompute(); look("uniform", sc, fb, body)
    say("  face kinds", [type(x.Surface).__name__ for x in fb.Shape.Faces]); doc.commitTransaction()
    for _ in range(3): doc.undo()
    look("undone to before", rev, p, f, body); say("  group", [o.Name for o in body.Group], "BaseFeature", body.BaseFeature, "objects", [o.Name for o in doc.Objects])
    say("  recompute after undo", doc.recompute()); look("  recomputed", body)
    for _ in range(2): doc.redo()
    doc.recompute(); look("redone", doc.getObject("Scale"), body)
    ln = doc.addObject("App::Link", "Copy"); ln.LinkedObject = body; ln.Placement = App.Placement(V(0, 200, 0), App.Rotation())
    mr = doc.addObject("Part::Mirroring", "Mirror"); mr.Source = body; mr.Normal = V(1, 0, 0); doc.recompute()
    look("mirror", mr); say("  link", box(Part.getShape(ln)))
    path = os.path.join(tempfile.mkdtemp(), "a.FCStd"); doc.saveAs(path); App.closeDocument(doc.Name)
    doc = App.openDocument(path); body = doc.getObject("Body"); look("reopened", doc.getObject("Scale"), body)
    doc.getObject("Scale").ZScale = 1.5
    say("recomputed after reopen", doc.recompute()); look("factor edited", doc.getObject("Scale"), body, doc.getObject("Mirror"))
    lp = body.newObject("PartDesign::LinearPattern", "Row"); lp.Originals = []; 
    try:
        lp.TransformMode = "Whole shape"; lp.Direction = (doc.getObject("Half"), ["H_Axis"]); lp.Length = 200; lp.Occurrences = 3; body.AllowCompound = True; body.Tip = lp
        doc.recompute(); look("row", lp, body)
    except Exception as e: say("row failed", e)
    App.closeDocument(doc.Name)

def ellipse_pad():
    """A cylinder stretched across: an ellipse in the Pad's sketch, its two widths as dimensions."""
    doc = App.newDocument("Oval"); body = doc.addObject("PartDesign::Body", "Body")
    sk = body.newObject("Sketcher::SketchObject", "Oval")
    g = sk.addGeometry(Part.Ellipse(V(0, 0, 0), 30, 20), False)
    say("internal", sk.exposeInternalGeometry(g), [(k, type(x).__name__, sk.getConstruction(k)) for k, x in enumerate(sk.Geometry)])
    say([ (c.Type, c.First, c.FirstPos, c.Second, c.SecondPos) for c in sk.Constraints])
    sk.addConstraint(Sketcher.Constraint("Coincident", g, 3, -1, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 1))
    a = sk.addConstraint(Sketcher.Constraint("Distance", 1, 60.0)); sk.renameConstraint(a, "Length")
    b = sk.addConstraint(Sketcher.Constraint("Distance", 2, 40.0)); sk.renameConstraint(b, "Width")
    pad = body.newObject("PartDesign::Pad", "Pad"); pad.Profile = sk; pad.Length = 50; body.Tip = pad
    say("solve", sk.solve(), "dof", sk.solve() == 0 and sk.FullyConstrained); doc.recompute(); look("oval", pad)
    for name, value in (("Length", 80), ("Width", 70), ("Width", 100), ("Length", 40), ("Length", 100)):
        try:
            sk.setDatum(name, App.Units.Quantity(f"{value} mm")); doc.recompute(); look(f"{name}={value}", pad)
        except Exception as e: say(f"{name}={value} refused", e)
    App.closeDocument(doc.Name)

def ellipsoid():
    doc = App.newDocument("Egg"); body = doc.addObject("PartDesign::Body", "Body")
    e = body.newObject("PartDesign::AdditiveEllipsoid", "Egg"); say(e.PropertiesList)
    e.Radius1, e.Radius2, e.Radius3 = 30, 20, 25
    say("angles", e.Angle1, e.Angle2, e.Angle3); body.Tip = e; doc.recompute(); look("egg r1 30 r2 20 r3 25", e)
    say("faces", [type(x.Surface).__name__ for x in e.Shape.Faces])
    e.setExpression(".Placement.Base.z", "Radius1"); doc.recompute(); look("sits on 0", e)
    e.Radius1 = 50; doc.recompute(); look("radius1 50", e); body.Tip = e
    e.Radius1 = 10; doc.recompute(); look("radius1 10 (flat)", e)
    e.Radius3 = 0; doc.recompute(); look("radius3 0", e); e.Radius3 = 25
    p = hole(doc, body, at=(0, 0)); body.Tip = p; doc.recompute(); look("hole", p, body)
    App.closeDocument(doc.Name)

for f in (way_same_body, way_inner_body, ellipse_pad, ellipsoid):
    say("=====", f.__name__)
    try: f()
    except Exception as e:
        import traceback; say("FAILED", traceback.format_exc())
