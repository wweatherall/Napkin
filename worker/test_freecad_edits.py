# runner: none
"""What a person does to a Napkin model in FreeCAD, for tests (H836): a small cabinet, each kind of edit FreeCAD's
panels make to it (EDITS: board, edit, which board it changes), and `edit_in_freecad`, which makes one on a copy and
puts it back over the model. Used by test_come_back.py and test_actions_on_awkward_models.py."""
import os
import shutil

import FreeCAD as App
import Part
import Sketcher

V = App.Vector
T, W, D, H = 18, 600, 400, 720


def box(bid, origin, size, height):
    return [dict(id=bid + 'r', type='rect', plane=dict(normal=[0, 0, 1], origin=list(origin)), corner=[0, 0],
                 size=list(size)),
            dict(id=bid + 'p', type='new_board', target=dict(rect=bid + 'r'), distance=height, body=bid)]


def cabinet():
    out = []
    out += box('left', (0, 0, 0), (T, D), H)
    out += box('right', (W - T, 0, 0), (T, D), H)
    out += box('bottom', (T, 0, 0), (W - 2 * T, D), T)
    out += box('top', (T, 0, H - T), (W - 2 * T, D), T)
    out += [dict(id='shr', type='rect', plane=dict(on=dict(body='left', normal=[1, 0, 0], point=[T, 10, 350])),
                 size=[380, T]),
            dict(id='shp', type='new_board', target=dict(rect='shr'), distance=W - 2 * T, body='shelf',
                 to_face=dict(normal=[-1, 0, 0], point=[W - T, 200, 360], body='right'))]
    out += [dict(id='nr', type='rect', plane=dict(on=dict(body='top', normal=[0, 0, 1], point=[280, 5, H])),
                 size=[40, 20]),
            dict(id='np', type='push_pull', target=dict(rect='nr'), distance=-6)]
    return out


# ---------------- what a person does in FreeCAD ----------------
def body_of(doc, bid):
    return next(o for o in doc.Objects if o.TypeId == "PartDesign::Body" and getattr(o, "BodyId", "") == bid)


def feature(doc, bid, type_id, nth=0):
    return [o for o in body_of(doc, bid).Group if o.TypeId == type_id][nth]


def face_named(obj, normal):
    n, best = V(*normal), None
    for i, f in enumerate(obj.Shape.Faces, 1):
        try:
            if f.normalAt(*f.Surface.parameter(f.CenterOfMass)).getAngle(n) > 1e-6:
                continue
        except Exception:
            continue
        if best is None or f.Area > best[2].Area:
            best = (0, f"Face{i}", f)
    return best[1], best[2]


def sketch_on(doc, bid, feat, face):
    sk = body_of(doc, bid).newObject("Sketcher::SketchObject", "Sketch")
    sk.AttachmentSupport = [(feat, face)]
    sk.MapMode = "FlatFace"
    doc.recompute()
    return sk


def pad_length(doc):
    feature(doc, "left", "PartDesign::Pad").Length = 760


def sketch_datum(doc):
    feature(doc, "bottom", "Sketcher::SketchObject").setDatum("Width", App.Units.Quantity("380 mm"))


def pocket(doc):                       # 100 x 30, 6 deep, on the left side's outer face
    pad = feature(doc, "left", "PartDesign::Pad")
    name, f = face_named(pad, (-1, 0, 0))
    sk = sketch_on(doc, "left", pad, name)
    bb = f.BoundBox
    inv = sk.getGlobalPlacement().inverse()
    p = [V(bb.XMin, bb.YMin + 100, bb.ZMin + 600), V(bb.XMin, bb.YMin + 200, bb.ZMin + 600),
         V(bb.XMin, bb.YMin + 200, bb.ZMin + 630), V(bb.XMin, bb.YMin + 100, bb.ZMin + 630)]
    q = [inv.multVec(v) for v in p]
    q = [V(v.x, v.y, 0) for v in q]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(q[i], q[(i + 1) % 4]))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
    feat = body_of(doc, "left").newObject("PartDesign::Pocket", "Pocket")
    feat.Profile = sk
    feat.Length = 6


def hole(doc):                         # 5 mm, 12 deep, in the left side's inner face
    pad = feature(doc, "left", "PartDesign::Pad")
    name, f = face_named(pad, (1, 0, 0))
    sk = sketch_on(doc, "left", pad, name)
    bb = f.BoundBox
    c = sk.getGlobalPlacement().inverse().multVec(V(bb.XMax, bb.YMin + 50, bb.ZMin + 300))
    sk.addGeometry(Part.Circle(V(c.x, c.y, 0), V(0, 0, 1), 2.5))
    sk.addConstraint(Sketcher.Constraint("Diameter", 0, 5))
    feat = body_of(doc, "left").newObject("PartDesign::Hole", "Hole")
    feat.Profile = (sk, [""])
    feat.Diameter, feat.DepthType, feat.Depth = 5, "Dimension", 12
    feat.Threaded, feat.DrillPoint = False, "Flat"


def pointed_hole(doc):                 # FreeCAD's own default bottom: Napkin's blind holes are flat (H837)
    hole(doc)
    feature(doc, "left", "PartDesign::Hole").DrillPoint = "Angled"


def countersunk_hole(doc):             # read with its countersink (H837)
    hole(doc)
    h = feature(doc, "left", "PartDesign::Hole")
    h.DepthType, h.HoleCutType, h.HoleCutCustomValues = "ThroughAll", "Countersink", True
    h.HoleCutDiameter, h.HoleCutCountersinkAngle = 10, 90


def front_top_edge(tip, back=False):
    bb = tip.Shape.BoundBox
    y = bb.YMax if back else bb.YMin
    want = {tuple(round(c, 4) for c in (bb.XMin, y, bb.ZMax)), tuple(round(c, 4) for c in (bb.XMax, y, bb.ZMax))}
    return next(f"Edge{i}" for i, e in enumerate(tip.Shape.Edges, 1)
                if {tuple(round(c, 4) for c in v.Point) for v in e.Vertexes} == want)


def fillet(doc):                       # the top's front upper edge, 3 mm
    b = body_of(doc, "top")
    tip = b.Tip
    edge = front_top_edge(tip)
    fil = b.newObject("PartDesign::Fillet", "Fillet")
    fil.Base = (tip, [edge])
    fil.Radius = 3


def chamfer(kind, size2=None, flip=False):
    """The top's back upper edge (away from its notch) chamfered as FreeCAD's panel makes it: 3 mm, and a second size
    or an angle (H837)."""
    def edit(doc):
        b = body_of(doc, "top")
        tip = b.Tip
        ch = b.newObject("PartDesign::Chamfer", "Chamfer")
        ch.Base = (tip, [front_top_edge(tip, back=True)])
        ch.ChamferType = kind
        ch.Size = 3
        if kind == "Two distances":
            ch.Size2 = size2
        elif kind == "Distance and Angle":
            ch.Angle = size2
        ch.FlipDirection = flip
    return edit


def move(doc):                         # the right side 100 mm outward
    b = body_of(doc, "right")
    b.Placement = App.Placement(b.Placement.Base + V(100, 0, 0), b.Placement.Rotation)


def rename(doc):
    body_of(doc, "shelf").Label = "Shelf 1"


def delete_notch(doc):                 # the top's notch (its Pocket and sketch) deleted
    b = body_of(doc, "top")
    pk = feature(doc, "top", "PartDesign::Pocket")
    sks = [o for o in b.Group if o.TypeId == "Sketcher::SketchObject"]
    names = [pk.Name, sks[-1].Name]
    b.Tip = pk.BaseFeature
    pk.BaseFeature.Visibility = True    # as FreeCAD's window shows the step below a deleted one
    for name in names:
        if doc.getObject(name) is not None:
            b.removeObject(doc.getObject(name))
            doc.removeObject(name)


def tied_length(doc):                  # typing a value over a tied Length drops its expression, as FreeCAD's panel does
    pad = feature(doc, "shelf", "PartDesign::Pad")
    pad.setExpression("Length", None)
    pad.Length = 500


def thickness(doc):                    # no Napkin action for it
    b = body_of(doc, "bottom")
    name, _ = face_named(b.Tip, (0, 0, 1))
    th = b.newObject("PartDesign::Thickness", "Thickness")
    th.Base = (b.Tip, [name])
    th.Value = 6


def mixed(doc):
    pad_length(doc)
    thickness(doc)


EDITS = [("pad_length", pad_length, "left"), ("sketch_datum", sketch_datum, "bottom"), ("pocket", pocket, "left"),
         ("hole", hole, "left"), ("fillet", fillet, "top"), ("move", move, "right"), ("rename", rename, "shelf"),
         ("delete", delete_notch, "top"), ("tied_length", tied_length, "shelf"),
         ("countersunk_hole", countersunk_hole, "left"), ("chamfer_equal", chamfer("Equal distance"), "top"),
         ("chamfer_3x10", chamfer("Two distances", 10), "top"),
         ("chamfer_3x10_flipped", chamfer("Two distances", 10, True), "top"),
         ("chamfer_3_at_30", chamfer("Distance and Angle", 30), "top"),
         ("chamfer_3_at_30_flipped", chamfer("Distance and Angle", 30, True), "top")]




def edit_in_freecad(path, fn):
    """The person's edit: open a copy of the file, change it, save it, put it back over the model. Returns FreeCAD's
    solid of each board."""
    work = path + ".fc.FCStd"
    shutil.copyfile(path, work)
    doc = App.openDocument(work)
    fn(doc)
    doc.recompute()
    doc.save()
    shapes = {getattr(o, "BodyId", ""): o.Shape.copy() for o in doc.Objects
              if o.TypeId == "PartDesign::Body" and getattr(o, "BodyId", "")}
    App.closeDocument(doc.Name)
    shutil.copyfile(work, path)
    os.remove(work)
    return shapes
