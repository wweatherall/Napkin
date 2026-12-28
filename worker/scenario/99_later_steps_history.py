"""H785: a size typed in Properties on a board stepped back in its history, with drawings on it, or that a later step can't
follow; and the Dimensions shown at every step (99_later_steps.py has the rest)."""
from contextlib import closing

import plane_fit
from feature_stack import board_shape_chain
from object_properties import inspect
from scenario.context import on_rect
from scenario.later_steps import board, pull, fillet, Look, hook_ops, round_all
from session import lengths_in

requires = ()


def run(ctx):
    for part in (drawings, stepped_back, refusals, whole_board):
        part(ctx)


def drawings(ctx):
    """Drawn on the arm's end and not pulled yet; and a piece of its own standing there."""
    ops = hook_ops(35.0, False)[:4] + [on_rect("loose", "h", (0, 0, 1), (10, 19, 40), [5, 5]),
                                       on_rect("still", "h", (0, 0, 1), (2, 2, 5), [5, 5])]
    with closing(Look(ctx, "drawings on an arm and its plate", ops)) as m:
        m.type("h", 2, "Length", 45.0)
        at = [round(m.s.model.rect_world(m.s.model.rect_obj(r))[0].z, 4) for r in ("loose", "still")]
        m.check("the one on the end goes with it", at == [50.0, 5.0], at)
        with ctx.affects("h"):
            m.s.sync([e["op"] for e in m.s.applied] + [dict(id="q", type="push_pull", target=dict(rect="loose"), distance=3.0)])
        m.check("and still pulls", m.s.status()[-1]["status"] == "ok" and m.facts("h")[9] == 53.0, (m.s.status()[-1], m.facts("h")))
    piece = hook_ops(35.0, False)[:4] + [on_rect("rp", "h", (0, 0, 1), (10, 19, 40), [5, 5]), dict(
        id="np", type="new_board", body="p", target=dict(rect="rp"), distance=7.0, support="h"),
        fillet("f", "h", 1.0, ((9, 18, 5), (9, 18, 40)))]
    with closing(Look(ctx, "a piece standing on the arm", piece)) as m:
        m.type("h", 2, "Length", 45.0, "p")
        m.check("goes with the end", m.facts("p")[6] == 50.0, (m.facts("p"), m.s.status()[-1]))


def stepped_back(ctx):
    """Typed while the board shows an earlier step: the later ones wait, and go back on where they belong."""
    ops = hook_ops(35.0)
    with closing(Look(ctx, "a hook stepped back", ops)) as m:
        last = len(board_shape_chain(m.s.model.body("h")))
        back = ops + [dict(id="t1", type="set_board_tip", body="h", step=2)]
        m.s.sync(back)
        m.ops = back
        m.type("h", 2, "Length", 45.0)
        m.s.sync([e["op"] for e in m.s.applied] + [dict(id="t2", type="set_board_tip", body="h", step=last)])
        m.same_as("the later steps back on a longer arm", hook_ops(45.0), "h")


def refusals(ctx):
    with closing(Look(ctx, "an inch model", hook_ops(35.0), "in-frac:1/16")) as m:
        before = m.facts("h")
        m.refused("an arm shorter than its upturn", m.type("h", 2, "Length", 1.0), before, "h", "h can't change like that", "step ",
                  "in its history")
        m.refused("an upturn typed off its arm", m.type("h", 3, "Placement.Base.z", 90.0), before, "h", "step 3", "wouldn't meet")
        m.check("which doesn't send you to another step", "history" not in m.s.status()[-1]["message"], m.s.status()[-1])
    slab = board("t", (0, 0, 0), (200, 100), 20.0) + [round_all("f", "t", 200, 100, 20, 6.35)]
    with closing(Look(ctx, "a rounded slab in inches", slab, "in-frac:1/16")) as m:
        before = m.facts("t")
        m.refused("too thin for its fillet", m.type("t", 1, "Length", "3/8", unit="in"), before, "t", 'Round edges (radius 1/4")', "Make it smaller")
        m.check("and says no millimetres", " mm" not in m.s.status()[-1]["message"], m.s.status()[-1])
    told = lengths_in("in-frac:1/16", "can't be 1.7 mm on a 25.4 mm board. The largest that fits is 1.6 mm")
    ctx.check("two sizes that would both read ~1/16\" are told apart in mm",
              told == "can't be 1.7 mm on a 1\" board. The largest that fits is 1.6 mm", told)
    # A groove right across the board, its end edge rounded: as wide as the board, the edge is gone.
    ops = board("t", (0, 0, 0), (200, 100), 20.0) + pull("g", "t", (0, 0, 1), (60, 0, 20), (40, 100), -5.0) \
        + [fillet("f", "t", 1.0, ((100, 0, 20), (100, 100, 20)))]
    with closing(Look(ctx, "a rounded groove", ops)) as m:
        before = m.facts("t")
        m.refused("made to run out of the end, its edge would go", m.type("t", 2, "Constraints.Length", 200.0), before, "t",
                  "step 3", "lose its edge", "click step 2")


def whole_board(ctx):
    """Properties' Dimensions are the board's own at every step of its history."""
    ops = hook_ops(35.0)
    with closing(Look(ctx, "a hook's Dimensions", ops)) as m:
        for step in range(1, len(board_shape_chain(m.s.model.body("h"))) + 1):
            m.s.sync(ops + [dict(id="t", type="set_board_tip", body="h", step=step)])
            shown = [round(d["value_mm"], 2) for d in inspect(m.s.model, "h")["summary"]["dimensions"]]
            f = m.facts("h")
            real = [round(f[i + 7] - f[i + 4], 2) for i in range(3)]
            m.check(f"at step {step}", shown == real, (shown, real))
        m.s.sync(ops[:4])
        m.check("its last pull isn't taken for the board", plane_fit.stock(m.s.model.body("h")) is None)
