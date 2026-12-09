"""Probe H394: FreeCAD PartDesign::Body feature ordering when a Pad/Pocket is inserted before Fillet/Chamfer/Pipe."""
import FreeCAD as App
import Part
import Sketcher

V = App.Vector


def make_rect_sketch(body, name, x0, y0, x1, y1, placement=None):
    sk = body.newObject("Sketcher::SketchObject", name)
    if placement is not None:
        sk.Placement = placement
    p = [V(x0, y0, 0), V(x1, y0, 0), V(x1, y1, 0), V(x0, y1, 0)]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(p[i], p[(i + 1) % 4]), False)
    return sk


def tree_str(body):
    lines = [f"  Body.Tip = {body.Tip.Name if body.Tip else None}"]
    for o in body.Group:
        extra = ""
        if hasattr(o, "Base") and o.Base:
            extra = f" Base=({o.Base[0].Name}, {list(o.Base[1])})"
        elif hasattr(o, "Spine") and o.Spine:
            extra = f" Spine=({o.Spine[0].Name}, {list(o.Spine[1])})"
        elif hasattr(o, "BaseFeature") and o.BaseFeature:
            extra = f" BaseFeature={o.BaseFeature.Name}"
        valid = o.isValid() if hasattr(o, "isValid") else True
        solids = len(o.Shape.Solids) if hasattr(o, "Shape") and not o.Shape.isNull() else 0
        lines.append(f"    {o.Name} ({o.TypeId}) valid={valid} solids={solids}{extra}")
    return "\n".join(lines)


def make_board_with_top_fillet(doc, radius=4.0):
    body = doc.addObject("PartDesign::Body", "Board")
    sk = make_rect_sketch(body, "BaseSketch", 0, 0, 100, 60)
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sk
    pad.Length = 20.0
    pad.Refine = True
    body.Tip = pad
    doc.recompute()

    # Find the 4 top edges (z == 20)
    top_edges = []
    for i, e in enumerate(pad.Shape.Edges):
        if all(abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes):
            top_edges.append(f"Edge{i + 1}")
    fil = body.newObject("PartDesign::Fillet", "Fillet")
    fil.Base = (pad, top_edges)
    fil.Radius = radius
    body.Tip = fil
    doc.recompute()
    return body, pad, fil


def test_1_today_vs_before():
    print("=== 1. Today (Pad AFTER Fillet) vs Moved BEFORE Fillet ===")
    # 1a. Today: Pad on X+ face AFTER Fillet
    doc = App.newDocument("Today")
    body, pad, fil = make_board_with_top_fillet(doc)
    # Sketch on X=100 face (in local coords, normal +X: x_axis=(0,1,0), y_axis=(0,0,1), z_axis=(1,0,0))
    rot = App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "ZXY")
    # Build exact rotation matrix
    m = App.Matrix(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1)
    sk2 = make_rect_sketch(body, "PushSketch", 0, 0, 60, 16, App.Placement(V(100, 0, 0), App.Rotation(m)))
    pad2 = body.newObject("PartDesign::Pad", "PushPad")
    pad2.Profile = sk2
    pad2.Length = 20.0
    pad2.Refine = True
    body.Tip = pad2
    doc.recompute()
    print("TODAY (Pad after Fillet):")
    print(tree_str(body))
    print(f"  Tip Volume={body.Tip.Shape.Volume:.1f}, BBox X=[{body.Tip.Shape.BoundBox.XMin:.1f}, {body.Tip.Shape.BoundBox.XMax:.1f}]")
    App.closeDocument(doc.Name)

    # 1b. Moved BEFORE Fillet: insert Pad on X=100 face before Fillet
    doc = App.newDocument("Before")
    body, pad, fil = make_board_with_top_fillet(doc)
    old_edges = list(fil.Base[1])
    # Insert before Fillet by setting Tip to pad
    body.Tip = pad
    m = App.Matrix(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1)
    sk2 = make_rect_sketch(body, "PushSketch", 0, 0, 60, 20, App.Placement(V(100, 0, 0), App.Rotation(m)))
    pad2 = body.newObject("PartDesign::Pad", "PushPad")
    pad2.Profile = sk2
    pad2.Length = 20.0
    pad2.Refine = True
    body.Tip = pad2
    doc.recompute()

    # Check raw re-point with old edge names
    fil.Base = (pad2, old_edges)
    body.Tip = fil
    doc.recompute()
    print("\nBEFORE Fillet (keeping raw old EdgeN names):")
    print(tree_str(body))
    print(f"  Fillet valid={fil.isValid()}, Volume={fil.Shape.Volume:.1f}, BBox X=[{fil.Shape.BoundBox.XMin:.1f}, {fil.Shape.BoundBox.XMax:.1f}]")
    # Check which edges those old names actually point to on pad2!
    for en in old_edges:
        try:
            e = pad2.Shape.getElement(en)
            p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
            print(f"    raw {en} -> ({p0.x:.0f},{p0.y:.0f},{p0.z:.0f})-({p1.x:.0f},{p1.y:.0f},{p1.z:.0f})")
        except Exception as ex:
            print(f"    raw {en} -> ERROR {ex}")

    # Now re-resolve top edges on pad2 by geometry
    new_top = [f"Edge{i+1}" for i, e in enumerate(pad2.Shape.Edges)
               if all(abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    fil.Base = (pad2, new_top)
    doc.recompute()
    print("\nBEFORE Fillet (re-resolved top edges by geometry):")
    print(tree_str(body))
    print(f"  Fillet valid={fil.isValid()}, Volume={fil.Shape.Volume:.1f}, BBox X=[{fil.Shape.BoundBox.XMin:.1f}, {fil.Shape.BoundBox.XMax:.1f}]")
    App.closeDocument(doc.Name)


def test_2_pocket_notching_filleted_edge():
    print("\n=== 2. Pocket on top face that removes one filleted edge vs cuts a notch ===")
    doc = App.newDocument("Notch")
    body, pad, fil = make_board_with_top_fillet(doc, radius=4.0)
    # Pocket removing x in [80, 100], y in [0, 60], depth 20 (cuts off the X=100 end completely)
    body.Tip = pad
    sk = make_rect_sketch(body, "CutSketch", 80, 0, 100, 60, App.Placement(V(0, 0, 20), App.Rotation()))
    pock = body.newObject("PartDesign::Pocket", "Cut")
    pock.Profile = sk
    pock.Length = 20.0
    pock.Refine = True
    body.Tip = pock
    doc.recompute()
    print(f"  After Pocket [80..100]: BBox X=[{pock.Shape.BoundBox.XMin:.1f}, {pock.Shape.BoundBox.XMax:.1f}]")
    # Original 4 top edges were:
    # (0,0,20)-(100,0,20), (100,0,20)-(100,60,20), (100,60,20)-(0,60,20), (0,60,20)-(0,0,20)
    # After pocket removing [80..100]: the edge at x=100 is GONE (new edge is at x=80);
    # the two X edges are shortened to [0..80]; the x=0 edge is intact.
    kept_edges = [f"Edge{i+1}" for i, e in enumerate(pock.Shape.Edges)
                  if all(abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)
                  and not all(abs(v.Point.x - 80.0) < 1e-4 for v in e.Vertexes)]
    fil.Base = (pock, kept_edges)
    body.Tip = fil
    doc.recompute()
    print(f"  Keeping 3 surviving edges {kept_edges}: valid={fil.isValid()}, solids={len(fil.Shape.Solids)}, vol={fil.Shape.Volume:.1f}")
    App.closeDocument(doc.Name)


def test_3_fillet_no_longer_fits():
    print("\n=== 3. Push that makes Fillet too big (board thinned from 20 mm to 3 mm with R=4) ===")
    doc = App.newDocument("TooThin")
    body, pad, fil = make_board_with_top_fillet(doc, radius=4.0)
    body.Tip = pad
    # Cut 17 mm off the bottom (or top) so board is only 3 mm thick
    sk = make_rect_sketch(body, "ThinSketch", 0, 0, 100, 60, App.Placement(V(0, 0, 0), App.Rotation()))
    pock = body.newObject("PartDesign::Pocket", "ThinCut")
    pock.Profile = sk
    pock.Length = 17.0
    pock.Reversed = True
    pock.Refine = True
    body.Tip = pock
    doc.recompute()
    print(f"  After ThinCut: BBox Z=[{pock.Shape.BoundBox.ZMin:.1f}, {pock.Shape.BoundBox.ZMax:.1f}]")
    top_edges = [f"Edge{i+1}" for i, e in enumerate(pock.Shape.Edges)
                 if all(abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    fil.Base = (pock, top_edges)
    body.Tip = fil
    doc.recompute()
    print(f"  Fillet R=4 on 3mm board: isValid={fil.isValid()}, status={fil.getStatusString()!r}, shapeNull={fil.Shape.isNull()}")
    App.closeDocument(doc.Name)


def test_4_undo_restores_order():
    print("\n=== 4. Transaction Undo restores earlier feature order ===")
    doc = App.newDocument("UndoTest")
    doc.UndoMode = 1
    body, pad, fil = make_board_with_top_fillet(doc, radius=4.0)
    before_group = [o.Name for o in body.Group]
    before_tip = body.Tip.Name
    before_base = (fil.Base[0].Name, list(fil.Base[1]))
    before_vol = body.Tip.Shape.Volume

    doc.openTransaction("push_before_fillet")
    body.Tip = pad
    m = App.Matrix(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1)
    sk2 = make_rect_sketch(body, "PushSketch", 0, 0, 60, 20, App.Placement(V(100, 0, 0), App.Rotation(m)))
    pad2 = body.newObject("PartDesign::Pad", "PushPad")
    pad2.Profile = sk2
    pad2.Length = 20.0
    pad2.Refine = True
    body.Tip = pad2
    doc.recompute()
    new_top = [f"Edge{i+1}" for i, e in enumerate(pad2.Shape.Edges)
               if all(abs(v.Point.z - 20.0) < 1e-4 for v in e.Vertexes)]
    fil.Base = (pad2, new_top)
    body.Tip = fil
    doc.recompute()
    doc.commitTransaction()
    print(f"  After commit: Group={[o.Name for o in body.Group]}, Tip={body.Tip.Name}, Base={fil.Base[0].Name}, Vol={body.Tip.Shape.Volume:.1f}")

    doc.undo()
    doc.recompute()
    after_group = [o.Name for o in body.Group]
    after_tip = body.Tip.Name
    after_base = (fil.Base[0].Name, list(fil.Base[1]))
    after_vol = body.Tip.Shape.Volume
    print(f"  After undo:   Group={after_group}, Tip={after_tip}, Base={after_base[0]}, Vol={after_vol:.1f}")
    print(f"  Exact match:  group={before_group == after_group}, tip={before_tip == after_tip}, base={before_base == after_base}, vol={abs(before_vol - after_vol) < 1e-4}")
    App.closeDocument(doc.Name)


def test_5_push_on_rounded_face():
    print("\n=== 5. Push on a rounded (cylindrical) face ===")
    doc = App.newDocument("CylFace")
    body, pad, fil = make_board_with_top_fillet(doc, radius=4.0)
    cyl_faces = [f for f in fil.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
    print(f"  Cylindrical faces on filleted board: {len(cyl_faces)}")
    if cyl_faces:
        cf = cyl_faces[0]
        print(f"  Face[0] Surface={cf.Surface.TypeId}, planar={cf.Surface.TypeId == 'Part::GeomPlane'}")
    App.closeDocument(doc.Name)


test_1_today_vs_before()
test_2_pocket_notching_filleted_edge()
test_3_fillet_no_longer_fits()
test_4_undo_restores_order()
test_5_push_on_rounded_face()
