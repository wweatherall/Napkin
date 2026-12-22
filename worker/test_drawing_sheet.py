"""runner: python3
The shop drawing sheet and the wood library without FreeCAD (T278): one hand-made model, stacked through every
path drawing.py and materials.py take, in under a second. It replaces test_drawing_ids.py (H059's short IDs). drawing.py runs in this process (runpy), with stand-ins
for CairoSVG and Qt, so its layout, cut list, ops box, render checks and destination export are all checked here.
The sheet and the material cards are compared with tests/golden/; after an intended change:
  python3 worker/test_drawing_sheet.py --update-golden"""
import contextlib
import csv
import io
import json
import os
import runpy
import stat
import struct
import sys
import tempfile
import types
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import materials  # noqa: E402

GOLDEN = os.path.join(os.path.dirname(HERE), "tests", "golden")
UPDATE = "--update-golden" in sys.argv
NS = {"svg": "http://www.w3.org/2000/svg"}
R = "0123456789abcdef0123456789abcdef"
passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {str(detail)[:600]}"), flush=True)


def golden(name, text):
    """Compare text with tests/golden/<name>; show the first line that differs."""
    path = os.path.join(GOLDEN, name)
    if UPDATE:
        os.makedirs(GOLDEN, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    try:
        with open(path, encoding="utf-8", newline="") as f:
            want = f.read()
    except OSError:
        want = ""
    got_lines, want_lines = text.splitlines(), want.splitlines()
    diff = next((i for i, (a, b) in enumerate(zip(got_lines, want_lines)) if a != b), min(len(got_lines), len(want_lines)))
    check(f"{name} matches tests/golden (--update-golden after an intended change)", text == want,
          f"line {diff + 1}: got {got_lines[diff:diff + 1]} want {want_lines[diff:diff + 1]}")


def png_bytes(width=2400, height=1697):
    ihdr = struct.pack(">II", width, height) + b"\x08\x02\x00\x00\x00"
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\x00" * 7)) + chunk(b"IEND", b"")


PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def write(path, data):
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)
    return path


# ---------- the model: views, boards, part views and a journal with failures ----------
tmp = tempfile.mkdtemp(prefix="drawing-sheet-", dir=os.environ.get("TESTDIR"))
out = os.path.join(tmp, "out")
os.makedirs(out)
views = {
    "Front": '<svg><path stroke-width="0.7" d="M 0 500 L 600 500 l 0 -949 H 0 V 500 Z"/></svg>',
    "Top": '<svg><path stroke-width="0.7" d="M 0 0 h 600 v -400 h -600 z"/></svg>',
    "Right": '<svg><path d="M 0 0 L 400 0 L 400 -449 L 0 -449 Z"/></svg>',
    "Iso": '<svg><path d="M -300 50 C -200 0 100 -150 300 -200 Q 310 -210 320 -220 A 9 9 0 0 1 330 -230 '
           'S 340 -240 350 -250 T 360 -260"/></svg>',
}
board = lambda bid, comp, size, mat, bbox: {"id": bid, "component": comp, "size": size, "material": mat,
                                            "world_bbox": bbox}
bodies = [
    board(f"b1_{R}", "Leg", [38, 38, 430], "white-oak", [40, 20, 0, 78, 58, 430]),
    board(f"b2_{R}", "Leg", [38, 38, 430], "white-oak", [522, 20, 0, 560, 58, 430]),
    board(f"b3_{R}", "Top", [19, 400, 600], "black-walnut", [0, 0, 430, 600, 400, 449]),
    board(f"b4_{R}", None, [19, 90.25, 522.5], "mystery", [40, 20, 300, 562.5, 110.25, 319]),
    board(f"b5_{R}", None, [12, 60, 300], None, [100, 200, 100, 400, 260, 112]),
] + [board(f"b{n}_{R}", "Slat", [9.5, 40, 482], "poplar", [59, 60 * n - 330, 400, 541, 60 * n - 290, 409.5])
     for n in range(6, 12)] + [
    board("b1234", "Slat", [9.5, 40, 482], "poplar", [59, 30, 400, 541, 70, 409.5]),
    board("imported-board-from-an-old-file", "Slat", [9.5, 40, 482], "poplar", [59, 30, 400, 541, 70, 409.5]),
    board(f"b12_{R}", "Rail", [19, 50, 444], "hard-maple", [78, 30, 380, 522, 49, 430]),
    board(f"b13_{R}", "Stretcher", [19, 50, 444], "hard-maple", [78, 330, 100, 522, 349, 150]),
]
for b in bodies:   # nothing starts at the origin, so every "minus the model's corner" is checked
    b["world_bbox"] = [v + off for v, off in zip(b["world_bbox"], (15, 25, 5, 15, 25, 5))]
part = '<svg><path stroke-width="1" d="M {} {} L {} {}"/></svg>'
part_views = {f"b{n}": part.format(7 * n - 50, -30 * n, 40 * n * (1 + n % 2), 20 + 90 * n) for n in (1, 3, 4, 5, 6, 12, 13)}
journal = {"format": "napkin-journal/0.1", "rev": 17,
           "ops": [{"id": f"pr1_{R}", "type": "rect"}, {"id": f"pp2_{R}", "type": "push_pull"},
                   {"id": f"pp3_{R}"}, {"type": "cut"}, {"id": "pp5"}],
           "status": [{"status": "ok"}, {"status": "failed", "message": "no face " + "x" * 90},
                      {"status": "failed", "message": "a < b & c"}, {"status": "failed"},
                      {"status": "failed", "message": "fourth failure, not shown"}]}


def fcstd(path, journal_value):
    meta = ET.Element("Document")
    items = ET.SubElement(ET.SubElement(ET.SubElement(meta, "Properties"), "Property", name="Meta"), "Map")
    if journal_value is not None:
        ET.SubElement(items, "Item", key="NapkinJournal", value=json.dumps(journal_value))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Document.xml", ET.tostring(meta))
    return path


model = fcstd(os.path.join(tmp, "Bench & Co.FCStd"), journal)
for name, data in (("views.json", views), ("bodies.json", bodies), ("part_views.json", part_views)):
    write(os.path.join(out, name), json.dumps(data))


# ---------- stand-ins for the two renderers ----------
class FakeCairo(types.ModuleType):
    """CairoSVG: writes a valid PDF and PNG unless told to break one."""
    def __init__(self, pdf=PDF, png=None):
        super().__init__("cairosvg")
        self.pdf, self.png, self.calls = pdf, png_bytes() if png is None else png, []

    def svg2pdf(self, bytestring, write_to):
        self.calls.append(("pdf", bytestring))
        write(write_to, self.pdf)

    def svg2png(self, bytestring, write_to, output_width):
        self.calls.append(("png", output_width))
        write(write_to, self.png)


def fake_qt(log, valid=True, pdf_begin=True, pdf_end=True, png_begin=True, png_end=True, save=True, render_raises=False):
    """PySide6 with only what write_with_qt calls, each call logged; the switches make one step fail."""
    rec = lambda *a: log.append(a)

    class Obj:
        def __init__(self, *a):
            self.a = a

        def __eq__(self, other):
            return type(self) is type(other) and self.a == other.a

        def __repr__(self):
            return f"{type(self).__name__}{self.a}"

    class QSizeF(Obj): pass
    class QMarginsF(Obj): pass
    class QColor(Obj): pass

    class QPageSize(Obj):
        Millimeter = "mm"

    class QGuiApplication:
        _app = None

        def __init__(self, argv):
            rec("app", argv)
            QGuiApplication._app = self

        @staticmethod
        def instance():
            return QGuiApplication._app

    class QPdfWriter:
        def __init__(self, path):
            self.path = path
            rec("pdf", os.path.basename(path))

        def setPageSize(self, size): rec("page", size)
        def setPageMargins(self, margins): rec("margins", margins)
        def setResolution(self, dpi): rec("dpi", dpi)
        def newPage(self): rec("newPage")

    class QImage:
        Format_RGB32 = "rgb32"

        def __init__(self, w, h, fmt):
            rec("image", w, h, fmt)

        def fill(self, color): rec("fill", color)

        def save(self, path):
            rec("save", os.path.basename(path))
            if save:
                write(path, png_bytes())
            return save

    class QPainter:
        def begin(self, device):
            if hasattr(self, "device"):
                return False          # one painter per device
            self.device = device
            is_pdf = isinstance(device, QPdfWriter)
            rec("begin", "pdf" if is_pdf else "png")
            return pdf_begin if is_pdf else png_begin

        def end(self):
            is_pdf = isinstance(self.device, QPdfWriter)
            rec("end", "pdf" if is_pdf else "png")
            if is_pdf:
                write(self.device.path, PDF)
            return pdf_end if is_pdf else png_end

    class QSvgRenderer:
        def __init__(self, path):
            rec("load", os.path.basename(path))

        def isValid(self):
            return valid

        def render(self, painter):
            rec("render")
            if render_raises is True or render_raises == ("pdf" if isinstance(painter.device, QPdfWriter) else "png"):
                raise ValueError("render broke")

    pkg = types.ModuleType("PySide6")
    for name, members in (("QtCore", (QSizeF, QMarginsF)),
                          ("QtGui", (QGuiApplication, QPdfWriter, QPageSize, QPainter, QImage, QColor)),
                          ("QtSvg", (QSvgRenderer,))):
        mod = types.ModuleType("PySide6." + name)
        for cls in members:
            setattr(mod, cls.__name__, cls)
        setattr(pkg, name, mod)
    return pkg, QSizeF, QMarginsF, QPageSize, QColor


def run_drawing(argv, cairo=None, qt=None):
    """Run drawing.py as main.gd does, in this process. Returns (globals or None, exit message, stdout)."""
    saved = {k: sys.modules.get(k) for k in ("cairosvg", "PySide6", "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtSvg")}
    sys.modules["cairosvg"] = cairo
    if qt is None:
        sys.modules["PySide6"] = None
    else:
        sys.modules.update({"PySide6": qt, "PySide6.QtCore": qt.QtCore, "PySide6.QtGui": qt.QtGui,
                            "PySide6.QtSvg": qt.QtSvg})
    old_argv, buf = sys.argv, io.StringIO()
    sys.argv = [os.path.join(HERE, "drawing.py")] + argv
    try:
        with contextlib.redirect_stdout(buf):
            return runpy.run_path(sys.argv[0]), None, buf.getvalue()
    except SystemExit as e:
        return None, str(e.code), buf.getvalue()
    except Exception as e:      # a crash fails the checks on this run, not the whole file
        return None, f"crashed: {type(e).__name__}: {e}", buf.getvalue()
    finally:
        sys.argv = old_argv
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def files(folder):
    return sorted(n for n in os.listdir(folder)) if os.path.isdir(folder) else []


OUTPUTS = ("drawing.svg", "cutlist.csv", "drawing.pdf", "drawing.png")
SVG = "{http://www.w3.org/2000/svg}"


def off_sheet(d, svg_text):
    """What a sheet draws outside its 10 mm border: views (their paths' extents, scaled and moved), part cards and
    the anchor of every text. [] when everything is on the sheet."""
    root = ET.fromstring(svg_text)
    w, h = float(root.get("viewBox").split()[2]), float(root.get("viewBox").split()[3])
    inside = lambda x0, x1, y0, y1: 10 - 1e-6 <= x0 and x1 <= w - 10 + 1e-6 and 10 - 1e-6 <= y0 and y1 <= h - 10 + 1e-6
    bad = []
    for g in root.findall("svg:g", NS):
        tx, ty = (float(v) for v in g.get("transform").split("translate(")[1].split(")")[0].split(","))
        sc = float(g.get("transform").split("scale(")[1][:-1])
        x0, x1, y0, y1 = d["extents"](ET.tostring(g).decode().replace("ns0:", "").replace(":ns0", ""))
        if not inside(tx + x0 * sc, tx + x1 * sc, ty + y0 * sc, ty + y1 * sc):
            bad.append(("view", g.get("transform")))
    for r in root.iter(SVG + "rect"):
        if r.get("class") in ("part-box", "thin"):
            x, y = float(r.get("x")), float(r.get("y"))
            if not inside(x, x + float(r.get("width")), y, y + float(r.get("height"))):
                bad.append(("rect", r.get("class"), x, y))
    for t in root.iter(SVG + "text"):
        if not inside(float(t.get("x")), float(t.get("x")), float(t.get("y")) - 3, float(t.get("y"))):
            bad.append(("text", t.text, t.get("x"), t.get("y")))
    return bad


def sheet_of(L, D, Ht, n=1, comp=None):
    """views.json and bodies.json for n plain boards side by side, each L x D x Ht: the views are their outlines."""
    rect = lambda w, hh: f'<svg><path stroke-width="0.7" d="M {-w / 2} {hh / 2} h {w} v {-hh} h {-w} z"/></svg>'
    vs = {"Front": rect(L * n, Ht), "Top": rect(L * n, D), "Right": rect(D, Ht), "Iso": rect(L * n + D, Ht + D)}
    bs = [board(f"b{i + 1}_{R}", comp, [Ht, D, L + i], "poplar", [L * i, 0, 0, L * (i + 1), D, Ht]) for i in range(n)]
    write(os.path.join(out, "views.json"), json.dumps(vs))
    write(os.path.join(out, "bodies.json"), json.dumps(bs))


# ---------- 1. full export: CairoSVG renders, the PDF and cut list go to a destination folder ----------
dest = os.path.join(tmp, "dest")
cairo = FakeCairo()
d, err, said = run_drawing([out, model, dest], cairo=cairo)
check("drawing.py exports with a renderer and a destination", d is not None and err is None, err)
d = d or {}
svg = open(os.path.join(out, "drawing.svg")).read() if os.path.exists(os.path.join(out, "drawing.svg")) else ""
golden("drawing_sheet.svg", svg)
check("CairoSVG gets the sheet's SVG for the PDF and a 2400 px wide PNG",
      cairo.calls == [("pdf", svg.encode()), ("png", 2400)], cairo.calls[:1] and cairo.calls[1:])
check("every scratch output is in OUTDIR and no stage folder is left",
      files(out) == sorted(OUTPUTS + ("bodies.json", "part_views.json", "views.json")), files(out))
dest_pdf, dest_csv = os.path.join(dest, "Bench & Co_drawing.pdf"), os.path.join(dest, "Bench & Co_cutlist.csv")
check("the destination gets <model>_drawing.pdf and <model>_cutlist.csv and nothing else",
      files(dest) == ["Bench & Co_cutlist.csv", "Bench & Co_drawing.pdf"], files(dest))
check("the destination files are the scratch ones",
      os.path.exists(dest_pdf) and open(dest_pdf, "rb").read() == PDF
      and open(dest_csv).read() == open(os.path.join(out, "cutlist.csv")).read())
check("it says where the export went", said.strip() == f"DRAWING: wrote {dest_pdf} and {dest_csv}", said)

root = ET.fromstring(svg) if svg else ET.Element("x")
texts = [(t.get("class"), t.text) for t in root.iter("{http://www.w3.org/2000/svg}text")]
dims = [t for c, t in texts if c == "dt"]
check("dimensions: length, height, depth (top and right views), seat height, first leg's offset",
      dims == ["600", "449", "400", "400", "430", "40"], dims)
check("view labels and the isometric's note", [t for c, t in texts if c == "vl"]
      == ["FRONT", "TOP", "RIGHT", "ISOMETRIC (NTS)", "CUT LIST (mm, finished size)",
          "PARTS (NTS, 1–6 of 7; rest on sheet 2)", "OPS"],
      [t for c, t in texts if c == "vl"])
check("ops box: 1 of 5 ok, the revision, three failures with short IDs, the message cut at 70 and escaped",
      [t for c, t in texts if c == "err"] == ["FAILED pp2: no face " + "x" * 62, "FAILED pp3: a < b & c",
                                              "FAILED ?: "] and ("td", "1/5 ops ok, revision 17") in texts,
      [t for c, t in texts if c == "err"])
check("title block names the model and its file, escaped",
      ("tt", "Bench & Co") in texts and ("td", "SOURCE: Bench & Co.FCStd") in texts and "Bench &amp; Co" in svg)
centered = [t for t in root.iter("{http://www.w3.org/2000/svg}text") if t.get("text-anchor") == "middle"]
check("centred labels carry their own font-size (QtSvg ignores the CSS class's)",
      len(centered) > 10 and all(t.get("font-size") for t in centered), [t.text for t in centered if not t.get("font-size")])
groups = root.findall("svg:g", NS)
check("Letter by default: views at 1:25, the largest scale that leaves room for two rows of part cards; isometric 0.07; parts no more than 1:4; lines 0.35 mm",
      [g.get("transform").split("scale(")[1] for g in groups[:4]] == ["0.04)", "0.04)", "0.04)", "0.07)"]
      and root.get("viewBox") == "0 0 279.4 215.9" and root.get("width") == "279.4mm"
      and ("td", "SCALE 1:25 (LETTER)") in texts
      and all(float(g.get("transform").split("scale(")[1][:-1]) <= 0.25 for g in groups[4:])
      and all(abs(float(p.get("stroke-width")) * float(g.get("transform").split("scale(")[1][:-1]) - 0.35) < 0.002
              for g in groups for p in g.iter("{http://www.w3.org/2000/svg}path") if p.get("stroke-width")),
      [g.get("transform") for g in groups])

rows = list(csv.DictReader(open(os.path.join(out, "cutlist.csv"), newline="")))
check("cut list groups identical boards, keeps order, names materials, short IDs",
      [(r["part"], r["qty"], r["thickness"], r["width"], r["length"], r["material"], r["ids"]) for r in rows] == [
          ("Leg", "2", "38", "38", "430", "White Oak", "b1 b2"),
          ("Top", "1", "19", "400", "600", "Black Walnut", "b3"),
          ("Part 1", "1", "19", "90.25", "522.5", "mystery", "b4"),
          ("Part 2", "1", "12", "60", "300", "-", "b5"),
          ("Slat", "8", "9.5", "40", "482", "Poplar (Yellow-poplar)",
           "b6 b7 b8 b9 b10 b11 b1234 imported-board-from-an-old-file"),
          ("Rail", "1", "19", "50", "444", "Hard Maple", "b12"),
          ("Stretcher", "1", "19", "50", "444", "Hard Maple", "b13")], rows)
cut_cells = [t for c, t in texts if c == "td"]
check("the sheet's cut list rounds to 0.1 mm; on Letter the ID lines don't fit, so every row is shown without them",
      "90.2" in cut_cells and "522.5" in cut_cells and "9.5" in cut_cells and "Stretcher" in cut_cells
      and "b1234" not in cut_cells and not any(c.startswith("+ ") for c in cut_cells),
      cut_cells[:40])
cards = [r for r in root.iter("{http://www.w3.org/2000/svg}rect") if r.get("class") == "part-box"]
check("six part cards at most, three to a row on Letter so their labels fit, at least 30 mm tall, the whole sheet inside its border",
      len(cards) == 6 and len({r.get("y") for r in cards}) == 2 and all(float(r.get("width")) >= 26 for r in cards)
      and all(float(r.get("height")) >= 30 for r in cards) and off_sheet(d, svg) == [],
      ([(r.get("x"), r.get("width"), r.get("y"), r.get("height")) for r in cards], off_sheet(d, svg)))

# ---------- 2. the helpers drawing.py defines, called directly ----------
if d:
    ext = d["extents"]
    check("extents: absolute, relative, H/V and closed paths", ext(views["Front"]) == (0, 600, -449, 500)
          and ext(views["Top"]) == (0, 600, -400, 0), (ext(views["Front"]), ext(views["Top"])))
    check("extents: curves count their control points; arcs only their end point, not radius or flags",
          ext(views["Iso"]) == (-300, 360, -260, 50), ext(views["Iso"]))
    check("extents: relative moves and lines, implicit lines after a move",
          ext('<path d="m 10 20 30 40 l -5 -5 h 2 v 3"/>') == (10, 40, 20, 60)
          and ext('<path d="M 1 2 3 4"/>') == (1, 3, 2, 4), ext('<path d="m 10 20 30 40 l -5 -5 h 2 v 3"/>'))
    check("extents: relative arcs and curves, and a truncated path stops without guessing",
          ext('<path d="M 5 5 a 1 1 0 0 1 10 -20 c 1 1 2 2 3 3"/>') == (5, 18, -15, 5)
          and ext('<path d="M 1 1 L 2"/>') == (1, 1, 1, 1) and ext('<path d="7 8"/>') == (0.0, 1.0, 0.0, 1.0)
          and ext('<path d="M 1e1 -.5 L 2.5E-1 3."/>') == (0.25, 10, -0.5, 3)
          and ext("<svg/>") == (0.0, 1.0, 0.0, 1.0),
          ext('<path d="M 5 5 a 1 1 0 0 1 10 -20 c 1 1 2 2 3 3"/>'))
    check("extents: a closed subpath doesn't end the path; H and V reach the extremes, absolute and relative",
          ext('<path d="M 0 0 L 1 1 Z M 5 5 L 9 9"/>') == (0, 9, 0, 9) and ext('<path d="M 0 0 H 50 V 70"/>')
          == (0, 50, 0, 70) and ext('<path d="M 0 0 V 70 H 50"/>') == (0, 50, 0, 70) and ext('<path d="M 1 1 h 50 v 70"/>') == (1, 51, 1, 71), ext('<path d="M 0 0 L 1 1 Z M 5 5 L 9 9"/>'))
    check("extents: an absolute arc's end point, and the pen after a curve is its last point",
          ext('<path d="M 0 0 A 5 6 0 0 1 80 -90"/>') == (0, 80, -90, 0)
          and ext('<path d="M 0 0 C 0 0 0 50 0 0 l 0 1"/>') == (0, 0, 0, 50)
          and ext('<path d="M 0 0 c 0 -7 0 -8 0 -9"/>') == (0, 0, -9, 0), ext('<path d="M 0 0 C 0 0 0 50 0 0 l 0 1"/>'))
    check("extents: numbers after a curve repeat the curve, relative to its end",
          ext('<path d="m 0 0 c 1 1 2 2 3 3 1 1 1 1 1 1"/>') == (0, 4, 0, 4), ext('<path d="m 0 0 c 1 1 2 2 3 3 1 1 1 1 1 1"/>'))
    check("paper_box scales a view about its paper centre", d["paper_box"]('<path d="M 10 -40 L 70 20"/>', 100, 50, 0.1)
          == (101, 107, 46, 52), d["paper_box"]('<path d="M 10 -40 L 70 20"/>', 100, 50, 0.1))
    check("fmt: one decimal, no trailing zeros", [d["fmt"](v) for v in (12.0, 12.25, 0.04, 90.26, -3.5)]
          == ["12", "12.2", "0", "90.3", "-3.5"])
    check("short_id drops only a 32-hex random part",
          [d["short_id"](s) for s in (f"b3_{R}", "b3", f"b3_{R}x", f"B3_{R}", f"pr12_{R}")] == ["b3", "b3", f"b3_{R}x", f"B3_{R}", "pr12"])
    check("dim_h draws extension lines toward the view and the text above the line",
          d["dim_h"](10, 30, 50, "20", ext_from=40) == '<line x1="10" y1="40" x2="10" y2="51.5" class="ext"/>'
          '<line x1="30" y1="40" x2="30" y2="51.5" class="ext"/><line x1="10" y1="50" x2="30" y2="50" class="dim" '
          'marker-start="url(#a)" marker-end="url(#a)"/><text x="20.0" y="48.8" class="dt" font-size="2.6" '
          'text-anchor="middle">20</text>' and 'y2="48.5"' in d["dim_h"](0, 1, 50, "", ext_from=60)
          and 'class="ext"' not in d["dim_h"](0, 1, 50, ""))
    check("dim_v draws extension lines toward the view and the text rotated left of the line",
          d["dim_v"](10, 30, 50, "20", ext_from=40) == '<line x1="40" y1="10" x2="51.5" y2="10" class="ext"/>'
          '<line x1="40" y1="30" x2="51.5" y2="30" class="ext"/><line x1="50" y1="10" x2="50" y2="30" class="dim" '
          'marker-start="url(#a)" marker-end="url(#a)"/><text x="48.8" y="20.0" class="dt" font-size="2.6" '
          'text-anchor="middle" transform="rotate(-90 48.8 20.0)">20</text>'
          and 'x2="48.5"' in d["dim_v"](0, 1, 50, "", ext_from=60) and 'class="ext"' not in d["dim_v"](0, 1, 50, ""))

    good_png, good_pdf = write(os.path.join(tmp, "g.png"), png_bytes(3, 2)), write(os.path.join(tmp, "g.pdf"), PDF)
    bad = lambda name, data: write(os.path.join(tmp, name), data)
    missing = os.path.join(tmp, "missing")
    check("valid_png_file (False, not just falsy): a real PNG passes; short, wrong magic or IHDR, zero size, no IEND, missing fail",
          d["valid_png_file"](good_png) and all(d["valid_png_file"](p) is False for p in (
              bad("short.png", png_bytes()[:32]), bad("magic.png", b"\x89PNX" + png_bytes()[4:]),
              bad("ihdr.png", png_bytes().replace(b"IHDR", b"IHDX")), bad("w0.png", png_bytes(0, 5)),
              bad("h0.png", png_bytes(5, 0)), bad("iend.png", png_bytes()[:-1]), missing, tmp))
          and d["valid_png_file"](bad("tiny.png", png_bytes(1, 1))))
    check("valid_pdf_file: magic and %%EOF (trailing whitespace allowed); missing fails",
          d["valid_pdf_file"](good_pdf) and d["valid_pdf_file"](bad("ws.pdf", PDF + b"\n \n"))
          and all(d["valid_pdf_file"](p) is False for p in (bad("nomagic.pdf", b"PDF" + PDF), bad("noeof.pdf", PDF[:-7]),
                                                        missing)))
    hdr = "part,qty,thickness,width,length,material,ids"
    check("valid_cutlist_file: the header and at least one row; missing fails",
          d["valid_cutlist_file"](bad("ok.csv", hdr + "\nLeg,2\n"))
          and all(d["valid_cutlist_file"](p) is False for p in (bad("hdronly.csv", hdr + "\n"),
                                                           bad("other.csv", "part,qty\nLeg,2\n"), missing)))
    gone = [write(os.path.join(tmp, f"stale{i}"), "x") for i in range(2)]
    d["clear_stale"](gone[0], None, "", missing, gone[1])
    check("clear_stale removes what exists and skips empty or missing paths", not any(map(os.path.exists, gone)))

    # publish_to_dest: replace, refuse bad staging, roll the cut list back when the PDF can't land
    pub = os.path.join(tmp, "pub")
    stage_pdf, stage_csv = good_pdf, write(os.path.join(tmp, "s.csv"), hdr + "\nnew,1\n")
    os.chmod(stage_csv, 0o640)
    ppdf, pcsv = os.path.join(pub, "m_drawing.pdf"), os.path.join(pub, "m_cutlist.csv")
    d["publish_to_dest"](stage_pdf, stage_csv, pub, ppdf, pcsv)
    check("publish_to_dest makes the folder, lands both files with their mode, leaves no temporary files",
          files(pub) == ["m_cutlist.csv", "m_drawing.pdf"] and open(pcsv).read() == hdr + "\nnew,1\n"
          and stat.S_IMODE(os.stat(pcsv).st_mode) == 0o640, files(pub))
    write(pcsv, hdr + "\nold,1\n")
    for name, (sp, sc) in {"bad pdf": (bad("b.pdf", b"nope"), stage_csv),
                           "bad csv": (stage_pdf, bad("b.csv", "x\n"))}.items():
        try:
            d["publish_to_dest"](sp, sc, pub, ppdf, pcsv)
            raised = ""
        except RuntimeError as e:
            raised = str(e)
        check(f"publish_to_dest refuses a {name} and leaves the destination as it was",
              raised == "staged destination outputs failed validation" and open(pcsv).read() == hdr + "\nold,1\n"
              and files(pub) == ["m_cutlist.csv", "m_drawing.pdf"], (raised, files(pub)))
    blocked = os.path.join(pub, "blocked")
    os.makedirs(os.path.join(blocked, "full"))
    try:
        d["publish_to_dest"](stage_pdf, stage_csv, pub, blocked, pcsv)
        raised = None
    except OSError as e:
        raised = e
    check("when the PDF can't be replaced, the old cut list comes back and no temporary file stays",
          isinstance(raised, OSError) and open(pcsv).read() == hdr + "\nold,1\n"
          and files(pub) == ["blocked", "m_cutlist.csv", "m_drawing.pdf"], (raised, files(pub)))
    os.remove(pcsv)
    try:
        d["publish_to_dest"](stage_pdf, stage_csv, pub, blocked, pcsv)
        raised = None
    except OSError as e:
        raised = e
    check("with no old cut list, a failed PDF removes the new one again",
          isinstance(raised, OSError) and files(pub) == ["blocked", "m_drawing.pdf"], (raised, files(pub)))

    try:
        d["_stage_copy"](missing, pub, ".drawing-csv-")
        raised = None
    except OSError as e:
        raised = e
    check("a copy that fails leaves no temporary file behind", isinstance(raised, OSError)
          and files(pub) == ["blocked", "m_drawing.pdf"], files(pub))

    real_replace, real_remove = os.replace, os.remove

    def failing(real, when):
        def call(src, *rest):
            if when(src, *rest):
                raise PermissionError(f"refused {os.path.basename(src)}")
            return real(src, *rest)
        return call

    write(pcsv, hdr + "\nold,1\n")
    os.replace = failing(real_replace, lambda src, dst=None: dst == blocked or ".drawing-bak-" in src)
    try:
        d["publish_to_dest"](stage_pdf, stage_csv, pub, blocked, pcsv)
        raised = ""
    except RuntimeError as e:
        raised = str(e)
    finally:
        os.replace = real_replace
    kept = [n for n in files(pub) if n.startswith(".drawing-bak-")]
    check("when the cut list can't be rolled back either, the error says so and keeps the old one as a backup",
          "rollback of" in raised and "also failed" in raised and len(kept) == 1
          and raised.endswith(f"original cutlist backup preserved at {os.path.join(pub, kept[0])}")
          and open(os.path.join(pub, kept[0])).read() == hdr + "\nold,1\n", (raised, files(pub)))
    if kept:
        os.remove(os.path.join(pub, kept[0]))
    os.remove(pcsv)
    os.replace = failing(real_replace, lambda src, dst=None: dst == blocked)
    os.remove = failing(real_remove, lambda src: src == pcsv)
    try:
        d["publish_to_dest"](stage_pdf, stage_csv, pub, blocked, pcsv)
        raised = ""
    except RuntimeError as e:
        raised = str(e)
    finally:
        os.replace, os.remove = real_replace, real_remove
    check("with no old cut list and a new one that can't be removed, the error says the rollback failed",
          raised.startswith("refused") and raised.endswith(f"; rollback of {pcsv} also failed (refused m_cutlist.csv)")
          and "preserved" not in raised and not [n for n in files(pub) if n.endswith(".tmp")], (raised, files(pub)))

    # write_with_qt with a stand-in Qt: the calls it makes, and each failure it reports
    log = []
    qt, QSizeF, QMarginsF, QPageSize, QColor = fake_qt(log)
    sys.modules.update({"PySide6": qt, "PySide6.QtCore": qt.QtCore, "PySide6.QtGui": qt.QtGui,
                        "PySide6.QtSvg": qt.QtSvg})
    qpdf, qpng = os.path.join(tmp, "q.pdf"), os.path.join(tmp, "q.png")
    ok = d["write_with_qt"](os.path.join(out, "drawing.svg"), qpdf, qpng)
    check("write_with_qt renders the sheet's paper (Letter) at 300 dpi with no margins, then a 2400 px white PNG",
          ok is True and log[:6] == [("app", ["drawing", "-platform", "offscreen"]),
                                     ("pdf", "q.pdf"), ("page", QPageSize(QSizeF(279.4, 215.9), "mm")),
                                     ("margins", QMarginsF(0, 0, 0, 0)), ("dpi", 300), ("begin", "pdf")]
          and log.count(("newPage",)) == 8
          and log.count(("render",)) == 10
          and log[-7:] == [("load", "svg>"), ("image", 2400, 1855, "rgb32"), ("fill", QColor("white")),
                           ("begin", "png"), ("render",), ("end", "png"), ("save", "q.png")], log)
    log.clear()
    d["write_with_qt"](os.path.join(out, "drawing.svg"), qpdf, qpng)
    check("write_with_qt reuses a running Qt application", ("app", ["drawing", "-platform", "offscreen"]) not in log)
    failures = {"valid": "could not load sheet 1", "pdf_begin": "could not open q.pdf",
                "pdf_end": "failed to finish q.pdf", "png_begin": "could not start PNG render",
                "png_end": "failed to finish PNG render", "save": "could not save q.png"}
    for switch, words in failures.items():
        qt = fake_qt([], **{switch: False})[0]
        sys.modules.update({"PySide6": qt, "PySide6.QtCore": qt.QtCore, "PySide6.QtGui": qt.QtGui,
                            "PySide6.QtSvg": qt.QtSvg})
        try:
            d["write_with_qt"](os.path.join(out, "drawing.svg"), qpdf, qpng)
            raised = "returned"
        except RuntimeError as e:
            raised = str(e)
        check(f"write_with_qt reports a failed step ({switch})", words in raised, raised)
    log = []
    qt = fake_qt(log, render_raises=True)[0]
    sys.modules.update({"PySide6": qt, "PySide6.QtCore": qt.QtCore, "PySide6.QtGui": qt.QtGui,
                        "PySide6.QtSvg": qt.QtSvg})
    try:
        d["write_with_qt"](os.path.join(out, "drawing.svg"), qpdf, qpng)
        raised = "returned"
    except ValueError as e:
        raised = str(e)
    check("a render that raises still ends the painter and passes the error on",
          raised == "render broke" and log[-1] == ("end", "pdf"), (raised, log[-2:]))
    log = []
    qt = fake_qt(log, render_raises="png")[0]
    sys.modules.update({"PySide6": qt, "PySide6.QtCore": qt.QtCore, "PySide6.QtGui": qt.QtGui,
                        "PySide6.QtSvg": qt.QtSvg})
    try:
        d["write_with_qt"](os.path.join(out, "drawing.svg"), qpdf, qpng)
        raised = "returned"
    except ValueError as e:
        raised = str(e)
    check("a PNG render that raises ends its painter too", raised == "render broke" and log[-1] == ("end", "png"),
          (raised, log[-2:]))
    for k in ("PySide6", "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtSvg"):
        sys.modules.pop(k, None)
    sys.modules["PySide6"] = None
    check("write_with_qt returns False when Qt isn't installed", d["write_with_qt"]("a", "b", "c") is False)
    sys.modules.pop("PySide6", None)

# ---------- 3. the other ways a run ends ----------
qlog = []
qt = fake_qt(qlog)[0]
_, err, said = run_drawing([out, model], qt=qt)
check("with no CairoSVG, Qt renders all four outputs", err is None and ("render",) in qlog
      and said.strip() == "DRAWING: wrote drawing.pdf (9 sheets), drawing.png, drawing.svg and cutlist.csv"
      and all(os.path.exists(os.path.join(out, n)) for n in OUTPUTS), (err, said))

before = files(dest), open(dest_pdf, "rb").read()
_, err, said = run_drawing([out, model, out])
check("a destination that is OUTDIR itself isn't an export; no renderer writes only SVG and cut list",
      err is None and "no PDF: neither CairoSVG nor Qt" in said and not os.path.exists(os.path.join(out, "drawing.pdf"))
      and os.path.exists(os.path.join(out, "drawing.svg")) and os.path.exists(os.path.join(out, "cutlist.csv")),
      (err, said))
_, err, said = run_drawing([out, model, dest, ])
check("no renderer with a destination fails and leaves the destination's files alone",
      err is not None and err.startswith("drawing render failed: no PDF renderer installed")
      and (files(dest), open(dest_pdf, "rb").read()) == before and os.path.exists(os.path.join(out, "drawing.svg")), err)
_, err, said = run_drawing([out, model, ""], cairo=FakeCairo())
check("an empty destination argument means no export", err is None
      and said.strip() == "DRAWING: wrote drawing.pdf (9 sheets), drawing.png, drawing.svg and cutlist.csv", (err, said))
for name, cairo in (("an invalid PDF", FakeCairo(pdf=b"%PDF- broken")), ("an invalid PNG", FakeCairo(png=b"nope"))):
    _, err, said = run_drawing([out, model, dest], cairo=cairo)
    check(f"a renderer that writes {name} fails the run and clears every scratch output",
          err == "drawing render failed: renderer did not produce complete valid PDF and PNG outputs"
          and not any(os.path.exists(os.path.join(out, n)) for n in OUTPUTS)
          and (files(dest), open(dest_pdf, "rb").read()) == before, err)
blocked_dest = os.path.join(tmp, "blocked-dest")
os.makedirs(os.path.join(blocked_dest, "Bench & Co_drawing.pdf", "x"))
_, err, said = run_drawing([out, model, blocked_dest], cairo=FakeCairo())
check("an export that can't land fails the run and clears the scratch outputs",
      err is not None and err.startswith("drawing export failed:")
      and not any(os.path.exists(os.path.join(out, n)) for n in OUTPUTS), err)
_, err, _ = run_drawing([out])
USAGE = "usage: python3 drawing.py OUTDIR MODEL.FCStd [DESTDIR] [--paper=letter|tabloid|a4|a3] [--sheets-dir=DIR]"
check("wrong arguments print the usage", err == USAGE, err)
_, err, _ = run_drawing([out, model, dest, "extra"])
check("too many arguments print the usage too, a paper flag not counting as one", err == USAGE, err)
_, err, _ = run_drawing([out, model, "--paper=legal"])
check("an unknown paper prints the usage", err == USAGE, err)
_, err, _ = run_drawing([out, model, "--paper=a3", "--paper=a4"])
check("two paper flags print the usage", err == USAGE, err)
_, err, _ = run_drawing([out, fcstd(os.path.join(tmp, "Plain.FCStd"), None)])
check("a model with no journal asks for a save", err == "no Napkin journal in Plain.FCStd: save the model first", err)
write(os.path.join(out, "bodies.json"), "[]")
_, err, _ = run_drawing([out, model])
check("no boards: nothing to draw", err == "no boards to draw", err)
write(os.path.join(out, "bodies.json"), json.dumps(bodies[2:4]))
write(os.path.join(out, "views.json"), json.dumps(dict(views, Front=views["Top"])))
write(os.path.join(out, "part_views.json"), json.dumps({"b3": part.format(-10, -10, 10, 10), "b4": part.format(5, 0, 5, 9)}))
nd, err, _ = run_drawing([out, model])
small = ET.fromstring(open(os.path.join(out, "drawing.svg")).read()) if err is None else ET.Element("x")
rects = [(r.get("x"), r.get("y"), r.get("width"), r.get("height")) for r in small.iter("{http://www.w3.org/2000/svg}rect")
         if r.get("class") == "part-box"]
scales = [g.get("transform").split("scale(")[1] for g in small.findall("svg:g", NS)[4:]]
check("a short model: no legs, no seat height; part cards 44 x 64 mm when there's room, small parts at 1:4",
      err is None and [t.text for t in small.iter("{http://www.w3.org/2000/svg}text") if t.get("class") == "dt"]
      == ["600", "149", "400", "400"] and [r[2:] for r in rects] == [("44.00", "64.00")] * 2
      and rects[1][0] == "64.00" and scales == ["0.25)", "0.25)"], (err, rects, scales))
os.remove(os.path.join(out, "part_views.json"))
write(os.path.join(out, "bodies.json"), json.dumps(bodies[2:3]))
nd, err, _ = run_drawing([out, model], cairo=FakeCairo())
one = list(csv.DictReader(open(os.path.join(out, "cutlist.csv"), newline=""))) if err is None else []
check("a single board makes a one-row cut list", [r["part"] for r in one] == ["Top"], (err, one))
nd, err, _ = run_drawing([out, model])
check("no part views: no part cards", err is None and "PARTS (NTS)" not in open(os.path.join(out, "drawing.svg")).read(), err)

# the chair on A3: 1:10, the board IDs listed under their rows
write(os.path.join(out, "views.json"), json.dumps(views))
write(os.path.join(out, "bodies.json"), json.dumps(bodies))
write(os.path.join(out, "part_views.json"), json.dumps(part_views))
nd, err, _ = run_drawing([out, model, "--paper=a3"])
a3 = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
a3_cells = [t.text for t in ET.fromstring(a3).iter(SVG + "text")] if a3 else []
a3_root = ET.fromstring(a3) if a3 else ET.Element("x")
slat_y = next((float(t.get("y")) for t in a3_root.iter(SVG + "text") if t.text == "#5" and t.get("class") == "td"), 0)
id_line = next(((t.get("x"), float(t.get("y"))) for t in a3_root.iter(SVG + "text") if t.text == "b6 b7 b8 b9 b10 b11"), None)
check("on A3 an ID line sits 3 mm under its row, indented to the PART column",
      id_line == ("270", slat_y + 3), (id_line, slat_y))
check("on A3 the chair is 1:10 and its cut list wraps the long ID lists under their rows",
      'viewBox="0 0 420 297"' in a3 and "SCALE 1:10 (A3)" in a3_cells and "b6 b7 b8 b9 b10 b11" in a3_cells
      and "b1234" in a3_cells and "imported-board-from-an-old-file" in a3_cells and off_sheet(nd, a3) == [],
      (err, off_sheet(nd, a3) if a3 else None))
for paper, name, size in (("tabloid", "TABLOID", "431.8 279.4"), ("a4", "A4", "297 210"), ("letter", "LETTER", "279.4 215.9")):
    nd, err, _ = run_drawing([out, model, f"--paper={paper}"])
    sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
    check(f"--paper={paper}: a {size} mm sheet named {name} in the title block, everything inside its border",
          f'viewBox="0 0 {size}"' in sheet and f"({name})</text>" in sheet and off_sheet(nd, sheet) == [],
          (err, off_sheet(nd, sheet) if sheet else None))

# the scale ramps both ways: the largest standard scale that keeps the views and the part cards on the sheet
write(os.path.join(out, "part_views.json"), json.dumps({f"b{i}": part.format(0, 0, 300, 40) for i in range(1, 7)}))
for (L, D, Ht, n), paper, want in [((400, 450, 2400, 1), "letter", "1:30"), ((400, 450, 2400, 1), "a3", "1:20"),
                                   ((40, 30, 25, 1), "letter", "1:2"), ((40, 30, 25, 1), "a3", "1:1"),
                                   ((300, 200, 150, 1), "letter", "1:10"),
                                   ((1500, 600, 900, 6), "tabloid", "1:50")]:
    sheet_of(L, D, Ht, n)
    nd, err, _ = run_drawing([out, model, f"--paper={paper}"])
    sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
    got = [t.text for t in ET.fromstring(sheet).iter(SVG + "text") if (t.text or "").startswith("SCALE")] if sheet else []
    cards_h = [float(r.get("height")) for r in ET.fromstring(sheet).iter(SVG + "rect") if r.get("class") == "part-box"] if sheet else []
    check(f"{L} x {D} x {Ht} mm (x{n}) on {paper} draws at {want} with its part cards at least 30 mm tall, all on the sheet",
          got == [f"SCALE {want} ({paper.upper()})"] and cards_h and min(cards_h) >= 30 and off_sheet(nd, sheet) == [],
          (err, got, cards_h, off_sheet(nd, sheet) if sheet else None))
# right at the edge: on Letter at 1:10 the views take 40 mm plus (L + D) / 10 across (105.4 mm free) and, with one row
# of part cards, 95 mm plus (D + Ht) / 10 down (194.9 mm free)
for (L, D, Ht), want in [((452, 200, 100), 10), ((456, 200, 100), 20), ((300, 200, 798), 10), ((300, 200, 800), 20)]:
    sheet_of(L, D, Ht)
    nd, err, _ = run_drawing([out, model])
    check(f"{L} x {D} x {Ht} mm is just {'inside' if want == 10 else 'past'} what fits Letter at 1:10, so 1:{want}",
          err is None and nd["n_scale"] == want, (err, nd and nd["n_scale"]))
sheet_of(400, 450, 2400)
nd, err, _ = run_drawing([out, model])
iso = nd and nd["paper_box"](nd["views"]["Iso"], *nd["iso_c"], nd["ISO_SCALE"])
check("a tall model's isometric shrinks to fit the top of the right column, centred in it, above the cut list",
      err is None and nd["ISO_SCALE"] < 0.07 and abs(iso[3] - iso[2] - (nd["TY"] - 36)) < 1e-6 and iso[2] >= 14 - 1e-6
      and abs((iso[0] + iso[1]) / 2 - (nd["RX"] + 74)) < 1e-6, (err, iso))
sheet_of(9000, 450, 400)
nd, err, _ = run_drawing([out, model])
iso = nd and nd["paper_box"](nd["views"]["Iso"], *nd["iso_c"], nd["ISO_SCALE"])
check("a long model's isometric is 140 mm wide at most", err is None and abs(iso[1] - iso[0] - 140) < 1e-6, (err, iso))
sheet_of(5000, 100, 100, 3)
nd, err, _ = run_drawing([out, model])
sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
check("15 m of boards on Letter draws at 1:500, everything on the sheet",
      err is None and nd["n_scale"] == 500 and off_sheet(nd, sheet) == [], (err, nd and nd["n_scale"], sheet and off_sheet(nd, sheet)))
sheet_of(900000, 600, 900)
nd, err, _ = run_drawing([out, model])
check("a model too big for any scale draws at 1:1000 rather than failing", err is None and nd["n_scale"] == 1000, err)
sheet_of(300, 200, 150, 6, comp="Drawer front left with a long name")
nd, err, _ = run_drawing([out, model])
sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
root = ET.fromstring(sheet) if sheet else None
card_w = [float(r.get("width")) for r in root.iter(SVG + "rect") if r.get("class") == "part-box"] if sheet else []
labels = [t.text for t in root.iter(SVG + "text") if t.get("font-size") == "2.6"
          and not (t.text or "")[:1].isdigit()] if sheet else []
# DejaVu Sans advance widths in em, measured from the font (not drawing.py's table); 1.0 for anything else,
# which covers a CJK character, the ellipsis and the symbols used here
DEJAVU = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ (x)", (0.684, 0.686, 0.698, 0.77, 0.632, 0.575, 0.775, 0.752, 0.295,
              0.295, 0.656, 0.557, 0.863, 0.748, 0.787, 0.603, 0.787, 0.695, 0.635, 0.611, 0.732, 0.684, 0.989,
              0.685, 0.611, 0.685, 0.318, 0.39, 0.592, 0.39)),
              **dict(zip("abcdefghijklmnopqrstuvwyz\u0301", (0.613, 0.635, 0.55, 0.635, 0.615, 0.352, 0.635, 0.634,
                         0.278, 0.278, 0.579, 0.278, 0.974, 0.634, 0.612, 0.635, 0.635, 0.411, 0.521, 0.392, 0.634,
                         0.592, 0.818, 0.592, 0.525, 0.0))))
drawn = lambda text: sum(DEJAVU.get(c, 1.0) for c in text) * 2.6
check("a long part name is cut to its card's width with an ellipsis, so labels don't run into the next card",
      len(card_w) == 6 and len(labels) == 6 and all(l.endswith("\u2026") and drawn(l) <= w - 2 + 1e-6
                                                    for l, w in zip(labels, card_w)), (card_w, labels))
for comp, kind in (("DRAWER FRONT LEFT SIDE PANEL", "an all-caps name"), ("抽屉前板左侧面板抽屉前板", "a CJK name"),
                   ("Cafe\u0301 cafe\u0301 cafe\u0301 cafe\u0301", "a name with combining accents"),
                   ("OAK 50% @ 3/4 ± 1 #2 GRADE", "a name with symbols"),
                   ("\U0001f44d\U0001f3fd" * 14, "an emoji name with skin tones"),
                   ("A\U0001f1e8\U0001f1e6" * 9, "a name with flags")):
    sheet_of(300, 200, 150, 6, comp=comp)
    nd, err, _ = run_drawing([out, model])
    sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
    root = ET.fromstring(sheet) if sheet else None
    card_w = [float(r.get("width")) for r in root.iter(SVG + "rect") if r.get("class") == "part-box"] if sheet else []
    labels = [t.text for t in root.iter(SVG + "text") if t.get("font-size") == "2.6"
              and not (t.text or "")[:1].isdigit()] if sheet else []
    check(f"{kind} is cut to its card as the font draws it, never inside a letter",
          len(labels) == 6 and all(l.endswith("\u2026") and drawn(l) <= w - 2 + 1e-6 and not (unicodedata.category(l[-2])[0] == "M" or "\U0001f44d" == l[-2]
                                             or sum("\U0001f1e6" <= c <= "\U0001f1ff" for c in l) % 2)
                                   for l, w in zip(labels, card_w)), (card_w, labels))

# a cut list longer than the sheet: the rows that fit, then a line pointing at the CSV, and the ops stay above the title
sheet_of(20, 20, 20, 40)
nd, err, _ = run_drawing([out, model], cairo=FakeCairo())
long_rows = list(csv.DictReader(open(os.path.join(out, "cutlist.csv"), newline=""))) if err is None else []
long_svg = ET.fromstring(open(os.path.join(out, "drawing.svg")).read()) if err is None else ET.Element("x")
long_cells = [(t.text, float(t.get("y")), t.get("class")) for t in long_svg.iter(SVG + "text")]
more = [(t, y) for t, y, _ in long_cells if t.startswith("+ ")]
ops_y = max([y for t, y, _ in long_cells if t.startswith("FAILED") or "ops ok" in t] or [999])
shown = [t for t, _, c in long_cells if c == "td" and t.startswith("#") and t[1:].isdigit()]
check("40 rows on Letter: the rows that fit, '+ N more rows: see sheet 2', the ops above the title block",
      len(long_rows) == 40 and more == [("+ 34 more rows: see sheet 2", 137.0)] and len(shown) == 6
      and ops_y == 167.0, (err, len(shown), more, ops_y))


# ---------- 4. the wood library ----------
cards = "".join(f"=== {k}\n" + materials.card_text(k, f"/tex/{k}.jpg") for k in materials.SPECIES)
golden("wood_cards.txt", cards + "=== library()\n" + json.dumps(materials.library(), indent=1) + "\n")
oak = materials.card_text("white-oak", "/t/Wood022.jpg")
check("white oak: density from SG x 1120, E_L from MOE x 1.1, the ratios, the hardness, the texture",
      all(s in oak for s in ('Density: "762 kg/m^3"', 'YoungsModulusX: "13530 MPa"', 'YoungsModulusY: "2205 MPa"',
                             'YoungsModulusZ: "974 MPa"', 'ShearModulusXY: "1164 MPa"', 'PoissonRatioXZ: "0.428"',
                             'Hardness: "6000"', 'TextureScaling: "0.600"', 'TexturePath: "/t/Wood022.jpg"',
                             'DiffuseColor: "(0.8090, 0.6680, 0.4560, 1.0)"', f'UUID: "{materials.material_uuid("white-oak")}"'))
      and "ShearModulusXZ" not in oak and "ShearModulusYZ" not in oak and "IsotropicLinearElastic" not in oak, oak)
walnut = materials.card_text("black-walnut", "x")
check("walnut has both extra shear moduli; pine has no ratios, so it's isotropic",
      'ShearModulusXZ: "791 MPa"' in walnut and 'ShearModulusYZ: "268 MPa"' in walnut
      and 'YoungsModulus: "9350 MPa"' in materials.card_text("eastern-white-pine", "x")
      and "OrthotropicLinearElastic" not in materials.card_text("eastern-white-pine", "x"), walnut)
lib = materials.library()
check("library: twelve species, each with its key, uuid, texture, grain, sizes and colour",
      len(lib) == 12 and lib[7] == {"key": "poplar", "name": "Poplar (Yellow-poplar)", "uuid": materials.material_uuid("poplar"),
                                    "color": [0.628, 0.475, 0.357], "texture": "Wood058.jpg", "grain": "v",
                                    "size_mm": 400, "end_texture": "poplar_end.jpg", "end_size_mm": 175}, lib[7:8])
lib_path = os.path.join(tmp, "lib", "materials.json")
os.makedirs(os.path.dirname(lib_path))
materials.write_library(lib_path)
check("write_library writes the library (indent 1) and leaves no .tmp", open(lib_path).read() == json.dumps(lib, indent=1)
      and files(os.path.dirname(lib_path)) == ["materials.json"])

user, tex = os.path.join(tmp, "user"), os.path.join(tmp, "tex")
os.makedirs(tex)
for k, v in materials.SPECIES.items():
    write(os.path.join(tex, v[7] + ".jpg"), "jpg-" + k)
    if k != "basswood":
        write(os.path.join(tex, k + "_end.jpg"), "end")
first = materials.install(user, tex)
napkin = os.path.join(user, "Napkin")
card = os.path.join(napkin, "White Oak.FCMat")
check("install copies 12 textures, 11 end grains and writes 12 cards",
      first == 35 and len(files(os.path.join(napkin, "textures"))) == 23
      and open(card, encoding="utf-8").read() == materials.card_text("white-oak", os.path.join(napkin, "textures", "Wood022.jpg"))
      and len([n for n in files(napkin) if n.endswith(".FCMat")]) == 12, first)
check("install again changes nothing", materials.install(user, tex) == 0)
write(os.path.join(tex, "Wood022.jpg"), "a longer white oak texture")
write(card, "edited by hand")
write(os.path.join(napkin, "textures", "poplar_end.jpg"), "eNd")
check("install replaces a texture whose size changed and a card edited by hand, not a same-size texture",
      materials.install(user, tex) == 2 and open(os.path.join(napkin, "textures", "Wood022.jpg")).read()
      == "a longer white oak texture" and open(os.path.join(napkin, "textures", "poplar_end.jpg")).read() == "eNd"
      and open(card, encoding="utf-8").read().startswith("---\n# Written by Napkin"))

print(f"DRAWING SHEET TESTS: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
