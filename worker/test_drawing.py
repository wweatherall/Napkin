# runner: python3 (it starts freecadcmd itself)
"""File > Drawing end to end (T199, H249): a sync with drawing:true writes views.json and saves the model before
its reply, then drawing.py runs on the outdir and the model the way main.gd runs it (FreeCAD's own python) and
reads the ops from the file's journal.
  python3 worker/test_drawing.py   (TESTDIR=<folder> for its files; FREECAD=<freecadcmd> to override)"""
import csv
import json
import os
import struct
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_link import FC, Checks, Window, board_ops, fresh_model, run_with_timeout, start_worker, sync
from journal_file import empty_tree, record_sync, read_journal

NS = {"svg": "http://www.w3.org/2000/svg"}
tmp = os.path.abspath(os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-drawing-"))
os.makedirs(tmp, exist_ok=True)
checks = Checks("DRAWING")
check = checks.check


def drawing_python():
    """main.gd runs drawing.py with the python beside freecadcmd when there is one, else python3."""
    for fc in (FC, os.environ.get("NAPKIN_REAL_FREECAD", ""),
               "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"):
        if fc:
            cand = os.path.join(os.path.dirname(fc), "python")
            if os.path.exists(cand):
                return cand
    return "python3"


def png_dimensions(path):
    if not os.path.isfile(path):
        return None
    data = open(path, "rb").read(24)
    if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def valid_pdf(path):
    if not os.path.isfile(path):
        return False
    data = open(path, "rb").read()
    return data.startswith(b"%PDF-") and b"%%EOF" in data and len(data) > 1000


def svg_dims(path):
    tree = ET.parse(path)
    return [float(el.text) for el in tree.findall(".//svg:text[@class='dt']", NS)]


PYTHON = drawing_python()
EXPECTED_PNG = (2400, round(2400 * 297 / 420))

worker = start_worker(os.path.join(tmp, "worker"))
try:
    model = fresh_model(tmp, "drawing_chain")
    out = model + "-out"
    w = Window(worker.port)
    w.ask({"cmd": "open", "model": model, "fresh": True}, "open")
    first = board_ops(300)
    sync(w, model, first)
    # The drawing sync brings a second board and an op that fails, with no pause to autosave in between: the
    # journal drawing.py reads has to be this sync's, not the last autosave's.
    bad = {"id": "pp9", "type": "new_board", "target": {"rect": "r9"}, "distance": 18, "body": "b9"}
    ops = first + board_ops(400, "r2", "b2", origin=(0, 200, 0)) + [bad]
    views = os.path.join(out, "views.json")
    part_views_file = os.path.join(out, "part_views.json")
    status_file = os.path.join(out, "status.json")
    pre_existing = [n for n in ("status.json", "views.json", "part_views.json", "bodies.json",
                                "drawing.svg", "drawing.pdf", "drawing.png", "cutlist.csv")
                    if os.path.exists(os.path.join(out, n))]
    check("File > Drawing: fresh model outdir has no legacy status.json or prior drawing outputs before export",
          not pre_existing and not os.path.exists(model), (pre_existing, os.path.exists(model)))
    reply = w.ask({"cmd": "sync", "model": model, "outdir": out, "drawing": True,
                   "oplog": {"format": "oplog/0.1", "units": "mm", "ops": ops}}, "sync")
    views_at_reply = json.load(open(views)) if os.path.exists(views) else {}
    part_views_at_reply = json.load(open(part_views_file)) if os.path.exists(part_views_file) else {}
    journal = read_journal(model)
    doc_xml = zipfile.ZipFile(model).read("Document.xml").decode()
    statuses = [o["status"] for o in (reply or {}).get("result", {}).get("ops", [])]
    check("File > Drawing: a sync with drawing:true writes views.json and part_views.json before its reply",
          reply and reply["ok"] and not os.path.exists(status_file)
          and set(views_at_reply) == {"Front", "Top", "Right", "Iso"}
          and all("<path" in v or "<g" in v for v in views_at_reply.values())
          and set(part_views_at_reply) == {"b1", "b2"}
          and all("<path" in v or "<g" in v for v in part_views_at_reply.values()),
          (reply, sorted(views_at_reply), sorted(part_views_at_reply)))
    check("File > Drawing: a sync with drawing:true embeds a native TechDraw page in the .FCStd model",
          "TechDraw::DrawPage" in doc_xml, len(doc_xml))
    check("File > Drawing: the sync saves the model before its reply, so the file's journal has the sync's ops",
          journal is not None and [o["id"] for o in journal["ops"]] == [o["id"] for o in ops]
          and journal["rev"] == reply["result"]["rev"] and statuses == ["ok", "ok", "ok", "ok", "failed"],
          (journal and journal.get("rev"), reply and reply["result"]["rev"], statuses))

    t0 = time.perf_counter()
    r = run_with_timeout([PYTHON, os.path.join(HERE, "drawing.py"), out, model], capture_output=True, text=True, timeout=60)
    drawing_ms = round((time.perf_counter() - t0) * 1000)
    print(f"timing: drawing.py with {os.path.basename(PYTHON)} {drawing_ms} ms", flush=True)
    svg_file = os.path.join(out, "drawing.svg")
    pdf, png, cut = os.path.join(out, "drawing.pdf"), os.path.join(out, "drawing.png"), os.path.join(out, "cutlist.csv")
    rows = list(csv.DictReader(open(cut))) if os.path.exists(cut) else []
    check("File > Drawing: drawing.py on the outdir and the model writes valid drawing.pdf, drawing.png and cutlist.csv",
          r.returncode == 0 and valid_pdf(pdf) and png_dimensions(png) == EXPECTED_PNG
          and sorted(x["part"] for x in rows) == ["b1", "b2"],
          (r.returncode, r.stdout[-300:], r.stderr[-600:], png_dimensions(png), rows))
    svg = open(svg_file).read() if r.returncode == 0 else ""
    dims1 = svg_dims(svg_file) if r.returncode == 0 else []
    check("File > Drawing: the drawing shows the model's exact dimensions, ops and revision from the file's journal",
          dims1 == [400.0, 18.0, 300.0, 300.0]
          and f"4/5 ops ok, revision {journal and journal['rev']}" in svg and "FAILED pp9:" in svg
          and f"REVISION {journal and journal['rev']}" in svg
          and ">drawing_chain</text>" in svg and "SOURCE: drawing_chain.FCStd" in svg,
          (dims1, svg[-900:]))
    check("File > Drawing: the drawing includes per-part views and callouts matching the cut list",
          "PARTS (NTS)" in svg and ">#1</text>" in svg and ">#2</text>" in svg
          and "b1 (x1)" in svg and "b2 (x1)" in svg,
          svg[-1200:])

    dest = os.path.join(tmp, "user_dest")
    r_dest = run_with_timeout([PYTHON, os.path.join(HERE, "drawing.py"), out, model, dest],
                              capture_output=True, text=True, timeout=60)
    dest_pdf = os.path.join(dest, "drawing_chain_drawing.pdf")
    dest_csv = os.path.join(dest, "drawing_chain_cutlist.csv")
    check("File > Drawing: drawing.py with DESTDIR writes <model>_drawing.pdf and <model>_cutlist.csv there",
          r_dest.returncode == 0 and valid_pdf(dest_pdf)
          and os.path.exists(dest_csv)
          and sorted(x["part"] for x in csv.DictReader(open(dest_csv))) == ["b1", "b2"],
          (r_dest.returncode, r_dest.stdout[-300:], r_dest.stderr[-400:]))
    pdf1_bytes = open(dest_pdf, "rb").read() if os.path.exists(dest_pdf) else b""
    png1_bytes = open(png, "rb").read() if os.path.exists(png) else b""

    # Edit the model and export again with no legacy status.json: geometry, journal rev, dimensions, cut list and
    # rendered outputs must all reflect the edited model on disk before the sync reply arrives.
    ops2 = ops + [
        {"id": "r3", "type": "rect", "plane": {"origin": [100, 350, 0], "normal": [0, 0, 1]}, "size": [500, 150]},
        {"id": "pp3", "type": "new_board", "target": {"rect": "r3"}, "distance": 42, "body": "b3"},
    ]
    reply2 = w.ask({"cmd": "sync", "model": model, "outdir": out, "drawing": True,
                    "oplog": {"format": "oplog/0.1", "units": "mm", "ops": ops2}}, "sync")
    journal2 = read_journal(model)
    part_views2 = json.load(open(part_views_file)) if os.path.exists(part_views_file) else {}
    check("File > Drawing: editing and exporting again writes updated part_views and journal rev before reply",
          reply2 and reply2["ok"] and not os.path.exists(status_file)
          and set(part_views2) == {"b1", "b2", "b3"}
          and journal2 is not None and journal2["rev"] == reply2["result"]["rev"]
          and journal2["rev"] > journal["rev"]
          and [o["id"] for o in journal2["ops"]] == [o["id"] for o in ops2],
          (journal and journal.get("rev"), journal2 and journal2.get("rev"),
           reply2 and reply2["result"]["rev"], sorted(part_views2)))
    r2 = run_with_timeout([PYTHON, os.path.join(HERE, "drawing.py"), out, model, dest],
                          capture_output=True, text=True, timeout=60)
    dims2 = svg_dims(svg_file) if r2.returncode == 0 else []
    svg2 = open(svg_file).read() if r2.returncode == 0 else ""
    dest_rows2 = list(csv.DictReader(open(dest_csv))) if os.path.exists(dest_csv) else []
    pdf2_bytes = open(dest_pdf, "rb").read() if os.path.exists(dest_pdf) else b""
    png2_bytes = open(png, "rb").read() if os.path.exists(png) else b""
    check("File > Drawing: re-export after edit updates dimensions, journal rev, cut list, PDF and PNG",
          r2.returncode == 0 and dims2 == [600.0, 42.0, 500.0, 500.0]
          and f"6/7 ops ok, revision {journal2 and journal2['rev']}" in svg2
          and f"REVISION {journal2 and journal2['rev']}" in svg2
          and sorted(x["part"] for x in dest_rows2) == ["b1", "b2", "b3"]
          and valid_pdf(pdf) and valid_pdf(dest_pdf) and png_dimensions(png) == EXPECTED_PNG
          and pdf2_bytes != pdf1_bytes and png2_bytes != png1_bytes,
          (r2.returncode, dims2, [x["part"] for x in dest_rows2], r2.stderr[-400:]))

    # Missing renderer must remove stale PDF/PNG/DESTDIR outputs regardless of system Cairo availability.
    no_renderer = (
        "import runpy, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "sys.modules['cairosvg'] = None\n"
        "sys.modules['PySide6'] = None\n"
        "sys.argv = sys.argv[2:]\n"
        "runpy.run_path(sys.argv[0], run_name='__main__')\n"
    )
    r_norender = run_with_timeout([sys.executable, "-c", no_renderer, HERE,
                                   os.path.join(HERE, "drawing.py"), out, model, dest],
                                  capture_output=True, text=True, timeout=60)
    check("File > Drawing: missing renderer writes SVG/cutlist and removes stale PDF, PNG and DESTDIR outputs",
          r_norender.returncode == 0 and "no PDF:" in r_norender.stdout
          and os.path.exists(svg_file) and os.path.exists(cut)
          and not os.path.exists(pdf) and not os.path.exists(png)
          and not os.path.exists(dest_pdf) and not os.path.exists(dest_csv),
          (r_norender.returncode, r_norender.stdout[-300:], r_norender.stderr[-300:],
           [os.path.exists(p) for p in (pdf, png, dest_pdf, dest_csv)]))

    # Failed renderer must fail cleanly and leave no stale or partial PDF/PNG/DESTDIR outputs behind.
    for p, content in ((pdf, b"%PDF-stale"), (png, b"\x89PNG-stale"), (dest_pdf, b"%PDF-stale")):
        with open(p, "wb") as f:
            f.write(content)
    bad_renderer = (
        "import runpy, sys, types\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "sys.modules['cairosvg'] = None\n"
        "ps = types.ModuleType('PySide6')\n"
        "ps.QtCore = types.SimpleNamespace()\n"
        "ps.QtGui = types.SimpleNamespace(QGuiApplication=types.SimpleNamespace(instance=lambda: object()))\n"
        "ps.QtSvg = types.SimpleNamespace(QSvgRenderer=lambda _p: types.SimpleNamespace(isValid=lambda: False))\n"
        "sys.modules['PySide6'] = ps\n"
        "sys.argv = sys.argv[2:]\n"
        "runpy.run_path(sys.argv[0], run_name='__main__')\n"
    )
    r_failrender = run_with_timeout([sys.executable, "-c", bad_renderer, HERE,
                                     os.path.join(HERE, "drawing.py"), out, model, dest],
                                    capture_output=True, text=True, timeout=60)
    check("File > Drawing: failed renderer exits non-zero and leaves no stale PDF, PNG or DESTDIR outputs",
          r_failrender.returncode != 0 and "drawing render failed:" in r_failrender.stderr
          and not os.path.exists(pdf) and not os.path.exists(png)
          and not os.path.exists(dest_pdf) and not os.path.exists(dest_csv),
          (r_failrender.returncode, r_failrender.stderr[-300:],
           [os.path.exists(p) for p in (pdf, png, dest_pdf, dest_csv)]))

    # Re-plant stale outputs before missing-journal check to verify failure removes them too.
    for p, content in ((pdf, b"%PDF-stale"), (png, b"\x89PNG-stale")):
        with open(p, "wb") as f:
            f.write(content)
    missing = os.path.join(tmp, "never_saved.FCStd")
    r = run_with_timeout([PYTHON, os.path.join(HERE, "drawing.py"), out, missing], capture_output=True, text=True, timeout=60)
    check("File > Drawing: drawing.py on a model with no journal says so, fails, and clears stale outputs",
          r.returncode != 0 and "no Napkin journal in never_saved.FCStd" in r.stderr
          and not os.path.exists(pdf) and not os.path.exists(png),
          (r.returncode, r.stderr[-300:], os.path.exists(pdf), os.path.exists(png)))
    # The ordinary sync carries the source of each copied op through the same journal writer as Drawing.
    original = first + [{"id": "m1", "type": "move", "targets": ["b1"], "vector": [5, 0, 0]}]
    tree, _ = record_sync(empty_tree(), [], [], 0, original)
    cut_path = first + [{"id": "cut", "type": "push_pull"}]
    tree, _ = record_sync(tree, original, [True] * len(original), len(first), cut_path)
    copied = dict(original[-1], id="m2", history_apply={"from": "m1", "batch": "m2"})
    tree, _ = record_sync(tree, cut_path, [True] * len(cut_path), len(cut_path), cut_path + [copied])
    check("record_sync keeps the source branch and records a replayed move after the cut",
          tree["path"][-2:] == ["cut", "m2"] and tree["from"] == {"m2": "m1"}
          and any(node["id"] == "m1" and node["op"] == original[-1] for node in tree["branches"]), tree)
    w.ask({"cmd": "bye"}, "bye")
    w.drop()
finally:
    worker.stop()
sys.exit(checks.done())
