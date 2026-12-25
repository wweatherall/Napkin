"""T196: test_plane_fit.py's checks (T163, I75, I76, I77, G04) and test_drawing_moves.py's (H232) under their own
names. The invariant checker is off: fits and drawings change boards their ops don't name."""
import json
import os
import tempfile
from tempfile import TemporaryDirectory

import FreeCAD as App

import plane_fit
from common import vec
from object_properties import inspect
from session import Session

requires = ()


def _board(bid, origin, size, normal=(0, 0, 1)):
    rid = f"r_{bid}"
    nbid = f"nb_{bid}"
    return [
        {"id": rid, "type": "rect", "plane": {"origin": list(origin), "normal": list(normal)}, "size": list(size[:2])},
        {"id": nbid, "type": "new_board", "target": {"rect": rid}, "distance": size[2], "body": bid},
    ]


def _cut(cid, body, origin, size, depth):
    return [
        {"id": cid + "r", "type": "rect", "plane": {"on": {"body": body, "normal": [0, 0, 1], "point": list(origin)}}, "size": list(size)},
        {"id": cid + "p", "type": "push_pull", "target": {"rect": cid + "r"}, "distance": -depth},
    ]


def _bodies_json(session, outdir):
    session.export(outdir)
    with open(os.path.join(outdir, "bodies.json"), encoding="utf-8") as f:
        return {b["id"]: b for b in json.load(f)}


_HOME = {}


def _rotate_around(obj, pivot, axis_vec, deg, base_placement=None):
    # H270 trial: a board's own Placement is where it is (A46), so turn it from where it started, not from zero
    home = _HOME.setdefault((obj.Document.Name, obj.Name), App.Placement(obj.Placement))
    base = base_placement if base_placement is not None else home
    rot = App.Placement(pivot, App.Rotation(axis_vec, deg)).multiply(App.Placement(-pivot, App.Rotation()))
    obj.Placement = rot.multiply(base)


def _refit(session, fn):
    before = plane_fit.refit_inputs(session.model)
    fn()
    session.doc.recompute()
    plane_fit.refit_changed(session.model, before)
    session.doc.recompute()
def face(body="board", point=(10, 10, 20), normal=(0, 0, 1)):
    return {"on": {"body": body, "point": list(point), "normal": list(normal)}}


def move(vector, targets=("profile",), oid="move"):
    return dict(id=oid, type="move", targets=list(targets), vector=list(vector), selection=True)


def apply(session, ops):
    session.sync(ops)
    return all(entry["status"] == "ok" for entry in session.status())


def owner(session, identity="profile"):
    obj = session.model.drawing(identity)
    return None if obj is None else obj.OnBody


def volume(session, body="board"):
    return session.model.world_shape(session.model.body(body)).Volume


base = [
    dict(id="stock", type="rect", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 100]),
    dict(id="solid", type="new_board", target=dict(rect="stock"), body="board", distance=20),
]
rect = dict(id="profile", type="rect", plane=face(), size=[20, 15])
push = dict(id="push", type="push_pull", target=dict(rect="profile"), distance=-5)
inside = move((30, 25, 0))


def _plane_fits(check, folder):
    # 1. T163 & I75: integer face rejected; {normal, point} works; flip (mirror replace=True) keeps fit live.
    s = Session(os.path.join(folder, "t163.FCStd"), fresh=True)
    try:
        base = _board("panel", [0, 0, 200], [120, 80, 20]) + _board("shelf", [10, 10, 0], [30, 30, 20])
        s.sync(base + [{"id": "f_int", "type": "fit", "body": "shelf", "target_body": "panel", "axis": 2, "face": 4, "fit_mode": 0}])
        check("I75 integer face in fit op is rejected",
              s.status()[-1]["status"] == "failed", s.status()[-1])

        ops = base + [{"id": "f1", "type": "fit", "body": "shelf", "target_body": "panel", "axis": 2,
                       "face": {"normal": [0, 0, -1], "point": [0, 0, 200]}, "fit_mode": 0}]
        s.sync(ops)
        check("T163 initial fit reaches panel bottom (z=200)",
              abs(s.model.world_shape(s.model.body("shelf")).BoundBox.ZMax - 200.0) < 0.01)

        flip_op = {
            "id": "m_flip", "type": "mirror", "targets": ["panel"],
            "plane": {"point": [0, 0, 210], "normal": [0, 0, 1]}, "replace": True,
        }
        s.sync(ops + [flip_op])
        tip = s.model.body("shelf").Tip
        check("T163 flipped panel keeps fit live",
              tip.SSTargetId == "panel"
              and abs(s.model.world_shape(s.model.body("shelf")).BoundBox.ZMax - 200.0) < 0.01,
              (tip.SSTargetId, tip.SSFitResult, s.model.world_shape(s.model.body("shelf")).BoundBox.ZMax))

        s.sync(ops + [flip_op, {"id": "mv_flip", "type": "move", "targets": ["panel"], "vector": [0, 0, 30]}])
        check("T163 moving flipped panel updates fitted shelf",
              abs(s.model.world_shape(s.model.body("shelf")).BoundBox.ZMax - 230.0) < 0.01,
              s.model.world_shape(s.model.body("shelf")).BoundBox.ZMax)
    finally:
        s.close()

    # H709 (I77): a Mirror that leaves a fit's face behind its board goes ahead; the fit lets go, the board keeps its length.
    s = Session(os.path.join(folder, "h709.FCStd"), fresh=True)
    try:
        base = _board("panel", [0, 0, 200], [120, 80, 20]) + _board("shelf", [10, 10, 0], [30, 30, 20])
        fit = {"id": "f1", "type": "fit", "body": "shelf", "target_body": "panel", "axis": 2,
               "face": {"normal": [0, 0, -1], "point": [0, 0, 200]}, "fit_mode": 0}
        far = {"id": "m_far", "type": "mirror", "targets": ["panel"],
               "plane": {"point": [0, 0, -500], "normal": [0, 0, 1]}, "replace": True}
        s.sync(base + [fit, far])
        shelf = s.model.body("shelf")
        check("H709 a mirror that puts a fit's face behind it goes ahead",
              s.status()[-1]["status"] != "failed", s.status()[-1])
        check("H709 the fit let go and the board kept its length",
              shelf.Tip.SSTargetId == "" and abs(s.model.world_shape(shelf).BoundBox.ZMax - 200.0) < 0.01,
              (shelf.Tip.SSTargetId, s.model.world_shape(shelf).BoundBox.ZMax))
    finally:
        s.close()

    # 2. I76: rectangular target rotation at 45, 89, 90, 91, 180 deg, save/reopen paused, resume, and both rotated together.
    rot_path = os.path.join(folder, "i76_rot.FCStd")
    s = Session(rot_path, fresh=True)
    try:
        ops = (
            _board("panel", [0, 0, 200], [120, 80, 20])
            + _board("shelf", [45, 25, 0], [30, 30, 20])
            + [{"id": "f1", "type": "fit", "body": "shelf", "target_body": "panel", "axis": 2,
                "face": {"normal": [0, 0, -1], "point": [0, 0, 200]}, "fit_mode": 0}]
        )
        s.sync(ops)
        panel = s.model.body("panel")
        shelf = s.model.body("shelf")
        pivot = App.Vector(60, 40, 210)
        x_ax = App.Vector(1, 0, 0)
        shelf_len = lambda: (shelf.Tip.SSFitCorners[4] - shelf.Tip.SSFitCorners[0]).Length

        # 45 deg: holds original face, live
        _refit(s, lambda: _rotate_around(panel, pivot, x_ax, 45))
        len_45 = shelf_len()
        bj45 = _bodies_json(s, os.path.join(folder, "out_45"))  # H265: 89 deg's export must not reuse this frame
        check("I76 at 45 deg holds face and stays live",
              shelf.Tip.SSTargetId == "panel"
              and not getattr(shelf.Tip, "SSFitPaused", False)
              and len_45 < 200.0
              and bj45["shelf"]["stock_frame"].get("fit_state") == "live",
              (shelf.Tip.SSTargetId, getattr(shelf.Tip, "SSFitPaused", None), len_45))

        # 89 deg: within FIT_PAUSE_DEG (2 deg) of 90 -> paused, keeps length
        _refit(s, lambda: _rotate_around(panel, pivot, x_ax, 89))
        bj = _bodies_json(s, os.path.join(folder, "out_89"))
        check("I76 at 89 deg pauses and keeps length",
              shelf.Tip.SSTargetId == "panel"
              and getattr(shelf.Tip, "SSFitPaused", False) is True
              and abs(shelf_len() - len_45) < 1e-6
              and bj["shelf"]["stock_frame"].get("fit_state") == "paused",
              (shelf.Tip.SSTargetId, getattr(shelf.Tip, "SSFitPaused", None), shelf_len(), len_45))

        # 91 deg: still within 2 deg of 90 -> paused
        _refit(s, lambda: _rotate_around(panel, pivot, x_ax, 91))
        check("I76 at 91 deg stays paused and keeps length",
              shelf.Tip.SSTargetId == "panel"
              and getattr(shelf.Tip, "SSFitPaused", False) is True
              and abs(shelf_len() - len_45) < 1e-6)

        # H265: export caches stock_frame; fields snapshot reads that don't recompute the solid still refresh it.
        _bodies_json(s, os.path.join(folder, "out_91"))
        label = shelf.Label
        shelf.Tip.SSFitPaused, shelf.Label = False, "shelf renamed"
        bj_flip = _bodies_json(s, os.path.join(folder, "out_91_flip"))
        shelf.Tip.SSFitPaused, shelf.Label = True, label
        check("H265 stock_frame follows a fit field and a rename that keep the solid",
              bj_flip["shelf"]["stock_frame"].get("fit_state") == "live"
              and bj_flip["shelf"]["stock_frame"].get("label") == "shelf renamed",
              bj_flip["shelf"]["stock_frame"])

        # 180 deg: past pause -> resumes on opposite face (back at z=200)
        _refit(s, lambda: _rotate_around(panel, pivot, x_ax, 180))
        bj180 = _bodies_json(s, os.path.join(folder, "out_180"))
        check("I76 at 180 deg resumes on opposite face",
              shelf.Tip.SSTargetId == "panel"
              and getattr(shelf.Tip, "SSFitPaused", False) is False
              and abs(shelf_len() - 200.0) < 0.01
              and bj180["shelf"]["stock_frame"].get("fit_state") == "live",
              (shelf_len(), bj180["shelf"]["stock_frame"].get("fit_state")))

        s.sync(ops + _cut("far_pocket", "panel", [80, 10, 220], [10, 10], depth=5))
        check("I77 pocket on rotated panel keeps fit on the face selected after rotation",
              shelf.Tip.SSTargetId == "panel" and abs(shelf_len() - 200.0) < 0.01,
              (s.status()[-1], shelf.Tip.SSTargetId, shelf_len()))
        s.sync(ops)

        # Back to 0, then 90 deg -> save and reopen paused -> rotate on to 100 deg -> resumes!
        _refit(s, lambda: _rotate_around(panel, pivot, x_ax, 0))
        len_0 = shelf_len()
        _refit(s, lambda: _rotate_around(panel, pivot, x_ax, 90))
        check("I76 at 90 deg is paused",
              getattr(shelf.Tip, "SSFitPaused", False) is True and abs(shelf_len() - len_0) < 1e-6)
        s.save()
    finally:
        s.close()

    s = Session(rot_path)
    try:
        panel = s.model.body("panel")
        shelf = s.model.body("shelf")
        bj_reopen = _bodies_json(s, os.path.join(folder, "out_reopen_paused"))
        check("I76 save and reopen preserves paused state and length",
              shelf.Tip.SSTargetId == "panel"
              and getattr(shelf.Tip, "SSFitPaused", False) is True
              and abs((shelf.Tip.SSFitCorners[4] - shelf.Tip.SSFitCorners[0]).Length - 200.0) < 0.01
              and bj_reopen["shelf"]["stock_frame"].get("fit_state") == "paused")

        _refit(s, lambda: _rotate_around(panel, App.Vector(60, 40, 210), App.Vector(1, 0, 0), 100))
        check("I76 rotating past pause after reopen resumes fit",
              shelf.Tip.SSTargetId == "panel"
              and getattr(shelf.Tip, "SSFitPaused", False) is False,
              (shelf.Tip.SSTargetId, getattr(shelf.Tip, "SSFitPaused", None), shelf.Tip.SSFitResult))
    finally:
        s.close()

    # Both boards rotated together by 90 deg -> nothing changes
    s = Session(os.path.join(folder, "i76_together.FCStd"), fresh=True)
    try:
        ops = (
            _board("panel", [0, 0, 200], [120, 80, 20])
            + _board("shelf", [45, 25, 0], [30, 30, 20])
            + [{"id": "f1", "type": "fit", "body": "shelf", "target_body": "panel", "axis": 2,
                "face": {"normal": [0, 0, -1], "point": [0, 0, 200]}, "fit_mode": 0}]
        )
        s.sync(ops)
        panel = s.model.body("panel")
        shelf = s.model.body("shelf")
        pivot = App.Vector(60, 40, 100)
        x_ax = App.Vector(1, 0, 0)

        def rot_both():
            _rotate_around(panel, pivot, x_ax, 90)
            _rotate_around(shelf, pivot, x_ax, 90)

        _refit(s, rot_both)
        len_both = (shelf.Tip.SSFitCorners[4] - shelf.Tip.SSFitCorners[0]).Length
        check("I76 rotating both boards together 90 deg keeps fit live and unchanged",
              shelf.Tip.SSTargetId == "panel"
              and getattr(shelf.Tip, "SSFitPaused", False) is False
              and abs(len_both - 200.0) < 0.01,
              (shelf.Tip.SSTargetId, getattr(shelf.Tip, "SSFitPaused", None), len_both))
    finally:
        s.close()

    # 3. I77: cut away target face -> detaches (no jump, no message, detached in bodies.json), save/reopen detached, Undo restores; delete detaches.
    det_path = os.path.join(folder, "i77_detach.FCStd")
    s = Session(det_path, fresh=True)
    try:
        ops_rm = (
            _board("t3", [100, 0, 0], [40, 40, 20])
            + _board("x_leg", [0, 10, 0], [20, 20, 20])
            + [{"id": "f_x", "type": "fit", "body": "x_leg", "target_body": "t3", "axis": 0,
                "face": {"normal": [1, 0, 0], "point": [140, 0, 0]}, "fit_mode": 0}]
        )
        s.sync(ops_rm)
        check("I77 initial fit reaches x=140",
              abs(s.model.world_shape(s.model.body("x_leg")).BoundBox.XMax - 140.0) < 0.01)

        cut_ops = ops_rm + _cut("c_rm", "t3", [120, 0, 20], [20, 40], depth=20)
        s.sync(cut_ops)
        tip = s.model.body("x_leg").Tip
        bj_cut = _bodies_json(s, os.path.join(folder, "out_cut_detach"))
        check("I77 cutting away fitted face detaches, keeps length, clears message, marks bodies.json",
              tip.SSTargetId == ""
              and tip.SSFitResult == ""
              and abs(s.model.world_shape(s.model.body("x_leg")).BoundBox.XMax - 140.0) < 0.01
              and bj_cut["x_leg"]["stock_frame"].get("fit_state") == "detached",
              (tip.SSTargetId, repr(tip.SSFitResult), bj_cut["x_leg"]["stock_frame"].get("fit_state")))

        s.save()
    finally:
        s.close()

    s = Session(det_path)
    try:
        tip = s.model.body("x_leg").Tip
        bj_det_reopen = _bodies_json(s, os.path.join(folder, "out_det_reopen"))
        check("I77 save and reopen preserves detached fit state and length",
              tip.SSTargetId == ""
              and tip.SSFitResult == ""
              and abs(s.model.world_shape(s.model.body("x_leg")).BoundBox.XMax - 140.0) < 0.01
              and bj_det_reopen["x_leg"]["stock_frame"].get("fit_state") == "detached")

        # Undo the cut -> fit comes back!
        s.sync(ops_rm)
        tip = s.model.body("x_leg").Tip
        bj_undo = _bodies_json(s, os.path.join(folder, "out_undo_cut"))
        check("I77 Undo of the cut brings the fit back",
              tip.SSTargetId == "t3"
              and bj_undo["x_leg"]["stock_frame"].get("fit_state") == "live"
              and abs(s.model.world_shape(s.model.body("x_leg")).BoundBox.XMax - 140.0) < 0.01,
              (tip.SSTargetId, bj_undo["x_leg"]["stock_frame"].get("fit_state")))

        # Delete target -> fit detaches gently
        s.sync(ops_rm + [{"id": "del_t3", "type": "delete", "targets": ["t3"]}])
        tip = s.model.body("x_leg").Tip
        bj_del = _bodies_json(s, os.path.join(folder, "out_del_detach"))
        check("I77 deleting target detaches fit, keeps length, clears message, marks bodies.json",
              tip.SSTargetId == ""
              and tip.SSFitResult == ""
              and abs(s.model.world_shape(s.model.body("x_leg")).BoundBox.XMax - 140.0) < 0.01
              and bj_del["x_leg"]["stock_frame"].get("fit_state") == "detached")
    finally:
        s.close()

    # 4. G04 + I77: a fit to a cut target follows when the target is lengthened (pocket away from fitted face).
    cut_path = os.path.join(folder, "cut_lengthen.FCStd")
    s = Session(cut_path, fresh=True)
    try:
        fit = {"id": "f_x", "type": "fit", "body": "x_leg", "target_body": "t3", "axis": 0,
               "face": {"normal": [1, 0, 0], "point": [140, 0, 0]}, "fit_mode": 0}
        ops_len = (
            _board("t3", [100, 0, 0], [40, 40, 20])
            + _board("x_leg", [0, 10, 0], [20, 20, 20])
            + [fit]
            + _cut("c_pkt", "t3", [110, 10, 20], [10, 10], depth=5)
        )
        s.sync(ops_len)
        rect_obj = next(
            ob for ob in inspect(s.model, "t3")["objects"]
            if (ob["type"] == "Sketcher::SketchObject" and not ob["label"].startswith("Cut")
                and any(f["path"] == "Constraints.Length" and f["editable"] for f in ob["fields"]))
            or (ob["type"] == "Part::Plane" and any(f["path"] == "Length" and f["editable"] for f in ob["fields"]))
        )
        len_path = "Constraints.Length" if rect_obj["type"] == "Sketcher::SketchObject" else "Length"
        len_field = next(f for f in rect_obj["fields"] if f["path"] == len_path)
        lengthen = {
            "id": "pe_len", "type": "property_edit", "body": "t3", "object": rect_obj["name"],
            "property": len_path, "value": "60mm", "mode": "value",
            "expected": {"value": len_field["value"], "expression": len_field["expression"]},
        }
        s.sync(ops_len + [lengthen])
        tip = s.model.body("x_leg").Tip
        leg_xmax = s.model.world_shape(s.model.body("x_leg")).BoundBox.XMax
        t3_xmax = s.model.world_shape(s.model.body("t3")).BoundBox.XMax
        check("G04 fit follows lengthened cut target and stays live",
              tip.SSTargetId == "t3"
              and abs(t3_xmax - 160.0) < 0.01
              and abs(leg_xmax - 160.0) < 0.01,
              (tip.SSTargetId, t3_xmax, leg_xmax, tip.SSFitResult))
        refit = {**fit, "id": "refit_pocket", "face": {"normal": [1, 0, 0], "point": [110, 15, 18]}}
        s.sync(ops_len + [lengthen, refit])
        leg = s.model.body("x_leg")
        check("I75 choosing a different face on the same cut target refits the board",
              leg.Tip.SSTargetId == "t3" and abs(s.model.world_shape(leg).BoundBox.XMax - 110.0) < 0.01,
              (s.status()[-1], leg.Tip.SSTargetId, s.model.world_shape(leg).BoundBox.XMax))

        s.sync(ops_len)
        tip = s.model.body("x_leg").Tip
        if "SSTargetStockFace" in tip.PropertiesList:
            tip.removeProperty("SSTargetStockFace")  # Existing fits were saved with a point and normal alone.
        s.save()
    finally:
        s.close()

    s = Session(cut_path)
    try:
        s.sync(ops_len + [lengthen])
        leg = s.model.body("x_leg")
        check("G04 saved fit to a cut target follows its first resize after reopening",
              leg.Tip.SSTargetId == "t3" and abs(s.model.world_shape(leg).BoundBox.XMax - 160.0) < 0.01,
              (s.status()[-1], leg.Tip.SSTargetId, s.model.world_shape(leg).BoundBox.XMax))

        moved = {"id": "move_target", "type": "move", "targets": ["t3"], "vector": [10, 0, 0]}
        component = {"id": "link_target", "type": "make_component", "body": "t3", "name": "Pocketed rail"}
        s.sync(ops_len + [moved, component, lengthen])
        leg = s.model.body("x_leg")
        check("G04 fit follows a lengthened cut component with a nonzero placement",
              leg.Tip.SSTargetId == "t3" and abs(s.model.world_shape(leg).BoundBox.XMax - 170.0) < 0.01,
              (s.status()[-2:], leg.Tip.SSTargetId, s.model.world_shape(leg).BoundBox.XMax))
    finally:
        s.close()


def _drawing_moves(ctx, check):
    with TemporaryDirectory(dir=ctx.TESTDIR) as folder:
        path = os.path.join(folder, "drawing.FCStd")
        s = Session(path)
        ops = base + [rect]
        check("In-plane move retains the original owner and updates native Placement",
              apply(s, ops + [inside]) and owner(s) == "board"
              and s.model.drawing("profile").Placement.Base.isEqual(vec([40, 35, 20]), 1e-6), s.status())
        check("Push/Pull cuts the moved footprint on the original board",
              apply(s, ops + [inside, push]) and abs(volume(s) - 198500) < 1e-6
              and s.model.world_shape(s.model.body("board")).isInside(vec([15, 15, 18]), 1e-6, False)
              and not s.model.world_shape(s.model.body("board")).isInside(vec([45, 40, 18]), 1e-6, False), s.status())
        check("Undo restores the moved drawing and its owner after a push",
              apply(s, ops + [inside]) and owner(s) == "board", s.status())

        for label, vector in [
            ("away from the plane", (0, 0, 2)),
            ("onto the opposite face", (0, 0, -20)),
            ("beyond the edge", (105, 0, 0)),
            ("partly over the edge", (75, 0, 0)),
        ]:
            check(f"Moving {label} detaches the drawing",
                  apply(s, ops + [move(vector)]) and owner(s) == "", s.status())
        coplanar = base + [
            dict(id="copy", type="move", targets=["board"], vector=[120, 0, 0], copy=True, new_ids=["copyboard"])
        ]
        check("A different board's coplanar face cannot keep the attachment",
              apply(s, coplanar + [rect, move((120, 0, 0))]) and owner(s) == "", s.status())
        check("An exactly edge-aligned drawing stays attached",
              apply(s, ops + [move((70, 0, 0))]) and owner(s) == "board", s.status())
        check("Undo restores a detached drawing's owner and original placement",
              apply(s, ops + [move((105, 0, 0))]) and apply(s, ops) and owner(s) == "board"
              and s.model.drawing("profile").Placement.Base.isEqual(vec([10, 10, 20]), 1e-6), s.status())
        check("A second move back to the original face does not reattach",
              apply(s, ops + [move((105, 0, 0)), move((-105, 0, 0), oid="return")]) and owner(s) == "", s.status())
        check("Moving a board with its drawing preserves their relative placement",
              apply(s, ops + [move((150, 0, 40), ("board", "profile"))]) and owner(s) == "board", s.status())

        s.sync(ops + [inside])
        s.save()
        s.close()
        s = Session(path)
        check("Reopen restores the moved drawing's saved native owner and placement",
              owner(s) == "board" and s.model.drawing("profile").Placement.Base.isEqual(vec([40, 35, 20]), 1e-6))
        check("Push/Pull can extrude the attached drawing after reopen",
              apply(s, ops + [inside, dict(push, distance=5)]) and abs(volume(s) - 201500) < 1e-6, s.status())
        s.close()

    s = Session(None)
    copy_circle = dict(id="profile", type="circle", plane=face("copyboard", (150, 30, 20)), radius=10)
    check("Cutting a moved circle on a linked copy changes both linked instances",
          apply(s, coplanar + [copy_circle, inside]) and owner(s) == "copyboard"
          and apply(s, coplanar + [copy_circle, inside, push]) and abs(volume(s) - 198429.2036732051) < 1e-6
          and abs(volume(s) - volume(s, "copyboard")) < 1e-6, s.status())

    normal = [0, 0.6, 0.8]
    tilted = [dict(base[0], plane=dict(origin=[0, 0, 0], normal=normal), x=[1, 0, 0]), base[1]]
    polygon = dict(id="profile", type="polygon", plane=face(point=(25, 36, -2), normal=normal), radius=5, sides=4)
    along = move((8, 8, -6))
    check("A diagonal in-plane move on a rotated face retains the polygon and allows a cut",
          apply(s, tilted + [polygon, along]) and owner(s) == "board"
          and apply(s, tilted + [polygon, along, push]) and abs(volume(s) - 199750) < 1e-6, s.status())

    hole = [
        dict(rect, id="hole", plane=face(point=(45, 40, 20)), size=[10, 20]),
        dict(push, id="hole_cut", target=dict(rect="hole"), distance=-20),
    ]
    cover = dict(rect, plane=face(point=(10, 35, 20)), size=[30, 30])
    check("A filled profile over a hole detaches even though its outline still lies on the face",
          apply(s, base + hole + [cover, move((25, 0, 0))]) and owner(s) == "", s.status())
    line = dict(id="profile", type="line", plane=face(point=(10, 10, 20)), end=[90, 10, 20])
    check("A line crossing a hole detaches even though both endpoints remain on the face",
          apply(s, base + hole + [line, move((0, 40, 0))]) and owner(s) == "", s.status())
    check("A line along the face stays attached",
          apply(s, base + hole + [line, move((0, 20, 0))]) and owner(s) == "board", s.status())
    slot = [dict(hole[0], plane=face(point=(45, 0, 20)), size=[10, 100]), dict(hole[1], distance=-10)]
    check("Moving onto a disconnected coplanar face of the same board detaches",
          apply(s, base + slot + [rect, move((65, 0, 0))]) and owner(s) == "", s.status())
    arc = dict(id="profile", type="arc", plane=face(point=(20, 20, 20)), mid=[50, 40, 20], end=[80, 20, 20])
    check("An arc with its endpoints inside but its curve beyond the edge detaches",
          apply(s, base + [arc, move((0, 65, 0))]) and owner(s) == "", s.status())
    check("An arc wholly inside the face stays attached",
          apply(s, base + [arc, move((0, 50, 0))]) and owner(s) == "board", s.status())
    s.close()


def _fit_after_pull(check, folder):
    """H510: a board with a pull on top of its stock keeps every step through a fit: it is fitted whole or refused
    with a reason, never rebuilt as the pull's box alone (William's flat board that vanished)."""
    s = Session(os.path.join(folder, "h510.FCStd"), fresh=True)
    try:
        base = _board("panel", [0, 0, 200], [120, 80, 20]) + _board("shelf", [10, 10, 0], [30, 30, 20]) + [
            {"id": "post_r", "type": "rect", "plane": {"on": {"body": "shelf", "normal": [0, 0, 1], "point": [20, 20, 20]}},
             "size": [10, 10]},
            {"id": "post", "type": "push_pull", "target": {"rect": "post_r"}, "distance": 30}]
        s.sync(base)
        before = s.model.world_shape(s.model.body("shelf"))
        fit = {"id": "f_post", "type": "fit", "body": "shelf", "target_body": "panel", "axis": 2,
               "face": {"normal": [0, 0, -1], "point": [0, 0, 200]}, "fit_mode": 0}
        s.sync(base + [fit])
        after = s.model.world_shape(s.model.body("shelf"))
        status = s.status()[-1]
        check("H510 a fit on a board with a pull on it is applied whole or refused with a reason",
              status["status"] == "failed" and bool(status.get("error") or status.get("message"))
              or after.BoundBox.XLength > 29.99 and after.BoundBox.YLength > 29.99 and after.Volume >= before.Volume - 0.01,
              (status, before.Volume, after.Volume, after.BoundBox))
        check("H510 the board is still there whole after the fit",
              after.BoundBox.XLength > 29.99 and after.BoundBox.YLength > 29.99 and after.Volume >= before.Volume - 0.01,
              (before.Volume, after.Volume, after.BoundBox))
    finally:
        s.close()


def _fit_mirror_and_row_unfit(check, folder):
    """H843: Fit on a mirrored side refuses in plain words (no ValueError); unfit on a mirrored side or a row's
    second copy works when the shared stock is fitted, and undo brings the fit back."""
    s = Session(os.path.join(folder, "h843.FCStd"), fresh=True)
    try:
        pair = _board("a", [0, 0, 0], [100, 50, 20]) + _board("tgt", [220, 0, 0], [40, 250, 40]) + [
            {"id": "m", "type": "mirror", "targets": ["a"], "new_ids": ["b"], "group": "g",
             "plane": {"point": [0, 100, 0], "normal": [0, 1, 0]}}
        ]
        fit_mirror = {"id": "fm", "type": "fit", "body": "b", "target_body": "tgt", "axis": 0, "fit_mode": 0,
                      "face": {"normal": [-1, 0, 0], "point": [220, 175, 10]}}
        s.sync(pair + [fit_mirror])
        st = s.status()[-1]
        check("H843 fit on mirrored side refuses in plain words",
              st["status"] == "failed" and not st["message"].startswith("ValueError:")
              and "original" in st["message"].lower(), st)

        fit_orig = {"id": "fa", "type": "fit", "body": "a", "target_body": "tgt", "axis": 0, "fit_mode": 0,
                    "face": {"normal": [-1, 0, 0], "point": [220, 25, 10]}}
        unfit_mirror = {"id": "ufb", "type": "unfit", "body": "b", "axis": 0, "value": "150mm"}
        s.sync(pair + [fit_orig, unfit_mirror])
        check("H843 unfit on mirrored side works and resizes both sides",
              all(e["status"] == "ok" for e in s.status())
              and abs(s.model.world_shape(s.model.body("a")).BoundBox.XLength - 150.0) < 0.01
              and abs(s.model.world_shape(s.model.body("b")).BoundBox.XLength - 150.0) < 0.01, s.status()[-2:])

        # A fitted board copied into a LinearPattern row: unfit on the second copy unfits the row, undo restores it.
        row = _board("r0", [0, 0, 0], [100, 50, 20]) + _board("wall", [220, 0, 0], [40, 500, 40]) + [
            {"id": "fr0", "type": "fit", "body": "r0", "target_body": "wall", "axis": 0, "fit_mode": 0,
             "face": {"normal": [-1, 0, 0], "point": [220, 25, 10]}},
            {"id": "row", "type": "move", "targets": ["r0"], "vector": [0, 120, 0], "copy": True, "count": 2,
             "new_ids": ["r1", "r2"]},
        ]
        s.sync(row)
        r1_vals = inspect(s.model, "r1")["summary"]["values"]
        len_field = next(f for sec in r1_vals for f in sec["fields"] if f["key"] == "shape.length")
        check("H843 fitted LinearPattern row's second copy exposes editable unfit in Properties",
              len_field.get("edit") == {"type": "unfit", "body": "r1", "axis": 0}
              and not len_field.get("link", {}).get("covered", True), len_field)
        unfit_r1 = {"id": "ufr1", "type": "unfit", "body": "r1", "axis": 0, "value": "150mm"}
        s.sync(row + [unfit_r1])
        check("H843 unfit on a row's second copy works and updates every copy",
              s.status()[-1]["status"] == "ok"
              and all(abs(s.model.world_shape(s.model.body(b)).BoundBox.XLength - 150.0) < 0.01
                      for b in ("r0", "r1", "r2")), s.status()[-1])
        s.sync(row)
        check("H843 undoing unfit on a row's second copy restores the fit",
              all(abs(s.model.world_shape(s.model.body(b)).BoundBox.XLength - 220.0) < 0.01
                  for b in ("r0", "r1", "r2")))
    finally:
        s.close()


def run(ctx):
    with ctx.not_checking():
        _fit_after_pull(ctx.check, tempfile.mkdtemp(prefix="fit-pull-", dir=ctx.TESTDIR))
        _fit_mirror_and_row_unfit(ctx.check, tempfile.mkdtemp(prefix="fit-h843-", dir=ctx.TESTDIR))
        _plane_fits(ctx.check, tempfile.mkdtemp(prefix="fit-planes-", dir=ctx.TESTDIR))
        _drawing_moves(ctx, ctx.check)
