import os, time
import FreeCAD as App
doc = App.openDocument(os.environ["FRAME_MODEL"])
pad = [o for o in doc.Objects if o.TypeId == "PartDesign::Pad"] or [o for o in doc.Objects if hasattr(o, "Height") or hasattr(o, "Length")]
o = pad[0]
prop = "Length" if hasattr(o, "Length") else "Height"
setattr(o, prop, float(getattr(o, prop)) + 3.0)
doc.recompute()
doc.save()
open(os.environ["FRAME_DONE"] + ".tmp", "w").write(repr(time.time()))
os.replace(os.environ["FRAME_DONE"] + ".tmp", os.environ["FRAME_DONE"])
print("FRAME OUTSIDE", o.Name, o.TypeId, prop, flush=True)
