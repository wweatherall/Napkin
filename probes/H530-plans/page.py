"""Open the generated bookcase with the export macro and photograph FreeCAD's own page window."""
import os
from pathlib import Path
import sys
import time

from PySide import QtWidgets
import FreeCAD as App
import FreeCADGui as Gui
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "worker"))
from export import plans_macro
folder = root / "scratch/h530"
Gui.getMainWindow().resize(1320, 900)
macro, receipt = plans_macro(folder, str(folder / "Bookcase.FCStd"), "Plans")
exec(Path(macro).read_text(), {})
assert Path(receipt).read_text() == "ok", Path(receipt).read_text()
window = Gui.getMainWindow()
window.resize(1320, 900)
for _ in range(60):
    Gui.updateGui()
    time.sleep(0.03)
mdi = window.findChild(QtWidgets.QMdiArea)
print("ACTIVE", mdi.activeSubWindow().windowTitle(), flush=True)
assert "Plans" in mdi.activeSubWindow().windowTitle()
window.grab().save(str(Path(__file__).with_name("bookcase.png")))
# Save an actual GUI edit to exercise the page-only detector.
App.ActiveDocument.Front.X = 111
App.ActiveDocument.saveCopy(str(folder / "Edited.FCStd"))
for child in mdi.subWindowList():
    if child.windowTitle().startswith("Bookcase"):
        mdi.setActiveSubWindow(child)
        break
