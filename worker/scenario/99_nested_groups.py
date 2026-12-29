"""H917: Group two boards inside another group, then take either level apart."""
from contextlib import closing
from pathlib import Path

from session import Session

requires = ()


def run(ctx):
    path = str(Path(ctx.TESTDIR) / "nested-groups.FCStd")
    boards = ["a", "b", "c"]
    outer = []
    for i, bid in enumerate(boards):
        outer += [
            dict(id="r" + bid, type="rect", plane=dict(normal=[0, 0, 1], origin=[120 * i, 0, 0]), size=[100, 80]),
            dict(id="p" + bid, type="new_board", target=dict(rect="r" + bid), distance=18, body=bid),
        ]
    outer.append(dict(id="g", type="make_assembly", targets=boards, new_id="outer"))
    nested = outer + [dict(id="n", type="make_assembly", targets=boards[:2], assembly="outer", new_id="inner")]
    flat = [["outer"]] * 3
    both = [["outer", "inner"], ["outer", "inner"], ["outer"]]

    def check(title, session, expected, x=(0, 120, 240)):
        paths = session.level_paths()
        groups = [[level["id"] for level in paths[b] if level["kind"] == "assembly"] for b in boards]
        model = session.model
        positions = tuple(round(model.world_shape(model.body(b)).BoundBox.XMin, 4) for b in boards)
        errors = [st for st in session.status() if st["status"] != "ok"]
        ctx.check("H917: " + title, not errors and groups == expected and positions == x, (errors, groups, positions))

    with closing(Session(path, fresh=True)) as s:
        s.sync(nested)
        check("two boards become a child of the open group", s, both)
        s.sync(outer)
        check("undo puts all three back together", s, flat)
        s.sync(nested)
        check("redo restores the child", s, both)
        s.save()
    with closing(Session(path)) as s:
        check("both levels reopen", s, both)
        ops = [e["op"] for e in s.applied]
        s.sync(ops[:-1])
        check("undo after reopen removes only the child", s, flat)
        s.sync(ops + [dict(id="u", type="ungroup", apart=["outer"], targets=boards)])
        check("ungrouping the parent leaves the child", s, [["inner"], ["inner"], []])
        move = dict(id="m", type="move", targets=boards, selection=True, vector=[50, 0, 0])
        s.sync(ops + [dict(id="ui", type="ungroup", apart=["inner"], targets=boards[:2]), move])
        check("ungrouping the child gives its boards back to the moving parent", s, flat, (50, 170, 290))
        s.sync(ops + [dict(move, targets=boards[:2])])
        check("moving the selected child leaves its neighbour", s, both, (50, 170, 240))
        s.sync(ops + [dict(move, targets=["c"])])
        check("moving its neighbour leaves the child", s, both, (0, 120, 290))
        s.sync(ops + [move])
        check("moving the parent takes every board once", s, both, (50, 170, 290))
        s.sync(ops + [dict(move, targets=boards[:2], copy=True, count=1, new_ids=["a2", "b2"], groups={"inner": "twin"})])
        paths = s.level_paths()
        copies = [[level["id"] for level in paths.get(b, []) if level["kind"] == "assembly"] for b in ("a2", "b2")]
        ctx.check("H917: copying the selected child puts a second group in the open parent",
                  copies == [["outer", "twin"]] * 2, (copies, s.status()[-1]))
        copy = dict(move, id="cp", copy=True, count=1, new_ids=["a2", "b2", "c2"], groups={"outer": ["other"]})
        s.sync(outer + [copy, nested[-1]])
        status = s.status()[-1]
        ctx.check("H917: grouping in a linked copy explains why it cannot change just one",
                  "linked" in status.get("message", "") and "inner" not in s.model.assemblies(), status)
