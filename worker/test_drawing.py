# runner: python3 (it starts freecadcmd itself)
"""File > Drawing end to end (T199, H249): a sync with drawing:true writes views.json and saves the model before
its reply, then drawing.py runs on the outdir and the model the way main.gd runs it (FreeCAD's own python) and
reads the ops from the file's journal.
  python3 worker/test_drawing.py   (TESTDIR=<folder> for its files; FREECAD=<freecadcmd> to override)"""
import csv
import json
import os
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_link import FC, Checks, Window, board_ops, fresh_model, run_with_timeout, start_worker, sync
from journal_file import empty_tree, record_sync, read_journal

tmp = os.path.abspath(os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-drawing-"))
os.makedirs(tmp, exist_ok=True)
checks = Checks("DRAWING")
check = checks.check

# main.gd runs drawing.py with the python beside freecadcmd when there is one, else python3
PYTHON = os.path.join(os.path.dirname(FC), "python")
if not os.path.exists(PYTHON):
    PYTHON = "python3"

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
    reply = w.ask({"cmd": "sync", "model": model, "outdir": out, "drawing": True,
                   "oplog": {"format": "oplog/0.1", "units": "mm", "ops": ops}}, "sync")
    views_at_reply = json.load(open(views)) if os.path.exists(views) else {}
    part_views_at_reply = json.load(open(part_views_file)) if os.path.exists(part_views_file) else {}
    journal = read_journal(model)
    doc_xml = zipfile.ZipFile(model).read("Document.xml").decode()
    statuses = [o["status"] for o in (reply or {}).get("result", {}).get("ops", [])]
    check("File > Drawing: a sync with drawing:true writes views.json and part_views.json before its reply",
          reply and reply["ok"] and set(views_at_reply) == {"Front", "Top", "Right", "Iso"}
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
    pdf, cut = os.path.join(out, "drawing.pdf"), os.path.join(out, "cutlist.csv")
    rows = list(csv.DictReader(open(cut))) if os.path.exists(cut) else []
    check("File > Drawing: drawing.py on the outdir and the model writes drawing.pdf and cutlist.csv",
          r.returncode == 0 and os.path.exists(pdf) and open(pdf, "rb").read(5) == b"%PDF-"
          and sorted(x["part"] for x in rows) == ["b1", "b2"],
          (r.returncode, r.stdout[-300:], r.stderr[-600:], rows))
    svg = open(os.path.join(out, "drawing.svg")).read() if r.returncode == 0 else ""
    check("File > Drawing: the drawing lists the model's ops and how many succeeded, from the file's journal",
          f"4/5 ops ok, revision {journal and journal['rev']}" in svg and "FAILED pp9:" in svg
          and ">drawing_chain</text>" in svg and "SOURCE: drawing_chain.FCStd" in svg,
          svg[-900:])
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
          r_dest.returncode == 0 and os.path.exists(dest_pdf) and open(dest_pdf, "rb").read(5) == b"%PDF-"
          and os.path.exists(dest_csv)
          and sorted(x["part"] for x in csv.DictReader(open(dest_csv))) == ["b1", "b2"],
          (r_dest.returncode, r_dest.stdout[-300:], r_dest.stderr[-400:]))

    missing = os.path.join(tmp, "never_saved.FCStd")
    r = run_with_timeout([PYTHON, os.path.join(HERE, "drawing.py"), out, missing], capture_output=True, text=True, timeout=60)
    check("File > Drawing: drawing.py on a model with no journal says so and fails",
          r.returncode != 0 and "no Napkin journal in never_saved.FCStd" in r.stderr, (r.returncode, r.stderr[-300:]))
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
