"""H292 (T237): an array's Number typed in the Properties panel (`array_number`). Copies are added at the end of the
row or the last ones deleted, in one op and one undo; Nx keeps its Offset and its Span grows or shrinks, /N keeps
its Span and works its Offset out again; a removed copy goes even when made unique, and undo brings it back; Number
stays at least 1; new copies keep the IDs the op names through a reopen and a rebuild."""
from pathlib import Path

from object_properties import inspect
from scenario.context import ok
from session import Session

requires = ()

PLANK = [dict(id="plank-rect", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), size=[40, 50]),
         dict(id="plank-pull", type="new_board", target=dict(rect="plank-rect"), distance=18, body="t1")]
TIMES = PLANK + [dict(id="times", type="move", targets=["t1"], vector=[100, 0, 0], copy=True, count=3,
                      new_ids=["t2", "t3", "t4"])]
SPLIT = [dict(id="split-rect", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 200, 0]), size=[40, 50]),
         dict(id="split-pull", type="new_board", target=dict(rect="split-rect"), distance=18, body="d1"),
         dict(id="split", type="move", targets=["d1"], vector=[300, 0, 0], copy=True, count=3, divide=True,
              new_ids=["d2", "d3", "d4"])]


def number(oid, body, row, n, new_ids=()):
    return dict(id=oid, type="array_number", body=body, row=row, number=n, new_ids=list(new_ids))


def run(ctx):
    path = str(Path(ctx.S.path).with_name("array-number.FCStd"))
    s = Session(path, fresh=True)
    check = ctx.check

    def row_x(prefix):
        """Each board of the row (and only those), by its start along x, from the row's first board."""
        boards = s.model.bodies()
        first = s.model.world_shape(boards[f"{prefix}1"]).BoundBox.XMin
        return {b: round(s.model.world_shape(o).BoundBox.XMin - first, 6) for b, o in boards.items() if b[0] == prefix}

    def holder(prefix):
        return next(a for a in s.model.arrays_of(s.model.body(f"{prefix}1")))

    def panel(prefix, members):
        summary = inspect(s.model, f"{prefix}1", dict(kind="row", source=f"{prefix}1", members=members),
                          applied=s.applied)["summary"]
        return {f"{sec['key']}/{f['key']}": f for sec in summary["values"] for f in sec["fields"]}

    base = TIMES + SPLIT
    gone = ("d2", "t3", "t4", "t5", "t6", "d3", "d4", "d5", "d6")   # Number 2 deletes these; its undo brings them back
    try:
        with ctx.model("array number"):
            s.sync(base)
            check("array number: both rows of 4 build", *ok(s.status(), len(base))[1:])
            values = panel("t", ["t1", "t2", "t3", "t4"])
            check("array number: the panel's Number is editable through array_number",
                  values["array/number"]["value"] == 4 and values["array/number"]["edit"]
                  == dict(type="array_number", body="t1", row="times", number=4), values["array/number"])
            check("array number: the Number tells the draft (T280) a ×N row keeps its copies and a /N row spreads them",
                  values["array/number"].get("respace") is False
                  and panel("d", ["d1", "d2", "d3", "d4"])["array/number"].get("respace") is True,
                  values["array/number"].get("respace"))
            start = {**row_x("t"), **row_x("d")}

            # ---- Number 6 ----
            six = base + [number("n6", "t1", "times", 6, ["t5", "t6"]), number("s6", "d1", "split", 6, ["d5", "d6"])]
            with ctx.affects("d2", "d3", "d4"):
                s.sync(six)
            check("array number: Number 6 is accepted on both rows", *ok(s.status(), 2)[1:])
            check("array number: ×3 made 6 keeps its Offset 100 and its Span grows to 500",
                  row_x("t") == {f"t{i}": 100.0 * (i - 1) for i in range(1, 7)}
                  and s.model.row_total_count(holder("t")) == 6 and list(s.model.row_step(holder("t"))) == [100, 0, 0], row_x("t"))
            check("array number: /3 made 6 keeps its Span 300 and its Offset is worked out again (60)",
                  row_x("d") == {f"d{i}": 60.0 * (i - 1) for i in range(1, 7)}
                  and list(holder("d").Span) == [300, 0, 0], row_x("d"))
            values = panel("t", [f"t{i}" for i in range(1, 7)])
            check("array number: the panel shows Number 6 and the times Span 500",
                  values["array/number"]["value"] == 6 and abs(values["array/span.x"]["value"] - 500) < 1e-6, values)
            six_x = {**row_x("t"), **row_x("d")}

            # ---- undo: one step each ----
            with ctx.affects("d2", "d3", "d4"):
                s.sync(six[:-1])
            check("array number: one undo takes the /N edit back alone",
                  set(row_x("d")) == {"d1", "d2", "d3", "d4"} and len(row_x("t")) == 6
                  and {**row_x("t"), **row_x("d")} == {**{f"t{i}": 100.0 * (i - 1) for i in range(1, 7)},
                                                       **{f"d{i}": 100.0 * (i - 1) for i in range(1, 5)}})
            s.sync(base)
            check("array number: undoing both gives back the rows as made", {**row_x("t"), **row_x("d")} == start)
            with ctx.affects("d2", "d3", "d4"):
                s.sync(six)

            # ---- Number 2, with a copy made unique and one with its own cut ----
            unique = six + [dict(id="own", type="make_unique", targets=["t4"])]
            s.sync(unique)
            two = unique + [number("n2", "t1", "times", 2), number("s2", "d1", "split", 2)]
            with ctx.affects(*gone):
                s.sync(two)
            check("array number: Number 2 is accepted on both rows", *ok(s.status(), 2)[1:])
            check("array number: Number 2 leaves the first two boards; the made-unique copy goes all the same",
                  row_x("t") == {"t1": 0.0, "t2": 100.0} and s.model.row_total_count(holder("t")) == 2, row_x("t"))
            check("array number: /N made 2 keeps its Span 300 as one Offset",
                  row_x("d") == {"d1": 0.0, "d2": 300.0}, row_x("d"))
            with ctx.affects(*gone):
                s.sync(two[:-2])
            check("array number: undo brings the made-unique copy back, still its own",
                  {**row_x("t"), **row_x("d")} == six_x
                  and s.model.definition(s.model.body("t4")) is not s.model.definition(s.model.body("t1")),
                  row_x("t"))
            with ctx.affects(*gone):
                s.sync(two)

            # ---- back to 4 ----
            four = two + [number("n4", "t1", "times", 4, ["t7", "t8"]), number("s4", "d1", "split", 4, ["d7", "d8"])]
            with ctx.affects("d2"):
                s.sync(four)
            check("array number: back to Number 4 with new IDs at the end",
                  row_x("t") == {"t1": 0.0, "t2": 100.0, "t7": 200.0, "t8": 300.0}
                  and row_x("d") == {"d1": 0.0, "d2": 100.0, "d7": 200.0, "d8": 300.0},
                  (row_x("t"), row_x("d")))
            new_copy = s.model.body("t7")
            check("array number: a new copy follows the row like ×N's copies",
                  s.model.row_slot(new_copy) is holder("t") and new_copy.SSArrayIndex == 2
                  and s.model.definition(new_copy) is s.model.definition(s.model.body("t1")))

            # ---- Number 1 and refusals ----
            one = four + [number("n1", "d1", "split", 1)]
            with ctx.affects("d2", "d7", "d8"):
                s.sync(one)
            check("array number: Number 1 keeps only the first board", *ok(s.status(), 1)[1:])
            check("array number: Number 1 leaves d1 alone in its row", row_x("d") == {"d1": 0.0}, row_x("d"))
            again = one + [number("n3", "d1", "split", 3, ["d9", "d10"])]
            with ctx.affects("d1"):
                s.sync(again)
            check("array number: from 1, a /N row spreads over its Span again",
                  row_x("d") == {"d1": 0.0, "d9": 150.0, "d10": 300.0}, row_x("d"))
            before = {**row_x("t"), **row_x("d")}
            s.sync(again + [number("n0", "t1", "times", 0)])
            refused = s.status()[-1]
            check("array number: Number 0 is refused with a reason and changes nothing",
                  refused["status"] != "ok" and "at least" in (refused.get("message") or "")
                  and {**row_x("t"), **row_x("d")} == before, refused)
            s.sync(again)

            # ---- IDs through a reopen and a rebuild ----
            final = {**row_x("t"), **row_x("d")}
            s.save()
        reopened = Session(path)
        try:
            boards = reopened.model.bodies()
            first = reopened.model.world_shape(boards["t1"]).BoundBox.XMin
            check("array number: a reopened file has the same boards in the same places",
                  {b: round(reopened.model.world_shape(o).BoundBox.XMin - (first if b[0] == "t" else
                   reopened.model.world_shape(boards["d1"]).BoundBox.XMin), 6) for b, o in boards.items()} == final,
                  sorted(boards))
        finally:
            reopened.close()
        rebuilt = Session(None)
        try:
            rebuilt.sync(again)
            check("array number: a rebuild from the ops gives the same IDs",
                  set(rebuilt.model.bodies()) == set(final), sorted(rebuilt.model.bodies()))
        finally:
            rebuilt.close()
    finally:
        s.close()
    point_row(ctx, path)


POINTS = [dict(id="pp-rect", type="rect", plane=dict(normal=[0, 0, 1], origin=[0, 0, 0]), size=[40, 50]),
          dict(id="pp-pull", type="new_board", target=dict(rect="pp-rect"), distance=18, body="p1"),
          dict(id="pp-copy", type="move", targets=["p1"], copy=True, count=2, vector=[100, 0, 0], new_ids=["p2", "p3"]),
          dict(id="pp-off", type="move", targets=["p3"], detach=True, vector=[0, 80, 0])]


def point_row(ctx, path):
    """H498: a Draft Point row grows and shrinks its Number: the new station is the row's next one (H292)."""
    s = Session(str(Path(path).with_name("array-number-points.FCStd")), fresh=True)
    check = ctx.check

    def xs():
        boards = s.model.bodies()
        return {b: round(s.model.world_shape(o).BoundBox.XMin, 6) for b, o in boards.items() if b[0] == "p"}

    try:
        with ctx.model("array number, point row"):
            s.sync(POINTS)
            check("array number: the point row builds", *ok(s.status(), len(POINTS))[1:])
            start = xs()
            grow = POINTS + [number("pn5", "p1", "pp-copy", 5, ["p4", "p5"])]
            with ctx.affects("p3"):
                s.sync(grow)
            check("array number: a point row grows to 5 at the next stations", s.status()[-1]["status"] == "ok"
                  and {k: v for k, v in xs().items() if k in ("p1", "p2", "p4", "p5")}
                  == {"p1": start["p1"], "p2": start["p2"], "p4": start["p1"] + 300, "p5": start["p1"] + 400}, xs())
            with ctx.affects("p3"):
                s.sync(grow[:-1])
            check("array number: undo takes the point row back to 3", xs() == start, xs())
            shrink = POINTS + [number("pn2", "p1", "pp-copy", 2)]
            with ctx.affects("p3"):
                s.sync(shrink)
            check("array number: a point row shrinks to 2", set(xs()) == {"p1", "p2"}, xs())
    finally:
        s.close()
