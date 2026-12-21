"""Render two FreeCAD GUI screenshots of one mitred frame corner (H730):
  1. probes/H730-challenge/corner_both.png — both stile and rail shown
  2. probes/H730-challenge/corner_stile_only.png — rail hidden, exposing the stile's mitre pocket

Run via:
  python3 tools/freecad_probe.py --gui probes/H730-challenge/corner_both.png probes/H730-challenge/render_corner.py
"""
import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "worker"))

import FreeCAD as App
import FreeCADGui as Gui
from PySide6 import QtWidgets
from session import Session


def face(b, n, p):
    return {"body": b, "normal": list(n), "point": list(p)}


with tempfile.TemporaryDirectory(prefix="h730_render_") as tmp:
    fcstd = os.path.join(tmp, "corner.FCStd")
    ops = [
        {"id": "sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [80, 20]},
        {"id": "sp", "type": "new_board", "target": {"rect": "sr"}, "distance": 400, "body": "fstile"},
        {"id": "rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [80, 0, 340]}, "size": [200, 20]},
        {"id": "rp", "type": "new_board", "target": {"rect": "rr"}, "distance": 60, "body": "frail"},
        {"id": "sc", "type": "chamfer", "size": 10,
         "targets": [{"body": "fstile", "a": [80, 0, 0], "b": [80, 0, 400]}],
         "stop_end_face": face("frail", [0, 0, -1], [180, 10, 340])},
        {"id": "rc", "type": "chamfer", "size": 10,
         "targets": [{"body": "frail", "a": [80, 0, 340], "b": [280, 0, 340]}],
         "stop_start_face": face("fstile", [1, 0, 0], [80, 10, 200])},
    ]
    s = Session(fcstd, fresh=True)
    try:
        s.sync(ops)
        s.save(tmp)
    finally:
        s.close()

    doc = App.openDocument(fcstd)
    doc.recompute()
    gdoc = Gui.getDocument(doc.Name)
    view = gdoc.activeView()

    # Tint stile and rail subtly distinct warm wood tones so the joint seam and 45-deg mitre line read clearly.
    stile = next(o for o in doc.Objects if getattr(o, "BodyId", "") == "fstile")
    rail = next(o for o in doc.Objects if getattr(o, "BodyId", "") == "frail")
    stile.ViewObject.ShapeColor = (0.78, 0.58, 0.38)
    rail.ViewObject.ShapeColor = (0.64, 0.44, 0.27)
    stile.ViewObject.DisplayMode = "Flat Lines"
    rail.ViewObject.DisplayMode = "Flat Lines"

    # Frame tightly around the inside frame corner (80, 0, 340) from front-right-below so both chamfer
    # faces and the 45-degree mitre seam are directly facing the camera.
    view.setCameraType("Orthographic")
    cam = """#Inventor V2.1 ascii
OrthographicCamera {
  viewportMapping ADJUST_CAMERA
  position 160 -150 280
  orientation 0.720 -0.265 -0.642 1.24
  nearDistance 10
  farDistance 1000
  aspectRatio 1.6
  focalDistance 185
  height 95
}
"""
    # Use pivy / Coin pointAt for exact framing on (80, 4, 336) from (155, -140, 285)
    view.setCamera(cam)
    from pivy import coin
    cam_node = view.getCameraNode()
    cam_node.position.setValue(185, -180, 285)
    cam_node.pointAt(coin.SbVec3f(90, 8, 342), coin.SbVec3f(0, 0, 1))
    cam_node.height.setValue(140.0)
    QtWidgets.QApplication.processEvents()

    both_path = os.path.join(HERE, "corner_both.png")
    stile_path = os.path.join(HERE, "corner_stile_only.png")
    view.saveImage(both_path, 1280, 800, "White")

    rail.ViewObject.Visibility = False
    QtWidgets.QApplication.processEvents()
    view.saveImage(stile_path, 1280, 800, "White")
    print("SAVED_SHOTS", both_path, stile_path, flush=True)
