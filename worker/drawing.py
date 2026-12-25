"""Compose a shop drawing (third-angle, Letter by default) from the worker's outputs and the model's journal.

usage: python3 drawing.py OUTDIR MODEL.FCStd [DESTDIR] [--paper=letter|tabloid|a4|a3] [--sheets-dir=DIR]
Sheet 1 shows the assembly in the model's units (fractional inches when imperial); sheets 2..N show each unique part
dimensioned with its quantity (D05, T462). The views are drawn at the largest standard scale (1:1 ... 1:1000) that
keeps them and their dimensions on the sheet (T278); the part cards go under them when there is room.
reads  OUTDIR/views.json, bodies.json, [part_views.json]; the ops, statuses, revision and units from MODEL.FCStd (H249)
writes OUTDIR/drawing.svg, drawing.pdf (multi-page), drawing.png, cutlist.csv (and <model>_drawing.pdf, <model>_cutlist.csv in DESTDIR when given)
prints SHEET done/total as the PDF's sheets are written (main.gd fills the bar by it, H793), then one DRAWING: line"""
import csv
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import unicodedata
from collections import OrderedDict
from textwrap import wrap
from xml.sax.saxutils import escape

from drawing_sheets import (
    COL_W,
    DIM_SIZE,
    EDGE,
    SCALES,
    TEXT_SIZE,
    TITLE_H,
    card_dims,
    char_em,
    clean_model_title,
    fit_label,
    fit_title_lines,
    format_length,
    group_parts,
    is_raw_id,
    joins_previous,
    part_view_entry,
    place_techdraw_view,
    read_units,
    render_continuation_sheets,
    render_part_sheet,
    render_title_block,
    sheet_svg,
    short_id,
    text_width_mm,
    unit_label,
    write_sheets_with_qt,
)
from journal_file import read_journal
from materials import library

try:
    from PySide6 import QtCore as _QtCore, QtGui as _QtGui, QtSvg as _QtSvg  # noqa: F401
    has_qt = True
except ImportError:
    has_qt = False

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


PAPERS = OrderedDict([    # landscape sheets, mm: the name in the title block, width, height
    ("letter", ("LETTER", 279.4, 215.9)),
    ("tabloid", ("TABLOID", 431.8, 279.4)),
    ("a4", ("A4", 297.0, 210.0)),
    ("a3", ("A3", 420.0, 297.0)),
])
USAGE = "usage: python3 drawing.py OUTDIR MODEL.FCStd [DESTDIR] [--paper=" + "|".join(PAPERS) + "] [--sheets-dir=DIR]"
args = [a for a in sys.argv[1:] if not a.startswith("--paper=") and not a.startswith("--sheets-dir=")]
paper_args = [a[len("--paper="):] for a in sys.argv[1:] if a.startswith("--paper=")]
sheets_dir_args = [a[len("--sheets-dir="):] for a in sys.argv[1:] if a.startswith("--sheets-dir=")]
if (len(args) not in (2, 3) or len(paper_args) > 1 or len(sheets_dir_args) > 1
        or (paper_args and paper_args[0] not in PAPERS)):
    sys.exit(USAGE)
paper = paper_args[0] if paper_args else "letter"
sheets_dir = sheets_dir_args[0] if sheets_dir_args else ""
out, model_path = args[0], args[1]
dest = args[2] if len(args) == 3 and args[2] else ""
model_name = os.path.splitext(os.path.basename(model_path))[0]
display_title = clean_model_title(model_path)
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
units_spec = read_units(model_path)
units_text = unit_label(units_spec)

PAPER_NAME, W, H = PAPERS[paper]
RX = W - EDGE - COL_W  # the right column (isometric, cut list, ops, title block)
ASM_ISO_H = 56.0         # the corner isometric's box
TY = EDGE + ASM_ISO_H + 12  # the cut list's header line
ISO_SCALE_MAX = 0.07     # the isometric is never larger than this, smaller when it wouldn't fit above the cut list
CARD_MIN = 30.0          # a part card goes under the views only when it can be at least this tall
CARD_MIN_W = 26.0        # and cards wrap to a second row rather than get narrower than this (their labels fit)
CARD_GAP = 4.0
LINE = 0.35              # visible-line weight on paper, mm


def num(v):
    """A paper coordinate as written into the SVG: two decimals at most."""
    return f"{v:.2f}".rstrip("0").rstrip(".")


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


def turned_place(svg, cx, cy, s):
    """The same view a quarter turn anticlockwise about its centre."""
    return place(svg, cx, cy, s).replace(f"scale({s})", f"scale({s}) rotate(-90)")


def paper_box(svg, cx, cy, s, turned=False):
    x0, x1, y0, y1 = extents(svg)
    if turned:
        x0, x1, y0, y1 = y0, y1, -x1, -x0
    return cx + x0 * s, cx + x1 * s, cy + y0 * s, cy + y1 * s


def fmt(v):
    return format_length(v, units_spec, bare_mm=True)


def dim_h(x0, x1, y, text, ext_from=None):
    """Horizontal dimension at paper height y; extension lines up/down to ext_from.
    Switches to outside arrows + outside label when a non-empty label is wider than the span."""
    parts = []
    if ext_from is not None:
        for x in (x0, x1):
            parts.append(f'<line x1="{x}" y1="{ext_from}" x2="{x}" y2="{y + (1.5 if y > ext_from else -1.5)}" class="ext"/>')
    txt = str(text)
    span = abs(x1 - x0)
    if txt and span < text_width_mm(txt, DIM_SIZE) + 4.5:
        lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
        tick = 3.5
        parts.append(f'<line x1="{num(lo - tick)}" y1="{num(y)}" x2="{num(lo)}" y2="{num(y)}" class="dim" marker-end="url(#a)"/>')
        parts.append(f'<line x1="{num(hi + tick)}" y1="{num(y)}" x2="{num(hi)}" y2="{num(y)}" class="dim" marker-end="url(#a)"/>')
        parts.append(f'<text x="{num(hi + tick + 1.2)}" y="{num(y + 0.9)}" class="dt" font-size="{DIM_SIZE}" text-anchor="start">{escape(txt)}</text>')
        return "".join(parts)
    parts.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    parts.append(f'<text x="{(x0 + x1) / 2}" y="{y - 1.2}" class="dt" font-size="{DIM_SIZE}" text-anchor="middle">{escape(txt)}</text>')
    return "".join(parts)


def dim_v(y0, y1, x, text, ext_from=None):
    parts = []
    if ext_from is not None:
        for y in (y0, y1):
            parts.append(f'<line x1="{ext_from}" y1="{y}" x2="{x + (1.5 if x > ext_from else -1.5)}" y2="{y}" class="ext"/>')
    txt = str(text)
    span = abs(y1 - y0)
    if txt and span < text_width_mm(txt, DIM_SIZE) + 4.5:
        lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
        tick = 3.5
        parts.append(f'<line x1="{num(x)}" y1="{num(lo - tick)}" x2="{num(x)}" y2="{num(lo)}" class="dim" marker-end="url(#a)"/>')
        parts.append(f'<line x1="{num(x)}" y1="{num(hi + tick)}" x2="{num(x)}" y2="{num(hi)}" class="dim" marker-end="url(#a)"/>')
        if lo - tick - 1.2 < 14.0:
            parts.append(f'<text x="{num(x - 1.4)}" y="{num((lo + hi) / 2 + 0.9)}" class="dt" font-size="{DIM_SIZE}" text-anchor="end">{escape(txt)}</text>')
        else:
            parts.append(f'<text x="{num(x)}" y="{num(lo - tick - 1.2)}" class="dt" font-size="{DIM_SIZE}" text-anchor="middle">{escape(txt)}</text>')
        return "".join(parts)
    parts.append(f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    xm, ym = x - 1.2, (y0 + y1) / 2
    parts.append(f'<text x="{xm}" y="{ym}" class="dt" font-size="{DIM_SIZE}" text-anchor="middle" transform="rotate(-90 {xm} {ym})">{escape(txt)}</text>')
    return "".join(parts)


# overall model extents (mm)
bx = [b["world_bbox"] for b in bodies]
X0, Y0, Z0 = min(b[0] for b in bx), min(b[1] for b in bx), min(b[2] for b in bx)
X1, Y1, Z1 = max(b[3] for b in bx), max(b[4] for b in bx), max(b[5] for b in bx)
L, D, Ht = X1 - X0, Y1 - Y0, Z1 - Z0

# cut list: group truly identical boards (name, size, material, AND shape signature)
material_names = {entry["key"]: entry["name"] for entry in library()}
rows = group_parts(bodies, material_names, part_views)

# per-part views matching the cut list (accepts rich part_views dicts or legacy SVG strings)
part_cards_all = []
for idx, r in enumerate(rows, 1):
    vis_id = next((bid for bid in r["ids"].split() if part_view_entry(part_views, bid).get("iso")), "")
    if vis_id:
        part_cards_all.append((idx, r, part_view_entry(part_views, vis_id)["iso"]))
part_cards = part_cards_all[:6]
overflow_cards = part_cards_all[6:]
per_row = max(1, int((RX - 5 - EDGE - 2 + CARD_GAP) // (CARD_MIN_W + CARD_GAP)))
card_rows = -(-len(part_cards) // per_row)                       # ceil; 0 with no cards
card_cols = -(-len(part_cards) // card_rows) if card_rows else 0  # rows as even as they go


# assembly positions (interior rails and muntins, or a table's legs), dimensioned from the model's low corner; known
# before the layout so their dimensions are part of the space the views take
legs = [b for b in bodies if b["component"] == "Leg"]
flat = D > Ht * 2.0  # a flat frame or door lying in XY: the Top view is its face
interior_rails, interior_muntins = [], []
if not legs:
    axis, origin, limit = (1, Y0, Y1) if flat else (2, Z0, Z1)
    interior_rails = sorted({
        round(b["world_bbox"][axis] - origin, 4)
        for b in bodies
        if (b["world_bbox"][3] - b["world_bbox"][0]) >= L * 0.7
        and origin + 1.0 < b["world_bbox"][axis] < limit - 1.0
    })[:4]
    if flat:
        interior_muntins = sorted({
            round(b["world_bbox"][0] - X0, 4)
            for b in bodies
            if (b["world_bbox"][4] - b["world_bbox"][1]) >= D * 0.2
            and (b["world_bbox"][3] - b["world_bbox"][0]) < L * 0.2
            and X0 + 1.0 < b["world_bbox"][0]
            and b["world_bbox"][3] < X1 - 1.0
        })[:4]

GAP_V = 10.0  # between the top and front views
rail_room = 7 + 8 * (len(interior_rails) - 1) + 5 if interior_rails else 0
top_extra = 5 + 6 * len(interior_muntins) if interior_muntins else 0
MAIN_X1 = RX - 3.0
MAIN_W, MAIN_H = MAIN_X1 - EDGE, H - 2 * EDGE


def arrange(s):
    """Third angle (top above front, right side to the right of front) at scale s with the front view's centre at
    (0, 0): the three centres, the box the views take with their dimensions and labels, and the front's bottom.
    A flat model's face is its Top view, so there the face is the main view: its bottom edge (Front) goes under
    it and its right edge (Right, turned upright) beside it, which keeps the long side vertical and the scale up."""
    if flat:
        tc = (0.0, 0.0)
        fc = (0.0, (D / 2 + Ht / 2) * s + GAP_V)
        rc = ((L / 2 + Ht / 2) * s + max(14.0, rail_room + 4.0), 0.0)
        f, t = (paper_box(views[n], *c, s) for n, c in (("Front", fc), ("Top", tc)))
        r = paper_box(views["Right"], *rc, s, turned=True)
        box = (min(f[0], t[0]) - 13, max(f[1], t[1] + rail_room, r[1]) + 2, t[2] - max(8 + top_extra, 13),
               f[3] + 19)
        return fc, tc, rc, box, f[3]
    gap_h = max(14.0, rail_room + 4.0, 20.0 if legs else 0.0)
    fc = (0.0, 0.0)
    tc = (0.0, -(Ht / 2 + D / 2) * s - GAP_V)
    rc = ((L / 2 + D / 2) * s + gap_h, 0.0)
    f, t, r = (paper_box(views[n], *c, s) for n, c in (("Front", fc), ("Top", tc), ("Right", rc)))
    top_pad = max(8 + top_extra, 13 if D * s < 10 else 7)
    bottom_pad = 24 if legs else 19
    box = (min(f[0], t[0]) - 13, max(f[1], t[1] + rail_room, r[1]) + 2, t[2] - top_pad,
           max(f[3] + bottom_pad, r[3] + 19))
    return fc, tc, rc, box, f[3]


def fits(s):
    box = arrange(s)[3]
    return box[1] - box[0] <= MAIN_W and box[3] - box[2] <= MAIN_H


n_scale = next((n for n in SCALES if fits(1.0 / n)), SCALES[-1])
SCALE = 1.0 / n_scale
fc, tc, rc, box, front_bottom = arrange(SCALE)

# The part cards go under the views when the room they leave is enough, else onto a continuation sheet.
card_h, cards_on_sheet = 0.0, False
if part_cards:
    used = box[3] - box[2]
    room = MAIN_H - used - 9 - (card_rows - 1) * CARD_GAP
    card_h = min(46.0, room / card_rows)
    cards_on_sheet = card_h >= CARD_MIN
if not cards_on_sheet:
    overflow_cards = part_cards + overflow_cards
    part_cards, card_rows, card_cols, card_h = [], 0, 0, 0.0
block_h = box[3] - box[2] + (9 + card_rows * card_h + (card_rows - 1) * CARD_GAP if part_cards else 0)
dx = EDGE + max(0.0, (MAIN_W - (box[1] - box[0])) / 2) - box[0]
dy = EDGE + max(0.0, (MAIN_H - block_h) / 2) - box[2]
front_c, top_c, right_c = ((c[0] + dx, c[1] + dy) for c in (fc, tc, rc))
cards_y = box[3] + dy

# the isometric sits small in the top right corner
ix0, ix1, iy0, iy1 = extents(views["Iso"])
ISO_SCALE = min(ISO_SCALE_MAX, (COL_W - 8) / max(ix1 - ix0, 1.0), (ASM_ISO_H - 8) / max(iy1 - iy0, 1.0))
iso_c = (RX + COL_W / 2 - (ix0 + ix1) / 2 * ISO_SCALE, EDGE + (ASM_ISO_H - 5) / 2 - (iy0 + iy1) / 2 * ISO_SCALE)

g = []
g.append(place(views["Front"], *front_c, SCALE))
g.append(place(views["Top"], *top_c, SCALE))
g.append((turned_place if flat else place)(views["Right"], *right_c, SCALE))
g.append(place(views["Iso"], *iso_c, ISO_SCALE))

fx0, fx1, fy0, fy1 = paper_box(views["Front"], *front_c, SCALE)
tx0, tx1, ty0, ty1 = paper_box(views["Top"], *top_c, SCALE)
rx0, rx1, ry0, ry1 = paper_box(views["Right"], *right_c, SCALE, turned=flat)

# dimensions
g.append(dim_h(fx0, fx1, fy1 + 9, fmt(L), ext_from=fy0))
g.append(dim_v(fy0, fy1, fx0 - 9, fmt(Ht), ext_from=fx0))
g.append(dim_v(ty0, ty1, tx0 - 9, fmt(D), ext_from=tx0))
g.append(dim_h(rx0, rx1, ry1 + 9, fmt(Ht if flat else D), ext_from=ry1))

# seat height (top of legs) and leg positions, or the rails and muntins
top_lbl_y = ty0 - 4
if legs:
    leg_top = max(b["world_bbox"][5] for b in legs)
    y_leg_top = fy1 - (leg_top - Z0) * SCALE
    g.append(dim_v(y_leg_top, fy1, fx1 + 9, fmt(leg_top - Z0), ext_from=fx1))
    lx = sorted(b["world_bbox"][0] for b in legs)
    g.append(dim_h(fx0, fx0 + (lx[0] - X0) * SCALE, fy1 + 17, fmt(lx[0] - X0), ext_from=fy1))
for ri, off in enumerate(interior_rails):
    base, edge = (ty1, tx1) if flat else (fy1, fx1)
    g.append(dim_v(base - off * SCALE, base, edge + 7 + ri * 8, fmt(off), ext_from=edge))
for mi, off in enumerate(interior_muntins):
    g.append(dim_h(tx0, tx0 + off * SCALE, ty0 - 5 - mi * 6, fmt(off), ext_from=ty0))
if interior_muntins:
    top_lbl_y = ty0 - 5 - len(interior_muntins) * 6 - 2

front_name, top_name, right_name = ("BOTTOM EDGE", "FACE", "RIGHT EDGE") if flat else ("FRONT", "TOP", "RIGHT")
labels = [(front_name, front_c[0], fy1 + (23 if legs else 17)), (top_name, top_c[0], top_lbl_y),
          (right_name, right_c[0], ry1 + 17), ("ISOMETRIC (NTS)", RX + COL_W / 2, EDGE + ASM_ISO_H - 1.0)]
for name, cx, y in labels:
    g.append(f'<text x="{num(cx)}" y="{num(y)}" class="vl" text-anchor="middle">{name}</text>')
g.append(f'<rect x="{num(RX)}" y="{num(EDGE)}" width="{num(COL_W)}" height="{num(ASM_ISO_H)}" class="iso-box"/>')

# ops box: what the model's journal says each op did, under the cut list
ok = sum(1 for o in ops if o.get("status") == "ok")
failed = [o for o in ops if o.get("status") != "ok"][:3]
ops_h = 6 + (10 + 4.5 * (len(failed) - 1) if failed else 5)
row_limit = H - EDGE - TITLE_H - 3 - ops_h  # the ops box's last line stays above the title block


def id_lines(r):
    return wrap(r["ids"], width=24, break_long_words=False, break_on_hyphens=False) if r["part"] != r["ids"] else []


# every row with its board IDs when they fit; else without the IDs; else as many rows as fit and a line saying the
# rest are in the cut list CSV
tx, ty = RX, TY
show_ids = ty + 6 + sum(5 + 3 * len(id_lines(r)) for r in rows) <= row_limit
if show_ids or ty + 6 + 5 * len(rows) <= row_limit:
    shown_rows = len(rows)
else:
    shown_rows = max(0, int((row_limit - ty - 11) // 5))
cols = [("#", 0, 7), ("PART", 7, 29), ("QTY", 37, 8), ("T", 46, 16), ("W", 63, 17), ("L", 80, 18), ("MATERIAL", 98, 18)]
g.append(f'<text x="{num(tx)}" y="{ty - 6}" class="vl">CUT LIST ({escape(units_text)}, finished size)</text>')
for name, cdx, _ in cols:
    g.append(f'<text x="{num(tx + cdx)}" y="{ty}" class="th">{name}</text>')
g.append(f'<line x1="{num(tx)}" y1="{ty + 1.5}" x2="{num(tx + COL_W)}" y2="{ty + 1.5}" class="thin"/>')
y = ty + 6
for idx, r in enumerate(rows[:shown_rows], 1):
    vals = [f"#{idx}", r["part"], r["qty"], fmt(r["thickness"]), fmt(r["width"]), fmt(r["length"]), r["material"]]
    for (_, cdx, cw), value in zip(cols, vals):
        g.append(f'<text x="{num(tx + cdx)}" y="{num(y)}" class="td">{escape(fit_label(str(value), cw, TEXT_SIZE))}</text>')
    for ids in (id_lines(r) if show_ids else []):
        y += 3
        g.append(f'<text x="{num(tx + 8)}" y="{num(y)}" class="td">{escape(fit_label(ids, COL_W - 10, TEXT_SIZE))}</text>')
    y += 5
if shown_rows < len(rows):
    more = len(rows) - shown_rows
    more_where = "see sheet 2" if has_qt else "see the cut list CSV"
    g.append(f'<text x="{num(tx)}" y="{num(y)}" class="td">+ {more} more row{"s" if more > 1 else ""}: {more_where}</text>')
    y += 5

overflow_rows = list(enumerate(rows[shown_rows:], shown_rows + 1))

if part_cards:
    py0 = cards_y + 4
    card_w = min(44.0, (MAIN_W - 2 - CARD_GAP * (card_cols - 1)) / card_cols)
    if overflow_cards:
        cards_title = (f"PARTS (NTS, 1–{len(part_cards)} of {len(part_cards_all)}; rest on sheet 2)"
                       if has_qt else f"PARTS (NTS, 1–{len(part_cards)} of {len(part_cards_all)})")
    else:
        cards_title = "PARTS (NTS)"
    g.append(f'<text x="16" y="{num(py0)}" class="vl">{escape(cards_title)}</text>')
    for ci, (idx, r, psvg) in enumerate(part_cards):
        cx0 = 16 + (ci % card_cols) * (card_w + CARD_GAP)
        cy0 = py0 + 3 + (ci // card_cols) * (card_h + CARD_GAP)
        g.append(f'<rect x="{cx0:.2f}" y="{cy0:.2f}" width="{card_w:.2f}" height="{card_h:.2f}" class="part-box"/>')
        g.append(f'<text x="{cx0 + 2:.2f}" y="{cy0 + 4.2:.2f}" class="th">#{idx}</text>')
        px0, px1, py_0, py_1 = extents(psvg)
        pw, ph = max(px1 - px0, 1.0), max(py_1 - py_0, 1.0)
        vh = max(8.0, card_h - 14.0)
        ps = min((card_w - 6.0) / pw, vh / ph, 0.25)
        vcx = cx0 + card_w / 2.0 - (px0 + px1) / 2.0 * ps
        vcy = cy0 + 5.0 + vh / 2.0 - (py_0 + py_1) / 2.0 * ps
        g.append(place(psvg, vcx, vcy, ps))
        label = f'{r["part"]} (x{r["qty"]})'
        dims, dims_size = card_dims(f'{fmt(r["thickness"])}x{fmt(r["width"])}x{fmt(r["length"])}', card_w - 2)
        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 5.6:.2f}" class="td" text-anchor="middle">{escape(fit_label(label, card_w - 2, TEXT_SIZE))}</text>')
        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 1.8:.2f}" class="td" font-size="{num(dims_size)}" text-anchor="middle">{escape(dims)}</text>')

sy = y + 6
g.append(f'<text x="{num(tx)}" y="{num(sy)}" class="vl">OPS</text>')
g.append(f'<text x="{num(tx)}" y="{num(sy + 5)}" class="td">{ok}/{len(ops)} ops ok, revision {journal.get("rev", "?")}</text>')
for i, o in enumerate(failed):
    msg = escape(str(o.get("message", ""))[:70])
    g.append(f'<text x="{num(tx)}" y="{num(sy + 10 + i * 4.5)}" class="err">FAILED {short_id(o["id"])}: {msg}</text>')

# Continuation sheet(s) for overflow cut-list rows and overflow part cards (every row & card is on paper).
# Without PySide6, the fallback PDF (and drawing.svg) carries only sheet 1.
cont_sheets = []
if not has_qt:
    total_sheets = 1
elif overflow_rows or overflow_cards:
    # First pass to count continuation sheets so total_sheets is exact on every sheet's title block.
    probe_cont = render_continuation_sheets(
        overflow_rows, overflow_cards, 2, 1,
        paper_name=PAPER_NAME, w=W, h=H,
        model_name=display_title, source_name=os.path.basename(model_path),
        rev=journal.get("rev", "?"), units_spec=units_spec,
        extents_fn=extents,
    )
    total_sheets = 1 + len(probe_cont) + len(rows)
    cont_sheets = render_continuation_sheets(
        overflow_rows, overflow_cards, 2, total_sheets,
        paper_name=PAPER_NAME, w=W, h=H,
        model_name=display_title, source_name=os.path.basename(model_path),
        rev=journal.get("rev", "?"), units_spec=units_spec,
        extents_fn=extents,
    )
else:
    total_sheets = 1 + len(rows)

# title block (clean model name, auto-wrapped/shrunk title, clipped source name, sheet counter, model units)
tb = render_title_block(
    RX, H, COL_W, display_title, f"SCALE 1:{n_scale}", PAPER_NAME, units_text,
    os.path.basename(model_path), journal.get("rev", "?"), 1, total_sheets,
)

svg = sheet_svg(W, H, "".join(g) + "\n" + tb)

# Dimensioned sheet per unique part with its quantity (D05, T462)
part_sheets = []
if has_qt:
    part_start = 2 + len(cont_sheets)
    for idx, r in enumerate(rows, 1):
        vis_id = next((bid for bid in r["ids"].split() if part_view_entry(part_views, bid)), "")
        part_sheets.append(render_part_sheet(
            r, idx, part_start + idx - 1, total_sheets,
            paper_name=PAPER_NAME, w=W, h=H,
            model_name=display_title, source_name=os.path.basename(model_path),
            rev=journal.get("rev", "?"), units_spec=units_spec,
            part_entry=part_view_entry(part_views, vis_id) if vis_id else None,
            extents_fn=extents, place_fn=place,
        ))
all_sheets = [svg] + cont_sheets + part_sheets


def write_with_qt(svg_path, pdf_path, png_path):
    """PDF and PNG through Qt's SVG renderer: FreeCAD's own python has it, so the app needs nothing installed
    (H249). Writes all sheets (assembly + unique parts) into a single multi-page PDF."""
    return write_sheets_with_qt(all_sheets, pdf_path, png_path, W, H, sheets_dir=sheets_dir or None,
                                progress=lambda done, total: print(f"SHEET {done}/{total}", flush=True))


with tempfile.TemporaryDirectory(prefix=".drawing-stage-", dir=out) as stage_dir:
    stage_svg = os.path.join(stage_dir, "drawing.svg")
    stage_csv = os.path.join(stage_dir, "cutlist.csv")
    stage_pdf = os.path.join(stage_dir, "drawing.pdf")
    stage_png = os.path.join(stage_dir, "drawing.png")
    with open(stage_csv, "w", newline="") as f:
        csv_rows = [
            {
                "part": r["part"],
                "qty": r["qty"],
                "thickness": fmt(r["thickness"]),
                "width": fmt(r["width"]),
                "length": fmt(r["length"]),
                "material": r["material"],
                "ids": r["ids"],
            }
            for r in rows
        ]
        wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(csv_rows)
    with open(stage_svg, "w") as f:
        f.write(svg)
    try:
        made = write_with_qt(stage_svg, stage_pdf, stage_png)
        if not made and cairosvg:
            cairosvg.svg2pdf(bytestring=svg.encode(), write_to=stage_pdf)
            cairosvg.svg2png(bytestring=svg.encode(), write_to=stage_png, output_width=2400)
            if sheets_dir:
                os.makedirs(sheets_dir, exist_ok=True)
                for i, s_svg in enumerate(all_sheets, 1):
                    with open(os.path.join(sheets_dir, f"sheet_{i:02d}.svg"), "w", encoding="utf-8") as sf:
                        sf.write(s_svg)
                    cairosvg.svg2png(bytestring=s_svg.encode(),
                                     write_to=os.path.join(sheets_dir, f"sheet_{i:02d}.png"), output_width=2400)
            made = True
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
        sheet_word = "sheet" if total_sheets == 1 else "sheets"
        print(f"DRAWING: wrote drawing.pdf ({total_sheets} {sheet_word}), drawing.png, drawing.svg and cutlist.csv")
