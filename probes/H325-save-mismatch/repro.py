"""Reproduce H325: export() tessellates curved shapes at 0.1 mm deflection, shifting Shape.BoundBox in the live doc."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "worker"))

import FreeCAD as App
import save_check
from session import Session

tmp = tempfile.mkdtemp(prefix="h325-probe-")
model_path = os.path.join(tmp, "circle_board.FCStd")
ops = [
    {"type": "circle", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]},
     "radius": 130.0, "id": "c1"},
    {"type": "new_board", "target": {"rect": "c1"}, "distance": 310.0, "body": "b1", "id": "nb1"},
]

sess = Session(model_path, fresh=True)
sess.sync(ops)
before_export = save_check.summarize(sess.doc)
sess.export(os.path.join(tmp, "out"))
after_export = save_check.summarize(sess.doc)
sess.save()
sess.close()

reopened = App.openDocument(model_path, hidden=True)
reopen_sum = save_check.summarize(reopened)
App.closeDocument(reopened.Name)

print("Before export:", before_export)
print("After export :", after_export)
print("Reopened     :", reopen_sum)
print("Diffs        :", save_check.compare(after_export, reopen_sum))
