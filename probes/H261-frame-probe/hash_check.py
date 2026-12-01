import os, sys
import FreeCAD as App
path = "scratch/frame_probe/source.FCStd"
def hashes():
    doc = App.openDocument(os.path.abspath(path))
    h = {o.Name: o.Shape.hashCode() for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull()}
    App.closeDocument(doc.Name)
    return h
a, b = hashes(), hashes()
print("HASHCHECK", len(a), "shapes,", sum(a[k] == b[k] for k in a), "kept their hashCode across a reopen", flush=True)
