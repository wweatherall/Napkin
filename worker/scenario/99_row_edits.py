"""H516: row deletion keeps surviving geometry, and simultaneous edits keep every board addressable."""
from contextlib import closing
from pathlib import Path

from scenario.context import diff, ok, on_rect, reopened_snapshot, snap
from session import Session

requires = ()

IDS = ["b", "b2", "b3", "b4"]
DELETE_FIRST = dict(id="d", type="delete", targets=["b"])
TOP = [0, 0, 1]


def board(bid, origin):
    return [dict(id=bid + "r", type="rect", plane=dict(normal=TOP, origin=origin), size=[40, 20]),
            dict(id=bid + "p", type="new_board", target=dict(rect=bid + "r"), distance=12, body=bid)]


STOCK = board("b", [200, 0, 0])
MOVE = dict(id="row", type="move", targets=["b"], vector=[150, 0, 0], copy=True, count=3, divide=True, new_ids=IDS[1:])
LINEAR = STOCK + [MOVE]
ORTHO = STOCK + [dict(id="component", type="make_component", body="b", name="Board"), MOVE]
POLAR = STOCK + [dict(id="row", type="rotate", targets=["b"], centre=[0, 0, 0], axis=TOP, angle=90,
                     copy=True, count=3, divide=True, new_ids=IDS[1:])]
PAIR = STOCK + [on_rect("cr", "b", TOP, [210, 5, 12], [10, 8]),
                dict(id="cp", type="new_board", target=dict(rect="cr"), distance=10, body="c", group="g1"),
                dict(MOVE, targets=["b", "c"], new_ids=IDS[1:] + ["c2", "c3", "c4"],
                     groups={"g1": ["g2", "g3", "g4"]})]


def geometry(state):
    return {bid: (value["vol"], value["box"]) for bid, value in state["boards"].items()}


def run(ctx):
    check = ctx.check

    def session(name):
        return closing(Session(str(Path(ctx.TESTDIR) / f"row-edits-{name}.FCStd"), fresh=True))

    def restored(s, name, ops, before):
        after = snap(s)
        reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
        check(f"{name}: reopening preserves the edit and placements", reopened == after, diff(after, reopened))
        how, _ = s.sync(ops)
        check(f"{name}: undo preserves the original row", how != "rebuilt" and snap(s) == before,
              (how, diff(before, snap(s))))

    with session("middle") as s, ctx.model("H516 linear /3 middle deletion"):
        s.sync(LINEAR)
        before = snap(s)
        s.sync(LINEAR + [dict(DELETE_FIRST, targets=["b2"])])
        want = {bid: state for bid, state in geometry(before).items() if bid != "b2"}
        check("deleting a middle copy keeps every survivor in place", geometry(snap(s)) == want, geometry(snap(s)))
        arr = s.model.body("b").arr
        facts = (arr.Mode, arr.Occurrences, arr.Offset.Value, list(arr.Spacings))
        check("FreeCAD retains three occurrences and a skipped gap", facts == ("Spacing", 3, 50, [100, -1]), facts)
        starts = sorted(round(solid.BoundBox.XMin, 3) for solid in arr.getParentGeoFeatureGroup().Shape.Solids)
        check("FreeCAD places the surviving solids at their original stations", starts == [200, 300, 350], starts)
        restored(s, "linear middle deletion", LINEAR, before)

    for label, ops, point in (("linear", LINEAR, [370, 10, 12]), ("ortho", ORTHO, [370, 10, 12]),
                              ("polar", POLAR, [-10, 215, 12])):
        with session(label) as s, ctx.model(f"H516 {label} outside edits"):
            for distance in (-5, 5):
                s.sync(ops)
                before = snap(s)
                edits = [on_rect("xr", "b4", TOP, point, [6, 6]),
                         dict(id="x", type="push_pull", target=dict(rect="xr"), distance=distance, outside=True)]
                s.sync(ops + edits)
                cut = snap(s)
                name = f"{label} outside push {distance:+}"
                check(f"{name}: accepted", *ok(s.status(), 2)[1:])
                volumes = {bid: state["vol"] for bid, state in cut["boards"].items()}
                check(f"{name}: only the last board changes volume",
                      volumes == dict.fromkeys(IDS, 9600) | {"b4": 9600 + 36 * distance}, volumes)
                s.sync(ops + edits + [DELETE_FIRST])
                want = {bid: state for bid, state in geometry(cut).items() if bid != "b"}
                check(f"{name}: deletion preserves the edited copy", geometry(snap(s)) == want, geometry(snap(s)))
                restored(s, f"{name} and source deletion", ops, before)

    for label, ops in (("linear", LINEAR), ("ortho", ORTHO)):
        with session(label + "-unique") as s, ctx.model(f"H516 {label} whole-row Make Unique"):
            s.sync(ops)
            before = snap(s)
            for targets in (IDS, list(reversed(IDS))):
                s.sync(ops + [dict(id="u", type="make_unique", targets=targets)])
                check(f"{label}: all copies become independent at once",
                      geometry(snap(s)) == geometry(before)
                      and all(s.model.board(s.model.body(bid)).is_body for bid in IDS), s.status()[-1])
                restored(s, f"{label} whole-row Make Unique", ops, before)

    with session("pair") as s, ctx.model("H516 ortho first station partner"):
        s.sync(PAIR)
        before = snap(s)
        s.sync(PAIR + [DELETE_FIRST])
        want = {bid: state for bid, state in geometry(before).items() if bid != "b"}
        check("deleting the first part leaves the whole row of partners", geometry(snap(s)) == want, geometry(snap(s)))
        restored(s, "ortho source part deletion", PAIR, before)

    for label, ops, point in (("linear", LINEAR, [370, 10, 60]), ("polar", POLAR, [-10, 215, 60])):
        with session(label + "-fit") as s, ctx.model(f"H516 {label} fit refusal"):
            setup = ops + board("w", [point[0] - 5, point[1] - 5, 60])
            s.sync(setup)
            before = snap(s)
            s.sync(setup + [dict(id="f", type="fit", body="b4", target_body="w", axis=2, fit_mode=0,
                                 face=dict(normal=[0, 0, -1], point=point))])
            status = s.status()[-1]
            check(f"{label}: fitting a row copy says how to proceed",
                  status["status"] == "failed" and "Make this row copy unique" in status.get("message", ""), status)
            check(f"{label}: a refused fit leaves the geometry in place", snap(s) == before, diff(before, snap(s)))
            restored(s, f"{label} fit refusal", setup, before)
