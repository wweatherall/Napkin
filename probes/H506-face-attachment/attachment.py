"""Measure native Body attachment through a new Tip and a stock thickness change."""
import sys
import tempfile
from pathlib import Path
import FreeCAD as App

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from session import Session

tmp = Path(tempfile.mkdtemp())
session = Session(str(tmp / "attachment.FCStd"), fresh=True)
ops = [
    dict(id="r", type="rect", plane=dict(origin=[30, 20, 0], normal=[0, 0, 1]), size=[100, 60]),
    dict(id="p", type="new_board", target=dict(rect="r"), body="b", distance=20),
]
session.sync(ops)
m = session.model
source = m.body("b")
stock = source.Tip
piece = m.doc.addObject("PartDesign::Body", "Rider")
print("NATIVE", piece.PropertiesList, flush=True)
if not hasattr(piece, "AttachmentSupport"):
    piece.addExtension("Part::AttachExtensionPython")
face = next(i for i, f in enumerate(source.Shape.Faces, 1) if f.normalAt(0, 0).z > 0.99)
piece.AttachmentSupport = [(source, "Face%d" % face)]
piece.MapMode = "FlatFace"
m.doc.recompute()
desired = App.Placement(App.Vector(70, 55, 20), App.Rotation())
piece.AttachmentOffset = piece.Placement.inverse().multiply(desired)
m.doc.recompute()

def show(stage):
    print(stage, piece.Placement, piece.AttachmentSupport, piece.State, flush=True)

show("INITIAL")
ops += [dict(id="sq", type="rect", size=[10, 10], plane=dict(on=dict(body="b", normal=[0, 0, 1], point=[35, 25, 20]))),
        dict(id="cut", type="push_pull", target=dict(rect="sq"), distance=-20, through=True)]
session.sync(ops)
show("CUT")
print("TOP", [i for i, f in enumerate(source.Shape.Faces, 1) if f.normalAt(0, 0).z > .99], flush=True)
stock.Length = 30
m.doc.recompute()
show("RESIZE")
