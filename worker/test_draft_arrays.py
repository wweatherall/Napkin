"""H317: Native Draft Ortho/Point Link Arrays of PartDesign Bodies and App::Part components."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401
import FreeCAD as App
import Part

from export import write_step
from session import Session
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


def bounds_of(shape):
    bb = shape.BoundBox
    return tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))


def main():
    tmp = tempfile.mkdtemp(prefix="napkin-h317-")
    try:
        # 1. Core scenario: row of 8 -> move copy 3 off row -> count to 5 -> Make Unique copy 2 -> undo each step
        p1 = os.path.join(tmp, "row8.FCStd")
        s = Session(p1, fresh=True)
        ops_base = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [100, 200, 30]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "b1"},
        ]
        ops_row8 = ops_base + [
            {"id": "row", "type": "move", "targets": ["b1"], "vector": [50, 0, 0], "copy": True, "count": 7,
             "new_ids": [f"b{i}" for i in range(2, 9)]},
        ]
        s.sync(ops_row8)
        check("row of 8: all ops ok", all(st["status"] == "ok" for st in s.status()),
              [st for st in s.status() if st["status"] != "ok"])
        arrs = [o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array"]
        check("row of 8: one Draft Ortho link array",
              len(arrs) == 1 and s.model.is_ortho_row(arrs[0]) and arrs[0].NumberX == 8
              and arrs[0].Label == "Board 1 row" and arrs[0].Base.TypeId == "PartDesign::Body",
              [(a.Name, a.Label, getattr(a, "SSArrayKind", ""), getattr(a, "NumberX", None)) for a in arrs])
        row8_bounds = {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()}
        check("row of 8: 8 members at exact world bounds",
              len(row8_bounds) == 8 and all(row8_bounds[f"b{i}"][0] == 100 + 50 * (i - 1) for i in range(1, 9)),
              row8_bounds)

        # STEP export of the row of 8 at non-zero world placement (100, 200, 30)
        step_ortho = os.path.join(tmp, "row8_ortho.step")
        n_solids = write_step(s.model, step_ortho)
        step_shape = Part.read(step_ortho)
        step_boxes = sorted(bounds_of(sol) for sol in step_shape.Solids)
        want_boxes = sorted(row8_bounds.values())
        check("STEP of Ortho row has 8 solids at their exact world bounds",
              n_solids == 8 and len(step_shape.Solids) == 8 and step_boxes == want_boxes,
              (n_solids, len(step_shape.Solids), step_boxes[:2], want_boxes[:2]))

        # TechDraw views of Ortho row
        td_dir = os.path.join(tmp, "views_ortho")
        os.makedirs(td_dir, exist_ok=True)
        s.write_views(td_dir)
        views_ortho = json.load(open(os.path.join(td_dir, "views.json")))
        check("TechDraw of Ortho row produces 4 non-empty SVGs",
              set(views_ortho) == {"Front", "Top", "Right", "Iso"}
              and all("<path" in svg or "<line" in svg for svg in views_ortho.values()),
              {k: len(v) for k, v in views_ortho.items()})

        # Save and reopen Ortho row in FreeCAD 1.1.4
        s.save()
        s.close()
        s = Session(p1)
        arr_re = next(o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("reopen Ortho row in FreeCAD 1.1.4 shows one row with readable labels",
              s.model.is_ortho_row(arr_re) and arr_re.Label == "Board 1 row"
              and arr_re.Base.Label == "Board 1" and len(s.model.bodies()) == 8,
              (arr_re.Label, arr_re.Base.Label, len(s.model.bodies())))

        # Step 2 of scenario: move copy 3 (b3) off the row -> converts Ortho to Point link array
        ops_moved3 = ops_row8 + [
            {"id": "mv3", "type": "move", "targets": ["b3"], "vector": [15, 80, 10], "detach": True, "selection": True},
        ]
        s.sync(ops_moved3)
        arrs = [o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array"]
        check("move copy 3 off row: converts Ortho to Point link array",
              s.status()[-1]["status"] == "ok" and len(arrs) == 1 and s.model.is_point_row(arrs[0]),
              (s.status()[-1], [(a.Name, getattr(a, "SSArrayKind", "")) for a in arrs]))
        moved3_bounds = {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()}
        check("move copy 3 off row: b3 moved (+15,+80,+10), others unchanged",
              moved3_bounds["b3"] == (215.0, 280.0, 40.0, 255.0, 300.0, 52.0)
              and all(moved3_bounds[b] == row8_bounds[b] for b in row8_bounds if b != "b3"),
              moved3_bounds["b3"])

        # STEP export of Point row
        step_point = os.path.join(tmp, "row8_point.step")
        write_step(s.model, step_point)
        step_pt_boxes = sorted(bounds_of(sol) for sol in Part.read(step_point).Solids)
        check("STEP of Point row has 8 solids at their updated world bounds",
              step_pt_boxes == sorted(moved3_bounds.values()), (len(step_pt_boxes), step_pt_boxes[2]))

        # Step 3 of scenario: change count to 5 on the Point link array
        ops_count5 = ops_moved3 + [
            {"id": "cnt5", "type": "array_number", "body": "b1", "row": "row", "number": 5},
        ]
        s.sync(ops_count5)
        count5_bounds = {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()}
        check("count to 5 on Point row: leaves b1..b5 with b3 still off the row",
              s.status()[-1]["status"] == "ok"
              and sorted(count5_bounds) == ["b1", "b2", "b3", "b4", "b5"]
              and count5_bounds["b3"] == moved3_bounds["b3"],
              (sorted(count5_bounds), count5_bounds.get("b3")))

        # Step 4 of scenario: Make Unique copy 2 (b2)
        ops_uniq2 = ops_count5 + [
            {"id": "u2", "type": "make_unique", "targets": ["b2"]},
        ]
        s.sync(ops_uniq2)
        b2 = s.model.body("b2")
        b1 = s.model.body("b1")
        uniq2_bounds = {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()}
        check("Make Unique copy 2: b2 is independent PartDesign::Body in the row at exact bounds",
              s.status()[-1]["status"] == "ok" and b2.TypeId == "PartDesign::Body"
              and s.model.definition(b2) is not s.model.definition(b1)
              and b2.SSArray != "" and uniq2_bounds == count5_bounds,
              (b2.TypeId, b2.SSArray, uniq2_bounds.get("b2")))

        # Verify moving the row moves b2 (unique) and b3 (moved station) along with b1, b4, b5
        ops_mv_row = ops_uniq2 + [
            {"id": "mv_row", "type": "move", "targets": ["b1"], "vector": [0, 0, 50]},
        ]
        s.sync(ops_mv_row)
        moved_row_bounds = {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()}
        check("moving the row moves unique b2 and irregular b3 together with the rest",
              all(moved_row_bounds[b][2] == uniq2_bounds[b][2] + 50 for b in uniq2_bounds),
              moved_row_bounds)

        # Step 5 of scenario: Undo each step all the way back!
        s.sync(ops_uniq2)
        check("undo row move restores uniq2 bounds",
              {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()} == uniq2_bounds)
        s.sync(ops_count5)
        check("undo Make Unique copy 2 restores b2 as linked ArrayMember",
              s.model.is_array_member(s.model.body("b2"))
              and s.model.definition(s.model.body("b2")) is s.model.definition(s.model.body("b1"))
              and {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()} == count5_bounds)
        s.sync(ops_moved3)
        check("undo count=5 restores all 8 stations with b3 moved",
              {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()} == moved3_bounds)
        s.sync(ops_row8)
        arr_undone = next(o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("undo move copy 3 restores Draft Ortho link array of 8",
              s.model.is_ortho_row(arr_undone) and arr_undone.NumberX == 8
              and {bid: bounds_of(s.model.world_shape(o)) for bid, o in s.model.bodies().items()} == row8_bounds)
        s.sync(ops_base)
        check("undo row creation restores single PartDesign::Body",
              list(s.model.bodies()) == ["b1"] and s.model.body("b1").TypeId == "PartDesign::Body")
        s.close()

        # 2. Object count for a row of 40 boards
        p40 = os.path.join(tmp, "row40.FCStd")
        s40 = Session(p40, fresh=True)
        ops40 = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "b1"},
            {"id": "row40", "type": "move", "targets": ["b1"], "vector": [50, 0, 0], "copy": True, "count": 39,
             "new_ids": [f"b{i}" for i in range(2, 41)]},
        ]
        s40.sync(ops40)
        obj_count_40 = len(s40.doc.Objects)
        check("row of 40: O(1) object count (<= 15 objects) and 40 boards",
              obj_count_40 <= 15 and len(s40.model.bodies()) == 40,
              f"objects={obj_count_40}, bodies={len(s40.model.bodies())}")
        print(f"METRIC row_of_40_objects={obj_count_40}")
        s40.close()

        # 3. Hide, detach, delete, and original promotion on Draft Link Array
        p3 = os.path.join(tmp, "ops.FCStd")
        s3 = Session(p3, fresh=True)
        ops3 = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "b1"},
            {"id": "row", "type": "move", "targets": ["b1"], "vector": [60, 0, 0], "copy": True, "count": 4,
             "new_ids": ["b2", "b3", "b4", "b5"]},
            {"id": "h2", "type": "hide", "targets": ["b2"], "hidden": True},
        ]
        s3.sync(ops3)
        arr3 = next(o for o in s3.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("hide member: b2 SSHidden=True and masked in array Shape",
              s3.model.body("b2").SSHidden is True and len(arr3.Shape.Solids) == 4,
              (s3.model.body("b2").SSHidden, len(arr3.Shape.Solids)))
        ops3_det = ops3 + [{"id": "det4", "type": "detach", "targets": ["b4"]}]
        s3.sync(ops3_det)
        check("detach member: b4 becomes standalone App::Link outside row",
              s3.model.body("b4").TypeId == "App::Link" and s3.model.body("b4").SSArray == ""
              and bounds_of(s3.model.world_shape(s3.model.body("b4"))) == (180.0, 0.0, 0.0, 220.0, 20.0, 12.0))
        ops3_del = ops3_det + [{"id": "del1", "type": "delete", "targets": ["b1"]}]
        s3.sync(ops3_del)
        arr3 = next(o for o in s3.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("delete original: promotes b2 and preserves survivor bounds",
              arr3.SSSource == "b2" and "b1" not in s3.model.bodies()
              and bounds_of(s3.model.world_shape(s3.model.body("b3"))) == (120.0, 0.0, 0.0, 160.0, 20.0, 12.0),
              (arr3.SSSource, sorted(s3.model.bodies())))
        s3.close()

        # 4. Multi-Body App::Part component row
        pc = os.path.join(tmp, "comp_row.FCStd")
        sc = Session(pc, fresh=True)
        ops_c = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 50]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "c1"},
            {"id": "r2", "type": "rect", "plane": {"on": {"body": "c1", "normal": [0, 0, 1], "point": [20, 10, 18]}},
             "size": [30, 20]},
            {"id": "p2", "type": "new_board", "target": {"rect": "r2"}, "distance": 10, "body": "c2", "group": "comp1"},
            {"id": "crow", "type": "move", "targets": ["c1", "c2"], "vector": [150, 0, 0], "copy": True, "count": 3,
             "groups": {"comp1": ["comp2", "comp3", "comp4"]},
             "new_ids": ["c1_2", "c1_3", "c1_4", "c2_2", "c2_3", "c2_4"]},
        ]
        sc.sync(ops_c)
        c_arrs = [o for o in sc.doc.Objects if getattr(o, "SSRole", "") == "array"]
        check("component App::Part row: one Draft Ortho link array of the App::Part",
              len(c_arrs) == 1 and sc.model.is_ortho_row(c_arrs[0])
              and c_arrs[0].Base.TypeId == "App::Part" and len(sc.model.bodies()) == 8
              and set(sc.model.assemblies()) == {"comp1", "comp2", "comp3", "comp4"},
              (len(c_arrs), len(sc.model.bodies()), sorted(sc.model.assemblies())))
        sc.sync(ops_c + [{"id": "cmv", "type": "move", "targets": ["c1_2", "c2_2"], "vector": [0, 40, 0], "detach": True}])
        c_arrs = [o for o in sc.doc.Objects if getattr(o, "SSRole", "") == "array"]
        check("component row irregular move: converts to Point link array and moves both Bodies once",
              len(c_arrs) == 1 and sc.model.is_point_row(c_arrs[0])
              and bounds_of(sc.model.world_shape(sc.model.body("c1_2")))[1] == 40.0
              and bounds_of(sc.model.world_shape(sc.model.body("c2_2")))[1] == 50.0)
        sc.close()

        # 5. A55 Option A: axial nudge on Ortho row (masked slot + expression-driven App::Link),
        #    undo, count shrink/grow, Make Unique, delete, and folding into Point on later off-axis move.
        pn = os.path.join(tmp, "a55_nudge.FCStd")
        sn = Session(pn, fresh=True)
        ops_n0 = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "n1"},
            {"id": "nrow", "type": "move", "targets": ["n1"], "vector": [100, 0, 0], "copy": True, "count": 4,
             "new_ids": ["n2", "n3", "n4", "n5"]},
        ]
        ops_nudge = ops_n0 + [
            {"id": "bump3", "type": "move", "targets": ["n3"], "vector": [20, 0, 0], "detach": True, "selection": True},
        ]
        sn.sync(ops_nudge)
        arr_n = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        n3_obj = sn.model.body("n3")
        check("A55 axial bump keeps native Ortho link array with one nudged App::Link",
              sn.model.is_ortho_row(arr_n) and n3_obj.TypeId == "App::Link"
              and n3_obj.Label == "n1 row copy 3" and n3_obj.SSArrayNudge == 20.0
              and arr_n.VisibilityList[2] is False
              and bounds_of(sn.model.world_shape(n3_obj))[0] == 220.0,
              (getattr(arr_n, "SSArrayKind", ""), n3_obj.TypeId, n3_obj.Label, getattr(n3_obj, "SSArrayNudge", None)))
        # Undo restores slot visibility and removes the link in one step
        how_u, _ = sn.sync(ops_n0)
        links_left = [o for o in sn.doc.Objects if o.TypeId == "App::Link" and getattr(o, "SSRole", "") == "body"]
        check("A55 undo axial bump restores Ortho slot visibility and removes link in one step",
              how_u == "undid 1, applied 0" and not links_left and arr_n.VisibilityList[2] is True
              and bounds_of(sn.model.world_shape(sn.model.body("n3")))[0] == 200.0,
              (how_u, len(links_left), list(arr_n.VisibilityList)))
        # Re-apply nudge, shrink count to 2 (removes nudged link), grow back to 4 (no duplicate)
        sn.sync(ops_nudge)
        ops_shrink = ops_nudge + [{"id": "sh2", "type": "array_number", "body": "n1", "row": "nrow", "number": 2}]
        sn.sync(ops_shrink)
        links_after_shrink = [o for o in sn.doc.Objects if o.TypeId == "App::Link" and getattr(o, "SSRole", "") == "body"]
        check("A55 shrinking count past nudged slot removes its link",
              sorted(sn.model.bodies()) == ["n1", "n2"] and not links_after_shrink,
              (sorted(sn.model.bodies()), links_after_shrink))
        ops_regrow = ops_shrink + [{"id": "gr4", "type": "array_number", "body": "n1", "row": "nrow", "number": 4,
                                    "new_ids": ["n3b", "n4b"]}]
        sn.sync(ops_regrow)
        check("A55 regrowing count after shrink does not duplicate nudged link",
              sorted(sn.model.bodies()) == ["n1", "n2", "n3b", "n4b"]
              and len([o for o in sn.doc.Objects if o.TypeId == "App::Link" and getattr(o, "SSRole", "") == "body"]) == 0,
              sorted(sn.model.bodies()))
        # Make Unique on nudged copy preserves BodyId & position
        sn.sync(ops_nudge + [{"id": "un3", "type": "make_unique", "targets": ["n3"]}])
        check("A55 Make Unique on nudged copy preserves BodyId and nudged position",
              sn.model.body("n3").TypeId == "PartDesign::Body"
              and bounds_of(sn.model.world_shape(sn.model.body("n3")))[0] == 220.0)
        # Off-axis move of n4 converts Ortho -> Point, folds nudged n3 into a station vertex, and leaves ghost at n4's slot
        sn.sync(ops_nudge + [{"id": "off4", "type": "move", "targets": ["n4"], "vector": [0, 75, 0], "detach": True, "selection": True}])
        pa_n = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        links_after_pt = [o for o in sn.doc.Objects if o.TypeId == "App::Link" and getattr(o, "SSRole", "") == "body"]
        check("A55 off-axis move converts to Point, folds nudged link into station, and keeps empty_slots ghost",
              sn.model.is_point_row(pa_n) and not links_after_pt
              and sn.model.is_array_member(sn.model.body("n3"))
              and bounds_of(sn.model.world_shape(sn.model.body("n3")))[0] == 220.0
              and bounds_of(sn.model.world_shape(sn.model.body("n4")))[:2] == (300.0, 75.0)
              and sn.model.empty_row_slots().get("n1") == [[300.0, 0.0, 0.0]],
              (getattr(pa_n, "SSArrayKind", ""), len(links_after_pt), sn.model.empty_row_slots()))
        sn.close()

        # 6. Old-file converter replays a journal with an array into Draft Ortho Link Array
        src_old = ROOT / "04_Napkin_Drawings" / "morror array holes.FCStd"
        if src_old.exists():
            dst_old = os.path.join(tmp, "morror_copy.FCStd")
            shutil.copy2(src_old, dst_old)
            warnings = []
            converted = uof.convert_to_partdesign(dst_old, warnings)
            s_conv = Session(dst_old)
            conv_arrs = [o for o in s_conv.doc.Objects if getattr(o, "SSRole", "") == "array"]
            check("converter replays old array journal into Draft Ortho Link Array",
                  converted and not warnings and len(conv_arrs) >= 1
                  and any(s_conv.model.is_ortho_row(a) for a in conv_arrs),
                  (converted, warnings, [(a.Name, getattr(a, "SSArrayKind", "")) for a in conv_arrs]))
            s_conv.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"DRAFT ARRAYS TESTS: {passed} passed, {failed} failed", flush=True)
    if failed:
        sys.exit(1)


main()
