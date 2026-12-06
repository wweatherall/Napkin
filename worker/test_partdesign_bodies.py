"""H316: PartDesign Bodies, placed sketches, Pads/Pockets, 48-hole run, A53 pull modes, property editing, and old-file converter."""
import hashlib
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401
import FreeCAD as App
import Part

from model import Model
from object_properties import inspect
from session import Session, sha256
import update_old_files as uof

ROOT = Path(__file__).resolve().parent.parent
passed = 0
failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}  {detail}")


def main():
    tmp = tempfile.mkdtemp(prefix="napkin-h316-")
    try:
        # 1. New board, pushed pocket, default pull (two Pads in one Body), and 48-hole run (one Pocket)
        p1 = os.path.join(tmp, "pd_basics.FCStd")
        s = Session(p1, fresh=True)
        ops = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [1200, 600]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
            # Pushed blind pocket
            {"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [10, 10, 18]}},
             "size": [40, 40]},
            {"id": "p2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -6},
            # Default pull (A53): adds a second Pad to b1's Body
            {"id": "r3", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [10, 500, 18]}},
             "size": [40, 40]},
            {"id": "p3", "type": "push_pull", "target": {"rect": "r3"}, "distance": 12},
        ]
        # 48-hole run (8 x 6 grid of Ø24 mm through-holes)
        coords = [(70 + 140 * i, 65 + 92 * j) for j in range(6) for i in range(8)]
        for idx, (x, y) in enumerate(coords):
            ops.append({"id": f"c_{idx}", "type": "circle",
                        "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [x, y, 18]}}, "radius": 12})
            ops.append({"id": f"h_{idx}", "type": "push_pull", "target": {"rect": f"c_{idx}"},
                        "distance": -18, "through": True})
        s.sync(ops)
        check("all basic + 48-hole ops accepted", all(st["status"] == "ok" for st in s.status()),
              [st for st in s.status() if st["status"] != "ok"][:3])
        b1 = s.model.body("b1")
        check("board is PartDesign::Body with AllowCompound=False",
              b1.TypeId == "PartDesign::Body" and b1.AllowCompound is False and b1.Label == "Board 1",
              (b1.TypeId, b1.AllowCompound, b1.Label))
        pads = [o for o in b1.Group if o.TypeId == "PartDesign::Pad"]
        pockets = [o for o in b1.Group if o.TypeId == "PartDesign::Pocket"]
        sketches = [o for o in b1.Group if o.TypeId == "Sketcher::SketchObject"]
        check("two Pads in one Body (stock + default pull)",
              len(pads) == 2 and all(p.Label == "Push" for p in pads), [(p.Name, p.Label) for p in pads])
        check("two Pockets total: blind Cut + one 48-hole Hole run",
              len(pockets) == 2 and pockets[0].Label == "Cut" and pockets[1].Label == "Hole run",
              [(p.Name, p.Label) for p in pockets])
        check("base sketch has readable label 'Board 1 sketch'",
              any(sk.Label == "Board 1 sketch" for sk in sketches), [sk.Label for sk in sketches])
        check("48-hole run has 48 circles in one sketch",
              len(pockets[1].Profile[0].Geometry) == 48, len(pockets[1].Profile[0].Geometry))
        expected_vol = 1200 * 600 * 18 - 40 * 40 * 6 + 40 * 40 * 12 - 48 * math.pi * (12 ** 2) * 18
        actual_vol = s.model.world_shape(b1).Volume
        check("volume matches exact geometry", abs(actual_vol - expected_vol) < 0.5, (actual_vol, expected_vol))

        # Undo 48th hole -> 47 holes
        s.sync(ops[:-2])
        vol_47 = s.model.world_shape(s.model.body("b1")).Volume
        check("undo 48th hole restores 47 holes",
              abs(vol_47 - (expected_vol + math.pi * (12 ** 2) * 18)) < 0.5, vol_47)
        s.sync(ops)
        s.save()
        s.close()

        # Reopen in FreeCAD 1.1.4 and verify labels and volume survive
        s2 = Session(p1)
        b1_re = s2.model.body("b1")
        pockets_re = [o for o in b1_re.Group if o.TypeId == "PartDesign::Pocket"]
        pads_re = [o for o in b1_re.Group if o.TypeId == "PartDesign::Pad"]
        check("save/reopen preserves PartDesign Body, labels, and volume",
              b1_re.TypeId == "PartDesign::Body" and b1_re.Label == "Board 1"
              and len(pads_re) == 2 and len(pockets_re) == 2 and pockets_re[1].Label == "Hole run"
              and abs(s2.model.world_shape(b1_re).Volume - expected_vol) < 0.5,
              (b1_re.Label, [p.Label for p in pads_re], [p.Label for p in pockets_re]))
        s2.close()

        # 2. A53 ⌥ mode: separate Body, both in one App::Part component
        p2 = os.path.join(tmp, "pd_option_component.FCStd")
        s = Session(p2, fresh=True)
        opt_ops = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [200, 100]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
            {"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [50, 25, 20]}},
             "size": [60, 40]},
            {"id": "p2", "type": "new_board", "target": {"rect": "r2"}, "distance": 15, "body": "b2", "group": "a1"},
        ]
        s.sync(opt_ops)
        comp = s.model.assemblies().get("a1")
        check("⌥ pull creates App::Part component holding two PartDesign Bodies",
              comp is not None and comp.TypeId == "App::Part"
              and s.model.body("b1") in comp.Group and s.model.body("b2") in comp.Group
              and s.model.body("b1").TypeId == "PartDesign::Body" and s.model.body("b2").TypeId == "PartDesign::Body",
              (getattr(comp, "TypeId", None), [o.Name for o in getattr(comp, "Group", [])]))
        s.save()
        s.close()
        s = Session(p2)
        check("⌥ pull component survives save/reopen with exact volumes",
              abs(s.model.world_shape(s.model.body("b1")).Volume - 200 * 100 * 20) < 0.1
              and abs(s.model.world_shape(s.model.body("b2")).Volume - 60 * 40 * 15) < 0.1)
        s.close()

        # 3. Native property editing drives sketch constraints and Pad/Pocket lengths
        s = Session(None)
        prop_ops = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 50]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
            {"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [10, 10, 20]}},
             "size": [20, 20]},
            {"id": "p2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -5},
        ]
        s.sync(prop_ops)
        info = inspect(s.model, "b1")
        vals = {f["key"]: f for sec in info["summary"]["values"] for f in sec["fields"]}
        check("inspect exposes editable sketch Length/Width, Pad Length, Pocket Depth",
              all(k in vals and vals[k]["edit"] is not None for k in ("shape.length", "shape.width", "pull.length", "feature1.depth")),
              list(vals))
        edit_ops = prop_ops + [
            {"id": "e1", "type": "property_edit", "body": "b1", "object": vals["shape.length"]["edit"]["object"],
             "property": "Constraints.Length", "value": "150mm", "mode": "value"},
            {"id": "e2", "type": "property_edit", "body": "b1", "object": vals["pull.length"]["edit"]["object"],
             "property": "Length", "value": "30mm", "mode": "value"},
            {"id": "e3", "type": "property_edit", "body": "b1", "object": vals["feature1.depth"]["edit"]["object"],
             "property": "Length", "value": "10mm", "mode": "value"},
        ]
        s.sync(edit_ops)
        check("native property edits update sketch constraints and Pad/Pocket lengths",
              all(st["status"] == "ok" for st in s.status())
              and abs(s.model.world_shape(s.model.body("b1")).Volume - (150 * 50 * 30 - 20 * 20 * 10)) < 0.1,
              (s.status()[-3:], s.model.world_shape(s.model.body("b1")).Volume))
        s.close()

        # 4. Old-file converter on copies of William's drawings + floor/no-journal rejections
        arr_orig = ROOT / "04_Napkin_Drawings" / "Array example.FCStd"
        if arr_orig.exists():
            orig_sha = sha256(str(arr_orig))
            arr_copy = Path(tmp) / "Array example.FCStd"
            shutil.copy2(arr_orig, arr_copy)
            # Capture original IDs and volumes via legacy reader before converting
            s_old = Session(str(arr_copy))
            old_ids = set(s_old.model.bodies().keys())
            old_vols = {bid: round(s_old.model.world_shape(o).Volume, 2) for bid, o in s_old.model.bodies().items()}
            s_old.close()
            warnings = []
            changed = uof.convert_to_partdesign(arr_copy, warnings)
            check("converter converts Array example.FCStd copy", changed and not warnings, (changed, warnings))
            s_new = Session(str(arr_copy))
            new_bodies = s_new.model.bodies()
            new_vols = {bid: round(s_new.model.world_shape(o).Volume, 2) for bid, o in new_bodies.items()}
            defs = [s_new.model.definition(o) for o in new_bodies.values()]
            check("converted Array example has PartDesign Bodies with same IDs and volumes",
                  set(new_bodies) == old_ids
                  and all(d.TypeId == "PartDesign::Body" for d in defs)
                  and all(abs(new_vols[k] - old_vols[k]) < 0.5 for k in old_ids),
                  (len(old_ids), len(new_bodies), {d.TypeId for d in defs}))
            s_new.close()
            check("William's original Array example.FCStd untouched", sha256(str(arr_orig)) == orig_sha)

        # File with no journal (plain FreeCAD file) -> left as is with warning
        fc_orig = ROOT / "04_Napkin_Drawings" / "array example from free cadi.FCStd"
        if fc_orig.exists():
            fc_copy = Path(tmp) / "no_journal.FCStd"
            shutil.copy2(fc_orig, fc_copy)
            before_sha = sha256(str(fc_copy))
            warnings = []
            changed = uof.convert_to_partdesign(fc_copy, warnings)
            check("non-Napkin file left untouched by converter",
                  not changed and sha256(str(fc_copy)) == before_sha, (changed, warnings))

        # Legacy App::Part file with outside-edit floor -> left as is with warning
        if arr_orig.exists():
            floor_copy = Path(tmp) / "floored.FCStd"
            shutil.copy2(arr_orig, floor_copy)
            # Mark floor=1 in journal to simulate outside edit
            from session import read_journal, write_meta_journal
            j = read_journal(str(floor_copy))
            j["floor"] = 1
            write_meta_journal(str(floor_copy), j, update_sha=True)
            before_sha = sha256(str(floor_copy))
            warnings = []
            changed = uof.convert_to_partdesign(floor_copy, warnings)
            check("file with outside-edit floor is left as is with warning",
                  not changed and sha256(str(floor_copy)) == before_sha
                  and any("outside-edit floor" in w for w in warnings), (changed, warnings))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"PARTDESIGN BODIES TESTS: {passed} passed, {failed} failed")
    if failed:
        sys.exit(1)


main()
