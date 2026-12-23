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

requires = ()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(HERE)
SVG_NS = "{http://www.w3.org/2000/svg}"


def _freecad_python():
    exe_dir = os.path.dirname(sys.executable)
    cand = os.path.join(exe_dir, "python")
    if os.path.isfile(cand):
        return cand
    return "/Applications/FreeCAD.app/Contents/Resources/bin/python"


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
                  and stile_svg.count("from left end to near edge") == 2)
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
