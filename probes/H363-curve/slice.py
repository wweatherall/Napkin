import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import FreeCAD as App, Part
from curve import bspline
from BOPTools.SplitAPI import slice
P=[[1200,0,0],[1230,60,0],[1270,60,0],[1300,0,0]]
c=bspline([App.Vector(*p) for p in P]); e=c.toShape()
ln=Part.makeLine(App.Vector(1300,0,0),App.Vector(1200,0,0))
d=App.Vector(-1,0,0)
a=App.Vector(1300,0,0);b=App.Vector(1200,0,0)
tl=Part.makeLine(b+(b-a).normalize()*-300 if False else App.Vector(1500,0,0), App.Vector(1000,0,0))
sheet=Part.Face(Part.makePolygon([App.Vector(1000,-200,0),App.Vector(1500,-200,0),App.Vector(1500,200,0),App.Vector(1000,200,0),App.Vector(1000,-200,0)]))
pieces=slice(sheet,[e,tl],"Split",0.001).Faces
print(len(pieces),[ (round(f.Area,1), [type(x.Curve).__name__ for x in f.Edges]) for f in pieces])
