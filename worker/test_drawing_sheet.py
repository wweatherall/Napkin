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


def make_fake_qt(pdf=PDF, png=None):
    """Minimal PySide6 stand-in for write_sheets_with_qt: counts pages and writes valid PDF/PNG bytes."""
    png_data = png_bytes() if png is None else png
    qt = types.ModuleType("PySide6")
    qt.pages = []

    class QPdfWriter:
        def __init__(self, path):
            self.path, self.pages = path, 1
        def setPageSize(self, _s): pass
        def setPageMargins(self, _m): pass
        def setResolution(self, _r): pass
        def newPage(self): self.pages += 1

    class QPainter:
        def __init__(self): self.target = None
        def begin(self, target): self.target = target; return True
        def end(self):
            if isinstance(self.target, QPdfWriter):
                qt.pages.append(self.target.pages)
                write(self.target.path, pdf)
            return True

    class QImage:
        Format_RGB32 = 0
        def __init__(self, _w, _h, _fmt): pass
        def fill(self, _c): pass
        def save(self, path): write(path, png_data); return True

    class QSvgRenderer:
        def __init__(self, _src): pass
        def isValid(self): return True
        def render(self, _painter): pass

    qt.QtCore = types.SimpleNamespace(QSizeF=lambda w, h: (w, h), QMarginsF=lambda *a: a, QByteArray=lambda b: b)
    qt.QtGui = types.SimpleNamespace(
        QGuiApplication=types.SimpleNamespace(instance=lambda: object()),
        QPdfWriter=QPdfWriter,
        QPageSize=types.SimpleNamespace(Millimeter=0, __call__=lambda *a: a),
        QPainter=QPainter,
        QImage=QImage,
        QColor=lambda c: c,
    )
    qt.QtGui.QPageSize = type("QPageSize", (), {"Millimeter": 0, "__init__": lambda self, *a: None})
    qt.QtSvg = types.SimpleNamespace(QSvgRenderer=QSvgRenderer)
    return qt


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
    """What a sheet draws outside its 10 mm border (drawing_sheets.drawn_outside). [] when everything is on it."""
    from drawing_sheets import drawn_outside
    return drawn_outside(svg_text, d["extents"])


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
check("every scratch output is in OUTDIR and no stage folder is left",
      files(out) == sorted(OUTPUTS + ("bodies.json", "part_views.json", "views.json")), files(out))
dest_pdf, dest_csv = os.path.join(dest, "Bench & Co_drawing.pdf"), os.path.join(dest, "Bench & Co_cutlist.csv")
check("the destination gets <model>_drawing.pdf and <model>_cutlist.csv and nothing else",
      files(dest) == ["Bench & Co_cutlist.csv", "Bench & Co_drawing.pdf"], files(dest))
check("the destination files are the scratch ones",
      os.path.exists(dest_pdf) and open(dest_pdf, "rb").read() == PDF
      and open(dest_csv).read() == open(os.path.join(out, "cutlist.csv")).read())
root = ET.fromstring(svg) if svg else ET.Element("x")
rows = list(csv.DictReader(open(os.path.join(out, "cutlist.csv"), newline="")))
check("cut list groups identical boards, keeps order, names materials, short IDs",
      [(r["part"], r["qty"], r["thickness"], r["width"], r["length"], r["material"], r["ids"]) for r in rows] == [
          ("Leg", "2", "38", "38", "430", "White Oak", "b1 b2"),
          ("Top", "1", "19", "400", "600", "Black Walnut", "b3"),
          ("Part 1", "1", "19", "90.2", "522.5", "mystery", "b4"),
          ("Part 2", "1", "12", "60", "300", "-", "b5"),
          ("Slat", "8", "9.5", "40", "482", "Poplar (Yellow-poplar)",
           "b6 b7 b8 b9 b10 b11 b1234 imported-board-from-an-old-file"),
          ("Rail", "1", "19", "50", "444", "Hard Maple", "b12"),
          ("Stretcher", "1", "19", "50", "444", "Hard Maple", "b13")], rows)
cards = [r for r in root.iter("{http://www.w3.org/2000/svg}rect") if r.get("class") == "part-box"]
check("the chair's views fill sheet 1, so its part cards go to the next sheet; the whole sheet is inside its border",
      cards == [] and off_sheet(d, svg) == [], (len(cards), off_sheet(d, svg)))

# ---------- 2. the helpers drawing.py defines, called directly ----------
if d:
    good_png, good_pdf = write(os.path.join(tmp, "g.png"), png_bytes(3, 2)), write(os.path.join(tmp, "g.pdf"), PDF)
    bad = lambda name, data: write(os.path.join(tmp, name), data)
    missing = os.path.join(tmp, "missing")
    hdr = "part,qty,thickness,width,length,material,ids"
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

before = files(dest), open(dest_pdf, "rb").read()
_, err, said = run_drawing([out, model, dest, ])
check("no renderer with a destination fails and leaves the destination's files alone",
      err is not None and err.startswith("drawing render failed: no PDF renderer installed")
      and (files(dest), open(dest_pdf, "rb").read()) == before and os.path.exists(os.path.join(out, "drawing.svg")), err)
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
_, err, _ = run_drawing([out, fcstd(os.path.join(tmp, "Plain.FCStd"), None)])
check("a model with no journal asks for a save", err == "no Napkin journal in Plain.FCStd: save the model first", err)
write(os.path.join(out, "bodies.json"), "[]")
_, err, _ = run_drawing([out, model])
check("no boards: nothing to draw", err == "no boards to draw", err)

# the chair on A3: 1:10, the board IDs listed under their rows
write(os.path.join(out, "views.json"), json.dumps(views))
write(os.path.join(out, "bodies.json"), json.dumps(bodies))
write(os.path.join(out, "part_views.json"), json.dumps(part_views))
nd, err, _ = run_drawing([out, model, "--paper=a3"])
a3 = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
a3_cells = [t.text for t in ET.fromstring(a3).iter(SVG + "text")] if a3 else []
check("on A3 the chair is 1:8 and its cut list wraps the long ID lists under their rows",
      'viewBox="0 0 420 297"' in a3 and "SCALE 1:8 (A3)" in a3_cells and "b6 b7 b8 b9 b10 b11" in a3_cells
      and "b1234" in a3_cells and "imported-board-from-an-old-file" in a3_cells and off_sheet(nd, a3) == [],
      (err, off_sheet(nd, a3) if a3 else None))
for paper, name, size in (("tabloid", "TABLOID", "431.8 279.4"), ("a4", "A4", "297 210"), ("letter", "LETTER", "279.4 215.9")):
    nd, err, _ = run_drawing([out, model, f"--paper={paper}"])
    sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
    check(f"--paper={paper}: a {size} mm sheet named {name} in the title block, everything inside its border",
          f'viewBox="0 0 {size}"' in sheet and f"({name})</text>" in sheet and off_sheet(nd, sheet) == [],
          (err, off_sheet(nd, sheet) if sheet else None))

# the scale ramps both ways: the largest standard scale that keeps the views on the sheet; part cards go under them
# only when the room left is at least 30 mm a row
write(os.path.join(out, "part_views.json"), json.dumps({f"b{i}": part.format(0, 0, 300, 40) for i in range(1, 7)}))
for (L, D, Ht, n), paper, want in [((400, 450, 2400, 1), "letter", "1:20"), ((400, 450, 2400, 1), "a3", "1:15"),
                                   ((40, 30, 25, 1), "letter", "1:1"), ((40, 30, 25, 1), "a3", "1:1"),
                                   ((300, 200, 150, 1), "letter", "1:5"),
                                   ((1500, 600, 900, 6), "tabloid", "1:40")]:
    sheet_of(L, D, Ht, n)
    nd, err, _ = run_drawing([out, model, f"--paper={paper}"])
    sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
    got = [t.text for t in ET.fromstring(sheet).iter(SVG + "text") if (t.text or "").startswith("SCALE")] if sheet else []
    cards_h = [float(r.get("height")) for r in ET.fromstring(sheet).iter(SVG + "rect") if r.get("class") == "part-box"] if sheet else []
    check(f"{L} x {D} x {Ht} mm (x{n}) on {paper} draws at {want}, any part cards at least 30 mm tall, all on the sheet",
          got == [f"SCALE {want} ({paper.upper()})"] and min(cards_h, default=30) >= 30
          and (L > 40 or bool(cards_h)) and off_sheet(nd, sheet) == [],
          (err, got, cards_h, off_sheet(nd, sheet) if sheet else None))
sheet_of(5000, 100, 100, 3)
nd, err, _ = run_drawing([out, model])
sheet = open(os.path.join(out, "drawing.svg")).read() if err is None else ""
check("15 m of boards on Letter draws at 1:200, everything on the sheet",
      err is None and nd["n_scale"] == 200 and off_sheet(nd, sheet) == [], (err, nd and nd["n_scale"], sheet and off_sheet(nd, sheet)))
sheet_of(900000, 600, 900)
nd, err, _ = run_drawing([out, model])
check("a model too big for any scale draws at 1:1000 rather than failing", err is None and nd["n_scale"] == 1000, err)

# a cut list longer than the sheet: without PySide6 the fallback PDF has only sheet 1, so it points at the CSV;
# with PySide6 all sheets are rendered and sheet 1 points at sheet 2.
write(os.path.join(out, "part_views.json"), json.dumps({f"b{i}": part.format(0, 0, 300, 40) for i in range(1, 10)}))
sheet_of(20, 20, 20, 40)
nd, err, said = run_drawing([out, model], cairo=FakeCairo())
long_rows = list(csv.DictReader(open(os.path.join(out, "cutlist.csv"), newline=""))) if err is None else []
long_svg = ET.fromstring(open(os.path.join(out, "drawing.svg")).read()) if err is None else ET.Element("x")
long_cells = [(t.text, float(t.get("y")), t.get("class")) for t in long_svg.iter(SVG + "text")]
more = [(t, y) for t, y, _ in long_cells if t.startswith("+ ")]
parts_hdr = [t for t, _, c in long_cells if c == "vl" and t.startswith("PARTS")]
sheet_num = [t for t, _, c in long_cells if c == "tb" and t.startswith("SHEET ")]
ops_y = max([y for t, y, _ in long_cells if t.startswith("FAILED") or "ops ok" in t] or [999])
shown = [t for t, _, c in long_cells if c == "td" and t.startswith("#") and t[1:].isdigit()]
check("40 rows on Letter without PySide6: fallback PDF is 1 sheet, points at CSV, never claims sheet 2",
      len(long_rows) == 40 and more == [("+ 31 more rows: see the cut list CSV", 133.0)] and len(shown) == 9
      and ops_y == 163.0 and parts_hdr == ["PARTS (NTS, 1–6 of 9)"] and sheet_num == ["SHEET 1 OF 1"]
      and "(1 sheet)" in said, (err, len(shown), more, parts_hdr, sheet_num, ops_y, said))
qt = make_fake_qt()
nd_qt, err_qt, said_qt = run_drawing([out, model], qt=qt)
qt_svg = ET.fromstring(open(os.path.join(out, "drawing.svg")).read()) if err_qt is None else ET.Element("x")
qt_cells = [(t.text, float(t.get("y")), t.get("class")) for t in qt_svg.iter(SVG + "text")]
qt_more = [(t, y) for t, y, _ in qt_cells if t.startswith("+ ")]
qt_parts_hdr = [t for t, _, c in qt_cells if c == "vl" and t.startswith("PARTS")]
qt_sheet_num = [t for t, _, c in qt_cells if c == "tb" and t.startswith("SHEET ")]
check("40 rows on Letter with PySide6: multi-sheet PDF points at sheet 2 and counts every sheet",
      err_qt is None and qt_more == [("+ 31 more rows: see sheet 2", 133.0)]
      and qt_parts_hdr == ["PARTS (NTS, 1–6 of 9; rest on sheet 2)"]
      and qt.pages == [nd_qt["total_sheets"]] and qt_sheet_num == [f"SHEET 1 OF {nd_qt['total_sheets']}"]
      and f"({nd_qt['total_sheets']} sheets)" in said_qt,
      (err_qt, qt_more, qt_parts_hdr, qt_sheet_num, qt.pages, said_qt))


# ---------- 3b. H786: joint notes, model names, and imperial cutlist CSV ----------
from drawing_sheets import _format_joint_summary, format_length, group_parts  # noqa: E402
_f_in = lambda v: format_length(v, "in-frac:1/16")
check("H786: joint callouts name tenon, haunch, groove, mortise, bevel and moulding with edge/face offsets",
      "1 1/2\" from bottom edge, 5/8\" from back face" in _format_joint_summary(
          {"kind": "tenon", "end": "left", "x0": 0.0, "x1": 127.0, "y0": 38.1, "y1": 101.6, "z0": 15.875, "z1": 28.575},
          _f_in, 812.8, 228.6, 44.45)
      and _format_joint_summary(
          {"kind": "haunch", "end": "left", "x0": 114.3, "x1": 127.0, "y0": 0.0, "y1": 38.1, "z0": 15.875, "z1": 28.575},
          _f_in, 812.8, 228.6, 44.45).startswith("Haunch (left end):")
      and _format_joint_summary(
          {"kind": "groove", "x0": 0.0, "x1": 2032.0, "y0": 114.3, "y1": 127.0, "z0": 15.875, "z1": 28.575,
           "depth": 12.7, "width": 12.7, "face": "top edge"},
          _f_in, 2032.0, 127.0, 44.45).startswith("Groove (top edge): full length")
      and _format_joint_summary(
          {"kind": "bevel", "x0": 12.7, "x1": 692.15, "y0": 12.7, "y1": 234.95, "z0": 1.39, "z1": 11.11,
           "width": 38.1, "depth": 11.11, "face": "back face"},
          _f_in, 704.85, 247.65, 34.925).startswith("Bevel (back face): 1 1/2\" wide")
      and _format_joint_summary(
          {"kind": "moulding", "x0": 0.0, "x1": 914.4, "y0": 0.0, "y1": 508.0, "z0": 0.0, "z1": 19.05,
           "width": 6.35, "depth": 19.05, "face": "back face"},
          _f_in, 914.4, 508.0, 19.05).startswith("Moulding (back face): 1/4\" wide"))
_named_bodies = [
    board(f"b1_{R}", None, [44.45, 127.0, 2032.0], "", [0, 0, 0, 127, 2032, 44.45]),
    board(f"b2_{R}", None, [44.45, 127.0, 2032.0], "", [685.8, 0, 0, 812.8, 2032, 44.45]),
    board(f"b3_{R}", None, [44.45, 228.6, 812.8], "", [0, 0, 0, 812.8, 228.6, 44.45]),
]
_named_pv = {
    "b1": {"label": "Stile", "shape_sig": "s1"},
    "b2": {"label": "Stile", "shape_sig": "s1"},
    "b3": {"label": "Board 3", "shape_sig": "s2"},
}
check("H786: group_parts carries model labels from part_views while ignoring default Board N names",
      [(r["part"], r["qty"]) for r in group_parts(_named_bodies, {}, _named_pv)] == [("Stile", 2), ("Part 1", 1)],
      group_parts(_named_bodies, {}, _named_pv))

_face_groove = {"kind": "groove", "face": "front face", "x0": 0, "x1": 600, "y0": 20, "y1": 28, "z0": 30, "z1": 40,
                "width": 8, "depth": 10}
check("H798: a groove in a face says how far it is from the bottom edge, not from a face",
      _format_joint_summary(_face_groove, str, 600, 100, 40)
      == "Groove (front face): full length (600), 8 × 10 deep, 20 from bottom edge",
      _format_joint_summary(_face_groove, str, 600, 100, 40))

# ---------- 4. the wood library ----------
cards = "".join(f"=== {k}\n" + materials.card_text(k, f"/tex/{k}.jpg") for k in materials.SPECIES)
golden("wood_cards.txt", cards + "=== library()\n" + json.dumps(materials.library(), indent=1) + "\n")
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
