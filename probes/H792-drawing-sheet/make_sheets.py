"""H792: draw a model's sheets to a folder, the way File > Drawing does.
  MODEL=<file.FCStd> OUT=<folder> [PAPER=letter] freecadcmd probes/H792-drawing-sheet/make_sheets.py"""
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import closing

REPO = os.path.abspath(os.environ.get("REPO") or ".")
sys.path.insert(0, os.path.join(REPO, "worker"))
from session import Session  # noqa: E402

out = os.path.abspath(os.environ["OUT"])
tmp = tempfile.mkdtemp(prefix="h792-")
model = os.path.join(tmp, os.path.basename(os.environ["MODEL"]))
shutil.copy2(os.environ["MODEL"], model)
with closing(Session(model)) as s:
    s.export(tmp)
    s.write_views(tmp)
py = os.path.join(os.path.dirname(sys.executable), "python")
if not os.path.isfile(py):
    py = "/Applications/FreeCAD.app/Contents/Resources/bin/python"
r = subprocess.run([py, os.path.join(REPO, "worker", "drawing.py"), tmp, model,
                    "--paper=" + os.environ.get("PAPER", "letter"), "--sheets-dir=" + out],
                   capture_output=True, text=True)
print(r.stdout, r.stderr)
