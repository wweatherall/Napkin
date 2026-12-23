"""Pure-Python multi-sheet drawing helpers (D05, T462): model units, shape-aware grouping, cell/title fitting,
real TechDraw part sheets with hidden lines and joinery dimensions, and multi-page Qt rendering.

No FreeCAD import is required, so FreeCAD's python (with Qt for multi-page PDF/PNG) and plain python3 can both use it.
Entry points:
  read_units, parse_unit_spec, is_imperial, format_length, unit_label
  clean_model_title, short_id, is_raw_id, part_view_entry, group_parts
  fit_label, fit_title_lines, place_techdraw_view, render_title_block, render_part_sheet, write_sheets_with_qt"""
import math
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, OrderedDict
from textwrap import wrap
from xml.sax.saxutils import escape

from shared_facts import FACTS

DEFAULT_UNITS = "mm:0.1"
ROUND_TOL_MM = 0.0005  # matches viewport/units.gd ROUND_TOL_MM
_INCH_MM = FACTS["length_units_mm"]["in"]
_UNIT_FACTORS = {u: float(v) for u, v in FACTS["length_units_mm"].items()}
_FORMAT_MAP = {entry["id"]: entry for entry in FACTS["display_formats"]}
_RAW_HEX_RE = re.compile(r"^([a-z]+[0-9]+)_[0-9a-f]{32}$")
_RAW_PLAIN_RE = re.compile(r"^[a-z]+[0-9]+$")
_DEFAULT_BOARD_RE = re.compile(r"^Board \d+$")
_TITLE_BREAK_RE = re.compile(r"([ _\-/:.\\]+)")
_EMBEDDED_PATH_RE = re.compile(r"[:/](?:Users|Volumes|home|var|tmp|private)[:/].*$")
SCALES = (1, 2, 5, 10, 20, 25, 30, 40, 50, 100, 200, 500, 1000)


# ---------- units (matching viewport/units.gd / I57 / I127) ----------
def parse_unit_spec(spec):
    """Validate '<format>:<precision>' from doc.Meta['NapkinUnits']. Falls back to DEFAULT_UNITS when invalid."""
    if not isinstance(spec, str) or ":" not in spec:
        return ("mm", "0.1", "mm")
    fmt, prec = spec.strip().split(":", 1)
    info = _FORMAT_MAP.get(fmt)
    if not info or prec not in info["precisions"]:
        return ("mm", "0.1", "mm")
    return (fmt, prec, info["unit"])


def read_units(model_path):
    """Read doc.Meta['NapkinUnits'] from an .FCStd archive without FreeCAD. Returns DEFAULT_UNITS when absent."""
    if not model_path or not model_path.lower().endswith(".fcstd"):
        return DEFAULT_UNITS
    try:
        with zipfile.ZipFile(model_path) as z:
            root = ET.fromstring(z.read("Document.xml"))
        for item in root.findall("./Properties/Property[@name='Meta']/Map/Item"):
            if item.get("key") == "NapkinUnits":
                val = item.get("value")
                if isinstance(val, str) and ":" in val:
                    fmt, prec, _ = parse_unit_spec(val)
                    if val.strip() == f"{fmt}:{prec}":
                        return val.strip()
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError):
        pass
    return DEFAULT_UNITS


def is_imperial(spec):
    fmt, _, _ = parse_unit_spec(spec)
    return fmt in ("ft-in", "in-frac", "in-dec")


def unit_label(spec):
    fmt, _, unit = parse_unit_spec(spec)
    if fmt == "ft-in":
        return "ft-in"
    return unit


def rounding_note(spec):
    """One-line explanation of the '~' prefix for rounded dimensions on a sheet."""
    fmt, prec, unit = parse_unit_spec(spec)
    if fmt in ("ft-in", "in-frac"):
        return f'~ Rounded to nearest {prec}"'
    if fmt == "in-dec":
        return f'~ Rounded to nearest {prec}"'
    return f"~ Rounded to nearest {prec} {unit}"


def _format_fraction_inches(mm, denom, with_feet=False):
    exact_ticks = abs(mm) / _INCH_MM * float(denom) + 1e-9
    ticks = round(exact_ticks)
    rounded_mm = float(ticks) * _INCH_MM / float(denom)
    if mm < 0.0 and ticks > 0:
        rounded_mm = -rounded_mm
    approx = abs(mm - rounded_mm) > ROUND_TOL_MM
    feet = 0
    rest = ticks
    if with_feet:
        feet = ticks // (12 * denom)
        rest = ticks % (12 * denom)
    inches = rest // denom
    numerator = rest % denom
    denominator = denom
    while numerator > 0 and numerator % 2 == 0:
        numerator //= 2
        denominator //= 2
    result = str(inches)
    if numerator > 0:
        fraction = f"{numerator}/{denominator}"
        result = fraction if inches == 0 else f"{result} {fraction}"
    result += '"'
    if feet > 0:
        result = f"{feet}' {result}"
    if mm < 0.0 and ticks > 0:
        result = "-" + result
    return ("~" + result) if approx else result


def _format_decimal(mm, factor, suffix, prec):
    dec = 0 if "." not in prec else len(prec) - prec.index(".") - 1
    scale = 10.0 ** dec
    val = mm / factor
    steps = round(abs(mm) / factor * scale + 1e-9)
    rounded_abs = steps / scale
    rounded_mm = (-rounded_abs if (val < 0.0 and steps > 0) else rounded_abs) * factor
    approx = abs(mm - rounded_mm) > ROUND_TOL_MM
    s = f"{rounded_abs:.{dec}f}" if dec > 0 else f"{rounded_abs:.0f}"
    if dec > 0:
        s = s.rstrip("0").rstrip(".")
    result = ("-" if (val < 0.0 and steps > 0) else "") + s + suffix
    return ("~" + result) if approx else result


def format_length(mm, spec=DEFAULT_UNITS, *, bare_mm=True):
    """Format a length in mm according to NapkinUnits (matching viewport/units.gd).
    When bare_mm=True and spec is mm:*, omit the ' mm' suffix (compact dimension labels matching existing sheets)."""
    mm = float(mm)
    if not math.isfinite(mm):
        return ""
    fmt, prec, unit = parse_unit_spec(spec)
    if fmt == "ft-in":
        return _format_fraction_inches(mm, int(prec[2:]), with_feet=True)
    if fmt == "in-frac":
        return _format_fraction_inches(mm, int(prec[2:]), with_feet=False)
    if fmt == "in-dec":
        return _format_decimal(mm, _UNIT_FACTORS[unit], '"', prec)
    if fmt == "m":
        return _format_decimal(mm, _UNIT_FACTORS[unit], " m", prec)
    if fmt == "cm":
        return _format_decimal(mm, _UNIT_FACTORS[unit], " cm", prec)
    if bare_mm and prec == "0.1":
        return f"{mm:.1f}".rstrip("0").rstrip(".")
    return _format_decimal(mm, _UNIT_FACTORS[unit], "" if bare_mm else " mm", prec)


# ---------- IDs, titles, part views & shape-aware grouping ----------
def clean_model_title(model_path):
    """Model display title: basename without extension, stripping embedded filesystem paths (e.g. ':Users:...')."""
    base = os.path.splitext(os.path.basename(str(model_path or "")))[0].strip()
    if not base:
        return "Untitled"
    stripped = _EMBEDDED_PATH_RE.sub("", base).strip(" :-_/")
    if stripped:
        return stripped
    # If the entire name was a colon/slash path, take its final meaningful segment.
    parts = [p for p in re.split(r"[:/\\]+", base) if p.strip()]
    return parts[-1].strip() if parts else base


def short_id(identity):
    """An ID as people read it: b3 for b3_<32 hex> (T67's random part is identity, never shown, H059)."""
    return _RAW_HEX_RE.sub(r"\1", str(identity or ""))


def is_raw_id(text):
    """True for generated board IDs like 'b1', 'b2_<32 hex>', or 'b5_<32 hex> (mirrored)'."""
    s = str(text or "").strip()
    if s.endswith(" (mirrored)"):
        s = s[:-len(" (mirrored)")].strip()
    return bool(_RAW_HEX_RE.match(s) or _RAW_PLAIN_RE.match(s))


def part_view_entry(part_views, bid):
    """Normalize a part_views.json entry (rich dict or legacy plain SVG string) to a dict."""
    if not part_views or bid not in part_views:
        return {}
    raw = part_views[bid]
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        return {"iso": raw}
    return {}


def group_parts(bodies, material_names, part_views=None):
    """Group truly identical boards (name, size, material, AND shape signature) together.

    Two boards with the same outer size and material but different geometry (e.g. a tenoned rail vs a plain rail,
    a mortised stile vs a plain stile, or an asymmetric mirrored pair) stay separate parts so the drawing is safe
    to cut from. Named components also check shape_sig and get disambiguated ('Rail (1)', 'Rail (2)') if two
    different shapes share a name.
    """
    groups = OrderedDict()
    for b in bodies:
        bid = short_id(b.get("id", ""))
        pv = part_view_entry(part_views, bid)
        comp = b.get("component") or ""
        comp_clean = comp.strip() if isinstance(comp, str) else ""
        label_raw = b.get("label") or pv.get("label") or ""
        label_clean = label_raw.strip() if isinstance(label_raw, str) else ""
        if comp_clean and not is_raw_id(comp_clean):
            name_key = comp_clean
        elif label_clean and not is_raw_id(label_clean) and not _DEFAULT_BOARD_RE.match(label_clean):
            name_key = label_clean
        else:
            name_key = None

        # Prefer the real solid's canonical size from part_views when available (captures tenons/protrusions).
        pv_size = pv.get("size")
        orig_size = tuple(pv_size) if (isinstance(pv_size, (list, tuple)) and len(pv_size) == 3) else tuple(b.get("size", (0, 0, 0)))
        raw_size = tuple(float(v) for v in orig_size)
        norm_size = tuple(sorted(round(v, 2) for v in raw_size))
        mat = b.get("material") or ""
        shape_sig = pv.get("shape_sig") or b.get("shape_sig") or ""
        key = (name_key, norm_size, mat, shape_sig)
        entry = groups.get(key)
        if entry is None:
            groups[key] = {
                "name": name_key,
                "size": orig_size,
                "material": mat,
                "shape_sig": shape_sig,
                "ids": [bid],
            }
        else:
            entry["ids"].append(bid)

    name_counts = Counter(e["name"] for e in groups.values() if e["name"])
    seen_named = Counter()
    rows = []
    unnamed_n = 0
    for entry in groups.values():
        if entry["name"]:
            if name_counts[entry["name"]] > 1:
                seen_named[entry["name"]] += 1
                part_name = f"{entry['name']} ({seen_named[entry['name']]})"
            else:
                part_name = entry["name"]
        else:
            unnamed_n += 1
            part_name = f"Part {unnamed_n}"
        t, w, ln = sorted(entry["size"], key=float)
        mat = entry["material"]
        rows.append({
            "part": part_name,
            "qty": len(entry["ids"]),
            "thickness": t,
            "width": w,
            "length": ln,
            "material": material_names.get(mat, mat or "-"),
            "ids": " ".join(entry["ids"]),
        })
    return rows


# ---------- typography & text fitting ----------
def joins_previous(c):
    """A mark, emoji modifier or joiner that belongs to the character before it, so a cut never lands before it."""
    return (unicodedata.category(c) in ("Mn", "Mc", "Me") or "\U0001f3fb" <= c <= "\U0001f3ff"
            or c in "\u200d\ufe0f" or "\U000e0020" <= c <= "\U000e007f")


def char_em(c):
    """Upper bound on a character's width in em for DejaVu Sans (T278)."""
    if unicodedata.category(c) == "Mn" or c in "\u200d\ufe0f" or "\U000e0020" <= c <= "\U000e007f":
        return 0.0
    for chars, em in ((" .,'iIjJl", 0.32), ("frt()-:;|!", 0.42), ("MWmw", 1.0)):
        if c in chars:
            return em
    if c.isascii() and c.isalnum():
        return 0.64 if c.islower() else 0.8
    return 1.1


def text_width_mm(text, size):
    return sum(char_em(c) for c in str(text)) * size


def fit_label(text, width, size=2.6):
    """Cut a label to fit `width` mm at font `size`, ending in an ellipsis, never splitting combining marks/emoji."""
    text = str(text)
    if text_width_mm(text, size) <= width:
        return text
    room = width / size - 1.0
    k, used = 0, 0.0
    while k < len(text) and used + char_em(text[k]) <= room:
        used += char_em(text[k])
        k += 1
    while 0 < k < len(text) and (joins_previous(text[k]) or text[k - 1] in "\u200d\u094d"
                                 or "\u0e40" <= text[k - 1] <= "\u0e44"):
        k -= 1
    flags = 0
    while flags < k and "\U0001f1e6" <= text[k - 1 - flags] <= "\U0001f1ff":
        flags += 1
    k -= flags % 2
    return text[:k].rstrip() + "\u2026"


def _wrap_tokens(text, max_width, size, max_lines):
    """Split text into up to max_lines fitting within max_width at font size."""
    tokens = [tok for tok in _TITLE_BREAK_RE.split(text) if tok]
    if not tokens:
        return [""]
    lines = []
    cur = ""
    for tok in tokens:
        cand = cur + tok
        if not cur or text_width_mm(cand.rstrip(), size) <= max_width:
            cur = cand
            continue
        if len(lines) + 1 < max_lines:
            lines.append(cur.rstrip())
            cur = tok.lstrip()
            while text_width_mm(cur, size) > max_width and len(lines) + 1 < max_lines:
                cut = 0
                used = 0.0
                limit = max_width / size
                while cut < len(cur) and used + char_em(cur[cut]) <= limit:
                    used += char_em(cur[cut])
                    cut += 1
                cut = max(1, cut)
                lines.append(cur[:cut])
                cur = cur[cut:]
        else:
            lines.append(fit_label(cand.strip(), max_width, size))
            cur = ""
            break
    if cur:
        lines.append(fit_label(cur.strip(), max_width, size))
    return lines[:max_lines]


def fit_title_lines(text, max_width, max_size=5.0, min_size=2.4, max_lines=2):
    """Return (font_size, lines) so a title always fits cleanly inside a title block box."""
    text = str(text or "").strip()
    if not text:
        return max_size, [""]
    for size in (max_size, 4.5, 4.0, 3.6, 3.4):
        if size < min_size:
            continue
        if text_width_mm(text, size) <= max_width:
            return size, [text]
    for size in (3.4, 3.0, 2.7, 2.4):
        if size < min_size:
            continue
        lines = _wrap_tokens(text, max_width, size, max_lines)
        if not any(ln.endswith("\u2026") for ln in lines):
            return size, lines
    return min_size, _wrap_tokens(text, max_width, min_size, max_lines)


def _num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


_SVG_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?")
_GROUP_BLOCK_RE = re.compile(r'(<g\b[^>]*stroke-width="([^"]*)"[^>]*>)(.*?)(</g>)', re.DOTALL)
_PATH_TAG_RE = re.compile(r'<path\b[^>]*\bd="([^"]*)"[^>]*/?>')


def _parse_single_line_seg(d):
    """If an SVG path 'd' represents a single straight line segment, return (x0, y0, x1, y1), else None."""
    tokens = _SVG_TOKEN_RE.findall(d)
    if not tokens:
        return None
    i = 0
    cmd = ""
    pts = []
    cx = cy = 0.0
    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                continue
        if not cmd:
            return None
        up = cmd.upper()
        rel = cmd.islower()
        if up == "M" and i + 2 <= len(tokens):
            cx = (cx + float(tokens[i])) if rel else float(tokens[i])
            cy = (cy + float(tokens[i + 1])) if rel else float(tokens[i + 1])
            pts.append((cx, cy))
            i += 2
            cmd = "l" if rel else "L"
        elif up == "L" and i + 2 <= len(tokens):
            cx = (cx + float(tokens[i])) if rel else float(tokens[i])
            cy = (cy + float(tokens[i + 1])) if rel else float(tokens[i + 1])
            pts.append((cx, cy))
            i += 2
        elif up == "H" and i + 1 <= len(tokens):
            cx = (cx + float(tokens[i])) if rel else float(tokens[i])
            pts.append((cx, cy))
            i += 1
        elif up == "V" and i + 1 <= len(tokens):
            cy = (cy + float(tokens[i])) if rel else float(tokens[i])
            pts.append((cx, cy))
            i += 1
        else:
            return None
    if len(pts) == 2:
        return (pts[0][0], pts[0][1], pts[1][0], pts[1][1])
    return None


def _seg_covered_by(hseg, vis_segs, tol=0.08):
    """True when straight hidden segment hseg lies collinearly on/under any visible segment in vis_segs."""
    hx0, hy0, hx1, hy1 = hseg
    hdx, hdy = hx1 - hx0, hy1 - hy0
    hlen = math.hypot(hdx, hdy)
    if hlen < 1e-6:
        return True
    for vx0, vy0, vx1, vy1 in vis_segs:
        vdx, vdy = vx1 - vx0, vy1 - vy0
        vlen = math.hypot(vdx, vdy)
        if vlen < 1e-6:
            continue
        ux, uy = vdx / vlen, vdy / vlen
        # Perpendicular distance from both hidden endpoints to visible line.
        d0 = abs((hx0 - vx0) * uy - (hy0 - vy0) * ux)
        d1 = abs((hx1 - vx0) * uy - (hy1 - vy0) * ux)
        if d0 > tol or d1 > tol:
            continue
        # Parametric projections of hidden endpoints onto visible segment [0, vlen].
        t0 = (hx0 - vx0) * ux + (hy0 - vy0) * uy
        t1 = (hx1 - vx0) * ux + (hy1 - vy0) * uy
        lo, hi = (t0, t1) if t0 <= t1 else (t1, t0)
        if lo >= -tol and hi <= vlen + tol:
            return True
    return False


def strip_overlapping_hidden_paths(svg, tol=0.08):
    """Remove hidden TechDraw line segments that lie directly under visible segments, and draw hidden before visible."""
    groups = list(_GROUP_BLOCK_RE.finditer(svg))
    if not groups:
        return svg
    vis_segs = []
    parsed = []
    for m in groups:
        open_tag, sw_str, body, close_tag = m.group(1), m.group(2), m.group(3), m.group(4)
        try:
            is_hidden = float(sw_str) <= 0.4
        except ValueError:
            is_hidden = False
        parsed.append((m.start(), m.end(), open_tag, body, close_tag, is_hidden))
        if not is_hidden:
            for pm in _PATH_TAG_RE.finditer(body):
                seg = _parse_single_line_seg(pm.group(1))
                if seg is not None:
                    vis_segs.append(seg)
    if not vis_segs:
        return svg

    hidden_out = []
    visible_out = []
    for _, _, open_tag, body, close_tag, is_hidden in parsed:
        if is_hidden:
            def _keep_path(pm):
                seg = _parse_single_line_seg(pm.group(1))
                if seg is not None and _seg_covered_by(seg, vis_segs, tol=tol):
                    return ""
                return pm.group(0)
            new_body = _PATH_TAG_RE.sub(_keep_path, body)
            if "<path" in new_body:
                hidden_out.append(open_tag + new_body + close_tag)
        else:
            visible_out.append(open_tag + body + close_tag)

    # Preserve non-group wrapper (e.g. outer <svg>...</svg>) while placing hidden groups before visible ones.
    prefix = svg[:parsed[0][0]]
    suffix = svg[parsed[-1][1]:]
    return prefix + "".join(hidden_out) + "".join(visible_out) + suffix


def place_techdraw_view(svg, cx, cy, s, line_w=0.35):
    """Place a FreeCAD TechDraw SVG at (cx, cy) with scale s, keeping visible lines solid and hidden lines dashed.

    TechDraw.viewPartAsSvg emits visible hard edges with stroke-width="0.7" and hidden edges with
    stroke-width="0.35". We drop hidden segments covered by visible edges, order hidden before visible,
    scale both cleanly to paper mm, and dash the hidden group.
    """
    svg = strip_overlapping_hidden_paths(svg)
    vis_w = f"{line_w / s:.3f}"
    hid_w = f"{(line_w * 0.55) / s:.3f}"
    dash = f"{1.5 / s:.2f},{1.0 / s:.2f}"

    def _style_group(match):
        tag = match.group(0)
        sw = match.group(1)
        try:
            is_hidden = float(sw) <= 0.4
        except ValueError:
            is_hidden = False
        if is_hidden:
            tag = re.sub(r'stroke="[^"]*"', 'stroke="#555555"', tag)
            tag = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{hid_w}" stroke-dasharray="{dash}"', tag)
        else:
            tag = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{vis_w}"', tag)
        return tag

    styled = re.sub(r'<g\b[^>]*stroke-width="([^"]*)"[^>]*>', _style_group, svg)
    if styled == svg:
        styled = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{vis_w}"', svg)
    return f'<g transform="translate({cx:.2f},{cy:.2f}) scale({s})">{styled}</g>'


def _dim_h(x0, x1, y, text, ext_from=None, text_side="above", outside_label="right"):
    """Horizontal dimension; switches to outside arrows + outside label when span is too narrow for text."""
    lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
    span = hi - lo
    txt = str(text)
    tw = text_width_mm(txt, 2.6)
    parts = []
    if ext_from is not None:
        for x in (lo, hi):
            parts.append(f'<line x1="{_num(x)}" y1="{_num(ext_from)}" x2="{_num(x)}" '
                         f'y2="{_num(y + (1.5 if y > ext_from else -1.5))}" class="ext"/>')
    if span >= tw + 2.5:
        parts.append(f'<line x1="{_num(lo)}" y1="{_num(y)}" x2="{_num(hi)}" y2="{_num(y)}" '
                     f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
        ty = y - 1.2 if text_side == "above" else y + 3.0
        parts.append(f'<text x="{_num((lo + hi) / 2)}" y="{_num(ty)}" class="dt" '
                     f'font-size="2.6" text-anchor="middle">{escape(txt)}</text>')
    else:
        # Narrow span: outside arrows pointing inward, label placed cleanly outside.
        tick = 3.5
        parts.append(f'<line x1="{_num(lo - tick)}" y1="{_num(y)}" x2="{_num(lo)}" y2="{_num(y)}" '
                     f'class="dim" marker-end="url(#a)"/>')
        parts.append(f'<line x1="{_num(hi + tick)}" y1="{_num(y)}" x2="{_num(hi)}" y2="{_num(y)}" '
                     f'class="dim" marker-end="url(#a)"/>')
        if outside_label == "above":
            parts.append(f'<text x="{_num((lo + hi) / 2)}" y="{_num(y - 1.4)}" class="dt" '
                         f'font-size="2.6" text-anchor="middle">{escape(txt)}</text>')
        elif outside_label == "left":
            parts.append(f'<text x="{_num(lo - tick - 1.2)}" y="{_num(y + 0.9)}" class="dt" '
                         f'font-size="2.6" text-anchor="end">{escape(txt)}</text>')
        else:
            parts.append(f'<text x="{_num(hi + tick + 1.2)}" y="{_num(y + 0.9)}" class="dt" '
                         f'font-size="2.6" text-anchor="start">{escape(txt)}</text>')
    return "".join(parts)


def _dim_v(y0, y1, x, text, ext_from=None):
    """Vertical dimension; switches to outside arrows + outside label when span is too narrow for text."""
    lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
    span = hi - lo
    txt = str(text)
    tw = text_width_mm(txt, 2.6)
    parts = []
    if ext_from is not None:
        for y in (lo, hi):
            parts.append(f'<line x1="{_num(ext_from)}" y1="{_num(y)}" '
                         f'x2="{_num(x + (1.5 if x > ext_from else -1.5))}" y2="{_num(y)}" class="ext"/>')
    if span >= tw + 2.5:
        parts.append(f'<line x1="{_num(x)}" y1="{_num(lo)}" x2="{_num(x)}" y2="{_num(hi)}" '
                     f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
        xm, ym = x - 1.2, (lo + hi) / 2
        parts.append(f'<text x="{_num(xm)}" y="{_num(ym)}" class="dt" font-size="2.6" text-anchor="middle" '
                     f'transform="rotate(-90 {_num(xm)} {_num(ym)})">{escape(txt)}</text>')
    else:
        # Narrow span: outside arrows pointing inward, horizontal label cleanly above the upper tick.
        tick = 3.5
        parts.append(f'<line x1="{_num(x)}" y1="{_num(lo - tick)}" x2="{_num(x)}" y2="{_num(lo)}" '
                     f'class="dim" marker-end="url(#a)"/>')
        parts.append(f'<line x1="{_num(x)}" y1="{_num(hi + tick)}" x2="{_num(x)}" y2="{_num(hi)}" '
                     f'class="dim" marker-end="url(#a)"/>')
        parts.append(f'<text x="{_num(x)}" y="{_num(lo - tick - 1.2)}" class="dt" '
                     f'font-size="2.6" text-anchor="middle">{escape(txt)}</text>')
    return "".join(parts)


def render_title_block(rx, h, width, model_name, scale_label, paper_name, units_text, source_name, rev,
                       sheet_num, total_sheets):
    """Shared title block with automatic title wrapping/shrinking and cell clipping."""
    title_size, tlines = fit_title_lines(model_name, width - 8, max_size=5.0, min_size=2.3, max_lines=2)
    top_y = h - 45
    if len(tlines) == 1:
        title_svg = (f'<text x="{_num(rx + 4)}" y="{_num(top_y + 9.5)}" class="tt" '
                     f'font-size="{_num(title_size)}">{escape(tlines[0])}</text>')
    else:
        lh = title_size * 1.25
        start_y = top_y + 6.0
        title_svg = "".join(
            f'<text x="{_num(rx + 4)}" y="{_num(start_y + i * lh)}" class="tt" '
            f'font-size="{_num(title_size)}">{escape(ln)}</text>'
            for i, ln in enumerate(tlines)
        )
    half = width / 2
    src_text = fit_label(f"SOURCE: {source_name}", half - 6, 2.5)
    return (
        f'<rect x="{_num(rx)}" y="{_num(top_y)}" width="{_num(width)}" height="35" class="thin"/>'
        f'<line x1="{_num(rx)}" y1="{_num(h - 31)}" x2="{_num(rx + width)}" y2="{_num(h - 31)}" class="thin"/>'
        f'<line x1="{_num(rx + half)}" y1="{_num(h - 31)}" x2="{_num(rx + half)}" y2="{_num(h - 10)}" class="thin"/>'
        f'{title_svg}'
        f'<text x="{_num(rx + 4)}" y="{_num(h - 24)}" class="td">{escape(scale_label)} ({escape(paper_name)})</text>'
        f'<text x="{_num(rx + 4)}" y="{_num(h - 18)}" class="td">THIRD-ANGLE PROJECTION</text>'
        f'<text x="{_num(rx + 4)}" y="{_num(h - 12)}" class="td">UNITS: {escape(units_text)}</text>'
        f'<text x="{_num(rx + half + 4)}" y="{_num(h - 24)}" class="td">{escape(src_text)}</text>'
        f'<text x="{_num(rx + half + 4)}" y="{_num(h - 18)}" class="td">REVISION {escape(str(rev))}</text>'
        f'<text x="{_num(rx + half + 4)}" y="{_num(h - 12)}" class="td">SHEET {sheet_num} OF {total_sheets}</text>'
    )


def _format_joint_summary(joint, fmt_dim, L, W, T):
    """Clear woodworking callout for a detected tenon, haunch, groove, mortise, bevel, or moulding.

    Positions always name the reference end ('left end') and edge/face, and through mortises say 'through'."""
    tol = 0.25
    kind = joint["kind"]
    dx = joint["x1"] - joint["x0"]
    dy = joint["y1"] - joint["y0"]
    dz = joint["z1"] - joint["z0"]
    if kind == "tenon":
        end = "left end" if joint.get("end") == "left" else "right end"
        off_edge = joint["y0"]
        off_face = joint["z0"]
        return (f"Tenon ({end}): {fmt_dim(dx)} long × {fmt_dim(dy)} × {fmt_dim(dz)}, "
                f"{fmt_dim(off_edge)} from edge, {fmt_dim(off_face)} from face")
    if kind == "haunch":
        end = "left end" if joint.get("end") == "left" else "right end"
        return (f"Haunch ({end}): {fmt_dim(dx)} long × {fmt_dim(dy)} × {fmt_dim(dz)}, "
                f"{fmt_dim(joint['y0'])} from edge, {fmt_dim(joint['z0'])} from face")
    if kind == "groove":
        face = joint.get("face") or "edge"
        gw = joint.get("width", dz if face.endswith("edge") else dy)
        gd = joint.get("depth", dy if face.endswith("edge") else dz)
        off_face = joint["z0"] if face.endswith("edge") else joint["y0"]
        where = (f"full length ({fmt_dim(dx)})"
                 if abs(joint["x0"]) < tol and abs(joint["x1"] - L) < tol
                 else f"{fmt_dim(joint['x0'])} to {fmt_dim(joint['x1'])} from left end")
        return (f"Groove ({face}): {where}, {fmt_dim(gw)} × {fmt_dim(gd)} deep, "
                f"{fmt_dim(off_face)} from face")
    if kind == "bevel":
        face = joint.get("face") or ""
        bw = joint.get("width", min(dx, dy))
        bd = joint.get("depth", dz)
        where = f" ({face})" if face else ""
        return f"Bevel{where}: {fmt_dim(bw)} wide × {fmt_dim(bd)} deep"
    if kind == "moulding":
        face = joint.get("face") or ""
        mw = joint.get("width", min(dx, dy))
        md = joint.get("depth", dz)
        where = f" ({face})" if face else ""
        return f"Moulding{where}: {fmt_dim(mw)} wide × {fmt_dim(md)} deep"
    # Mortise: name reference end + near edge, length × opening, opening face/edge offset, and through or blind depth.
    face = joint.get("face") or ""
    pos = f"{fmt_dim(joint['x0'])} from left end to near edge"
    through_y = abs(joint["y0"]) < tol and abs(joint["y1"] - W) < tol
    through_z = abs(joint["z0"]) < tol and abs(joint["z1"] - T) < tol
    is_through = bool(joint.get("through")) or through_y or through_z
    if is_through:
        if through_y and not through_z:
            return (f"Mortise: {pos}, {fmt_dim(dx)} × {fmt_dim(dz)}, through ({fmt_dim(dy)}), "
                    f"{fmt_dim(joint['z0'])} from face")
        return (f"Mortise: {pos}, {fmt_dim(dx)} × {fmt_dim(dy)}, through ({fmt_dim(dz)}), "
                f"{fmt_dim(joint['y0'])} from edge")
    if abs(joint["z0"]) < tol or abs(joint["z1"] - T) < tol:
        side = f" ({face})" if face else ""
        return (f"Mortise{side}: {pos}, {fmt_dim(dx)} × {fmt_dim(dy)}, {fmt_dim(dz)} deep, "
                f"{fmt_dim(joint['y0'])} from edge")
    if abs(joint["y0"]) < tol or abs(joint["y1"] - W) < tol:
        side = f" ({face})" if face else ""
        return (f"Mortise{side}: {pos}, {fmt_dim(dx)} × {fmt_dim(dz)}, {fmt_dim(dy)} deep, "
                f"{fmt_dim(joint['z0'])} from face")
    return f"Mortise: {pos}, {fmt_dim(dx)} × {fmt_dim(dy)} × {fmt_dim(dz)}"


def render_continuation_sheets(overflow_rows, overflow_cards, start_sheet_num, total_sheets, *,
                               paper_name, w, h, model_name, source_name, rev, units_spec,
                               extents_fn):
    """Render one or more continuation sheets carrying every remaining cut-list row and every remaining part card."""
    ulabel = unit_label(units_spec)
    fmt_dim = lambda v: format_length(v, units_spec, bare_mm=True)
    row_queue = list(overflow_rows)
    card_queue = list(overflow_cards)
    sheets = []
    sheet_num = start_sheet_num
    uses_approx = any("~" in fmt_dim(r[k]) for _, r in row_queue for k in ("thickness", "width", "length"))

    # Columns for full-width continuation cut-list table (x=14 to x=w-14).
    table_w = w - 28.0
    cols = [
        ("#", 0.0, 9.0),
        ("PART", 10.0, 42.0),
        ("QTY", 54.0, 12.0),
        ("T", 68.0, 22.0),
        ("W", 92.0, 22.0),
        ("L", 116.0, 24.0),
        ("MATERIAL", 142.0, 52.0),
        ("BOARDS", 196.0, max(30.0, table_w - 196.0)),
    ]
    card_gap = 4.0
    card_w = 40.0
    card_h = 34.0
    max_cols = max(1, int((table_w + card_gap) // (card_w + card_gap)))
    # Keep actual card width neatly balanced across the page.
    card_w = (table_w - card_gap * (max_cols - 1)) / max_cols

    while row_queue or card_queue:
        g = []
        g.append(f'<text x="16" y="21" class="tt" font-size="5.0">CUT LIST &amp; PARTS (CONTINUED)</text>')
        g.append(f'<line x1="14" y1="25" x2="{_num(w - 14)}" y2="25" class="thin"/>')
        y = 33.0
        bottom_limit = h - 50.0

        # 1. Cut-list rows (if any remain)
        if row_queue:
            g.append(f'<text x="14" y="{_num(y)}" class="vl">CUT LIST ({escape(ulabel)}, finished size)</text>')
            y += 6.0
            for cname, cdx, _ in cols:
                g.append(f'<text x="{_num(14.0 + cdx)}" y="{_num(y)}" class="th">{cname}</text>')
            g.append(f'<line x1="14" y1="{_num(y + 1.5)}" x2="{_num(w - 14)}" y2="{_num(y + 1.5)}" class="thin"/>')
            y += 6.0
            while row_queue and y <= bottom_limit:
                idx, r = row_queue.pop(0)
                vals = [
                    f"#{idx}", r["part"], str(r["qty"]),
                    fmt_dim(r["thickness"]), fmt_dim(r["width"]), fmt_dim(r["length"]),
                    r["material"], r["ids"],
                ]
                for (_, cdx, cw), val in zip(cols, vals):
                    g.append(f'<text x="{_num(14.0 + cdx)}" y="{_num(y)}" class="td">{escape(fit_label(val, cw, 2.6))}</text>')
                y += 5.0
            y += 6.0

        # 2. Part cards grid (if any remain and there is room for at least one row of cards)
        if card_queue and (y + card_h + 10.0 <= bottom_limit):
            g.append(f'<text x="14" y="{_num(y)}" class="vl">PARTS (NTS, CONTINUED)</text>')
            y += 4.0
            while card_queue and (y + card_h <= bottom_limit):
                row_cards = card_queue[:max_cols]
                card_queue = card_queue[max_cols:]
                for ci, (idx, r, psvg) in enumerate(row_cards):
                    cx0 = 14.0 + ci * (card_w + card_gap)
                    cy0 = y
                    g.append(f'<rect x="{cx0:.2f}" y="{cy0:.2f}" width="{card_w:.2f}" height="{card_h:.2f}" class="part-box"/>')
                    g.append(f'<text x="{cx0 + 2:.2f}" y="{cy0 + 4.2:.2f}" class="th">#{idx}</text>')
                    if psvg and extents_fn:
                        px0, px1, py_0, py_1 = extents_fn(psvg)
                        pw, ph = max(px1 - px0, 1.0), max(py_1 - py_0, 1.0)
                        vh = max(8.0, card_h - 14.0)
                        ps = min((card_w - 6.0) / pw, vh / ph, 0.25)
                        vcx = cx0 + card_w / 2.0 - (px0 + px1) / 2.0 * ps
                        vcy = cy0 + 5.0 + vh / 2.0 - (py_0 + py_1) / 2.0 * ps
                        g.append(place_techdraw_view(psvg, vcx, vcy, ps))
                    else:
                        g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h / 2:.2f}" '
                                 f'class="td" font-size="2.2" text-anchor="middle">shape not shown</text>')
                    label = f'{r["part"]} (x{r["qty"]})'
                    dim_str = f'{fmt_dim(r["thickness"])}x{fmt_dim(r["width"])}x{fmt_dim(r["length"])}'
                    if "~" in dim_str:
                        uses_approx = True
                    dims = fit_label(dim_str, card_w - 2, 2.4)
                    g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 5.2:.2f}" '
                             f'class="td" font-size="2.6" text-anchor="middle">{escape(fit_label(label, card_w - 2))}</text>')
                    g.append(f'<text x="{cx0 + card_w / 2:.2f}" y="{cy0 + card_h - 1.8:.2f}" '
                             f'class="td" font-size="2.4" text-anchor="middle">{escape(dims)}</text>')
                y += card_h + card_gap

        if uses_approx:
            g.append(f'<text x="14" y="{_num(h - 15)}" class="td">{escape(rounding_note(units_spec))}</text>')

        rx = w - 158.0
        tb = render_title_block(rx, h, 148.0, model_name, "NTS", paper_name, ulabel,
                                source_name, rev, sheet_num, total_sheets)
        sheets.append(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{_num(w)}mm" height="{_num(h)}mm" viewBox="0 0 {_num(w)} {_num(h)}">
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
 </style>
</defs>
<rect width="{_num(w)}" height="{_num(h)}" fill="#fff"/>
<rect x="10" y="10" width="{_num(w - 20)}" height="{_num(h - 20)}" fill="none" stroke="#000" stroke-width="0.5"/>
{"".join(g)}
{tb}
</svg>''')
        sheet_num += 1

    return sheets


def render_part_sheet(row, part_idx, sheet_num, total_sheets, *, paper_name, w, h, model_name, source_name,
                      rev, units_spec, part_entry=None, extents_fn=None, place_fn=None):
    """Build a dimensioned third-angle sheet SVG for one unique part using its real FreeCAD TechDraw views.

    Never draws a fake box or plain rectangle: when real views are missing, prints 'shape not shown'."""
    t = float(row["thickness"])
    wd = float(row["width"])
    ln = float(row["length"])
    qty = int(row["qty"])
    name = row["part"]
    material = row["material"]
    ids = row["ids"]
    entry = part_entry if isinstance(part_entry, dict) else ({"iso": part_entry} if isinstance(part_entry, str) else {})
    front_svg = entry.get("front") or ""
    top_svg = entry.get("top") or ""
    end_svg = entry.get("end") or ""
    iso_svg = entry.get("iso") or ""
    joints = entry.get("joints") or []

    uses_approx = [False]

    def fmt_dim(v):
        s = format_length(v, units_spec, bare_mm=True)
        if "~" in s:
            uses_approx[0] = True
        return s

    ulabel = unit_label(units_spec)

    rx = w - 158.0
    col_w = 148.0
    draw_x0, draw_x1 = 14.0, rx - 10.0
    draw_y0, draw_y1 = 30.0, h - 18.0
    avail_w = draw_x1 - draw_x0 - 30.0
    avail_h = draw_y1 - draw_y0 - 34.0
    gap = 18.0

    g = []
    # Top header banner
    header_label = fit_label(f"#{part_idx}  {name}", rx - 60.0, 5.2)
    g.append(f'<text x="16" y="21" class="tt" font-size="5.2">{escape(header_label)}</text>')
    g.append(f'<rect x="{_num(rx - 44)}" y="14" width="34" height="9" class="thin"/>')
    g.append(f'<text x="{_num(rx - 27)}" y="20.2" class="vl" font-size="3.6" text-anchor="middle">QTY: {qty}</text>')
    g.append(f'<line x1="14" y1="25" x2="{_num(rx - 10)}" y2="25" class="thin"/>')

    has_ortho = bool(front_svg and top_svg and end_svg and extents_fn)
    scale_label = "NTS"

    if has_ortho:
        fxa, fxb, fya, fyb = extents_fn(front_svg)
        txa, txb, tya, tyb = extents_fn(top_svg)
        exa, exb, eya, eyb = extents_fn(end_svg)
        fw_m, fh_m = max(fxb - fxa, 1.0), max(fyb - fya, 1.0)
        tw_m, th_m = max(txb - txa, 1.0), max(tyb - tya, 1.0)
        ew_m, eh_m = max(exb - exa, 1.0), max(eyb - eya, 1.0)

        tenons = [j for j in joints if j["kind"] == "tenon"]
        mortises = [j for j in joints if j["kind"] == "mortise"]
        mortise_headroom = (len(mortises) * 5.0 + 10.0) if mortises else 0.0

        def view_span(s):
            return (max(fw_m, tw_m) + ew_m) * s + gap, (max(fh_m, eh_m) + th_m) * s + gap + mortise_headroom

        n_scale = next((n for n in SCALES if view_span(1.0 / n)[0] <= avail_w and view_span(1.0 / n)[1] <= avail_h),
                       SCALES[-1])
        s = 1.0 / n_scale
        scale_label = f"SCALE 1:{n_scale}"
        span_w, span_h = view_span(s)

        fx0 = draw_x0 + 16.0 + max(0.0, (avail_w - span_w) / 2.0)
        fw, fh = fw_m * s, fh_m * s
        th = th_m * s
        ew = ew_m * s
        ty0 = draw_y0 + 14.0 + mortise_headroom + max(0.0, (avail_h - span_h) / 2.0)
        ty1 = ty0 + th
        fy0 = ty1 + gap
        fy1 = fy0 + fh
        fx1 = fx0 + fw
        ex0 = fx1 + gap
        ex1 = ex0 + ew

        # Place real TechDraw views (hidden lines stripped under visible, hidden drawn first)
        fcx, fcy = fx0 - fxa * s, fy0 - fya * s
        tcx, tcy = fx0 - txa * s, ty0 - tya * s
        ecx, ecy = ex0 - exa * s, fy0 - eya * s
        g.append(place_techdraw_view(front_svg, fcx, fcy, s))
        g.append(place_techdraw_view(top_svg, tcx, tcy, s))
        g.append(place_techdraw_view(end_svg, ecx, ecy, s))

        # Overall dimensions (non-overlapping for thin edges)
        t_str = fmt_dim(t)
        g.append(_dim_h(fx0, fx1, fy1 + 9, fmt_dim(ln), ext_from=fy1))
        g.append(_dim_v(fy0, fy1, fx0 - 9, fmt_dim(wd), ext_from=fx0))
        g.append(_dim_v(ty0, ty1, fx0 - 9, t_str, ext_from=fx0))
        g.append(_dim_h(ex0, ex1, fy1 + 9, t_str, ext_from=fy1))

        # Joinery dimensions directly on Front/Top views (tenons & mortises)
        for j in tenons[:2]:
            jx0 = fx0 + j["x0"] * s
            jx1 = fx0 + j["x1"] * s
            g.append(_dim_h(jx0, jx1, fy0 - 4.5, fmt_dim(j["x1"] - j["x0"]), ext_from=fy0, outside_label="above"))
            j_w = j["y1"] - j["y0"]
            if j_w < wd - 0.5:
                jy0 = fy1 - j["y1"] * s
                jy1 = fy1 - j["y0"] * s
                side_x = fx0 - 17 if j.get("end") == "left" else fx1 + 10
                g.append(_dim_v(jy0, jy1, side_x, fmt_dim(j_w), ext_from=fx0 if j.get("end") == "left" else fx1))

        # Mortises: dimension EVERY mortise from the named left end (x=0) to its near edge (j['x0']) above Top view.
        if mortises:
            dim_y = ty0 - 5.5
            for j in mortises:
                mx0 = fx0 + j["x0"] * s
                if mx0 - fx0 >= 1.5:
                    g.append(_dim_h(fx0, mx0, dim_y, fmt_dim(j["x0"]), ext_from=ty0, outside_label="above"))
                    dim_y -= 5.0
            # Datum note at the left end
            g.append(f'<text x="{_num(fx0)}" y="{_num(ty1 + 4.0)}" class="td" font-size="2.0" '
                     f'text-anchor="start">left end (0)</text>')

        # View labels
        top_lbl_y = (ty0 - 5.5 - len(mortises) * 5.0 - 2.0) if mortises else (ty0 - 4.0)
        g.append(f'<text x="{_num((fx0 + fx1) / 2)}" y="{_num(fy1 + 17)}" class="vl" font-size="3.0" text-anchor="middle">FRONT (FACE)</text>')
        g.append(f'<text x="{_num((fx0 + fx1) / 2)}" y="{_num(top_lbl_y)}" class="vl" font-size="3.0" text-anchor="middle">TOP (EDGE)</text>')
        g.append(f'<text x="{_num((ex0 + ex1) / 2)}" y="{_num(fy1 + 17)}" class="vl" font-size="3.0" text-anchor="middle">END</text>')
    else:
        # Real views unavailable: explicitly state 'shape not shown' instead of drawing a misleading plain box.
        g.append(f'<rect x="{_num(draw_x0 + 4)}" y="{_num(draw_y0 + 4)}" width="{_num(draw_x1 - draw_x0 - 8)}" '
                 f'height="{_num(draw_y1 - draw_y0 - 8)}" class="part-box"/>')
        g.append(f'<text x="{_num((draw_x0 + draw_x1) / 2)}" y="{_num((draw_y0 + draw_y1) / 2)}" '
                 f'class="vl" font-size="4.0" text-anchor="middle">shape not shown</text>')

    # Right column: Isometric preview (real TechDraw view only; otherwise 'shape not shown')
    iso_h = max(44.0, round(0.40 * h) - 22.0)
    iso_cx = rx + col_w / 2.0
    iso_cy = 16.0 + iso_h / 2.0
    g.append(f'<rect x="{_num(rx)}" y="14" width="{_num(col_w)}" height="{_num(iso_h)}" class="part-box"/>')
    if iso_svg and extents_fn:
        px0, px1, py0, py1 = extents_fn(iso_svg)
        pw, ph = max(px1 - px0, 1.0), max(py1 - py0, 1.0)
        ps = min((col_w - 16.0) / pw, (iso_h - 16.0) / ph, 0.25)
        vcx = iso_cx - (px0 + px1) / 2.0 * ps
        vcy = iso_cy - (py0 + py1) / 2.0 * ps
        g.append(place_techdraw_view(iso_svg, vcx, vcy, ps))
    else:
        g.append(f'<text x="{_num(iso_cx)}" y="{_num(iso_cy)}" class="td" font-size="3.0" '
                 f'text-anchor="middle">shape not shown</text>')
    g.append(f'<text x="{_num(iso_cx)}" y="{_num(14 + iso_h - 2.5)}" class="vl" font-size="2.8" text-anchor="middle">ISOMETRIC (NTS)</text>')

    # Right column: Part specification table + full-width joinery summary
    spec_y = 14 + iso_h + 7.0
    g.append(f'<text x="{_num(rx)}" y="{_num(spec_y)}" class="vl">PART DETAILS</text>')
    g.append(f'<line x1="{_num(rx)}" y1="{_num(spec_y + 1.8)}" x2="{_num(rx + col_w)}" y2="{_num(spec_y + 1.8)}" class="thin"/>')
    spec_rows = [
        ("PART", name),
        ("QUANTITY", str(qty)),
        ("THICKNESS", fmt_dim(t)),
        ("WIDTH", fmt_dim(wd)),
        ("LENGTH", fmt_dim(ln)),
        ("MATERIAL", material),
    ]
    y = spec_y + 6.5
    for label, val in spec_rows:
        g.append(f'<text x="{_num(rx)}" y="{_num(y)}" class="th">{escape(label)}</text>')
        g.append(f'<text x="{_num(rx + 30)}" y="{_num(y)}" class="td">{escape(fit_label(val, col_w - 32, 2.6))}</text>')
        y += 4.6
    id_lines = wrap(ids, width=42, break_long_words=True, break_on_hyphens=False)[:2]
    g.append(f'<text x="{_num(rx)}" y="{_num(y)}" class="th">BOARDS</text>')
    for i, iln in enumerate(id_lines):
        g.append(f'<text x="{_num(rx + 30)}" y="{_num(y + i * 3.6)}" class="td">{escape(fit_label(iln, col_w - 32, 2.5))}</text>')
    y += max(1, len(id_lines)) * 3.6 + 3.0

    if joints and y < h - 55:
        g.append(f'<text x="{_num(rx)}" y="{_num(y)}" class="vl" font-size="2.8">JOINERY</text>')
        g.append(f'<line x1="{_num(rx)}" y1="{_num(y + 1.3)}" x2="{_num(rx + col_w)}" y2="{_num(y + 1.3)}" class="thin"/>')
        y += 5.0
        note_reserve = 52.0
        step_y = 3.2
        max_j = max(1, int((h - note_reserve - y) // step_y))
        for i, j in enumerate(joints[:max_j]):
            desc = _format_joint_summary(j, fmt_dim, ln, wd, t)
            g.append(f'<text x="{_num(rx)}" y="{_num(y + i * step_y)}" class="td" font-size="2.2">'
                     f'{escape(fit_label(desc, col_w - 2, 2.2))}</text>')
        if len(joints) > max_j:
            g.append(f'<text x="{_num(rx)}" y="{_num(y + max_j * step_y)}" class="td" font-size="2.2">'
                     f'+{len(joints) - max_j} more</text>')

    if uses_approx[0]:
        g.append(f'<text x="{_num(rx)}" y="{_num(h - 47.0)}" class="td" font-size="2.3">'
                 f'{escape(rounding_note(units_spec))}</text>')

    # Right column: Title block
    tb = render_title_block(rx, h, col_w, model_name, scale_label, paper_name, ulabel,
                            source_name, rev, sheet_num, total_sheets)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{_num(w)}mm" height="{_num(h)}mm" viewBox="0 0 {_num(w)} {_num(h)}">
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
 </style>
</defs>
<rect width="{_num(w)}" height="{_num(h)}" fill="#fff"/>
<rect x="10" y="10" width="{_num(w - 20)}" height="{_num(h - 20)}" fill="none" stroke="#000" stroke-width="0.5"/>
{"".join(g)}
{tb}
</svg>'''


def write_sheets_with_qt(svg_texts, pdf_path, png_path, w, h, sheets_dir=None):
    """Render one or more sheet SVGs to a single multi-page PDF and PNG(s) via Qt.

    Returns False if PySide6 is not installed; raises RuntimeError on render/save failures."""
    try:
        from PySide6 import QtCore, QtGui, QtSvg
    except ImportError:
        return False
    if not svg_texts:
        raise RuntimeError("no drawing sheets to render")
    app = QtGui.QGuiApplication.instance() or QtGui.QGuiApplication(["drawing", "-platform", "offscreen"])  # noqa: F841
    pdf = QtGui.QPdfWriter(pdf_path)
    pdf.setPageSize(QtGui.QPageSize(QtCore.QSizeF(w, h), QtGui.QPageSize.Millimeter))
    pdf.setPageMargins(QtCore.QMarginsF(0, 0, 0, 0))
    pdf.setResolution(300)
    painter = QtGui.QPainter()

    def make_renderer(svg_text):
        qba = getattr(QtCore, "QByteArray", None)
        if qba is not None:
            return QtSvg.QSvgRenderer(qba(svg_text.encode("utf-8")))
        return QtSvg.QSvgRenderer(svg_text)

    if not painter.begin(pdf):
        raise RuntimeError(f"Qt PDF writer could not open {os.path.basename(pdf_path)}")
    try:
        for i, svg_text in enumerate(svg_texts):
            if i > 0:
                pdf.newPage()
            renderer = make_renderer(svg_text)
            if not renderer.isValid():
                raise RuntimeError(f"Qt SVG renderer could not load sheet {i + 1}")
            renderer.render(painter)
        ended = painter.end()
    except Exception:
        painter.end()
        raise
    if not ended:
        raise RuntimeError(f"Qt PDF writer failed to finish {os.path.basename(pdf_path)}")

    def render_png(svg_text, target_path, sheet_label):
        renderer = make_renderer(svg_text)
        if not renderer.isValid():
            raise RuntimeError(f"Qt SVG renderer could not load {sheet_label}")
        image = QtGui.QImage(2400, round(2400 * h / w), QtGui.QImage.Format_RGB32)
        image.fill(QtGui.QColor("white"))
        p = QtGui.QPainter()
        if not p.begin(image):
            raise RuntimeError(f"Qt painter could not start PNG render for {sheet_label}")
        try:
            renderer.render(p)
            ok = p.end()
        except Exception:
            p.end()
            raise
        if not ok:
            raise RuntimeError(f"Qt painter failed to finish PNG render for {sheet_label}")
        if not image.save(target_path):
            raise RuntimeError(f"Qt could not save {os.path.basename(target_path)}")

    render_png(svg_texts[0], png_path, "sheet 1")
    if sheets_dir:
        os.makedirs(sheets_dir, exist_ok=True)
        for i, svg_text in enumerate(svg_texts, 1):
            render_png(svg_text, os.path.join(sheets_dir, f"sheet_{i:02d}.png"), f"sheet {i}")
            with open(os.path.join(sheets_dir, f"sheet_{i:02d}.svg"), "w", encoding="utf-8") as sf:
                sf.write(svg_text)
    return True
