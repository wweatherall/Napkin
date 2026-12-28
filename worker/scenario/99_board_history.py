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
from object_properties import inspect
from scenario.context import diff, face, ok, only, reopened_snapshot, snap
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
        # Fixed (the stock made thick enough again), the same click is tried afresh and goes through (H425, William:
        # "you change something that makes it now possible. It shouldn't still be red.").
        fixed = dict(thicker("20"), id="bh_e2")
        S().sync(FIX + MADE + [tip("bh_t", 1, 3), thicker("1"), fixed, tip("bh_t3", 3, 1)])
        h = steps(S())
        v = S().model.world_shape(S().model.body("bh")).Volume
        checks += [ok(S().status(), len(MADE) + 4),
                   ("refused, then fixed, then clicked again: the board goes to step 3, every step fits",
                    h["step"] == 3 and all(x["valid"] for x in h["steps"])
                    and abs(v - (PLAIN - HOLE - ROUNDING)) < 10, (h, v))]
        return checks
    ctx.step("history: a later step that no longer fits", FIX + MADE + [tip("bh_t", 1, 3), thicker("1")], broken)

    stepped_back_edit(ctx, square, thicker)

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

    # A station selects the shared input step while the native pattern keeps every copy.
    row = BOARD + CUT + [{"id": "bh_row", "type": "move", "targets": ["bh"], "copy": True, "vector": [0, 100, 0], "count": 2,
                    "new_ids": ["bh2", "bh3"], "detach": False}]
    def row_rolled(st, before, after):
        ids = ("bh", "bh2", "bh3")
        histories = [inspect(S().model, bid)["summary"] for bid in ids]
        return [ok(st, len(row) + 1),
                ("all stations have the stock volume", all(abs(after["boards"][bid]["vol"] - PLAIN) < 1
                                                          for bid in ids), [after["boards"][bid]["vol"] for bid in ids]),
                ("every station shows step 1 of 2", all(h["step"] == 1 and len(h["steps"]) == 2 for h in histories),
                 [h["steps"] for h in histories])]
    ctx.step("history: a station steps the row back", FIX + row + [
        dict(tip("bh_t", 1, 2), body="bh2")], row_rolled, affects=("bh", "bh2", "bh3"))

    shared_history(ctx)
    edges_kept(ctx)
    apply_just_one(ctx)


def shared_history(ctx):
    component = dict(id="bh_comp", type="make_component", body="bh", name="Rail")
    copies = dict(id="bh_row", type="move", targets=["bh"], new_ids=["bh2", "bh3"], vector=[0, 180, 0],
                  copy=True, count=2)
    polar = dict(id="bh_polar", type="rotate", targets=["bh"], new_ids=["bh2", "bh3"], centre=[X - 70, Y, 0],
                 axis=[0, 0, 1], angle=90, copy=True, count=2)
    nudge = dict(id="bh_move", type="move", targets=["bh2"], vector=[7, 0, 0], detach=True)
    mirror = dict(id="bh_m", type="mirror", targets=["bh"], new_ids=["bh2"], group="bh_group",
                  plane=dict(normal=[0, 1, 0], point=[0, Y + 150, 0]))
    cases = {"body": [], "link": [dict(copies, count=1, new_ids=["bh2"])], "mirror": [mirror],
             "linear_station": [copies], "ortho_station": [component, copies], "point_station": [copies, nudge],
             "polar_station": [polar], "polar_link_station": [component, polar]}
    for kind, relationship in cases.items():
        ops = BOARD + CUT + relationship
        path = os.path.join(ctx.TESTDIR, f"shared-history-{kind}.FCStd")
        with closing(Session(path, fresh=True)) as s:
            s.sync(ops)
            before = snap(s)
            bid = "bh2" if relationship else "bh"
            ctx.check(f"{kind}: the fixture makes this kind", s.model.board(s.model.body(bid)).kind == kind, s.status())
            panel = inspect(s.model, bid)["summary"]
            field = next(f for section in panel["values"] for f in section["fields"] if f["key"] == "shape.length")
            target = field["edit"]
            resize = dict(id="bh_resize", type="property_edit", body=bid, object=target["object"],
                          property=target["property"], expected=target["expected"], value="110", mode="value")
            back = dict(tip("bh_tip", 1, 2), body=bid)
            x = next(f for section in panel["values"] for f in section["fields"] if f["key"] == "position.x")
            edits = [resize, back]
            if kind in ("polar_station", "polar_link_station"):
                ctx.check(f"{kind}: the position field explains the row angle", x["edit"] is None
                          and "Angle" in x["source"], x)
            elif x["edit"].get("type") == "move":
                move = x["edit"]
                edits.append(dict(id="bh_x", type="move", targets=move.get("targets", [bid]), vector=[5, 0, 0],
                                  detach="targets" not in move))
            else:
                edits.append(dict(id="bh_x", type="property_edit", body=bid, object=x["edit"]["object"],
                                  property=x["edit"]["property"], value=str(x["value"] + 5), mode="value"))
            for edit in edits:
                with ctx.affects(*before["boards"]):
                    s.sync(ops + [edit])
                now = snap(s)
                if edit == back:
                    changed = all(abs(b["vol"] - PLAIN) < 0.01 for b in now["boards"].values())
                    changed &= all(inspect(s.model, b)["summary"]["step"] == 1 for b in now["boards"])
                elif edit == resize:
                    changed = all(b["vol"] > before["boards"][key]["vol"] for key, b in now["boards"].items())
                else:
                    moved = ({bid, "bh"} if kind == "mirror" else {bid})
                    changed = all(abs(b["box"][0] - before["boards"][key]["box"][0]
                                      - (5 if key in moved else 0)) < 0.001 for key, b in now["boards"].items())
                ctx.check(f"{kind}: {edit['id']} changes the intended boards", changed and s.status()[-1]["status"] == "ok",
                          (s.status()[-1], diff(before, now)))
                reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
                ctx.check(f"{kind}: {edit['type']} survives reopening", reopened == now, diff(now, reopened))
                with ctx.affects(*before["boards"]):
                    s.sync(ops)
                restored = snap(s)
                ctx.check(f"{kind}: undo {edit['type']} agrees with the fresh model", restored == before,
                          diff(before, restored))


def stepped_back_edit(ctx, square, thicker):
    """H426 (T323): on a board shown before its last step, an edit to an earlier step happens at that step: the board
    goes back there in the edit's own transaction and the later steps are clicked back one at a time (William: "it
    should just be rolled back to a working step"). A board at its last step keeps its cuts (an ordinary resize)."""
    FIX = ctx.FIX
    S = lambda: ctx.S
    four = BOARD + CUT + square + ROUND + PAINT                  # Pull, Circle cut, Rectangle cut, Round edges
    at3 = four + [tip("bh_t", 3, 4)]

    def edit_back(st, a, b):
        h = steps(S())
        last = st[-1]
        return [ok(st, len(at3) + 1),
                ("a 4-step board shown at 3, a length edit at step 1: the board is at step 1",
                 h["step"] == 1 and [x["active"] for x in h["steps"]] == [True, False, False, False], h),
                ("with the new length only", abs(vol(b) - PLAIN * 1.5) < 1e-6, vol(b)),
                ("and says so", "is at step 1 now: click the later steps" in (last.get("message") or ""), last)]
    ctx.step("history: an edit before the shown step takes the board back to it", FIX + at3 + [thicker("30")],
             edit_back)

    def undone(st, a, b):
        h = steps(S())
        return [ok(st, len(at3)),
                ("one undo takes back the edit and the step back: at step 3 as before", h["step"] == 3
                 and [x["active"] for x in h["steps"]] == [True, True, True, False], h),
                ("the old length", abs(vol(b) - (PLAIN - HOLE - 500)) < 1, vol(b))]
    S().sync(FIX + at3 + [thicker("30")])
    ctx.step("history: undoing that edit", FIX + at3, undone)

    # H449: turning the whole board in Position leaves Board history at the step it already shows.
    S().sync(FIX + at3)
    turn = {"id": "bh_turn", "type": "property_edit", "body": "bh", "object": S().model.body("bh").Name,
            "property": "Placement.Pitch", "value": "45", "mode": "value"}

    def turned(st, a, b):
        h = steps(S())
        return [ok(st, len(at3) + 1),
                ("a 4-step board shown at 3, turned 45°: still at step 3", h["step"] == 3
                 and [x["active"] for x in h["steps"]] == [True, True, True, False], h),
                ("its shape unchanged", abs(vol(b) - (PLAIN - HOLE - 500)) < 1, vol(b)),
                ("and says nothing about steps", "is at step" not in (st[-1].get("message") or ""), st[-1])]
    ctx.step("history: turning a stepped-back board leaves it at its step", FIX + at3 + [turn], turned)

    def clicked_back(st, a, b):
        h = steps(S())
        return [ok(st, len(at3) + 3),
                ("clicking 2, then 3: the board is at 3 with the new length", h["step"] == 3
                 and abs(vol(b) - (PLAIN * 1.5 - HOLE - 500)) < 1, (h, vol(b)))]
    ctx.step("history: later steps clicked back after the edit",
             FIX + at3 + [thicker("30"), tip("bh_t2", 2, 1), tip("bh_t3", 3, 2)], clicked_back)

    def no_fit(st, a, b):
        h = steps(S())
        bad = next((i for i, x in enumerate(h["steps"]) if not x["valid"]), None)
        checks = [ok(st, len(at3) + 1),
                  ("an edit a later step no longer fits lands, at step 1", h["step"] == 1
                   and abs(vol(b) - PLAIN / 20) < 1e-6, (h, vol(b))),
                  ("a later step is marked as not fitting", bad is not None, h["steps"])]
        if bad is None:
            return checks
        S().sync(FIX + at3 + [thicker("1"), tip("bh_t2", bad + 1, 1)])
        last = S().status()[-1]
        checks += [("clicking it is refused with its reason", last["status"] != "ok"
                    and f"Step {bad + 1} of" in (last.get("message") or ""), last),
                   ("and the board stays at step 1", steps(S())["step"] == 1, steps(S()))]
        return checks
    ctx.step("history: an edit before the shown step that a later step doesn't fit", FIX + at3 + [thicker("1")],
             no_fit)

    # A board at its last step: an ordinary resize keeps its cuts; one a later step can't take is refused, as before.
    def resized(st, a, b):
        h = steps(S())
        return [ok(st, len(four) + 1),
                ("at its last step, a length edit keeps every step", h["step"] == 4
                 and all(x["active"] and x["valid"] for x in h["steps"])
                 and abs(vol(b) - (PLAIN * 1.5 - HOLE - 500 - ROUNDING)) < 10, (h, vol(b))),
                ("and says nothing about steps", "is at step" not in (st[-1].get("message") or ""), st[-1])]
    ctx.step("history: a length edit at the last step keeps the cuts", FIX + four + [thicker("30")], resized)
    ctx.step("history: one a later step can't take is refused at the last step", FIX + four + [thicker("1")],
             lambda st, a, b: [("refused", st[-1]["status"] != "ok", st[-1]),
                               ("the board still at step 4", steps(S())["step"] == 4, steps(S()))])

    # Saved after the step back, the file opens at that step.
    path = os.path.join(ctx.TESTDIR, "bh_edit_back.FCStd")
    with closing(Session(path, fresh=True)) as s:
        s.sync(at3)
        pad = next(o for o in s.model.definition(s.model.body("bh")).Group if o.TypeId == "PartDesign::Pad")
        s.sync(at3 + [dict(thicker("30"), object=pad.Name)])
        ctx.check("history: saved after an edit took the board back (the edit landed)", s.status()[-1]["status"] == "ok",
                  s.status()[-1])
        s.save()
    with closing(Session(path)) as s:
        h = steps(s)
        ctx.check("history: saved after an edit took the board back, it opens at step 1",
                  h["step"] == 1 and [x["active"] for x in h["steps"]] == [True, False, False, False], h)


# H415: a cut made while stepped back renumbers FreeCAD's edges; a later fillet or chamfer keeps its own edges, found
# again by geometry (G08), and the breadcrumb names every shape step.
HX = X + 300
EDGE_BOARD = [{"id": "he_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [HX, Y, 0]}, "size": [100, 60]},
              {"id": "he_p", "type": "new_board", "target": {"rect": "he_r"}, "distance": 20, "body": "he"}]
RIGHT = ((HX + 100, Y, 20), (HX + 100, Y + 60, 20))
LEFT = ((HX, Y, 20), (HX, Y + 60, 20))


def dress(oid, kind, *edges):
    op = {"id": oid, "type": kind, "targets": [{"body": "he", "a": list(a), "b": list(b)} for a, b in edges]}
    op.update(radius=2) if kind == "fillet" else op.update(size=2)
    return op


def he_tip(oid, step):
    return {"id": oid, "type": "set_board_tip", "body": "he", "step": step}


def notch(oid, at, corner, size):
    """A through cut drawn on the top face, `corner` from the picked point `at`."""
    return [{"id": oid, "type": "rect", "size": list(size), "corner": list(corner),
             "plane": {"on": face("he", (0, 0, 1), (HX + at[0], Y + at[1], 20))}},
            {"id": oid + "p", "type": "push_pull", "target": {"rect": oid}, "distance": -20, "through": True}]


CORNER = notch("he_n", (5, 5), (-5, -5), (10, 10))           # the front-left corner, top to bottom
STRIP = notch("he_s", (5, 30), (-5, -30), (10, 60))          # the whole left side: its top edge goes


def dressed_edges(s):
    """Each dress-up's edges as their two end points (rounded, in order), or '?' for one FreeCAD can't find."""
    out = []
    for o in s.model.definition(s.model.body("he")).Group:
        if o.TypeId not in ("PartDesign::Fillet", "PartDesign::Chamfer"):
            continue
        shape, ends = o.Base[0].Shape, []
        for name in o.Base[1]:
            try:
                e = shape.getElement(name.lstrip("?"))
            except Exception:
                ends.append("?")
                continue
            ends.append("?" if name.startswith("?") else tuple(sorted(
                tuple(round(c, 3) for c in (p.x, p.y, p.z)) for p in (e.Vertexes[0].Point, e.Vertexes[-1].Point))))
        out.append(ends)
    return out


def edge(a, b):
    """An edge as `dressed_edges` reads it: in the board's own frame, whose origin is the board's corner."""
    return tuple(sorted(tuple(float(c - o) for c, o in zip(p, (HX, Y, 0))) for p in (a, b)))


def edges_kept(ctx):
    FIX = ctx.FIX
    S = lambda: ctx.S
    rounding = (2 * 2 - math.pi * 2 * 2 / 4)       # per mm of a lone straight edge rounded at 2 mm

    for kind in ("fillet", "chamfer"):
        back = EDGE_BOARD + [dress("he_f", kind, RIGHT), he_tip("he_t", 1)]
        name = "Round edges" if kind == "fillet" else "Chamfer edges"

        def renumbered(st, a, b, back=back, kind=kind, name=name, old=None):
            s = S()
            labels = [x["label"] for x in steps_of(s)["steps"]]
            checks = [ok(st, len(back) + len(CORNER)),
                      (f"{kind}: the cut is step 2, the {kind} still on its own edge while stepped back",
                       labels == ["Rectangle & Pull", "Rectangle cut", name] and dressed_edges(s) == [[edge(*RIGHT)]],
                       (labels, dressed_edges(s)))]
            s.sync(FIX + back + CORNER + [he_tip("he_t2", 3)])
            v = s.model.world_shape(s.model.body("he")).Volume
            lose = rounding * 60 if kind == "fillet" else 2 * 2 / 2 * 60
            checks += [ok(s.status(), len(back) + len(CORNER) + 1),
                       (f"{kind}: forward, it rounds the same edge, not another", dressed_edges(s) == [[edge(*RIGHT)]]
                        and abs(v - (PLAIN - 2000 - lose)) < 1, (dressed_edges(s), v))]
            s.sync(FIX + back)
            checks.append((f"{kind}: undoing the cut puts its old edge name back",
                           [list(o.Base[1]) for o in s.model.definition(s.model.body("he")).Group
                            if o.TypeId == f"PartDesign::{kind.capitalize()}"] == [old], old))
            return checks

        S().sync(FIX + back)
        old = next(list(o.Base[1]) for o in S().model.definition(S().model.body("he")).Group
                          if o.TypeId == f"PartDesign::{kind.capitalize()}")
        ctx.step(f"history: a cut made while stepped back keeps a later {kind} on its edge", FIX + back + CORNER,
                 lambda st, a, b, f=renumbered, old=old: f(st, a, b, old=old))

    # Two edges, the cut takes one: that one dropped with Push/Pull's note, the other kept.
    two = EDGE_BOARD + [dress("he_f", "fillet", RIGHT, LEFT), he_tip("he_t", 1)]

    def one_gone(st, a, b):
        s = S()
        last = st[-1]
        checks = [ok(st, len(two) + len(STRIP)),
                  ("the removed edge is dropped, the other kept", dressed_edges(s) == [[edge(*RIGHT)]], dressed_edges(s)),
                  ("the drop says which edge", "dropped removed edge" in (last.get("message") or "")
                   and "Round edges" in last["message"], last)]
        s.sync(FIX + two + STRIP + [he_tip("he_t2", 3)])
        checks.append(ok(s.status(), len(two) + len(STRIP) + 1))
        return checks
    ctx.step("history: a cut made while stepped back removes one of a fillet's edges", FIX + two + STRIP, one_gone)

    # Saved and reopened, the fillet's edges are still the right ones.
    path = os.path.join(ctx.TESTDIR, "he_saved.FCStd")
    done = EDGE_BOARD + [dress("he_f", "fillet", RIGHT), he_tip("he_t", 1)] + CORNER + [he_tip("he_t2", 3)]
    with closing(Session(path, fresh=True)) as s:
        s.sync(done)
        s.save()
    with closing(Session(path)) as s:
        ctx.check("history: reopened, the fillet is on its own edge", dressed_edges(s) == [[edge(*RIGHT)]]
                  and s.model.definition(s.model.body("he")).Tip.TypeId == "PartDesign::Fillet", dressed_edges(s))

    # The breadcrumb names every shape step, as Properties does: the board's own, and its row's.
    row = {"id": "he_row", "type": "move", "targets": ["he"], "copy": True, "vector": [0, 100, 0], "count": 2,
           "new_ids": ["he2", "he3"]}
    with ctx.affects("he"):
        S().sync(FIX + EDGE_BOARD + [dress("he_f", "fillet", RIGHT), row])
    crumbs = ModelNames(S().model, S().applied).board_details("he")["history"]
    group = dict(kind="row", source="he", members=["he", "he2", "he3"])
    row_crumbs = inspect(S().model, "he", group, applied=S().applied)["summary"]["history"]
    ctx.check("history: a filleted board's breadcrumb lists Round edges", crumbs[-1:] == ["Round edges"], crumbs)
    ctx.check("history: and its row's, before Array", row_crumbs[-2:] == ["Round edges", "Array"], row_crumbs)


def steps_of(s):
    return ModelNames(s.model, s.applied).board_steps(s.model.body("he"))


# H446 (T323 stage 2): right-click a grey step, Apply just this step: its ops again, with fresh IDs, on the board as it
# is shown now, as the next step; the steps between stay grey. The original step leaves the chain (G14).
def on_top(oid, at, corner, size, depth, body="bh", x0=X):
    """A rectangle drawn on the top face (`corner` from the picked point `at`) and cut `depth` deep."""
    return [{"id": oid, "type": "rect", "size": list(size), "corner": list(corner),
             "plane": {"on": face(body, (0, 0, 1), (x0 + at[0], Y + at[1], 20))}},
            {"id": oid + "p", "type": "push_pull", "target": {"rect": oid}, "distance": -depth}]


def apply_step(oid, step, ops, body="bh", at=2):
    return {"id": oid, "type": "board_apply_step", "body": body, "at": at, "step": step, "ops": ops, "prev_step": at}


SQA = on_top("bh_sa", (20, 30), (-5, -5), (10, 10), 5)       # 15..25 x 25..35
SQB = on_top("bh_sb", (80, 30), (-5, -5), (10, 10), 6)       # 75..85 x 25..35 (another depth: not one hole run)
FIVE = BOARD + CUT + SQA + SQB + ROUND                       # Pull, Circle cut, Rectangle cut, Rectangle cut, Round edges


def solid_at(s, body, p):
    import FreeCAD as App
    return s.model.world_shape(s.model.body(body)).isInside(App.Vector(*p), 0.001, True)


def ids(h, n):
    return [o["id"] for o in h["steps"][n - 1]["ops"]]


def apply_just_one(ctx):
    FIX = ctx.FIX
    S = lambda: ctx.S
    back = FIX + FIVE + [tip("bh_t", 2, 5)]
    one = apply_step("bh_a", 4, SQB)

    def applied(st, a, b):
        s = S()
        h = steps(s)
        return [ok(st, 1), only(a, b, {"bh"}),
                ("steps 1-5, back to 2, Apply just step 4: 1, 2 and 4's cut, not 3's",
                 abs(vol(b) - (PLAIN - HOLE - 600)) < 0.05, vol(b)),
                ("it is step 3 now, and shown; step 3's cut and the rounding stay grey", h["step"] == 3
                 and [x["label"] for x in h["steps"]][:2] + [x["label"] for x in h["steps"]][4:]
                 == ["Rectangle & Pull", "Circle cut", "Round edges"]
                 and [x["active"] for x in h["steps"]] == [True, True, True, False, False], h),
                ("made again with fresh IDs; the original step is gone from the Body (the plain chain, G14)",
                 ids(h, 3) == ["bh_a.1", "bh_a.2"] and ids(h, 4) == ["bh_sa", "bh_sap"]
                 and h["steps"][2]["ops"][1]["target"] == {"rect": "bh_a.1"}
                 and all(ids(h, n) != ["bh_sb", "bh_sbp"] for n in range(1, 6)), [ids(h, n) for n in range(1, 6)]),
                ("the drawings are where they were", (solid_at(s, "bh", (X + 20, Y + 30, 18)),
                 solid_at(s, "bh", (X + 80, Y + 30, 18))) == (True, False), vol(b))]
    ctx.step("history: apply just one later step", back + [one], applied)
    # Leaving the board folds the clicks before an Apply into it (U06): the op alone goes to `at` first.
    ctx.step("history: apply just one later step, the click back folded in", FIX + FIVE + [dict(one, prev_step=5)],
             applied)

    def forward_after(st, a, b):
        return [ok(st, 2), ("then forward to the last step: every cut once, and the rounding",
                            abs(vol(b) - (PLAIN - HOLE - 1100 - ROUNDING)) < 10 and steps(S())["step"] == 5, vol(b))]
    ctx.step("history: forward after applying one step", back + [one, tip("bh_t2", 5, 3)], forward_after)

    def undone(st, a, b):
        h = steps(S())
        return [ok(st, len(FIVE) + 1),
                ("one undo takes the applied step back: step 2 of 5, step 4 the original again", h["step"] == 2
                 and ids(h, 4) == ["bh_sb", "bh_sbp"] and abs(vol(b) - (PLAIN - HOLE)) < 0.05, (h, vol(b)))]
    S().sync(back + [one])
    ctx.step("history: undoing an applied step", back, undone)

    def refused(why, before):
        def expect(st, a, b):
            s = S()
            last = st[-1]
            h = ModelNames(s.model, s.applied).board_steps(s.model.body(before[2]))
            return [("refused, naming the step, with the reason", last["status"] != "ok"
                     and why in (last.get("message") or "") and "Step " in last["message"], last),
                    ("nothing changed: the board and its steps as they were", h == before[0]
                     and abs(s.model.world_shape(s.model.body(before[2])).Volume - before[1]) < 1e-6, h)]
        return expect

    def state(ops, body):
        S().sync(ops)
        s = S()
        return (ModelNames(s.model, s.applied).board_steps(s.model.body(body)),
                s.model.world_shape(s.model.body(body)).Volume, body)

    # The notch case (section 2): the edge the step rounds is gone.
    notch_ops = EDGE_BOARD + [dress("he_f", "fillet", RIGHT), he_tip("he_t", 1)] + notch("he_x", (95, 30), (-5, -30),
                                                                                           (10, 60))
    ctx.step("history: applying a step whose edge is gone", FIX + notch_ops + [
        apply_step("he_a", 3, [dress("he_f", "fillet", RIGHT)], body="he")],
        refused("can't go on the board as it is now", state(FIX + notch_ops, "he")))

    # The clash case: a square cut made first, then a deeper round hole made at step 1 where it was: it cuts nothing.
    clash = BOARD + on_top("bh_in", (30, 30), (15, -5), (10, 10), 5) + [tip("bh_t", 1, 2)] + [
        dict(CUT[0], id="bh_cd"), dict(CUT[1], id="bh_cdp", target={"rect": "bh_cd"}, distance=-15)]
    ctx.step("history: applying a step that would cut nothing", FIX + clash + [
        apply_step("bh_a", 3, on_top("bh_in", (30, 30), (15, -5), (10, 10), 5))],
        refused("Step 3 of", state(FIX + clash, "bh")))
