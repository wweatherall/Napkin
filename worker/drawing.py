"""Compose a shop drawing (third-angle, Letter by default) from the worker's outputs and the model's journal.

usage: python3 drawing.py OUTDIR MODEL.FCStd [DESTDIR] [--paper=letter|tabloid|a4|a3] [--sheets-dir=DIR]
Sheet 1 shows the assembly in the model's units (fractional inches when imperial); sheets 2..N show each unique part
dimensioned with its quantity (D05, T462). The views are drawn at the largest standard scale (1:1 ... 1:1000) that
keeps them, their dimensions and the part cards on the sheet (T278).
reads  OUTDIR/views.json, bodies.json, [part_views.json]; the ops, statuses, revision and units from MODEL.FCStd (H249)
writes OUTDIR/drawing.svg, drawing.pdf (multi-page), drawing.png, cutlist.csv (and <model>_drawing.pdf, <model>_cutlist.csv in DESTDIR when given)"""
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
    SCALES,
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
    short_id,
    text_width_mm,
    unit_label,
    write_sheets_with_qt,
)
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
RX = W - 158             # the right column (isometric, cut list, ops, title block): 148 mm wide, 10 mm from the edge
TY = round(0.47 * H)     # the cut list's header line
ISO_SCALE_MAX = 0.07     # the isometric is never larger than this, smaller when it wouldn't fit above the cut list
CARD_MIN = 30.0          # the scale is picked so a part card is at least this tall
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


def paper_box(svg, cx, cy, s):
    x0, x1, y0, y1 = extents(svg)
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
    if txt and span < text_width_mm(txt, 2.6) + 4.5:
        lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
        tick = 3.5
        parts.append(f'<line x1="{num(lo - tick)}" y1="{num(y)}" x2="{num(lo)}" y2="{num(y)}" class="dim" marker-end="url(#a)"/>')
        parts.append(f'<line x1="{num(hi + tick)}" y1="{num(y)}" x2="{num(hi)}" y2="{num(y)}" class="dim" marker-end="url(#a)"/>')
        parts.append(f'<text x="{num(hi + tick + 1.2)}" y="{num(y + 0.9)}" class="dt" font-size="2.6" text-anchor="start">{escape(txt)}</text>')
        return "".join(parts)
    parts.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    parts.append(f'<text x="{(x0 + x1) / 2}" y="{y - 1.2}" class="dt" font-size="2.6" text-anchor="middle">{escape(txt)}</text>')
    return "".join(parts)


def dim_v(y0, y1, x, text, ext_from=None):
    parts = []
    if ext_from is not None:
        for y in (y0, y1):
            parts.append(f'<line x1="{ext_from}" y1="{y}" x2="{x + (1.5 if x > ext_from else -1.5)}" y2="{y}" class="ext"/>')
    txt = str(text)
    span = abs(y1 - y0)
    if txt and span < text_width_mm(txt, 2.6) + 4.5:
        lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
        tick = 3.5
        parts.append(f'<line x1="{num(x)}" y1="{num(lo - tick)}" x2="{num(x)}" y2="{num(lo)}" class="dim" marker-end="url(#a)"/>')
        parts.append(f'<line x1="{num(x)}" y1="{num(hi + tick)}" x2="{num(x)}" y2="{num(hi)}" class="dim" marker-end="url(#a)"/>')
        if lo - tick - 1.2 < 14.0:
            parts.append(f'<text x="{num(x - 1.4)}" y="{num((lo + hi) / 2 + 0.9)}" class="dt" font-size="2.6" text-anchor="end">{escape(txt)}</text>')
        else:
            parts.append(f'<text x="{num(x)}" y="{num(lo - tick - 1.2)}" class="dt" font-size="2.6" text-anchor="middle">{escape(txt)}</text>')
        return "".join(parts)
    parts.append(f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    xm, ym = x - 1.2, (y0 + y1) / 2
    parts.append(f'<text x="{xm}" y="{ym}" class="dt" font-size="2.6" text-anchor="middle" transform="rotate(-90 {xm} {ym})">{escape(txt)}</text>')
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
per_row = max(1, int((RX - 26 + CARD_GAP) // (CARD_MIN_W + CARD_GAP)))
card_rows = -(-len(part_cards) // per_row)                       # ceil; 0 with no cards
card_cols = -(-len(part_cards) // card_rows) if card_rows else 0  # rows as even as they go


def arrange(s):
    """Third angle (top above front, right side to the right of front) at scale s with the front view's centre at
    (0, 0): the three centres, the box the views take with their dimensions and labels, and the front's bottom."""
    gap = 15 if s < 0.04 else 22
    fc = (0.0, 0.0)
    tc = (0.0, -(Ht / 2 + D / 2) * s - gap)
    rc = ((L / 2 + D / 2) * s + gap, 0.0)
    f, t, r = (paper_box(views[n], *c, s) for n, c in (("Front", fc), ("Top", tc), ("Right", rc)))
    top_pad = 13 if D * s < 10 else 7
    box = (min(f[0], t[0]) - 14, max(f[1], t[1], r[1]) + 4, t[2] - top_pad, max(f[3] + 26, r[3] + 18))
    return fc, tc, rc, box, f[3]


def cards_height(card_h):
    """The part cards under the front view: the gap and label, the rows of cards, a margin."""
    return 36 + card_rows * card_h + (card_rows - 1) * CARD_GAP


def views_height(box, front_bottom, card_h):
    """Height of the views with the part cards under the front view."""
    return (max(box[3], front_bottom + cards_height(card_h)) if part_cards else box[3]) - box[2]


def fits(s):
    _, _, _, box, front_bottom = arrange(s)
    return box[1] - box[0] <= RX - 16 and views_height(box, front_bottom, CARD_MIN) <= H - 21


n_scale = next((n for n in SCALES if fits(1.0 / n)), SCALES[-1])
SCALE = 1.0 / n_scale
fc, tc, rc, box, front_bottom = arrange(SCALE)
card_h = 0.0
if part_cards:
    room = H - 21 - (front_bottom - box[2]) - cards_height(0)
    card_h = max(19.0, min(64.0, room / card_rows))
dx = 10 + max(0.0, (RX - 16 - (box[1] - box[0])) / 2) - box[0]
dy = 10 + max(0.0, (H - 21 - views_height(box, front_bottom, card_h)) / 2) - box[2]
front_c, top_c, right_c = ((c[0] + dx, c[1] + dy) for c in (fc, tc, rc))

# the isometric fills the top of the right column, no larger than ISO_SCALE_MAX
ix0, ix1, iy0, iy1 = extents(views["Iso"])
iso_h = TY - 36
ISO_SCALE = min(ISO_SCALE_MAX, 140 / max(ix1 - ix0, 1.0), iso_h / max(iy1 - iy0, 1.0))
iso_c = (RX + 74 - (ix0 + ix1) / 2 * ISO_SCALE, 14 + iso_h / 2 - (iy0 + iy1) / 2 * ISO_SCALE)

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
top_lbl_y = ty0 - 4
if legs:
    leg_top = max(b["world_bbox"][5] for b in legs)
    y_leg_top = fy1 - (leg_top - Z0) * SCALE
    g.append(dim_v(y_leg_top, fy1, fx1 + 9, fmt(leg_top - Z0), ext_from=fx1))
    lx = sorted(b["world_bbox"][0] for b in legs)
    g.append(dim_h(fx0, fx0 + (lx[0] - X0) * SCALE, fy1 + 17, fmt(lx[0] - X0), ext_from=fy1))
else:
    # Assembly positions for interior rails (horizontal spans) and muntins (vertical spans)
    # when viewed in Front (X-Z) or Top (X-Y for flat door/frame assemblies where D > Ht * 2).
    if D > Ht * 2.0:
        # Flat frame/door lying in XY plane (assembly spans X along width, Y along length).
        interior_rails = sorted({
            round(b["world_bbox"][1] - Y0, 1)
            for b in bodies
            if (b["world_bbox"][3] - b["world_bbox"][0]) >= L * 0.7
            and Y0 + 1.0 < b["world_bbox"][1] < Y1 - 1.0
        })
        for ri, ry_off in enumerate(interior_rails[:4]):
            y_pos = ty1 - ry_off * SCALE
            g.append(dim_v(y_pos, ty1, tx1 + 7 + ri * 8, fmt(ry_off), ext_from=tx1))
        interior_muntins = sorted({
            round(b["world_bbox"][0] - X0, 1)
            for b in bodies
            if (b["world_bbox"][4] - b["world_bbox"][1]) >= D * 0.2
            and (b["world_bbox"][3] - b["world_bbox"][0]) < L * 0.2
            and X0 + 1.0 < b["world_bbox"][0]
            and b["world_bbox"][3] < X1 - 1.0
        })
        for mi, mx_off in enumerate(interior_muntins[:4]):
            x_pos = tx0 + mx_off * SCALE
            g.append(dim_h(tx0, x_pos, ty0 - 5 - mi * 6, fmt(mx_off), ext_from=ty0))
        if interior_muntins:
            top_lbl_y = ty0 - 5 - len(interior_muntins[:4]) * 6 - 2
    else:
        interior_rails = sorted({
            round(b["world_bbox"][2] - Z0, 1)
            for b in bodies
            if (b["world_bbox"][3] - b["world_bbox"][0]) >= L * 0.7
            and Z0 + 1.0 < b["world_bbox"][2] < Z1 - 1.0
        })
        for ri, rz_off in enumerate(interior_rails[:4]):
            y_pos = fy1 - rz_off * SCALE
            g.append(dim_v(y_pos, fy1, fx1 + 7 + ri * 8, fmt(rz_off), ext_from=fx1))

labels = [("FRONT", front_c, fy1 + 23), ("TOP", top_c, top_lbl_y), ("RIGHT", right_c, ry1 + 17),
          ("ISOMETRIC (NTS)", (RX + 74, 0), TY - 16)]
for name, (cx, _), y in labels:
    g.append(f'<text x="{num(cx)}" y="{num(y)}" class="vl" font-size="3.2" text-anchor="middle">{name}</text>')

# ops box: what the model's journal says each op did, under the cut list
ok = sum(1 for o in ops if o.get("status") == "ok")
failed = [o for o in ops if o.get("status") != "ok"][:3]
ops_h = 6 + (10 + 4.5 * (len(failed) - 1) if failed else 5)
row_limit = H - 48 - ops_h          # the ops box's last line stays above the title block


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
cols = [("#", 0, 7), ("PART", 8, 28), ("QTY", 37, 9), ("T", 47, 17), ("W", 65, 19), ("L", 85, 21), ("MATERIAL", 107, 41)]
g.append(f'<text x="{num(tx)}" y="{ty - 6}" class="vl">CUT LIST ({escape(units_text)}, finished size)</text>')
for name, cdx, _ in cols:
    g.append(f'<text x="{num(tx + cdx)}" y="{ty}" class="th">{name}</text>')
g.append(f'<line x1="{num(tx)}" y1="{ty + 1.5}" x2="{num(tx + 148)}" y2="{ty + 1.5}" class="thin"/>')
y = ty + 6
for idx, r in enumerate(rows[:shown_rows], 1):
    vals = [f"#{idx}", r["part"], r["qty"], fmt(r["thickness"]), fmt(r["width"]), fmt(r["length"]), r["material"]]
    for (_, cdx, cw), value in zip(cols, vals):
        g.append(f'<text x="{num(tx + cdx)}" y="{num(y)}" class="td">{escape(fit_label(str(value), cw, 2.6))}</text>')
    for ids in (id_lines(r) if show_ids else []):
        y += 3
        g.append(f'<text x="{num(tx + 8)}" y="{num(y)}" class="td">{escape(fit_label(ids, 138, 2.4))}</text>')
    y += 5
if shown_rows < len(rows):
    more = len(rows) - shown_rows
    g.append(f'<text x="{num(tx)}" y="{num(y)}" class="td">+ {more} more row{"s" if more > 1 else ""}: see sheet 2</text>')
    y += 5

overflow_rows = list(enumerate(rows[shown_rows:], shown_rows + 1))

if part_cards:
    py0 = fy1 + 29
    card_w = min(44.0, (RX - 26 - CARD_GAP * (card_cols - 1)) / card_cols)
    cards_title = (f"PARTS (NTS, 1–{len(part_cards)} of {len(part_cards_all)}; rest on sheet 2)"
                   if overflow_cards else "PARTS (NTS)")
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
        dims = fit_label(f'{fmt(r["thickness"])}x{fmt(r["width"])}x{fmt(r["length"])}', card_w - 2, 2.4)
        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 5.2:.2f}" class="td" font-size="2.6" text-anchor="middle">{escape(fit_label(label, card_w - 2))}</text>')
        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 1.8:.2f}" class="td" font-size="2.4" text-anchor="middle">{escape(dims)}</text>')

sy = y + 6
g.append(f'<text x="{num(tx)}" y="{num(sy)}" class="vl">OPS</text>')
g.append(f'<text x="{num(tx)}" y="{num(sy + 5)}" class="td">{ok}/{len(ops)} ops ok, revision {journal.get("rev", "?")}</text>')
for i, o in enumerate(failed):
    msg = escape(str(o.get("message", ""))[:70])
    g.append(f'<text x="{num(tx)}" y="{num(sy + 10 + i * 4.5)}" class="err">FAILED {short_id(o["id"])}: {msg}</text>')

# Continuation sheet(s) for overflow cut-list rows and overflow part cards (every row & card is on paper).
cont_sheets = []
if overflow_rows or overflow_cards:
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
    RX, H, 148, display_title, f"SCALE 1:{n_scale}", PAPER_NAME, units_text,
    os.path.basename(model_path), journal.get("rev", "?"), 1, total_sheets,
)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{num(W)}mm" height="{num(H)}mm" viewBox="0 0 {num(W)} {num(H)}">
<defs>
 <marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
  <path d="M 0 2 L 5 5 L 0 8" fill="none" stroke="#000" stroke-width="1.2"/></marker>
 <style>
  .dim {{ stroke:#000; stroke-width:0.18; fill:none }}
  .ext {{ stroke:#000; stroke-width:0.13; fill:none }}
  .thin {{ stroke:#000; stroke-width:0.25; fill:none }}
  .part-box {{ stroke:#ccc; stroke-width:0.2; fill:none }}
  text {{ font-family: 'DejaVu Sans', Helvetica, sans-serif; fill:#000 }}
  .dt {{ font-size:2.6px; paint-order:stroke fill; stroke:#fff; stroke-width:0.9px; stroke-linejoin:round }}
  .vl {{ font-size:3.2px; font-weight:bold; letter-spacing:0.3px }}
  .th {{ font-size:2.6px; font-weight:bold }}
  .td {{ font-size:2.6px }}
  .tt {{ font-size:5px; font-weight:bold }}
  .err {{ font-size:2.4px; fill:#b00020 }}
 </style>
</defs>
<rect width="{num(W)}" height="{num(H)}" fill="#fff"/>
<rect x="10" y="10" width="{num(W - 20)}" height="{num(H - 20)}" fill="none" stroke="#000" stroke-width="0.5"/>
{"".join(g)}
{tb}
</svg>'''

# Dimensioned sheet per unique part with its quantity (D05, T462)
part_sheets = []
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
    return write_sheets_with_qt(all_sheets, pdf_path, png_path, W, H, sheets_dir=sheets_dir or None)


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
        print(f"DRAWING: wrote drawing.pdf ({total_sheets} sheets), drawing.png, drawing.svg and cutlist.csv")
