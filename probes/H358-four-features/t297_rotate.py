"""T297: rotate. Placement rotation of a Body, a Link and an array copy about an axis through a point; polar copies."""
import math
from common import *
d = App.newDocument("t297")
def make_board(name, x=0):
    b = d.addObject("PartDesign::Body", name)
    sk = rect_sketch(b, 100, 50, App.Placement(V(x, 0, 0), App.Rotation()), name + " sk")
    p = b.newObject("PartDesign::Pad", name + " Pad"); p.Profile = sk; p.Length = 18
    d.recompute(); return b
def rotate_about(obj, centre, axis, ang):
    """Rotate obj's placement about the axis line through centre (world), the way a rotate tool would."""
    r = App.Placement(V(0, 0, 0), App.Rotation(axis, ang))
    # world rotation about centre: T(c) * R * T(-c) * placement
    rot = App.Placement(centre, App.Rotation()).multiply(r).multiply(App.Placement(centre * -1, App.Rotation()))
    obj.Placement = rot.multiply(obj.Placement)
b = make_board("Board")
cen = V(50, 25, 0); vol0 = b.Shape.Volume
# A. Rotate a Body 30 degrees about a vertical axis through a point
t = App.Placement(b.Placement); rotate_about(b, cen, V(0, 0, 1), 30); d.recompute()
print("A body rotate 30 about Z through centre: valid", b.Shape.isValid(), "vol same", abs(b.Shape.Volume - vol0) < 1e-6,
      "placement", b.Placement, "tip valid", b.Tip.isValid())
# the feature stack is untouched: the sketch placements are still body-local
print("   sketch local placement unchanged:", b.Group[0].Placement.Base, " pad Length still editable:", b.Tip.Length.Value)
# B. Rotate about a horizontal axis (tip it up): tilted board
rotate_about(b, V(0, 0, 0), V(1, 0, 0), 20); d.recompute()
print("B tilt 20 about X: valid", b.Shape.isValid(), "bbox z", round(b.Shape.BoundBox.ZMax, 2))
# C. Link to the board, rotate the link only; original stays
b.Placement = App.Placement(); d.recompute()
lk = d.addObject("App::Link", "BoardLink"); lk.LinkedObject = b; lk.Placement = App.Placement(V(200, 0, 0), App.Rotation()); d.recompute()
rotate_about(lk, V(250, 25, 0), V(0, 0, 1), 45); d.recompute()
print("C link rotate 45: original untouched", b.Placement.Rotation.Angle == 0, "link placement", lk.Placement,
      "link shape bbox", [round(x, 1) for x in (lk.Shape.BoundBox.XMin, lk.Shape.BoundBox.XMax)])
b.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(0, 0, 1), 10)); d.recompute()
print("   edit the original's pad after rotating the link: Length 30 ->", end=" ")
b.Tip.Length = 30; d.recompute(); print("link volume", round(lk.Shape.Volume, 1), "(expect", 100 * 50 * 30, ")"); b.Tip.Length = 18; d.recompute()
# D. PartDesign::PolarPattern inside the Body: rotated copies, kept live
b2 = make_board("PolarBoard", 200)
ax = b2.newObject("PartDesign::Line", "Axis"); ax.MapMode = "Deactivated"; ax.Placement = App.Placement(V(250, 25, 0), App.Rotation()); d.recompute()
pad2 = b2.Tip
pp = b2.newObject("PartDesign::PolarPattern", "Polar"); pp.Originals = [pad2]
pp.Axis = (ax, [""]); pp.Angle = 360; pp.Occurrences = 4
try:
    b2.Tip = pp; d.recompute(); print("D polar pattern 4x around a vertical axis: valid", pp.Shape.isValid(), "solids", len(pp.Shape.Solids), "vol", round(pp.Shape.Volume, 1))
    pp.Occurrences = 6; pp.Angle = 90; d.recompute(); print("   edit: 6 occurrences over 90 deg:", len(pp.Shape.Solids), "solids, valid", pp.Shape.isValid())
except Exception as e: print("D polar pattern FAILS", e)
# E. Draft PolarArray of a body (separate boards, Link array)
import Draft
App.setActiveDocument(d.Name)
b3 = make_board("DraftBase", 400)
try:
    arr = Draft.make_polar_array(b3, number=5, angle=180, center=V(450, 25, 0), use_link=True); d.recompute()
    print("E Draft polar array 5x/180deg: valid", arr.Shape.isValid(), "solids", len(arr.Shape.Solids), "ExpandArray", arr.ExpandArray,
          "NumberPolar", arr.NumberPolar, "Angle", arr.Angle, "Axis", arr.Axis, "Center", arr.Center)
    arr.NumberPolar = 7; d.recompute(); print("   edited to 7:", len(arr.Shape.Solids), "solids")
except Exception as e: print("E draft polar FAILS", e)
# F. Rotate a LinearPattern row (the array Napkin makes): rotate its host Body: pattern follows?
b4 = make_board("RowHost", 600)
pad4 = b4.Tip
lp = b4.newObject("PartDesign::LinearPattern", "Row"); lp.Originals = [pad4]; lp.Direction = (b4.Origin.OriginFeatures[1], [""]); lp.Length = 300; lp.Occurrences = 3
b4.Tip = lp; d.recompute()
v0 = lp.Shape.Volume; rotate_about(b4, V(600, 0, 0), V(0, 0, 1), 90); d.recompute()
print("F rotate a LinearPattern row's Body 90 about Z: valid", lp.Shape.isValid(), "vol same", abs(lp.Shape.Volume - v0) < 1e-6, "solids", len(lp.Shape.Solids), "bbox", [round(c) for c in (lp.Shape.BoundBox.XMin, lp.Shape.BoundBox.XMax, lp.Shape.BoundBox.YMin, lp.Shape.BoundBox.YMax)])
# G. Rotate one station inside an array? PartDesign pattern copies are all alike: report that
print("G a station of a LinearPattern has no Placement of its own; a rotated single copy needs a Link (detach) first")
# H. exact angle: a 90 degree rotation lands on integer coordinates?
b5 = make_board("Exact", 800); rotate_about(b5, V(800, 0, 0), V(0, 0, 1), 90); d.recompute()
bb = b5.Shape.BoundBox; print("H 90deg exactness: bbox", [round(c, 9) for c in (bb.XMin, bb.XMax, bb.YMin, bb.YMax)])
