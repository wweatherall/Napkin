"""Probe H394 part 2: Chamfer, SubtractivePipe (profile_cut), and resize_stock with dress-ups staying last."""
import FreeCAD as App
import Part

V = App.Vector


def make_rect_sketch(body, name, x0, y0, x1, y1, placement=None):
    sk = body.newObject("Sketcher::SketchObject", name)
    if placement is not None:
        sk.Placement = placement
    p = [V(x0, y0, 0), V(x1, y0, 0), V(x1, y1, 0), V(x0, y1, 0)]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(p[i], p[(i + 1) % 4]), False)
    return sk


def test_6_chamfer_and_profile_pipe():
    print("=== 6. Stacked dress-ups: Fillet + Chamfer + SubtractivePipe ===")
    doc = App.newDocument("Stacked")
    body = doc.addObject("PartDesign::Body", "Board")
    sk = make_rect_sketch(body, "BaseSketch", 0, 0, 100, 60)
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sk
    pad.Length = 20.0
    pad.Refine = True
    body.Tip = pad
    doc.recompute()

    # 1) Fillet on top-front edge (y=0, z=20)
    e_front = [f"Edge{i+1}" for i, e in enumerate(pad.Shape.Edges)
               if all(abs(v.Point.y) < 1e-4 and abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    fil = body.newObject("PartDesign::Fillet", "Fillet")
    fil.Base = (pad, e_front)
    fil.Radius = 3.0
    body.Tip = fil
    doc.recompute()

    # 2) Chamfer on top-back edge (y=60, z=20)
    e_back = [f"Edge{i+1}" for i, e in enumerate(fil.Shape.Edges)
              if all(abs(v.Point.y - 60.0) < 1e-4 and abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    ch = body.newObject("PartDesign::Chamfer", "Chamfer")
    ch.Base = (fil, e_back)
    ch.Size = 3.0
    body.Tip = ch
    doc.recompute()

    # 3) SubtractivePipe (cove profile) on top-right edge (x=100, z=20)
    # Find edge at x=100, z=20 on ch.Shape (it's trimmed by fillet/chamfer at y=3..57)
    e_right = [f"Edge{i+1}" for i, e in enumerate(ch.Shape.Edges)
               if all(abs(v.Point.x - 100.0) < 1e-4 and abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    edge_obj = ch.Shape.getElement(e_right[0])
    p0 = edge_obj.Vertexes[0].Point
    # Build a simple triangular cutter sketch at x=100, z=20 facing -X, -Z
    # local_x = (-1, 0, 0), local_y = (0, 0, -1), local_z = (0, -1, 0)
    mat = App.Matrix(-1, 0, 0, 0, 0, 0, -1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    psk = body.newObject("Sketcher::SketchObject", "ProfileSketch")
    psk.MapMode = "Deactivated"
    psk.Placement = App.Placement(p0, App.Rotation(mat))
    pts = [V(4, 0, 0), V(0, 4, 0), V(-1, 4, 0), V(-1, -1, 0), V(4, -1, 0)]
    for i in range(len(pts)):
        psk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % len(pts)]), False)
    pipe = body.newObject("PartDesign::SubtractivePipe", "ProfilePipe")
    pipe.Profile = psk
    pipe.Spine = (ch, e_right)
    pipe.Mode = "Binormal"
    pipe.Binormal = V(0, 0, 1)
    pipe.Transition = "Right corner"
    body.Tip = pipe
    doc.recompute()
    print(f"  Before push: Group={[o.Name for o in body.Group]}, Tip={body.Tip.Name}, valid={pipe.isValid()}, vol={pipe.Shape.Volume:.1f}")

    # Now insert a Pad extending +X by +20 mm BEFORE all 3 dress-ups!
    body.Tip = pad
    m = App.Matrix(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1)
    sk2 = make_rect_sketch(body, "PushSketch", 0, 0, 60, 20, App.Placement(V(100, 0, 0), App.Rotation(m)))
    pad2 = body.newObject("PartDesign::Pad", "PushPad")
    pad2.Profile = sk2
    pad2.Length = 20.0
    pad2.Refine = True
    body.Tip = pad2
    doc.recompute()

    # Re-resolve Fillet -> Chamfer -> ProfilePipe in order!
    e_front2 = [f"Edge{i+1}" for i, e in enumerate(pad2.Shape.Edges)
                if all(abs(v.Point.y) < 1e-4 and abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    fil.Base = (pad2, e_front2)
    body.Tip = fil
    doc.recompute()

    e_back2 = [f"Edge{i+1}" for i, e in enumerate(fil.Shape.Edges)
               if all(abs(v.Point.y - 60.0) < 1e-4 and abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    ch.Base = (fil, e_back2)
    body.Tip = ch
    doc.recompute()

    # For ProfilePipe: the right edge moved from x=100 to x=120!
    e_right2 = [f"Edge{i+1}" for i, e in enumerate(ch.Shape.Edges)
                if all(abs(v.Point.x - 120.0) < 1e-4 and abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    # Notice: ProfileSketch must ALSO shift by +20 in X so it sits on the moved spine edge!
    psk.Placement.Base = psk.Placement.Base + V(20, 0, 0)
    pipe.Spine = (ch, e_right2)
    body.Tip = pipe
    doc.recompute()

    print(f"  After push:  Group={[o.Name for o in body.Group]}, Tip={body.Tip.Name}")
    print(f"  Fillet valid={fil.isValid()}, Chamfer valid={ch.isValid()}, Pipe valid={pipe.isValid()}, solids={len(pipe.Shape.Solids)}, BBox X=[{pipe.Shape.BoundBox.XMin:.1f}, {pipe.Shape.BoundBox.XMax:.1f}], vol={pipe.Shape.Volume:.1f}")
    App.closeDocument(doc.Name)


def test_7_resize_stock_with_fillet():
    print("\n=== 7. resize_stock (modifying BaseSketch) when Fillet is Tip ===")
    doc = App.newDocument("ResizeStock")
    body = doc.addObject("PartDesign::Body", "Board")
    sk = make_rect_sketch(body, "BaseSketch", 0, 0, 100, 60)
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sk
    pad.Length = 20.0
    pad.Refine = True
    body.Tip = pad
    doc.recompute()

    top_edges = [f"Edge{i+1}" for i, e in enumerate(pad.Shape.Edges)
                 if all(abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    fil = body.newObject("PartDesign::Fillet", "Fillet")
    fil.Base = (pad, top_edges)
    fil.Radius = 4.0
    body.Tip = fil
    doc.recompute()
    print(f"  Before resize: Tip={body.Tip.Name}, BBox Z=[{fil.Shape.BoundBox.ZMin:.1f}, {fil.Shape.BoundBox.ZMax:.1f}], vol={fil.Shape.Volume:.1f}")

    # Increase pad.Length from 20 to 30 directly!
    pad.Length = 30.0
    doc.recompute()
    print(f"  After pad.Length=30: valid={fil.isValid()}, BBox Z=[{fil.Shape.BoundBox.ZMin:.1f}, {fil.Shape.BoundBox.ZMax:.1f}], vol={fil.Shape.Volume:.1f}")
    App.closeDocument(doc.Name)


test_6_chamfer_and_profile_pipe()
test_7_resize_stock_with_fillet()
