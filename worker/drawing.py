"""Compose a shop drawing (A3, third-angle) from the worker's outputs and the model's journal.

usage: python3 drawing.py OUTDIR MODEL.FCStd [DESTDIR]
reads  OUTDIR/views.json, bodies.json, [part_views.json]; the ops, their statuses and the revision from MODEL.FCStd's journal (H249)
writes OUTDIR/drawing.svg, drawing.pdf, drawing.png, cutlist.csv (and <model>_drawing.pdf, <model>_cutlist.csv in DESTDIR when given)"""
import csv
import json
import os
import re
import shutil
import struct
import sys
import tempfile
from collections import OrderedDict
from textwrap import wrap
from xml.sax.saxutils import escape

from journal_file import read_journal
from materials import library

try:
    import cairosvg
except (ImportError, OSError):
    cairosvg = None

PDF_MAGIC = b"%PDF-"
PDF_EOF = b"%%EOF"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PNG_IEND = b"\x00\x00\x00\x00IEND\xaeB`\x82"
CUTLIST_HEADER = "part,qty,thickness,width,length,material,ids"


def clear_stale(*paths):
    for path in paths:
        if path and os.path.exists(path):
            os.remove(path)


def valid_pdf_file(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        return data.startswith(PDF_MAGIC) and data.rstrip().endswith(PDF_EOF)
    except OSError:
        return False


def valid_png_file(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        if len(data) < 33 or not data.startswith(PNG_MAGIC) or data[12:16] != b"IHDR":
            return False
        width, height = struct.unpack(">II", data[16:24])
        return width > 0 and height > 0 and data.endswith(PNG_IEND)
    except OSError:
        return False


def valid_cutlist_file(path):
    try:
        with open(path, "r", newline="") as f:
            header = f.readline().strip()
            body = f.readline().strip()
        return header == CUTLIST_HEADER and bool(body)
    except OSError:
        return False


def _stage_copy(src, dest_dir, prefix):
    fd, tmp_path = tempfile.mkstemp(prefix=prefix, suffix=".tmp", dir=dest_dir)
    try:
        with os.fdopen(fd, "wb") as dst, open(src, "rb") as s:
            shutil.copyfileobj(s, dst)
            dst.flush()
            os.fsync(dst.fileno())
        shutil.copymode(src, tmp_path)
        return tmp_path
    except Exception:
        clear_stale(tmp_path)
        raise


def publish_to_dest(stage_pdf, stage_csv, dest, dest_pdf, dest_csv):
    """Stage and validate fresh outputs inside DESTDIR, then atomically replace the destination files."""
    os.makedirs(dest, exist_ok=True)
    tmp_pdf = tmp_csv = backup_csv = None
    replaced_csv = False
    try:
        tmp_pdf = _stage_copy(stage_pdf, dest, ".drawing-pdf-")
        tmp_csv = _stage_copy(stage_csv, dest, ".drawing-csv-")
        if (os.path.getsize(tmp_pdf) != os.path.getsize(stage_pdf)
                or os.path.getsize(tmp_csv) != os.path.getsize(stage_csv)
                or not (valid_pdf_file(tmp_pdf) and valid_cutlist_file(tmp_csv))):
            raise RuntimeError("staged destination outputs failed validation")
        if os.path.isfile(dest_csv):
            backup_csv = _stage_copy(dest_csv, dest, ".drawing-bak-")
        os.replace(tmp_csv, dest_csv)
        tmp_csv = None
        replaced_csv = True
        os.replace(tmp_pdf, dest_pdf)
        tmp_pdf = None
    except Exception as exc:
        if replaced_csv:
            try:
                if backup_csv and os.path.exists(backup_csv):
                    os.replace(backup_csv, dest_csv)
                    backup_csv = None
                elif os.path.exists(dest_csv):
                    os.remove(dest_csv)
            except OSError as rb_exc:
                if backup_csv and os.path.exists(backup_csv):
                    kept_backup = backup_csv
                    backup_csv = None
                    raise RuntimeError(
                        f"{exc}; rollback of {dest_csv} also failed ({rb_exc}); "
                        f"original cutlist backup preserved at {kept_backup}"
                    ) from exc
                raise RuntimeError(f"{exc}; rollback of {dest_csv} also failed ({rb_exc})") from exc
        raise
    finally:
        clear_stale(tmp_pdf, tmp_csv, backup_csv)


if len(sys.argv) not in (3, 4):
    sys.exit("usage: python3 drawing.py OUTDIR MODEL.FCStd [DESTDIR]")
out, model_path = sys.argv[1], sys.argv[2]
dest = sys.argv[3] if len(sys.argv) == 4 and sys.argv[3] else ""
model_name = os.path.splitext(os.path.basename(model_path))[0]
svg_path = os.path.join(out, "drawing.svg")
cutlist_path = os.path.join(out, "cutlist.csv")
pdf_path, png_path = os.path.join(out, "drawing.pdf"), os.path.join(out, "drawing.png")
has_dest = bool(dest) and os.path.realpath(dest) != os.path.realpath(out)
dest_pdf = os.path.join(dest, f"{model_name}_drawing.pdf") if has_dest else ""
dest_csv = os.path.join(dest, f"{model_name}_cutlist.csv") if has_dest else ""
# Clear only generated scratch artifacts in OUTDIR; never remove existing user exports in DESTDIR.
clear_stale(svg_path, cutlist_path, pdf_path, png_path)

journal = read_journal(model_path)
if journal is None:
    sys.exit(f"no Napkin journal in {os.path.basename(model_path)}: save the model first")
with open(os.path.join(out, "views.json")) as f:
    views = json.load(f)
with open(os.path.join(out, "bodies.json")) as f:
    bodies = json.load(f)
if not bodies:
    sys.exit("no boards to draw")
part_views_path = os.path.join(out, "part_views.json")
if os.path.exists(part_views_path):
    with open(part_views_path) as f:
        part_views = json.load(f)
else:
    part_views = {}
ops = [dict(st, id=op.get("id", "?")) for op, st in zip(journal["ops"], journal["status"])]

def short_id(identity):
    """An ID as people read it: b3 for b3_<32 hex> (T67's random part is identity, never shown, H059)."""
    return re.sub(r"^([a-z]+[0-9]+)_[0-9a-f]{32}$", r"\1", identity)


W, H = 420, 297          # A3 landscape, mm
SCALE = 0.1              # 1:10
ISO_SCALE = 0.07
LINE = 0.35              # visible-line weight on paper, mm


def extents(svg):
    """Bounding box of SVG path coordinates, skipping arc radii/flags/angles so X/Y stay aligned."""
    xs, ys = [], []
    token_re = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?")
    arg_counts = {"M": 2, "L": 2, "T": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "A": 7}
    for d in re.findall(r'd="([^"]*)"', svg):
        tokens = token_re.findall(d)
        i, cmd = 0, ""
        cx = cy = 0.0
        while i < len(tokens):
            tok = tokens[i]
            if tok.isalpha():
                cmd = tok
                i += 1
                if cmd in ("Z", "z"):
                    continue
            if not cmd:
                break
            up = cmd.upper()
            rel = cmd.islower()
            need = arg_counts.get(up, 0)
            if need == 0 or i + need > len(tokens):
                break
            vals = [float(tokens[i + k]) for k in range(need)]
            i += need
            if up == "H":
                cx = (cx + vals[0]) if rel else vals[0]
                xs.append(cx); ys.append(cy)
            elif up == "V":
                cy = (cy + vals[0]) if rel else vals[0]
                xs.append(cx); ys.append(cy)
            elif up == "A":
                cx = (cx + vals[5]) if rel else vals[5]
                cy = (cy + vals[6]) if rel else vals[6]
                xs.append(cx); ys.append(cy)
            else:
                for k in range(0, need, 2):
                    px = (cx + vals[k]) if rel else vals[k]
                    py = (cy + vals[k + 1]) if rel else vals[k + 1]
                    xs.append(px); ys.append(py)
                cx, cy = xs[-1], ys[-1]
                if up == "M":
                    cmd = "l" if rel else "L"
    if not xs:
        return 0.0, 1.0, 0.0, 1.0
    return min(xs), max(xs), min(ys), max(ys)


def place(svg, cx, cy, s):
    """Put a TechDraw view (model mm, centred) at paper point (cx, cy) with scale s."""
    svg = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{LINE / s:.3f}"', svg)
    return f'<g transform="translate({cx:.2f},{cy:.2f}) scale({s})">{svg}</g>'


def paper_box(svg, cx, cy, s):
    x0, x1, y0, y1 = extents(svg)
    return cx + x0 * s, cx + x1 * s, cy + y0 * s, cy + y1 * s


def fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def dim_h(x0, x1, y, text, ext_from=None):
    """Horizontal dimension at paper height y; extension lines up/down to ext_from."""
    parts = []
    if ext_from is not None:
        for x in (x0, x1):
            parts.append(f'<line x1="{x}" y1="{ext_from}" x2="{x}" y2="{y + (1.5 if y > ext_from else -1.5)}" class="ext"/>')
    parts.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    parts.append(f'<text x="{(x0 + x1) / 2}" y="{y - 1.2}" class="dt" font-size="2.6" text-anchor="middle">{text}</text>')
    return "".join(parts)


def dim_v(y0, y1, x, text, ext_from=None):
    parts = []
    if ext_from is not None:
        for y in (y0, y1):
            parts.append(f'<line x1="{ext_from}" y1="{y}" x2="{x + (1.5 if x > ext_from else -1.5)}" y2="{y}" class="ext"/>')
    parts.append(f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    xm, ym = x - 1.2, (y0 + y1) / 2
    parts.append(f'<text x="{xm}" y="{ym}" class="dt" font-size="2.6" text-anchor="middle" transform="rotate(-90 {xm} {ym})">{text}</text>')
    return "".join(parts)


# overall model extents (mm)
bx = [b["world_bbox"] for b in bodies]
X0, Y0, Z0 = min(b[0] for b in bx), min(b[1] for b in bx), min(b[2] for b in bx)
X1, Y1, Z1 = max(b[3] for b in bx), max(b[4] for b in bx), max(b[5] for b in bx)
L, D, Ht = X1 - X0, Y1 - Y0, Z1 - Z0

# layout (third angle: top above front, right side to the right of front)
front_c = (110, 145)
top_c = (110, 145 - (Ht / 2 + D / 2) * SCALE - 22)
right_c = (110 + (L / 2 + D / 2) * SCALE + 22, 145)
iso_c = (335, 70)

g = []
g.append(place(views["Front"], *front_c, SCALE))
g.append(place(views["Top"], *top_c, SCALE))
g.append(place(views["Right"], *right_c, SCALE))
g.append(place(views["Iso"], *iso_c, ISO_SCALE))

fx0, fx1, fy0, fy1 = paper_box(views["Front"], *front_c, SCALE)
tx0, tx1, ty0, ty1 = paper_box(views["Top"], *top_c, SCALE)
rx0, rx1, ry0, ry1 = paper_box(views["Right"], *right_c, SCALE)

# dimensions
g.append(dim_h(fx0, fx1, fy1 + 9, fmt(L), ext_from=fy0))
g.append(dim_v(fy0, fy1, fx0 - 9, fmt(Ht), ext_from=fx0))
g.append(dim_v(ty0, ty1, tx0 - 9, fmt(D), ext_from=tx0))
g.append(dim_h(rx0, rx1, ry1 + 9, fmt(D), ext_from=ry1))

# seat height (top of legs) and leg positions, from the bodies themselves
legs = [b for b in bodies if b["component"] == "Leg"]
if legs:
    leg_top = max(b["world_bbox"][5] for b in legs)
    y_leg_top = fy1 - (leg_top - Z0) * SCALE
    g.append(dim_v(y_leg_top, fy1, fx1 + 9, fmt(leg_top - Z0), ext_from=fx1))
    lx = sorted(b["world_bbox"][0] for b in legs)
    g.append(dim_h(fx0, fx0 + (lx[0] - X0) * SCALE, fy1 + 17, fmt(lx[0] - X0), ext_from=fy1))

labels = [("FRONT", front_c, fy1 + 25), ("TOP", top_c, ty0 - 4), ("RIGHT", right_c, ry1 + 17)]
for name, (cx, _), y in labels:
    g.append(f'<text x="{cx}" y="{y}" class="vl" font-size="3.2" text-anchor="middle">{name}</text>')
g.append(f'<text x="{iso_c[0]}" y="{iso_c[1] + 42}" class="vl" font-size="3.2" text-anchor="middle">ISOMETRIC (NTS)</text>')

# cut list: group identical boards (component, size, material)
groups = OrderedDict()
for b in bodies:
    key = (b["component"] or short_id(b["id"]), tuple(b["size"]), b["material"])
    groups.setdefault(key, []).append(short_id(b["id"]))
material_names = {entry["key"]: entry["name"] for entry in library()}
rows = []
for (name, size, mat), ids in groups.items():
    t, w, ln = size
    rows.append({"part": name, "qty": len(ids), "thickness": t, "width": w, "length": ln,
                 "material": material_names.get(mat, mat or "-"), "ids": " ".join(ids)})

tx, ty = 262, 140
cols = [("#", 0), ("PART", 10), ("QTY", 44), ("T", 58), ("W", 72), ("L", 88), ("MATERIAL", 106)]
g.append(f'<text x="{tx}" y="{ty - 6}" class="vl">CUT LIST (mm, finished size)</text>')
for name, dx in cols:
    g.append(f'<text x="{tx + dx}" y="{ty}" class="th">{name}</text>')
g.append(f'<line x1="{tx}" y1="{ty + 1.5}" x2="{tx + 148}" y2="{ty + 1.5}" class="thin"/>')
y = ty + 6
for idx, r in enumerate(rows, 1):
    vals = [f"#{idx}", r["part"], r["qty"], fmt(r["thickness"]), fmt(r["width"]), fmt(r["length"]), r["material"]]
    for (_, dx), value in zip(cols, vals):
        g.append(f'<text x="{tx + dx}" y="{y}" class="td">{escape(str(value))}</text>')
    if r["part"] != r["ids"]:
        for ids in wrap(r["ids"], width=24, break_long_words=False, break_on_hyphens=False):
            y += 3
            g.append(f'<text x="{tx + 10}" y="{y}" class="td">{escape(ids)}</text>')
    y += 5

# per-part views matching the cut list
part_cards = []
for idx, r in enumerate(rows, 1):
    vis_id = next((bid for bid in r["ids"].split() if bid in part_views), "")
    if vis_id:
        part_cards.append((idx, r, part_views[vis_id]))
if part_cards:
    py0 = max(210, fy1 + 28)
    avail_h = max(24.0, 286 - py0)
    shown = part_cards[:6]
    cols_n = len(shown)
    gap = 4.0
    card_w = min(44.0, (236.0 - gap * (cols_n - 1)) / cols_n)
    card_h = min(64.0, avail_h - 5)
    g.append(f'<text x="16" y="{py0}" class="vl">PARTS (NTS)</text>')
    for ci, (idx, r, psvg) in enumerate(shown):
        cx0 = 16 + ci * (card_w + gap)
        cy0 = py0 + 3
        g.append(f'<rect x="{cx0:.2f}" y="{cy0:.2f}" width="{card_w:.2f}" height="{card_h:.2f}" class="part-box"/>')
        g.append(f'<text x="{cx0 + 2:.2f}" y="{cy0 + 4.2:.2f}" class="th">#{idx}</text>')
        px0, px1, py_0, py_1 = extents(psvg)
        pw, ph = max(px1 - px0, 1.0), max(py_1 - py_0, 1.0)
        vh = max(8.0, card_h - 14.0)
        ps = min((card_w - 6.0) / pw, vh / ph, 0.25)
        vcx = cx0 + card_w / 2.0 - (px0 + px1) / 2.0 * ps
        vcy = cy0 + 5.0 + vh / 2.0 - (py_0 + py_1) / 2.0 * ps
        g.append(place(psvg, vcx, vcy, ps))
        dims = f'{fmt(r["thickness"])}x{fmt(r["width"])}x{fmt(r["length"])}'
        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 5.2:.2f}" class="td" font-size="2.6" text-anchor="middle">{escape(r["part"])} (x{r["qty"]})</text>')
        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 1.8:.2f}" class="td" font-size="2.6" text-anchor="middle">{escape(dims)}</text>')

# ops box: what the model's journal says each op did
ok = sum(1 for o in ops if o.get("status") == "ok")
sy = y + 6
g.append(f'<text x="{tx}" y="{sy}" class="vl">OPS</text>')
g.append(f'<text x="{tx}" y="{sy + 5}" class="td">{ok}/{len(ops)} ops ok, revision {journal.get("rev", "?")}</text>')
for i, o in enumerate([o for o in ops if o.get("status") != "ok"][:3]):
    msg = escape(str(o.get("message", ""))[:70])
    g.append(f'<text x="{tx}" y="{sy + 10 + i * 4.5}" class="err">FAILED {short_id(o["id"])}: {msg}</text>')

# title block
title = escape(model_name)
tb = f'''
<rect x="262" y="252" width="148" height="35" class="thin"/>
<line x1="262" y1="266" x2="410" y2="266" class="thin"/>
<line x1="336" y1="266" x2="336" y2="287" class="thin"/>
<text x="266" y="262" class="tt">{title}</text>
<text x="266" y="273" class="td">SCALE 1:10 (A3)</text>
<text x="266" y="279" class="td">THIRD-ANGLE PROJECTION</text>
<text x="266" y="285" class="td">UNITS: mm</text>
<text x="340" y="273" class="td">SOURCE: {escape(os.path.basename(model_path))}</text>
<text x="340" y="279" class="td">REVISION {journal.get("rev", "?")}</text>
<text x="340" y="285" class="td">FreeCAD TechDraw views</text>
'''

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">
<defs>
 <marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
  <path d="M 0 2 L 5 5 L 0 8" fill="none" stroke="#000" stroke-width="1.2"/></marker>
 <style>
  .dim {{ stroke:#000; stroke-width:0.18; fill:none }}
  .ext {{ stroke:#000; stroke-width:0.13; fill:none }}
  .thin {{ stroke:#000; stroke-width:0.25; fill:none }}
  .part-box {{ stroke:#ccc; stroke-width:0.2; fill:none }}
  text {{ font-family: 'DejaVu Sans', Helvetica, sans-serif; fill:#000 }}
  .dt {{ font-size:2.6px }}
  .vl {{ font-size:3.2px; font-weight:bold; letter-spacing:0.3px }}
  .th {{ font-size:2.6px; font-weight:bold }}
  .td {{ font-size:2.6px }}
  .tt {{ font-size:5px; font-weight:bold }}
  .err {{ font-size:2.4px; fill:#b00020 }}
 </style>
</defs>
<rect width="{W}" height="{H}" fill="#fff"/>
<rect x="10" y="10" width="{W - 20}" height="{H - 20}" fill="none" stroke="#000" stroke-width="0.5"/>
{"".join(g)}
{tb}
</svg>'''

def write_with_qt(svg_path, pdf_path, png_path):
    """PDF and PNG through Qt's SVG renderer: FreeCAD's own python has it, so the app needs nothing installed
    (H249). Returns False when Qt isn't installed; raises RuntimeError if Qt fails to render or save."""
    try:
        from PySide6 import QtCore, QtGui, QtSvg
    except ImportError:
        return False
    app = QtGui.QGuiApplication.instance() or QtGui.QGuiApplication(["drawing", "-platform", "offscreen"])
    renderer = QtSvg.QSvgRenderer(svg_path)
    if not renderer.isValid():
        raise RuntimeError(f"Qt SVG renderer could not load {os.path.basename(svg_path)}")
    pdf = QtGui.QPdfWriter(pdf_path)
    pdf.setPageSize(QtGui.QPageSize(QtCore.QSizeF(W, H), QtGui.QPageSize.Millimeter))
    pdf.setPageMargins(QtCore.QMarginsF(0, 0, 0, 0))
    pdf.setResolution(300)
    painter = QtGui.QPainter()
    if not painter.begin(pdf):
        raise RuntimeError(f"Qt PDF writer could not open {os.path.basename(pdf_path)}")
    try:
        renderer.render(painter)
        ended = painter.end()
    except Exception:
        painter.end()
        raise
    if not ended:
        raise RuntimeError(f"Qt PDF writer failed to finish {os.path.basename(pdf_path)}")
    image = QtGui.QImage(2400, round(2400 * H / W), QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor("white"))
    painter = QtGui.QPainter()
    if not painter.begin(image):
        raise RuntimeError("Qt painter could not start PNG render")
    try:
        renderer.render(painter)
        ended = painter.end()
    except Exception:
        painter.end()
        raise
    if not ended:
        raise RuntimeError("Qt painter failed to finish PNG render")
    if not image.save(png_path):
        raise RuntimeError(f"Qt could not save {os.path.basename(png_path)}")
    return True


with tempfile.TemporaryDirectory(prefix=".drawing-stage-", dir=out) as stage_dir:
    stage_svg = os.path.join(stage_dir, "drawing.svg")
    stage_csv = os.path.join(stage_dir, "cutlist.csv")
    stage_pdf = os.path.join(stage_dir, "drawing.pdf")
    stage_png = os.path.join(stage_dir, "drawing.png")
    with open(stage_csv, "w", newline="") as f:
        wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows)
    with open(stage_svg, "w") as f:
        f.write(svg)
    try:
        if cairosvg:
            cairosvg.svg2pdf(bytestring=svg.encode(), write_to=stage_pdf)
            cairosvg.svg2png(bytestring=svg.encode(), write_to=stage_png, output_width=2400)
            made = True
        else:
            made = write_with_qt(stage_svg, stage_pdf, stage_png)
        if made and not (valid_pdf_file(stage_pdf) and valid_png_file(stage_png)
                         and valid_cutlist_file(stage_csv) and os.path.getsize(stage_svg) > 0):
            raise RuntimeError("renderer did not produce complete valid PDF and PNG outputs")
        os.replace(stage_svg, svg_path)
        os.replace(stage_csv, cutlist_path)
        if made:
            os.replace(stage_pdf, pdf_path)
            os.replace(stage_png, png_path)
    except Exception as exc:
        clear_stale(svg_path, cutlist_path, pdf_path, png_path)
        sys.exit(f"drawing render failed: {exc}")

if not made:
    if has_dest:
        # Preserve existing user exports in DESTDIR, but fail so callers (e.g. main.gd) cannot
        # treat a pre-existing destination PDF as a newly exported drawing.
        sys.exit("drawing render failed: no PDF renderer installed (neither CairoSVG nor Qt); "
                 "wrote drawing.svg and cutlist.csv in scratch outdir and left destination unchanged")
    print("DRAWING: wrote drawing.svg and cutlist.csv (no PDF: neither CairoSVG nor Qt is installed for this python)")
else:
    if has_dest:
        try:
            publish_to_dest(pdf_path, cutlist_path, dest, dest_pdf, dest_csv)
        except Exception as exc:
            clear_stale(svg_path, cutlist_path, pdf_path, png_path)
            sys.exit(f"drawing export failed: {exc}")
        print(f"DRAWING: wrote {dest_pdf} and {dest_csv}")
    else:
        print("DRAWING: wrote drawing.pdf, drawing.png, drawing.svg and cutlist.csv")
