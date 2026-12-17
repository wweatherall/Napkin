"""H316: PartDesign Bodies, placed sketches, Pads/Pockets, hole run, A53 pull modes, property editing, and old-file converter."""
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


def stock_ops(tag, origin, size, normal=(0, 0, 1)):
    return [
        dict(id=f"{tag}_outline", type="rect", plane=dict(origin=list(origin), normal=list(normal)), size=list(size[:2])),
        dict(id=f"{tag}_stock", type="new_board", body=tag, distance=size[2], target=dict(rect=f"{tag}_outline")),
    ]


def native_fit_and_depth_tie(folder):
    path = os.path.join(folder, "linked-stops.FCStd")
    s = Session(path, fresh=True)
    ops = (stock_ops("stop", (100, 0, 18), (80, 60, 12))
           + stock_ops("leg", (0, 0, 0), (40, 30, 20))
           + stock_ops("bore", (0, 0, 0), (80, 60, 60)))
    top = dict(normal=[0, 0, 1], point=[100, 20, 30])
    ops += [
        dict(id="fit", type="fit", body="leg", axis=2, target_body="stop", face=top, fit_mode=0),
        dict(id="hole", type="circle", radius=5, plane=dict(on=dict(body="bore", normal=[0, 0, 1], point=[30, 28, 60]))),
        dict(id="cut", type="push_pull", target=dict(rect="hole"), distance=-30, to_face=top),
    ]
    try:
        s.sync(ops)
        check("native fit and cross-board depth tie ops accepted", all(e["status"] == "ok" for e in s.status()), s.status())
        move = dict(id="move_stop", type="move", targets=["stop"], vector=[0, 0, 10])
        s.sync(ops + [move])
        check("the Napkin move updates both stops", s.status()[-1]["status"] == "ok"
              and abs(s.model.body("bore").Tip.Length.Value - 20) < 1e-6
              and abs(s.model.body("leg").Tip.Length.Value - 40) < 1e-6, s.status()[-1])
        delete = dict(id="delete_stop", type="delete", targets=["stop"])
        s.sync(ops + [move, delete])
        pocket, pad = [s.model.body(bid).Tip for bid in ("bore", "leg")]
        check("deleting the stop detaches both features at their current length",
              s.status()[-1]["status"] == "ok" and not pocket.SSTiedTo and not pad.SSTargetId
              and abs(pocket.Length.Value - 20) < 1e-6 and abs(pad.Length.Value - 40) < 1e-6, s.status()[-1])
        s.sync(ops)
        s.save()
    finally:
        s.close()
    s = Session(path)
    try:
        stop, leg, bore = [s.model.body(bid) for bid in ("stop", "leg", "bore")]
        check("reopened parallel stops are native Pad and Pocket Length expressions",
              leg.Tip.TypeId == "PartDesign::Pad" and bore.Tip.TypeId == "PartDesign::Pocket"
              and bool(leg.Tip.ExpressionEngine) and bool(bore.Tip.ExpressionEngine)
              and abs(leg.Tip.Length.Value - 30) < 1e-6 and abs(bore.Tip.Length.Value - 30) < 1e-6)
        # Change native FreeCAD values directly, without running a Napkin operation.
        placement = stop.Placement
        placement.Base.z = 24
        stop.Placement = placement
        stop.Tip.Length = 15
        s.doc.recompute()
        check("native target move and resize change the fitted Pad and blind Pocket",
              abs(leg.Tip.Length.Value - 39) < 1e-6 and abs(bore.Tip.Length.Value - 21) < 1e-6
              and abs(bore.Shape.Volume - (80 * 60 * 60 - math.pi * 25 * 21)) < 1e-5,
              (leg.Tip.Length, bore.Tip.Length, bore.Shape.Volume))
    finally:
        s.close()


def native_angled_fit(folder):
    path = os.path.join(folder, "angled-stop.FCStd")
    s = Session(path, fresh=True)
    normal = [0, -math.sqrt(0.5), math.sqrt(0.5)]
    ops = stock_ops("stop", (-50, -50, 100), (200, 200, 12), normal) + stock_ops("leg", (0, 0, 0), (40, 30, 20))
    point = [-50, -50 + normal[1] * 12, 100 + normal[2] * 12]
    ops += [dict(id="fit", type="fit", body="leg", axis=2, target_body="stop",
                 face=dict(normal=normal, point=point), fit_mode=1)]
    try:
        s.sync(ops)
        check("angled fit op accepted", s.status()[-1]["status"] == "ok", s.status()[-1])
        s.save()
    finally:
        s.close()
    s = Session(path)
    try:
        leg, stop = [s.model.body(bid) for bid in ("leg", "stop")]
        pad = leg.Tip
        datum = pad.UpToFace[0] if pad.TypeId == "PartDesign::Pad" and pad.UpToFace else None
        check("reopened angled fitted Pad stops at a placed datum",
              datum is not None and datum.TypeId == "PartDesign::Plane" and not datum.AttachmentSupport,
              (pad.TypeId, datum))
        volume = leg.Shape.Volume
        placement = stop.Placement
        placement.Base.z += 6
        stop.Placement = placement
        stop.Tip.Length = 15
        s.doc.recompute()
        check("native edits grow the angled fit through its datum",
              abs(leg.Shape.Volume - volume - 40 * 30 * (6 + 3 * math.sqrt(2))) < 1e-5,
              (volume, leg.Shape.Volume))
    finally:
        s.close()


def native_component_cut(folder):
    from scenario.context import on_rect

    path = os.path.join(folder, "shared-component-cut.FCStd")
    s = Session(path, fresh=True)
    stock_volume = 80 * 60 * 12
    ops = stock_ops("lower", (10, 6, 0), (80, 60, 12)) + stock_ops("outsider", (10, 6, -12), (80, 60, 12))
    ops += [
        on_rect("middle_outline", "lower", [0, 0, 1], [10, 6, 12], [80, 60]),
        dict(id="middle_stock", type="new_board", body="middle", distance=12,
             target=dict(rect="middle_outline"), group="component"),
        on_rect("upper_outline", "middle", [0, 0, 1], [10, 6, 24], [80, 60]),
        dict(id="upper_stock", type="new_board", body="upper", distance=12,
             target=dict(rect="upper_outline"), assembly="component"),
        dict(id="bore", type="circle", plane=dict(on=dict(body="upper", normal=[0, 0, 1], point=[40, 30, 36])), radius=5),
    ]
    cut = dict(id="shared", type="push_pull", target=dict(rect="bore"), distance=-45)
    order = ("upper", "middle", "lower", "outsider")

    def volumes(radius, through_depths):
        actual = [s.model.world_shape(s.model.body(bid)).Volume for bid in order]
        expected = [stock_volume - math.pi * radius ** 2 * depth for depth in through_depths]
        return all(abs(a - e) < 1e-6 for a, e in zip(actual, expected)), actual

    try:
        s.sync(ops + [dict(cut, distance=-18)])
        short = s.status()[-1]
        matches, actual = volumes(5, (12, 6, 0, 0))
        check("component bore reaches only the members within its finite depth",
              short["status"] == "ok" and set(short["changed"]) == {"upper", "middle"} and matches, (short, actual))
        s.sync(ops + [cut])
        full = s.status()[-1]
        matches, actual = volumes(5, (12, 12, 12, 0))
        check("component bore reaches every stacked member while leaving a board outside untouched",
              full["status"] == "ok" and set(full["changed"]) == set(order[:3]) and matches, (full, actual))
        how, _ = s.sync(ops)
        matches, actual = volumes(5, (0, 0, 0, 0))
        check("one undo removes all Pockets and restores the drawing", how == "undid 1, applied 0" and matches
              and len(s.model.drawing("bore").InList) == 1, (how, actual))
        s.sync(ops + [cut])
        s.save()
    finally:
        s.close()
    s = Session(path)
    try:
        master = s.model.drawing("bore")
        pockets = [s.model.body(bid).Tip for bid in order[:3]]
        binders = [pocket.Profile[0] for pocket in pockets if pocket.TypeId == "PartDesign::Pocket"]
        check("each reopened Pocket binds the same whole master sketch",
              len(binders) == 3 and len(set(binders)) == 3
              and all(b.TypeId == "PartDesign::SubShapeBinder" and b.Support == [(master, ("",))] for b in binders),
              [binder.Support for binder in binders])
        master.setDatum(1, App.Units.Quantity("7 mm"))
        s.doc.recompute()
        matches, actual = volumes(7, (12, 12, 12, 0))
        check("editing the master radius in FreeCAD updates the three reopened Pockets", matches, actual)
    finally:
        s.close()

    s = Session(os.path.join(folder, "plain-assembly-cut.FCStd"), fresh=True)
    try:
        plain = stock_ops("upper", (10, 6, 24), (80, 60, 12)) + stock_ops("lower", (10, 6, 0), (80, 60, 12))
        plain += [dict(id="group", type="make_assembly", targets=["upper", "lower"], new_id="ordinary"), ops[-1]]
        s.sync(plain + [cut])
        check("a cut stays on its original board in an ordinary assembly",
              s.status()[-1]["status"] == "ok" and s.status()[-1]["changed"] == ["upper"]
              and abs(s.model.body("lower").Shape.Volume - stock_volume) < 1e-6, s.status()[-1])
    finally:
        s.close()

    s = Session(os.path.join(folder, "rejected-component-cut.FCStd"), fresh=True)
    try:
        tiny = stock_ops("tiny", (39, 29, -2), (2, 2, 2))
        tiny[-1]["assembly"] = "component"
        base = ops[:-1] + tiny + [ops[-1]]
        s.sync(base)
        shapes = [s.model.body(bid).Shape.Volume for bid in order]
        tree = [obj.Name for obj in s.doc.Objects]
        s.sync(base + [cut])
        check("a rejected Pocket rolls back the entire component cut",
              s.status()[-1]["status"] == "failed" and [s.model.body(bid).Shape.Volume for bid in order] == shapes
              and [obj.Name for obj in s.doc.Objects] == tree, s.status()[-1])
    finally:
        s.close()


def native_component_mirror(folder):
    from scenario.context import on_rect

    path = os.path.join(folder, "native-mirror.FCStd")
    s = Session(path, fresh=True)
    ops = stock_ops("board", (100, 0, 5), (80, 60, 12))
    ops += [
        on_rect("piece_outline", "board", [0, 0, 1], [120, 10, 17], [20, 30]),
        dict(id="pull", type="new_board", body="piece", distance=20, target=dict(rect="piece_outline"), group="component"),
    ]
    try:
        s.sync(ops)
        comp = s.model.assemblies()["component"]
        comp.Placement = App.Placement(App.Vector(50, 0, 0), App.Rotation())
        s.doc.recompute()
        ops.append(dict(id="mirror", type="mirror", targets=["board", "piece"], new_ids=["mb", "mp"],
                        group="mirror_group", plane=dict(point=[20, 0, 0], normal=[1, 0, 0])))
        s.sync(ops)
        check("moved component mirror op accepted", all(e["status"] == "ok" for e in s.status()), s.status())
        s.save()
    finally:
        s.close()
    s = Session(path)
    try:
        source = s.model.body("board")
        mirror = s.model.body("mb")
        shape = s.model.world_shape(mirror)
        check("reopened native mirror reads the enclosed Board's world placement",
              mirror.TypeId == "Part::Mirroring" and mirror.Source.TypeId == "Part::Compound"
              and s.model.mirror_source(mirror) == source
              and abs(shape.BoundBox.XMin - (-190)) < 1e-6 and abs(shape.BoundBox.XMax - (-110)) < 1e-6,
              shape.BoundBox)
        source.Tip.Length = 15
        s.doc.recompute()
        check("native mirror follows the enclosed Pad edit", abs(mirror.Shape.BoundBox.ZMax - 20) < 1e-6,
              mirror.Shape.BoundBox)
    finally:
        s.close()


def main():
    tmp = tempfile.mkdtemp(prefix="napkin-h316-")
    try:
        native_fit_and_depth_tie(tmp)
        native_angled_fit(tmp)
        native_component_mirror(tmp)
        native_component_cut(tmp)
        # 1. New board, pushed pocket, default pull (two Pads in one Body), and a 6-hole run (one Pocket)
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
        # 6-hole run (3 x 2 grid of Ø24 mm through-holes). It was 48 holes until 2026-12-17: 55 of this file's 66 s,
        # with each added hole recomputing the whole run; six still make one run Pocket with one circle each.
        HOLES = 6
        coords = [(70 + 140 * i, 65 + 92 * j) for j in range(2) for i in range(3)]
        for idx, (x, y) in enumerate(coords):
            ops.append({"id": f"c_{idx}", "type": "circle",
                        "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [x, y, 18]}}, "radius": 12})
            ops.append({"id": f"h_{idx}", "type": "push_pull", "target": {"rect": f"c_{idx}"},
                        "distance": -18, "through": True})
        s.sync(ops)
        check("all basic + hole-run ops accepted", all(st["status"] == "ok" for st in s.status()),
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
        check("two Pockets total: blind Cut + one Hole run",
              len(pockets) == 2 and pockets[0].Label == "Cut" and pockets[1].Label == "Hole run",
              [(p.Name, p.Label) for p in pockets])
        check("base sketch has readable label 'Board 1 sketch'",
              any(sk.Label == "Board 1 sketch" for sk in sketches), [sk.Label for sk in sketches])
        check("the hole run has one circle per hole in one sketch",
              len(pockets[1].Profile[0].Geometry) == HOLES, len(pockets[1].Profile[0].Geometry))
        expected_vol = 1200 * 600 * 18 - 40 * 40 * 6 + 40 * 40 * 12 - HOLES * math.pi * (12 ** 2) * 18
        actual_vol = s.model.world_shape(b1).Volume
        check("volume matches exact geometry", abs(actual_vol - expected_vol) < 0.5, (actual_vol, expected_vol))

        # Undo the last hole -> one fewer
        s.sync(ops[:-2])
        vol_47 = s.model.world_shape(s.model.body("b1")).Volume
        check("undo the last hole restores the run without it",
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
        arr_orig = ROOT / "04_Napkin_Drawings" / "old-layout-backup" / "Array example.FCStd"
        if arr_orig.exists():
            orig_sha = sha256(str(arr_orig))
            arr_copy = Path(tmp) / "Array example.FCStd"
            shutil.copy2(arr_orig, arr_copy)
            # Capture original IDs and volumes directly from the old-layout doc before converting
            doc_old = App.openDocument(str(arr_copy))
            try:
                doc_old.recompute()
                old_shapes = uof._legacy_world_shapes(doc_old)
                old_ids = set(old_shapes.keys())
                old_vols = {bid: round(shp.Volume, 2) for bid, shp in old_shapes.items()}
            finally:
                App.closeDocument(doc_old.Name)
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
