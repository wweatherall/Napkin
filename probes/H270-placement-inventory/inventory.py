"""H270 placement inventory: build a board each way Napkin makes one, starting at (1000, 1000) and moving by
(-1180, 0, 0) as in William's `Array example.FCStd`, then print every placement-bearing property FreeCAD keeps
on the chain from drawn shape to solid, and where the solid really is (its world bounding-box corner).
Run: PROBE_REPO=<checkout> freecadcmd inventory.py   (CASES=rect,move picks some; default all)."""
import os
import sys

sys.path.insert(0, os.environ["PROBE_REPO"] + "/worker")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401
from session import Session
import dump as D

G = {"normal": [0, 0, 1], "origin": [1000, 1000, 0]}
RECT = [{"id": "r1", "type": "rect", "plane": G, "size": [300, 200]},
        {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}]
MOVE = [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [-1180, 0, 0]}]
CASES = {
    "rect": RECT,
    "circle": [{"id": "c1", "type": "circle", "plane": G, "radius": 100},
               {"id": "p1", "type": "new_board", "target": {"rect": "c1"}, "distance": 18, "body": "b1"}],
    "polygon": [{"id": "g1", "type": "polygon", "plane": G, "radius": 100, "sides": 6},
                {"id": "p1", "type": "new_board", "target": {"rect": "g1"}, "distance": 18, "body": "b1"}],
    "on_face": RECT + [
        {"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [1050, 1050, 18]}},
         "size": [100, 50]},
        {"id": "p2", "type": "new_board", "target": {"rect": "r2"}, "distance": 30, "body": "b2"},
        {"id": "r3", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [1200, 1100, 18]}},
         "size": [40, 40]},
        {"id": "p3", "type": "push_pull", "target": {"rect": "r3"}, "distance": -10}],
    "move": RECT + MOVE,
    "copy": RECT + MOVE + [{"id": "cp1", "type": "move", "targets": ["b1"], "vector": [0, 500, 0], "copy": True,
                             "new_ids": ["b2"]}],
    "array3": RECT + MOVE + [{"id": "ar1", "type": "move", "targets": ["b1"], "vector": [400, 0, 0], "copy": True,
                               "count": 3, "new_ids": ["b2", "b3", "b4"]}],
    "mirror": RECT + MOVE + [{"id": "m1", "type": "mirror", "targets": ["b1"],
                               "plane": {"point": [0, 0, 0], "normal": [1, 0, 0]}, "new_ids": ["b2"], "group": "g1"}],
    "fit": RECT + MOVE + [
        {"id": "r9", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [-150, 1000, 200]}, "size": [300, 200]},
        {"id": "p9", "type": "new_board", "target": {"rect": "r9"}, "distance": 18, "body": "top"},
        {"id": "f1", "type": "fit", "body": "b1", "target_body": "top", "axis": 2,
         "face": {"normal": [0, 0, -1], "point": [-150, 1000, 200]}, "fit_mode": 0}],
    "assembly": RECT + MOVE + [
        {"id": "r8", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [1000, 1400, 0]}, "size": [300, 200]},
        {"id": "p8", "type": "new_board", "target": {"rect": "r8"}, "distance": 18, "body": "b8"},
        {"id": "as1", "type": "make_assembly", "targets": ["b1", "b8"], "new_id": "a1"},
        {"id": "mv9", "type": "move", "targets": ["a1"], "vector": [0, 0, 100]}],
    # H273: the other ways of making a board (A47)
    "line": [dict(id="l%d" % i, type="line", plane={"origin": a, "normal": [0, 0, 1]}, end=b,
                  **({"outline": [[1000, 1000, 0], [1300, 1000, 0], [1000, 1200, 0]]} if i == 2 else {}))
             for i, (a, b) in enumerate([([1000, 1000, 0], [1300, 1000, 0]), ([1300, 1000, 0], [1000, 1200, 0]),
                                         ([1000, 1200, 0], [1000, 1000, 0])])]
            + [{"id": "p1", "type": "new_board", "target": {"rect": "l2"}, "distance": 18, "body": "b1"}],
    "region": [{"id": "p1", "type": "new_board", "body": "b1", "distance": 18, "target": {"region": {
        "outline": [[1000, 1000, 0], [1300, 1000, 0], [1300, 1200, 0], [1000, 1200, 0]], "holes": [],
        "normal": [0, 0, 1]}}}],
    "face_pull": RECT + [{"id": "p2", "type": "new_board", "body": "b2", "distance": 30,
                          "target": {"face": {"body": "b1", "normal": [0, 0, 1], "point": [1100, 1100, 18]}}}],
    "wall": [{"id": "r1", "type": "rect", "plane": {"normal": [1, 0, 0], "origin": [0, 1000, 100]}, "size": [300, 200]},
             {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}],
    "tilted": [{"id": "r1", "type": "rect", "plane": {"normal": [0.5, 0, 0.8660254], "origin": [1000, 1000, 0]},
                "size": [300, 200]},
               {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}],
}
SKIP = ("App::Origin", "App::Line", "App::Plane", "App::Point")


def run(name, ops):
    s = Session(None)
    s.sync(ops)
    bad = [(e["id"], e.get("error")) for e in s.status() if e["status"] != "ok"]
    print(f"=== {name}: {len(ops)} ops" + (f"  FAILED {bad}" if bad else ""))
    for o in s.doc.Objects:
        if o.TypeId in SKIP:
            continue
        parent = o.getParentGeoFeatureGroup()
        groups = [g.Name for g in o.InList if g.TypeId == "App::DocumentObjectGroup"]
        print(f"  {o.Name} [{o.TypeId}] label={o.Label!r} in={parent.Name if parent else (groups or '-')}"
              f" role={getattr(o, 'SSRole', '')!r}")
        exprs = dict((p.lstrip('.'), e) for p, e in getattr(o, "ExpressionEngine", []))
        for p in D.MOVERS:
            if p in o.PropertiesList:
                v = getattr(o, p)
                if p == "Base" and not isinstance(v, D.App.Vector):
                    continue
                if v in (None, "", []) or (p == "MapMode" and v == "Deactivated"):
                    continue
                mode = ",".join(o.getEditorMode(p)) or "shown"
                print(f"      {p} = {D.fmt(v)}   [panel: {mode}]")
        for p in o.PropertiesList:
            if p.startswith("SS") and isinstance(getattr(o, p), (D.App.Vector, D.App.Placement)):
                print(f"      {p} = {D.fmt(getattr(o, p))}   [Napkin's own]")
        for p, e in exprs.items():
            print(f"      expr {p} = {e}")
    for bid, obj in sorted(s.model.bodies().items()):
        bb = s.model.world_shape(obj).BoundBox
        print(f"  board {bid}: {obj.Name} world box min ({bb.XMin:g}, {bb.YMin:g}, {bb.ZMin:g}) "
              f"max ({bb.XMax:g}, {bb.YMax:g}, {bb.ZMax:g})")
    s.close()


want = [c for c in os.environ.get("CASES", "").split(",") if c] or list(CASES)
for c in want:
    run(c, CASES[c])
