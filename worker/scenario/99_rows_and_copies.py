"""T537 (H762): inside a row, a member's copy is one more point (I136), a piece's copy is on every copy (A73), a
piece off a loose linked copy or a turned row is one shared Body, and Make Unique on a piece takes its board (I135)."""
from scenario.context import ok

RAILS = ["rc_b1", "rc_b2", "rc_b3", "rc_b4"]
TENONS = ["rc_t1", "rc_t2", "rc_t3", "rc_t4"]
LOOSE = ["rc_l1", "rc_l2", "rc_l3"]
TURNED = ["rc_p1", "rc_p2", "rc_p3", "rc_p4"]


def _rect(rid, origin, size=(100, 50)):
    return {"id": rid, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": list(origin)}, "size": list(size)}


def _board(oid, rid, body):
    return {"id": oid, "type": "new_board", "target": {"rect": rid}, "distance": 18, "body": body}


def _tenon(rid, on, point, body, copies):
    return [{"id": rid, "type": "rect", "plane": {"on": {"body": on, "normal": [0, 0, 1], "point": point}},
             "size": [20, 20]},
            {"id": rid + "n", "type": "new_board", "target": {"rect": rid}, "distance": 12, "body": body,
             "support": on, "copies": copies}]


def _taller(oid, body, point, distance=8):
    return {"id": oid, "type": "resize_stock", "distance": distance,
            "target": {"face": {"body": body, "normal": [0, 0, 1], "point": point}}}


def run(ctx):
    model = ctx.S.model
    row = [_rect("rc_r", (9000, 0, 0)), _board("rc_n", "rc_r", RAILS[0]),
           {"id": "rc_row", "type": "move", "targets": [RAILS[0]], "vector": [0, 450, 0], "copy": True, "count": 3,
            "divide": True, "new_ids": RAILS[1:]}]
    piece = row + _tenon("rc_tr", RAILS[0], [9020, 10, 18], TENONS[0], dict(zip(RAILS[1:], TENONS[1:])))

    def boxes(b, ids):
        return [b["boards"].get(i, {}).get("box") for i in ids]

    def size(box):
        return tuple(round(box[k + 3] - box[k], 3) for k in range(3))

    def shifted(box, v):
        return [round(box[k] + v[k % 3], 3) for k in range(6)]

    def near(a, b):
        return all(abs(x - y) < 1e-3 for x, y in zip(a, b))

    def one_more(source, new, offset, was_ids, expect):
        def check(st, a, b):
            added = sorted(set(b["boards"]) - set(was_ids))
            return [ok(st, 1), ("only the new boards", added == sorted(expect), added),
                    ("the copy is where it was put", new in b["boards"]
                     and near(b["boards"][new]["box"], shifted(b["boards"][source]["box"], offset)),
                     (boxes(b, [new]), boxes(b, [source])))]
        return check

    member = {"id": "rc_m", "type": "move", "targets": [RAILS[1]], "vector": [200, 0, 0], "copy": True,
              "detach": True, "new_ids": ["rc_c"]}
    def one_more_no_empty(st, a, b):
        return [*one_more(RAILS[1], "rc_c", [200, 0, 0], RAILS, ["rc_c"])(st, a, b),
                ("extra copy inside row leaves no false empty slot",
                 ctx.S.model.empty_row_slots().get(RAILS[0], []) == [], ctx.S.model.empty_row_slots())]
    ctx.step("copying a board inside a row adds one board (I136)", row + [member],
             one_more_no_empty, affects=set(RAILS) | {"rc_c"})
    moved_off = {"id": "rc_off", "type": "move", "targets": [RAILS[1]], "vector": [-120, 0, 0], "detach": True}
    ctx.step("... moving the real copy off-axis still leaves one dashed empty slot",
             row + [member, moved_off],
             lambda st, a, b: [ok(st, 2), ("one empty slot at slot 1",
                                           ctx.S.model.empty_row_slots().get(RAILS[0]) == [[0.0, 150.0, 0.0]],
                                           ctx.S.model.empty_row_slots())],
             affects=set(RAILS) | {"rc_c"})
    deleted_slot = {"id": "rc_del", "type": "delete", "targets": [RAILS[2]]}
    ctx.step("... deleting a real copy still leaves its dashed empty slot",
             row + [deleted_slot],
             lambda st, a, b: [ok(st, 1), ("one empty slot at slot 2",
                                           ctx.S.model.empty_row_slots().get(RAILS[0]) == [[0.0, 300.0, 0.0]],
                                           ctx.S.model.empty_row_slots())],
             affects=set(RAILS))
    five = {"id": "rc_five", "type": "array_number", "body": RAILS[0], "row": "rc_row", "number": 6,
            "new_ids": ["rc_b5"]}
    def respread(st, a, b):
        ys = [round(x[1], 3) for x in boxes(b, RAILS + ["rc_b5"])]
        return [ok(st, 2), ("five rails share the span", ys == [0.0, 112.5, 225.0, 337.5, 450.0], ys),
                ("the copy stays beside its rail", near(b["boards"]["rc_c"]["box"],
                                                       shifted(b["boards"][RAILS[1]]["box"], [200, 0, 0])),
                 boxes(b, ["rc_c", RAILS[1]]))]
    ctx.step("... and the row, divided over a span, still takes a new count: the copy isn't one of its gaps",
             row + [member, five], respread, affects=set(RAILS) | {"rc_c", "rc_b5"})
    fewer = {"id": "rc_four", "type": "array_number", "body": RAILS[0], "row": "rc_row", "number": 4}
    ctx.step("... and one fewer takes the copy, made last", row + [member, fewer],
             lambda st, a, b: [ok(st, 2), ("the four rails as they were", sorted(b["boards"]) == RAILS, sorted(b["boards"]))],
             affects=set(RAILS) | {"rc_c"})
    withrail = {"id": "rc_m2", "type": "move", "targets": [RAILS[2], TENONS[2]], "vector": [-200, 0, 0],
                "copy": True, "selection": True, "detach": True, "new_ids": ["rc_c2", "rc_ct"]}
    ctx.step("copying a board and its piece inside a row adds one of each", piece + [withrail],
             one_more(TENONS[2], "rc_ct", [-200, 0, 0], RAILS + TENONS, ["rc_c2", "rc_ct"]),
             affects=set(RAILS + TENONS) | {"rc_c2", "rc_ct"})

    turned = {"id": "rc_pt", "type": "rotate", "targets": [TENONS[1]], "centre": [9060, 180, 18], "axis": [0, 0, 1],
              "angle": 180, "copy": True, "count": 2, "detach": True, "new_ids": ["rc_q1", "rc_q2"]}

    def twice(st, a, b):
        added = set(b["boards"]) - set(RAILS + TENONS)
        return [ok(st, 1), ("two polar copies on each of four rails", len(added) == 8, sorted(added))]
    every = {model.linked_pull_id("piece", q, t) for q in ("rc_q1", "rc_q2") for t in TENONS}
    ctx.step("Rotate's polar copies of a piece inside a row are on every copy, count times", piece + [turned], twice,
             affects=set(RAILS + TENONS) | {"rc_q1", "rc_q2"} | every)

    mirrored = {"id": "rc_mi", "type": "mirror", "targets": [TENONS[1]], "new_ids": ["rc_mm"], "group": "rc_ag",
                "plane": {"point": [9050, 0, 0], "normal": [1, 0, 0]}}

    def on_all(st, a, b):
        added = set(b["boards"]) - set(RAILS + TENONS)
        return [ok(st, 1), ("a mirrored piece on every rail", len(added) == 4 and "rc_mm" in added, sorted(added))]
    ctx.step("a mirror inside a row with the window's group id is on every copy", piece + [mirrored], on_all,
             affects=set(RAILS + TENONS) | {"rc_mm"} | {model.linked_pull_id("piece", "rc_mm", t) for t in TENONS})

    unique = {"id": "rc_u", "type": "make_unique", "targets": [TENONS[2]]}
    longer = {"id": "rc_long", "type": "resize_stock", "distance": 30,
              "target": {"face": {"body": RAILS[0], "normal": [1, 0, 0], "point": [9100, 25, 9]}}}

    def alone(st, a, b):
        lengths = [size(x)[0] for x in boxes(b, RAILS)]
        return [ok(st, 3), ("its rail is unique with it", lengths == [130.0, 130.0, 100.0, 130.0], lengths),
                ("the other pieces grow without it", [size(x)[2] for x in boxes(b, TENONS)] == [20.0, 20.0, 12.0, 20.0],
                 boxes(b, TENONS))]
    ctx.step("Make Unique on a piece takes its rail: neither follows the other rails (I135)",
             piece + [unique, longer, _taller("rc_tall", TENONS[0], [9030, 20, 30])], alone,
             affects=set(RAILS + TENONS))

    def one_body(prefix, ids):
        def check(st, a, b):
            heights = [size(x)[2] for x in boxes(b, ids)]
            bodies = [o.Label for o in ctx.S.model.doc.Objects if o.TypeId == "PartDesign::Body"]
            return [("every copy's piece grew from the one edit", heights == [20.0] * len(ids), heights), ok(st, 1),
                    ("one Body for the boards and one for their piece", len(bodies) == 2, bodies)]
        return check
    loose = [_rect("rc_lr", (11000, 0, 0)), _board("rc_ln", "rc_lr", LOOSE[0]),
             {"id": "rc_lc", "type": "move", "targets": [LOOSE[0]], "vector": [200, 0, 0], "copy": True,
              "new_ids": [LOOSE[1]]},
             {"id": "rc_lc2", "type": "move", "targets": [LOOSE[0]], "vector": [0, 200, 0], "copy": True,
              "new_ids": [LOOSE[2]]}]
    loose += _tenon("rc_lt", LOOSE[1], [11220, 10, 18], "rc_lp2", {LOOSE[0]: "rc_lp1", LOOSE[2]: "rc_lp3"})
    ctx.step("a piece off a loose linked copy is one shared piece", loose
             + [_taller("rc_lg", "rc_lp3", [11030, 220, 30])], one_body("rc_l", ["rc_lp1", "rc_lp2", "rc_lp3"]),
             affects=set(LOOSE) | {"rc_lp1", "rc_lp2", "rc_lp3"})
    ring = [_rect("rc_pr", (13100, -25, 0)), _board("rc_pn", "rc_pr", TURNED[0]),
            {"id": "rc_ring", "type": "rotate", "targets": [TURNED[0]], "centre": [13000, 0, 0], "axis": [0, 0, 1],
             "angle": 90, "copy": True, "count": 3, "new_ids": TURNED[1:]}]
    spokes = ["rc_s1", "rc_s2", "rc_s3", "rc_s4"]
    ringed = ring + _tenon("rc_pt2", TURNED[0], [13150, 0, 18], spokes[0], dict(zip(TURNED[1:], spokes[1:])))
    ctx.step("a piece off a turned row is one shared piece", ringed + [_taller("rc_pg", spokes[2], [12840, -10, 30])],
             one_body("rc_p", spokes), affects=set(TURNED + spokes))
    around = {"id": "rc_pm", "type": "move", "targets": [TURNED[1], spokes[1]], "vector": [0, 0, 100], "copy": True,
              "selection": True, "detach": True, "new_ids": ["rc_k", "rc_kp"]}
    ctx.step("copying a member inside a turned row adds one board and piece, standing alone", ringed + [around],
             one_more(spokes[1], "rc_kp", [0, 0, 100], TURNED + spokes, ["rc_k", "rc_kp"]),
             affects=set(TURNED + spokes) | {"rc_k", "rc_kp"})

    # H834: damaged/hand-edited group ids on a copy inside a row get the same refusal as an ordinary copy.
    def refused_groups(was_ids):
        def check(st, a, b):
            last = st[-1]
            return [("refused with ordinary copy message",
                     last["status"] == "failed" and last.get("message") == "each copied assembly needs its own assembly id",
                     last),
                    ("boards unchanged", sorted(b["boards"]) == sorted(was_ids), sorted(b["boards"]))]
        return check

    bad_member = {"id": "rc_bg1", "type": "move", "targets": [RAILS[1]], "vector": [200, 0, 0], "copy": True,
                  "count": 2, "detach": True, "new_ids": ["rc_x1", "rc_x2"], "groups": {"g": ["g1"]}}
    ctx.step("copying a row member with wrong group id count is refused", row + [bad_member],
             refused_groups(RAILS), affects=set(RAILS))
    bad_piece = {"id": "rc_bg2", "type": "move", "targets": [TENONS[1]], "vector": [20, 0, 0], "copy": True,
                 "count": 2, "detach": True, "new_ids": ["rc_px1", "rc_px2"], "groups": {"g": ["g1", "g1"]}}
    ctx.step("copying a piece inside a row with duplicate group ids is refused", piece + [bad_piece],
             refused_groups(RAILS + TENONS), affects=set(RAILS + TENONS))
    bad_turn = {"id": "rc_bg3", "type": "rotate", "targets": [TENONS[1]], "centre": [0, 0, 0], "axis": [0, 0, 1],
                "angle": 90, "copy": True, "count": 1, "detach": True, "new_ids": ["rc_tx1"], "groups": {"g": ["g1", "g2"]}}
    ctx.step("turning a copy of a piece inside a row with wrong group ids is refused (H842)", piece + [bad_turn],
             refused_groups(RAILS + TENONS), affects=set(RAILS + TENONS))
