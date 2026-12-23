"""H784: Trim as a step in the board's own Body (PartDesign::Boolean), its cutter read by an App::Link or a SubShapeBinder.
Run: probes/H784-trim-steps/run.sh structure.py link binder mutual   Each case is one freecadcmd."""
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(os.environ.get("NAPKIN_ROOT") or Path(__file__).resolve().parents[2])
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))
names = os.environ.pop("CASES", "").split()
os.environ["CASES"] = "none"
src = (Path(__file__).resolve().parent / "repro.py").read_text().split("CASES = {")[0]
exec(compile(src, "repro.py", "exec"))          # its helpers, without running its cases
from common import add_props
from naming import set_label


def step(s, cutter, board, how, at=None):
    """One Trim step in `board`: the cutter `at` a feature of its history (None: as it is now)."""
    m, doc = s.model, s.doc
    source = at or cutter
    if how == "link":
        tool = doc.addObject("App::Link", "TrimCutter")
        tool.LinkedObject = source
        tool.Placement = board.Placement.inverse().multiply(cutter.Placement)
    else:
        tool = doc.addObject("PartDesign::SubShapeBinder", "TrimCutter")
        tool.Support = [(source, "")]
    add_props(tool, SSRole="solid-support")
    tool.Label = f"{cutter.Label} (cutter)"
    cut = board.newObject("PartDesign::Boolean", "Trim")
    cut.setObjects([tool])
    cut.Type = 1
    cut.Refine = True
    set_label(cut, f"Trim by {cutter.Label}")
    m.set_tip(board, cut)
    return tool, cut


def tree(doc, body, depth=1):
    for f in body.Group:
        print("   " * depth + f"{f.Label}  [{f.TypeId.split('::')[-1]}]" + ("  <- Tip" if f is body.Tip else ""))
        for g in getattr(f, "Group", ()):
            print("   " * (depth + 1) + f"{g.Label}  [{g.TypeId.split('::')[-1]}]")


def door(upto=133):
    ops = ops_of("raised-panel-door")
    n = {k: board(ops, k) for k in ("b1", "b2", "b3", "b4", "b5", "b6", "b7")}
    s = Session("")
    s.sync(ops[:upto])
    return s, n


def measured(s, n, title):
    m = measure(s, n)
    print(f"-- {title}")
    print("  stiles", {k: round(m[k][2], 3) for k in ("b1", "b2")}, "rails x", {k: m[k][1][:2] for k in ("b3", "b4", "b5")},
          "ties", {k: len(s._collect_ties().get(n[k], [])) for k in ("b3", "b4", "b5")}, "overlaps", overlaps(m) or "none")


def whole_door(how):
    s, n = door()
    b = s.model.body
    tools = []
    t = time.time()
    for cutter, board_ in [("b3", "b1"), ("b4", "b1"), ("b5", "b1"), ("b3", "b2"), ("b4", "b2"), ("b5", "b2"),
                           ("b7", "b3"), ("b7", "b4"), ("b6", "b4"), ("b6", "b5")]:
        tools.append((step(s, b(n[cutter]), b(n[board_]), how)[0], cutter, board_))
    s.doc.recompute()
    print(f"  ten trims {time.time() - t:.2f} s")
    measured(s, n, "trimmed")
    print("  graph:", cycle(s))
    import plane_fit
    t = time.time()
    right = b(n["b2"])
    pose = right.Placement
    pose.Base.x += 50.8
    right.Placement = pose
    s.doc.recompute()
    measured(s, n, "right stile moved 2 in, FreeCAD's recompute alone")
    plane_fit.refresh_board_ties(s.model)
    if how == "link":
        for tool, cutter, board_ in tools:
            tool.Placement = b(n[board_]).Placement.inverse().multiply(b(n[cutter]).Placement)
    s.doc.recompute()
    measured(s, n, f"after Napkin's ties ({time.time() - t:.2f} s)")
    print("  the right stile in FreeCAD's tree:")
    tree(s.doc, right)
    print("  the middle rail:")
    tree(s.doc, b(n["b4"]))
    path = os.path.join(tempfile.mkdtemp(), "x.FCStd")
    s.doc.saveCopy(path)
    d = App.openDocument(path, True)
    before = {o.Name: round(o.Shape.Volume, 3) for o in d.findObjects(Type="PartDesign::Body")}
    d.recompute(None, True)
    after = {o.Name: round(o.Shape.Volume, 3) for o in d.findObjects(Type="PartDesign::Body")}
    print("  reopened, forced recompute: same volumes", before == after, "invalid", [o.Name for o in d.Objects if not o.isValid()])
    App.closeDocument(d.Name)


def case_link():
    """The cutter through an App::Link, its place kept by Napkin (as today's TrimCutter)."""
    whole_door("link")


def case_binder():
    """The cutter through a PartDesign::SubShapeBinder, its place worked out by FreeCAD."""
    whole_door("binder")


def case_mutual():
    """The rail cuts the stile, then the stile cuts the rail: the second reads the stile before its own trim."""
    for how in ("link", "binder"):
        for early in (False, True):
            s, n = door(41)
            rail, stile = s.model.body(n["b3"]), s.model.body(n["b2"])
            if stile.TypeId != "PartDesign::Body":
                rail, stile = s.model.body(n["b3"]), s.model.body(n["b1"])
            before = stile.Tip
            step(s, rail, stile, how)
            s.doc.recompute()
            try:
                step(s, stile, rail, how, at=before if early else None)
                s.doc.recompute()
                print(f"  {how}, reads the stile {'before its trim' if early else 'as it is now'}:", cycle(s))
            except Exception as e:
                print(f"  {how}, early={early}: raised {e}")
            s.close()


for name in names:
    fn = globals()["case_" + name]
    print(f"\n===== {name}: {fn.__doc__}")
    try:
        fn()
    except Exception:
        traceback.print_exc()
print("END", flush=True)
sys.stdout.flush()
os._exit(0)
