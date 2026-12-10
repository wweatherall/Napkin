"""T312 (H408): a board's history in Properties, stepped through with `set_board_tip`.

A 100 x 60 x 20 board with a 12 mm circle cut 10 deep in its top and its four top edges rounded at 2 mm has three
shape steps: Rectangle & Pull, Circle cut, Round edges (paint and moves aren't steps). Stepping back moves the Body's
Tip and keeps the later steps in the Body (FreeCAD's own rollback, probes/H405-board-history.py); the board's file
then carries a ghost of the finished shape. Saved rolled back, the file reopens rolled back and steps forward
(William Q2). A length changed, or a cut made, at an earlier step goes in there and the later steps build on it
(William Q1); going forward over a step that no longer fits is refused, naming the step, and the step list says
which one (G10)."""
import math
import os
from contextlib import closing

from naming import ModelNames
from scenario.context import face, ok, only
from session import Session

requires = ()

X, Y = 8500.0, 8500.0
BOARD = [{"id": "bh_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [100, 60]},
         {"id": "bh_p", "type": "new_board", "target": {"rect": "bh_r"}, "distance": 20, "body": "bh"}]
CUT = [{"id": "bh_c", "type": "circle", "plane": {"on": face("bh", (0, 0, 1), (X + 50, Y + 30, 20))}, "radius": 12},
       {"id": "bh_cp", "type": "push_pull", "target": {"rect": "bh_c"}, "distance": -10}]
TOP = [((X, Y, 20), (X + 100, Y, 20)), ((X + 100, Y, 20), (X + 100, Y + 60, 20)),
       ((X, Y + 60, 20), (X + 100, Y + 60, 20)), ((X, Y, 20), (X, Y + 60, 20))]
ROUND = [{"id": "bh_f", "type": "fillet", "radius": 2,
          "targets": [{"body": "bh", "a": list(a), "b": list(b)} for a, b in TOP]}]
PAINT = [{"id": "bh_paint", "type": "set_material", "targets": ["bh"], "material": "black-walnut"}]
MADE = BOARD + CUT + ROUND + PAINT

PLAIN = 100 * 60 * 20.0
HOLE = math.pi * 12 * 12 * 10
ROUNDING = (2 * 2 - math.pi * 2 * 2 / 4) * (2 * 100 + 2 * 60)   # four top edges at 2 mm; the corners differ a little


def tip(oid, step, prev=None):
    op = {"id": oid, "type": "set_board_tip", "body": "bh", "step": step}
    if prev is not None:
        op["prev_step"] = prev
    return op


def steps(s):
    return ModelNames(s.model, s.applied).board_steps(s.model.body("bh"))


def vol(b):
    return b["boards"]["bh"]["vol"]


def run(ctx):
    FIX = ctx.FIX
    ctx_tmp = lambda name: os.path.join(ctx.TESTDIR, name)
    S = lambda: ctx.S

    def listed(st, a, b):
        h = steps(S())
        return [ok(st, len(MADE)),
                ("three shape steps, in William's words; paint isn't one",
                 [x["label"] for x in h["steps"]] == ["Rectangle & Pull", "Circle cut", "Round edges"],
                 h["steps"]),
                ("the details are lengths the window formats",
                 [(x["detail"], x["detail_mm"]) for x in h["steps"]]
                 == [("{0} thick", [20.0]), ("depth {0}", [10.0]), ("radius {0}", [2.0])], h["steps"]),
                ("at the last step, every step active and valid", h["step"] == 3
                 and all(x["active"] and x["valid"] for x in h["steps"]) and h["steps"][2]["tip"], h)]
    ctx.step("history: a board's shape steps", FIX + MADE, listed)

    def back_to_one(st, a, b):
        s = S()
        h = steps(s)
        dfn = s.model.definition(s.model.body("bh"))
        kinds = [o.TypeId for o in dfn.Group if o.TypeId.startswith("PartDesign::")]
        entry = next(e for e in s.export(ctx_tmp("bh_back"))[0] if e["id"] == "bh")
        return [ok(st, len(MADE) + 1), only(a, b, {"bh"}),
                ("the board is its plain stock again", abs(vol(b) - PLAIN) < 1e-6, vol(b)),
                ("the later steps stay in the Body", kinds == ["PartDesign::Pad", "PartDesign::Pocket",
                                                              "PartDesign::Fillet"], kinds),
                ("Tip is the base Pad", dfn.Tip.TypeId == "PartDesign::Pad", dfn.Tip.Name),
                ("step 1 of 3: the later two dimmed", h["step"] == 1
                 and [x["active"] for x in h["steps"]] == [True, False, False] and h["steps"][0]["tip"], h),
                ("the paint stays on the board", b["boards"]["bh"]["mat"] == "black-walnut", b["boards"]["bh"]),
                ("a ghost of the finished board is exported", entry.get("ghost", "").startswith("bh-ghost-"), entry),
                ("no cut is listed on the board while it's back before the cut", entry["cuts"] == [], entry["cuts"])]
    ctx.step("history: back to the first step", FIX + MADE + [tip("bh_t", 1, 3)], back_to_one)

    def forward_again(st, a, b):
        entry = next(e for e in S().export(ctx_tmp("bh_fwd"))[0] if e["id"] == "bh")
        return [ok(st, len(MADE) + 2),
                ("back at the last step the board is whole", abs(vol(b) - (PLAIN - HOLE - ROUNDING)) < 10, vol(b)),
                ("step 3 of 3", steps(S())["step"] == 3, steps(S())),
                ("no ghost at the last step", entry.get("ghost", "") == "", entry.get("ghost"))]
    ctx.step("history: back, then forward to the last step", FIX + MADE + [tip("bh_t", 2, 3), tip("bh_t2", 3, 2)],
             forward_again)

    # A length changed at an earlier step: the later steps build on it when the board goes forward.
    pad = lambda: next(o for o in S().model.definition(S().model.body("bh")).Group if o.TypeId == "PartDesign::Pad")
    S().sync(FIX + MADE)
    pad_name = pad().Name

    def thicker(value):
        return {"id": "bh_e", "type": "property_edit", "body": "bh", "object": pad_name, "property": "Length",
                "value": value, "mode": "value"}

    def edited_early(st, a, b):
        checks = [ok(st, len(MADE) + 2), ("the stock is 30 thick at step 1", abs(vol(b) - PLAIN * 1.5) < 1e-6, vol(b))]
        S().sync(FIX + MADE + [tip("bh_t", 1, 3), thicker("30"), tip("bh_t2", 3, 1)])
        h = steps(S())
        v = S().model.world_shape(S().model.body("bh")).Volume
        checks += [ok(S().status(), len(MADE) + 3),
                   ("forward again, the cut and the rounding are on the thicker board",
                    abs(v - (PLAIN * 1.5 - HOLE - ROUNDING)) < 10 and all(x["valid"] for x in h["steps"]), (v, h))]
        return checks
    ctx.step("history: a length changed at an earlier step", FIX + MADE + [tip("bh_t", 1, 3), thicker("30")],
             edited_early)

    # A cut made at an earlier step goes in there, before the later steps (William Q1).
    square = [{"id": "bh_sq", "type": "rect", "size": [10, 10],
               "plane": {"on": face("bh", (0, 0, 1), (X + 5, Y + 5, 20))}},
              {"id": "bh_sqp", "type": "push_pull", "target": {"rect": "bh_sq"}, "distance": -5}]

    def inserted(st, a, b):
        h = steps(S())
        checks = [ok(st, len(MADE) + 3),
                  ("the new cut is step 2 of 4, and Tip", [x["label"] for x in h["steps"]]
                   == ["Rectangle & Pull", "Rectangle cut", "Circle cut", "Round edges"] and h["step"] == 2, h),
                  ("the board shows the stock and the new cut only", abs(vol(b) - (PLAIN - 500)) < 1e-3, vol(b))]
        S().sync(FIX + MADE + [tip("bh_t", 1, 3)] + square + [tip("bh_t2", 4, 2)])
        v = S().model.world_shape(S().model.body("bh")).Volume
        checks += [ok(S().status(), len(MADE) + 4),
                   ("forward, every cut and the rounding", abs(v - (PLAIN - HOLE - 500 - ROUNDING)) < 10, v)]
        return checks
    ctx.step("history: a cut made at an earlier step", FIX + MADE + [tip("bh_t", 1, 3)] + square, inserted)

    # A step that no longer fits: refused going forward, naming it; the list says which one while rolled back.
    def broken(st, a, b):
        h = steps(S())
        checks = [ok(st, len(MADE) + 2),
                  ("the edit at step 1 lands", abs(vol(b) - PLAIN / 20) < 1e-6, vol(b)),
                  ("the rounding is marked as not fitting, with FreeCAD's reason",
                   not h["steps"][2]["valid"] and h["steps"][2]["error"] != "", h["steps"])]
        S().sync(FIX + MADE + [tip("bh_t", 1, 3), thicker("1"), tip("bh_t2", 3, 1)])
        last = S().status()[-1]
        checks += [("going forward over it is refused, naming the step", last["status"] != "ok"
                    and "Step 3 of" in (last.get("message") or "") and "Round edges" in last["message"], last),
                   ("and leaves the board where it was", steps(S())["step"] == 1, steps(S()))]
        return checks
    ctx.step("history: a later step that no longer fits", FIX + MADE + [tip("bh_t", 1, 3), thicker("1")], broken)

    # Saved rolled back, the file reopens rolled back, with its ghost, and steps forward (William Q2).
    path = ctx_tmp("bh_saved.FCStd")
    rolled = MADE + [tip("bh_t", 2, 3)]
    with closing(Session(path, fresh=True)) as s:
        s.sync(rolled)
        s.save()
    with closing(Session(path)) as s:
        h = steps(s)
        entry = next(e for e in s.export(os.path.dirname(path))[0] if e["id"] == "bh")
        ctx.check("history: reopened rolled back, at step 2 of 3", h["step"] == 2
                  and [x["active"] for x in h["steps"]] == [True, True, False], h)
        ctx.check("history: reopened rolled back, with the ghost", entry.get("ghost", "").startswith("bh-ghost-"), entry)
        s.sync(rolled + [tip("bh_t2", 3, 2)])
        v = s.model.world_shape(s.model.body("bh")).Volume
        ctx.check("history: reopened, steps forward to the finished board",
                  s.status()[-1]["status"] == "ok" and steps(s)["step"] == 3 and abs(v - (PLAIN - HOLE - ROUNDING)) < 10, v)

    # A row's copy doesn't roll back on its own.
    row = BOARD + [{"id": "bh_row", "type": "move", "targets": ["bh"], "copy": True, "vector": [0, 100, 0], "count": 2,
                    "new_ids": ["bh2", "bh3"], "detach": False}]
    ctx.step("history: a row's copy is refused", FIX + row + [
        {"id": "bh_t", "type": "set_board_tip", "body": "bh2", "step": 1}], lambda st, a, b: [
        ("refused, saying why", st[-1]["status"] != "ok" and "row" in (st[-1].get("message") or ""), st[-1])])
