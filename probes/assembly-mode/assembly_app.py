"""macOS viewer and controls for the Assembly probe's three-piece bench."""
import math
from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import QPointF, QLockFile, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QApplication, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

import bench


class View(QWidget):
    """Orthographic view of the three axis-aligned solids, from FreeCAD's world boxes."""
    def __init__(self):
        super().__init__()
        self.setMinimumSize(500, 430)
        self.setCursor(Qt.OpenHandCursor)
        self.boxes = []
        self.home()

    def home(self):
        self.angle, self.tilt = -.56, .42
        self.update()

    def mousePressEvent(self, event):
        self.start = event.position()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseReleaseEvent(self, event):
        self.setCursor(Qt.OpenHandCursor)

    def mouseMoveEvent(self, event):
        delta = event.position() - self.start
        self.start = event.position()
        self.angle += delta.x() / 150
        self.tilt = min(1.5, max(-1.5, self.tilt + delta.y() / 150))
        self.update()

    def paintEvent(self, event):
        if not self.boxes:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        a, b = math.cos(self.angle), math.sin(self.angle)
        c, d = math.cos(self.tilt), math.sin(self.tilt)
        axes = [(a, -b*d, b*c), (-b, -a*d, a*c), (0, -c, -d)]
        faces, points = [], []
        for box, color in self.boxes:
            spans = [(box.XMin, box.XMax), (box.YMin, box.YMax), (box.ZMin, box.ZMax)]
            corners = [tuple(sum(axes[j][i] * spans[j][mask >> j & 1] for j in range(3))
                             for i in range(3)) for mask in range(8)]
            points.extend(corners)
            for i, axis in enumerate(axes):
                side = 1 << i if axis[2] < 0 else 0
                u, v = [1 << k for k in range(3) if k != i]
                face = [corners[side | k] for k in (0, u, u | v, v)]
                faces.append((sum(t[2] for t in face), face, QColor(color).darker([135, 115, 100][i])))
        xs, ys, _ = zip(*points)
        scale = min((self.width()-84)/(max(xs)-min(xs)), (self.height()-84)/(max(ys)-min(ys)))
        painter.translate(self.width()/2, self.height()/2)
        painter.scale(scale, scale)
        painter.translate(-(max(xs)+min(xs))/2, -(max(ys)+min(ys))/2)
        painter.setPen(QPen(QColor("#283e46"), 1.15/scale))
        for _, face, fill in sorted(faces, key=lambda item: -item[0]):
            painter.setBrush(fill)
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y, _ in face]))


def label(text, style=""):
    widget = QLabel(text)
    widget.setStyleSheet(style)
    return widget


def button(text, action):
    widget = QPushButton(text)
    widget.clicked.connect(lambda: action())
    widget.setCursor(Qt.PointingHandCursor)
    return widget


class Window(QWidget):
    def __init__(self, root):
        super().__init__()
        self.p = bench.open_bench(root)
        self.saved = self.stamps()
        self.dirty = False
        self.resize(1020, 625)
        self.setStyleSheet("""
            QWidget {background:#f1f4f4;color:#183942;font:14px '.AppleSystemUIFont'}
            QWidget#panel, #panel QLabel {background:white}
            QPushButton, QDoubleSpinBox {background:white;border:1px solid #ced9db;border-radius:7px;padding:8px}
            QPushButton:hover {background:#e5f4f1}
            QPushButton:disabled {color:#99a7a9}
            QPushButton#save {background:#136960;color:white;border:none;font-weight:bold}
            QPushButton#save:hover {background:#0d514a}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scene = QVBoxLayout()
        scene.setContentsMargins(28, 30, 18, 24)
        caption = "color:#187468;font-weight:bold;font-size:12px;letter-spacing:1px"
        scene.addWidget(label("ASSEMBLY    /    PROTOTYPE", caption))
        scene.addWidget(label("Three-piece bench", "font-size:26px;font-weight:bold"))
        self.view = View()
        scene.addWidget(self.view, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(label("Drag to rotate", "color:#506970"), 1)
        bottom.addWidget(button("Reset view", self.view.home))
        scene.addLayout(bottom)
        layout.addLayout(scene, 1)
        panel = QWidget()
        panel.setObjectName("panel")
        panel.setFixedWidth(365)
        layout.addWidget(panel)
        controls = QVBoxLayout(panel)
        controls.setContentsMargins(24, 34, 24, 24)
        controls.setSpacing(13)
        controls.addWidget(label("MASTER SKETCH", caption))
        grid = QGridLayout()
        grid.setColumnStretch(2, 1)
        self.fields = {}
        for i, (name, lo, hi) in enumerate([("Height", 100, 950), ("Depth", 100, 650), ("Top thickness", 6, 90)]):
            spin = QDoubleSpinBox()
            spin.setRange(lo, hi)
            spin.setDecimals(1)
            spin.setSingleStep(5)
            spin.setSuffix(" mm")
            spin.setKeyboardTracking(False)
            spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
            spin.setAlignment(Qt.AlignCenter)
            spin.valueChanged.connect(lambda v, key=name: self.resize_part(key, v))
            self.fields[name] = spin
            grid.addWidget(label(name), i, 0)
            grid.addWidget(button("−", spin.stepDown), i, 1)
            grid.addWidget(spin, i, 2)
            grid.addWidget(button("+", spin.stepUp), i, 3)
        controls.addLayout(grid)
        controls.addSpacing(12)
        controls.addWidget(label("TOP JOINT", caption))
        self.info = label("")
        controls.addWidget(self.info)
        self.tie = button("", lambda: self.edit(lambda: bench.set_tied(self.p, not self.p.ties_of("Top"))))
        controls.addWidget(self.tie)
        self.lift = button("Raise top 25 mm", lambda: self.edit(lambda: bench.lift(self.p, 25)))
        controls.addWidget(self.lift)
        self.hint = label("", "color:#506970;font-size:13px")
        self.hint.setWordWrap(True)
        controls.addWidget(self.hint)
        controls.addStretch()
        self.undo = button("Undo", lambda: self.edit(self.p.undo))
        self.undo.setShortcut("Ctrl+Z")
        self.save_button = button("Save project", self.save)
        self.save_button.setObjectName("save")
        self.save_button.setShortcut("Ctrl+S")
        row = QHBoxLayout()
        row.addWidget(self.undo)
        row.addWidget(self.save_button, 1)
        controls.addLayout(row)
        controls.addWidget(button("Show files in Finder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.p.folder))))
        self.refresh()

    def stamps(self):
        return {path: (path.stat().st_mtime_ns, path.stat().st_ino) for path in Path(self.p.folder).rglob("*.FCStd")}

    def refresh(self):
        self.setWindowTitle("Assembly  —  Bench" + ("  •  Unsaved" if self.dirty else ""))
        p = self.p
        for key, spin in self.fields.items():
            spin.blockSignals(True)
            spin.setValue(p.size_value("Top", "Thickness") if key == "Top thickness" else p.master_value(key))
            spin.blockSignals(False)
        tied = bool(p.ties_of("Top"))
        gap = p.world_box("Top").ZMin - p.master_value("Height")
        self.info.setText(("Tied to Left" if tied else "Grounded") + f"   ·   Offset {gap:.1f} mm")
        self.tie.setText("Untie top" if tied else "Seat and tie top")
        self.hint.setText("Change Height to move the top with both sides. Raising it keeps the new offset." if tied
                          else "Height now moves only the sides. Seat the top to restore the joint.")
        self.view.boxes = [(p.world_box(s), "#e5a664" if s == "Top" else "#68b8b0") for s in ("Left", "Right", "Top")]
        self.view.update()
        self.undo.setEnabled(bool(p.doc.UndoNames))

    def resize_part(self, key, value):
        self.edit(lambda: self.p.resize("Top", "Thickness", value) if key == "Top thickness"
                  else self.p.set_master(key, value))

    def edit(self, action):
        try:
            action()
            self.dirty = True
        except Exception as exc:
            QMessageBox.warning(self, "Could not edit bench", str(exc))
        self.refresh()

    def save(self):
        try:
            if self.saved != self.stamps():
                raise ValueError("The project files changed outside Assembly. Reopen Assembly to load them.")
            self.p.save()
            self.saved = self.stamps()
            self.dirty = False
            self.refresh()
            return True
        except Exception as exc:
            QMessageBox.warning(self, "Could not save bench", str(exc))
            return False

    def closeEvent(self, event):
        if self.dirty:
            choice = QMessageBox.question(self, "Assembly", "Save changes to Bench?",
                                           QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if choice == QMessageBox.Cancel or (choice == QMessageBox.Save and not self.save()):
                event.ignore()
                return
        self.p.close()
        event.accept()


def smoke_test(app, image):
    with tempfile.TemporaryDirectory() as root:
        w = Window(root)
        w.show()
        app.processEvents()
        assert w.grab().save(image)
        w.fields["Height"].setValue(450)
        w.lift.click()
        assert abs(w.p.world_box("Top").ZMin - 475) < 1e-5
        w.tie.click()
        w.fields["Height"].setValue(400)
        assert abs(w.p.world_box("Top").ZMin - 475) < 1e-5
        w.undo.click()
        w.tie.click()
        assert w.save()
        w.close()
        w = Window(root)
        assert w.p.ties_of("Top") and abs(w.p.world_box("Top").ZMin - 450) < 1e-5
        w.close()
        print("Assembly UI passed")


if __name__ == "__main__":
    app = QApplication(["Assembly"])
    app.setApplicationName("Assembly")
    from PySide6.QtGui import QIcon
    icon = Path(__file__).with_name("Assembly.icns")
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke":
        smoke_test(app, sys.argv[2])
    else:
        root = Path.home() / "Library/Application Support/Napkin/Assembly"
        root.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(root / "Bench.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            QMessageBox.information(None, "Assembly", "The bench is already open in Assembly.")
            sys.exit(0)
        try:
            window = Window(str(root))
            window.show()
            window.raise_()
            window.activateWindow()
            app.exec()
        except Exception as exc:
            QMessageBox.critical(None, "Cannot open Assembly", str(exc))
            raise
        finally:
            lock.unlock()
