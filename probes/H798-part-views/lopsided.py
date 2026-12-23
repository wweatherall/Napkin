"""H798: the lopsided board's part sheet, by numbers and as a picture. OUT=<folder> freecadcmd probes/H798-part-views/lopsided.py
650 x 100 x 40: a groove in the top edge 6 to 14 from the back face, a mortise in the bottom edge 100 to 160 from the
left end and 24 to 32 from the back face, a tenon on the right end 20 to 50 from the bottom edge and 10 to 25 from the back face."""
import json
import os
import re
import subprocess
import sys
from contextlib import closing

REPO = os.path.abspath(os.environ.get("REPO") or ".")
sys.path.insert(0, os.path.join(REPO, "worker"))
from session import Session  # noqa: E402

out = os.path.abspath(os.environ["OUT"])
os.makedirs(out, exist_ok=True)
on = lambda n, p: {"on": {"body": "lop", "normal": n, "point": p}}
ops = [
    dict(id="r1", type="rect", plane={"origin": [30, 40, 5], "normal": [0, 0, 1]}, size=[600, 100]),
    dict(id="p1", type="new_board", target={"rect": "r1"}, distance=40, body="lop"),
    dict(id="r2", type="rect", plane=on([1, 0, 0], [630, 60, 15]), size=[30, 15]),
    dict(id="p2", type="push_pull", target={"rect": "r2"}, distance=50),
    dict(id="r3", type="rect", plane=on([0, 1, 0], [630, 140, 11]), size=[600, 8]),
    dict(id="p3", type="push_pull", target={"rect": "r3"}, distance=-10),
    dict(id="r4", type="rect", plane=on([0, -1, 0], [130, 40, 29]), size=[60, 8]),
    dict(id="p4", type="push_pull", target={"rect": "r4"}, distance=-25),
]
model = os.path.join(out, "Lopsided.FCStd")
with closing(Session(model, fresh=True)) as s:
    print(s.sync(ops))
    s.save()
    s.export(out)
    s.write_views(out)
pv = json.load(open(os.path.join(out, "part_views.json")))["lop"]
print(pv["size"])
for j in pv["joints"]:
    print(j)
for v in ("front", "top", "end", "iso"):
    print(v, re.sub(r"\s+", " ", pv[v]) if os.environ.get("RAW") else len(pv[v]))
py = os.path.join(os.path.dirname(sys.executable), "python")
if not os.path.isfile(py):
    py = "/Applications/FreeCAD.app/Contents/Resources/bin/python"
r = subprocess.run([py, os.path.join(REPO, "worker", "drawing.py"), out, model, "--paper=letter", "--sheets-dir=" + out],
                   capture_output=True, text=True)
print(r.stdout, r.stderr, flush=True)
