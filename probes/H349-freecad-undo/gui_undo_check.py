"""H353 scripted GUI check: launch patched FreeCAD GUI with MaxUndoSize=35 and verify 35/35."""

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets


def run_check():
    doc = FreeCAD.newDocument("GuiUndoCheck")
    obj = doc.addObject("App::FeatureTest", "B")
    if hasattr(doc, "MaxUndoStackSize"):
        print("GUI_MAX_UNDO_STACK_SIZE:", doc.MaxUndoStackSize, flush=True)
    else:
        print("GUI_MAX_UNDO_STACK_SIZE: <no property>", flush=True)
    for i in range(40):
        doc.openTransaction(f"T{i}")
        obj.Integer = i
        doc.commitTransaction()
    print("GUI_UNDO_COUNT:", doc.UndoCount, flush=True)
    FreeCAD.closeDocument(doc.Name)
    mw = FreeCADGui.getMainWindow()
    if mw:
        mw.close()
    QtWidgets.QApplication.quit()


QtCore.QTimer.singleShot(200, run_check)
