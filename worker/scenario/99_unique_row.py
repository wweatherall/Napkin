"""H377 (I103 c): a piece made unique from a row keeps its position bound to the row's math (holder + the row's Offset
x its index), so a later change of spacing moves it with its slot; its slot stays empty in the pattern; a Number
change keeps it at its index; undo and reopen keep the binding."""
from pathlib import Path

from scenario.context import ok
from session import Session

requires = ()

PLANK = [dict(id="plank-rect", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), size=[40, 50]),
         dict(id="plank-pull", type="new_board", target=dict(rect="plank-rect"), distance=18, body="s1")]
ROW = PLANK + [dict(id="times", type="move", targets=["s1"], vector=[100, 0, 0], copy=True, count=5,
                    new_ids=["s2", "s3", "s4", "s5", "s6"])]
UNIQUE = ROW + [dict(id="own", type="make_unique", targets=["s3"])]


def run(ctx):
    path = str(Path(ctx.S.path).with_name("unique-row.FCStd"))
    s = Session(path, fresh=True)
    check = ctx.check

    def xs(session=None):
        m = (session or s).model
        first = m.world_shape(m.bodies()["s1"]).BoundBox.XMin
        return {b: round(m.world_shape(o).BoundBox.XMin - first, 6) for b, o in m.bodies().items()}

    def holder():
        return next(a for a in s.model.arrays_of(s.model.body("s1")))

    try:
        with ctx.model("unique row"):
            s.sync(ROW)
            check("unique row: six shelves", *ok(s.status(), len(ROW))[1:])
            with ctx.affects("s3"):
                s.sync(UNIQUE)
            check("unique row: make unique accepted", *ok(s.status(), 1)[1:])
            check("unique row: shelf 3 stays at its slot", xs()["s3"] == 200.0, xs())
            own = s.model.body("s3")
            exprs = {k.lstrip('.'): v for k, v in own.ExpressionEngine}
            check("unique row: its position reads the row's Offset and its index",
                  "Offset" in exprs.get("Placement.Base.x", ""), exprs)
            lp = holder()
            check("unique row: its slot is empty in the pattern", int(lp.Occurrences) == 5, lp.Occurrences)
            # spacing edit from the FreeCAD side
            lp.Offset = 150
            s.model._rebuild_linear_spacings(lp)   # what the panel's spacing edit does
            s.model.doc.recompute()
            got = xs()
            check("unique row: spacing 150 moves it with slot 3 (x 300)", got["s3"] == 300.0 and got["s4"] == 450.0, got)
            check("unique row: recompute clean",
                  not [o.Name for o in s.model.doc.Objects if "Invalid" in o.State or "Error" in str(getattr(o, "State", ""))])
            lp.Offset = 100
            s.model._rebuild_linear_spacings(lp)
            s.model.doc.recompute()
            # Number 6 to 8: the unique piece stays at its index
            more = UNIQUE + [dict(id="n8", type="array_number", body="s1", row="times", number=8, new_ids=["s7", "s8"])]
            with ctx.affects("s3"):
                s.sync(more)
            got = xs()
            check("unique row: Number 8 keeps it at x 200 and adds s7, s8",
                  got.get("s3") == 200.0 and got.get("s8") == 700.0 and len(got) == 8, got)
            s.sync(UNIQUE)
            # reopen
            s.sync(UNIQUE)
            s.close()
            s = Session(path)
            s.sync(UNIQUE)
            lp = holder()
            lp.Offset = 120
            s.model._rebuild_linear_spacings(lp)
            s.model.doc.recompute()
            check("unique row: reopen keeps the binding", xs()["s3"] == 240.0, xs())
    finally:
        s.close()
