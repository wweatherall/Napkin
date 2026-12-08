import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import FreeCAD as App, Part, Sketcher
from curve import bspline
doc=App.newDocument("x")
sk=doc.addObject("Sketcher::SketchObject","C")
sk.addGeometry(bspline([App.Vector(0,0,0),App.Vector(30,60,0),App.Vector(70,60,0),App.Vector(100,0,0)]),False)
sk.exposeInternalGeometry(0); sk.addConstraint(Sketcher.Constraint("Block",0)); doc.recompute()
print("EDGES",[type(e.Curve).__name__ for e in Part.getShape(sk).Edges], sk.GeometryCount)
