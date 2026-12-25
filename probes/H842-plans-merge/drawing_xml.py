"""Does FreeCAD rewrite the Plans page's objects when it saves a board edit? Builds a two-board model with a Plans
page through the worker, lets real FreeCAD lengthen a board (and, second, also move a view), and prints which
TechDraw objects' saved XML differs from Napkin's save. Run from the worktree:
  python3 probes/H842-plans-merge/drawing_xml.py"""
import os, shutil, sys, tempfile, zipfile, xml.etree.ElementTree as ET
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "worker"))
from test_link import Window, board_ops, fresh_model, start_worker, sync
from test_both_changed import _fc_run, _second_board


def drawing_xml(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("Document.xml"))
    kinds = {o.get("name"): o.get("type") for o in root.findall("./Objects/Object")}
    return {o.get("name"): ET.canonicalize(ET.tostring(o, encoding="unicode"), strip_text=True)
            for o in root.findall("./ObjectData/Object") if kinds[o.get("name")].startswith("TechDraw::")}


tmp = tempfile.mkdtemp(prefix="h842-")
worker = start_worker(tmp)
try:
    w = Window(worker.port)
    m = fresh_model(tmp, "plans")
    w.ask({"cmd": "open", "model": m, "fresh": True}, "open")
    sync(w, m, board_ops(200) + _second_board(dx=400), outdir=m + "-out")
    w.ask({"cmd": "export_plans", "model": m, "outdir": m + "-out"}, "export_plans")
    w.ask({"cmd": "flush", "model": m}, "flush")
    w.close()
    mine = drawing_xml(m)
    pad = ("b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == 'b2'][0]\n"
           "[o for o in b.Group if o.TypeId == 'PartDesign::Pad'][0].Length = 35\n")
    for name, code in [("board only", pad),
                       ("board and a view moved", pad + "[o for o in doc.Objects if o.TypeId == 'TechDraw::DrawViewPart'][0].X = 77\n")]:
        fc = m + ".fc.FCStd"
        shutil.copy2(m, fc)
        _fc_run(fc, code)
        theirs = drawing_xml(fc)
        for n in sorted(set(mine) | set(theirs)):
            if mine.get(n) != theirs.get(n) and n == "Plans":
                import difflib
                print("\n".join(l for l in difflib.unified_diff(mine[n].replace("><", ">\n<").splitlines(),
                      theirs[n].replace("><", ">\n<").splitlines(), lineterm="", n=0) if l[:1] in "+-")[:1500])
        print(f"{name}: {len(mine)} objects; differ: {sorted(n for n in set(mine) | set(theirs) if mine.get(n) != theirs.get(n))}")
finally:
    worker.stop()
    shutil.rmtree(tmp, ignore_errors=True)
