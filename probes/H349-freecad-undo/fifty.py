import FreeCAD
d=FreeCAD.newDocument("x"); o=d.addObject("App::FeatureTest","B")
print("default", d.MaxUndoStackSize)
d.MaxUndoStackSize=50
for i in range(60):
    d.openTransaction("t%d"%i); o.Integer=i; d.commitTransaction()
print("undo count", d.UndoCount)
