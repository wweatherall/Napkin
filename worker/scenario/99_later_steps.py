"""H785, T558: a size typed in Properties goes through the steps after it. What stands on the end of a pull goes with that
end, later fillets, chamfers and edge profiles find their edges again, and a step that can't follow refuses the change by
its name, in the model's units. Each board is edited from one size to another and must equal the same board drawn at that
size from the start (William's hook and tabletop, H780 and H781)."""
from contextlib import closing
import os
import tempfile

from scenario.later_steps import Look, hook_ops
from session import Session

requires = ()


def run(ctx):
    hook(ctx)


def hook(ctx):
    for late in (False, True):
        with closing(Look(ctx, "a hook with its fillets" if late else "a hook", hook_ops(35.0, late))) as m:
            before = m.facts("h")
            for arm in (45.0, 60.0, 25.0):
                m.type("h", 2, "Length", arm)
                m.same_as(f"its arm {arm:g}", hook_ops(arm, late), "h")
            m.type("h", 2, "Length", 45.0)
            m.type("h", 2, "Length", 35.0, keep=True)
            m.check("there and back is where it was", m.facts("h") == before, (before, m.facts("h")))
            m.s.sync(m.ops)
            m.check("undone: as it was", m.facts("h") == before, m.facts("h"))
            m.type("h", 1, "Length", 8.0)
            up = [s.Profile[0].Placement.Base.z for s in (m.step("h", 2), m.step("h", 4))]
            m.check("a thicker plate carries the arm and what's on it", m.s.status()[-1]["status"] == "ok" and up == [8.0, 43.0], up)
    path = os.path.join(tempfile.mkdtemp(dir=ctx.TESTDIR), "hook.FCStd")
    with closing(Look(ctx, "a hook saved after the change", hook_ops(35.0))) as m:
        m.type("h", 2, "Length", 45.0)
        ops, now = [e["op"] for e in m.s.applied], m.facts("h")
        m.s.path = path
        m.s.save()
        m.s.close()
        m.s = Session(path)
        m.check("reopens as it was", m.facts("h") == now, (now, m.facts("h")))
        m.ops = ops
        m.type("h", 2, "Length", 50.0)
        m.same_as("and its arm still changes", hook_ops(50.0), "h")
