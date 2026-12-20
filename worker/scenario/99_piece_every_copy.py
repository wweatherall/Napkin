"""A73 (H665): inside a row, an edit of the copy you're in reaches every copy, whatever made it. A separate piece
pulled inside joins the row's definition (an App::Part of the board and the piece), so FreeCAD's array repeats it;
later edits of the piece, a joined pull, a cut, a mirror, Make Unique and a new count all go through that. The rail
is attached to one post and fitted to another, as William's rails were (bundle 2026-12-19 203707), so no board may
move when its row changes form. From outside the row a piece still lands once (A52). Each step is one undo; the
piece's step is also saved and reopened (P42)."""
import copy
import math
from scenario.context import ok, on_rect, reopened_snapshot, snap

requires = ()

RAILS = ["pe_rail0", "pe_rail1", "pe_rail2", "pe_rail3"]
TENONS = ["pe_ten0", "pe_ten1", "pe_ten2", "pe_ten3"]
BASE = [
    {"id": "pe_ra", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [5000, 5000, 0]}, "size": [50, 50]},
    {"id": "pe_a", "type": "new_board", "target": {"rect": "pe_ra"}, "distance": 900, "body": "pe_postA"},
    {"id": "pe_rb", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [5500, 5000, 0]}, "size": [50, 50]},
    {"id": "pe_b", "type": "new_board", "target": {"rect": "pe_rb"}, "distance": 900, "body": "pe_postB"},
    {"id": "pe_rr", "type": "rect", "corner": [0, -150], "size": [50, 150],
     "plane": {"on": {"body": "pe_postA", "normal": [1, 0, 0], "point": [5050, 5000, 900]}}},
    {"id": "pe_rail", "type": "new_board", "target": {"rect": "pe_rr"}, "distance": 300, "body": RAILS[0],
     "support": "pe_postA", "fit": {"target_body": "pe_postB", "fit_mode": 0,
                                    "face": {"normal": [-1, 0, 0], "point": [5500, 5000, 900]}}},
    {"id": "pe_row", "type": "move", "targets": [RAILS[0]], "vector": [0, 0, -600], "copy": True, "count": 3,
     "divide": True, "new_ids": RAILS[1:]},
]
Z = [0, -200, -400, -600]       # each rail's place below the first


def drawn(rid, on):
    """A 60 × 20 rectangle in the middle of rail `on`'s front face."""
    z = 825 + Z[RAILS.index(on)]
    return on_rect(rid, on, [0, -1, 0], [5250, 5000, z], [60, 20])


def tenon(on=RAILS[0], **more):
    return [drawn("pe_tr", on), {"id": "pe_ten", "type": "new_board", "target": {"rect": "pe_tr"}, "distance": 30,
                                 "body": TENONS[RAILS.index(on)], "support": on,
                                 "copies": {r: t for r, t in zip(RAILS, TENONS) if r != on}, **more}]


def run(ctx):
    def boxes(b, ids):
        return [b["boards"].get(i, {}).get("box") for i in ids]

    def rails_kept(_a, b):
        return ("no rail moved or changed", boxes(b, RAILS) == boxes(row, RAILS), (boxes(row, RAILS), boxes(b, RAILS)))

    def one_per_rail(b, ids=TENONS, rails=RAILS, size=None):
        found = [b["boards"].get(t) for t in ids]
        rails_at = [b["boards"][r]["box"] for r in rails]
        offsets = {tuple(round(p["box"][k] - r[k], 3) for k in range(6)) for p, r in zip(found, rails_at) if p}
        sizes = {tuple(round(p["box"][k + 3] - p["box"][k], 3) for k in range(3)) for p in found if p}
        return [("a piece on every rail", all(found), [t for t, p in zip(ids, found) if not p]),
                ("each piece sits at the same place on its own rail", len(offsets) == 1, offsets),
                *([("the pieces are " + "×".join(map(str, size)), sizes == {size}, sizes)] if size else [])]

    model = ctx.S.model
    base = ctx.FIX + BASE
    every = set(RAILS) | set(TENONS)
    row = {}

    def the_row(st, a, b):
        row.update(copy.deepcopy(b))
        return [ok(st, len(BASE)), ("four rails", all(r in b["boards"] for r in RAILS), sorted(b["boards"]))]
    ctx.step("a row of a rail attached to one post and fitted to another", base, the_row,
             affects={*RAILS, "pe_postA", "pe_postB"})
    with_tenon = base + tenon()

    def pulled(st, a, b):
        checks = [ok(st, 2), rails_kept(a, b), *one_per_rail(b, size=(60.0, 30.0, 20.0))]
        reopened, _ = reopened_snapshot(ctx.S, ctx.TESTDIR)
        checks.append(("saved and reopened, the same", reopened["boards"] == b["boards"],
                       {k: (b["boards"].get(k), reopened["boards"].get(k)) for k in set(b["boards"]) | set(reopened["boards"])
                        if b["boards"].get(k) != reopened["boards"].get(k)}))
        return checks

    ctx.step("inside a row of an attached, fitted rail: a separate piece on every rail", with_tenon, pulled,
             affects=every)
    ctx.step("drawn on another rail of the row, the same", base + tenon(RAILS[2]),
             lambda st, a, b: [ok(st, 2), rails_kept(a, b), *one_per_rail(b, size=(60.0, 30.0, 20.0))],
             affects=every)
    grow = {"id": "pe_grow", "type": "resize_stock", "distance": 10, "target": {"face": {
        "body": TENONS[3], "normal": [0, -1, 0], "point": [5250, 4970, 825 + Z[3]]}}}
    ctx.step("a later pull on one copy's piece lengthens every piece", with_tenon + [grow],
             lambda st, a, b: [ok(st, 3), rails_kept(a, b), *one_per_rail(b, size=(60.0, 40.0, 20.0))],
             affects=every)
    cut = [on_rect("pe_cr", RAILS[1], [0, 0, 1], [5300, 5010, 700], [20, 20]),
           {"id": "pe_cut", "type": "push_pull", "target": {"rect": "pe_cr"}, "distance": -10}]

    def cut_all(st, a, b):
        vols = {b["boards"][r]["vol"] for r in RAILS}
        return [ok(st, 4), ("every rail has the cut", len(vols) == 1 and vols != {row["boards"][RAILS[0]]["vol"]},
                            vols), *one_per_rail(b)]
    ctx.step("a cut into one rail reaches every rail, the pieces stay", with_tenon + cut, cut_all, affects=every)
    joined = [drawn("pe_jr", RAILS[0]),
              {"id": "pe_join", "type": "push_pull", "target": {"rect": "pe_jr"}, "distance": 30}]
    ctx.step("a joined pull (Option) inside the row reaches every rail", base + joined,
             lambda st, a, b: [ok(st, 2), ("every rail grew", len({b["boards"][r]["vol"] for r in RAILS}) == 1
                                          and b["boards"][RAILS[3]]["vol"] > row["boards"][RAILS[3]]["vol"],
                                          boxes(b, RAILS))], affects=set(RAILS))
    unique = {"id": "pe_unique", "type": "make_unique", "targets": [RAILS[2]]}
    ctx.step("Make Unique on a middle rail keeps it, and its piece, where they were", with_tenon + [unique],
             lambda st, a, b: [ok(st, 3), *one_per_rail(b),
                               rails_kept(a, b)], affects=every)
    recount = {"id": "pe_count", "type": "array_number", "body": RAILS[0], "row": "pe_row", "number": 5,
               "new_ids": ["pe_rail4"]}

    def five(st, a, b):
        new = sorted(set(b["boards"]) - set(row["boards"]) - every)
        piece = [n for n in new if n != "pe_rail4"]
        last = (b["boards"].get("pe_rail4") or {}).get("box")
        return [ok(st, 3), ("a fifth rail with its own piece", "pe_rail4" in new and len(piece) == 1, new),
                ("the row still spans what it was divided over: the fifth rail where the fourth was",
                 last == row["boards"][RAILS[3]]["box"], (last, row["boards"][RAILS[3]]["box"])),
                *(one_per_rail(b, TENONS + piece, RAILS + ["pe_rail4"]) if len(piece) == 1 else [])]
    fifth = model.linked_pull_id("piece", TENONS[3], "pe_rail4")
    ctx.step("a new count adds a rail with its piece", with_tenon + [recount], five, affects=every | {"pe_rail4", fifth})
    mirror = {"id": "pe_mirror", "type": "mirror", "targets": [TENONS[0]], "new_ids": ["pe_back0"],
              "plane": {"normal": [0, 1, 0], "point": [5000, 5025, 0]}, "group": "pe_mg"}

    def mirrored(st, a, b):
        new = sorted(set(b["boards"]) - set(row["boards"]) - every)
        return [ok(st, 3), ("a mirrored piece on every rail", len(new) == 4 and "pe_back0" in new, new),
                *(one_per_rail(b, sorted(new, key=lambda n: -b["boards"][n]["box"][2])) if len(new) == 4 else [])]
    backs = {"pe_back0", *(model.linked_pull_id("piece", "pe_back0", t) for t in TENONS[1:])}
    ctx.step("a mirror of the piece inside the row is on every rail", with_tenon + [mirror], mirrored,
             affects=every | backs)
    outside = [drawn("pe_or", RAILS[1]),
               {"id": "pe_out", "type": "new_board", "target": {"rect": "pe_or"}, "distance": 30,
                "body": "pe_once", "outside": True}]
    ctx.step("from outside the row, a piece lands once (A52)", base + outside,
             lambda st, a, b: [ok(st, 2), ("one new board", sorted(set(b["boards"]) - set(row["boards"]))
                                           == ["pe_once"], sorted(set(b["boards"]) - set(row["boards"])))],
             affects={"pe_once"})

    # The challenger's cases (ec053b0a): a mirror of the board made before its row mirrored the whole row and still
    # does once the row becomes a Part; a straight Draft row started from a loose linked copy takes a new count.
    pre = {"id": "pe_premirror", "type": "mirror", "targets": [RAILS[0]], "new_ids": ["pe_pre"],
           "plane": {"normal": [0, 1, 0], "point": [5000, 4900, 0]}, "group": "pe_pg"}
    mirrored_row = ctx.FIX + BASE[:-1] + [pre, BASE[-1]]
    # A mirror of a board that later becomes a LinearPattern row reflects the whole row: a compound of four, which
    # the step invariants call invalid (it was so before H665). Only this check's own questions apply to it.
    with ctx.not_checking():
        ctx.S.sync(mirrored_row)
        was = (snap(ctx.S)["boards"].get("pe_pre") or {}).get("box")
        ctx.S.sync(mirrored_row + tenon())
        st, b = ctx.S.status(), snap(ctx.S)
        box = (b["boards"].get("pe_pre") or {}).get("box")
        ctx.check("a mirror made before its board's row still spans every rail after a piece inside it",
                  bool(was and box) and all(abs(box[k] - was[k]) < 1e-6 for k in (0, 2, 3, 5))
                  and all(e["status"] == "ok" for e in st), (was, box))
        defs = [getattr(model.definition(model.body(i)), "Name", None) for i in ("pe_pre", RAILS[0])]
        ctx.check("... and its board is still the rail (its wood, its definition)", defs[0] == defs[1], defs)
        ctx.S.sync(base)
    loose = [{"id": "pe_lr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [7000, 5000, 0]}, "size": [100, 50]},
             {"id": "pe_l", "type": "new_board", "target": {"rect": "pe_lr"}, "distance": 18, "body": "pe_l1"},
             {"id": "pe_lc", "type": "move", "targets": ["pe_l1"], "vector": [-150, 0, 0], "copy": True,
              "new_ids": ["pe_l0"]},
             {"id": "pe_lrow", "type": "move", "targets": ["pe_l1"], "vector": [450, 0, 0], "copy": True, "count": 3,
              "new_ids": ["pe_l2", "pe_l3", "pe_l4"]}]
    loose_pieces = ["pe_lt1", "pe_lt2", "pe_lt3", "pe_lt4"]
    lpiece = [on_rect("pe_ltr", "pe_l1", [0, 0, 1], [7020, 5010, 18], [20, 20]),
              {"id": "pe_lten", "type": "new_board", "target": {"rect": "pe_ltr"}, "distance": 12, "body": "pe_lt1",
               "support": "pe_l1", "copies": {"pe_l2": "pe_lt2", "pe_l3": "pe_lt3", "pe_l4": "pe_lt4"}}]
    lcount = {"id": "pe_lcount", "type": "array_number", "body": "pe_l1", "row": "pe_lrow", "number": 5,
              "new_ids": ["pe_l5"]}
    lfifth = model.linked_pull_id("piece", "pe_lt4", "pe_l5")
    lrow = ["pe_l1", "pe_l2", "pe_l3", "pe_l4"]
    ctx.step("a row started from a loose linked copy, with a piece on every board, takes a new count",
             base + loose + lpiece + [lcount],
             lambda st, a, b: [ok(st, len(loose) + 3), *one_per_rail(b, loose_pieces + [lfifth], lrow + ["pe_l5"])],
             affects={"pe_l0", *lrow, "pe_l5", *loose_pieces, lfifth})

    # H675: what H665 left landing once, and the challenger's unique rail (William, 2026-12-20: "I am a little worried
    # about what the challenger found in ... the tenon job").
    def reopens(b):
        reopened, _ = reopened_snapshot(ctx.S, ctx.TESTDIR)
        return ("saved and reopened, the same", reopened["boards"] == b["boards"],
                {k: (b["boards"].get(k), reopened["boards"].get(k)) for k in set(b["boards"]) | set(reopened["boards"])
                 if b["boards"].get(k) != reopened["boards"].get(k)})

    def unique_five(st, a, b):
        new = sorted(set(b["boards"]) - set(row["boards"]) - every)
        piece = [n for n in new if n != "pe_rail4"]
        return [ok(st, 4), ("a fifth rail with its piece", len(piece) == 1, new),
                *(one_per_rail(b, TENONS + piece, RAILS + ["pe_rail4"]) if len(piece) == 1 else []), reopens(b)]
    ctx.step("a unique rail keeps its piece with it when the row's count changes (the challenger's case)",
             with_tenon + [unique, recount], unique_five, affects=every | {"pe_rail4", fifth})
    grow2 = {"id": "pe_grow2", "type": "resize_stock", "distance": 10, "target": {"face": {
        "body": TENONS[1], "normal": [0, -1, 0], "point": [5250, 4970, 825 + Z[1]]}}}
    def kept_unique(b):
        """The unique rail's piece: 30 long, not 40, where a grown piece's far end isn't."""
        def off(t, r):
            return [round(b["boards"][t]["box"][k] - b["boards"][r]["box"][k], 3) for k in range(6)]
        grown, mine = off(TENONS[0], RAILS[0]), off(TENONS[2], RAILS[2])
        return ("the unique rail's piece rides its rail, as it was", mine == [*grown[:1], grown[1] + 10, *grown[2:]],
                (grown, mine))
    ctx.step("... and when a linked piece grows first: the unique rail's piece stays as it was, on its rail",
             with_tenon + [unique, grow2, recount],
             lambda st, a, b: [ok(st, 5), *one_per_rail(b, TENONS[:2] + TENONS[3:], RAILS[:2] + RAILS[3:],
                                                        size=(60.0, 40.0, 20.0)), kept_unique(b)],
             affects=every | {"pe_rail4", fifth})
    off = {"id": "pe_off", "type": "move", "targets": [RAILS[2]], "vector": [0, 80, 0], "detach": True}

    def moved_off(st, a, b):
        was = boxes(row, RAILS)
        now = boxes(b, RAILS)
        moved = [[*w[:1], w[1] + 80, *w[2:4], w[4] + 80, *w[5:]] for w in was[2:3]]
        return [ok(st, 1), ("the other rails stay where they were", now[:2] + now[3:] == was[:2] + was[3:],
                            (was, now)),
                ("the moved rail moved by 80 only", bool(now[2]) and all(abs(x - y) < 1e-6
                                                                          for x, y in zip(now[2], moved[0])),
                 (now[2], moved))]
    ctx.step("an off-axis move of one rail of an attached, fitted row moves only that rail", base + [off], moved_off,
             affects=set(RAILS))
    copy_ids = ["pe_c1"]
    copied = {"id": "pe_copy", "type": "move", "targets": [TENONS[1]], "vector": [-100, 0, 0], "copy": True,
              "count": 1, "detach": True, "new_ids": copy_ids}
    copies_of = {model.linked_pull_id("piece", "pe_c1", t) for t in TENONS if t != TENONS[1]}

    def copied_in(st, a, b):
        new = sorted(set(b["boards"]) - set(row["boards"]) - every, key=lambda n: -b["boards"][n]["box"][2])
        return [ok(st, 3), ("a copy on every rail", len(new) == 4 and "pe_c1" in new, new),
                *(one_per_rail(b, new, size=(60.0, 30.0, 20.0)) if len(new) == 4 else []), reopens(b)]
    ctx.step("Move's copy of a piece inside the row is on every rail", with_tenon + [copied], copied_in,
             affects=every | {"pe_c1"} | copies_of)
    turned = {"id": "pe_turn", "type": "rotate", "targets": [TENONS[3]], "centre": [5280, 4970, 815 + Z[3]],
              "axis": [0, 1, 0], "angle": 90, "copy": True, "detach": True, "new_ids": ["pe_q3"]}
    turned_of = {model.linked_pull_id("piece", "pe_q3", t) for t in TENONS[:3]}
    ctx.step("Rotate's copy of a piece inside the row is on every rail",
             with_tenon + [turned], lambda st, a, b: [ok(st, 3), *one_per_rail(
                 b, sorted(set(b["boards"]) - set(row["boards"]) - every, key=lambda n: -b["boards"][n]["box"][2]),
                 size=(20.0, 30.0, 60.0))], affects=every | {"pe_q3"} | turned_of)
    lm = [{"id": "pe_mr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [7000, 6000, 0]}, "size": [100, 50]},
          {"id": "pe_m", "type": "new_board", "target": {"rect": "pe_mr"}, "distance": 18, "body": "pe_m1"},
          {"id": "pe_mc", "type": "move", "targets": ["pe_m1"], "vector": [200, 0, 0], "copy": True, "new_ids": ["pe_m2"]},
          {"id": "pe_mc2", "type": "move", "targets": ["pe_m1"], "vector": [0, 200, 0], "copy": True,
           "new_ids": ["pe_m3"]}]
    loose_on = [on_rect("pe_mtr", "pe_m2", [0, 0, 1], [7230, 6020, 18], [20, 20]),
                {"id": "pe_mt", "type": "new_board", "target": {"rect": "pe_mtr"}, "distance": 12, "body": "pe_mt2",
                 "support": "pe_m2", "copies": {"pe_m1": "pe_mt1", "pe_m3": "pe_mt3"}}]
    loose_grow = {"id": "pe_mg", "type": "resize_stock", "distance": 7, "target": {"face": {
        "body": "pe_m3", "normal": [0, 0, 1], "point": [7080, 6240, 18]}}}

    def on_loose(n):
        def check(st, a, b):
            out = [ok(st, n), *one_per_rail(b, ["pe_mt1", "pe_mt2", "pe_mt3"], ["pe_m1", "pe_m2", "pe_m3"],
                                            size=(20.0, 20.0, 12.0))]
            return out + [reopens(b)] if n == 2 else out
        return check
    loose_all = {"pe_m1", "pe_m2", "pe_m3", "pe_mt1", "pe_mt2", "pe_mt3"}
    ctx.step("a separate piece on a loose linked copy is on every copy", base + lm + loose_on, on_loose(2),
             affects=loose_all)
    ctx.step("... and rides every copy's face when the board grows", base + lm + loose_on + [loose_grow],
             on_loose(3), affects=loose_all)
    POLAR = ["pe_p1", "pe_p2", "pe_p3", "pe_p4"]
    PT = ["pe_pt1", "pe_pt2", "pe_pt3", "pe_pt4"]
    polar = [{"id": "pe_pr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [8100, 7975, 0]}, "size": [100, 50]},
             {"id": "pe_p", "type": "new_board", "target": {"rect": "pe_pr"}, "distance": 18, "body": POLAR[0]},
             {"id": "pe_prow", "type": "rotate", "targets": [POLAR[0]], "centre": [8000, 8000, 0], "axis": [0, 0, 1],
              "angle": 90, "copy": True, "count": 3, "new_ids": POLAR[1:]}]
    polar_on = [on_rect("pe_ptr", POLAR[1], [0, 0, 1], [8000, 8150, 18], [20, 20]),
                {"id": "pe_pt", "type": "new_board", "target": {"rect": "pe_ptr"}, "distance": 12, "body": PT[1],
                 "support": POLAR[1], "copies": {r: t for r, t in zip(POLAR, PT) if r != POLAR[1]}}]
    polar_count = {"id": "pe_pcount", "type": "array_number", "body": POLAR[0], "row": "pe_prow", "number": 5,
                   "new_ids": ["pe_p5"]}

    def on_turned(st, a, b):
        found = [b["boards"].get(t) for t in PT]
        heights = {tuple(round(p["box"][k], 3) for k in (2, 5)) for p in found if p}
        return [ok(st, 2), ("a piece on every board of the turned row", all(found), [t for t, p in zip(PT, found) if not p]),
                ("each on its board's top", heights == {(18.0, 30.0)}, heights), reopens(b)]
    ctx.step("a separate piece inside a turned row is on every board", base + polar + polar_on, on_turned,
             affects=set(POLAR) | set(PT))
    p5 = model.linked_pull_id("piece", PT[3], "pe_p5")
    ctx.step("... and a new count of the turned row gives the new board its piece", base + polar + polar_on + [polar_count],
             lambda st, a, b: [ok(st, 3), ("the fifth board has its piece", p5 in b["boards"] and "pe_p5" in b["boards"],
                                           sorted(set(b["boards"]) - set(row["boards"])))],
             affects=set(POLAR) | set(PT) | {"pe_p5", p5})
    round_row = copy.deepcopy(polar)
    round_row[2].update(angle=360, count=4, divide=True)
    round_unique = {"id": "pe_pmu", "type": "make_unique", "targets": [POLAR[2]]}
    round_count = {"id": "pe_prc", "type": "array_number", "body": POLAR[0], "row": "pe_prow", "number": 6,
                   "new_ids": ["pe_p5", "pe_p6"]}

    def round_recounted(st, a, b):
        def centre(i):
            bx = b["boards"][i]["box"]
            return [round((bx[k] + bx[k + 3]) / 2, 3) for k in (0, 1)]
        want = [round(8000 + 150 * math.cos(math.radians(120)), 3), round(8000 + 150 * math.sin(math.radians(120)), 3)]
        p3, t3 = b["boards"][POLAR[2]]["box"], b["boards"][PT[2]]["box"]
        return [ok(st, 4), ("the unique board turns with its slot to 120°", centre(POLAR[2]) == want, (centre(POLAR[2]), want)),
                ("the next board takes 180°, not the unique one's place", centre(POLAR[3]) == [7850.0, 8000.0],
                 centre(POLAR[3])),
                ("its piece rides it", t3[0] >= p3[0] - 1e-6 and t3[3] <= p3[3] + 1e-6 and abs(t3[2] - p3[5]) < 1e-6,
                 (p3, t3)), reopens(b)]
    piece5 = model.linked_pull_id("piece", PT[3], "pe_p5")        # each new copy's piece is named from the last
    ctx.step("a unique board of a round turned row keeps its slot when the row is recounted (H675 challenge)",
             base + round_row + polar_on + [round_unique, round_count], round_recounted,
             affects=set(POLAR) | set(PT) | {"pe_p5", "pe_p6", piece5, model.linked_pull_id("piece", piece5, "pe_p6")})
    loose_unique = {"id": "pe_mu", "type": "make_unique", "targets": ["pe_m2"]}
    unique_grow = {"id": "pe_mug", "type": "resize_stock", "distance": 7, "target": {"face": {
        "body": "pe_m2", "normal": [0, 0, 1], "point": [7280, 6040, 18]}}}

    def loose_unique_grew(st, a, b):
        m2, t2 = b["boards"]["pe_m2"]["box"], b["boards"]["pe_mt2"]["box"]
        others = [b["boards"][t]["box"][2] for t in ("pe_mt1", "pe_mt3")]
        return [ok(st, 4), ("the unique copy's piece rides its face as it grows", abs(t2[2] - m2[5]) < 1e-6, (m2, t2)),
                ("the linked copies' pieces stay", others == [18.0, 18.0], others), reopens(b)]
    ctx.step("Make Unique on a loose copy takes its piece along, riding the unique board",
             base + lm + loose_on + [loose_unique, unique_grow], loose_unique_grew, affects=loose_all)
    station_aid = model.linked_pull_id("assembly", TENONS[0], RAILS[1])
    row_copy = {"id": "pe_rcopy", "type": "move", "targets": [RAILS[1], TENONS[1]], "selection": True,
                "vector": [0, 300, 0], "copy": True, "count": 1, "new_ids": ["pe_k1", "pe_k2"],
                "groups": {station_aid: "pe_ka"}}
    ctx.step("a copy of one of the row's boards and its piece from outside: two boards, the row as it was",
             with_tenon + [row_copy],
             lambda st, a, b: [ok(st, 3), ("two new boards", sorted(set(b["boards"]) - set(row["boards"]) - every)
                                           == ["pe_k1", "pe_k2"], sorted(set(b["boards"]) - set(row["boards"])))],
             affects=every | {"pe_k1", "pe_k2"})
    whole_mirror = {"id": "pe_wm", "type": "mirror", "targets": RAILS + TENONS,
                    "new_ids": [f"pe_wm{i}" for i in range(8)],
                    "plane": {"normal": [0, 1, 0], "point": [5000, 5300, 0]}}

    def whole_mirrored(st, a, b):
        new = sorted(set(b["boards"]) - set(row["boards"]) - every)
        def flipped(bx):        # across y = 5300
            return [bx[0], round(10600 - bx[4], 3), bx[2], bx[3], round(10600 - bx[1], 3), bx[5]]
        pairs = [(flipped(b["boards"][s]["box"]), [round(v, 3) for v in b["boards"][m]["box"]])
                 for s, m in zip(RAILS + TENONS, whole_mirror["new_ids"]) if m in b["boards"]]
        return [ok(st, 3), ("the row mirrored once: eight new boards, none added to the row's stations",
                            new == sorted(whole_mirror["new_ids"]), new),
                ("each mirror is its board's mirror image, pieces off the station's corner included (H675 challenge)",
                 len(pairs) == 8 and all(f == m for f, m in pairs), [p for p in pairs if p[0] != p[1]])]
    ctx.step("the whole row mirrored from outside is mirrored once, not into every station", with_tenon + [whole_mirror],
             whole_mirrored, affects=every | set(whole_mirror["new_ids"]))
