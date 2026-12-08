"""Probe PartDesign::PolarPattern and Draft.make_polar_array angles, Reversed, and overlap behaviour."""
import os
import sys
import FreeCAD as App
import Draft

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "H358-four-features"))
from common import V, rect_sketch

d = App.newDocument("h371_probe")


def make_board(name, x=100, y=0, w=40, h=20):
    b = d.addObject("PartDesign::Body", name)
    sk = rect_sketch(b, w, h, App.Placement(V(x, y, 0), App.Rotation()), name + " sk")
    p = b.newObject("PartDesign::Pad", name + " Pad")
    p.Profile = sk
    p.Length = 18
    d.recompute()
    return b


def solid_centers(shape):
    return [(round(s.CenterOfMass.x, 2), round(s.CenterOfMass.y, 2)) for s in shape.Solids]


# 1. PolarPattern: 6 over 90 deg
b1 = make_board("P1")
ax1 = b1.newObject("PartDesign::Line", "Axis1")
ax1.MapMode = "Deactivated"
ax1.Placement = App.Placement(V(0, 0, 0), App.Rotation())
pp1 = b1.newObject("PartDesign::PolarPattern", "Polar1")
pp1.Originals = [b1.Tip]
pp1.Axis = (ax1, [""])
pp1.Angle = 90
pp1.Occurrences = 6
b1.Tip = pp1
d.recompute()
print("PP 6 over 90:", len(pp1.Shape.Solids), solid_centers(pp1.Shape))

# 2. PolarPattern: 4 over 360 deg
pp1.Angle = 360
pp1.Occurrences = 4
d.recompute()
print("PP 4 over 360:", len(pp1.Shape.Solids), solid_centers(pp1.Shape))

# 3. PolarPattern: Reversed = True, Angle = 90, Occurrences = 4
pp1.Angle = 90
pp1.Occurrences = 4
pp1.Reversed = True
d.recompute()
print("PP 4 over 90 Reversed=True:", len(pp1.Shape.Solids), solid_centers(pp1.Shape))

# 4. PolarPattern: negative Angle?
try:
    pp1.Reversed = False
    pp1.Angle = -90
    d.recompute()
    print("PP Angle=-90:", pp1.Angle.Value, len(pp1.Shape.Solids), solid_centers(pp1.Shape))
except Exception as e:
    print("PP Angle=-90 raised:", e)

# 5. PolarPattern: overlapping copies
b2 = make_board("P2", x=0, y=0, w=100, h=50)
ax2 = b2.newObject("PartDesign::Line", "Axis2")
ax2.MapMode = "Deactivated"
ax2.Placement = App.Placement(V(50, 25, 0), App.Rotation())
pp2 = b2.newObject("PartDesign::PolarPattern", "Polar2")
pp2.Originals = [b2.Tip]
pp2.Axis = (ax2, [""])
pp2.Angle = 30
pp2.Occurrences = 3
b2.Tip = pp2
d.recompute()
print("PP overlapping:", "valid=", pp2.Shape.isValid(), "solids=", len(pp2.Shape.Solids), "status=", pp2.State)

# 6. Draft.make_polar_array
App.setActiveDocument(d.Name)
b3 = make_board("D1", x=100, y=0, w=40, h=20)
arr = Draft.make_polar_array(b3, number=6, angle=90, center=V(0, 0, 0), use_link=True)
d.recompute()
print("Draft 6 over 90:", len(arr.Shape.Solids), solid_centers(arr.Shape))

arr.NumberPolar = 4
arr.Angle = 360
d.recompute()
print("Draft 4 over 360:", len(arr.Shape.Solids), solid_centers(arr.Shape))

arr.NumberPolar = 4
arr.Angle = -90
d.recompute()
print("Draft 4 over -90:", arr.Angle.Value, len(arr.Shape.Solids), solid_centers(arr.Shape))
