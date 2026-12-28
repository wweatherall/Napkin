"""H756 (T462, D05): Multi-sheet drawing set — model units, real TechDraw part views with hidden lines,
shape-aware grouping, joinery dimensions (tenons & mortises), clean titles, and 'shape not shown' fallback."""
from contextlib import closing
import csv
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from drawing_sheets import drawn_outside, format_length, group_parts, is_raw_id, read_units
from session import Session
from find_programs import freecad

requires = ()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(HERE)
SVG_NS = "{http://www.w3.org/2000/svg}"


def _stamp_copy(path):
    """Stamp a temporary copy of a pre-H841 probe fixture so the gate passes before fixtures are stamped."""
    tools_dir = os.path.join(REPO, "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import stamp_format
    stamp_format.stamp_file(path, keep_backup=False)


def _freecad_python():
    exe_dir = os.path.dirname(sys.executable)
    cand = os.path.join(exe_dir, "python")
    if os.path.isfile(cand):
        return cand
    return os.path.join(os.path.dirname(freecad()), "python")


def _pdf_page_count(path):
    with open(path, "rb") as f:
        data = f.read()
    return len(re.findall(rb"/Type\s*/Page\b", data))


def _svg_texts(svg_path):
    root = ET.parse(svg_path).getroot()
    return [(t.get("class") or "", t.text or "") for t in root.iter(SVG_NS + "text")]


def _run_jointed_frame_check(ctx):
    """Equal-size plain rail vs tenoned rail (same outer 24" x 4" x 1 3/4") + stile with two blind mortises."""
    tmp = tempfile.mkdtemp(prefix="drawing-joints-")
    try:
        model_path = os.path.join(tmp, "Jointed Frame.FCStd")
        sheets_dir = os.path.join(tmp, "sheets")
        # All sizes in mm (imperial inches: 1.75"=44.45, 4"=101.6, 5"=127.0, 20"=508.0, 24"=609.6, 40"=1016.0)
        ops = [
            # 1. Plain rail: 609.6 x 101.6 x 44.45 (24" x 4" x 1 3/4")
            dict(id="jf_r1", type="rect", plane={"origin": [0, 0, 0], "normal": [0, 0, 1]}, size=[609.6, 101.6]),
            dict(id="jf_b1", type="new_board", target={"rect": "jf_r1"}, distance=44.45, body="jf_plain"),
            # 2. Tenoned rail: 508.0 x 101.6 x 44.45 + 101.6 x 63.5 x 19.05 integral tenon => same outer 609.6 x 101.6 x 44.45!
            dict(id="jf_r2", type="rect", plane={"origin": [0, 200, 0], "normal": [0, 0, 1]}, size=[508.0, 101.6]),
            dict(id="jf_b2", type="new_board", target={"rect": "jf_r2"}, distance=44.45, body="jf_tenon"),
            dict(id="jf_rt", type="rect",
                 plane={"on": {"body": "jf_tenon", "normal": [1, 0, 0], "point": [508.0, 200.0 + 19.05, 12.7]}},
                 size=[63.5, 19.05]),
            dict(id="jf_pt", type="push_pull", target={"rect": "jf_rt"}, distance=101.6),
            # 3. Stile: 1016.0 x 127.0 x 44.45 (40" x 5" x 1 3/4") with TWO blind mortises on top face
            dict(id="jf_r3", type="rect", plane={"origin": [0, 400, 0], "normal": [0, 0, 1]}, size=[1016.0, 127.0]),
            dict(id="jf_b3", type="new_board", target={"rect": "jf_r3"}, distance=44.45, body="jf_stile"),
            dict(id="jf_rm1", type="rect",
                 plane={"on": {"body": "jf_stile", "normal": [0, 0, 1], "point": [203.2, 400.0 + 53.975, 44.45]}},
                 size=[76.2, 19.05]),
            dict(id="jf_pm1", type="push_pull", target={"rect": "jf_rm1"}, distance=-31.75),
            dict(id="jf_rm2", type="rect",
                 plane={"on": {"body": "jf_stile", "normal": [0, 0, 1], "point": [736.6, 400.0 + 53.975, 44.45]}},
                 size=[76.2, 19.05]),
            dict(id="jf_pm2", type="push_pull", target={"rect": "jf_rm2"}, distance=-31.75),
        ]
        with closing(Session(model_path, fresh=True)) as s:
            s.set_units("in-frac:1/16")
            s.sync(ops)
            s.save()
            s.export(tmp)
            s.write_views(tmp)

        pv = json.load(open(os.path.join(tmp, "part_views.json")))
        ctx.check("jointed frame: plain rail and tenoned rail have distinct shape signatures despite equal outer size",
                  pv["jf_plain"]["shape_sig"] != pv["jf_tenon"]["shape_sig"]
                  and pv["jf_plain"]["size"] == pv["jf_tenon"]["size"],
                  (pv.get("jf_plain", {}).get("size"), pv.get("jf_tenon", {}).get("size")))
        ctx.check("jointed frame: tenon detected on tenoned rail and two mortises detected on stile",
                  any(j["kind"] == "tenon" for j in pv["jf_tenon"]["joints"])
                  and sum(1 for j in pv["jf_stile"]["joints"] if j["kind"] == "mortise") == 2,
                  (pv["jf_tenon"]["joints"], pv["jf_stile"]["joints"]))

        proc = subprocess.run(
            [_freecad_python(), os.path.join(HERE, "drawing.py"), tmp, model_path,
             "--paper=letter", f"--sheets-dir={sheets_dir}"],
            capture_output=True, text=True, timeout=60,
        )
        ctx.check("jointed frame: drawing.py succeeds", proc.returncode == 0, proc.stderr or proc.stdout)
        if proc.returncode != 0:
            return
        with open(os.path.join(tmp, "cutlist.csv"), newline="") as f:
            rows = list(csv.DictReader(f))
        ctx.check("jointed frame: equal-size tenoned and plain rails stay two separate rows (3 rows total, Qty 1 each)",
                  len(rows) == 3 and [int(r["qty"]) for r in rows] == [1, 1, 1], rows)
        ctx.check("jointed frame: 4-page PDF (1 assembly + 3 part sheets)",
                  _pdf_page_count(os.path.join(tmp, "drawing.pdf")) == 4)

        tenon_svg = open(os.path.join(sheets_dir, "sheet_03.svg")).read()
        stile_svg = open(os.path.join(sheets_dir, "sheet_04.svg")).read()
        ctx.check("jointed frame: tenoned rail sheet shows real TechDraw view, tenon callout, and 4\" length",
                  "shape not shown" not in tenon_svg and "Tenon (" in tenon_svg and '4"' in tenon_svg)
        ctx.check("jointed frame: mortised stile sheet shows dashed hidden lines and two mortises",
                  "shape not shown" not in stile_svg and "stroke-dasharray=" in stile_svg
                  and stile_svg.count("from left end to near side") == 2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _drawn_views(svg_path):
    """A sheet's views in the order drawn: each a dict of the straight lines on the paper, `solid` and `dashed`, as
    (x0, y0, x1, y1) with the ends in order, and `box`, the view's extents."""
    root = ET.parse(svg_path).getroot()
    out = []
    for g in root.findall(SVG_NS + "g"):
        tf = g.get("transform")
        tx, ty = (float(v) for v in re.search(r"translate\(([^)]*)\)", tf).group(1).split(","))
        s = float(re.search(r"scale\(([^)]*)\)", tf).group(1))
        view = {"solid": [], "dashed": [], "s": s}
        for sub in g.findall(SVG_NS + "g"):
            for path in sub.findall(SVG_NS + "path"):
                x0, y0, x1, y1 = (float(v) for v in re.findall(r"-?[\d.]+(?:e-?\d+)?", path.get("d")))
                if "rotate(-90)" in tf:
                    x0, y0, x1, y1 = y0, -x0, y1, -x1
                ends = sorted([(tx + x0 * s, ty + y0 * s), (tx + x1 * s, ty + y1 * s)])
                view["dashed" if sub.get("stroke-dasharray") else "solid"].append((*ends[0], *ends[1]))
        every = view["solid"] + view["dashed"]
        view["box"] = (min(q[0] for q in every), min(q[1] for q in every),
                       max(q[2] for q in every), max(max(q[1], q[3]) for q in every))
        out.append(view)
    return out


def _has_line(view, kind, x0, y0, x1, y1):
    """Whether the view has this line, in the part's mm from the view's top left corner on the paper."""
    bx, by, s = view["box"][0], view["box"][1], view["s"]
    want = (bx + x0 * s, by + y0 * s, bx + x1 * s, by + y1 * s)
    return any(max(abs(a - b) for a, b in zip(got, want)) < 0.03 for got in view[kind])


def _dimensions(svg_path):
    """Every dimension on a sheet: (text, "h" or "v", low, high), low and high where its extension lines stand."""
    out, ext = [], []
    for el in ET.parse(svg_path).getroot():
        if el.get("class") == "ext":
            ext.append(tuple(float(el.get(k)) for k in ("x1", "y1", "x2", "y2")))
        elif el.get("class") == "dt" and len(ext) == 2:
            axis = 0 if abs(ext[0][0] - ext[0][2]) < 1e-6 else 1
            out.append((el.text, "hv"[axis], *sorted(q[axis] for q in ext)))
            ext = []
    return out


def _run_lopsided_board_check(ctx):
    """H798: one board with nothing in the middle, so a view turned over or seen from the far side shows. 650 x 100 x
    40: a groove in the top edge 6-14 from the back, a mortise in the bottom edge 100-160 from the left and 24-32 from
    the back, a tenon on the right end 20-50 from the bottom edge and 10-25 from the back."""
    tmp = tempfile.mkdtemp(prefix="drawing-lopsided-")
    try:
        model_path = os.path.join(tmp, "Lopsided.FCStd")
        on = lambda n, p: {"on": {"body": "lop", "normal": n, "point": p}}
        ops = [
            dict(id="lop_r1", type="rect", plane={"origin": [30, 40, 5], "normal": [0, 0, 1]}, size=[600, 100]),
            dict(id="lop_p1", type="new_board", target={"rect": "lop_r1"}, distance=40, body="lop"),
            dict(id="lop_r2", type="rect", plane=on([1, 0, 0], [630, 60, 15]), size=[30, 15]),
            dict(id="lop_p2", type="push_pull", target={"rect": "lop_r2"}, distance=50),
            dict(id="lop_r3", type="rect", plane=on([0, 1, 0], [630, 140, 11]), size=[600, 8]),
            dict(id="lop_p3", type="push_pull", target={"rect": "lop_r3"}, distance=-10),
            dict(id="lop_r4", type="rect", plane=on([0, -1, 0], [130, 40, 29]), size=[60, 8]),
            dict(id="lop_p4", type="push_pull", target={"rect": "lop_r4"}, distance=-25),
        ]
        with closing(Session(model_path, fresh=True)) as s:
            s.sync(ops)
            s.save()
            s.export(tmp)
            s.write_views(tmp)
        proc = subprocess.run([_freecad_python(), os.path.join(HERE, "drawing.py"), tmp, model_path,
                               "--paper=letter", f"--sheets-dir={tmp}"], capture_output=True, text=True, timeout=60)
        ctx.check("lopsided board: drawing.py succeeds", proc.returncode == 0, proc.stderr or proc.stdout)
        if proc.returncode != 0:
            return
        sheet = os.path.join(tmp, "sheet_02.svg")
        front, top, end, iso = _drawn_views(sheet)
        ctx.check("lopsided front view: top edge up; groove and mortise dashed, tenon solid 20-50 above the bottom",
                  _has_line(front, "dashed", 0, 10, 600, 10) and _has_line(front, "dashed", 100, 75, 160, 75)
                  and _has_line(front, "solid", 650, 50, 650, 80), front)
        ctx.check("lopsided top view: seen from above, front face down: the groove solid 6-14 from the back, the mortise dashed",
                  _has_line(top, "solid", 0, 6, 600, 6) and _has_line(top, "solid", 0, 14, 600, 14)
                  and _has_line(top, "dashed", 100, 24, 160, 24) and _has_line(top, "dashed", 100, 32, 160, 32)
                  and not _has_line(top, "solid", 100, 24, 160, 24), top)
        ctx.check("lopsided end view: top edge up, front face left: the groove at the top 6-14 from the back, the tenon right",
                  _has_line(end, "solid", 26, 10, 34, 10) and _has_line(end, "dashed", 8, 75, 16, 75)
                  and _has_line(end, "solid", 15, 50, 30, 50) and _has_line(end, "solid", 15, 80, 30, 80), end)
        ctx.check("lopsided views line up: top over front, end beside it",
                  abs(top["box"][0] - front["box"][0]) < 0.03 and abs(end["box"][1] - front["box"][1]) < 0.03
                  and top["box"][3] < front["box"][1] and end["box"][0] > front["box"][2])
        # The iso shows the front face, top edge and right end: right along the board runs down the paper to the right,
        # and the board's width stands upright.
        k, (ix, iy) = iso["s"], (iso["box"][0], iso["box"][1])
        up = [q for q in iso["solid"] if abs(q[0] - q[2]) < 0.01 and abs(abs(q[3] - q[1]) - 100 * k * (2 / 3) ** 0.5) < 0.03]
        ctx.check("lopsided isometric: top edge up, with the groove in it and the bottom mortise out of sight",
                  len(up) == 2 and len(iso["solid"]) > 12
                  and not any(abs(abs(q[2] - q[0]) - 60 * k * 0.5 ** 0.5) < 0.01 for q in iso["solid"]), (ix, iy, iso))

        s, dims = front["s"], _dimensions(sheet)
        fx, fy, _, fy1 = front["box"]
        want = [("650", "h", fx, fx + 650 * s), ("100", "v", fy, fy1), ("40", "v", top["box"][1], top["box"][3]),
                ("40", "h", end["box"][0], end["box"][2]),
                ("50", "h", fx + 600 * s, fx + 650 * s),                 # the tenon's length
                ("30", "v", fy1 - 50 * s, fy1 - 20 * s),                 # and its width
                ("100", "h", fx, fx + 100 * s)]                          # left end to the mortise
        ctx.check("lopsided part sheet: every dimension stands on what it measures",
                  len(dims) == len(want) and all(any(d[:2] == w[:2] and abs(d[2] - w[2]) < 0.03 and abs(d[3] - w[3]) < 0.03
                                                     for d in dims) for w in want), (dims, want))
        said = [t for c, t in _svg_texts(sheet) if c == "td"]
        ctx.check("lopsided part sheet: the joinery list names each joint once, and what it is measured from",
                  [t for t in said if t.startswith(("Tenon", "Groove", "Mortise"))] == [
                      "Tenon (right end): 50 long × 30 × 15, 20 from bottom edge, 10 from back face",
                      "Groove (top edge): 0 to 600 from left end, 8 × 10 deep, 6 from back face",
                      "Mortise (bottom edge): 100 from left end to near side, 60 × 8, 25 deep, 24 from back face"], said)

        # Sheet 1 (D06): the board lies flat, so its face is the main view, its bottom edge under it, its right edge beside
        bottom, face, right = _drawn_views(os.path.join(tmp, "sheet_01.svg"))[:3]
        ctx.check("lopsided sheet 1: the face has its top edge up and the tenon 20-50 above the bottom",
                  _has_line(face, "solid", 650, 50, 650, 80), face)
        ctx.check("lopsided sheet 1: the bottom edge has the face up and shows the mortise 24-32 from the back",
                  bottom["box"][1] > face["box"][3]
                  and _has_line(bottom, "solid", 100, 8, 160, 8) and _has_line(bottom, "solid", 100, 16, 160, 16), bottom)
        ctx.check("lopsided sheet 1: the right edge has the face left, the groove at the top and the tenon 20-50 above the bottom",
                  right["box"][0] > face["box"][2] and abs(right["box"][1] - face["box"][1]) < 0.03
                  and _has_line(right, "solid", 26, 10, 34, 10) and _has_line(right, "solid", 15, 50, 30, 50)
                  and _has_line(right, "solid", 15, 80, 30, 80), right)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _extents():
    """drawing.py's path-extents function, without running its script body."""
    with open(os.path.join(HERE, "drawing.py")) as f:
        src = f.read()
    ns = {"re": re}
    exec(src[src.index("def extents(svg):"):src.index("def place(svg")], ns)
    return ns["extents"]


def run(ctx):
    # 1. Imperial & metric length formatting checks (matching viewport/units.gd)
    ctx.check("imperial in-frac:1/16 formats door dimensions cleanly",
              [format_length(v, "in-frac:1/16") for v in (44.45, 19.05, 127.0, 266.7, 571.5, 2032.0, 812.8)]
              == ['1 3/4"', '3/4"', '5"', '10 1/2"', '22 1/2"', '80"', '32"'])
    ctx.check("imperial ft-in:1/16 and in-dec:0.01 and metric mm/cm/m format cleanly",
              format_length(2032.0, "ft-in:1/16") == "6' 8\""
              and format_length(44.45, "in-dec:0.01") == '1.75"'
              and format_length(812.8, "mm:0.1") == "812.8"
              and format_length(812.8, "cm:0.1") == "~81.3 cm"
              and format_length(2032.0, "m:0.001") == "2.032 m")

    # 3. Shape-aware grouping (named and unnamed) + 'shape not shown' fallback
    hex_id = "0123456789abcdef0123456789abcdef"
    sample_bodies = [
        {"id": f"b1_{hex_id}", "component": "Rail", "size": [44.45, 101.6, 558.8], "material": ""},
        {"id": f"b2_{hex_id}", "component": "Rail", "size": [44.45, 101.6, 558.8], "material": ""},
        {"id": f"b3_{hex_id}", "component": f"b3_{hex_id} (mirrored)", "size": [44.45, 127.0, 2032.0], "material": ""},
    ]
    sample_pv = {
        "b1": {"shape_sig": "plain_rail_sig"},
        "b2": {"shape_sig": "mortised_rail_sig"},
        "b3": {"shape_sig": "stile_sig"},
    }
    grouped = group_parts(sample_bodies, {}, sample_pv)
    ctx.check("named parts with different shape_sig stay separate and raw-ID mirror names are cleaned",
              [(r["part"], r["qty"]) for r in grouped] == [("Rail (1)", 1), ("Rail (2)", 1), ("Part 1", 1)]
              and all(not is_raw_id(r["part"]) and hex_id not in r["part"] for r in grouped),
              grouped)
    # 4. Jointed frame live scenario: equal-size plain vs tenoned rail + mortised stile
    _run_jointed_frame_check(ctx)

    _run_lopsided_board_check(ctx)

    # 5. End-to-end on the real H687 five-panel door bundle
    door_glob = glob.glob(os.path.join(REPO, "probes", "H687-five-panel-door", "door-assembly", ".napkin", "*.FCStd"))
    ctx.check("H687 five-panel door FCStd bundle is present", len(door_glob) == 1, door_glob)
    if not door_glob:
        return
    tmp = tempfile.mkdtemp(prefix="drawing-set-")
    try:
        door_src = door_glob[0]
        door_copy = os.path.join(tmp, os.path.basename(door_src))
        shutil.copy2(door_src, door_copy)
        _stamp_copy(door_copy)
        sheets_dir = os.path.join(tmp, "sheets")
        ctx.check("read_units reads NapkinUnits in-frac:1/16 from door FCStd",
                  read_units(door_copy) == "in-frac:1/16", read_units(door_copy))
        with closing(Session(door_copy)) as s:
            s.export(tmp)
            s.write_views(tmp)
        proc = subprocess.run(
            [_freecad_python(), os.path.join(HERE, "drawing.py"), tmp, door_copy,
             "--paper=letter", f"--sheets-dir={sheets_dir}"],
            capture_output=True, text=True, timeout=60,
        )
        ctx.check("drawing.py succeeds on H687 five-panel door", proc.returncode == 0,
                  proc.stderr or proc.stdout)
        if proc.returncode != 0:
            return
        with open(os.path.join(tmp, "cutlist.csv"), newline="") as f:
            rows = list(csv.DictReader(f))
        ctx.check("door cut list splits tenoned mid-rail (b7) from 3 plain rails: 6 unique parts Qty [2, 1, 1, 1, 3, 5]",
                  [int(r["qty"]) for r in rows] == [2, 1, 1, 1, 3, 5]
                  and all(not is_raw_id(r["part"]) and "_" not in r["part"] for r in rows),
                  rows)
        pdf_path = os.path.join(tmp, "drawing.pdf")
        ctx.check("door drawing.pdf contains 8 pages (assembly, part cards, 6 part sheets)",
                  os.path.isfile(pdf_path) and _pdf_page_count(pdf_path) == 8,
                  _pdf_page_count(pdf_path) if os.path.isfile(pdf_path) else "missing")
        sheet_pngs = sorted(n for n in os.listdir(sheets_dir) if n.endswith(".png"))
        ctx.check("all 8 sheet PNGs were written", len(sheet_pngs) == 8, sheet_pngs)

        s1_texts = _svg_texts(os.path.join(sheets_dir, "sheet_01.svg"))
        s1_dims = [t for c, t in s1_texts if c == "dt"]
        s1_tds = [t for c, t in s1_texts if c in ("td", "tb")]
        s1_tts = [t for c, t in s1_texts if c == "tt"]
        ctx.check("sheet 1 uses clean title, fractional inches and a large scale; all 6 part cards are on sheet 2",
                  "Five Panel Door Trial" in s1_tts
                  and '32"' in s1_dims and '80"' in s1_dims and '1 3/4"' in s1_dims
                  and "UNITS: in" in s1_tds and "SHEET 1 OF 8" in s1_tds
                  and "SCALE 1:15 (LETTER)" in s1_tds
                  and open(os.path.join(sheets_dir, "sheet_02.svg")).read().count('class="part-box"') == 6,
                  (s1_tts, s1_dims, [t for t in s1_tds if "SCALE" in t or "SHEET" in t]))

        # Sheet 6 is the tenoned mid-rail (b7): verify real TechDraw view + tenon callout
        s6 = open(os.path.join(sheets_dir, "sheet_06.svg")).read()
        ctx.check("door sheet 6 (tenoned mid-rail b7) shows real view, 27\" length, and 5\" tenon",
                  "shape not shown" not in s6 and '27"' in s6 and "Tenon (" in s6 and '5"' in s6)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 6. H786: raised-panel door (grooves + through mortises, dual tenons + haunches, bevels, imperial CSV, assembly dims)
    door_h782 = os.path.join(REPO, "probes", "builds", "raised-panel-door", "raised-panel-door.FCStd")
    if os.path.isfile(door_h782):
        tmp = tempfile.mkdtemp(prefix="drawing-h786-door-")
        try:
            door_copy = os.path.join(tmp, os.path.basename(door_h782))
            shutil.copy2(door_h782, door_copy)
            _stamp_copy(door_copy)
            sheets_dir = os.path.join(tmp, "sheets")
            with closing(Session(door_copy)) as s:
                s.export(tmp)
                s.write_views(tmp)
            pv = json.load(open(os.path.join(tmp, "part_views.json")))
            b1_j = pv["b1"]["joints"]
            b3_j = pv["b3"]["joints"]
            b10_j = pv["b10"]["joints"]
            ctx.check("H786 door stile (b1): 1 full-length groove + 4 separate through mortises",
                      sum(1 for j in b1_j if j["kind"] == "groove") == 1
                      and sum(1 for j in b1_j if j["kind"] == "mortise" and j.get("through")) == 4,
                      b1_j)
            ctx.check("H786 door bottom rail (b3): 4 tenons, 6 haunches, 1 groove, 1 muntin mortise",
                      sum(1 for j in b3_j if j["kind"] == "tenon") == 4
                      and sum(1 for j in b3_j if j["kind"] == "haunch") == 6
                      and sum(1 for j in b3_j if j["kind"] == "groove") == 1
                      and sum(1 for j in b3_j if j["kind"] == "mortise") == 1,
                      b3_j)
            ctx.check("H786 door panel (b10): 2 bevels and no bogus tenons or mortises",
                      sum(1 for j in b10_j if j["kind"] == "bevel") == 2
                      and all(j["kind"] not in ("tenon", "mortise") for j in b10_j),
                      b10_j)
            proc = subprocess.run(
                [_freecad_python(), os.path.join(HERE, "drawing.py"), tmp, door_copy,
                 "--paper=tabloid", f"--sheets-dir={sheets_dir}"],
                capture_output=True, text=True, timeout=60,
            )
            ctx.check("H786 door drawing.py succeeds", proc.returncode == 0, proc.stderr or proc.stdout)
            if proc.returncode == 0:
                with open(os.path.join(tmp, "cutlist.csv"), newline="") as f:
                    csv_rows = list(csv.DictReader(f))
                ctx.check("H786 door cutlist.csv is in fractional inches",
                          any(r["length"] == '80"' and r["width"] == '5"' for r in csv_rows),
                          csv_rows)
                sheets = sorted(glob.glob(os.path.join(sheets_dir, "*.svg")))
                outside = {os.path.basename(p): drawn_outside(open(p).read(), _extents()) for p in sheets}
                ctx.check("H792 door: nothing on any of its sheets is drawn outside the border",
                          len(sheets) > 1 and not any(outside.values()), {k: v[:3] for k, v in outside.items() if v})
                s1_dims = [t for c, t in _svg_texts(os.path.join(sheets_dir, "sheet_01.svg")) if c == "dt"]
                ctx.check("H786 door assembly sheet dimensions lock rail (36\"), top rail (75\"), and muntin (14\")",
                          '36"' in s1_dims and '75"' in s1_dims and '14"' in s1_dims, s1_dims)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # 7. H786: coffee table leg (b1) with two blind mortises that nearly meet
    table_h781 = os.path.join(REPO, "probes", "builds", "coffee-table", "coffee-table.FCStd")
    if os.path.isfile(table_h781):
        tmp = tempfile.mkdtemp(prefix="drawing-h786-table-")
        try:
            table_copy = os.path.join(tmp, os.path.basename(table_h781))
            shutil.copy2(table_h781, table_copy)
            _stamp_copy(table_copy)
            with closing(Session(table_copy)) as s:
                s.export(tmp)
                s.write_views(tmp)
            pv = json.load(open(os.path.join(tmp, "part_views.json")))
            leg_j = pv["b1"]["joints"]
            ctx.check("H786 table leg (b1): two separate blind mortises with opening faces",
                      sum(1 for j in leg_j if j["kind"] == "mortise" and not j.get("through") and j.get("face")) == 2,
                      leg_j)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
