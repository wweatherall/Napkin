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
        check("row of 8: one PartDesign::LinearPattern (A56 Mode=Spacing, Occurrences=8)",
              len(arrs) == 1 and s.model.is_linear_row(arrs[0])
              and arrs[0].TypeId == "PartDesign::LinearPattern"
              and str(arrs[0].Mode) == "Spacing" and arrs[0].Occurrences == 8
              and arrs[0].Label == "Board 1 row"
              and s.model.linear_host_body(arrs[0]).TypeId == "PartDesign::Body"
              and s.model.linear_host_body(arrs[0]).AllowCompound is True,
              [(a.Name, a.TypeId, a.Label, getattr(a, "Mode", None), getattr(a, "Occurrences", None)) for a in arrs])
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

        # Save and reopen LinearPattern row in FreeCAD 1.1.4
        s.save()
        s.close()
        s = Session(p1)
        arr_re = next(o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array")
        body_re = s.model.linear_host_body(arr_re)
        check("reopen LinearPattern row in FreeCAD 1.1.4 shows one row with readable labels",
              s.model.is_linear_row(arr_re) and arr_re.Label == "Board 1 row"
              and body_re.Label == "Board 1" and len(s.model.bodies()) == 8,
              (arr_re.Label, body_re.Label, len(s.model.bodies())))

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
        check("undo move copy 3 restores PartDesign::LinearPattern of 8",
              s.model.is_linear_row(arr_undone) and arr_undone.Occurrences == 8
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
        check("hide member: b2 SSHidden=True",
              s3.model.body("b2").SSHidden is True, s3.model.body("b2").SSHidden)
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

        # 5. A56: William's 3 reference cases (Standard Extent/Spacing, Nudged Spacings, Delete middle,
        #    Make Unique, Inside vs Outside cut, Dislocated PointArray with Draft Points + VarSet IntervalX, 1-step undo).
        pn = os.path.join(tmp, "a56_cases.FCStd")
        sn = Session(pn, fresh=True)
        ops_n0 = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "n1"},
            {"id": "nrow", "type": "move", "targets": ["n1"], "vector": [100, 0, 0], "copy": True, "count": 4,
             "new_ids": ["n2", "n3", "n4", "n5"]},
        ]
        # Nudge copy 4 (n4, index 3) by -50 mm -> matches William's nudged array.FCStd: Spacings=[-1, -1, 50, 150]!
        ops_nudge = ops_n0 + [
            {"id": "bump4", "type": "move", "targets": ["n4"], "vector": [-50, 0, 0], "detach": True, "selection": True},
        ]
        sn.sync(ops_nudge)
        lp_n = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("A56 axial bump uses PartDesign::LinearPattern Spacings=[-1,-1,50,150] (no extra link)",
              sn.model.is_linear_row(lp_n) and str(lp_n.Mode) == "Spacing"
              and list(lp_n.Spacings) == [-1.0, -1.0, 50.0, 150.0]
              and not [o for o in sn.doc.Objects if o.TypeId == "App::Link"]
              and bounds_of(sn.model.world_shape(sn.model.body("n4")))[0] == 250.0
              and bounds_of(sn.model.world_shape(sn.model.body("n5")))[0] == 400.0,
              (list(lp_n.Spacings), bounds_of(sn.model.world_shape(sn.model.body("n4")))[0]))
        how_u, _ = sn.sync(ops_n0)
        check("A56 undo axial bump is one step and restores Spacings",
              how_u == "undid 1, applied 0" and list(lp_n.Spacings) == [-1.0, -1.0, -1.0, -1.0],
              (how_u, list(lp_n.Spacings)))

        # Delete middle copy (n3): Occurrences 5 -> 4, gaps merge to [-1, 200, -1], nothing else moves!
        ops_del_mid = ops_n0 + [{"id": "del3", "type": "delete", "targets": ["n3"]}]
        sn.sync(ops_del_mid)
        check("A56 delete middle copy merges Spacings gaps and keeps other copies in place",
              lp_n.Occurrences == 4 and list(lp_n.Spacings) == [-1.0, 200.0, -1.0]
              and bounds_of(sn.model.world_shape(sn.model.body("n4")))[0] == 300.0
              and bounds_of(sn.model.world_shape(sn.model.body("n5")))[0] == 400.0,
              (lp_n.Occurrences, list(lp_n.Spacings)))
        how_ud, _ = sn.sync(ops_n0)
        check("A56 undo delete middle copy is one step", how_ud == "undid 1, applied 0" and lp_n.Occurrences == 5)

        # Make Unique on middle copy (n3): Occurrences 5 -> 4 with merged gap + standalone Body at X=200
        ops_uniq_mid = ops_n0 + [{"id": "u3", "type": "make_unique", "targets": ["n3"]}]
        sn.sync(ops_uniq_mid)
        check("A56 Make Unique takes slot out of LinearPattern and places unique Body at former spot",
              lp_n.Occurrences == 4 and list(lp_n.Spacings) == [-1.0, 200.0, -1.0]
              and sn.model.body("n3").TypeId == "PartDesign::Body"
              and bounds_of(sn.model.world_shape(sn.model.body("n3")))[0] == 200.0,
              (lp_n.Occurrences, list(lp_n.Spacings), sn.model.body("n3").TypeId))
        how_uu, _ = sn.sync(ops_n0)
        check("A56 undo Make Unique is one step", how_uu == "undid 1, applied 0" and lp_n.Occurrences == 5)

        # Off-axis move of n4 (after nudging n3 +20) converts LinearPattern -> Draft PointArray with Draft Points + VarSet IntervalX + ghost
        ops_n3_off4 = ops_n0 + [
            {"id": "bump3", "type": "move", "targets": ["n3"], "vector": [20, 0, 0], "detach": True, "selection": True},
            {"id": "off4", "type": "move", "targets": ["n4"], "vector": [0, 75, 0], "detach": True, "selection": True},
        ]
        sn.sync(ops_n3_off4)
        pa_n = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("A56 off-axis move converts LinearPattern to Draft PointArray (Base=Body, VarSet IntervalX, ghost)",
              sn.model.is_point_row(pa_n) and pa_n.Base.TypeId == "PartDesign::Body" and not pa_n.Base.Visibility
              and getattr(pa_n, "SSSpacing", None) is not None
              and bounds_of(sn.model.world_shape(sn.model.body("n3")))[0] == 220.0
              and bounds_of(sn.model.world_shape(sn.model.body("n4")))[:2] == (300.0, 75.0)
              and sn.model.empty_row_slots().get("n1") == [[300.0, 0.0, 0.0]],
              (getattr(pa_n, "SSArrayKind", ""), sn.model.empty_row_slots()))
        how_up, _ = sn.sync(ops_n3_off4[:-1])
        lp_back = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("A56 undo off-axis move is one step and restores LinearPattern",
              how_up == "undid 1, applied 0" and sn.model.is_linear_row(lp_back),
              (how_up, getattr(lp_back, "SSArrayKind", "")))

        # Divided (/N) row uses Mode=Extent
        sn.sync([
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "d1"},
            {"id": "drow", "type": "move", "targets": ["d1"], "vector": [400, 0, 0], "copy": True, "divide": True,
             "count": 4, "new_ids": ["d2", "d3", "d4", "d5"]},
        ])
        lp_d = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        check("A56 /N row uses PartDesign::LinearPattern Mode=Extent, Length=400",
              sn.model.is_linear_row(lp_d) and str(lp_d.Mode) == "Extent"
              and abs(lp_d.Length.Value - 400.0) < 1e-6 and lp_d.Occurrences == 5,
              (getattr(lp_d, "Mode", None), getattr(lp_d, "Length", None)))

        # Cuts inside entered array insert before LinearPattern (all 5 copies cut);
        # cuts outside the array land after LinearPattern (only the one copy cut).
        full_vol = 40.0 * 20.0 * 12.0
        ops_in_cut = [
            {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 20]},
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 12, "body": "d1"},
            {"id": "drow", "type": "move", "targets": ["d1"], "vector": [400, 0, 0], "copy": True, "divide": True,
             "count": 4, "new_ids": ["d2", "d3", "d4", "d5"]},
            {"id": "rc_in", "type": "rect", "plane": {"on": {"body": "d2", "normal": [0, 0, 1], "point": [120, 10, 12]}},
             "corner": [-5, -5], "size": [10, 10]},
            {"id": "cut_in", "type": "push_pull", "target": {"rect": "rc_in"}, "distance": -6},
        ]
        sn.sync(ops_in_cut)
        lp_c = next(o for o in sn.doc.Objects if getattr(o, "SSRole", "") == "array")
        host_c = sn.model.linear_host_body(lp_c)
        vols_in = [round(sn.model.world_shape(sn.model.body(b)).Volume, 1) for b in ("d1", "d2", "d3", "d4", "d5")]
        check("A56 cut inside entered array inserts Pocket before LinearPattern (all 5 copies cut)",
              host_c.Tip is lp_c and lp_c.BaseFeature.TypeId == "PartDesign::Pocket"
              and all(abs(v - (full_vol - 600.0)) < 1.0 for v in vols_in),
              (host_c.Tip.Name, lp_c.BaseFeature.TypeId, vols_in))
        how_uc, _ = sn.sync(ops_in_cut[:-1])
        vols_u = [round(sn.model.world_shape(sn.model.body(b)).Volume, 1) for b in ("d1", "d2", "d3", "d4", "d5")]
        check("A56 undo inside cut is one step",
              how_uc == "undid 1, applied 0" and all(abs(v - full_vol) < 1.0 for v in vols_u),
              (how_uc, vols_u))

        # Cut outside the array: Pocket placed after LinearPattern cuts only the targeted copy (d3 at X=200..240)
        sn.doc.openTransaction("outside-cut")
        sk_out = sn.model.pd_rect_sketch(host_c, App.Vector(210, 5, 12), App.Vector(10, 0, 0), App.Vector(0, 10, 0), "Outside cut sketch")
        pock_out = sn.model.pd_pocket(host_c, sk_out, 6.0, "Outside cut", reversed_dir=False, after_pattern=True)
        sn.doc.recompute()
        sn.doc.commitTransaction()
        vols_out = [round(sn.model.world_shape(sn.model.body(b)).Volume, 1) for b in ("d1", "d2", "d3", "d4", "d5")]
        check("A56 cut outside array lands after LinearPattern (only copy d3 cut)",
              host_c.Tip is pock_out and pock_out.BaseFeature is lp_c
              and abs(vols_out[2] - (full_vol - 600.0)) < 1.0
              and all(abs(vols_out[i] - full_vol) < 1.0 for i in (0, 1, 3, 4)),
              (host_c.Tip.Name, vols_out))
        sn.doc.undo()
        sn.doc.recompute()
        vols_out_u = [round(sn.model.world_shape(sn.model.body(b)).Volume, 1) for b in ("d1", "d2", "d3", "d4", "d5")]
        check("A56 undo outside cut is one step",
              host_c.Tip is lp_c and all(abs(v - full_vol) < 1.0 for v in vols_out_u),
              (host_c.Tip.Name, vols_out_u))
        sn.close()

        # 6. Old-file converter replays a journal with an array into Draft Ortho Link Array
        src_old = ROOT / "04_Napkin_Drawings" / "old-layout-backup" / "morror array holes.FCStd"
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
