"""H856: what William's door is made of: boards, copies, rows, mirrors, ties, drawings (run from worker/)."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
import test_load  # noqa
from session import Session
from board_kinds import BoardRef
from scale_base import scaled_chain, sketch_of
from common import exact_box
door = json.loads((Path(os.getcwd()).parent / "tests/door/william-five-panel-door.json").read_text())
ops = [s["op"] for s in door["steps"]]
from collections import Counter
print(Counter(o["type"] for o in ops))
s = Session(""); s.units = door.get("units"); s.sync(ops)
print("failed", [e for e in s.status() if e["status"] != "ok"])
m = s.model
r3 = lambda v: tuple(round(x, 2) for x in v)
def box(sh):
    b = exact_box(sh); return r3((b.XMin, b.YMin, b.ZMin)), r3((b.XMax, b.YMax, b.ZMax))
seen = set()
for bid, obj in sorted(m.bodies().items()):
    ref = BoardRef(m, obj)
    dfn, fr = ref.definition_frame()
    home = m.assembly_of(obj)
    print("\nBOARD", bid[:4], obj.Label, ref.kind, obj.TypeId if hasattr(obj, "TypeId") else type(obj).__name__, "def", dfn.Name, dfn.TypeId, "home", home and (home.Name, home.TypeId, getattr(home, "SSKind", "")))
    print("   world", box(m.world_shape(obj)), "x", r3(fr.dir(__import__("FreeCAD").Vector(1,0,0))), "y", r3(fr.dir(__import__("FreeCAD").Vector(0,1,0))))
    if dfn.Name in seen: continue
    seen.add(dfn.Name)
    print("   SSTies", getattr(obj, "SSTies", None), "expr", dfn.ExpressionEngine)
    for f in scaled_chain(dfn):
        sk = sketch_of(f)
        print("   -", f.Name, f.TypeId, f.Label, "L", getattr(f, "Length", None), "tied", getattr(f, "SSTiedBoard", None), getattr(f, "SSTiedFace", None),
              "stock", getattr(f, "SSStock", None), "target", getattr(f, "SSTargetId", None), "paused", getattr(f, "SSFitPaused", None), f.ExpressionEngine)
        if sk is not None:
            b = box(sk.Shape) if not sk.Shape.isNull() else None
            print("       sk", sk.Name, sk.TypeId, b, "n", r3(sk.Placement.Rotation.multVec(__import__("FreeCAD").Vector(0,0,1))), getattr(sk, "MapMode", None), sk.ExpressionEngine)
print("\nOBJECTS")
for o in m.doc.Objects:
    if getattr(o, "SSRole", "") in ("array", "source", "component", "mirror-input", "mirror-placed-source", "pattern-host", "assembly") or o.TypeId in ("Part::Mirroring", "App::Link", "Part::Compound", "PartDesign::LinearPattern", "App::Part", "App::DocumentObjectGroup") or "Array" in o.Name:
        print(o.Name, o.TypeId, o.Label, {p: str(getattr(o, p))[:300] for p in o.PropertiesList if p.startswith("SS") or p in ("Base", "Normal", "Source", "LinkedObject", "Group", "Links", "IntervalX", "NumberX", "Placement", "Offset", "Length", "Direction", "Occurrences", "Spacings", "Mode", "Originals")}, o.ExpressionEngine)
s.close()
