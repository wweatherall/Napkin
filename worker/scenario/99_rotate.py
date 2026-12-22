"""T297 (H370): Rotate turns boards and drawings about an axis through a point; only their Placement changes.

A board 90 degrees about a vertical axis lands exact; a tilt about a red axis; a drawing turns with its sketch; an
Option copy is a link that turns alone and follows later edits of its original; a row member turns its whole
row (the LinearPattern's Body); inside an entered row (`detach`) a station leaves and turns alone; an assembly
turns about one centre. A fit follows a turn of its board or target (G04); a mirrored pair turns together, and a
mirror turned alone turns its original the mirrored way (A11b); a turn after which a fit can't reach its face is refused,
leaving nothing behind (G10).
Undo, reopen (vertices to 1e-6 mm) and undo after reopen (the journal) bring back the old Placement."""
import math

from common import V
from session import Session
from scenario.context import ok, only

requires = ()


def _board(rid, bid, origin, size=(200, 100), depth=18):
    return [{"id": f"{rid}_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": list(origin)}, "size": list(size)},
            {"id": f"{rid}_p", "type": "new_board", "target": {"rect": f"{rid}_r"}, "distance": depth, "body": bid}]


def _rotate(oid, targets, centre, axis, angle, **extra):
    return {"id": oid, "type": "rotate", "targets": list(targets), "centre": list(centre), "axis": list(axis),
            "angle": angle, **extra}


def _close(a, b, tol=1e-6):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def _vertices(model, bid):
    return sorted((round(v.X, 6), round(v.Y, 6), round(v.Z, 6)) for v in model.world_shape(model.body(bid)).Vertexes)


def _turned(points, centre, angle):
    """Points turned about a vertical axis through centre (counter-clockwise from above)."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [(centre[0] + (x - centre[0]) * c - (y - centre[1]) * s,
             centre[1] + (x - centre[0]) * s + (y - centre[1]) * c, z) for x, y, z in points]


ONE = _board("ro1", "ro_one", (20000, 0, 0))
TURN = _rotate("ro_t", ["ro_one"], (20000, 0, 0), (0, 0, 1), 90)


def run(ctx):
    FIX = ctx.FIX
    m = lambda: ctx.S.model

    # 1. A board turned 90 degrees about a vertical axis through its corner: exact, its features untouched.
    def board_90(st, a, b):
        model = m()
        body = model.body("ro_one")
        sketch = body.Tip.Profile[0] if getattr(body.Tip, "Profile", None) else None
        return [ok(st, len(ONE) + 1), only(a, b, {"ro_one"}),
                ("lands on exact coordinates", b["boards"]["ro_one"]["box"] == (19900, 0, 0, 20000, 200, 18),
                 b["boards"]["ro_one"]["box"]),
                ("the volume is the same", b["boards"]["ro_one"]["vol"] == 200 * 100 * 18, b["boards"]["ro_one"]),
                ("only the Body's Placement turned", _close(body.Placement.Rotation.multVec(V(1, 0, 0)), (0, 1, 0))
                 and sketch is not None and sketch.Placement.isIdentity(), (body.Placement, sketch and sketch.Placement)),
                ("the Pad keeps its Length", abs(body.Tip.Length.Value - 18) < 1e-9, body.Tip.Length)]
    ctx.step("rotate: a board 90 degrees about a vertical axis", FIX + ONE + [TURN], board_90)

    # A tilt about a red axis along the board's near edge: it stands up on that edge.
    tilt = _rotate("ro_t", ["ro_one"], (20000, 0, 0), (1, 0, 0), 90)
    ctx.step("rotate: a board tipped up about a red axis", FIX + ONE + [tilt], lambda st, a, b: [
        ok(st, 1), only(a, b, {"ro_one"}),
        ("stands on its edge", b["boards"]["ro_one"]["box"] == (20000, -18, 0, 20200, 0, 100), b["boards"]["ro_one"]["box"])])

    # Clockwise is a negative angle; the box is the same 30-degree turn's.
    before = [(20000, 0, 0), (20200, 0, 0), (20200, 100, 0), (20000, 100, 0)]
    turned = _turned(before, (20100, 50, 0), -30)
    lo = (min(p[0] for p in turned), min(p[1] for p in turned))
    hi = (max(p[0] for p in turned), max(p[1] for p in turned))
    ctx.step("rotate: -30 degrees about the board's centre", FIX + ONE + [_rotate("ro_t", ["ro_one"], (20100, 50, 0), (0, 0, 1), -30)],
             lambda st, a, b: [ok(st, 1), ("turned clockwise about its centre",
                                           _close(b["boards"]["ro_one"]["box"], (*lo, 0, *hi, 18), 1e-3),
                                           (b["boards"]["ro_one"]["box"], lo, hi))])

    # 2. A drawing turns with its sketch: a loose rectangle a quarter turn about its corner.
    drawing = [{"id": "ro_d", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [21000, 0, 0]}, "size": [100, 40]}]

    def drawing_turns(st, a, b):
        sketch = m().drawing("ro_d")
        pts = sorted((round(v.X, 6), round(v.Y, 6), round(v.Z, 6)) for v in sketch.Shape.Vertexes)
        return [ok(st, 2), only(a, b, set()),
                ("its corners turned a quarter", pts == sorted((x, y, 0.0) for x, y in
                                                              ((21000, 0), (21000, 100), (20960, 0), (20960, 100))), pts)]
    ctx.step("rotate: a drawing turns with its sketch", FIX + drawing
             + [_rotate("ro_t", ["ro_d"], (21000, 0, 0), (0, 0, 1), 90)], drawing_turns)

    # 3. Option copy: a link turned alone; the original stays and later edits reach the copy.
    copy = ONE + [_rotate("ro_c", ["ro_one"], (20000, 0, 0), (0, 0, 1), 90, copy=True, new_ids=["ro_copy"])]

    def copy_follows(st, a, b):
        model = m()
        checks = [ok(st, len(copy)), only(a, b, {"ro_one", "ro_copy"}),
                  ("the original stays where it was", b["boards"]["ro_one"]["box"] == (20000, 0, 0, 20200, 100, 18),
                   b["boards"]["ro_one"]),
                  ("the copy turned", b["boards"]["ro_copy"]["box"] == (19900, 0, 0, 20000, 200, 18), b["boards"].get("ro_copy")),
                  ("the copy is a link to the original's definition", model.board(model.body("ro_copy")).is_instance
                   and model.definition(model.body("ro_copy")) == model.definition(model.body("ro_one")), "")]
        thicker = copy + [{"id": "ro_pp", "type": "push_pull", "distance": 7,
                           "target": {"face": {"body": "ro_one", "normal": [0, 0, 1], "point": [20100, 50, 18]}}}]
        with ctx.affects("ro_copy"):
            ctx.S.sync(FIX + thicker)
        model = m()
        copy_box = model.world_shape(model.body("ro_copy")).BoundBox
        one_box = model.world_shape(model.body("ro_one")).BoundBox
        checks.append(("pulling the original thickens the turned copy",
                       abs(copy_box.ZMax - 25) < 1e-6 and abs(one_box.ZMax - 25) < 1e-6
                       and abs(copy_box.XMin - 19900) < 1e-6, (copy_box, one_box)))
        return checks
    ctx.step("rotate: Option makes a linked copy and turns it", FIX + copy, copy_follows)

    # 4. A row: a member turns the whole row (its LinearPattern's Body).
    row = _board("ror", "ro_rail", (22000, 0, 0)) + [
        {"id": "ro_row", "type": "move", "targets": ["ro_rail"], "copy": True, "vector": [0, 200, 0], "count": 2,
         "new_ids": ["ro_rail2", "ro_rail3"]}]

    def row_turns(st, a, b):
        boxes = [b["boards"][k]["box"] for k in ("ro_rail", "ro_rail2", "ro_rail3")]
        return [ok(st, len(row) + 1), only(a, b, {"ro_rail", "ro_rail2", "ro_rail3"}),
                ("the whole row turned about its first corner", boxes == [(21900, 0, 0, 22000, 200, 18),
                                                                          (21700, 0, 0, 21800, 200, 18),
                                                                          (21500, 0, 0, 21600, 200, 18)], boxes),
                ("still one row", getattr(m().body("ro_rail2"), "SSArray", "") != "", "")]
    with ctx.affects("ro_rail2", "ro_rail3"):
        ctx.step("rotate: a row member turns its row", FIX + row
                 + [_rotate("ro_t", ["ro_rail2"], (22000, 0, 0), (0, 0, 1), 90)], row_turns)

    # Inside an entered row: the station leaves its row and turns alone.
    def station_turns(st, a, b):
        boxes = {k: b["boards"][k]["box"] for k in ("ro_rail", "ro_rail2", "ro_rail3")}
        return [ok(st, len(row) + 1),
                ("the station turned about its own corner", boxes["ro_rail2"] == (21900, 200, 0, 22000, 400, 18), boxes),
                ("the others stay", boxes["ro_rail"] == (22000, 0, 0, 22200, 100, 18)
                 and boxes["ro_rail3"] == (22000, 400, 0, 22200, 500, 18), boxes),
                ("it left the row", getattr(m().body("ro_rail2"), "SSArray", "") == "", "")]
    with ctx.affects("ro_rail", "ro_rail3"):
        ctx.step("rotate: a detached station turns alone", FIX + row
                 + [_rotate("ro_t", ["ro_rail2"], (22000, 200, 0), (0, 0, 1), 90, detach=True)], station_turns)

    # 5. An assembly turns about one centre, its members keeping their places in it.
    pair = (_board("roa", "ro_left", (23000, 0, 0)) + _board("rob", "ro_right", (23300, 0, 0))
            + [{"id": "ro_as", "type": "make_assembly", "targets": ["ro_left", "ro_right"], "new_id": "ro_pair"}])
    ctx.step("rotate: an assembly turns as one", FIX + pair + [_rotate("ro_t", ["ro_pair"], (23000, 0, 0), (0, 0, 1), 180)],
             lambda st, a, b: [ok(st, len(pair) + 1), only(a, b, {"ro_left", "ro_right"}),
                               ("both turned half about the one centre",
                                [b["boards"][k]["box"] for k in ("ro_left", "ro_right")]
                                == [(22800, -100, 0, 23000, 0, 18), (22500, -100, 0, 22700, 0, 18)], b["boards"]),
                               ("still one assembly", b["groups"].get("ro_pair") == ["ro_left", "ro_right"], b["groups"])])

    # 6. Refusals leave nothing behind (G10).
    mirror = ONE + [{"id": "ro_m", "type": "mirror", "targets": ["ro_one"], "new_ids": ["ro_mirror"], "group": "ro_mg",
                     "plane": {"point": [20500, 0, 0], "normal": [1, 0, 0]}}]
    boxes = lambda b: [b["boards"][k]["box"] for k in ("ro_one", "ro_mirror")]
    ctx.step("rotate: a mirrored pair turns together", FIX + mirror
             + [_rotate("ro_t", ["ro_one", "ro_mirror"], (20500, 0, 0), (0, 0, 1), 90)], lambda st, a, b: [
        ok(st, len(mirror) + 1),
        ("both a quarter turn round, its plane with them", boxes(b) ==
         [(20400, -500, 0, 20500, -300, 18), (20400, 300, 0, 20500, 500, 18)], boxes(b))])
    ctx.step("rotate: a mirror alone turns its original the mirrored way", FIX + mirror
             + [_rotate("ro_t", ["ro_mirror"], (20800, 0, 0), (0, 0, 1), 90)], lambda st, a, b: [
        ok(st, len(mirror) + 1),
        ("the mirror turned, its original as its reflection", boxes(b) ==
         [(20200, 0, 0, 20300, 200, 18), (20700, 0, 0, 20800, 200, 18)], boxes(b))])
    flipped = ONE + [{"id": "ro_m", "type": "mirror", "targets": ["ro_one"], "replace": True,
                      "plane": {"point": [20500, 0, 0], "normal": [1, 0, 0]}}]
    ctx.step("rotate: a flipped board turns", FIX + flipped
             + [_rotate("ro_t", ["ro_one"], (20800, 0, 0), (0, 0, 1), 90)], lambda st, a, b: [
        ok(st, len(flipped) + 1),
        ("a quarter turn round", b["boards"]["ro_one"]["box"] == (20700, 0, 0, 20800, 200, 18), b["boards"]["ro_one"]["box"])])

    fitted = (_board("rof", "ro_shelf", (24000, 0, 100), (300, 100)) + _board("ros", "ro_side", (24400, 0, 0), (18, 100), 400)
              + [{"id": "ro_fit", "type": "fit", "body": "ro_shelf", "target_body": "ro_side", "axis": 0,
                  "face": {"normal": [-1, 0, 0], "point": [24400, 50, 200]}, "fit_mode": 0}])
    def follows(point, normal):
        """The fit stays live and the shelf's end lies on the side's (turned) left face plane: Butt to plane
        squares the end where that plane meets the shelf, which can be just past a turned side's edge."""
        def check(st, a, b):
            model = m()
            shelf = model.world_shape(model.body("ro_shelf"))
            tip = model.definition(model.body("ro_shelf")).Tip
            reach = min((v.Point - V(*point)).dot(V(*normal)) for v in shelf.Vertexes)
            return [ok(st, len(fitted) + 1),
                    ("the shelf is still one valid solid", shelf.isValid() and len(shelf.Solids) == 1, ""),
                    ("the fit stays live and reaches the side's face plane", tip.SSTargetId == "ro_side"
                     and not getattr(tip, "SSFitPaused", False) and abs(reach) < 1e-6, (tip.SSFitResult, reach))]
        return check
    c10, s10 = math.cos(math.radians(10)), math.sin(math.radians(10))
    with ctx.affects("ro_shelf"):
        ctx.step("rotate: a fit follows its target turned alone (G04)", FIX + fitted
                 + [_rotate("ro_t", ["ro_side"], (24409, 50, 0), (0, 0, 1), 10)],
                 follows((24409 - 9 * c10, 50 - 9 * s10, 0), (-c10, -s10, 0)))
    ctx.step("rotate: a fitted board turned 10 degrees alone still reaches its side", FIX + fitted
             + [_rotate("ro_t", ["ro_shelf"], (24000, 0, 0), (0, 0, 1), 10)], follows((24400, 0, 0), (-1, 0, 0)))
    ctx.step("rotate: a turn after which the fit can't reach its face is refused", FIX + fitted
             + [_rotate("ro_t", ["ro_shelf"], (24000, 0, 0), (0, 0, 1), 90)], lambda st, a, b: [
        ok(st[:-1], len(fitted)),
        ("refused, saying why", st[-1]["status"] != "ok" and "can't reach that face" in (st[-1].get("message") or ""), st[-1]),
        ("nothing turned: the shelf still meets the side", b["boards"]["ro_shelf"]["box"][:4] == (24000, 0, 100, 24400),
         b["boards"]["ro_shelf"]),
        ("the fit is still live", not getattr(m().definition(m().body("ro_shelf")).Tip, "SSFitPaused", False), "")])
    ctx.step("rotate: a fit and its target turned together stay fitted", FIX + fitted
             + [_rotate("ro_t", ["ro_shelf", "ro_side"], (24000, 0, 0), (0, 0, 1), 90)], lambda st, a, b: [
        ok(st, len(fitted) + 1), only(a, b, {"ro_shelf", "ro_side"}),
        ("both turned, the shelf still reaching the side", b["boards"]["ro_shelf"]["box"][:2] == (23900, 0)
         and b["boards"]["ro_shelf"]["box"][4] == 400 and b["boards"]["ro_side"]["box"][4] == 418,
         (b["boards"]["ro_shelf"], b["boards"]["ro_side"])),
        ("the shelf's volume is unchanged", b["boards"]["ro_shelf"]["vol"] == a["boards"]["ro_shelf"]["vol"]
         if "ro_shelf" in a["boards"] else True, "")])

    # 7. Undo, reopen, and undo after reopen (the journal).
    story = FIX + ONE + [_rotate("ro_t", ["ro_one"], (20000, 0, 0), (0, 0, 1), 30)]
    ctx.S.sync(story)
    live = _vertices(m(), "ro_one")
    ctx.S.sync(FIX + ONE)
    ctx.check("rotate: undo brings back the old Placement", m().body("ro_one").Placement.Rotation.Angle == 0
              and _close(m().body("ro_one").Placement.Base, (20000, 0, 0)), m().body("ro_one").Placement)
    ctx.S.sync(story)
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    again = _vertices(m(), "ro_one")
    ctx.check("rotate: reopened, every vertex is where it was to 1e-6 mm", len(again) == len(live)
              and all(_close(p, q) for p, q in zip(again, live)), (again[:2], live[:2]))
    ctx.S.sync(FIX + ONE)
    ctx.check("rotate: undone after reopening, the board is back unturned",
              m().body("ro_one").Placement.Rotation.Angle == 0
              and _vertices(m(), "ro_one")[0] == (20000.0, 0.0, 0.0), m().body("ro_one").Placement)

    # 8. Polar copies (H371, T297):
    #    - 6 over 90 degrees (divide=True, count=5): PartDesign::PolarPattern in Body
    #    - 4 over 360 degrees (divide=True, count=4): PartDesign::PolarPattern in Body
    #    - 5x over 30 degrees (divide=False, count=5): PartDesign::PolarPattern in Body
    #    - overlapping copies: falls back to Draft PolarArray of Links
    #    - component polar array: Draft PolarArray of Links
    #    - panel Number & Angle edits, Move whole polar row, undo, reopen
    spoke = _board("rp_s", "rp_spoke", (25200, 0, 0), size=(80, 20))
    p_90 = spoke + [_rotate("rp_op90", ["rp_spoke"], (25000, 0, 0), (0, 0, 1), 90,
                            copy=True, count=5, divide=True, new_ids=["rp_2", "rp_3", "rp_4", "rp_5", "rp_6"])]

    def polar_6_over_90(st, a, b):
        model = m()
        pp = model.arrays_of(model.body("rp_spoke"))[0]
        from object_properties import inspect as inspect_props
        summary = inspect_props(
            model, "rp_spoke",
            group={"kind": "row", "source": "rp_spoke", "members": ["rp_spoke", "rp_2", "rp_3", "rp_4", "rp_5", "rp_6"]},
        ).get("summary", {})
        arr_sec = next((s for s in summary.get("values", []) if s.get("key") == "array"), {})
        fields = {f["key"]: f for f in arr_sec.get("fields", [])}
        return [ok(st, len(p_90)), only(a, b, {"rp_spoke", "rp_2", "rp_3", "rp_4", "rp_5", "rp_6"}),
                ("makes a PartDesign::PolarPattern with 6 over 90 deg",
                 pp.TypeId == "PartDesign::PolarPattern" and pp.Occurrences == 6 and abs(pp.Angle.Value - 90.0) < 1e-6,
                 (pp.TypeId, pp.Occurrences, pp.Angle)),
                ("6 solids in the Body", len(pp.Shape.Solids) == 6, len(pp.Shape.Solids)),
                ("panel shows editable Number=6 and Angle=90",
                 fields.get("number", {}).get("value") == 6 and fields.get("number", {}).get("edit") is not None
                 and abs(fields.get("angle", {}).get("value", 0) - 90.0) < 1e-6
                 and fields.get("angle", {}).get("edit") is not None, fields)]

    ctx.step("rotate polar: 6 over 90 degrees makes a PartDesign::PolarPattern", FIX + p_90, polar_6_over_90)

    p_360 = spoke + [_rotate("rp_op360", ["rp_spoke"], (25000, 0, 0), (0, 0, 1), 360,
                             copy=True, count=4, divide=True, new_ids=["rp_2", "rp_3", "rp_4"])]
    ctx.step("rotate polar: 4 over 360 degrees makes 4 evenly spaced solids", FIX + p_360, lambda st, a, b: [
        ok(st, 1), only(a, b, {"rp_spoke", "rp_2", "rp_3", "rp_4"}),
        ("PolarPattern Occurrences=4, Angle=360",
         m().arrays_of(m().body("rp_spoke"))[0].Occurrences == 4
         and abs(m().arrays_of(m().body("rp_spoke"))[0].Angle.Value - 360.0) < 1e-6
         and len(m().arrays_of(m().body("rp_spoke"))[0].Shape.Solids) == 4,
         m().arrays_of(m().body("rp_spoke"))[0].Shape.Solids)])

    # Overlapping copies fall back to Draft PolarArray of Links instead of fusing.
    hub = _board("rp_h", "rp_hub", (26000, 0, 0), size=(100, 50))
    p_overlap = hub + [_rotate("rp_ov", ["rp_hub"], (26050, 25, 0), (0, 0, 1), 30,
                               copy=True, count=2, divide=False, new_ids=["rp_h2", "rp_h3"])]
    ctx.step("rotate polar: overlapping copies fall back to a Draft PolarArray of Links", FIX + p_overlap, lambda st, a, b: [
        ok(st, len(p_overlap)), only(a, b, {"rp_hub", "rp_h2", "rp_h3"}),
        ("Draft PolarArray with 3 Link copies",
         getattr(m().arrays_of(m().body("rp_hub"))[0], "SSArrayKind", "") == "polar_link"
         and m().arrays_of(m().body("rp_hub"))[0].NumberPolar == 3,
         m().arrays_of(m().body("rp_hub"))[0].PropertiesList)])

    # Component polar array: a component (App::Link) becomes a Draft PolarArray of Links.
    comp_ops = (_board("rc_a", "rc_1", (27200, 0, 0), size=(60, 20))
                + [{"id": "rc_mc", "type": "make_component", "body": "rc_1", "name": "SpokeComp"}]
                + [_rotate("rc_rot", ["rc_1"], (27000, 0, 0), (0, 0, 1), 60,
                           copy=True, count=2, divide=False, new_ids=["rc_1_2", "rc_1_3"])])
    ctx.step("rotate polar: component makes a Draft PolarArray of Links", FIX + comp_ops, lambda st, a, b: [
        ok(st, len(comp_ops)), only(a, b, {"rc_1", "rc_1_2", "rc_1_3"}),
        ("Draft PolarArray with 3 Link stations",
         getattr(m().arrays_of(m().body("rc_1"))[0], "SSArrayKind", "") == "polar_link"
         and m().arrays_of(m().body("rc_1"))[0].NumberPolar == 3,
         m().arrays_of(m().body("rc_1"))[0].PropertiesList)])

    # Edit Number and Angle, Move the polar row, undo, and reopen.
    edit_ops = p_90 + [
        {"id": "rp_num", "type": "array_number", "body": "rp_spoke", "row": "rp_op90", "number": 4},
        {"id": "rp_ang", "type": "property_edit", "body": "rp_spoke", "object": "PolarPattern",
         "property": "Angle", "value": "120", "mode": "value"},
        {"id": "rp_mv", "type": "move", "targets": ["rp_spoke"], "vector": [0, 500, 0]},
    ]
    ctx.S.sync(FIX + edit_ops)
    ctx.check("rotate polar: Number=4, Angle=120, and Move whole row",
              all(s["status"] == "ok" for s in ctx.S.status())
              and m().arrays_of(m().body("rp_spoke"))[0].Occurrences == 4
              and abs(m().arrays_of(m().body("rp_spoke"))[0].Angle.Value - 120.0) < 1e-6
              and abs(m().body("rp_spoke").Placement.Base.y - 500.0) < 1e-6,
              ctx.S.status())
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("rotate polar: reopen keeps count=4 and angle=120",
              m().arrays_of(m().body("rp_spoke"))[0].Occurrences == 4
              and abs(m().arrays_of(m().body("rp_spoke"))[0].Angle.Value - 120.0) < 1e-6,
              (m().arrays_of(m().body("rp_spoke"))[0].Occurrences, m().arrays_of(m().body("rp_spoke"))[0].Angle))
    ctx.S.sync(FIX + spoke)
    ctx.check("rotate polar: undo removes the polar pattern",
              not m().arrays_of(m().body("rp_spoke")) and "rp_2" not in m().bodies(),
              list(m().bodies()))
    ctx.S.sync(FIX)
