"""Probe PolarPattern and Draft.make_polar_array with non-identity Placement."""
import os
import sys
import FreeCAD as App
import Draft

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "H358-four-features"))
from common import V, rect_sketch

d = App.newDocument("h371_pl")


def make_board(name, placement=None):
    b = d.addObject("PartDesign::Body", name)
    sk = rect_sketch(b, 40, 20, App.Placement(V(100, 0, 0), App.Rotation()), name + " sk")
    p = b.newObject("PartDesign::Pad", name + " Pad")
    p.Profile = sk
    p.Length = 18
    if placement is not None:
        b.Placement = placement
    d.recompute()
    return b


# 1. Body rotated 90 deg around Z, placed at (50, 50, 0)
pl = App.Placement(V(50, 50, 0), App.Rotation(V(0, 0, 1), 90))
b1 = make_board("P1", pl)
world_centre = V(50, 50, 0)
world_axis = V(0, 0, 1)
local_centre = pl.inverse().multVec(world_centre)
local_axis = pl.Rotation.inverted().multVec(world_axis)

ax1 = b1.newObject("PartDesign::Line", "Axis1")
ax1.MapMode = "Deactivated"
ax1.Placement = App.Placement(local_centre, App.Rotation(V(0, 0, 1), local_axis))
pp1 = b1.newObject("PartDesign::PolarPattern", "Polar1")
pp1.Originals = [b1.Tip]
pp1.Axis = (ax1, [""])
pp1.Angle = 90
pp1.Occurrences = 3
b1.Tip = pp1
d.recompute()
print("PP placed:", [(round(s.CenterOfMass.x, 1), round(s.CenterOfMass.y, 1)) for s in pp1.Shape.Solids])

# 2. Draft PolarArray on placed board
App.setActiveDocument(d.Name)
b2 = make_board("D1", App.Placement())
b2.Visibility = False
arr = Draft.make_polar_array(b2, number=3, angle=90, center=local_centre, use_link=True)
arr.Axis = local_axis
arr.Placement = pl
arr.ExpandArray = False
d.recompute()
print("Draft placed:", [(round(s.CenterOfMass.x, 1), round(s.CenterOfMass.y, 1)) for s in arr.Shape.Solids])
