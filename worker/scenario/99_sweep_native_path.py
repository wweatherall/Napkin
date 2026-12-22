"""H736 (T515): a sweep along path drawings that miss each other by less than TOL is native FreeCAD: plain FreeCAD,
without Napkin's modules, follows an edit to the path."""
import os
import subprocess
import tempfile

from session import Session

requires = ()

FREECADCMD = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
# The arc starts 0.0001 past the first line's end, and the last line 0.0002 off the arc's plane.
OPS = [
    {"id": "sn_r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [20, 20]},
    {"id": "sn_l1", "type": "line", "plane": {"origin": [10, 10, 0], "normal": [0, 1, 0]}, "end": [10, 10, 50]},
    {"id": "sn_a", "type": "arc", "plane": {"origin": [10, 10, 50.0001], "normal": [0, 1, 0]},
     "mid": [27.5735931288, 10, 92.4265064], "end": [70, 10, 110.0001]},
    {"id": "sn_l2", "type": "line", "plane": {"origin": [70, 10.0002, 110.0001], "normal": [0, 0, 1]},
     "end": [120, 10.0002, 110.0001]},
    {"id": "sn_sw", "type": "sweep", "profile": {"rect": "sn_r"}, "path": ["sn_l1", "sn_a", "sn_l2"], "body": "b_sn"},
]
PLAIN = """import FreeCAD as App
doc = App.openDocument({path!r})
pipe = next(o for o in doc.Objects if o.TypeId == "PartDesign::AdditivePipe")
before = pipe.Shape.Volume
line = next(o for o in doc.Objects if o.Label == "sn_l2")
line.delConstraint(0)
line.moveGeometry(0, 2, App.Vector(80, 0, 0), 0)
doc.recompute()
bad = [o.Label for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
scripted = [o.Label for o in doc.Objects if "Proxy" in o.PropertiesList]
print("SN_PLAIN", round(before), round(pipe.Shape.Volume), len(pipe.Shape.Solids), bad, scripted, flush=True)
"""


def run(ctx):
    tmp = tempfile.mkdtemp(prefix="sweep-native-", dir=ctx.TESTDIR)
    path = os.path.join(tmp, "sweep.FCStd")
    with ctx.not_checking():
        s = Session(path, fresh=True)
        s.sync(OPS[:-1])
        drawn = {i: tuple(s.model.drawing(i).Placement.Base) for i in ("sn_a", "sn_l2")}
        s.sync(OPS)
        ctx.check("sweep over a gapped path is built", s.status()[-1]["status"] == "ok" and "b_sn" in s.model.bodies(),
                  s.status()[-1])
        s.sync(OPS[:-1])
        undone = {i: tuple(s.model.drawing(i).Placement.Base) for i in drawn}
        ctx.check("undoing the sweep puts its path drawings back exactly", undone == drawn, (drawn, undone))
        s.sync(OPS)
        s.save()
        s.close()

        script = os.path.join(tmp, "plain.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(PLAIN.format(path=path))
        proc = subprocess.run([FREECADCMD, "-u", os.path.join(tmp, "u.cfg"), "-s", os.path.join(tmp, "s.cfg"), script],
                              cwd=tmp, capture_output=True, text=True, timeout=60)
        line = next((ln for ln in proc.stdout.splitlines() if ln.startswith("SN_PLAIN ")), "")
        parts = line.split(" ", 4)
        ctx.check("plain FreeCAD: the sweep follows its moved path edge, no errors, no scripted objects (G02)",
                  len(parts) == 5 and int(parts[2]) > int(parts[1]) + 10000 and parts[3] == "1" and parts[4] == "[] []",
                  (proc.returncode, line, proc.stdout[-600:], proc.stderr[-300:]))
